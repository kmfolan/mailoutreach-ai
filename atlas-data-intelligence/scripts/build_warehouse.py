#!/usr/bin/env python3
"""Materialize warehouse/atlas.duckdb (the query store behind the API and MCP server).

Tables
  contacts          every person record (owner/founder/c_suite/ambiguous), US + international
  executives        qualifying decision-makers only (owner/founder/c_suite), not suppressed
  companies         golden US companies + UK Companies House + GLEIF international
  source_inventory  one row per source with license, freshness and warehouse row counts
  meta_stats        JSON blob of headline statistics
The DuckDB file is rebuilt atomically (build to .tmp, then rename).
"""
import glob, json, os
from pipeline_common import *

P = ROOT / "processed-data"
tmp = ROOT / "warehouse" / "atlas.duckdb.tmp"
final = ROOT / "warehouse" / "atlas.duckdb"
INV_ONLY = "--inventory-only" in sys.argv   # refresh source_inventory + meta_stats in the existing warehouse
if INV_ONLY:
    con = duckdb.connect(str(final))
    con.execute("DROP TABLE IF EXISTS source_inventory; DROP TABLE IF EXISTS meta_stats")
else:
    tmp.unlink(missing_ok=True)
    con = duckdb.connect(str(tmp))
    con.execute(f"SET threads={os.environ.get('ATLAS_THREADS', 4)}; SET memory_limit='{os.environ.get('ATLAS_MEM', '9GB')}'; SET preserve_insertion_order=false;")
    con.execute(f"SET temp_directory='{ROOT / 'warehouse' / 'duckdb_tmp'}'; SET max_temp_directory_size='{os.environ.get('ATLAS_MAX_TEMP', '20GB')}'")
    from pipeline_common import LEGAL_SUFFIXES
    con.execute(f"""CREATE MACRO name_key_fn(s) AS nullif(trim(regexp_replace(regexp_replace(regexp_replace(upper(coalesce(s,'')), '&', ' AND ', 'g'),
                 '[^A-Z0-9 ]', ' ', 'g'), '\\b({LEGAL_SUFFIXES})\\b', ' ', 'g')), '')""")
    EMP = "try_cast(regexp_extract(employee_count, '(\\d+)', 1) AS INTEGER)"

    uk = ROOT / "international-data/uk_psc_owners.parquet"
    con.execute(f"""CREATE TABLE contacts AS
      SELECT * EXCLUDE (company_id, master_company_id), master_company_id AS company_id, company_id AS source_company_id
      FROM read_parquet('{P}/master_contacts_all.parquet')""")
    if uk.exists():
        con.execute(f"""INSERT INTO contacts BY NAME SELECT *, [source_id] AS source_ids, [source_id || ':' || source_record_id] AS sources,
                        1 AS source_count, original_job_title AS all_titles FROM read_parquet('{uk}')""")
    con.execute(f"ALTER TABLE contacts ADD COLUMN employee_count_num INTEGER; UPDATE contacts SET employee_count_num = {EMP}")
    con.execute("""CREATE TABLE executives AS SELECT * FROM contacts
                   WHERE decision_maker_class IN ('owner','founder','c_suite') AND coalesce(suppression_status,'none') <> 'suppressed'""")

    parts = [f"SELECT * EXCLUDE (master_company_id, source_ids), master_company_id AS company_id, source_ids FROM read_parquet('{P}/master_companies.parquet')"]
    for f in ["international-data/uk_companies.parquet", "international-data/gleif_international_companies.parquet"]:
        if (ROOT / f).exists():
            parts.append(f"SELECT *, [source_id] AS source_ids, [source_id || ':' || source_record_id] AS sources, 1 AS source_count, "
                         f"source_provider AS source_providers FROM read_parquet('{ROOT / f}')")
    con.execute(f"CREATE TABLE companies AS {' UNION ALL BY NAME '.join(parts)}")
    con.execute(f"""ALTER TABLE companies ADD COLUMN employee_count_num INTEGER; ALTER TABLE companies ADD COLUMN name_key VARCHAR;
                   ALTER TABLE companies ADD COLUMN executive_count INTEGER;
                   UPDATE companies SET employee_count_num = {EMP}, name_key = name_key_fn(company_name);""")
    con.execute("""UPDATE companies c SET executive_count = e.n FROM (SELECT company_id, count(*) n FROM executives GROUP BY 1) e
                   WHERE e.company_id = c.company_id""")
    con.execute("UPDATE companies SET executive_count = 0 WHERE executive_count IS NULL")
    for t, c in [("contacts", "contact_id"), ("contacts", "company_id"), ("executives", "contact_id"), ("executives", "company_id"),
                 ("companies", "company_id"), ("companies", "company_domain"), ("companies", "name_key")]:
        con.execute(f"CREATE INDEX idx_{t}_{c} ON {t}({c})")
    # NAICS 2022 reference (process_naics.py): codes, 2022->2017 concordance, index entries
    for t in ["naics_2022", "naics_2022_to_2017", "naics_2022_index"]:
        if (P / "reference" / f"{t}.parquet").exists():
            con.execute(f"CREATE TABLE {t} AS SELECT * FROM read_parquet('{P / 'reference' / (t + '.parquet')}')")

# ---- source inventory
reg = {s["id"]: s for s in json.loads((ROOT / "scripts/sources.json").read_text())["sources"]}
rows = []
counts = dict(con.execute("SELECT s, count(*) FROM (SELECT unnest(source_ids) s FROM contacts) GROUP BY 1").fetchall())
ccounts = dict(con.execute("SELECT s, count(*) FROM (SELECT unnest(source_ids) s FROM companies) GROUP BY 1").fetchall())
qcounts = dict(con.execute("""SELECT s, count(*) FROM (SELECT unnest(source_ids) s FROM contacts      -- exportable only
                              WHERE decision_maker_class IN ('owner','founder','c_suite') AND coalesce(suppression_status,'none') = 'none') GROUP BY 1""").fetchall())
ecounts = dict(con.execute("SELECT s, count(*) FROM (SELECT unnest(source_ids) s FROM contacts WHERE business_email IS NOT NULL) GROUP BY 1").fetchall())
acq = [json.loads(l) for l in open(ROOT / "logs/acquisition_log.jsonl")]
for sid, s in reg.items():
    ev = [e for e in acq if e.get("source") == sid]
    dl = [e for e in ev if e.get("status") == "downloaded"]
    # a later 'partial_not_processed' event withdraws earlier downloads (e.g. a transfer that was cut off mid-file)
    partial_ts = max((e["ts"] for e in ev if e.get("status") == "partial_not_processed"), default=None)
    if partial_ts:
        dl = [e for e in dl if e["ts"] > partial_ts]
    paged = [e for e in dl if "expected_rows" in e and e.get("source") == sid]
    if paged:   # Socrata: earlier truncated bulk exports were discarded; only the count-verified paged download counts
        cur = [max(paged, key=lambda e: e["ts"])]
    else:       # multi-file sources: latest download per file
        byfile = {}
        for e in dl:
            if e.get("source") == sid:
                byfile[e.get("file")] = max(byfile.get(e.get("file"), e), e, key=lambda x: x["ts"])
        cur = list(byfile.values())
    last = max((e["ts"] for e in dl), default=None)
    size = sum(e.get("bytes", 0) for e in cur)
    unavailable = sorted({e.get("url") for e in ev if e.get("status") == "unavailable" and e.get("source") == sid})
    rows.append({"source_id": sid, "name": s.get("name"), "provider": s.get("provider"), "url": s.get("url") or s.get("url_template"),
                 "landing_page": s.get("landing_page"), "license": s.get("license") or s.get("reason"), "refresh": s.get("refresh"),
                 "enabled": s.get("enabled"), "status": "downloaded" if dl else "partial (not processed)" if partial_ts else ("processed (raw files under another source id)" if counts.get(sid) or ccounts.get(sid)
                                                    else "not_attempted" if not s.get("enabled") else "unavailable/pending"),
                 "files_downloaded": len(cur), "bytes_downloaded": size, "rows_downloaded": sum(e.get("rows", 0) for e in cur) or None,
                 "last_downloaded": last[:10] if last else None, "source_publication_date": None,
                 "rows_in_warehouse": counts.get(sid, 0) + ccounts.get(sid, 0),
                 "contacts_in_warehouse": counts.get(sid, 0), "companies_in_warehouse": ccounts.get(sid, 0),
                 "unique_companies": ccounts.get(sid, 0), "qualifying_executives": qcounts.get(sid, 0), "business_email_count": ecounts.get(sid, 0),
                 "industry": s.get("industry"), "geography": s.get("geography"), "format": s.get("format"), "cost": s.get("cost", "free"),
                 "commercial_permissions": s.get("commercial_permissions") or s.get("license"), "blockers": s.get("blockers"),
                 "contains_people": s.get("contains_people"), "people_fields": s.get("people_fields"),
                 "unavailable_reason": s.get("reason") or (f"HTTP 404 (not yet published): {', '.join(u.rsplit('/',1)[-1] for u in unavailable)}" if unavailable else None)})
import pyarrow as pa
con.register("_inv", pa.Table.from_pylist(rows))
con.execute("CREATE TABLE source_inventory AS SELECT *, date_diff('day', try_cast(last_downloaded AS DATE), current_date) AS days_since_download FROM _inv")

# ---- stats
def one(sql):
    return con.execute(sql).fetchone()[0]
stats = {
    "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
    "companies_total": one("SELECT count(*) FROM companies"),
    "companies_us": one("SELECT count(*) FROM companies WHERE country='US'"),
    "companies_us_with_website": one("SELECT count(*) FROM companies WHERE country='US' AND company_domain IS NOT NULL"),
    "companies_with_identified_executive": one("SELECT count(*) FROM companies WHERE executive_count > 0"),
    "contacts_total": one("SELECT count(*) FROM contacts"),
    "decision_makers_total": one("SELECT count(*) FROM executives"),
    "decision_makers_us": one("SELECT count(*) FROM executives WHERE country='US'"),
    "decision_makers_us_exportable": one("SELECT count(*) FROM executives WHERE country='US' AND coalesce(suppression_status,'none') = 'none'"),
    "held_for_legal_review": one("SELECT count(*) FROM contacts WHERE suppression_status = 'hold_legal_review'"),
    "decision_makers_international": one("SELECT count(*) FROM executives WHERE coalesce(country,'')<>'US'"),
    "owners": one("SELECT count(*) FROM executives WHERE decision_maker_class='owner'"),
    "founders": one("SELECT count(*) FROM executives WHERE decision_maker_class='founder'"),
    "c_suite": one("SELECT count(*) FROM executives WHERE decision_maker_class='c_suite'"),
    "ambiguous_roles": one("SELECT count(*) FROM contacts WHERE decision_maker_class='ambiguous'"),
    "executives_with_business_email": one("SELECT count(*) FROM executives WHERE business_email IS NOT NULL"),
    "executives_with_verified_email": one("SELECT count(*) FROM executives WHERE email_verification_status IN ('verified','deliverable')"),
    "executives_with_company_email": one("SELECT count(*) FROM executives WHERE company_email IS NOT NULL"),
    "executives_with_company_domain": one("SELECT count(*) FROM executives WHERE company_domain IS NOT NULL"),
    "executives_with_business_phone": one("SELECT count(*) FROM executives WHERE business_telephone IS NOT NULL"),
    "executives_multi_source": one("SELECT count(*) FROM executives WHERE len(source_ids) > 1"),
    "by_class": dict(con.execute("SELECT decision_maker_class, count(*) FROM contacts GROUP BY 1").fetchall()),
    "by_normalized_title_top": dict(con.execute("SELECT normalized_job_title, count(*) FROM executives GROUP BY 1 ORDER BY 2 DESC LIMIT 30").fetchall()),
    "by_industry_us": dict(con.execute("SELECT coalesce(industry,'Unclassified'), count(*) FROM executives WHERE country='US' GROUP BY 1 ORDER BY 2 DESC").fetchall()),
    "by_state": dict(con.execute("SELECT hq_state, count(*) FROM executives WHERE country='US' AND hq_state IS NOT NULL GROUP BY 1 ORDER BY 2 DESC").fetchall()),
    "by_source_contacts": dict(con.execute("SELECT s, count(*) FROM (SELECT unnest(source_ids) s FROM contacts) GROUP BY 1 ORDER BY 2 DESC").fetchall()),
    "by_country_executives_top": dict(con.execute("SELECT country, count(*) FROM executives GROUP BY 1 ORDER BY 2 DESC LIMIT 15").fetchall()),
}
stats.update(json.loads((ROOT / "logs/master_build_stats.json").read_text()))
con.execute("CREATE TABLE meta_stats AS SELECT ? AS stats_json", [json.dumps(stats, default=int)])
con.close()
if not INV_ONLY:
    os.replace(tmp, final)
(ROOT / "logs" / "warehouse_stats.json").write_text(json.dumps(stats, indent=2, default=int))
print(json.dumps({k: v for k, v in stats.items() if not isinstance(v, dict)}, indent=2, default=int))
