#!/usr/bin/env python3
"""NPPES -> standardized contacts/companies.

People captured:
  * Organization NPIs (entity type 2): Authorized Official + self-reported title.
  * Individual NPIs flagged 'Is Sole Proprietor = Y': the provider owns the practice
    (CMS definition of sole proprietor) -> Proprietor.
Authorized Official phone numbers are NOT used (may be personal); the business
practice-location phone/address is used instead.
"""
import glob, sys
from pipeline_common import *
from atlas_normalize import industry_from_taxonomy

SRC = "nppes_full"
csv = glob.glob(str(ROOT / "raw-data/nppes_full/extracted/npidata_pfile_*.csv"))
csv = [c for c in csv if "fileheader" not in c][0]
PUB = "2026-11-02"
LIC = ("US Government public data (CMS NPPES, FOIA-disclosable). No CMS endorsement may be implied. "
       "Outreach subject to CAN-SPAM/TCPA; NPPES data may not be used for solicitation that misrepresents CMS.")
URL = "https://download.cms.gov/nppes/NPI_Files.html"

con = connect()
tax_cols = [f'"Healthcare Provider Taxonomy Code_{i}"' for i in range(1, 16)]
sw_cols = [f'"Healthcare Provider Primary Taxonomy Switch_{i}"' for i in range(1, 16)]
primary_tax = "coalesce(" + ", ".join(f"CASE WHEN {s}='Y' THEN {t} END" for t, s in zip(tax_cols, sw_cols)) + f", {tax_cols[0]})"

con.execute(f"""
CREATE OR REPLACE TABLE nppes AS
SELECT
  "NPI" AS npi, "Entity Type Code" AS entity_type,
  nullif(trim("Provider Organization Name (Legal Business Name)"),'') AS org_name,
  CASE WHEN "Provider Other Organization Name Type Code" = '3' THEN nullif(trim("Provider Other Organization Name"),'') END AS dba_name,
  nullif(trim("Provider Last Name (Legal Name)"),'') AS ind_last, nullif(trim("Provider First Name"),'') AS ind_first,
  nullif(trim("Provider Credential Text"),'') AS ind_credential,
  nullif(trim(concat_ws(', ', nullif("Provider First Line Business Practice Location Address",''),
                                nullif("Provider Second Line Business Practice Location Address",''))),'') AS addr,
  "Provider Business Practice Location Address City Name" AS city,
  "Provider Business Practice Location Address State Name" AS state,
  "Provider Business Practice Location Address Postal Code" AS zip,
  coalesce(nullif("Provider Business Practice Location Address Country Code (If outside U.S.)",''),'US') AS country,
  "Provider Business Practice Location Address Telephone Number" AS phone,
  try_strptime("Provider Enumeration Date", '%m/%d/%Y')::DATE AS enum_date,
  try_strptime("Last Update Date", '%m/%d/%Y')::DATE AS last_update,
  try_strptime("NPI Deactivation Date", '%m/%d/%Y')::DATE AS deact_date,
  try_strptime("NPI Reactivation Date", '%m/%d/%Y')::DATE AS react_date,
  nullif(trim("Authorized Official Last Name"),'') AS ao_last, nullif(trim("Authorized Official First Name"),'') AS ao_first,
  nullif(trim("Authorized Official Middle Name"),'') AS ao_middle,
  nullif(trim("Authorized Official Title or Position"),'') AS ao_title,
  {primary_tax} AS primary_taxonomy,
  "Is Sole Proprietor" AS sole_prop, "Is Organization Subpart" AS subpart,
  nullif(trim("Parent Organization LBN"),'') AS parent_lbn
FROM read_csv('{csv}', all_varchar=true, header=true, parallel=true)
WHERE "NPI Deactivation Date" IS NULL OR "NPI Deactivation Date" = ''
   OR try_strptime("NPI Reactivation Date", '%m/%d/%Y') > try_strptime("NPI Deactivation Date", '%m/%d/%Y')
""")
print("active NPIs:", con.execute("SELECT entity_type, count(*) FROM nppes GROUP BY 1").fetchall(), flush=True)

titles = [r[0] for r in con.execute("SELECT DISTINCT ao_title FROM nppes WHERE ao_title IS NOT NULL").fetchall()]
register_title_map(con, titles, healthcare=True)
taxes = [r[0] for r in con.execute("SELECT DISTINCT primary_taxonomy FROM nppes WHERE primary_taxonomy IS NOT NULL").fetchall()]
register_lookup(con, "tax_lookup", taxes, industry_from_taxonomy)

common = {
    "industry": "tl.industry", "subindustry": "tl.subindustry",
    "industry_basis": "CASE WHEN tl.industry IS NOT NULL THEN 'nppes_taxonomy:' || n.primary_taxonomy END",
    "hq_city": "proper(n.city)", "hq_state": "n.state", "hq_zip": "zip5(n.zip)", "country": "n.country",
    "business_address": "proper(n.addr)", "business_telephone": "phone10(n.phone)",
    "year_established": "year(n.enum_date)", "source_provider": "'CMS NPPES'", "source_id": f"'{SRC}'",
    "source_record_id": "n.npi", "source_url": "'https://npiregistry.cms.hhs.gov/provider-view/' || n.npi",
    "source_publication_date": f"DATE '{PUB}'", "date_acquired": f"DATE '{TODAY}'",
    "licensing_restrictions": f"'{LIC}'", "last_updated": "n.last_update",
}

# ---- companies (organization NPIs)
comp = dict(common)
comp.update({
    "company_id": "hid('nppes:' || n.npi)", "company_name": "proper(coalesce(n.dba_name, n.org_name))",
    "legal_company_name": "n.org_name", "dba_name": "n.dba_name", "parent_company": "n.parent_lbn",
    "entity_type": "CASE WHEN n.subpart='Y' THEN 'NPI organization subpart' ELSE 'NPI organization' END",
    "status": "'active'",
})
n_comp = write(con, f"SELECT {project(COMPANY_COLUMNS, comp)} FROM nppes n LEFT JOIN tax_lookup tl ON tl.key = n.primary_taxonomy WHERE n.entity_type='2'",
               ROOT / f"processed-data/{SRC}/companies.parquet")

# ---- contacts A: authorized officials
ca = dict(common)
ca.update({
    "contact_id": "hid(lower(n.ao_first || '|' || n.ao_last || '|nppes:' || n.npi))",
    "company_id": "hid('nppes:' || n.npi)",
    "first_name": "proper(n.ao_first)", "last_name": "proper(n.ao_last)",
    "full_name": "proper(concat_ws(' ', n.ao_first, n.ao_middle, n.ao_last))",
    "original_job_title": "n.ao_title", "normalized_job_title": "tm.normalized_title", "all_roles": "tm.all_roles",
    "decision_maker_class": "tm.dm_class",
    "ambiguity_reason": "CASE WHEN tm.dm_class='ambiguous' THEN 'NPPES authorized-official title does not state ownership or C-suite role: ' || coalesce(n.ao_title,'(blank)') END",
    "company_name": "proper(coalesce(n.dba_name, n.org_name))", "legal_company_name": "n.org_name",
    "parent_company": "n.parent_lbn",
    "employment_verification_status": "'source_attested:' || coalesce(strftime(n.last_update, '%Y-%m-%d'), 'unknown')",
    "email_verification_status": "'not_checked'",
    "confidence_score": f"CASE WHEN tm.dm_class='ambiguous' THEN 40 ELSE 80 END - {staleness_penalty('n.last_update')}",
    "suppression_status": "'none'",
    "notes": "'Authorized Official of NPI organization; title self-reported to CMS'",
})
sql_a = (f"SELECT {project(CONTACT_COLUMNS, ca)} FROM nppes n JOIN title_map tm ON tm.raw_title = n.ao_title "
         f"LEFT JOIN tax_lookup tl ON tl.key = n.primary_taxonomy "
         f"WHERE n.entity_type='2' AND n.ao_last IS NOT NULL AND tm.dm_class <> 'nonqualifying'")

# ---- contacts B: sole proprietors (individual NPIs)
cb = dict(common)
cb.update({
    "contact_id": "hid(lower(n.ind_first || '|' || n.ind_last || '|nppes:' || n.npi))",
    "company_id": "hid('nppes:' || n.npi)",
    "first_name": "proper(n.ind_first)", "last_name": "proper(n.ind_last)",
    "full_name": "proper(concat_ws(' ', n.ind_first, n.ind_last))",
    "original_job_title": "'Sole Proprietor (NPPES flag)' || coalesce(', ' || n.ind_credential, '')",
    "normalized_job_title": "'Proprietor'", "all_roles": "'Proprietor'", "decision_maker_class": "'owner'",
    "employment_verification_status": "'source_attested:' || coalesce(strftime(n.last_update, '%Y-%m-%d'), 'unknown')",
    "email_verification_status": "'not_checked'",
    "confidence_score": f"75 - {staleness_penalty('n.last_update')}",
    "suppression_status": "'none'",
    "business_address": None, "business_telephone": None,
    "notes": "'Individual provider self-identified to CMS as sole proprietor of their practice; practice name not published by NPPES. Street address and phone withheld: sole-proprietor practice location may be residential.'",
})
sql_b = (f"SELECT {project(CONTACT_COLUMNS, cb)} FROM nppes n LEFT JOIN tax_lookup tl ON tl.key = n.primary_taxonomy "
         f"WHERE n.entity_type='1' AND n.sole_prop='Y' AND n.ind_last IS NOT NULL")

n_c = write(con, f"{sql_a} UNION ALL {sql_b}", ROOT / f"processed-data/{SRC}/contacts.parquet")
nonq = con.execute("SELECT count(*) FROM nppes n JOIN title_map tm ON tm.raw_title=n.ao_title WHERE n.entity_type='2' AND tm.dm_class='nonqualifying'").fetchone()[0]
log_processing(ROOT / f"processed-data/{SRC}/contacts.parquet", n_c, {"excluded_nonqualifying": nonq, "companies": n_comp})
# Top unclassified/ambiguous titles for review
con.execute(f"""COPY (SELECT tm.dm_class, n.ao_title, count(*) n FROM nppes n JOIN title_map tm ON tm.raw_title=n.ao_title
  WHERE n.entity_type='2' GROUP BY 1,2 ORDER BY n DESC LIMIT 500) TO '{ROOT}/logs/nppes_title_distribution.csv' (HEADER)""")
