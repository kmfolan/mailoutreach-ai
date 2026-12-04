#!/usr/bin/env python3
"""Pennsylvania DOS "Registered Businesses in PA Current" (data.pa.gov xvd7-5r2c) -> companies + officers.

One row per business x listed party. party_type is the role filed with the Department of State and is
classified with the shared title rules:
  President / CEO / CFO / Chief ... -> c_suite      Owner / Sole Proprietor / General Partner / Managing Member -> owner
  Sole Member (single-member LLC)   -> owner        Member / Partner / Governor / Officer / Chairman -> ambiguous
  Organizer / Incorporator / Secretary / Treasurer / VP / Director / Manager / registered office -> dropped
Organizers and incorporators are never treated as owners. Street addresses are kept only for corporations,
LLCs and partnerships (fictitious-name registrations can carry a home address); city/ZIP are always kept.
Public Domain (U.S. Government Works).
"""
from pipeline_common import *
from atlas_normalize import ORG_NAME_SQL

SRC = "pa_dos_registered_businesses"
LIC = "Public Domain - U.S. Government Works (data.pa.gov). Outreach subject to CAN-SPAM/TCPA."
con = connect(threads=4, mem="8GB")
con.execute(f"""CREATE TABLE pa AS SELECT * FROM read_csv('{ROOT}/raw-data/{SRC}/pages/page_*.csv', all_varchar=true, header=true,
    union_by_name=true)""")
print("rows", con.execute("SELECT count(*) FROM pa").fetchone()[0], flush=True)
ENTITY_OK = "regexp_matches(upper(coalesce(typeofbusinessregistration,'')), '(CORPORATION|LIMITED LIABILITY|PARTNERSHIP|COOPERATIVE|PROFESSIONAL ASSOCIATION|BUSINESS TRUST)')"
con.execute(f"""CREATE TABLE biz AS SELECT filing_number, arg_max(business_name, length(business_name)) business_name,
      any_value(address_line1) a1, any_value(address_line2) a2, any_value(city) city, any_value(state) state, any_value(zip) zip,
      any_value(typeofbusinessregistration) etype, min(try_cast(creationdate AS DATE)) created, any_value(shortcountyname) county
    FROM pa WHERE business_name IS NOT NULL GROUP BY filing_number""")
comp = {
    "company_id": "hid('pa:' || filing_number)", "company_name": "proper(business_name)", "legal_company_name": "business_name",
    "industry": "name_industry(business_name)", "subindustry": "name_subindustry(business_name)",
    "industry_basis": "CASE WHEN name_industry(business_name) IS NOT NULL THEN 'company_name_keywords' END",
    "year_established": "year(created)", "hq_city": "proper(city)", "hq_state": "coalesce(state, 'PA')", "hq_zip": "zip5(zip)",
    "country": "'US'", "business_address": f"CASE WHEN {ENTITY_OK.replace('typeofbusinessregistration', 'etype')} THEN concat_ws(', ', a1, a2) END",
    "entity_type": "etype", "status": "'registered (current)'", "source_provider": "'Pennsylvania Department of State'",
    "source_id": f"'{SRC}'", "source_record_id": "filing_number",
    "source_url": "'https://file.dos.pa.gov/search/business?filingNumber=' || filing_number", "source_publication_date": "created",
    "licensing_restrictions": f"'{LIC}'", "date_acquired": f"DATE '{TODAY}'", "last_updated": f"DATE '{TODAY}'",
}
n_comp = write(con, f"SELECT {project(COMPANY_COLUMNS, comp)} FROM biz", ROOT / f"processed-data/{SRC}/companies.parquet")
print("companies", n_comp, flush=True)

con.execute(f"""CREATE TABLE ppl AS SELECT p.filing_number, trim(p.party_type) party, trim(p.first_name) fn, trim(p.middle_name) mn,
      trim(p.last_name) ln FROM pa p
    WHERE p.party_type IS NOT NULL AND p.last_name IS NOT NULL AND p.first_name IS NOT NULL
      AND NOT regexp_matches(upper(p.last_name || ' ' || p.first_name), '{ORG_NAME_SQL}')
    QUALIFY row_number() OVER (PARTITION BY p.filing_number, upper(p.first_name), upper(p.last_name), upper(trim(p.party_type))) = 1""")
titles = [r[0] for r in con.execute("SELECT DISTINCT party FROM ppl").fetchall()]
register_title_map(con, titles)
con.execute("""CREATE TABLE ppl2 AS SELECT p.*, CASE WHEN upper(party) IN ('SOLE MEMBER','SOLE OWNER') THEN 'owner'
        WHEN t.dm_class IN ('owner','founder','c_suite','ambiguous') THEN t.dm_class ELSE 'drop' END cls,
      CASE WHEN upper(party) IN ('SOLE MEMBER','SOLE OWNER') THEN 'Owner' ELSE t.normalized_title END nt,
      CASE WHEN upper(party) IN ('SOLE MEMBER','SOLE OWNER') THEN 'owner' ELSE t.all_roles END roles
    FROM ppl p LEFT JOIN title_map t ON t.raw_title = p.party""")
ct = {k: v for k, v in comp.items() if k in {c for c, _ in CONTACT_COLUMNS}}
ct.update({
    "contact_id": "hid(lower(fn || '|' || ln || '|pa:' || filing_number))", "first_name": "proper(fn)", "last_name": "proper(ln)",
    "full_name": "proper(concat_ws(' ', fn, mn, ln))", "original_job_title": "party",
    "normalized_job_title": "CASE WHEN cls <> 'ambiguous' THEN nt END", "all_roles": "CASE WHEN cls <> 'ambiguous' THEN roles END",
    "decision_maker_class": "cls",
    "ambiguity_reason": "CASE WHEN cls = 'ambiguous' THEN 'PA DOS party role \"' || party || '\" does not establish ownership or a C-suite role' END",
    "source_record_id": "filing_number || ':' || party", "employment_verification_status": "'source_attested:pa_dos_current_registration'",
    "email_verification_status": "'not_checked'", "suppression_status": "'none'",
    "confidence_score": f"CASE WHEN cls IN ('owner','founder','c_suite') THEN 70 ELSE 40 END - {staleness_penalty('created')}",
    "notes": "'Party listed on a current Pennsylvania DOS registration (role filed: ' || party || '). Filing date ' || coalesce(created::VARCHAR, 'unknown') || '.'",
})
n = write(con, f"SELECT {project(CONTACT_COLUMNS, ct)} FROM ppl2 JOIN biz USING (filing_number) WHERE cls <> 'drop'",
          ROOT / f"processed-data/{SRC}/contacts.parquet")
by = dict(con.execute(f"SELECT decision_maker_class, count(*) FROM read_parquet('{ROOT}/processed-data/{SRC}/contacts.parquet') GROUP BY 1").fetchall())
log_processing(ROOT / f"processed-data/{SRC}/contacts.parquet", n, {"companies": n_comp, "by_class": by})
print("contacts", n, by)
