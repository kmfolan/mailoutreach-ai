#!/usr/bin/env python3
"""SEC insider transactions (Forms 3/4/5) quarterly data sets -> officers of public companies.

Rules (the reporting-owner relationship is self-declared on each SEC filing):
  * Officer with a qualifying title (CEO, CFO, COO, Chief ... Officer, President, Founder) -> executive.
  * Officer whose title is blank or only "See Remarks"           -> ambiguous (title not stated).
  * Officer with a non-qualifying title (EVP, SVP, General Counsel, Controller ...) -> dropped.
  * 10% owner who is an individual and not an officer           -> ambiguous (shareholder, not an executive).
  * Directors who are not officers                              -> dropped (directors are non-qualifying).
  * Entities (funds, LLCs, trusts) are never people             -> dropped.
Only the latest filing per issuer + reporting owner is kept, so the title is the most recent one reported.
Company location, SIC and phone come from the issuer's EDGAR BUSINESS address
(raw-data/sec_issuer_profiles/profiles.jsonl, fetched by fetch_sec_issuer_profiles.py); owners' own
addresses are never used.
"""
import glob, zipfile
from pipeline_common import *
from atlas_normalize import ORG_NAME_SQL, industry_from_us_sic

SRC = "sec_insider_345"
LIC = ("US Government public domain (SEC EDGAR insider transaction data sets). SEC fair-access policy applies to "
       "re-download. Outreach subject to CAN-SPAM; not an endorsement by SEC.")
stage = ROOT / "warehouse/stage/insider"
for z in sorted(glob.glob(str(ROOT / f"raw-data/{SRC}/*.zip"))):
    q = Path(z).stem.replace("_form345", "")
    if not (stage / q / "REPORTINGOWNER.tsv").exists():
        with zipfile.ZipFile(z) as zf:
            for m in ("SUBMISSION.tsv", "REPORTINGOWNER.tsv"):
                (stage / q).mkdir(parents=True, exist_ok=True)
                (stage / q / m).write_bytes(zf.read(m))

con = connect()
rd = lambda f: f"read_csv('{stage}/*/{f}', delim='\\t', header=true, all_varchar=true, quote='', union_by_name=true, ignore_errors=true, null_padding=true)"
con.execute(f"""CREATE TABLE f AS
  SELECT r.ACCESSION_NUMBER acc, r.RPTOWNERCIK owner_cik, trim(r.RPTOWNERNAME) owner_name, r.RPTOWNER_RELATIONSHIP rel,
         nullif(trim(r.RPTOWNER_TITLE), '') title, nullif(trim(r.RPTOWNER_TXT), '') rel_text,
         s.ISSUERCIK cik, s.ISSUERNAME issuer, s.ISSUERTRADINGSYMBOL ticker, s.DOCUMENT_TYPE doc,
         try_strptime(s.FILING_DATE, '%d-%b-%Y')::DATE filing_date
  FROM {rd('REPORTINGOWNER.tsv')} r JOIN {rd('SUBMISSION.tsv')} s USING (ACCESSION_NUMBER)
  WHERE NOT regexp_matches(upper(r.RPTOWNERNAME), '{ORG_NAME_SQL}')
    AND (r.RPTOWNER_RELATIONSHIP LIKE '%Officer%' OR r.RPTOWNER_RELATIONSHIP LIKE '%TenPercentOwner%')
  QUALIFY row_number() OVER (PARTITION BY s.ISSUERCIK, r.RPTOWNERCIK ORDER BY filing_date DESC, acc DESC) = 1""")
print("latest issuer-owner pairs:", con.execute("SELECT count(*) FROM f").fetchone()[0], flush=True)

# issuer profiles (latest name/ticker from filings; SIC/address from EDGAR)
prof = ROOT / "raw-data/sec_issuer_profiles/profiles.jsonl"
if prof.exists():
    con.execute(f"""CREATE TABLE prof AS SELECT lpad(cik, 10, '0') cik, * EXCLUDE (cik) FROM read_json('{prof}', format='newline_delimited',
        columns={{'cik':'VARCHAR','name':'VARCHAR','sic':'VARCHAR','sic_desc':'VARCHAR','state_of_incorporation':'VARCHAR','street1':'VARCHAR',
                 'street2':'VARCHAR','city':'VARCHAR','state':'VARCHAR','zip':'VARCHAR','phone':'VARCHAR','status':'VARCHAR'}})
        WHERE status='ok' QUALIFY row_number() OVER (PARTITION BY cik) = 1""")
else:
    con.execute("CREATE TABLE prof (cik VARCHAR, name VARCHAR, sic VARCHAR, sic_desc VARCHAR, state_of_incorporation VARCHAR, street1 VARCHAR, street2 VARCHAR, city VARCHAR, state VARCHAR, zip VARCHAR, phone VARCHAR, status VARCHAR)")
sics = [r[0] for r in con.execute("SELECT DISTINCT sic FROM prof WHERE sic IS NOT NULL").fetchall()]
register_lookup(con, "sic_map", sics, industry_from_us_sic)
con.execute("""CREATE TABLE iss AS
  SELECT cik, arg_max(issuer, filing_date) issuer, arg_max(ticker, filing_date) ticker, max(filing_date) last_filing FROM f GROUP BY cik""")
(stage / "issuer_ciks.txt").write_text("".join(f"{r[0]}\n" for r in con.execute("SELECT DISTINCT cik FROM iss ORDER BY 1").fetchall()))
con.execute("""CREATE TABLE co AS SELECT i.*, p.sic, p.sic_desc, p.street1, p.street2, p.city, p.state, p.zip, p.phone,
     p.state_of_incorporation, m.industry, m.subindustry
  FROM iss i LEFT JOIN prof p USING (cik) LEFT JOIN sic_map m ON m.key = p.sic""")

common = {
    "company_id": "hid('sec:' || co.cik)", "company_name": "proper(co.issuer)", "legal_company_name": "co.issuer",
    "industry": "co.industry", "subindustry": "co.subindustry",
    "industry_basis": "CASE WHEN co.industry IS NOT NULL THEN 'us_sic:' || co.sic END", "sic_code": "co.sic",
    "hq_city": "proper(co.city)", "hq_state": "co.state", "hq_zip": "zip5(co.zip)",
    "country": "CASE WHEN co.state IS NULL OR length(co.state) = 2 AND co.state IN (" + ",".join(f"'{s}'" for s in __import__('atlas_normalize').US_STATES) + ") THEN 'US' END",
    "business_address": "concat_ws(', ', co.street1, co.street2)", "business_telephone": "phone10(co.phone)",
    "company_profile_url": "'https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK=' || co.cik",
    "source_provider": "'SEC EDGAR insider transactions (Forms 3/4/5)'", "source_id": f"'{SRC}'",
    "licensing_restrictions": f"'{LIC}'", "date_acquired": f"DATE '{TODAY}'", "last_updated": f"DATE '{TODAY}'",
}
comp = dict(common); comp.update({"source_record_id": "co.cik", "source_url": "'https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK=' || co.cik",
                                  "source_publication_date": "co.last_filing", "status": "'SEC reporting company'",
                                  "entity_type": "'Public company (SEC registrant)'" , "dba_name": "co.ticker"})
n_comp = write(con, f"SELECT {project(COMPANY_COLUMNS, comp)} FROM co", ROOT / f"processed-data/{SRC}/companies.parquet")

titles = [r[0] for r in con.execute("SELECT DISTINCT title FROM f WHERE title IS NOT NULL").fetchall()]
register_title_map(con, titles)
# SEC names are "LAST FIRST MIDDLE [SUFFIX]"
con.execute(r"""CREATE OR REPLACE MACRO ntok(n) AS list_filter(string_split(regexp_replace(upper(trim(n)), '[^A-Z\- '']', ' ', 'g'), ' '),
                lambda x: x <> '' AND x NOT IN ('JR','SR','II','III','IV','MD','PHD','DR','ESQ','CPA'))""")
con.execute("""CREATE TABLE p AS SELECT f.*, t.normalized_title, t.all_roles, t.dm_class,
    CASE WHEN rel LIKE '%Officer%' AND t.dm_class IN ('owner','founder','c_suite') THEN t.dm_class
         WHEN rel LIKE '%Officer%' AND (title IS NULL OR upper(title) LIKE '%SEE REMARK%' OR upper(title) IN ('OFFICER','EXECUTIVE OFFICER')) THEN 'ambiguous'
         WHEN rel LIKE '%Officer%' AND t.dm_class = 'ambiguous' THEN 'ambiguous'
         WHEN rel NOT LIKE '%Officer%' AND rel LIKE '%TenPercentOwner%' THEN 'ambiguous'
         ELSE 'drop' END cls,
    ntok(owner_name) tk
  FROM f LEFT JOIN title_map t ON t.raw_title = f.title""")
ct = dict(common); ct.update({
    "contact_id": "hid(lower(proper(tk[2]) || '|' || proper(tk[1]) || '|sec:' || co.cik))",
    "first_name": "proper(tk[2])", "last_name": "proper(tk[1])",
    "full_name": "proper(array_to_string(list_concat(tk[2:], [tk[1]]), ' '))",
    "original_job_title": "coalesce(p.title, p.rel_text, p.rel)",
    "normalized_job_title": "CASE WHEN cls <> 'ambiguous' THEN p.normalized_title END",
    "all_roles": "CASE WHEN cls <> 'ambiguous' THEN p.all_roles END", "decision_maker_class": "cls",
    "ambiguity_reason": """CASE WHEN cls = 'ambiguous' THEN CASE
        WHEN p.rel NOT LIKE '%Officer%' THEN '10% beneficial owner of a public company (shareholder, not reported as an officer)'
        WHEN p.title IS NULL OR upper(p.title) LIKE '%SEE REMARK%' THEN 'Reported as an SEC officer but the title is blank or only in filing remarks'
        ELSE 'SEC officer title \"' || p.title || '\" does not establish a current C-suite role' END END""",
    "source_record_id": "p.acc || ':' || p.owner_cik",
    "source_url": "'https://www.sec.gov/Archives/edgar/data/' || ltrim(co.cik, '0') || '/' || replace(p.acc, '-', '') || '/'",
    "professional_profile_url": "'https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK=' || p.owner_cik",
    "source_publication_date": "p.filing_date", "employment_verification_status": "'source_attested:' || strftime(p.filing_date, '%Y-%m-%d')",
    "email_verification_status": "'not_checked'", "suppression_status": "'none'",
    "confidence_score": f"CASE WHEN cls IN ('owner','founder','c_suite') THEN 90 ELSE 45 END - {staleness_penalty('p.filing_date')}",
    "notes": "'Form ' || p.doc || ' filed ' || strftime(p.filing_date, '%Y-%m-%d') || ' (relationship: ' || p.rel || '). Title as reported on the latest SEC ownership filing.'",
})
n = write(con, f"""SELECT {project(CONTACT_COLUMNS, ct)} FROM p JOIN co USING (cik)
                   WHERE cls <> 'drop' AND len(tk) >= 2""", ROOT / f"processed-data/{SRC}/contacts.parquet")
by = dict(con.execute(f"SELECT decision_maker_class, count(*) FROM read_parquet('{ROOT}/processed-data/{SRC}/contacts.parquet') GROUP BY 1").fetchall())
log_processing(ROOT / f"processed-data/{SRC}/contacts.parquet", n, {"companies": n_comp, "by_class": by})
