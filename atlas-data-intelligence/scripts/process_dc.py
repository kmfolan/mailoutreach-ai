#!/usr/bin/env python3
"""District of Columbia DLCP corporate registrations + beneficial owners (opendata.dc.gov, CC BY 4.0).

DC requires every registered entity to list its beneficial owners (persons owning or controlling the entity),
so a listed individual is classed as OWNER. The owners' own addresses were not downloaded. Only entities that
are active are used. Names are published as free text ("First Last"); a minority are written surname-first,
so first/last may be swapped on some rows (noted in the record).
"""
from pipeline_common import *
from atlas_normalize import ORG_NAME_SQL

LIC = "CC BY 4.0 - District of Columbia (opendata.dc.gov). Attribution required. Outreach subject to CAN-SPAM/TCPA."
con = connect()
j = lambda s: f"read_json('{ROOT}/raw-data/{s}/pages/page_*.jsonl', format='newline_delimited', union_by_name=true)"
con.execute(f"""CREATE TABLE reg AS SELECT * FROM {j('dc_corporate_registrations')}
    WHERE ENTITY_STATUS ILIKE 'Active%' QUALIFY row_number() OVER (PARTITION BY FILE_NUMBER ORDER BY OBJECTID DESC) = 1""")
SRC = "dc_corporate_registrations"
comp = {
    "company_id": "hid('dc:' || FILE_NUMBER)", "company_name": "proper(BUSINESS_NAME)", "legal_company_name": "BUSINESS_NAME",
    "industry": "name_industry(BUSINESS_NAME)", "subindustry": "name_subindustry(BUSINESS_NAME)",
    "industry_basis": "CASE WHEN name_industry(BUSINESS_NAME) IS NOT NULL THEN 'company_name_keywords' END",
    "year_established": "year(make_timestamp(EFFECTIVE_DATE::BIGINT * 1000))",
    "hq_city": "proper(BUSINESS_CITY)", "hq_state": "BUSINESS_STATE", "hq_zip": "zip5(ZIPCODE)",
    "country": "CASE WHEN coalesce(BUSINESS_COUNTRY, 'US') IN ('US','USA','UNITED STATES') THEN 'US' ELSE BUSINESS_COUNTRY END",
    "business_address": "BUSNIESS_ADDRESS_LINE1", "entity_type": "MODELTYPE", "status": "ENTITY_STATUS",
    "source_provider": "'DC Department of Licensing and Consumer Protection'", "source_id": f"'{SRC}'", "source_record_id": "FILE_NUMBER",
    "source_url": "'https://opendata.dc.gov/ (Corporate Registration, file ' || FILE_NUMBER || ')'",
    "licensing_restrictions": f"'{LIC}'", "date_acquired": f"DATE '{TODAY}'", "last_updated": f"DATE '{TODAY}'",
}
n_comp = write(con, f"SELECT {project(COMPANY_COLUMNS, comp)} FROM reg", ROOT / f"processed-data/{SRC}/companies.parquet")
con.execute(r"""CREATE OR REPLACE MACRO tok(n) AS list_filter(string_split(regexp_replace(trim(n), '[^A-Za-z\-'' ]', ' ', 'g'), ' '),
                lambda x: x <> '' AND upper(x) NOT IN ('JR','SR','II','III','IV','MR','MRS','MS','DR','ESQ','ORGANIZER','MEMBER','MANAGER','OWNER','PRESIDENT','CEO','MANAGING','PARTNER','DIRECTOR','AGENT','REGISTERED','SOLE'));""")
con.execute(f"""CREATE TABLE bo AS SELECT b.*, tok(b.NAME) tk FROM {j('dc_beneficial_owners')} b
    WHERE b.STATUS ILIKE 'Active%' AND NOT regexp_matches(upper(b.NAME), '{ORG_NAME_SQL}')
    QUALIFY row_number() OVER (PARTITION BY b.INITIALFILENUMBER, upper(b.NAME)) = 1""")
ct = {k: v for k, v in comp.items() if k in {c for c, _ in CONTACT_COLUMNS}}
ct.update({
    "contact_id": "hid(lower(tk[1] || '|' || tk[-1] || '|dc:' || INITIALFILENUMBER))", "first_name": "tk[1]", "last_name": "tk[-1]",
    "full_name": "array_to_string(tk, ' ')", "original_job_title": "'Beneficial owner'", "normalized_job_title": "'Owner'",
    "all_roles": "'owner'", "decision_maker_class": "'owner'", "source_record_id": "INITIALFILENUMBER || ':' || NAME",
    "employment_verification_status": "'source_attested:dc_beneficial_owner_active_entity'", "email_verification_status": "'not_checked'",
    "suppression_status": "'none'", "confidence_score": "70",
    "notes": "'Listed beneficial owner of an active DC-registered entity. Name is free text in the source; first/last order not guaranteed.'",
    "source_publication_date": "make_timestamp(DCS_LAST_MOD_DTTM::BIGINT * 1000)::DATE",
})
n = write(con, f"SELECT {project(CONTACT_COLUMNS, ct)} FROM bo JOIN reg ON reg.FILE_NUMBER = bo.INITIALFILENUMBER WHERE len(tk) BETWEEN 2 AND 5",
          ROOT / f"processed-data/{SRC}/contacts.parquet")
log_processing(ROOT / f"processed-data/{SRC}/contacts.parquet", n, {"companies": n_comp, "by_class": {"owner": n}})
print("dc companies", n_comp, "owners", n)
