#!/usr/bin/env python3
"""State registries + FMCSA -> standardized contacts/companies.

  ny_active_corps       NY DOS active corporations; 'CEO Name' (chairman_name) -> Chief Executive Officer
  ct_business_master    CT active businesses (NAICS, business email) -> companies
  ct_principals         CT principals: designation is only Officer/Director/blank -> ambiguous (Director-only excluded)
  fmcsa_company_census  Active motor carriers; officer of a sole proprietorship (org=INDIVIDUAL, officer==legal name)
                        -> Proprietor (owner); other officers -> ambiguous (no title published)
  or_active_businesses  Oregon active businesses -> companies only (only agents/authorized reps are named; not owners)

Never used: CEO/residence/chairman home addresses, cell phones, residential addresses, freemail addresses.
For sole proprietors the street address and phone are withheld (may be residential/personal).
Usage: python3 scripts/process_registries.py [ny ct fmcsa or]
"""
import sys
from pipeline_common import *
from atlas_normalize import ORG_NAME_SQL, industry_from_naics

con = connect()
con.execute(r"""CREATE OR REPLACE MACRO name_tokens(n) AS list_filter(
    string_split(regexp_replace(upper(trim(CASE WHEN n LIKE '%,%' THEN split_part(n, ',', 2) || ' ' || split_part(n, ',', 1) ELSE n END)),
                 '[^A-Z\- '']', ' ', 'g'), ' '),
    lambda x: x <> '' AND x NOT IN ('JR','SR','II','III','IV','MD','DDS','DMD','ESQ','PHD','CPA','MR','MRS','MS','DR','PE','RN','DO'))""")
con.execute("CREATE OR REPLACE MACRO first_of(n) AS CASE WHEN len(name_tokens(n)) >= 2 THEN proper(name_tokens(n)[1]) END")
con.execute("CREATE OR REPLACE MACRO last_of(n) AS CASE WHEN len(name_tokens(n)) >= 2 THEN proper(name_tokens(n)[-1]) END")
con.execute(f"CREATE OR REPLACE MACRO is_org(n) AS regexp_matches(coalesce(n,''), '{ORG_NAME_SQL}')")
con.execute("CREATE OR REPLACE MACRO biz_email(e) AS CASE WHEN clean_email(e) IS NOT NULL AND email_dom(e) NOT IN (SELECT domain FROM freemail) THEN clean_email(e) END")

def pages(src):
    return f"read_csv('{ROOT}/raw-data/{src}/pages/page_*.csv', all_varchar=true, header=true, union_by_name=true)"

todo = sys.argv[1:] or ["ny", "ct", "fmcsa", "or"]

# ------------------------------------------------------------------ NY
if "ny" in todo:
    SRC = "ny_active_corps"
    LIC = "data.ny.gov open data terms (free reuse). NY DOS data; outreach subject to CAN-SPAM/TCPA."
    con.execute(f"CREATE OR REPLACE TABLE ny AS SELECT * FROM {pages(SRC)}")
    con.execute("""CREATE OR REPLACE TABLE ny2 AS SELECT *,
        coalesce(name_industry(current_entity_name),
                 CASE WHEN entity_type LIKE '%NOT-FOR-PROFIT%' THEN 'Nonprofits' END,
                 CASE WHEN entity_type LIKE '%PROFESSIONAL%' THEN 'Professional services' END) AS ind,
        name_subindustry(current_entity_name) AS subind,
        CASE WHEN name_industry(current_entity_name) IS NOT NULL THEN 'company_name_keywords'
             WHEN entity_type LIKE '%NOT-FOR-PROFIT%' OR entity_type LIKE '%PROFESSIONAL%' THEN 'entity_type' END AS ind_basis
      FROM ny WHERE current_entity_name IS NOT NULL""")
    common = {
        "industry": "ind", "subindustry": "subind", "industry_basis": "ind_basis",
        "year_established": "year(try_cast(initial_dos_filing_date AS TIMESTAMP))",
        "hq_city": "proper(coalesce(location_city, dos_process_city))", "hq_state": "coalesce(location_state, dos_process_state)",
        "hq_zip": "zip5(coalesce(location_zip, dos_process_zip))",
        "country": "CASE WHEN coalesce(location_state, dos_process_state, 'NY') ~ '^[A-Z]{2}$' THEN 'US' END",
        "business_address": "proper(concat_ws(', ', nullif(location_address_1,''), nullif(location_address_2,'')))",
        "source_provider": "'NY Department of State'", "source_id": f"'{SRC}'", "source_record_id": "dos_id",
        "source_url": "'https://apps.dos.ny.gov/publicInquiry/EntityDisplay?dosId=' || dos_id",
        "source_publication_date": "DATE '2026-12-01'", "date_acquired": f"DATE '{TODAY}'", "licensing_restrictions": f"'{LIC}'",
    }
    comp = dict(common); comp.update({"company_id": "hid('nydos:' || dos_id)",
        "company_name": "proper(current_entity_name)", "legal_company_name": "current_entity_name", "entity_type": "entity_type",
        "status": "'active'", "company_profile_url": "'https://apps.dos.ny.gov/publicInquiry/EntityDisplay?dosId=' || dos_id"})
    n_comp = write(con, f"SELECT {project(COMPANY_COLUMNS, comp)} FROM ny2", ROOT / f"processed-data/{SRC}/companies.parquet")
    ct = dict(common); ct.update({
        "contact_id": "hid(lower(chairman_name) || '|nydos:' || dos_id)", "company_id": "hid('nydos:' || dos_id)",
        "first_name": "first_of(chairman_name)", "last_name": "last_of(chairman_name)", "full_name": "proper(chairman_name)",
        "original_job_title": "'CEO (NY DOS biennial statement, CEO Name field)'", "normalized_job_title": "'Chief Executive Officer'",
        "all_roles": "'Chief Executive Officer'", "decision_maker_class": "'c_suite'",
        "company_name": "proper(current_entity_name)", "legal_company_name": "current_entity_name",
        "employment_verification_status": "'source_attested:biennial_statement_date_unpublished'",
        "email_verification_status": "'not_checked'", "confidence_score": "60", "suppression_status": "'none'",
        "notes": "'NY DOS lists the CEO reported on the most recent biennial statement; filing date not published so currency is unknown. CEO home/mailing address excluded.'",
    })
    n = write(con, f"SELECT {project(CONTACT_COLUMNS, ct)} FROM ny2 WHERE chairman_name IS NOT NULL AND NOT is_org(chairman_name) "
                   f"AND len(name_tokens(chairman_name)) >= 2", ROOT / f"processed-data/{SRC}/contacts.parquet")
    log_processing(ROOT / f"processed-data/{SRC}/contacts.parquet", n, {"companies": n_comp})

# ------------------------------------------------------------------ CT
if "ct" in todo:
    LIC = "data.ct.gov open data terms. CT Secretary of the State business registry; outreach subject to CAN-SPAM/TCPA."
    con.execute(f"""CREATE OR REPLACE TABLE ctm AS SELECT *, regexp_extract(naics_code, '\\((\\d{{2,6}})\\)', 1) AS naics6
                    FROM {pages('ct_business_master')} WHERE status = 'Active'""")
    codes = [r[0] for r in con.execute("SELECT DISTINCT naics6 FROM ctm WHERE naics6 <> ''").fetchall()]
    register_lookup(con, "ct_naics", codes, industry_from_naics)
    con.execute("""CREATE OR REPLACE TABLE ctm2 AS SELECT m.*,
        coalesce(l.industry, name_industry(m.name)) AS ind, CASE WHEN l.industry IS NOT NULL THEN l.subindustry ELSE name_subindustry(m.name) END AS subind,
        CASE WHEN l.industry IS NOT NULL THEN 'naics:' || m.naics6 WHEN name_industry(m.name) IS NOT NULL THEN 'company_name_keywords' END AS ind_basis
      FROM ctm m LEFT JOIN ct_naics l ON l.key = m.naics6""")
    common = {
        "industry": "m.ind", "subindustry": "m.subind", "industry_basis": "m.ind_basis", "naics_code": "nullif(m.naics6,'')",
        "year_established": "year(try_cast(m.date_registration AS TIMESTAMP))",
        "hq_city": "proper(m.billingcity)", "hq_state": "upper(m.billingstate)", "hq_zip": "zip5(m.billingpostalcode)",
        "country": "CASE WHEN m.billingcountry IN ('United States','USA','US') OR m.billingcountry IS NULL THEN 'US' ELSE m.billingcountry END",
        "business_address": "proper(concat_ws(', ', nullif(m.billingstreet,''), nullif(m.billing_unit,'')))",
        "company_email": "biz_email(m.business_email_address)",
        "company_domain": "email_dom(biz_email(m.business_email_address))",
        "source_provider": "'CT Secretary of the State'", "date_acquired": f"DATE '{TODAY}'",
        "source_publication_date": "DATE '2026-12-03'", "licensing_restrictions": f"'{LIC}'",
        "company_profile_url": "'https://service.ct.gov/business/s/onlinebusinesssearch?businessNameEn=' || replace(m.name, ' ', '%20')",
    }
    comp = dict(common); comp.update({"company_id": "hid('ct:' || m.id)", "company_name": "proper(m.name)", "legal_company_name": "m.name",
        "entity_type": "m.business_type", "status": "m.status", "source_id": "'ct_business_master'", "source_record_id": "m.id",
        "source_url": "'https://data.ct.gov/d/n7gp-d28j'", "last_updated": "try_cast(m.create_dt AS DATE)"})
    n_comp = write(con, f"SELECT {project(COMPANY_COLUMNS, comp)} FROM ctm2 m", ROOT / "processed-data/ct_business_master/companies.parquet")
    con.execute(f"CREATE OR REPLACE TABLE ctp AS SELECT * FROM {pages('ct_principals')}")
    con.execute("CREATE OR REPLACE TABLE ctp_n AS SELECT business_id, count(*) n_principals FROM ctp GROUP BY 1")
    ct = dict(common); ct.update({
        "contact_id": "hid(lower(coalesce(p.firstname,'') || '|' || coalesce(p.lastname,'') || '|ct:' || p.business_id))",
        "company_id": "hid('ct:' || p.business_id)",
        "first_name": "proper(split_part(trim(p.firstname), ' ', 1))", "last_name": "proper(p.lastname)",
        "full_name": "proper(coalesce(p.name__c, concat_ws(' ', p.firstname, p.middlename, p.lastname)))",
        "original_job_title": "coalesce(p.designation, 'Principal (no designation)')", "decision_maker_class": "'ambiguous'",
        "ambiguity_reason": "'CT registry principal; designation ' || coalesce('\"' || p.designation || '\"', 'blank') || ' does not state title or ownership'"
                            " || CASE WHEN pn.n_principals = 1 AND m.business_type ILIKE '%LLC%' THEN ' (sole listed principal of an LLC - likely owner, unconfirmed)' ELSE '' END",
        "company_name": "proper(m.name)", "legal_company_name": "m.name", "source_id": "'ct_principals'",
        "source_record_id": "p.business_id", "source_url": "'https://data.ct.gov/d/ka36-64k6'",
        "employment_verification_status": "'registry_listing:' || coalesce(strftime(try_cast(p.create_dt AS DATE), '%Y-%m-%d'), 'unknown')",
        "email_verification_status": "'not_checked'",
        "confidence_score": "CASE WHEN pn.n_principals = 1 AND m.business_type ILIKE '%LLC%' THEN 50 ELSE 35 END",
        "suppression_status": "'none'", "last_updated": "try_cast(p.create_dt AS DATE)",
        "notes": "'Residence address in source deliberately excluded'",
    })
    n = write(con, f"""SELECT {project(CONTACT_COLUMNS, ct)} FROM ctp p JOIN ctm2 m ON m.id = p.business_id
                       LEFT JOIN ctp_n pn ON pn.business_id = p.business_id
                       WHERE p.lastname IS NOT NULL AND coalesce(p.designation,'') <> 'Director'
                         AND NOT is_org(coalesce(p.name__c, p.lastname))""", ROOT / "processed-data/ct_principals/contacts.parquet")
    log_processing(ROOT / "processed-data/ct_principals/contacts.parquet", n, {"companies": n_comp})

# ------------------------------------------------------------------ FMCSA
if "fmcsa" in todo:
    SRC = "fmcsa_company_census"
    LIC = "US Government public domain (FMCSA MCMIS census). Outreach subject to CAN-SPAM/TCPA."
    con.execute(f"""CREATE OR REPLACE TABLE fm AS SELECT *,
        try_strptime(mcs150_date, '%Y%m%d')::DATE AS upd,
        (business_org_desc = 'INDIVIDUAL') AS sole_prop,
        coalesce(CASE WHEN classdef NOT LIKE '%AUTHORIZED FOR HIRE%' AND classdef NOT LIKE '%EXEMPT FOR HIRE%' THEN name_industry(legal_name) END,
                 'Transportation') AS ind,
        CASE WHEN classdef NOT LIKE '%AUTHORIZED FOR HIRE%' AND classdef NOT LIKE '%EXEMPT FOR HIRE%' AND name_industry(legal_name) IS NOT NULL
             THEN 'Private fleet operator' WHEN crgo_passengers = 'X' THEN 'Passenger transportation' ELSE 'Trucking' END AS subind
      FROM {pages(SRC)} WHERE status_code = 'A' AND dot_number <> '1' AND legal_name NOT ILIKE '%FMCSA%'""")
    common = {
        "industry": "f.ind", "subindustry": "f.subind",
        "industry_basis": "CASE WHEN f.ind = 'Transportation' THEN 'fmcsa_carrier_classification:' || coalesce(f.classdef,'') ELSE 'company_name_keywords (private fleet)' END",
        "hq_city": "proper(f.phy_city)", "hq_state": "f.phy_state", "hq_zip": "zip5(f.phy_zip)",
        "country": "CASE WHEN f.phy_country = 'US' THEN 'US' WHEN f.phy_country = 'CA' THEN 'Canada' WHEN f.phy_country = 'MX' THEN 'Mexico' ELSE f.phy_country END",
        "company_email": "biz_email(f.email_address)", "company_domain": "email_dom(biz_email(f.email_address))",
        "source_provider": "'FMCSA MCMIS Company Census'", "source_id": f"'{SRC}'", "source_record_id": "f.dot_number",
        "source_url": "'https://safer.fmcsa.dot.gov/query.asp?searchtype=ANY&query_type=queryCarrierSnapshot&query_param=USDOT&query_string=' || f.dot_number",
        "company_profile_url": "'https://safer.fmcsa.dot.gov/query.asp?searchtype=ANY&query_type=queryCarrierSnapshot&query_param=USDOT&query_string=' || f.dot_number",
        "source_publication_date": "DATE '2026-12-03'", "date_acquired": f"DATE '{TODAY}'", "licensing_restrictions": f"'{LIC}'",
        "last_updated": "f.upd",
    }
    comp = dict(common); comp.update({"company_id": "hid('dot:' || f.dot_number)", "company_name": "proper(coalesce(f.dba_name, f.legal_name))",
        "legal_company_name": "f.legal_name", "dba_name": "f.dba_name",
        "business_address": "CASE WHEN NOT f.sole_prop THEN proper(f.phy_street) END",
        "business_telephone": "CASE WHEN NOT f.sole_prop THEN phone10(f.phone) END",
        "employee_count": "CASE WHEN try_cast(f.total_drivers AS INTEGER) > 0 THEN 'drivers: ' || f.total_drivers END",
        "entity_type": "f.business_org_desc", "status": "'active'"})
    n_comp = write(con, f"SELECT {project(COMPANY_COLUMNS, comp)} FROM fm f", ROOT / f"processed-data/{SRC}/companies.parquet")
    con.execute("""CREATE OR REPLACE TABLE fm_off AS
        SELECT f.*, o.officer, o.n FROM fm f, (SELECT unnest([f.company_officer_1, f.company_officer_2]) AS officer, unnest([1,2]) AS n) o
        WHERE o.officer IS NOT NULL AND trim(o.officer) <> ''""")
    con.execute("""CREATE OR REPLACE TABLE fm_off2 AS SELECT *,
        coalesce(sole_prop AND (regexp_replace(upper(officer),'[^A-Z]','','g') = regexp_replace(upper(legal_name),'[^A-Z]','','g')
                        OR (last_of(officer) IS NOT NULL AND upper(legal_name) LIKE '%' || upper(last_of(officer)) || '%'
                            AND first_of(officer) IS NOT NULL AND upper(legal_name) LIKE '%' || upper(first_of(officer)) || '%')), false) AS is_proprietor
        FROM fm_off WHERE NOT is_org(officer) AND len(name_tokens(officer)) >= 2""")
    ct = dict(common); ct.update({
        "contact_id": "hid(lower(f.officer) || '|dot:' || f.dot_number)", "company_id": "hid('dot:' || f.dot_number)",
        "first_name": "first_of(f.officer)", "last_name": "last_of(f.officer)", "full_name": "proper(f.officer)",
        "original_job_title": "CASE WHEN f.is_proprietor THEN 'Company officer of sole proprietorship (FMCSA MCS-150)' ELSE 'Company officer ' || f.n || ' (FMCSA MCS-150, title not published)' END",
        "normalized_job_title": "CASE WHEN f.is_proprietor THEN 'Proprietor' END", "all_roles": "CASE WHEN f.is_proprietor THEN 'Proprietor' END",
        "decision_maker_class": "CASE WHEN f.is_proprietor THEN 'owner' ELSE 'ambiguous' END",
        "ambiguity_reason": "CASE WHEN NOT f.is_proprietor THEN 'FMCSA company officer listed without a title' || coalesce(' (' || f.business_org_desc || ')', ' (organization type not reported)') END",
        "company_name": "proper(coalesce(f.dba_name, f.legal_name))", "legal_company_name": "f.legal_name",
        "business_address": "CASE WHEN NOT f.sole_prop THEN proper(f.phy_street) END",
        "business_telephone": "CASE WHEN NOT f.sole_prop THEN phone10(f.phone) END",
        "employee_count": "CASE WHEN try_cast(f.total_drivers AS INTEGER) > 0 THEN 'drivers: ' || f.total_drivers END",
        "employment_verification_status": "'source_attested:' || coalesce(strftime(f.upd, '%Y-%m-%d'), 'unknown')",
        "email_verification_status": "'not_checked'",
        "confidence_score": f"CASE WHEN f.is_proprietor THEN 75 ELSE 40 END - {staleness_penalty('f.upd')}",
        "suppression_status": "'none'",
        "notes": "'fleet power units: ' || coalesce(f.power_units,'?') || CASE WHEN f.sole_prop THEN '; sole proprietor: street address and phone withheld (may be residential/personal)' ELSE '' END || '; cell phone in source excluded'",
    })
    n = write(con, f"SELECT {project(CONTACT_COLUMNS, ct)} FROM fm_off2 f", ROOT / f"processed-data/{SRC}/contacts.parquet")
    log_processing(ROOT / f"processed-data/{SRC}/contacts.parquet", n, {"companies": n_comp})

# ------------------------------------------------------------------ Oregon (companies only)
if "or" in todo:
    SRC = "or_active_businesses"
    LIC = "data.oregon.gov open data (public domain). Oregon SOS Corporation Division."
    con.execute(f"""CREATE OR REPLACE TABLE orb AS SELECT * FROM {pages(SRC)}""")
    con.execute("""CREATE OR REPLACE TABLE orc AS SELECT registry_number, any_value(business_name) business_name, any_value(entity_type) entity_type,
        any_value(registry_date) registry_date,
        any_value(CASE WHEN associated_name_type='PRINCIPAL PLACE OF BUSINESS' THEN address END) addr,
        any_value(CASE WHEN associated_name_type='PRINCIPAL PLACE OF BUSINESS' THEN city END) city,
        any_value(CASE WHEN associated_name_type='PRINCIPAL PLACE OF BUSINESS' THEN state END) state,
        any_value(CASE WHEN associated_name_type='PRINCIPAL PLACE OF BUSINESS' THEN zip END) zip,
        any_value(jurisdiction) jurisdiction
      FROM orb GROUP BY registry_number""")
    comp = {"company_id": "hid('or:' || registry_number)", "company_name": "proper(business_name)", "legal_company_name": "business_name",
            "industry": "name_industry(business_name)", "subindustry": "name_subindustry(business_name)",
            "industry_basis": "CASE WHEN name_industry(business_name) IS NOT NULL THEN 'company_name_keywords' END",
            "year_established": "year(try_cast(registry_date AS TIMESTAMP))", "hq_city": "proper(city)", "hq_state": "state",
            "hq_zip": "zip5(zip)", "country": "CASE WHEN state ~ '^[A-Z]{2}$' THEN 'US' END", "business_address": "proper(addr)",
            "entity_type": "entity_type", "status": "'active'", "source_provider": "'Oregon Secretary of State'",
            "source_id": f"'{SRC}'", "source_record_id": "registry_number",
            "source_url": "'https://egov.sos.state.or.us/br/pkg_web_name_srch_inq.show_detl?p_be_rsn=&p_srce=BR_CORP&p_print=FALSE&p_regist_nbr=' || registry_number",
            "source_publication_date": "DATE '2026-12-01'", "date_acquired": f"DATE '{TODAY}'", "licensing_restrictions": f"'{LIC}'"}
    n_comp = write(con, f"SELECT {project(COMPANY_COLUMNS, comp)} FROM orc", ROOT / f"processed-data/{SRC}/companies.parquet")
    excluded = con.execute("SELECT associated_name_type, count(*) FROM orb WHERE last_name IS NOT NULL GROUP BY 1").fetchall()
    log_processing(ROOT / f"processed-data/{SRC}/companies.parquet", n_comp, {"people_not_imported_agents_or_reps": dict(excluded)})
