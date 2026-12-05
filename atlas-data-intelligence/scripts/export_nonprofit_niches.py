#!/usr/bin/env python3
"""Nonprofit niche exports (P1 item 6) from the exportable executive master.

Executives whose record includes an IRS Form 990 source (officers named on the return; each record states the tax
year it reflects), split by the organization's NTEE code and 501(c) subsection:
  Private schools, Educational organizations, Healthcare nonprofits, Associations (trade/professional associations,
  business leagues and chambers), All nonprofits.
Writes nonprofit-exports/<niche>.csv[.gz] and nonprofit-exports/niche_counts.csv. Niches are not exclusive.
"""
import os, re
from pathlib import Path
import duckdb

ROOT = Path(__file__).resolve().parent.parent
P = ROOT / "processed-data"
OUT = ROOT / "nonprofit-exports"
NTEE = "coalesce(regexp_extract(e.industry_basis, 'irs_ntee:([A-Z0-9]+)', 1), regexp_extract(c.industry_basis, 'irs_ntee:([A-Z0-9]+)', 1), '')"
NICHES = {
    "Private schools": "(industry = 'Private schools' OR regexp_matches(ntee, '^B2[0-9]'))",
    "Educational organizations": "(industry IN ('Education', 'Private schools') OR starts_with(ntee, 'B'))",
    "Healthcare nonprofits": "(industry IN ('Healthcare organizations', 'Medical practices') OR regexp_matches(ntee, '^[EFGH]'))",
    "Associations (trade, professional, business leagues, chambers)":
        "(entity_type LIKE '%501(c)(06)%' OR regexp_matches(ntee, '^[A-Z][0-9]?03') OR starts_with(ntee, 'S41'))",
    "All nonprofits": "TRUE",
}
con = duckdb.connect()
con.execute(f"SET memory_limit='{os.environ.get('ATLAS_MEM', '6GB')}'; SET threads={os.environ.get('ATLAS_THREADS', 4)}")
con.execute(f"""CREATE TABLE np AS SELECT e.*, c.entity_type, {NTEE} AS ntee
    FROM read_parquet('{P}/master_executives.parquet') e
    LEFT JOIN (SELECT master_company_id, entity_type, industry_basis FROM read_parquet('{P}/master_companies.parquet')) c
      ON c.master_company_id = e.company_id
    WHERE e.source_ids LIKE '%irs_990%' AND coalesce(e.suppression_status, 'none') = 'none'""")
OUT.mkdir(exist_ok=True)
for f in OUT.glob("*.csv*"):
    f.unlink()
rows = []
for name, cond in NICHES.items():
    n = con.execute(f"SELECT count(*) FROM np WHERE {cond}").fetchone()[0]
    fn = re.sub(r"[^A-Za-z0-9]+", "_", name.split(" (")[0]).strip("_")
    path = OUT / (fn + (".csv.gz" if n >= 100000 else ".csv"))
    con.execute(f"COPY (SELECT * FROM np WHERE {cond} ORDER BY hq_state, company_name, last_name) TO '{path}' (HEADER)")
    rows.append((name, path.name, n, con.execute(f"SELECT count(DISTINCT company_id) FROM np WHERE {cond}").fetchone()[0]))
    print(f"{name}: {n:,}", flush=True)
con.execute("CREATE TABLE s (niche VARCHAR, file VARCHAR, executives BIGINT, organizations BIGINT)")
con.executemany("INSERT INTO s VALUES (?,?,?,?)", rows)
con.execute(f"COPY s TO '{OUT}/niche_counts.csv' (HEADER)")
