#!/usr/bin/env python3
"""Previously collected Atlas records -> standardized companies (consolidation, P7).

Input: raw-data/atlas_reports_existing/clients_by_domain.csv, a read-only extract of the atlas-reports
Supabase table public.clients (137 rows -> 91 distinct domains after removing Atlas's own site). Rows are
companies Atlas already researched (is_prospect) or serves (is_client). Contact e-mails stored there have no
name or title attached, so no contact rows are created; existing clients are added to the suppression list
(domain) so they are never cold-prospected. atlas-crm leads are encrypted at rest and belong to client
tenants; they were counted, not read or imported.
"""
from pipeline_common import *

SRC = "atlas_reports_existing"
con = connect()
con.execute(f"CREATE TABLE a AS SELECT * FROM read_csv('{ROOT}/raw-data/{SRC}/clients_by_domain.csv', header=true, all_varchar=true)")
comp = {
    "company_id": "hid('atlas:' || domain)", "company_name": "name", "legal_company_name": "NULL",
    "company_website": "'https://' || domain", "company_domain": "clean_domain(domain)",
    "industry": "name_industry(name)", "subindustry": "name_subindustry(name)",
    "industry_basis": "CASE WHEN name_industry(name) IS NOT NULL THEN 'company_name_keywords' END",
    "hq_city": "nullif(trim(split_part(city, ',', 1)), '')",
    "hq_state": "NULL", "country": "CASE WHEN city ILIKE '%United Kingdom%' THEN 'GB' END",
    "status": "CASE WHEN is_client = 'true' THEN 'existing Atlas client (suppressed)' ELSE 'Atlas prospect (first seen ' || first_seen || ')' END",
    "source_provider": "'Atlas Reports (internal Supabase, read-only extract)'", "source_id": f"'{SRC}'",
    "source_record_id": "domain", "source_url": "NULL", "source_publication_date": "try_cast(first_seen AS DATE)",
    "licensing_restrictions": "'Internal Atlas data - internal use only'",
    "date_acquired": f"DATE '{TODAY}'", "last_updated": f"DATE '{TODAY}'",
}
n = write(con, f"SELECT {project(COMPANY_COLUMNS, comp)} FROM a", ROOT / f"processed-data/{SRC}/companies.parquet")
log_processing(ROOT / f"processed-data/{SRC}/companies.parquet", n, {"clients_suppressed": con.execute("SELECT count(*) FROM a WHERE is_client='true'").fetchone()[0]})
print("companies", n)
