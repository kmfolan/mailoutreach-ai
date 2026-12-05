#!/usr/bin/env python3
"""SEC Form D quarterly data sets -> standardized contacts/companies.

Related persons are reported as Executive Officer / Director / Promoter. A
specific title is taken from (a) the relationship clarification text or (b) the
signature block title when the signer is the same person in the same filing.
Without a specific title, 'Executive Officer' is routed to ambiguous roles;
Director-only persons are excluded (directors are non-qualifying).
Only the most recent filing per issuer (CIK) and per person is kept.
"""
import glob, subprocess, zipfile
from pipeline_common import *
from atlas_normalize import US_STATES, ORG_NAME_SQL

SRC = "sec_form_d"
LIC = ("US Government public domain (SEC EDGAR). SEC fair-access policy applies to re-download. "
       "Outreach subject to CAN-SPAM; not an endorsement by SEC.")
ext = ROOT / "raw-data/sec_form_d/extracted"
ext.mkdir(parents=True, exist_ok=True)
for z in sorted(glob.glob(str(ROOT / "raw-data/sec_form_d/*.zip"))):
    q = Path(z).stem
    if not (ext / q).exists():
        with zipfile.ZipFile(z) as zf:
            zf.extractall(ext / q)

con = connect()
def tsv(name):
    return (f"read_csv('{ext}/*/*/{name}.tsv', delim='\\t', header=true, all_varchar=true, union_by_name=true, "
            f"quote='\"', escape='\"', ignore_errors=true, null_padding=true, strict_mode=false)")

con.execute(f"CREATE TABLE sub AS SELECT ACCESSIONNUMBER acc, try_strptime(FILING_DATE, '%d-%b-%Y')::DATE filing_date, SUBMISSIONTYPE stype FROM {tsv('FORMDSUBMISSION')}")
con.execute(f"CREATE TABLE iss AS SELECT * FROM {tsv('ISSUERS')} WHERE IS_PRIMARYISSUER_FLAG='YES'")
con.execute(f"CREATE TABLE off AS SELECT ACCESSIONNUMBER acc, INDUSTRYGROUPTYPE ind_group, INVESTMENTFUNDTYPE fund_type, REVENUERANGE revenue FROM {tsv('OFFERING')}")
con.execute(f"CREATE TABLE rp AS SELECT * FROM {tsv('RELATEDPERSONS')}")
con.execute(f"CREATE TABLE sig AS SELECT ACCESSIONNUMBER acc, NAMEOFSIGNER signer, SIGNATURETITLE sig_title FROM {tsv('SIGNATURES')}")
print({t: con.execute(f"SELECT count(*) FROM {t}").fetchone()[0] for t in ["sub", "iss", "off", "rp", "sig"]}, flush=True)

# latest filing per CIK
con.execute("""
CREATE TABLE latest_issuer AS
SELECT * FROM (
  SELECT i.*, s.filing_date, o.ind_group, o.fund_type, o.revenue,
         row_number() OVER (PARTITION BY i.CIK ORDER BY s.filing_date DESC NULLS LAST, i.ACCESSIONNUMBER DESC) rn
  FROM iss i JOIN sub s ON s.acc = i.ACCESSIONNUMBER LEFT JOIN off o ON o.acc = i.ACCESSIONNUMBER) WHERE rn = 1
""")
us = ",".join(f"'{s}'" for s in sorted(US_STATES))

# persons: attach issuer of their filing + signature title; keep latest per (CIK, name)
con.execute(f"""
CREATE TABLE persons AS
SELECT * FROM (
  SELECT r.*, i.CIK cik, s.filing_date,
    (SELECT first(g.sig_title) FROM sig g WHERE g.acc = r.ACCESSIONNUMBER
       AND regexp_replace(lower(g.signer), '[^a-z]', '', 'g') IN (
         regexp_replace(lower(r.FIRSTNAME || r.LASTNAME), '[^a-z]', '', 'g'),
         regexp_replace(lower(r.FIRSTNAME || coalesce(r.MIDDLENAME,'') || r.LASTNAME), '[^a-z]', '', 'g'))) AS sig_title,
    row_number() OVER (PARTITION BY i.CIK, lower(r.FIRSTNAME), lower(r.LASTNAME) ORDER BY s.filing_date DESC NULLS LAST) rn
  FROM rp r JOIN iss i ON i.ACCESSIONNUMBER = r.ACCESSIONNUMBER JOIN sub s ON s.acc = r.ACCESSIONNUMBER
  WHERE coalesce(lower(trim(r.FIRSTNAME)),'') NOT IN ('', 'n/a', 'na', 'none', '-', 'n.a.')
    AND r.LASTNAME IS NOT NULL
    AND NOT regexp_matches(coalesce(r.FIRSTNAME,'') || ' ' || coalesce(r.LASTNAME,''), '{ORG_NAME_SQL}')) WHERE rn = 1
""")
con.execute("""CREATE TABLE persons2 AS SELECT *,
  CASE WHEN lower(trim(RELATIONSHIPCLARIFICATION)) = lower(trim(sig_title)) THEN trim(sig_title)
       ELSE nullif(concat_ws('; ', nullif(trim(RELATIONSHIPCLARIFICATION),''), nullif(trim(sig_title),'')), '') END AS title_raw,
  concat_ws(', ', RELATIONSHIP_1, RELATIONSHIP_2, RELATIONSHIP_3) AS relationships FROM persons""")
titles = [r[0] for r in con.execute("SELECT DISTINCT title_raw FROM persons2 WHERE title_raw IS NOT NULL").fetchall()]
register_title_map(con, titles)

con.execute(f"""CREATE TABLE persons3 AS SELECT p.*,
  CASE WHEN tm.dm_class = 'owner' AND li.ind_group = 'Pooled Investment Fund'
            AND regexp_matches(upper(p.title_raw), 'GENERAL PARTNER|MANAGING MEMBER|MANAGER') THEN 'ambiguous'
       WHEN tm.dm_class IN ('owner','founder','c_suite') THEN tm.dm_class
       WHEN p.relationships LIKE '%Executive Officer%' OR p.relationships LIKE '%Promoter%' THEN 'ambiguous'
       ELSE 'nonqualifying' END AS dm_class,
  CASE WHEN tm.dm_class = 'owner' AND li.ind_group = 'Pooled Investment Fund'
            AND regexp_matches(upper(p.title_raw), 'GENERAL PARTNER|MANAGING MEMBER|MANAGER') THEN NULL ELSE tm.normalized_title END AS normalized_title,
  tm.all_roles FROM persons2 p LEFT JOIN title_map tm ON tm.raw_title = p.title_raw
  LEFT JOIN latest_issuer li ON li.CIK = p.cik""")

common = {
    "industry": "sm.industry", "subindustry": "coalesce(sm.subindustry, li.fund_type)",
    "industry_basis": "'sec_form_d_industry_group:' || li.ind_group",
    "sic_code": None, "estimated_revenue": "CASE WHEN li.revenue NOT IN ('Decline to Disclose','Not Applicable') THEN li.revenue END",
    "year_established": "try_cast(li.YEAROFINC_VALUE_ENTERED AS INTEGER)",
    "hq_city": "proper(li.CITY)", "hq_state": f"CASE WHEN li.STATEORCOUNTRY IN ({us}) THEN li.STATEORCOUNTRY END",
    "hq_zip": f"CASE WHEN li.STATEORCOUNTRY IN ({us}) THEN zip5(li.ZIPCODE) ELSE li.ZIPCODE END",
    "country": f"CASE WHEN li.STATEORCOUNTRY IN ({us}) THEN 'US' ELSE proper(li.STATEORCOUNTRYDESCRIPTION) END",
    "business_address": "proper(concat_ws(', ', nullif(li.STREET1,''), nullif(li.STREET2,'')))",
    "business_telephone": "coalesce(phone10(li.ISSUERPHONENUMBER), nullif(regexp_replace(li.ISSUERPHONENUMBER,'[^0-9+]','','g'),''))",
    "source_provider": "'SEC EDGAR Form D'", "source_id": f"'{SRC}'",
    "source_url": "'https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK=' || li.CIK || '&type=D'",
    "company_profile_url": "'https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK=' || li.CIK",
    "date_acquired": f"DATE '{TODAY}'", "licensing_restrictions": f"'{LIC}'",
}
comp = dict(common)
comp.update({"company_id": "hid('sec:' || li.CIK)", "company_name": "li.ENTITYNAME", "legal_company_name": "li.ENTITYNAME",
             "entity_type": "li.ENTITYTYPE", "status": "'filed Form D ' || strftime(li.filing_date, '%Y-%m-%d')",
             "source_record_id": "li.CIK", "source_publication_date": "li.filing_date", "last_updated": "li.filing_date"})
n_comp = write(con, f"SELECT {project(COMPANY_COLUMNS, comp)} FROM latest_issuer li LEFT JOIN sec_industry_map sm ON sm.\"group\" = li.ind_group",
               ROOT / f"processed-data/{SRC}/companies.parquet")

ct = dict(common)
ct.update({
    "contact_id": "hid(lower(p.FIRSTNAME || '|' || p.LASTNAME || '|sec:' || li.CIK))", "company_id": "hid('sec:' || li.CIK)",
    "first_name": "proper(p.FIRSTNAME)", "last_name": "proper(p.LASTNAME)",
    "full_name": "proper(concat_ws(' ', p.FIRSTNAME, nullif(p.MIDDLENAME,''), p.LASTNAME))",
    "original_job_title": "coalesce(p.title_raw, p.relationships)", "normalized_job_title": "p.normalized_title",
    "all_roles": "p.all_roles", "decision_maker_class": "p.dm_class",
    "ambiguity_reason": "CASE WHEN p.dm_class='ambiguous' AND p.title_raw IS NOT NULL AND li.ind_group='Pooled Investment Fund' THEN 'Fund GP/manager role (' || p.title_raw || ') - not an operating-company owner' WHEN p.dm_class='ambiguous' THEN 'Form D relationship \"' || p.relationships || '\" without a specific title' END",
    "company_name": "li.ENTITYNAME", "legal_company_name": "li.ENTITYNAME",
    "source_record_id": "li.CIK || ':' || p.ACCESSIONNUMBER || ':' || p.RELATEDPERSON_SEQ_KEY",
    "source_publication_date": "p.filing_date", "last_updated": "p.filing_date",
    "employment_verification_status": "'source_attested:' || strftime(p.filing_date, '%Y-%m-%d')",
    "email_verification_status": "'not_checked'",
    "confidence_score": f"CASE WHEN p.dm_class='ambiguous' THEN 45 ELSE 85 END - {staleness_penalty('p.filing_date')}",
    "suppression_status": "'none'",
    "notes": "'Related person on SEC Form D (' || p.relationships || ')' || CASE WHEN p.sig_title IS NOT NULL THEN '; title from signature block' ELSE '' END",
})
sql = (f"SELECT {project(CONTACT_COLUMNS, ct)} FROM persons3 p JOIN latest_issuer li ON li.CIK = p.cik "
       f"LEFT JOIN sec_industry_map sm ON sm.\"group\" = li.ind_group WHERE p.dm_class <> 'nonqualifying'")
n = write(con, sql, ROOT / f"processed-data/{SRC}/contacts.parquet")
nonq = con.execute("SELECT count(*) FROM persons3 WHERE dm_class='nonqualifying'").fetchone()[0]
log_processing(ROOT / f"processed-data/{SRC}/contacts.parquet", n, {"excluded_nonqualifying": nonq, "companies": n_comp})
