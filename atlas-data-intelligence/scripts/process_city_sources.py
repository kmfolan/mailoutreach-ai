#!/usr/bin/env python3
"""City/state owner datasets -> standardized contacts/companies.

  chicago_business_owners  + chicago_business_licenses (active, AAI)
        Owner rows of currently licensed Chicago businesses. Only individuals (first+last name) become contacts;
        titles run through classify_title (President->c_suite, Sole Proprietor/Managing Member->owner,
        Member/Shareholder/Partner/Individual->ambiguous, Secretary/VP/Manager/Other->excluded).
        Company address/industry from the license; address withheld when the account holds a Home Occupation license
        or the person is a sole proprietor (premises may be a residence).
  de_trade_names            Delaware trade-name filings: affiant name + affiant title for the owning company.
        Phone/address kept only when the owner is an organisation (not an individual).
  nyc_sbs_certified         NYC SBS certified M/WBE/EBE firms: NAICS, phone, website, establishment date -> companies.
        The listed contact has no title -> ambiguous (certification requires a >=51% owner, but the listed contact
        is not necessarily that owner).
  nyc_hpd_contacts          NYC HPD building registrations. Only HeadOfficer/Officer of corporate/LLC/partnership owners;
        condos, co-ops, HDFCs, trusts, estates, individual and joint owners are excluded (individual owners' addresses
        may be residential). Company = the registration's CorporateOwner; address = the corporate owner's business address.
Usage: python3 scripts/process_city_sources.py [chicago de nycsbs hpd]
"""
import sys
from pipeline_common import *
from atlas_normalize import ORG_NAME_SQL

con = connect()
con.execute(f"CREATE OR REPLACE MACRO is_org(n) AS regexp_matches(upper(coalesce(n,'')), '{ORG_NAME_SQL}')")
con.execute("CREATE OR REPLACE MACRO zipfix(z) AS CASE WHEN regexp_matches(coalesce(z,''), '^\\d{3,4}$') THEN lpad(z, 5, '0') ELSE zip5(z) END")


def pages(src):
    return f"read_csv('{ROOT}/raw-data/{src}/pages/page_*.csv', all_varchar=true, header=true, union_by_name=true)"


def have(src):
    return any((ROOT / f"raw-data/{src}/pages").glob("page_*.csv"))


todo = sys.argv[1:] or ["chicago", "de", "nycsbs", "hpd"]
BASE_CT = {"email_verification_status": "'not_checked'", "suppression_status": "'none'", "date_acquired": f"DATE '{TODAY}'"}

# ------------------------------------------------------------------ Chicago
if "chicago" in todo and have("chicago_business_owners") and have("chicago_business_licenses"):
    SRC = "chicago_business_owners"
    LIC = "City of Chicago data portal terms of use (free reuse, no warranty). Outreach subject to CAN-SPAM/TCPA."
    con.execute(f"""CREATE OR REPLACE TABLE chl AS SELECT * FROM {pages('chicago_business_licenses')} WHERE license_status='AAI'""")
    con.execute("""CREATE OR REPLACE TABLE chacct AS
      SELECT account_number,
             arg_max(legal_name, coalesce(date_issued,'')) legal_name, arg_max(doing_business_as_name, coalesce(date_issued,'')) dba,
             arg_min(address, coalesce(try_cast(site_number AS INT), 999)) address, arg_min(city, coalesce(try_cast(site_number AS INT), 999)) city,
             arg_min(state, coalesce(try_cast(site_number AS INT), 999)) state, arg_min(zip_code, coalesce(try_cast(site_number AS INT), 999)) zip,
             string_agg(DISTINCT business_activity, '; ') activities, string_agg(DISTINCT license_description, '; ') lic_types,
             bool_or(license_description ILIKE '%home occupation%') home_occ, count(DISTINCT site_number) n_sites,
             max(try_cast(date_issued AS TIMESTAMP))::DATE last_issued
      FROM chl GROUP BY account_number""")
    con.execute("""CREATE OR REPLACE TABLE chacct2 AS SELECT *,
        coalesce(CASE WHEN activities ILIKE '%Hair Services%' OR activities ILIKE '%Nail Services%' OR activities ILIKE '%Barber%'
                           OR activities ILIKE '%Massage%' OR activities ILIKE '%Tanning%' OR activities ILIKE '%Body Art%' THEN 'Personal care services'
                      WHEN activities ILIKE 'Training in%' OR activities ILIKE '%Arts of Combat%' THEN 'Education'
                      WHEN activities ILIKE '%Motor Vehicle Repair%' THEN 'Automotive dealerships'
                      WHEN activities ILIKE '%Home Repair%' THEN 'Residential builders'
                      WHEN activities ILIKE '%Preparation and Serving of Food%' OR activities ILIKE '%Consumption on Premises%' THEN 'Restaurants'
                      WHEN activities ILIKE '%Retail Sales%' OR activities ILIKE '%Fuel Filling Station%' THEN 'Retail' END,
                 name_industry(dba), name_industry(legal_name), name_industry(lic_types)) ind,
        CASE WHEN activities ILIKE '%Motor Vehicle Repair%' THEN 'Auto repair & service' WHEN activities ILIKE '%Home Repair%' THEN 'Home repair'
             ELSE coalesce(name_subindustry(dba), name_subindustry(legal_name)) END subind,
        CASE WHEN regexp_matches(coalesce(activities,''), '(?i)hair services|nail services|barber|massage|tanning|body art|^training in|arts of combat|motor vehicle repair|home repair|retail sales|fuel filling|preparation and serving of food|consumption on premises') THEN 'license_business_activity'
             WHEN coalesce(name_industry(dba), name_industry(legal_name)) IS NOT NULL THEN 'company_name_keywords'
             WHEN name_industry(lic_types) IS NOT NULL THEN 'license_type' END ind_basis
      FROM chacct""")
    common = {
        "company_id": "hid('chi:' || a.account_number)", "company_name": "proper(coalesce(a.dba, a.legal_name))",
        "legal_company_name": "a.legal_name", "industry": "a.ind", "subindustry": "a.subind", "industry_basis": "a.ind_basis",
        "hq_city": "proper(a.city)", "hq_state": "a.state", "hq_zip": "zip5(a.zip)", "country": "'US'",
        "source_provider": "'City of Chicago - Business Licenses / Business Owners'", "source_publication_date": "a.last_issued",
        "licensing_restrictions": f"'{LIC}'", "date_acquired": f"DATE '{TODAY}'", "last_updated": f"DATE '{TODAY}'",
    }
    comp = dict(common); comp.update({
        "dba_name": "a.dba", "business_address": "CASE WHEN NOT a.home_occ THEN proper(a.address) END",
        "number_of_locations": "a.n_sites", "status": "'active'", "entity_type": "a.lic_types",
        "source_id": "'chicago_business_licenses'", "source_record_id": "a.account_number",
        "source_url": "'https://data.cityofchicago.org/resource/uupf-x98q.json?account_number=' || a.account_number"})
    n_comp = write(con, f"SELECT {project(COMPANY_COLUMNS, comp)} FROM chacct2 a",
                   ROOT / "processed-data/chicago_business_licenses/companies.parquet")
    con.execute(f"""CREATE OR REPLACE TABLE cho AS SELECT * FROM {pages(SRC)}
                    WHERE owner_first_name IS NOT NULL AND owner_last_name IS NOT NULL AND owner_name IS NULL""")
    titles = [r[0] for r in con.execute("SELECT DISTINCT owner_title FROM cho WHERE owner_title IS NOT NULL").fetchall()]
    register_title_map(con, titles)
    con.execute("""UPDATE title_map SET dm_class='ambiguous' WHERE upper(raw_title) = 'INDIVIDUAL'""")
    ct = dict(common); ct.update(BASE_CT); ct.update({
        "contact_id": "hid(lower(o.owner_first_name || ' ' || o.owner_last_name) || '|chi:' || o.account_number)",
        "first_name": "proper(o.owner_first_name)", "last_name": "proper(o.owner_last_name)",
        "full_name": "proper(concat_ws(' ', o.owner_first_name, nullif(o.owner_middle_initial,''), o.owner_last_name))",
        "original_job_title": "o.owner_title", "normalized_job_title": "t.normalized_title", "all_roles": "t.all_roles",
        "decision_maker_class": "t.dm_class",
        "ambiguity_reason": "CASE WHEN t.dm_class='ambiguous' THEN 'Chicago license owner title \"' || o.owner_title || '\" indicates an ownership stake or listing but not a qualifying owner/executive role' END",
        "business_address": "CASE WHEN NOT a.home_occ AND t.normalized_title <> 'Proprietor' AND upper(o.owner_title) <> 'INDIVIDUAL' THEN proper(a.address) END",
        "source_id": f"'{SRC}'", "source_record_id": "o.account_number || ':' || upper(o.owner_last_name) || ':' || upper(o.owner_first_name)",
        "source_url": "'https://data.cityofchicago.org/resource/ezma-pppn.json?account_number=' || o.account_number",
        "employment_verification_status": "'source_attested:active_business_license'",
        "confidence_score": "CASE WHEN t.dm_class IN ('owner','c_suite','founder') THEN 70 ELSE 40 END",
        "notes": "'Owner listed on an active City of Chicago business license account (license issued ' || coalesce(a.last_issued::VARCHAR,'?') || '). Home/residential addresses withheld.'",
    })
    n = write(con, f"""SELECT {project(CONTACT_COLUMNS, ct)} FROM cho o JOIN chacct2 a USING (account_number)
                       JOIN title_map t ON t.raw_title = o.owner_title WHERE t.dm_class <> 'nonqualifying'
                       QUALIFY row_number() OVER (PARTITION BY contact_id ORDER BY t.dm_class) = 1""",
              ROOT / f"processed-data/{SRC}/contacts.parquet")
    log_processing(ROOT / f"processed-data/{SRC}/contacts.parquet", n, {"companies": n_comp})

# ------------------------------------------------------------------ Delaware trade names
if "de" in todo and have("de_trade_names"):
    SRC = "de_trade_names"
    LIC = "Delaware Open Data terms (free reuse). Outreach subject to CAN-SPAM/TCPA."
    con.execute(f"""CREATE OR REPLACE TABLE de AS SELECT *, is_org(owner_company__c) org,
        coalesce(name_industry(business_nature__c), name_industry(trade_name__c), name_industry(owner_company__c)) ind,
        coalesce(name_subindustry(business_nature__c), name_subindustry(trade_name__c)) subind
      FROM {pages(SRC)} WHERE trade_name__c IS NOT NULL""")
    common = {
        "company_id": "hid('detn:' || coalesce(upper(owner_company__c), upper(trade_name__c)))",
        "company_name": "CASE WHEN org THEN owner_company__c ELSE trade_name__c END",
        "legal_company_name": "CASE WHEN org THEN owner_company__c END",
        "industry": "ind", "subindustry": "subind", "industry_basis": "CASE WHEN ind IS NOT NULL THEN 'business_nature_keywords' END",
        "year_established": "year(try_strptime(formation_date__c, '%Y%m%d'))",
        "hq_city": "CASE WHEN org THEN proper(city__c) END", "hq_state": "state__c", "hq_zip": "CASE WHEN org THEN zip5(zip__c) END",
        "country": "'US'", "business_address": "CASE WHEN org THEN streetaddressline1__c END",
        "business_telephone": "CASE WHEN org THEN phone10(phone_number__c) END",
        "source_provider": "'Delaware Division of Revenue - Trade Names'", "source_id": f"'{SRC}'",
        "source_record_id": "assignedfilingid__c", "source_url": "'https://data.delaware.gov/resource/i7m4-42sn.json?assignedfilingid__c=' || assignedfilingid__c",
        "source_publication_date": "try_strptime(change_date__c, '%Y%m%d')::DATE", "licensing_restrictions": f"'{LIC}'",
        "date_acquired": f"DATE '{TODAY}'", "last_updated": f"DATE '{TODAY}'",
    }
    comp = dict(common); comp.update({"dba_name": "trade_name__c", "status": "'active'", "entity_type": "'Trade name filing'"})
    n_comp = write(con, f"SELECT {project(COMPANY_COLUMNS, comp)} FROM de QUALIFY row_number() OVER (PARTITION BY company_id ORDER BY change_date__c DESC) = 1",
                   ROOT / f"processed-data/{SRC}/companies.parquet")
    titles = [r[0] for r in con.execute("SELECT DISTINCT affiant_title__c FROM de WHERE affiant_title__c IS NOT NULL").fetchall()]
    register_title_map(con, titles)
    con.execute(r"""CREATE OR REPLACE MACRO tok(n) AS list_filter(string_split(regexp_replace(upper(trim(n)), '[^A-Z\- '']', ' ', 'g'), ' '), lambda x: x <> '')""")
    ct = dict(common); ct.update(BASE_CT); ct.update({
        "contact_id": "hid(lower(affiant_name__c) || '|' || company_id)",
        "first_name": "proper(tok(affiant_name__c)[1])", "last_name": "proper(tok(affiant_name__c)[-1])", "full_name": "proper(affiant_name__c)",
        "original_job_title": "affiant_title__c", "normalized_job_title": "t.normalized_title", "all_roles": "t.all_roles",
        "decision_maker_class": "t.dm_class",
        "ambiguity_reason": "CASE WHEN t.dm_class='ambiguous' THEN 'Trade-name affiant title \"' || affiant_title__c || '\" does not establish ownership or C-suite role' END",
        "employment_verification_status": "'source_attested:trade_name_affidavit'",
        "confidence_score": "CASE WHEN t.dm_class IN ('owner','c_suite','founder') THEN 75 ELSE 40 END",
        "notes": "'Affiant on a Delaware trade-name filing; affiant title self-reported. For individual owners phone/address withheld.'",
    })
    # project() references company_id inside contact_id; compute in a subquery
    n = write(con, f"""SELECT {project(CONTACT_COLUMNS, ct)} FROM (SELECT *, {common['company_id']} AS company_id FROM de) de
                       JOIN title_map t ON t.raw_title = de.affiant_title__c
                       WHERE t.dm_class <> 'nonqualifying' AND len(tok(affiant_name__c)) >= 2 AND NOT is_org(affiant_name__c)
                       QUALIFY row_number() OVER (PARTITION BY contact_id ORDER BY change_date__c DESC) = 1""",
              ROOT / f"processed-data/{SRC}/contacts.parquet")
    log_processing(ROOT / f"processed-data/{SRC}/contacts.parquet", n, {"companies": n_comp})

# ------------------------------------------------------------------ NYC SBS certified firms
if "nycsbs" in todo and have("nyc_sbs_certified"):
    SRC = "nyc_sbs_certified"
    LIC = "NYC Open Data terms of use (free reuse). Outreach subject to CAN-SPAM/TCPA."
    con.execute(f"""CREATE OR REPLACE TABLE sbs AS SELECT *,
        CASE WHEN vendor_formal_name IS NULL OR vendor_formal_name LIKE 'ERROR%' THEN vendor_dba ELSE vendor_formal_name END AS legal,
        clean_domain(website) AS dom FROM {pages(SRC)}""")
    con.execute("""CREATE OR REPLACE TABLE sbs2 AS SELECT s.*, coalesce(nm.industry, name_industry(legal)) ind, nm.subindustry subind,
        CASE WHEN nm.industry IS NOT NULL THEN 'naics:' || id6_digit_naics_code WHEN name_industry(legal) IS NOT NULL THEN 'company_name_keywords' END ind_basis
      FROM sbs s LEFT JOIN LATERAL (SELECT industry, subindustry FROM naics_map m
                 WHERE starts_with(coalesce(s.id6_digit_naics_code,''), m.prefix) ORDER BY m.plen DESC LIMIT 1) nm ON true""")
    common = {
        "company_id": "hid('nycsbs:' || account_number)", "company_name": "coalesce(vendor_dba, legal)", "legal_company_name": "legal",
        "company_website": "CASE WHEN dom IS NOT NULL THEN website END", "company_domain": "dom",
        "business_telephone": "phone10(telephone)", "industry": "ind", "subindustry": "subind", "industry_basis": "ind_basis",
        "naics_code": "id6_digit_naics_code", "year_established": "year(try_cast(date_of_establishment AS TIMESTAMP))",
        "hq_city": "proper(city)", "hq_state": "state", "hq_zip": "zipfix(zip)", "country": "'US'",
        "business_address": "concat_ws(', ', address1, nullif(address2,''))",
        "source_provider": "'NYC Dept. of Small Business Services - Certified Business List'", "source_id": f"'{SRC}'",
        "source_record_id": "account_number", "source_url": "'https://data.cityofnewyork.us/resource/ci93-uc8s.json?account_number=' || account_number",
        "source_publication_date": f"DATE '{TODAY}'", "licensing_restrictions": f"'{LIC}'", "date_acquired": f"DATE '{TODAY}'",
        "last_updated": f"DATE '{TODAY}'",
    }
    comp = dict(common); comp.update({"dba_name": "vendor_dba", "status": "'certified:' || certification", "entity_type": "certification"})
    n_comp = write(con, f"SELECT {project(COMPANY_COLUMNS, comp)} FROM sbs2", ROOT / f"processed-data/{SRC}/companies.parquet")
    ct = dict(common); ct.update(BASE_CT); ct.update({
        "contact_id": "hid(lower(first_name || ' ' || last_name) || '|nycsbs:' || account_number)",
        "first_name": "proper(first_name)", "last_name": "proper(last_name)", "full_name": "proper(first_name || ' ' || last_name)",
        "original_job_title": "NULL", "decision_maker_class": "'ambiguous'",
        "ambiguity_reason": "'Listed contact of an NYC SBS ' || certification || '-certified firm; certification requires a >=51% owner but the contact''s role is not published'",
        "employment_verification_status": "'source_attested:certification_contact'", "confidence_score": "45",
        "notes": "'Certification renewal date ' || coalesce(cert_renewal_date,'?')",
    })
    n = write(con, f"SELECT {project(CONTACT_COLUMNS, ct)} FROM sbs2 WHERE first_name IS NOT NULL AND last_name IS NOT NULL",
              ROOT / f"processed-data/{SRC}/contacts.parquet")
    log_processing(ROOT / f"processed-data/{SRC}/contacts.parquet", n, {"companies": n_comp})

# ------------------------------------------------------------------ NYC HPD registration contacts
if "hpd" in todo and have("nyc_hpd_contacts"):
    SRC = "nyc_hpd_contacts"
    LIC = "NYC Open Data terms of use (free reuse). Outreach subject to CAN-SPAM/TCPA."
    OK_DESC = "('CORP','LLC','GEN.PART','PARTNERSHIP/LLC','INC','LP','L.P.')"
    con.execute(f"CREATE OR REPLACE TABLE hpd AS SELECT * FROM {pages(SRC)}")
    con.execute(f"""CREATE OR REPLACE TABLE hpd_co AS SELECT registrationid, arg_min(corporationname, registrationcontactid) corp,
          arg_min(concat_ws(' ', businesshousenumber, businessstreetname, nullif(businessapartment,'')), registrationcontactid) addr,
          arg_min(businesscity, registrationcontactid) city, arg_min(businessstate, registrationcontactid) st, arg_min(businesszip, registrationcontactid) zip
        FROM hpd WHERE type='CorporateOwner' AND corporationname IS NOT NULL GROUP BY 1""")
    con.execute(f"""CREATE OR REPLACE TABLE hpd_p AS SELECT h.*, c.corp, c.addr, c.city, c.st, c.zip, hid('hpd:' || name_key(c.corp)) AS cid
        FROM hpd h JOIN hpd_co c USING (registrationid)
        WHERE h.type IN ('HeadOfficer','Officer') AND upper(trim(coalesce(h.contactdescription,''))) IN {OK_DESC}
          AND h.firstname IS NOT NULL AND h.lastname IS NOT NULL""")
    titles = [r[0] for r in con.execute("SELECT DISTINCT title FROM hpd_p WHERE title IS NOT NULL").fetchall()]
    register_title_map(con, titles)
    common = {
        "company_id": "cid", "company_name": "proper(corp)", "legal_company_name": "corp",
        "industry": "'Real estate'", "subindustry": "'Residential property ownership'", "industry_basis": "'source:hpd_building_registration'",
        "hq_city": "proper(city)", "hq_state": "st", "hq_zip": "zip5(zip)", "country": "'US'", "business_address": "proper(addr)",
        "source_provider": "'NYC HPD - Registration Contacts'", "source_id": f"'{SRC}'",
        "source_url": "'https://data.cityofnewyork.us/resource/feu5-w2e2.json?registrationid=' || registrationid",
        "source_publication_date": f"DATE '{TODAY}'", "licensing_restrictions": f"'{LIC}'", "date_acquired": f"DATE '{TODAY}'",
        "last_updated": f"DATE '{TODAY}'",
    }
    comp = dict(common); comp.update({"source_record_id": "registrationid", "status": "'registered'", "entity_type": "'Building owner entity'"})
    n_comp = write(con, f"SELECT {project(COMPANY_COLUMNS, comp)} FROM hpd_p QUALIFY row_number() OVER (PARTITION BY cid ORDER BY registrationid DESC) = 1",
                   ROOT / f"processed-data/{SRC}/companies.parquet")
    ct = dict(common); ct.update(BASE_CT); ct.update({
        "contact_id": "hid(lower(firstname || ' ' || lastname) || '|' || cid)", "company_id": "cid",
        "first_name": "proper(firstname)", "last_name": "proper(lastname)", "full_name": "proper(firstname || ' ' || lastname)",
        "original_job_title": "coalesce(title, type)", "normalized_job_title": "t.normalized_title", "all_roles": "t.all_roles",
        "decision_maker_class": "coalesce(t.dm_class, 'ambiguous')",
        "ambiguity_reason": "CASE WHEN coalesce(t.dm_class,'ambiguous')='ambiguous' THEN 'HPD ' || type || ' of a building-owner entity' || CASE WHEN title IS NULL THEN ' with no title' ELSE ' titled \"' || title || '\"' END END",
        "source_record_id": "registrationcontactid", "employment_verification_status": "'source_attested:hpd_registration'",
        "confidence_score": "CASE WHEN t.dm_class IN ('owner','c_suite','founder') THEN 65 ELSE 35 END",
        "notes": "'Officer of a NYC residential building-owner entity (often a single-purpose LLC/partnership). Officer''s own address excluded.'",
    })
    n = write(con, f"""SELECT {project(CONTACT_COLUMNS, ct)} FROM hpd_p LEFT JOIN title_map t ON t.raw_title = hpd_p.title
                       WHERE coalesce(t.dm_class, 'ambiguous') <> 'nonqualifying' AND NOT is_org(firstname || ' ' || lastname)
                       QUALIFY row_number() OVER (PARTITION BY contact_id ORDER BY registrationid DESC) = 1""",
              ROOT / f"processed-data/{SRC}/contacts.parquet")
    log_processing(ROOT / f"processed-data/{SRC}/contacts.parquet", n, {"companies": n_comp})
