#!/usr/bin/env python3
"""Build the Atlas master warehouse from processed per-source Parquet.

Steps
 1. Union standardized companies + contacts from every processed source.
 2. Company matching -> master_company_id:
      match key = name_key(legal or display name) | state | zip5   (zip falls back to city)
    Overture places therefore attach websites/phones to registry companies with the
    same normalized name at the same ZIP. Locations per web domain -> number_of_locations.
 3. Golden company record: each field taken from the highest-priority non-null source
    (registry > federal > places > name inference), ties broken by recency.
 4. Contacts: attach master company, fill missing company attributes (never overwriting
    the contact's own source values), dedupe people by first|last|master_company and
    then first|last|domain. The kept record is the most senior class, then highest
    confidence, then most recent; every source reference is retained in `sources`.
 5. Reports: duplicates removed, conflicting titles, suppression applied.
 6. Persist warehouse (DuckDB file + Parquet masters).
"""
import csv
from pipeline_common import *

P = ROOT / "processed-data"
W = ROOT / "warehouse"
con = connect(threads=4, mem="9GB")

company_files = [str(p) for p in sorted(P.glob("*/companies.parquet"))] + \
                [str(p) for p in sorted(P.glob("overture_places/parts/*.parquet"))] + \
                [str(ROOT / "company-only-data/sba_ppp_companies.parquet"), str(ROOT / "company-only-data/gleif_us_companies.parquet")]
company_files = [f for f in company_files if Path(f).exists()]
contact_files = [str(p) for p in sorted(P.glob("*/contacts.parquet"))]
print("company files:", len(company_files), "contact files:", len(contact_files), flush=True)

# ------------------------------------------------------------- 1+2 companies
SRC_PRIO = {  # higher = preferred for identity/address fields
    "ct_business_master": 90, "ny_active_corps": 88, "or_active_businesses": 86, "nppes_full": 85, "sec_form_d": 84,
    "fmcsa_company_census": 80, "chicago_business_licenses": 79, "gleif_golden_copy": 78, "nyc_sbs_certified": 76,
    "de_trade_names": 72, "sba_ppp_foia": 70, "nyc_hpd_contacts": 65, "overture_places": 60,
    "sec_insider_345": 87, "pa_dos_registered_businesses": 89, "dc_corporate_registrations": 87, "co_business_entities": 86,
    "irs_990": 83, "wa_lni_contractors": 79, "or_ccb_licenses": 78, "tx_tdlr_licenses": 77, "fl_dbpr_construction": 76,
    "fl_dbpr_electrical": 76, "ny_dmv_facilities": 75, "tx_trec_licenses": 74, "tx_tabc_licenses": 73, "atlas_reports_existing": 55,
    "co_charity_persons": 81, "nyc_ll44_development_team": 66}
WEB_PRIO = {"atlas_reports_existing": 95, "overture_places": 90, "irs_990": 85, "nyc_sbs_certified": 80, "ct_business_master": 70, "sec_insider_345": 65, "fmcsa_company_census": 60}
BASIS_PRIO = "CASE WHEN industry_basis LIKE 'naics:%' OR industry_basis LIKE 'nppes_taxonomy:%' THEN 5 " \
             "WHEN industry_basis LIKE 'sec_form_d%' OR industry_basis LIKE 'fmcsa%' OR industry_basis LIKE 'us_sic:%' OR industry_basis LIKE 'irs_ntee:%' " \
             "  OR industry_basis LIKE '%license%' OR industry_basis LIKE 'tdlr%' OR industry_basis LIKE 'ny_dmv%' OR industry_basis LIKE 'or_ccb%' " \
             "  OR industry_basis LIKE 'fl_dbpr%' OR industry_basis LIKE 'trec%' OR industry_basis LIKE 'tabc%' THEN 4 " \
             "WHEN industry_basis LIKE 'overture%' THEN 3 WHEN industry_basis = 'entity_type' THEN 2 " \
             "WHEN industry_basis IS NOT NULL THEN 1 ELSE 0 END"
prio_case = "CASE source_id " + " ".join(f"WHEN '{k}' THEN {v}" for k, v in SRC_PRIO.items()) + " ELSE 50 END"
web_case = "CASE source_id " + " ".join(f"WHEN '{k}' THEN {v}" for k, v in WEB_PRIO.items()) + " ELSE 50 END"

# Disk guard: fail instead of exhausting the session's disk allowance.
con.execute(f"SET max_temp_directory_size='{os.environ.get('ATLAS_MAX_TEMP', '20GB')}'")
STAGE = W / "stage"
STAGE.mkdir(parents=True, exist_ok=True)
BAD_DOMAINS = ("'facebook.com','instagram.com','linkedin.com','yelp.com','twitter.com','x.com','google.com',"
               "'sites.google.com','business.site','linktr.ee','youtube.com','tiktok.com','wixsite.com','godaddysites.com','square.site',"
               "'nextdoor.com','bit.ly','goo.gl','yellowpages.com','squarespace.com','weebly.com','wix.com','mapquest.com'")
# Stage 1: unified company rows with match key -> compressed Parquet on disk (not a 28M-row in-memory table)
con.execute(f"""
COPY (
SELECT * REPLACE (CASE WHEN company_domain IN (SELECT domain FROM freemail) OR company_domain IN ({BAD_DOMAINS})
                       THEN NULL ELSE company_domain END AS company_domain),
  {prio_case} AS prio, {web_case} AS web_prio, {BASIS_PRIO} AS basis_prio,
  coalesce(hid('mc:' || CASE WHEN name_key(coalesce(legal_company_name, company_name)) IS NOT NULL
       THEN name_key(coalesce(legal_company_name, company_name)) || '|' || coalesce(hq_state,'') || '|' ||
            coalesce(hq_zip, upper(hq_city), '') END), company_id) AS master_company_id
FROM read_parquet({company_files}, union_by_name=true)
WHERE coalesce(country,'US') = 'US'
) TO '{STAGE}/comp_all.parquet' (FORMAT PARQUET, COMPRESSION ZSTD)""")
con.execute(f"CREATE VIEW comp_all AS SELECT * FROM read_parquet('{STAGE}/comp_all.parquet')")
con.execute("CREATE TABLE comp_map AS SELECT company_id, master_company_id, source_id FROM comp_all")
con.execute("CREATE TABLE grp_n AS SELECT master_company_id, count(*) n FROM comp_map GROUP BY 1")
print("company rows:", con.execute("SELECT sum(n), count(*), count(*) FILTER (n > 1), sum(n) FILTER (n > 1) FROM grp_n").fetchone(), flush=True)

# locations per domain (Overture place count)
con.execute("""CREATE TABLE domain_locations AS SELECT company_domain, count(*) n_loc FROM comp_all
               WHERE source_id='overture_places' AND company_domain IS NOT NULL GROUP BY 1""")

def pick(col, order="struct_pack(p := prio, u := last_updated)"):
    return f"arg_max({col}, {order}) FILTER (WHERE {col} IS NOT NULL) AS {col}"

GOLD_COLS = ["master_company_id", "company_name", "legal_company_name", "dba_name", "parent_company", "company_website",
             "company_domain", "company_email", "business_telephone", "industry", "subindustry", "industry_basis", "naics_code",
             "sic_code", "employee_count", "estimated_revenue", "year_established", "hq_city", "hq_state", "hq_zip", "country",
             "business_address", "entity_type", "source_count", "source_ids", "sources", "source_providers",
             "licensing_restrictions", "last_updated", "date_acquired"]
# Singletons (one source row) need no aggregation: stream them straight through.
con.execute(f"""COPY (SELECT {', '.join(c for c in GOLD_COLS if c not in ('country','source_count','source_ids','sources','source_providers','year_established'))},
      CASE WHEN year_established BETWEEN 1700 AND 2027 THEN year_established END AS year_established, 'US' AS country,
      1 AS source_count, [source_id] AS source_ids, [source_id || ':' || source_record_id] AS sources, source_provider AS source_providers
    FROM comp_all c SEMI JOIN (SELECT master_company_id FROM grp_n WHERE n = 1) s USING (master_company_id))
  TO '{STAGE}/gold_single.parquet' (FORMAT PARQUET, COMPRESSION ZSTD)""")
print("singletons written", flush=True)
# Multi-source groups: golden record by field-level priority
con.execute(f"""
COPY (
WITH j AS (SELECT c.* FROM comp_all c SEMI JOIN (SELECT master_company_id FROM grp_n WHERE n > 1) s USING (master_company_id))
SELECT master_company_id,
  {pick('company_name')}, {pick('legal_company_name')}, {pick('dba_name')}, {pick('parent_company')},
  {pick('company_website', 'struct_pack(p := web_prio, u := last_updated)')},
  {pick('company_domain', 'struct_pack(p := web_prio, u := last_updated)')},
  {pick('company_email', 'struct_pack(p := web_prio, u := last_updated)')},
  {pick('business_telephone', 'struct_pack(p := web_prio, u := last_updated)')},
  arg_max(industry, struct_pack(b := basis_prio, p := prio)) FILTER (WHERE industry IS NOT NULL) AS industry,
  arg_max(subindustry, struct_pack(b := basis_prio, p := prio)) FILTER (WHERE industry IS NOT NULL) AS subindustry,
  arg_max(industry_basis, struct_pack(b := basis_prio, p := prio)) FILTER (WHERE industry IS NOT NULL) AS industry_basis,
  {pick('naics_code')}, {pick('sic_code')}, {pick('employee_count')}, {pick('estimated_revenue')},
  min(year_established) FILTER (WHERE year_established BETWEEN 1700 AND 2027) AS year_established,
  {pick('hq_city')}, {pick('hq_state')}, {pick('hq_zip')}, 'US' AS country, {pick('business_address')}, {pick('entity_type')},
  count(*) AS source_count, list(DISTINCT source_id) AS source_ids,
  list(source_id || ':' || source_record_id) AS sources, string_agg(DISTINCT source_provider, '; ') AS source_providers,
  string_agg(DISTINCT licensing_restrictions, ' || ') AS licensing_restrictions,
  max(last_updated) AS last_updated, max(date_acquired) AS date_acquired
FROM j GROUP BY master_company_id
) TO '{STAGE}/gold_multi.parquet' (FORMAT PARQUET, COMPRESSION ZSTD)""")
print("multi-source groups written", flush=True)
cols = ", ".join(GOLD_COLS)
con.execute(f"""COPY (SELECT g.*, dl.n_loc AS number_of_locations FROM
      (SELECT {cols} FROM read_parquet('{STAGE}/gold_single.parquet') UNION ALL BY NAME
       SELECT {cols} FROM read_parquet('{STAGE}/gold_multi.parquet')) g
      LEFT JOIN domain_locations dl USING (company_domain))
  TO '{P}/master_companies.parquet' (FORMAT PARQUET, COMPRESSION ZSTD)""")
con.execute(f"CREATE VIEW master_companies AS SELECT * FROM read_parquet('{P}/master_companies.parquet')")
print("master companies:", con.execute("SELECT count(*) FROM master_companies").fetchone()[0], flush=True)

# ------------------------------------------------------------- 4 contacts
# Wide person rows are staged ONCE to Parquet; grouping runs on a narrow key table; the wide rows are read again
# only for the final write. (Materializing several 6M-row wide copies exhausted memory+temp.)
con.execute(f"CREATE VIEW ct_all AS SELECT * FROM read_parquet({contact_files}, union_by_name=true)")
con.execute("""CREATE TABLE cmap AS SELECT company_id, any_value(master_company_id) AS master_company_id FROM comp_map
               SEMI JOIN (SELECT DISTINCT company_id FROM ct_all) USING (company_id) GROUP BY company_id""")
con.execute("SET preserve_insertion_order=false")
con.execute("""CREATE TABLE mc_small AS SELECT master_company_id, company_website, company_domain, company_email, naics_code, sic_code,
                 employee_count, estimated_revenue, year_established, number_of_locations, parent_company, industry, subindustry,
                 industry_basis, business_telephone FROM master_companies SEMI JOIN
               (SELECT DISTINCT coalesce(m.master_company_id, c.company_id) AS master_company_id FROM ct_all c LEFT JOIN cmap m USING (company_id))
               USING (master_company_id)""")
NONSTRUCT = "('company_name_keywords','entity_type')"
cond = f"(c.industry IS NULL OR (c.industry_basis IN {NONSTRUCT} AND mc.industry_basis NOT IN {NONSTRUCT}))"
fill = ["company_website", "company_domain", "company_email", "naics_code", "sic_code", "employee_count",
        "estimated_revenue", "year_established", "number_of_locations", "parent_company"]
repl = ", ".join(f"coalesce(c.{f}, mc.{f}) AS {f}" for f in fill)   # contact's own values win
# Title re-check applied to every source at build time, so a rule fix does not require reprocessing each source:
# a board office ("Board President", "President of the Board", "Board Chair") is governance, not management.
_T = "upper(replace(coalesce(c.original_job_title, ''), ' - ', ' '))"
BOARD_OFFICE = (f"(c.decision_maker_class IN ('owner','founder','c_suite') AND regexp_matches({_T}, "
                r"'\bBOARD (PRESIDENT|CHAIR\w*)\b|\bPRESIDENT,? (OF )?(THE )?BOARD\b|\bCHAIR\w*,? (OF )?(THE )?BOARD\b') "
                f"AND NOT regexp_matches({_T}, " r"'\b(CEO|CHIEF|FOUNDER|CO ?FOUNDER|OWNER|MANAGING MEMBER|EXECUTIVE DIRECTOR)\b'))")
repl += (f", CASE WHEN {BOARD_OFFICE} THEN 'ambiguous' ELSE c.decision_maker_class END AS decision_maker_class"
         f", CASE WHEN {BOARD_OFFICE} THEN NULL ELSE c.normalized_job_title END AS normalized_job_title"
         f", CASE WHEN {BOARD_OFFICE} THEN NULL ELSE c.all_roles END AS all_roles"
         f", CASE WHEN {BOARD_OFFICE} THEN 'Board office (\"' || c.original_job_title || '\") is a governance role, not management' "
         f"ELSE c.ambiguity_reason END AS ambiguity_reason")
con.execute(f"""COPY (
  SELECT c.* REPLACE ({repl},
      CASE WHEN {cond} THEN coalesce(mc.industry, c.industry) ELSE c.industry END AS industry,
      CASE WHEN {cond} THEN coalesce(mc.subindustry, c.subindustry) ELSE c.subindustry END AS subindustry,
      CASE WHEN {cond} THEN coalesce(mc.industry_basis || ' (via matched company)', c.industry_basis) ELSE c.industry_basis END AS industry_basis,
      CASE WHEN c.business_telephone IS NULL AND coalesce(c.notes,'') NOT LIKE '%withheld%' THEN mc.business_telephone
           ELSE c.business_telephone END AS business_telephone),
    coalesce(m.master_company_id, c.company_id) AS master_company_id, row_number() OVER () AS rid
  FROM ct_all c LEFT JOIN cmap m ON m.company_id = c.company_id
  LEFT JOIN mc_small mc ON mc.master_company_id = coalesce(m.master_company_id, c.company_id)
  WHERE c.last_name IS NOT NULL
) TO '{STAGE}/ct_filled.parquet' (FORMAT PARQUET, COMPRESSION ZSTD)""")
con.execute(f"CREATE VIEW ct_f AS SELECT * FROM read_parquet('{STAGE}/ct_filled.parquet')")
no_last = con.execute("SELECT count(*) FROM ct_all WHERE last_name IS NULL").fetchone()[0]
print("contacts staged; without last name (excluded):", no_last, flush=True)

# narrow key table. stage 1: same person + same master company ; stage 2: same person + same web domain
con.execute("""CREATE TABLE k AS SELECT rid, source_id, source_record_id, original_job_title, normalized_job_title,
    decision_maker_class, confidence_score, last_updated,
    CASE decision_maker_class WHEN 'founder' THEN 4 WHEN 'owner' THEN 4 WHEN 'c_suite' THEN 3 WHEN 'ambiguous' THEN 1 ELSE 0 END AS class_rank,
    pname || '|' || master_company_id AS g1, CASE WHEN company_domain IS NOT NULL THEN pname || '|' || company_domain END AS g2
  FROM (SELECT *, lower(regexp_replace(coalesce(first_name,''), '[^A-Za-z]', '', 'g')) || '|' ||
                  lower(regexp_replace(coalesce(last_name,''), '[^A-Za-z]', '', 'g')) AS pname FROM ct_f)""")
# NULL g2 must never be a merge key (window PARTITION BY groups NULLs together): only non-null domains merge,
# then re-close over g1 so every row of a person+company group lands in the same final group.
con.execute("CREATE TABLE ks AS SELECT rid, g1, CASE WHEN g2 IS NOT NULL THEN min(g1) OVER (PARTITION BY g2) ELSE g1 END AS s1 FROM k")
con.execute("CREATE TABLE kg AS SELECT rid, min(s1) OVER (PARTITION BY g1) AS grp FROM ks")
con.execute("CREATE TABLE k2 AS SELECT k.*, kg.grp FROM k JOIN kg USING (rid)")
con.execute("DROP TABLE ks; DROP TABLE kg; DROP TABLE k")
con.execute("""CREATE TABLE contact_groups AS SELECT grp,
    count(*) AS n, list(source_id || ':' || source_record_id) AS sources, list(DISTINCT source_id) AS source_ids,
    string_agg(DISTINCT original_job_title, ' | ') AS all_titles,
    list(DISTINCT normalized_job_title) FILTER (WHERE normalized_job_title IS NOT NULL) AS norm_titles,
    list(DISTINCT decision_maker_class) AS classes
  FROM k2 GROUP BY grp""")
con.execute("""CREATE TABLE winners AS SELECT rid, grp FROM k2
  QUALIFY row_number() OVER (PARTITION BY grp ORDER BY class_rank DESC, confidence_score DESC, last_updated DESC NULLS LAST, rid) = 1""")

# ------------------------------------------------------------- 4b email verification results (Reacher) + 5 suppression
vr = ROOT / "verified-contacts" / "email_verification_results.parquet"
if vr.exists():
    con.execute(f"""CREATE TABLE verif AS SELECT email, arg_max(status, checked_at) status, max(checked_at)::DATE checked
                    FROM read_parquet('{vr}') GROUP BY 1""")
else:
    con.execute("CREATE TABLE verif (email VARCHAR, status VARCHAR, checked DATE)")
supp = ROOT / "verified-contacts" / "suppression_list.csv"
if not supp.exists():
    supp.write_text("type,value,reason,added_at\n")  # type: email|domain|contact_id
con.execute(f"CREATE TABLE suppression AS SELECT * FROM read_csv('{supp}', header=true, all_varchar=true, comment='#', columns={{'type':'VARCHAR','value':'VARCHAR','reason':'VARCHAR','added_at':'VARCHAR'}})")
SUPP = """(lower(f.business_email) IN (SELECT lower(value) FROM suppression WHERE type='email')
        OR f.company_domain IN (SELECT lower(value) FROM suppression WHERE type='domain')
        OR f.contact_id IN (SELECT value FROM suppression WHERE type='contact_id'))"""

# ------------------------------------------------------------- reports
(ROOT / "duplicate-reports").mkdir(exist_ok=True)
con.execute(f"""COPY (SELECT grp AS person_group, n AS records_merged, all_titles, array_to_string(source_ids, ';') AS sources_ids,
                  array_to_string(sources, ';') AS source_records FROM contact_groups WHERE n > 1 ORDER BY n DESC)
                TO '{ROOT}/duplicate-reports/contact_duplicates.csv' (HEADER)""")
con.execute(f"""COPY (SELECT g.grp AS person_group, f.full_name, f.company_name, array_to_string(g.norm_titles, ' vs ') AS conflicting_titles,
                  array_to_string(g.classes, ',') AS classes, array_to_string(g.sources, ';') AS source_records,
                  f.normalized_job_title AS kept_title, f.source_id AS kept_from
                FROM contact_groups g JOIN winners w USING (grp) JOIN ct_f f USING (rid) WHERE len(g.norm_titles) > 1)
                TO '{ROOT}/duplicate-reports/contact_conflicts.csv' (HEADER)""")
con.execute(f"""COPY (SELECT master_company_id, company_name, hq_state, hq_zip, source_count, array_to_string(source_ids, ';') source_ids,
                  array_to_string(sources[:20], ';') AS source_records FROM master_companies WHERE source_count > 1 ORDER BY source_count DESC)
                TO '{ROOT}/duplicate-reports/company_merges.csv' (HEADER)""")

# ------------------------------------------------------------- 6 persist
# A person merged with any record from a legal-hold source inherits the hold, whichever record won the merge.
HOLD_SOURCES = "['wa_lni_contractors', 'wa_lni_principals']"   # WA L&I: RCW 42.56.070(8) review pending
# Published website emails (commoncrawl_emails.py): attached only where the source gave none; suppressed addresses never
WEB = ROOT / "processed-data" / "commoncrawl_emails"
if (WEB / "executive_emails.parquet").exists():
    con.execute(f"""CREATE TABLE we AS SELECT contact_id, business_email, email_match_type, email_source_url, email_seen_date
        FROM read_parquet('{WEB}/executive_emails.parquet') WHERE lower(business_email) NOT IN (SELECT lower(value) FROM suppression WHERE type='email')""")
else:
    con.execute("CREATE TABLE we (contact_id VARCHAR, business_email VARCHAR, email_match_type VARCHAR, email_source_url VARCHAR, email_seen_date DATE)")
if (WEB / "company_emails.parquet").exists():
    con.execute(f"""CREATE TABLE ce AS SELECT company_id, any_value(company_email) company_email FROM read_parquet('{WEB}/company_emails.parquet')
        WHERE lower(company_email) NOT IN (SELECT lower(value) FROM suppression WHERE type='email') GROUP BY 1""")
else:
    con.execute("CREATE TABLE ce (company_id VARCHAR, company_email VARCHAR)")
con.execute(f"""COPY (
  SELECT f.* EXCLUDE (rid) REPLACE (
      least(100, f.confidence_score + CASE WHEN len(g.source_ids) > 1 THEN 10 ELSE 0 END) AS confidence_score,   -- corroboration bonus
      coalesce(f.business_email, we.business_email) AS business_email,
      coalesce(f.company_email, ce.company_email) AS company_email,
      CASE WHEN f.business_email IS NULL AND we.business_email IS NOT NULL THEN concat_ws('; ', nullif(f.notes, ''),
           'business_email published on the company website (' || we.email_source_url || ', crawled ' || we.email_seen_date ||
           ', Common Crawl); matched to this person by ' || replace(we.email_match_type, '_', ' ') || '; mailbox not checked')
           ELSE f.notes END AS notes,
      coalesce(v.status, f.email_verification_status) AS email_verification_status,
      coalesce(v.checked, f.email_verification_date) AS email_verification_date,
      CASE WHEN {SUPP} THEN 'suppressed' WHEN list_has_any(g.source_ids, {HOLD_SOURCES}) THEN 'hold_legal_review'
           ELSE coalesce(f.suppression_status, 'none') END AS suppression_status),
    g.sources, g.source_ids, g.n AS source_count, g.all_titles
  FROM ct_f f JOIN winners w USING (rid) JOIN contact_groups g USING (grp)
  LEFT JOIN we ON we.contact_id = f.contact_id LEFT JOIN ce ON ce.company_id = f.master_company_id
  LEFT JOIN verif v ON v.email = lower(coalesce(f.business_email, we.business_email))
) TO '{P}/master_contacts_all.parquet' (FORMAT PARQUET, COMPRESSION ZSTD)""")
con.execute(f"CREATE VIEW master_contacts AS SELECT * FROM read_parquet('{P}/master_contacts_all.parquet')")
stats = {
    "company_source_rows": con.execute("SELECT count(*) FROM comp_all").fetchone()[0],
    "master_companies": con.execute("SELECT count(*) FROM master_companies").fetchone()[0],
    "companies_merged_multi_source": con.execute("SELECT count(*) FROM master_companies WHERE source_count > 1").fetchone()[0],
    "contact_source_rows": con.execute("SELECT count(*) FROM ct_all").fetchone()[0],
    "contact_rows_without_last_name_excluded": no_last,
    "unique_contacts": con.execute("SELECT count(*) FROM master_contacts").fetchone()[0],
    "duplicate_contact_records_removed": con.execute("SELECT sum(n-1) FROM contact_groups").fetchone()[0],
    "conflicting_contact_groups": con.execute("SELECT count(*) FROM contact_groups WHERE len(norm_titles) > 1").fetchone()[0],
    "suppressed": con.execute("SELECT count(*) FROM master_contacts WHERE suppression_status='suppressed'").fetchone()[0],
}
(ROOT / "logs" / "master_build_stats.json").write_text(json.dumps(stats, indent=2, default=int))
log_processing(P / "master_contacts_all.parquet", stats["unique_contacts"], stats)
print(json.dumps(stats, indent=2, default=int))
