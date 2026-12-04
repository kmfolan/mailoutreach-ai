#!/usr/bin/env python3
"""Healthcare niche exports (P1 item 7) from the exportable executive master.

Reads processed-data/master_executives.parquet (owners/founders/C-suite only; suppressed and held records already
excluded) and writes healthcare-exports/<niche>.csv[.gz] plus healthcare-exports/niche_counts.csv.

Niches come from the NUCC taxonomy code that CMS publishes for the provider (industry_basis 'nppes_taxonomy:<code>')
and from the location count of the organization. They are not exclusive: a dermatology group with 5 locations is in
both 'Dermatology' and 'Multi-location healthcare organizations'. An NPPES authorized official is an executive only
when the filed title says so; the official is never assumed to be the owner (that is decided in process_nppes.py).

'Dental service organizations (DSO candidates)' are dental organizations with 3+ practice locations. NPPES does not
say whether an organization is a DSO, so the file is named as candidates.
"""
import os, re
from pathlib import Path
import duckdb

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "processed-data/master_executives.parquet"
OUT = ROOT / "healthcare-exports"
TAX = "regexp_extract(industry_basis, 'nppes_taxonomy:([0-9A-Z]+)', 1)"
MULTI = "locations >= 3"

def anyp(*prefixes):
    return "(" + " OR ".join(f"starts_with({TAX}, '{p}')" for p in prefixes) + ")"

DENTAL = f"({anyp('122', '1223', '1224', '1225', '1226', '261QD0000X') } OR industry = 'Dental practices')"
NICHES = {
    "Dental practices": DENTAL,
    "Orthodontics": anyp("1223X0400X"),
    "Dental service organizations (DSO candidates)": f"{DENTAL} AND company_name IS NOT NULL AND {MULTI}",
    "Medical practices (primary care)": anyp("207Q", "207R00000X", "208D", "208000000X", "261QP2300X", "261QF0400X"),
    "Dermatology": anyp("207N"),
    "Plastic surgery": anyp("2082", "261QA1903X"),
    "Physical therapy": f"({anyp('2251', '261QP2000X')} OR subindustry = 'Physical/occupational therapy')",
    "Behavioral health": f"({anyp('101Y', '103', '104', '106', '2084P', '261QM08', '261QM28', '261QR0405X', '323P', '320', '3245')} "
                         f"OR subindustry = 'Behavioral health')",
    # organization-level (an NPPES organization, not a sole proprietor) group practices, clinics and centers
    "Healthcare groups (organization-level group practices, clinics and centers)":
        f"(company_name IS NOT NULL AND {anyp('1932', '1934', '261Q', '207', '208')})",
    "Medical laboratories": f"({anyp('291U', '293D')} OR subindustry IN ('Laboratories', 'Medical laboratories'))",
    "Specialty practices (physician specialists)": f"(({anyp('207', '208')}) AND NOT {anyp('207Q', '207R00000X', '208D', '208000000X')})",
    "Multi-location healthcare organizations": f"(({TAX} <> '' OR industry IN ('Medical practices', 'Healthcare organizations', 'Dental practices')) "
                                               f"AND company_name IS NOT NULL AND {MULTI})",
}

con = duckdb.connect()
con.execute(f"SET memory_limit='{os.environ.get('ATLAS_MEM', '6GB')}'; SET threads={os.environ.get('ATLAS_THREADS', 4)}")
con.execute(f"CREATE TABLE hc AS SELECT *, {TAX} AS nucc_taxonomy FROM read_parquet('{SRC}') "
            f"WHERE country = 'US' AND coalesce(suppression_status, 'none') = 'none' "
            f"AND (industry_basis LIKE 'nppes_taxonomy:%' OR industry IN ('Medical practices','Healthcare organizations','Dental practices'))")
# locations: the larger of (a) locations sharing the company's web domain and (b) distinct organizations (NPIs at different
# master companies) with the same normalized organization name AND the same authorized official. (b) is how a group
# practice shows up in NPPES: one NPI per site, same legal name, same official.
con.execute("""CREATE TABLE hc2 AS SELECT *, greatest(coalesce(number_of_locations, 1),
        CASE WHEN company_name IS NOT NULL THEN count(DISTINCT company_id) OVER (PARTITION BY
             regexp_replace(upper(coalesce(legal_company_name, company_name)), '[^A-Z0-9]', '', 'g'), lower(first_name), lower(last_name)) ELSE 1 END) AS locations
    FROM hc""")
con.execute("DROP TABLE hc; ALTER TABLE hc2 RENAME TO hc")
OUT.mkdir(exist_ok=True)
for f in OUT.glob("*.csv*"):
    f.unlink()
rows = []
for name, cond in NICHES.items():
    n = con.execute(f"SELECT count(*) FROM hc WHERE {cond}").fetchone()[0]
    fn = re.sub(r"[^A-Za-z0-9]+", "_", name.replace("(DSO candidates)", "DSO candidates").split(" (")[0]).strip("_")
    path = OUT / (fn + (".csv.gz" if n >= 100000 else ".csv"))
    con.execute(f"COPY (SELECT * FROM hc WHERE {cond} ORDER BY hq_state, company_name, last_name) TO '{path}' (HEADER)")
    by = dict(con.execute(f"SELECT decision_maker_class, count(*) FROM hc WHERE {cond} GROUP BY 1").fetchall())
    rows.append((name, path.name, n, by.get("owner", 0), by.get("c_suite", 0), by.get("founder", 0),
                 con.execute(f"SELECT count(DISTINCT company_id) FROM hc WHERE {cond}").fetchone()[0]))
    print(f"{name}: {n:,}", flush=True)
con.execute("CREATE TABLE s (niche VARCHAR, file VARCHAR, executives BIGINT, owners BIGINT, c_suite BIGINT, founders BIGINT, companies BIGINT)")
con.executemany("INSERT INTO s VALUES (?,?,?,?,?,?,?)", rows)
con.execute(f"COPY s TO '{OUT}/niche_counts.csv' (HEADER)")
