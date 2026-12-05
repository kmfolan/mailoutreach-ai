#!/usr/bin/env python3
"""Colorado Secretary of State - persons associated with charitable organizations, paid solicitors and professional
fundraising consultants (data.colorado.gov mr4v-jz8u, Public Domain) -> companies + officers.

The dataset holds every registration document an entity has filed, so only people on each entity's LATEST document
are treated as current; the filing year (first 4 digits of the document id) is recorded on every record.
Titles (shared rules, plus nonprofit caution):
  CEO / CFO / COO / Chief ... / Founder / Owner  -> executive class from the shared title rules
  Charitable organization "President" or "Executive Director" without a chief/CEO title -> AMBIGUOUS: Colorado
    publishes no compensation or hours, so a paid chief executive cannot be told apart from a volunteer board officer
    (the IRS 990 source does make that distinction; a person on both is merged and keeps the 990 class).
  Board / Chair / Director / Trustee / Treasurer / Secretary / Custodian / VP / registered agent -> not imported.
Organization location: IRS EO Business Master File address matched by EIN; otherwise a business address on the filing.
Privacy: the personal mailing address columns were never downloaded. The source says phone is blank when the address
is personal, so an address and phone are kept only on rows that carry a phone (a business address).
"""
from pipeline_common import *
from atlas_normalize import ORG_NAME_SQL

SRC = "co_charity_persons"
LIC = "Public Domain (Colorado Department of State, data.colorado.gov). Outreach subject to CAN-SPAM/TCPA and Colorado law."
con = connect(threads=4, mem="6GB")
con.execute(f"""CREATE TABLE raw AS SELECT * FROM read_csv('{ROOT}/raw-data/{SRC}/pages/page_*.csv', all_varchar=true, header=true,
    union_by_name=true)""")
print("rows", con.execute("SELECT count(*) FROM raw").fetchone()[0], flush=True)
con.execute("""CREATE TABLE cur AS SELECT r.* FROM raw r JOIN (SELECT entityid, max(try_cast(documentid AS BIGINT)) d FROM raw GROUP BY 1) l
               ON l.entityid = r.entityid AND try_cast(r.documentid AS BIGINT) = l.d""")
# entity location = most common business address (rows with a phone) on the latest document
con.execute("""CREATE TABLE ent AS SELECT entityid, any_value(entitytype) etype, arg_max(name, length(name)) name, any_value(fein) fein,
      max(documentid) doc, left(max(documentid), 4)::INT doc_year,
      mode(CASE WHEN nullif(trim(phone), '') IS NOT NULL THEN principalcity END) city,
      mode(CASE WHEN nullif(trim(phone), '') IS NOT NULL THEN principalstate END) st,
      mode(CASE WHEN nullif(trim(phone), '') IS NOT NULL THEN principalzipcode END) zip,
      mode(CASE WHEN nullif(trim(phone), '') IS NOT NULL THEN principaladdress END) addr,
      mode(nullif(trim(phone), '')) phone
    FROM cur GROUP BY entityid""")
# Organization address from the IRS Exempt Organizations Business Master File by EIN (the organization's own address).
# The BMF "in care of" name (ICO) can be a person and is not used.
con.execute(f"""CREATE TABLE bmf AS SELECT EIN, any_value(STREET) street, any_value(CITY) city, any_value(STATE) st, any_value(ZIP) zip
               FROM read_csv('{ROOT}/raw-data/irs_eo_bmf/eo*.csv', all_varchar=true, header=true, union_by_name=true) GROUP BY EIN""")
con.execute("""CREATE TABLE ent2 AS SELECT e.* REPLACE (coalesce(b.city, e.city) AS city, coalesce(b.st, e.st) AS st,
                 coalesce(b.zip, e.zip) AS zip, coalesce(b.street, e.addr) AS addr), b.EIN IS NOT NULL AS bmf_match
               FROM ent e LEFT JOIN bmf b ON b.EIN = regexp_replace(coalesce(e.fein, ''), '[^0-9]', '', 'g')""")
con.execute("DROP TABLE ent; ALTER TABLE ent2 RENAME TO ent")
print("entities with IRS BMF address:", con.execute("SELECT count(*) FILTER (bmf_match), count(*) FROM ent").fetchone(), flush=True)
IND = """CASE WHEN etype = 'Charitable Organization' THEN coalesce(name_industry(name), 'Nonprofits')
              ELSE 'Professional services' END"""
comp = {
    "company_id": "hid('cochar:' || entityid)", "company_name": "proper(name)", "legal_company_name": "name",
    "industry": IND, "subindustry": "CASE WHEN etype = 'Charitable Organization' THEN coalesce(name_subindustry(name), 'Charitable organizations') ELSE 'Fundraising (' || lower(etype) || ')' END",
    "industry_basis": "'co_charity_registration:' || etype", "hq_city": "proper(city)", "hq_state": "upper(st)", "hq_zip": "zip5(zip)",
    "country": "'US'", "business_address": "addr", "business_telephone": "phone10(phone)", "entity_type": "etype",
    "status": "'registered with Colorado Division of Charities (latest document ' || doc || ')'",
    "source_provider": "'Colorado Department of State, Division of Charities'", "source_id": f"'{SRC}'", "source_record_id": "entityid",
    "source_url": "'https://www.coloradosos.gov/ccsa/CharitableSearchCriteria.do (entity ' || entityid || ')'",
    "source_publication_date": "make_date(doc_year, 12, 31)", "licensing_restrictions": f"'{LIC}'",
    "date_acquired": f"DATE '{TODAY}'", "last_updated": f"DATE '{TODAY}'",
}
n_comp = write(con, f"SELECT {project(COMPANY_COLUMNS, comp)} FROM ent", ROOT / f"processed-data/{SRC}/companies.parquet")
print("companies", n_comp, flush=True)

con.execute(f"""CREATE TABLE ppl AS SELECT c.entityid AS p_entityid, c.documentid AS p_doc, c.entitytype AS p_etype, c.firstname,
      c.middlename, c.lastname, c.phone AS p_phone, trim(c.title) t, upper(trim(c.title)) ut FROM cur c
    WHERE nullif(trim(c.lastname), '') IS NOT NULL AND nullif(trim(c.firstname), '') IS NOT NULL AND nullif(trim(c.businessname), '') IS NULL
      AND coalesce(c.persontype, '') <> 'REGAGNT' AND nullif(trim(c.title), '') IS NOT NULL
      AND NOT regexp_matches(upper(c.lastname || ' ' || c.firstname), '{ORG_NAME_SQL}')
    QUALIFY row_number() OVER (PARTITION BY c.entityid, upper(c.firstname), upper(c.lastname), upper(trim(c.title))) = 1""")
register_title_map(con, [r[0] for r in con.execute("SELECT DISTINCT t FROM ppl").fetchall()])
EXEC_WORD = r"\b(CEO|CHIEF|C\.?E\.?O|CFO|COO|FOUNDER|CO-?FOUNDER|OWNER)\b"
con.execute(rf"""CREATE TABLE ppl2 AS SELECT p.*,
      CASE WHEN regexp_matches(ut, '\bBOARD\b|\bCHAIR|\bTRUSTEE\b|\bDIRECTOR\b|\bTREASURER\b|\bSECRETARY\b|\bCUSTODIAN\b|\bAGENT\b|\bVICE\b')
                AND NOT regexp_matches(ut, '{EXEC_WORD}|\bEXEC(UTIVE)?\s*DIR') THEN 'drop'
           WHEN p.p_etype = 'Charitable Organization' AND regexp_matches(ut, '\bPRESIDENT\b|\bEXEC(UTIVE)?\s*DIR')
                AND NOT regexp_matches(ut, '{EXEC_WORD}') THEN 'np_ambiguous'
           WHEN t.dm_class IN ('owner','founder','c_suite','ambiguous') THEN t.dm_class ELSE 'drop' END cls,
      t.normalized_title nt, t.all_roles roles
    FROM ppl p LEFT JOIN title_map t ON t.raw_title = p.t""")
con.execute("UPDATE ppl2 SET cls = 'ambiguous' WHERE cls = 'np_ambiguous'")
con.execute("""ALTER TABLE ppl2 ADD COLUMN np_flag BOOLEAN; UPDATE ppl2 SET np_flag = p_etype = 'Charitable Organization'
               AND regexp_matches(ut, '\\bPRESIDENT\\b|\\bEXEC(UTIVE)?\\s*DIR') AND NOT regexp_matches(ut, '\\b(CEO|CHIEF|C\\.?E\\.?O|CFO|COO|FOUNDER|CO-?FOUNDER|OWNER)\\b')""")
ct = {k: v for k, v in comp.items() if k in {c for c, _ in CONTACT_COLUMNS}}
ct.update({
    "contact_id": "hid(lower(firstname || '|' || lastname || '|cochar:' || p_entityid))", "first_name": "proper(firstname)",
    "last_name": "proper(lastname)", "full_name": "proper(concat_ws(' ', firstname, middlename, lastname))",
    "original_job_title": "t", "normalized_job_title": "CASE WHEN cls <> 'ambiguous' THEN nt END",
    "all_roles": "CASE WHEN cls <> 'ambiguous' THEN roles END", "decision_maker_class": "cls",
    "ambiguity_reason": """CASE WHEN cls = 'ambiguous' AND np_flag THEN 'Nonprofit ' || lower(t) || ': Colorado publishes no compensation or hours, so a paid chief executive cannot be distinguished from a volunteer board officer'
                               WHEN cls = 'ambiguous' THEN 'Title \"' || t || '\" does not establish ownership or a C-suite role' END""",
    "business_telephone": "CASE WHEN nullif(trim(p_phone), '') IS NOT NULL THEN phone10(p_phone) END",
    "business_address": "NULL", "source_record_id": "p_doc || ':' || p_entityid || ':' || upper(lastname) || ':' || upper(t)",
    "employment_verification_status": "'source_attested:co_charity_registration_' || left(p_doc, 4)",
    "email_verification_status": "'not_checked'", "suppression_status": "'none'",
    "confidence_score": "CASE WHEN cls IN ('owner','founder','c_suite') THEN 65 ELSE 40 END - CASE WHEN doc_year >= 2025 THEN 0 WHEN doc_year = 2024 THEN 5 ELSE 15 END",
    "notes": "'Listed on the latest Colorado charity registration document (' || p_doc || ', filed ' || left(p_doc, 4) || '). Role as filed: ' || t || '.'",
})
n = write(con, f"SELECT {project(CONTACT_COLUMNS, ct)} FROM ppl2 JOIN ent ON ent.entityid = ppl2.p_entityid WHERE cls <> 'drop'",
          ROOT / f"processed-data/{SRC}/contacts.parquet")
by = dict(con.execute(f"SELECT decision_maker_class, count(*) FROM read_parquet('{ROOT}/processed-data/{SRC}/contacts.parquet') GROUP BY 1").fetchall())
log_processing(ROOT / f"processed-data/{SRC}/contacts.parquet", n, {"companies": n_comp, "by_class": by})
print("contacts", n, by)
