#!/usr/bin/env python3
"""Texas TDLR business licenses and Colorado business entities -> standardized companies/contacts.

  python3 scripts/process_state_sources.py [tx co]

Texas TDLR (data.texas.gov 7358-krk7, business-type licenses only):
  The open-data export repeats the business name in owner_name for establishments and electrical contractors,
  so those yield companies only. A/C contractor licenses name an individual license holder; Texas lets an
  employee hold the license for a company, so the holder is stored as AMBIGUOUS (ownership not stated).
  Individual trade licenses (technicians, apprentices, journeymen, operators) were not downloaded.
Colorado (data.colorado.gov 4ykn-tg5h, entities in good standing / exists / noncompliant):
  Companies only. The only person named is the registered agent, who is not an owner -> no people imported.
"""
from pipeline_common import *

con = connect()
todo = sys.argv[1:] or ["tx", "co"]
pages = lambda s: f"read_csv('{ROOT}/raw-data/{s}/pages/page_*.csv', all_varchar=true, header=true, union_by_name=true)"
BASE_CT = {"email_verification_status": "'not_checked'", "suppression_status": "'none'", "date_acquired": f"DATE '{TODAY}'",
           "last_updated": f"DATE '{TODAY}'"}

if "tx" in todo:
    SRC = "tx_tdlr_licenses"
    LIC = "Texas Open Data Portal terms (public information, free reuse). Outreach subject to CAN-SPAM/TCPA and Texas law."
    IND = {  # license_type -> (industry, subindustry)
        "Full Service Establishment": ("Personal care services", "Beauty salons & barbershops"),
        "Mini Establishment": ("Personal care services", "Beauty salons (mini establishment)"),
        "Manicurist/Esthetician Establishment": ("Personal care services", "Nail & skin care"),
        "Esthetician Establishment": ("Personal care services", "Skin care"), "Manicurist Establishment": ("Personal care services", "Nail salons"),
        "Eyelash Extension Establishment": ("Personal care services", "Eyelash extensions"),
        "Hair Weaving  Establishment": ("Personal care services", "Hair weaving"), "Mobile Establishment": ("Personal care services", "Mobile salons"),
        "Cosmetology Private School": ("Education", "Cosmetology schools"), "Barber School": ("Education", "Barber schools"),
        "A/C Contractor": ("HVAC", "Air conditioning & refrigeration contractors"), "Electrical Contractor": ("Electrical contractors", None),
        "Electrical Sign Contractor": ("Electrical contractors", "Electrical sign contractors"),
        "Appliance Installation Contractor": ("General contractors", "Appliance installation"),
        "Elevator Contractor": ("General contractors", "Elevator contractors"),
        "Water Well Driller/Pump Installer": ("General contractors", "Water well drilling & pump installation"),
        "Used Auto Parts Recycler": ("Automotive dealerships", "Used auto parts recyclers"),
        "Professional Employer Organization": ("Professional services", "Professional employer organizations"),
        "Professional Employer Organization (Limited license)": ("Professional services", "Professional employer organizations"),
        "Service Contract Provider": ("Financial services", "Service contract providers"),
        "Service Company": ("Professional services", "Service companies"), "Distributor/Wholesaler": ("Wholesale distribution", None),
        "Licensed Breeder": ("Agriculture", "Dog & cat breeders"),
    }
    import pyarrow as pa
    con.register("_ind", pa.table({"lt": list(IND), "industry": [v[0] for v in IND.values()], "subindustry": [v[1] for v in IND.values()]}))
    con.execute("CREATE TABLE txind AS SELECT * FROM _ind")
    con.execute(rf"""CREATE TABLE tx AS SELECT t.*, i.industry, i.subindustry,
        regexp_extract(business_city_state_zip, '^(.*?)\s+([A-Z]{{2}})\s+(\d{{5}})', 1) city,
        regexp_extract(business_city_state_zip, '^(.*?)\s+([A-Z]{{2}})\s+(\d{{5}})', 2) st,
        regexp_extract(business_city_state_zip, '^(.*?)\s+([A-Z]{{2}})\s+(\d{{5}})', 3) z5,
        try_strptime(license_expiration_date_mmddccyy, '%m/%d/%Y')::DATE exp
      FROM {pages(SRC)} t JOIN txind i ON i.lt = t.license_type""")
    common = {
        "company_id": "hid('txtdlr:' || license_type || ':' || license_number)", "company_name": "proper(business_name)",
        "legal_company_name": "business_name", "industry": "industry", "subindustry": "subindustry",
        "industry_basis": "'tdlr_license_type:' || license_type",
        "hq_city": "proper(nullif(city, ''))", "hq_state": "coalesce(nullif(st, ''), 'TX')", "hq_zip": "nullif(z5, '')",
        "country": "'US'", "business_address": "concat_ws(', ', business_address_line1, business_address_line2)",
        "business_telephone": "phone10(business_telephone)",
        "source_provider": "'Texas Department of Licensing and Regulation (TDLR)'", "source_id": f"'{SRC}'",
        "source_url": "'https://data.texas.gov/resource/7358-krk7.json?license_number=' || license_number",
        "company_profile_url": "'https://www.tdlr.texas.gov/LicenseSearch/'",
        "licensing_restrictions": f"'{LIC}'", "date_acquired": f"DATE '{TODAY}'", "last_updated": f"DATE '{TODAY}'",
    }
    comp = dict(common); comp.pop("company_profile_url")
    comp.update({"source_record_id": "license_type || ':' || license_number", "entity_type": "'TDLR license: ' || license_type",
                 "status": "CASE WHEN exp >= current_date THEN 'license current (expires ' || exp || ')' ELSE 'license expired ' || exp END",
                 "dba_name": "NULL"})
    n_comp = write(con, f"SELECT {project(COMPANY_COLUMNS, comp)} FROM tx WHERE exp >= current_date - INTERVAL 1 YEAR",
                   ROOT / f"processed-data/{SRC}/companies.parquet")
    con.execute(r"""CREATE OR REPLACE MACRO lf(n) AS [trim(split_part(n, ',', 1)), list_filter(string_split(trim(split_part(n, ',', 2)), ' '), lambda x: x <> '')[1]]""")
    ct = dict(common); ct.update(BASE_CT); ct.update({
        "contact_id": "hid(lower(lf(owner_name)[2] || '|' || lf(owner_name)[1] || '|txtdlr:' || license_number))",
        "first_name": "proper(lf(owner_name)[2])", "last_name": "proper(lf(owner_name)[1])",
        "full_name": "proper(trim(split_part(owner_name, ',', 2)) || ' ' || trim(split_part(owner_name, ',', 1)))",
        "original_job_title": "'A/C contractor license holder'", "decision_maker_class": "'ambiguous'",
        "ambiguity_reason": "'Texas A/C contractor license holder for the business; Texas allows an employed licensee to hold the license, so ownership is not stated'",
        "source_record_id": "license_type || ':' || license_number", "source_publication_date": "NULL",
        "employment_verification_status": "'source_attested:tdlr_license_' || CASE WHEN exp >= current_date THEN 'current' ELSE 'expired_' || exp END",
        "confidence_score": "40", "notes": "'License expires ' || exp || '. Name format LAST, FIRST in the source.'",
    })
    n = write(con, f"""SELECT {project(CONTACT_COLUMNS, ct)} FROM tx
                       WHERE license_type = 'A/C Contractor' AND owner_name LIKE '%,%' AND owner_name <> business_name
                         AND exp >= current_date - INTERVAL 1 YEAR""", ROOT / f"processed-data/{SRC}/contacts.parquet")
    log_processing(ROOT / f"processed-data/{SRC}/contacts.parquet", n, {"companies": n_comp})

if "co" in todo:
    SRC = "co_business_entities"
    LIC = "Colorado Information Marketplace terms (public record, free reuse). Outreach subject to CAN-SPAM/TCPA."
    TYPES = {"DLLC": "Domestic LLC", "DPC": "Domestic profit corporation", "FLLC": "Foreign LLC", "DNC": "Domestic nonprofit corporation",
             "FPC": "Foreign profit corporation", "DLP": "Domestic limited partnership", "FNC": "Foreign nonprofit corporation",
             "DLLLP": "Domestic LLLP", "DLLP": "Domestic LLP", "FO": "Foreign other", "FLP": "Foreign limited partnership",
             "DPC-PBC": "Domestic public benefit corporation", "IC": "Insurance company", "FLLP": "Foreign LLP",
             "UNA": "Unincorporated nonprofit association", "DT": "Domestic trust", "DC56": "Cooperative (Title 7 Art. 56)",
             "WC": "Water company", "CS": "Cooperative", "DLCA": "Limited cooperative association"}
    case = "CASE entitytype " + " ".join(f"WHEN '{k}' THEN '{v}'" for k, v in TYPES.items()) + " ELSE entitytype END"
    comp = {
        "company_id": "hid('co:' || entityid)", "company_name": "proper(entityname)", "legal_company_name": "entityname",
        "industry": "name_industry(entityname)", "subindustry": "name_subindustry(entityname)",
        "industry_basis": "CASE WHEN name_industry(entityname) IS NOT NULL THEN 'company_name_keywords' END",
        "year_established": "year(try_cast(entityformdate AS TIMESTAMP))",
        "hq_city": "proper(principalcity)", "hq_state": "principalstate", "hq_zip": "zip5(principalzipcode)",
        "country": "CASE WHEN coalesce(principalcountry, 'US') = 'US' THEN 'US' ELSE principalcountry END",
        "business_address": "concat_ws(', ', principaladdress1, principaladdress2)",
        "entity_type": case, "status": "entitystatus", "source_provider": "'Colorado Secretary of State'", "source_id": f"'{SRC}'",
        "source_record_id": "entityid", "source_url": "'https://www.coloradosos.gov/biz/BusinessEntityDetail.do?masterFileId=' || entityid",
        "source_publication_date": "NULL", "licensing_restrictions": f"'{LIC}'", "date_acquired": f"DATE '{TODAY}'", "last_updated": f"DATE '{TODAY}'",
    }
    n_comp = write(con, f"SELECT {project(COMPANY_COLUMNS, comp)} FROM {pages(SRC)} WHERE entityname IS NOT NULL",
                   ROOT / f"processed-data/{SRC}/companies.parquet")
    log_processing(ROOT / f"processed-data/{SRC}/companies.parquet", n_comp, {"people_not_imported": "registered agents only"})
