#!/usr/bin/env python3
"""Attach the published website emails found by commoncrawl_emails.py to the warehouse and write deliverables.

* contacts / executives: business_email is filled only where it is empty; the evidence (page URL, crawl date, how the
  address matched the name) goes into notes. email_verification_status stays 'not_checked'.
* contacts / executives / companies: company_email is filled with the company's published role inbox (info@ ...) only
  where it is empty.
* Addresses or domains on the suppression list are never attached.
* Deliverables (gitignored, contain people):
    unverified-contacts/executives_website_emails.csv      exportable executives with a published address
    unverified-contacts/companies_website_role_inboxes.csv companies with a published role inbox
build_master.py re-applies the same files on every rebuild, so a rebuild keeps them.
"""
import json
import duckdb
from pipeline_common import ROOT, log_processing

CC = ROOT / "processed-data" / "commoncrawl_emails"
EX, CO = CC / "executive_emails.parquet", CC / "company_emails.parquet"
SUPP = ROOT / "verified-contacts" / "suppression_list.csv"
con = duckdb.connect(str(ROOT / "warehouse" / "atlas.duckdb"))
con.execute("SET threads=4; SET memory_limit='6GB'")
con.execute(f"""CREATE TEMP TABLE supp AS SELECT lower(type) type, lower(value) value FROM read_csv('{SUPP}', header=true,
                all_varchar=true, comment='#', columns={{'type':'VARCHAR','value':'VARCHAR','reason':'VARCHAR','added_at':'VARCHAR'}})""")
con.execute(f"""CREATE TEMP TABLE ex AS SELECT * FROM read_parquet('{EX}') e
    WHERE lower(business_email) NOT IN (SELECT value FROM supp WHERE type = 'email')
      AND split_part(lower(business_email), '@', 2) NOT IN (SELECT value FROM supp WHERE type = 'domain')
      AND contact_id NOT IN (SELECT value FROM supp WHERE type = 'contact_id')""")
con.execute(f"""CREATE TEMP TABLE co AS SELECT * FROM read_parquet('{CO}')
    WHERE lower(company_email) NOT IN (SELECT value FROM supp WHERE type = 'email')
      AND split_part(lower(company_email), '@', 2) NOT IN (SELECT value FROM supp WHERE type = 'domain')""")
NOTE = """'business_email published on the company website (' || ex.email_source_url || ', crawled ' || ex.email_seen_date ||
          ', Common Crawl); matched to this person by ' || replace(ex.email_match_type, '_', ' ') || '; mailbox not checked'"""
for t in ("contacts", "executives"):
    con.execute(f"""UPDATE {t} SET business_email = ex.business_email,
          notes = concat_ws('; ', nullif({t}.notes, ''), {NOTE})
        FROM ex WHERE {t}.contact_id = ex.contact_id AND {t}.business_email IS NULL""")
    con.execute(f"""UPDATE {t} SET company_email = co.company_email FROM co
        WHERE {t}.company_id = co.company_id AND {t}.company_email IS NULL""")
con.execute("UPDATE companies SET company_email = co.company_email FROM co WHERE companies.company_id = co.company_id AND companies.company_email IS NULL")
con.execute("CHECKPOINT")

(ROOT / "unverified-contacts").mkdir(exist_ok=True)
n_ex = con.execute(f"""COPY (SELECT c.contact_id, c.full_name, c.first_name, c.last_name, c.normalized_job_title, c.decision_maker_class,
        c.company_name, c.company_website, c.company_domain, c.business_email, ex.email_match_type, ex.email_source_url,
        ex.email_seen_date, c.email_verification_status, c.company_email, c.business_telephone, c.industry, c.subindustry,
        c.hq_city, c.hq_state, c.hq_zip, c.source_id, c.source_url, c.employment_verification_status, c.confidence_score,
        c.licensing_restrictions
      FROM executives c JOIN ex USING (contact_id)
      WHERE c.suppression_status = 'none' AND c.business_email = ex.business_email ORDER BY c.hq_state, c.company_name)
    TO '{ROOT}/unverified-contacts/executives_website_emails.csv' (HEADER)""").fetchone()[0]
n_co = con.execute(f"""COPY (SELECT m.company_id, m.company_name, m.company_domain, co.company_email, co.email_source_url, co.email_seen_date,
        m.industry, m.hq_city, m.hq_state, m.hq_zip, m.executive_count
      FROM companies m JOIN co USING (company_id) WHERE m.company_email = co.company_email ORDER BY m.hq_state, m.company_name)
    TO '{ROOT}/unverified-contacts/companies_website_role_inboxes.csv' (HEADER)""").fetchone()[0]

one = lambda q: con.execute(q).fetchone()[0]
stats_f = ROOT / "logs" / "warehouse_stats.json"
stats = json.loads(stats_f.read_text())
stats.update({
    "executives_with_business_email": one("SELECT count(*) FROM executives WHERE business_email IS NOT NULL"),
    "executives_with_company_email": one("SELECT count(*) FROM executives WHERE company_email IS NOT NULL"),
    "us_exportable_executives_with_business_email": one("""SELECT count(*) FROM executives WHERE business_email IS NOT NULL
        AND country = 'US' AND suppression_status = 'none'"""),
    "us_exportable_executives_with_any_email": one("""SELECT count(*) FROM executives WHERE coalesce(business_email, company_email) IS NOT NULL
        AND country = 'US' AND suppression_status = 'none'"""),
    "companies_with_company_email": one("SELECT count(*) FROM companies WHERE company_email IS NOT NULL"),
})
stats_f.write_text(json.dumps(stats, indent=2, default=int))
con.execute("DELETE FROM meta_stats")
con.execute("INSERT INTO meta_stats SELECT ?", [json.dumps(stats, default=int)])
log_processing(ROOT / "unverified-contacts/executives_website_emails.csv", n_ex, {"company_role_inboxes": n_co, **{
    k: stats[k] for k in ("us_exportable_executives_with_business_email", "us_exportable_executives_with_any_email")}})
print(json.dumps({"executives_written": n_ex, "company_inboxes_written": n_co, **{k: stats[k] for k in (
    "executives_with_business_email", "us_exportable_executives_with_business_email", "us_exportable_executives_with_any_email",
    "companies_with_company_email")}}, indent=2))
