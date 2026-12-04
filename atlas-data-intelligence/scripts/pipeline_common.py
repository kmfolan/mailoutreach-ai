"""Shared DuckDB plumbing for per-source processors.

Every processor produces two standardized Parquet files under
processed-data/<source_id>/ :
  contacts.parquet   - people (classified: owner / founder / c_suite / ambiguous)
  companies.parquet  - organizations
Columns are fixed by CONTACT_COLUMNS / COMPANY_COLUMNS so sources can be
unioned without per-source special cases.
"""
import datetime as dt, json, os, sys
from pathlib import Path

import duckdb
import pyarrow as pa

sys.path.insert(0, str(Path(__file__).resolve().parent))
from atlas_normalize import (classify_title, NAICS_MAP, TAXONOMY_MAP, SEC_INDUSTRY_MAP, NAME_KEYWORDS,
                             FREEMAIL)

ROOT = Path(__file__).resolve().parent.parent
TODAY = dt.date.today().isoformat()

CONTACT_COLUMNS = [
    ("contact_id", "VARCHAR"), ("company_id", "VARCHAR"), ("first_name", "VARCHAR"), ("last_name", "VARCHAR"),
    ("full_name", "VARCHAR"), ("original_job_title", "VARCHAR"), ("normalized_job_title", "VARCHAR"),
    ("all_roles", "VARCHAR"), ("decision_maker_class", "VARCHAR"), ("ambiguity_reason", "VARCHAR"),
    ("company_name", "VARCHAR"), ("legal_company_name", "VARCHAR"), ("parent_company", "VARCHAR"),
    ("company_website", "VARCHAR"), ("company_domain", "VARCHAR"), ("business_email", "VARCHAR"),
    ("company_email", "VARCHAR"), ("business_telephone", "VARCHAR"), ("professional_profile_url", "VARCHAR"),
    ("company_profile_url", "VARCHAR"), ("industry", "VARCHAR"), ("subindustry", "VARCHAR"),
    ("industry_basis", "VARCHAR"), ("naics_code", "VARCHAR"), ("sic_code", "VARCHAR"),
    ("employee_count", "VARCHAR"), ("estimated_revenue", "VARCHAR"), ("year_established", "INTEGER"),
    ("number_of_locations", "INTEGER"), ("hq_city", "VARCHAR"), ("hq_state", "VARCHAR"), ("hq_zip", "VARCHAR"),
    ("country", "VARCHAR"), ("business_address", "VARCHAR"), ("source_provider", "VARCHAR"),
    ("source_id", "VARCHAR"), ("source_record_id", "VARCHAR"), ("source_url", "VARCHAR"),
    ("source_publication_date", "DATE"), ("date_acquired", "DATE"), ("employment_verification_status", "VARCHAR"),
    ("email_verification_status", "VARCHAR"), ("email_verification_date", "DATE"), ("confidence_score", "INTEGER"),
    ("licensing_restrictions", "VARCHAR"), ("suppression_status", "VARCHAR"), ("last_updated", "DATE"),
    ("notes", "VARCHAR"),
]
COMPANY_COLUMNS = [
    ("company_id", "VARCHAR"), ("company_name", "VARCHAR"), ("legal_company_name", "VARCHAR"),
    ("dba_name", "VARCHAR"), ("parent_company", "VARCHAR"), ("company_website", "VARCHAR"),
    ("company_domain", "VARCHAR"), ("company_email", "VARCHAR"), ("business_telephone", "VARCHAR"),
    ("industry", "VARCHAR"), ("subindustry", "VARCHAR"), ("industry_basis", "VARCHAR"), ("naics_code", "VARCHAR"),
    ("sic_code", "VARCHAR"), ("employee_count", "VARCHAR"), ("estimated_revenue", "VARCHAR"),
    ("year_established", "INTEGER"), ("number_of_locations", "INTEGER"), ("hq_city", "VARCHAR"),
    ("hq_state", "VARCHAR"), ("hq_zip", "VARCHAR"), ("country", "VARCHAR"), ("business_address", "VARCHAR"),
    ("entity_type", "VARCHAR"), ("status", "VARCHAR"), ("source_provider", "VARCHAR"), ("source_id", "VARCHAR"),
    ("source_record_id", "VARCHAR"), ("source_url", "VARCHAR"), ("source_publication_date", "DATE"),
    ("date_acquired", "DATE"), ("licensing_restrictions", "VARCHAR"), ("last_updated", "DATE"),
]

LEGAL_SUFFIXES = ("INCORPORATED|INC|CORPORATION|CORP|COMPANY|CO|LIMITED|LTD|LLC|L L C|PLLC|PLC|LLP|LP|PC|P C|PA|"
                  "PROFESSIONAL CORPORATION|PROFESSIONAL LIMITED LIABILITY COMPANY|LIMITED LIABILITY COMPANY|THE|"
                  "GROUP|HOLDINGS|DBA|SC|PSC|APC|APMC|NA|USA|US")


def connect(threads=4, mem="10GB"):
    mem = os.environ.get("ATLAS_MEM", mem); threads = int(os.environ.get("ATLAS_THREADS", threads))
    con = duckdb.connect()
    con.execute(f"SET threads={threads}; SET memory_limit='{mem}'; SET preserve_insertion_order=false;")
    tmp = ROOT / "warehouse" / "duckdb_tmp"
    tmp.mkdir(parents=True, exist_ok=True)
    con.execute(f"SET temp_directory='{tmp}'")
    # ---- macros
    con.execute(f"""
    CREATE OR REPLACE MACRO name_key(s) AS
      nullif(trim(regexp_replace(regexp_replace(regexp_replace(upper(coalesce(s,'')), '&', ' AND ', 'g'),
             '[^A-Z0-9 ]', ' ', 'g'), '\\b({LEGAL_SUFFIXES})\\b', ' ', 'g')), '');
    """)
    con.execute("CREATE OR REPLACE MACRO squash(s) AS nullif(regexp_replace(coalesce(s,''), '\\s+', '', 'g'), '');")
    con.execute("CREATE OR REPLACE MACRO zip5(z) AS nullif(left(regexp_replace(coalesce(z,''), '[^0-9]', '', 'g'), 5), '');")
    con.execute("""CREATE OR REPLACE MACRO phone10(p) AS CASE
        WHEN length(regexp_replace(coalesce(p,''), '[^0-9]', '', 'g')) = 10 THEN regexp_replace(p, '[^0-9]', '', 'g')
        WHEN length(regexp_replace(coalesce(p,''), '[^0-9]', '', 'g')) = 11 AND regexp_replace(p, '[^0-9]', '', 'g') LIKE '1%'
             THEN right(regexp_replace(p, '[^0-9]', '', 'g'), 10) ELSE NULL END;""")
    con.execute("CREATE OR REPLACE MACRO hid(s) AS left(md5(s), 16);")
    con.execute("""CREATE OR REPLACE MACRO proper(s) AS CASE WHEN s IS NULL OR trim(s)='' THEN NULL
        WHEN s = upper(s) OR s = lower(s) THEN
          array_to_string(list_transform(string_split(lower(trim(s)), ' '), lambda w: CASE WHEN w IN ('ii','iii','iv','llc','inc','lp','llp','pc','pllc','dds','md','cpa') THEN upper(w) ELSE upper(left(w,1)) || substr(w,2) END), ' ')
        ELSE trim(s) END;""")
    con.execute("""CREATE OR REPLACE MACRO email_dom(e) AS CASE WHEN e LIKE '%@%.%' THEN lower(split_part(trim(e), '@', 2)) END;""")
    con.execute("""CREATE OR REPLACE MACRO clean_email(e) AS CASE
        WHEN regexp_matches(lower(trim(coalesce(e,''))), '^[a-z0-9._%+\\-]+@[a-z0-9.\\-]+\\.[a-z]{2,}$') THEN lower(trim(e)) END;""")
    con.execute("CREATE OR REPLACE MACRO clean_domain(u) AS nullif(regexp_replace(split_part(split_part(regexp_replace(lower(trim(coalesce(u,''))), '^[a-z]+://', ''), '/', 1), '?', 1), '^www\\.', ''), '');")
    # ---- lookup tables
    con.register("_freemail", pa.table({"domain": sorted(FREEMAIL)}))
    con.execute("CREATE OR REPLACE TABLE freemail AS SELECT * FROM _freemail")
    con.register("_naics", pa.table({"prefix": [r[0] for r in NAICS_MAP], "industry": [r[1] for r in NAICS_MAP],
                                     "subindustry": [r[2] for r in NAICS_MAP]}))
    con.execute("CREATE OR REPLACE TABLE naics_map AS SELECT *, length(prefix) AS plen FROM _naics")
    con.register("_tax", pa.table({"prefix": [r[0] for r in TAXONOMY_MAP], "industry": [r[1] for r in TAXONOMY_MAP],
                                   "subindustry": [r[2] for r in TAXONOMY_MAP]}))
    con.execute("CREATE OR REPLACE TABLE taxonomy_map AS SELECT *, length(prefix) AS plen FROM _tax")
    con.register("_sec", pa.table({"group": list(SEC_INDUSTRY_MAP), "industry": [v[0] for v in SEC_INDUSTRY_MAP.values()],
                                   "subindustry": [v[1] for v in SEC_INDUSTRY_MAP.values()]}))
    con.execute("CREATE OR REPLACE TABLE sec_industry_map AS SELECT * FROM _sec")
    # name keyword CASE expressions
    ind_case = "CASE " + " ".join(
        f"WHEN regexp_matches(upper(n), '{p.replace(chr(39), chr(39)*2)}') THEN '{i}'" for p, i, s in NAME_KEYWORDS) + " END"
    sub_case = "CASE " + " ".join(
        f"WHEN regexp_matches(upper(n), '{p.replace(chr(39), chr(39)*2)}') THEN " + (f"'{s}'" if s else "NULL")
        for p, i, s in NAME_KEYWORDS) + " END"
    con.execute(f"CREATE OR REPLACE MACRO name_industry(n) AS {ind_case};")
    con.execute(f"CREATE OR REPLACE MACRO name_subindustry(n) AS {sub_case};")
    return con


def register_title_map(con, titles, table="title_map", healthcare=False):
    """Classify a list of distinct raw titles in Python and register as a DuckDB table."""
    raw, norm, cls, roles = [], [], [], []
    for t in titles:
        n, c, r = classify_title(t, healthcare=healthcare)
        raw.append(t); norm.append(n); cls.append(c); roles.append(r)
    con.register("_tm", pa.table({"raw_title": raw, "normalized_title": norm, "dm_class": cls, "all_roles": roles}))
    con.execute(f"CREATE OR REPLACE TABLE {table} AS SELECT * FROM _tm")


def naics_join_sql(code_expr, alias="nm"):
    """LATERAL-free longest-prefix NAICS lookup as a correlated subquery."""
    return (f"(SELECT {{col}} FROM naics_map {alias} WHERE starts_with(regexp_replace(coalesce({code_expr},''),'[^0-9]','','g'), {alias}.prefix) "
            f"ORDER BY {alias}.plen DESC LIMIT 1)")


def project(columns, provided):
    """Build a SELECT list in canonical column order; missing columns become typed NULLs."""
    out = []
    for name, typ in columns:
        expr = provided.get(name)
        out.append(f"CAST({expr} AS {typ}) AS {name}" if expr is not None else f"CAST(NULL AS {typ}) AS {name}")
    return ",\n  ".join(out)


def write(con, sql, out_path):
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    con.execute(f"COPY ({sql}) TO '{out_path}' (FORMAT PARQUET, COMPRESSION ZSTD, ROW_GROUP_SIZE 200000)")
    n = con.execute(f"SELECT count(*) FROM read_parquet('{out_path}')").fetchone()[0]
    log_processing(out_path, n)
    return n


def log_processing(path, n, extra=None):
    ev = {"ts": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), "event": "processed",
          "output": str(Path(path).relative_to(ROOT)), "rows": n}
    if extra:
        ev.update(extra)
    with open(ROOT / "logs" / "processing_log.jsonl", "a") as f:
        f.write(json.dumps(ev) + "\n")
    print(json.dumps(ev), flush=True)


def staleness_penalty(date_expr):
    return (f"(CASE WHEN {date_expr} IS NULL THEN 15 WHEN {date_expr} < current_date - INTERVAL 5 YEAR THEN 20 "
            f"WHEN {date_expr} < current_date - INTERVAL 2 YEAR THEN 10 ELSE 0 END)")


def register_lookup(con, table, values, fn):
    """Apply fn(value)->(industry, subindustry) to distinct values in Python; register as table(key, industry, subindustry)."""
    keys, inds, subs = [], [], []
    for v in values:
        i, s = fn(v)
        keys.append(v); inds.append(i); subs.append(s)
    con.register("_lk", pa.table({"key": pa.array(keys, pa.string()), "industry": pa.array(inds, pa.string()),
                                  "subindustry": pa.array(subs, pa.string())}))
    con.execute(f"CREATE OR REPLACE TABLE {table} AS SELECT * FROM _lk")
