#!/usr/bin/env python3
"""State licensing files that name a business and a person -> standardized companies/contacts.

  python3 scripts/process_licensing.py [wa or ny fl tx]

Role rules (a license holder is never assumed to be an owner):
  WA L&I contractors (data.wa.gov m8qx-ubtq + principals 4xk5-x9j6): principals are the registration's
     owners/partners/officers/members, but no title is published.
       - business type Individual (sole proprietor)  -> owner (the registrant IS the business)
       - Partnership / LLP                           -> owner (principals of a partnership are partners)
       - LLC / Corporation / other                  -> ambiguous (member, manager or officer - title not stated)
     WA contacts are HELD from primary exports (suppression_status='hold_legal_review'): RCW 42.56.070(8)
     restricts agencies from releasing lists of individuals for commercial purposes. data.wa.gov publishes
     the set as public domain, but outreach use needs legal review first.
  OR CCB (data.oregon.gov g77e-6bhs): the Responsible Managing Individual may be an owner or an employee
     -> ambiguous, except when the licensee name equals the RMI (individual licensee) -> owner.
  NY DMV facilities (data.ny.gov nhjr-rpi2): the registration's owner_name field. Individual owner -> owner;
     corporate owner -> company only. Only registrations not expired.
  FL DBPR CILB + electrical (weekly extracts): the licensee is the QUALIFIER, who may be an employee of the
     business named in the DBA -> ambiguous. Rows without a DBA (individual licenses) are skipped because the
     address on them can be a residence. Street addresses are never used; city/state/ZIP only.
  TX TREC broker companies (data.texas.gov s7ft-44qi): the designated broker must be an officer/manager of
     the entity but ownership and exact title are not stated -> ambiguous. Active licenses only.
  TX TABC (data.texas.gov kguh-7q9z): companies only (owner field is mostly the legal entity).
"""
from pipeline_common import *
from atlas_normalize import ORG_NAME_SQL

con = connect()
todo = sys.argv[1:] or ["wa", "or", "ny", "fl", "tx"]
pages = lambda s: f"read_csv('{ROOT}/raw-data/{s}/pages/page_*.csv', all_varchar=true, header=true, union_by_name=true)"
ORG = f"regexp_matches(upper({{}}), '{ORG_NAME_SQL}') OR regexp_matches(upper({{}}), '\\b(SERVICE|SERVICES|CONSTRUCTION|CONTRACTING|ELECTRIC|PLUMBING|HEATING|ROOFING|BUILDERS|HOMES|REALTY|CO|DBA|SALES|MOTORS|AUTO|REPAIR|CENTER|CHURCH|CITY|COUNTY|STATE|SCHOOL|DISTRICT|FACILITY|DEPT|DEPARTMENT)\\b')"
org = lambda col: "(" + ORG.replace("{}", col) + ")"
BASE_CT = {"email_verification_status": "'not_checked'", "date_acquired": f"DATE '{TODAY}'", "last_updated": f"DATE '{TODAY}'",
           "country": "'US'"}
# "LAST, FIRST MIDDLE [SUFFIX]" and "FIRST [M] LAST [SUFFIX]" parsers
con.execute(r"""CREATE OR REPLACE MACRO sfx(x) AS x IN ('JR','SR','II','III','IV','V','MD','DDS','PE','ESQ','CPA','DR');""")
con.execute(r"""CREATE OR REPLACE MACRO lf_first(n) AS list_filter(string_split(trim(regexp_replace(split_part(n, ',', 2), '[^A-Za-z\-'' ]', ' ', 'g')), ' '), lambda x: x <> '' AND NOT sfx(upper(x)))[1];""")
con.execute(r"""CREATE OR REPLACE MACRO lf_last(n) AS trim(regexp_replace(split_part(n, ',', 1), '\s+(JR|SR|II|III|IV)\.?$', '', 'i'));""")
con.execute(r"""CREATE OR REPLACE MACRO fl_tok(n) AS list_filter(string_split(regexp_replace(upper(trim(n)), '[^A-Z\-'' ]', ' ', 'g'), ' '), lambda x: x <> '' AND NOT sfx(x));""")


def emit(src, comp_sql, ct_sql, comp, ct, extra=None):
    n_comp = write(con, f"SELECT {project(COMPANY_COLUMNS, comp)} FROM {comp_sql}", ROOT / f"processed-data/{src}/companies.parquet")
    n = write(con, f"SELECT {project(CONTACT_COLUMNS, ct)} FROM {ct_sql}", ROOT / f"processed-data/{src}/contacts.parquet")
    by = dict(con.execute(f"SELECT decision_maker_class, count(*) FROM read_parquet('{ROOT}/processed-data/{src}/contacts.parquet') GROUP BY 1").fetchall())
    log_processing(ROOT / f"processed-data/{src}/contacts.parquet", n, {"companies": n_comp, "by_class": by, **(extra or {})})
    print(src, "companies", n_comp, "contacts", n, by, flush=True)


if "wa" in todo:
    SRC = "wa_lni_contractors"
    LIC = ("data.wa.gov (ODC-PDDL public domain). RCW 42.56.070(8) bars agencies from releasing lists of individuals for "
           "commercial purposes - person records held pending legal review. CAN-SPAM/TCPA apply.")
    con.execute(f"""CREATE TABLE wa AS SELECT * FROM {pages('wa_lni_contractors')}
        WHERE contractorlicensestatus IN ('ACTIVE','RE-LICENSED') AND try_cast(licenseexpirationdate AS DATE) >= current_date""")
    con.execute(f"""CREATE TABLE wap AS SELECT p.*, w.businessname bn, w.city, w.state, w.zip, w.phonenumber, w.address1, w.address2,
          w.specialtycode1desc spec, w.businesstypecodedesc btype, w.licenseexpirationdate exp
        FROM {pages('wa_lni_principals')} p JOIN wa w USING (contractorlicensenumber)
        WHERE p.enddate IS NULL AND p.principalname LIKE '%,%'""")
    common = {"company_id": "hid('walni:' || ubi)", "company_name": "proper(businessname)", "legal_company_name": "businessname",
              "industry": "coalesce(name_industry(businessname), 'General contractors')", "subindustry": "name_subindustry(businessname)",
              "industry_basis": "CASE WHEN name_industry(businessname) IS NOT NULL THEN 'company_name_keywords' ELSE 'wa_lni_contractor_registration' END",
              "hq_city": "proper(city)", "hq_state": "state", "hq_zip": "zip5(zip)", "country": "'US'",
              "business_telephone": "phone10(phonenumber)", "source_provider": "'Washington State Department of Labor & Industries'",
              "source_id": f"'{SRC}'", "licensing_restrictions": f"'{LIC}'", "date_acquired": f"DATE '{TODAY}'", "last_updated": f"DATE '{TODAY}'"}
    comp = dict(common); comp.update({"source_record_id": "contractorlicensenumber", "entity_type": "businesstypecodedesc",
        "business_address": "CASE WHEN businesstypecodedesc <> 'Individual' THEN concat_ws(', ', address1, address2) END",
        "status": "'contractor registration ' || contractorlicensestatus || ' (expires ' || licenseexpirationdate[1:10] || ')'",
        "source_url": "'https://secure.lni.wa.gov/verify/Detail.aspx?LIC=' || contractorlicensenumber",
        "source_publication_date": "NULL"})
    ct = dict(common); ct.update(BASE_CT); ct.update({
        "contact_id": "hid(lower(lf_first(principalname) || '|' || lf_last(principalname) || '|walni:' || ubi))",
        "company_name": "proper(bn)", "legal_company_name": "bn", "industry": "coalesce(name_industry(bn), 'General contractors')",
        "subindustry": "name_subindustry(bn)", "industry_basis": "'wa_lni_contractor_registration'",
        "first_name": "proper(lf_first(principalname))", "last_name": "proper(lf_last(principalname))",
        "full_name": "proper(lf_first(principalname) || ' ' || lf_last(principalname))",
        "original_job_title": "'Principal (' || btype || ')'",
        "normalized_job_title": "CASE WHEN btype IN ('Individual') THEN 'Owner' WHEN btype IN ('Partnership','Limited Liability Partnership') THEN 'Partner' END",
        "all_roles": "CASE WHEN btype IN ('Individual') THEN 'owner' WHEN btype IN ('Partnership','Limited Liability Partnership') THEN 'owner;partner' END",
        "decision_maker_class": "CASE WHEN btype IN ('Individual','Partnership','Limited Liability Partnership') THEN 'owner' ELSE 'ambiguous' END",
        "ambiguity_reason": "CASE WHEN btype NOT IN ('Individual','Partnership','Limited Liability Partnership') THEN 'WA L&I principal of a ' || btype || ' (member, manager or officer); title not published' END",
        "source_record_id": "contractorlicensenumber || ':' || principalname",
        "source_url": "'https://secure.lni.wa.gov/verify/Detail.aspx?LIC=' || contractorlicensenumber",
        "source_publication_date": "try_cast(startdate AS DATE)", "suppression_status": "'hold_legal_review'",
        "employment_verification_status": "'source_attested:wa_lni_principal_since_' || startdate[1:10]",
        "confidence_score": "CASE WHEN btype IN ('Individual','Partnership','Limited Liability Partnership') THEN 75 ELSE 45 END",
        "notes": "'Current principal (no end date) on an active WA contractor registration. Held from outreach exports pending legal review (RCW 42.56.070(8)).'"})
    ct["company_id"] = "hid('walni:' || ubi)"
    ct["hq_city"] = "proper(city)"; ct["hq_zip"] = "zip5(zip)"
    emit(SRC, "wa QUALIFY row_number() OVER (PARTITION BY ubi ORDER BY licenseexpirationdate DESC) = 1",
         "wap QUALIFY row_number() OVER (PARTITION BY ubi, principalname) = 1", comp, ct)

if "or" in todo:
    SRC = "or_ccb_licenses"
    LIC = "Oregon open data (public domain). Outreach subject to CAN-SPAM/TCPA."
    con.execute(f"CREATE TABLE orc AS SELECT * FROM {pages(SRC)} WHERE try_strptime(lic_exp_date, '%m/%d/%Y') >= current_date")
    common = {"company_id": "hid('orccb:' || license_number)", "company_name": "proper(full_name)", "legal_company_name": "full_name",
              "industry": "coalesce(name_industry(full_name), 'General contractors')", "subindustry": "coalesce(name_subindustry(full_name), endorsement_text)",
              "industry_basis": "'or_ccb_endorsement:' || coalesce(endorsement_text, license_type)",
              "hq_city": "proper(city)", "hq_state": "state", "hq_zip": "zip5(zip_code)", "country": "'US'",
              "business_telephone": "phone10(phone_number)", "source_provider": "'Oregon Construction Contractors Board'",
              "source_id": f"'{SRC}'", "licensing_restrictions": f"'{LIC}'", "date_acquired": f"DATE '{TODAY}'", "last_updated": f"DATE '{TODAY}'",
              "source_url": "'https://search.ccb.state.or.us/search/business_details.aspx?id=' || license_number"}
    comp = dict(common); comp.update({"source_record_id": "license_number", "entity_type": "'CCB license: ' || license_type",
        "business_address": "CASE WHEN full_name <> rmi_name THEN address END", "year_established": "year(try_strptime(orig_regis_date, '%m/%d/%Y'))",
        "status": "'license active (expires ' || lic_exp_date || ')'"})
    ind = "upper(trim(full_name)) = upper(trim(rmi_name))"
    ct = dict(common); ct.update(BASE_CT); ct.update({
        "contact_id": "hid(lower(fl_tok(rmi_name)[1] || '|' || fl_tok(rmi_name)[-1] || '|orccb:' || license_number))",
        "first_name": "proper(fl_tok(rmi_name)[1])", "last_name": "proper(fl_tok(rmi_name)[-1])", "full_name": "proper(array_to_string(fl_tok(rmi_name), ' '))",
        "original_job_title": "'Responsible Managing Individual (RMI)'",
        "normalized_job_title": f"CASE WHEN {ind} THEN 'Owner' END", "all_roles": f"CASE WHEN {ind} THEN 'owner' END",
        "decision_maker_class": f"CASE WHEN {ind} THEN 'owner' ELSE 'ambiguous' END",
        "ambiguity_reason": f"CASE WHEN NOT {ind} THEN 'Oregon CCB Responsible Managing Individual: may be an owner or an employee; ownership not stated' END",
        "source_record_id": "license_number || ':rmi'", "source_publication_date": "NULL", "suppression_status": "'none'",
        "employment_verification_status": "'source_attested:or_ccb_license_active'",
        "confidence_score": f"CASE WHEN {ind} THEN 75 ELSE 45 END",
        "notes": f"CASE WHEN {ind} THEN 'Licensed as an individual (licensee name = RMI).' ELSE 'RMI on an active CCB license.' END"})
    emit(SRC, "orc", "orc WHERE rmi_name IS NOT NULL AND len(fl_tok(rmi_name)) >= 2", comp, ct)

if "ny" in todo:
    SRC = "ny_dmv_facilities"
    LIC = "data.ny.gov terms (public data). Outreach subject to CAN-SPAM/TCPA and NY law."
    TYPES = {"RS": ("Automotive repair", "Repair shops"), "RSB": ("Automotive repair", "Body shops"), "ISP": ("Automotive repair", "Inspection stations"),
             "ISD": ("Automotive repair", "Inspection stations (diesel)"), "ISF": ("Automotive repair", "Inspection stations (fleet)"),
             "DLU": ("Automotive dealerships", "Used vehicle dealers"), "DLN": ("Automotive dealerships", "New vehicle dealers"),
             "DLW": ("Automotive dealerships", "Wholesale dealers"), "DLB": ("Automotive dealerships", "Boat dealers"),
             "DLS": ("Automotive dealerships", "Snowmobile dealers"), "ATV": ("Automotive dealerships", "ATV dealers"),
             "DIS": ("Automotive dealerships", "Dismantlers"), "DIA": ("Automotive dealerships", "Dismantlers"),
             "TRS": ("Transportation & logistics", "Transporters"), "YTB": ("Automotive dealerships", "Boat dealers")}
    import pyarrow as pa
    con.register("_t", pa.table({"bt": list(TYPES), "ind": [v[0] for v in TYPES.values()], "sub": [v[1] for v in TYPES.values()]}))
    con.execute(f"""CREATE TABLE ny AS SELECT f.*, trim(concat_ws(' ', facility_name, facility_name_overflow)) fname,
          trim(concat_ws(' ', owner_name, owner_name_overflow)) oname, coalesce(t.ind, 'Automotive repair') ind, t.sub
        FROM {pages(SRC)} f LEFT JOIN _t t ON t.bt = f.business_type
        WHERE try_strptime(expiration_date, '%m/%d/%Y') >= current_date
        QUALIFY row_number() OVER (PARTITION BY facility ORDER BY business_type LIKE 'DL%' DESC, business_type) = 1""")
    common = {"company_id": "hid('nydmv:' || facility)", "company_name": "proper(fname)", "legal_company_name": "fname",
              "industry": "ind", "subindustry": "sub", "industry_basis": "'ny_dmv_business_type:' || business_type",
              "hq_city": "proper(facility_city)", "hq_state": "facility_state", "hq_zip": "zip5(facility_zip_code)", "country": "'US'",
              "source_provider": "'New York State Department of Motor Vehicles'", "source_id": f"'{SRC}'", "licensing_restrictions": f"'{LIC}'",
              "date_acquired": f"DATE '{TODAY}'", "last_updated": f"DATE '{TODAY}'", "source_url": "'https://data.ny.gov/resource/nhjr-rpi2.json?facility=' || facility"}
    comp = dict(common); comp.update({"source_record_id": "facility", "business_address": "facility_street",
                                      "entity_type": "'NY DMV facility: ' || business_type", "status": "'registration current (expires ' || expiration_date || ')'",
                                      "year_established": "year(try_strptime(origional_issuance_date, '%m/%d/%Y'))"})
    ct = dict(common); ct.update(BASE_CT); ct.update({
        "contact_id": "hid(lower(fl_tok(oname)[1] || '|' || fl_tok(oname)[-1] || '|nydmv:' || facility))",
        "first_name": "proper(fl_tok(oname)[1])", "last_name": "proper(fl_tok(oname)[-1])", "full_name": "proper(array_to_string(fl_tok(oname), ' '))",
        "original_job_title": "'Owner (DMV facility registration)'", "normalized_job_title": "'Owner'", "all_roles": "'owner'",
        "decision_maker_class": "'owner'", "source_record_id": "facility || ':owner'", "source_publication_date": "NULL",
        "suppression_status": "'none'", "employment_verification_status": "'source_attested:ny_dmv_registration_current'",
        "confidence_score": "70", "notes": "'Individual named as owner on a current NY DMV facility registration.'"})
    GOV = r"regexp_matches(upper({}), '\b(TOWN|CITY|COUNTY|VILLAGE|SCHOOLS?|SUNY|STATE|DEPT|DEPARTMENT|DISTRICT|AUTHORITY|BOARD|UNIVERSITY|COLLEGE|BOCES|FIRE|POLICE|SHERIFF|CORRECTIONAL|HOSPITAL|TRANSIT|OF)\b')"
    con.execute(f"DELETE FROM ny WHERE {GOV.format('fname')}")  # public bodies are not prospects
    emit(SRC, "ny", f"ny WHERE NOT {org('oname')} AND NOT {GOV.format('oname')} AND len(fl_tok(oname)) BETWEEN 2 AND 4 AND upper(oname) <> upper(fname)", comp, ct)

if "fl" in todo:
    LIC = "Florida public records (Ch. 119 F.S.), free reuse; emails withheld by statute. Outreach subject to CAN-SPAM/TCPA and Florida law."
    for SRC, fname, ind in (("fl_dbpr_construction", "CONSTRUCTIONLICENSE_1.csv", "General contractors"),
                            ("fl_dbpr_electrical", "lic08el.csv", "Electrical contractors")):
        con.execute(f"""CREATE OR REPLACE TABLE fl AS SELECT * FROM read_csv('{ROOT}/raw-data/{SRC}/{fname}', header=false, all_varchar=true,
              null_padding=true, ignore_errors=true, columns={{{', '.join(f"'c{i}': 'VARCHAR'" for i in range(22))}}})
            WHERE c14 = 'A' AND nullif(trim(c3), '') IS NOT NULL AND try_strptime(c17, '%m/%d/%Y') >= current_date""")
        common = {"company_id": "hid('fldbpr:' || name_key(c3) || '|' || zip5(c10))", "company_name": "proper(c3)", "legal_company_name": "c3",
                  "industry": f"CASE WHEN c1 IN ('CAC','RAC') THEN 'HVAC' WHEN c1 IN ('CFC','RF') THEN 'Plumbing' WHEN c1 IN ('CCC','RC') THEN 'Roofing' ELSE '{ind}' END",
                  "subindustry": "'DBPR license class ' || c1", "industry_basis": "'fl_dbpr_license_class:' || c1",
                  "hq_city": "proper(c8)", "hq_state": "c9", "hq_zip": "zip5(c10)", "country": "'US'",
                  "source_provider": "'Florida Department of Business and Professional Regulation'", "source_id": f"'{SRC}'",
                  "licensing_restrictions": f"'{LIC}'", "date_acquired": f"DATE '{TODAY}'", "last_updated": f"DATE '{TODAY}'",
                  "source_url": "'https://www.myfloridalicense.com/wl11.asp?mode=0&SID=&brd=&typ=&bureau=&sch=' || c20"}
        comp = dict(common); comp.update({"source_record_id": "c20", "entity_type": "'DBPR licensed business (qualified by license ' || c20 || ')'",
                                          "status": "'license current/active (expires ' || c17 || ')'"})
        ct = dict(common); ct.update(BASE_CT); ct.update({
            "contact_id": "hid(lower(lf_first(c2) || '|' || lf_last(c2) || '|fldbpr:' || c20))",
            "first_name": "proper(lf_first(c2))", "last_name": "proper(lf_last(c2))", "full_name": "proper(lf_first(c2) || ' ' || lf_last(c2))",
            "original_job_title": "'License qualifier (' || c1 || ')'", "decision_maker_class": "'ambiguous'",
            "ambiguity_reason": "'Florida DBPR qualifier for the business; a qualifier may be an employee, so ownership is not stated'",
            "source_record_id": "c20", "source_publication_date": "try_strptime(c16, '%m/%d/%Y')::DATE", "suppression_status": "'none'",
            "employment_verification_status": "'source_attested:fl_dbpr_license_active_expires_' || c17", "confidence_score": "40",
            "notes": "'Licensee (qualifier) of an active DBPR license held for the DBA business.'"})
        emit(SRC, "fl QUALIFY row_number() OVER (PARTITION BY name_key(c3), zip5(c10) ORDER BY c17 DESC) = 1",
             "fl WHERE c2 LIKE '%,%'", comp, ct)

if "tx" in todo:
    SRC = "tx_trec_licenses"
    LIC = "Texas Open Data Portal terms (public information). Outreach subject to CAN-SPAM/TCPA and Texas law."
    con.execute(f"CREATE TABLE trec AS SELECT * FROM {pages(SRC)} WHERE status = 'Active'")
    common = {"company_id": "hid('trec:' || license_number)", "company_name": "proper(full_name)", "legal_company_name": "full_name",
              "industry": "'Real estate'", "subindustry": "'Real estate brokerages'", "industry_basis": "'trec_license_type:Broker Company'",
              "hq_state": "'TX'", "country": "'US'", "source_provider": "'Texas Real Estate Commission'", "source_id": f"'{SRC}'",
              "licensing_restrictions": f"'{LIC}'", "date_acquired": f"DATE '{TODAY}'", "last_updated": f"DATE '{TODAY}'",
              "source_url": "'https://www.trec.texas.gov/apps/license-holder-search/?lic_id=' || license_number"}
    comp = dict(common); comp.update({"source_record_id": "license_number", "entity_type": "'Real estate broker company'",
                                      "status": "'license ' || status", "year_established": "year(try_strptime(original_license_date, '%m/%d/%Y'))"})
    ct = dict(common); ct.update(BASE_CT); ct.update({
        "contact_id": "hid(lower(fl_tok(related_license_full_name)[1] || '|' || fl_tok(related_license_full_name)[-1] || '|trec:' || license_number))",
        "first_name": "proper(fl_tok(related_license_full_name)[1])", "last_name": "proper(fl_tok(related_license_full_name)[-1])",
        "full_name": "proper(related_license_full_name)", "original_job_title": "'Designated broker'", "decision_maker_class": "'ambiguous'",
        "ambiguity_reason": "'Texas designated broker of a broker company: must be an officer, manager or general partner of the entity, but title and ownership are not stated'",
        "source_record_id": "license_number || ':' || related_license_number", "source_publication_date": "try_strptime(related_license_start_date, '%m/%d/%Y')::DATE",
        "suppression_status": "'none'", "employment_verification_status": "'source_attested:trec_designated_broker_since_' || related_license_start_date",
        "confidence_score": "50", "notes": "'Designated broker on an active TREC broker company license.'"})
    emit(SRC, "trec", "trec WHERE related_license_full_name IS NOT NULL AND len(fl_tok(related_license_full_name)) >= 2", comp, ct)

    SRC = "tx_tabc_licenses"
    con.execute(f"CREATE TABLE tabc AS SELECT * FROM {pages(SRC)}")
    comp = {"company_id": "hid('tabc:' || aimslicenseid)", "company_name": "proper(coalesce(nullif(trim(aimstradename), ''), aimsownername))",
            "legal_company_name": "trim(aimsownername)", "dba_name": "nullif(trim(aimstradename), '')",
            "industry": "coalesce(name_industry(aimstradename), 'Restaurants & bars')", "subindustry": "'TABC permit ' || aimslicensetype",
            "industry_basis": "'tabc_permit_type:' || aimslicensetype", "hq_city": "proper(city)", "hq_state": "state", "hq_zip": "zip5(zip)",
            "country": "'US'", "business_address": "trim(locationaddress)", "entity_type": "'TABC permit holder'", "status": "'TABC permit listed'",
            "source_provider": "'Texas Alcoholic Beverage Commission'", "source_id": f"'{SRC}'", "source_record_id": "aimslicenseid",
            "source_url": "'https://data.texas.gov/resource/kguh-7q9z.json?aimslicenseid=' || aimslicenseid",
            "licensing_restrictions": f"'{LIC}'", "date_acquired": f"DATE '{TODAY}'", "last_updated": f"DATE '{TODAY}'"}
    n = write(con, f"SELECT {project(COMPANY_COLUMNS, comp)} FROM tabc WHERE aimsownername IS NOT NULL", ROOT / f"processed-data/{SRC}/companies.parquet")
    log_processing(ROOT / f"processed-data/{SRC}/companies.parquet", n, {"people_not_imported": "owner field is the legal entity in most rows"})
    print(SRC, "companies", n)
