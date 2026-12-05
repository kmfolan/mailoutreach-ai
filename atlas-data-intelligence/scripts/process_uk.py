#!/usr/bin/env python3
"""UK Companies House -> international contacts/companies.

People: individual Persons with Significant Control (PSC) that have not ceased.
  * ownership-of-shares-* (>25%)           -> owner ('Owner (PSC: >X% shares)')
  * only voting rights / appointment rights /
    significant influence                   -> ambiguous
Excluded personal data: date of birth, nationality, country of residence and
the PSC service/residential address. Company registered office is used instead.
Files are processed one at a time (unzip -> parquet part -> delete) to bound disk.
"""
import glob, subprocess, shutil
from pipeline_common import *
from atlas_normalize import industry_from_uk_sic

SRC_PSC, SRC_BASIC = "uk_companies_house_psc", "uk_companies_house_basic"
LIC = "Open Government Licence v3.0 (Companies House). UK GDPR/PECR apply to outreach to individuals."
scratch = ROOT / "warehouse" / "scratch_uk"
scratch.mkdir(parents=True, exist_ok=True)
con = connect()

# ---------------- basic company data -> companies
basic_parts = ROOT / "processed-data" / SRC_BASIC / "parts"
basic_parts.mkdir(parents=True, exist_ok=True)
for z in sorted(glob.glob(str(ROOT / f"raw-data/{SRC_BASIC}/*.zip"))):
    out = basic_parts / (Path(z).stem + ".parquet")
    if out.exists():
        continue
    subprocess.run(["unzip", "-o", "-q", z, "-d", str(scratch)], check=True)
    csvf = glob.glob(str(scratch / "*.csv"))[0]
    con.execute(f"""COPY (SELECT * FROM read_csv('{csvf}', all_varchar=true, header=true, normalize_names=true)
                 WHERE companystatus IN ('Active','Active - Proposal to Strike off')) TO '{out}' (FORMAT PARQUET)""")
    Path(csvf).unlink()
    print("basic part", out.name, flush=True)

con.execute(f"CREATE TABLE ukc AS SELECT * FROM read_parquet('{basic_parts}/*.parquet')")
cols = [r[0] for r in con.execute("DESCRIBE ukc").fetchall()]
def col(prefix):
    return next(c for c in cols if c.startswith(prefix))
c_name, c_num, c_sic = col("companyname"), col("companynumber"), col("siccodesictext_1")
c_a1, c_a2, c_town, c_cty, c_pc = col("regaddressaddressline1"), col("regaddressaddressline2"), col("regaddressposttown"), col("regaddresscountry"), col("regaddresspostcode")
sics = [r[0] for r in con.execute(f"SELECT DISTINCT left({c_sic},5) FROM ukc WHERE {c_sic} IS NOT NULL").fetchall()]
register_lookup(con, "uksic", sics, industry_from_uk_sic)
con.execute(f"""CREATE TABLE ukc2 AS SELECT u.*, s.industry, s.subindustry, left(u.{c_sic},5) sic5 FROM ukc u
                LEFT JOIN uksic s ON s.key = left(u.{c_sic},5)""")
comp = {
    "company_id": f"hid('ukch:' || {c_num})", "company_name": f"proper({c_name})", "legal_company_name": c_name,
    "industry": "industry", "subindustry": f"coalesce(subindustry, nullif(trim(substr({c_sic}, 9)),''))",
    "industry_basis": f"CASE WHEN {c_sic} IS NOT NULL THEN 'uk_sic_2007:' || sic5 END", "sic_code": "sic5",
    "year_established": "year(try_strptime(incorporationdate, '%d/%m/%Y'))",
    "hq_city": f"proper({c_town})", "hq_zip": c_pc, "country": f"coalesce(proper({c_cty}), 'United Kingdom')",
    "business_address": f"proper(concat_ws(', ', nullif({c_a1},''), nullif({c_a2},'')))",
    "entity_type": "companycategory", "status": "companystatus", "source_provider": "'UK Companies House'",
    "source_id": f"'{SRC_BASIC}'", "source_record_id": c_num,
    "source_url": f"'https://find-and-update.company-information.service.gov.uk/company/' || {c_num}",
    "company_profile_url": None, "source_publication_date": "DATE '2026-12-03'", "date_acquired": f"DATE '{TODAY}'",
    "licensing_restrictions": f"'{LIC}'", "last_updated": "try_strptime(confstmtlastmadeupdate, '%d/%m/%Y')::DATE",
}
n_uc = write(con, f"SELECT {project(COMPANY_COLUMNS, comp)} FROM ukc2", ROOT / f"international-data/uk_companies.parquet")

# ---------------- PSC -> contacts
psc_parts = ROOT / "processed-data" / SRC_PSC / "parts"
psc_parts.mkdir(parents=True, exist_ok=True)
for z in sorted(glob.glob(str(ROOT / f"raw-data/{SRC_PSC}/*.zip"))):
    out = psc_parts / (Path(z).stem + ".parquet")
    if out.exists():
        continue
    subprocess.run(["unzip", "-o", "-q", z, "-d", str(scratch)], check=True)
    txt = glob.glob(str(scratch / "*.txt"))[0]
    con.execute(f"""COPY (
      SELECT company_number,
             data->>'$.kind' AS kind, data->>'$.name' AS name,
             data->>'$.name_elements.forename' AS forename, data->>'$.name_elements.middle_name' AS middle_name,
             data->>'$.name_elements.surname' AS surname,
             CAST(data->'$.natures_of_control' AS VARCHAR) AS natures, data->>'$.notified_on' AS notified_on,
             data->>'$.ceased_on' AS ceased_on, data->>'$.etag' AS etag,
             data->>'$.links.self' AS self_link
      FROM read_json('{txt}', format='newline_delimited', columns={{'company_number':'VARCHAR','data':'JSON'}}, ignore_errors=true)
      WHERE data->>'$.kind' = 'individual-person-with-significant-control' AND data->>'$.ceased_on' IS NULL
    ) TO '{out}' (FORMAT PARQUET)""")
    Path(txt).unlink()
    print("psc part", out.name, con.execute(f"SELECT count(*) FROM '{out}'").fetchone()[0], flush=True)

con.execute(f"CREATE TABLE psc AS SELECT * FROM read_parquet('{psc_parts}/*.parquet')")
con.execute("""CREATE TABLE psc2 AS SELECT *,
  CASE WHEN natures LIKE '%ownership-of-shares-75-to-100%' THEN 'Owner (PSC: 75-100% shares)'
       WHEN natures LIKE '%ownership-of-shares-50-to-75%' THEN 'Owner (PSC: 50-75% shares)'
       WHEN natures LIKE '%ownership-of-shares-25-to-50%' THEN 'Owner (PSC: 25-50% shares)'
       WHEN natures LIKE '%ownership-of-shares-more-than-25%' THEN 'Owner (PSC: >25% shares)' END AS own_title
  FROM psc""")
ct = {
    "contact_id": "hid(lower(coalesce(p.forename,'') || '|' || coalesce(p.surname,'') || '|ukch:' || p.company_number))",
    "company_id": "hid('ukch:' || p.company_number)",
    "first_name": "proper(p.forename)", "last_name": "proper(p.surname)",
    "full_name": "proper(concat_ws(' ', p.forename, p.middle_name, p.surname))",
    "original_job_title": "'Person with significant control: ' || replace(replace(replace(p.natures, '\"', ''), '[', ''), ']', '')",
    "normalized_job_title": "CASE WHEN p.own_title IS NOT NULL THEN 'Owner' END", "all_roles": "p.own_title",
    "decision_maker_class": "CASE WHEN p.own_title IS NOT NULL THEN 'owner' ELSE 'ambiguous' END",
    "ambiguity_reason": "CASE WHEN p.own_title IS NULL THEN 'PSC via voting/appointment rights or significant influence, not share ownership' END",
    "company_name": f"proper(c.{c_name})", "legal_company_name": f"c.{c_name}",
    "industry": "c.industry", "subindustry": "c.subindustry",
    "industry_basis": "CASE WHEN c.sic5 IS NOT NULL THEN 'uk_sic_2007:' || c.sic5 END", "sic_code": "c.sic5",
    "year_established": "year(try_strptime(c.incorporationdate, '%d/%m/%Y'))",
    "hq_city": f"proper(c.{c_town})", "hq_zip": f"c.{c_pc}", "country": f"coalesce(proper(c.{c_cty}), 'United Kingdom')",
    "business_address": f"proper(concat_ws(', ', nullif(c.{c_a1},''), nullif(c.{c_a2},'')))",
    "source_provider": "'UK Companies House PSC register'", "source_id": f"'{SRC_PSC}'",
    "source_record_id": "p.company_number || ':' || p.etag",
    "source_url": "'https://find-and-update.company-information.service.gov.uk/company/' || p.company_number || '/persons-with-significant-control'",
    "company_profile_url": "'https://find-and-update.company-information.service.gov.uk/company/' || p.company_number",
    "source_publication_date": "DATE '2026-12-03'", "date_acquired": f"DATE '{TODAY}'",
    "employment_verification_status": "'statutory_register:notified ' || coalesce(p.notified_on,'unknown')",
    "email_verification_status": "'not_checked'",
    "confidence_score": "CASE WHEN p.own_title IS NOT NULL THEN 85 ELSE 45 END - " + staleness_penalty("try_cast(p.notified_on AS DATE)").replace("INTERVAL 5 YEAR", "INTERVAL 15 YEAR").replace("INTERVAL 2 YEAR", "INTERVAL 10 YEAR"),
    "licensing_restrictions": f"'{LIC}'", "suppression_status": "'none'",
    "last_updated": "try_cast(p.notified_on AS DATE)",
    "notes": "'Statutory PSC register entry; DOB, nationality and residential/service address deliberately excluded'",
}
n = write(con, f"SELECT {project(CONTACT_COLUMNS, ct)} FROM psc2 p JOIN ukc2 c ON c.{c_num} = p.company_number "
               f"WHERE p.surname IS NOT NULL", ROOT / "international-data/uk_psc_owners.parquet")
log_processing(ROOT / "international-data/uk_psc_owners.parquet", n, {"psc_active_individuals": con.execute("SELECT count(*) FROM psc").fetchone()[0], "uk_active_companies": n_uc})
shutil.rmtree(scratch, ignore_errors=True)
