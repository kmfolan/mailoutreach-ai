#!/usr/bin/env python3
"""IRS Form 990 / 990-EZ / 990-PF officers + IRS Exempt Organizations Business Master File -> contacts/companies.

Input:  processed-data/irs_990/parts/*.parquet (extract_irs990.py), raw-data/irs_eo_bmf/eo*.csv
Output: processed-data/irs_990/{companies,contacts}.parquet

Classification (nonprofit-specific, conservative):
  * Chief ... Officer / CEO / President & CEO / Founder titles     -> executive, if the person is paid by the
    organization or works >= 20 h/week; otherwise ambiguous (unpaid volunteer officer).
  * Plain "President" or "Executive Director" (the nonprofit chief executive) -> executive only if paid or
    >= 30 h/week; otherwise ambiguous ("likely volunteer board officer").
  * Board titles (Board President, Chair, Director, Trustee, Board Member), Treasurer, Secretary, VPs -> dropped.
  * Past / former / elect / emeritus titles, and people flagged as FORMER on the return -> ambiguous (historical).
Employment is labelled with the filing's tax year. Only the latest return per EIN is used.
Privacy: the filer street address and phone are withheld when the return is filed "in care of" a person or the
organization reports no employees (they may be a volunteer's home); city/state/ZIP are kept. Compensation amounts
are used only for classification and are not exported.
"""
from pipeline_common import *
from atlas_normalize import ORG_NAME_SQL, industry_from_ntee, CREDENTIALS

SRC = "irs_990"
LIC = ("US Government public domain (IRS e-filed Form 990 public disclosure data and EO Business Master File). "
       "Public-record nonprofit officer listings are not consent to contact; outreach subject to CAN-SPAM/TCPA.")
P = ROOT / "processed-data/irs_990"
con = connect(threads=4, mem="10GB")
con.execute(f"SET max_temp_directory_size='{os.environ.get('ATLAS_MAX_TEMP', '15GB')}'")
con.execute(f"CREATE VIEW parts AS SELECT * FROM read_parquet('{P}/parts/*.parquet', union_by_name=true)")
con.execute("""CREATE TABLE latest AS
  SELECT ein, object_id FROM (SELECT DISTINCT ein, object_id, tax_period_end, return_ts FROM parts WHERE ein IS NOT NULL)
  QUALIFY row_number() OVER (PARTITION BY ein ORDER BY tax_period_end DESC, return_ts DESC, object_id DESC) = 1""")
con.execute("""CREATE TABLE r AS SELECT p.* FROM parts p JOIN latest l USING (ein, object_id)""")
print({"returns": con.execute("SELECT count(*) FROM latest").fetchone()[0],
       "person_rows": con.execute("SELECT count(person_name) FROM r").fetchone()[0]}, flush=True)

# ---------------------------------------------------------------- EO BMF (all registered exempt orgs)
bmf = sorted((ROOT / "raw-data/irs_eo_bmf").glob("eo*.csv"))
con.execute(f"""CREATE TABLE bmf AS SELECT * FROM read_csv({[str(b) for b in bmf]}, header=true, all_varchar=true, union_by_name=true)
                QUALIFY row_number() OVER (PARTITION BY EIN) = 1""")
ntee = [x[0] for x in con.execute("SELECT DISTINCT NTEE_CD FROM bmf WHERE NTEE_CD IS NOT NULL").fetchall()]
register_lookup(con, "ntee_map", ntee, industry_from_ntee)

con.execute("""CREATE TABLE org AS
  SELECT o.*, b.NTEE_CD ntee, b.SUBSECTION subsection, b.ICO bmf_ico, nm.industry, nm.subindustry,
         try_cast(o.total_employees AS INTEGER) emp, try_cast(o.total_revenue AS BIGINT) rev,
         (o.in_care_of IS NOT NULL OR o.return_type <> '990' OR coalesce(try_cast(o.total_employees AS INTEGER), 0) = 0) AS withhold
  FROM r o LEFT JOIN bmf b ON b.EIN = o.ein LEFT JOIN ntee_map nm ON nm.key = b.NTEE_CD
  WHERE o.person_name IS NULL""")

base = {
    "company_id": "hid('irs:' || {e})", "industry": "{a}.industry", "subindustry": "{a}.subindustry",
    "industry_basis": "CASE WHEN {a}.industry IS NOT NULL THEN 'irs_ntee:' || {a}.ntee END",
    "source_id": f"'{SRC}'", "licensing_restrictions": f"'{LIC}'", "date_acquired": f"DATE '{TODAY}'", "last_updated": f"DATE '{TODAY}'",
}
def b(alias, e):
    return {k: v.format(a=alias, e=e) for k, v in base.items()}

ret = dict(b("o", "o.ein")); ret.update({
    "company_name": "proper(concat_ws(' ', o.org_name, o.org_name2))", "legal_company_name": "concat_ws(' ', o.org_name, o.org_name2)",
    "company_website": "CASE WHEN clean_domain(o.website) LIKE '%.%' THEN o.website END",
    "company_domain": "CASE WHEN clean_domain(o.website) LIKE '%.%' AND clean_domain(o.website) NOT IN ('n.a','none.com','na.com') THEN clean_domain(o.website) END",
    "business_telephone": "CASE WHEN NOT o.withhold THEN phone10(o.phone) END",
    "employee_count": "CASE WHEN o.emp IS NOT NULL THEN o.emp || ' (employees reported on Form 990, tax year ' || o.tax_year || ')' END",
    "estimated_revenue": "CASE WHEN o.rev IS NOT NULL THEN 'Total revenue $' || format('{:,}', o.rev) || ' (Form ' || o.return_type || ', tax year ' || o.tax_year || ')' END",
    "year_established": "try_cast(o.formation_year AS INTEGER)",
    "hq_city": "proper(o.city)", "hq_state": "o.state", "hq_zip": "zip5(o.zip)",
    "country": "CASE WHEN o.foreign_country IS NULL THEN 'US' ELSE o.foreign_country END",
    "business_address": "CASE WHEN NOT o.withhold THEN o.address1 END",
    "source_provider": "'IRS Form ' || o.return_type || ' e-file (TEOS)'",
    "source_url": "'https://apps.irs.gov/pub/epostcard/990/xml/' || left(o.object_id, 4) || '/'",
    "company_profile_url": "'https://apps.irs.gov/app/eos/details/?ein=' || o.ein",
    "source_publication_date": "try_cast(o.tax_period_end AS DATE)",
})
comp = dict(ret); comp.update({"source_record_id": "o.ein || ':' || o.object_id", "entity_type": "'Tax-exempt organization (' || o.return_type || ' filer)'",
                               "status": "'filed ' || o.return_type || ' for tax year ' || o.tax_year"})
comp.pop("company_profile_url")
con.execute(f"CREATE TABLE c_ret AS SELECT {project(COMPANY_COLUMNS, comp)} FROM org o")
# BMF organizations without an e-filed return in the window -> company-only records
bm = dict(b("x", "x.EIN")); bm.update({
    "company_name": "proper(x.NAME)", "legal_company_name": "x.NAME", "hq_city": "proper(x.CITY)", "hq_state": "x.STATE",
    "hq_zip": "zip5(x.ZIP)", "country": "'US'", "business_address": "CASE WHEN x.ICO IS NULL THEN x.STREET END",
    "estimated_revenue": "CASE WHEN try_cast(x.REVENUE_AMT AS BIGINT) > 0 THEN 'Revenue $' || format('{:,}', try_cast(x.REVENUE_AMT AS BIGINT)) || ' (IRS BMF, tax period ' || x.TAX_PERIOD || ')' END",
    "year_established": "try_cast(left(x.RULING, 4) AS INTEGER)",
    "source_provider": "'IRS Exempt Organizations Business Master File'", "source_record_id": "x.EIN",
    "source_url": "'https://www.irs.gov/charities-non-profits/exempt-organizations-business-master-file-extract-eo-bmf'",
    "entity_type": "'Tax-exempt organization (501(c)(' || x.SUBSECTION || '))'", "status": "'IRS exempt status code ' || x.STATUS",
})
con.execute(f"""CREATE TABLE c_bmf AS SELECT {project(COMPANY_COLUMNS, bm)}
  FROM (SELECT x.*, nm.industry, nm.subindustry, x.NTEE_CD ntee FROM bmf x LEFT JOIN ntee_map nm ON nm.key = x.NTEE_CD
        WHERE NOT EXISTS (SELECT 1 FROM latest l WHERE l.ein = x.EIN)) x""")
n_comp = write(con, "SELECT * FROM c_ret UNION ALL SELECT * FROM c_bmf", P / "companies.parquet")

# ---------------------------------------------------------------- people
titles = [x[0] for x in con.execute("SELECT DISTINCT title FROM r WHERE person_name IS NOT NULL AND title IS NOT NULL").fetchall()]
register_title_map(con, titles)
creds = ",".join(f"'{c}'" for c in sorted(CREDENTIALS | {"MR", "MRS", "MS", "MISS", "REV", "FR", "SR", "JR", "II", "III", "IV", "HON", "SISTER", "BROTHER", "PASTOR", "DR"}))
con.execute(rf"""CREATE OR REPLACE MACRO ptok(n) AS list_filter(string_split(regexp_replace(upper(trim(n)), '[^A-Z\- '']', ' ', 'g'), ' '),
                 lambda x: x <> '' AND x NOT IN ({creds}))""")
con.execute(rf"""CREATE TABLE ppl AS
  SELECT r.*, t.normalized_title, t.all_roles, t.dm_class, ptok(person_name) tk,
         coalesce(try_cast(comp_org AS DOUBLE), 0) + coalesce(try_cast(comp_related AS DOUBLE), 0) comp,
         coalesce(try_cast(hours AS DOUBLE), 0) hrs,
         regexp_replace(upper(coalesce(title,'')), '[^A-Z ]', ' ', 'g') ut
  FROM r LEFT JOIN title_map t ON t.raw_title = r.title
  WHERE person_name IS NOT NULL AND NOT regexp_matches(upper(person_name), '{ORG_NAME_SQL}')
  QUALIFY row_number() OVER (PARTITION BY ein, upper(person_name) ORDER BY (person_role_source = 'ReturnSigner'), title IS NULL) = 1""")
con.execute(r"""CREATE TABLE ppl2 AS SELECT *,
  CASE
    WHEN former_ind = '1' THEN 'historical'
    WHEN regexp_matches(ut, '\bBOARD\b|\bCHAIR|\bTRUSTEE\b|\bDIRECTOR\b') AND NOT regexp_matches(ut, '\bEXEC(UTIVE)?\s*DIR|\bCHIEF\b|\bCEO\b|\bFOUNDER\b|\bOWNER\b') THEN 'drop'
    WHEN dm_class = 'ambiguous' AND regexp_matches(ut, '\b(PAST|FORMER|EX|RETIRED|EMERITUS|EMERITA|ELECT|INCOMING|OUTGOING)\b') THEN 'historical'
    WHEN regexp_matches(ut, '^\s*EXEC(UTIVE)?\s*DI') AND NOT regexp_matches(ut, 'ASSOC|ASSIST|ASST|DEPUTY|VICE') THEN
         CASE WHEN comp > 0 OR hrs >= 30 THEN 'ed_exec' ELSE 'ed_unpaid' END
    WHEN dm_class IN ('owner', 'founder') THEN dm_class
    WHEN dm_class = 'c_suite' AND normalized_title = 'President' AND all_roles = 'President' THEN
         CASE WHEN comp > 0 OR hrs >= 30 THEN 'c_suite' ELSE 'pres_unpaid' END
    WHEN dm_class = 'c_suite' THEN CASE WHEN comp > 0 OR hrs >= 20 THEN 'c_suite' ELSE 'cs_unpaid' END
    ELSE 'drop' END AS k
  FROM ppl""")
print(dict(con.execute("SELECT k, count(*) FROM ppl2 GROUP BY 1").fetchall()), flush=True)
ct = dict(ret); ct.update({
    "contact_id": "hid(lower(proper(tk[1]) || '|' || proper(tk[-1]) || '|irs:' || o.ein))",
    "first_name": "proper(tk[1])", "last_name": "proper(tk[-1])", "full_name": "proper(array_to_string(tk, ' '))",
    "original_job_title": "coalesce(p.title, 'Officer (no title given)')",
    "normalized_job_title": "CASE WHEN p.k = 'ed_exec' THEN 'Executive Director (Chief Executive)' WHEN p.k IN ('c_suite','owner','founder') THEN p.normalized_title END",
    "all_roles": "CASE WHEN p.k = 'ed_exec' THEN 'Executive Director (Chief Executive)' WHEN p.k IN ('c_suite','owner','founder') THEN p.all_roles END",
    "decision_maker_class": "CASE WHEN p.k = 'ed_exec' THEN 'c_suite' WHEN p.k IN ('c_suite','owner','founder') THEN p.k ELSE 'ambiguous' END",
    "ambiguity_reason": """CASE p.k
        WHEN 'historical' THEN 'Historical: listed as a former, past or incoming officer on the Form ' || p.return_type || ' for tax year ' || p.tax_year
        WHEN 'ed_unpaid' THEN 'Nonprofit executive director with no reported compensation and under 30 h/week (possibly volunteer)'
        WHEN 'pres_unpaid' THEN 'Nonprofit president with no reported compensation and under 30 h/week (likely a volunteer board officer)'
        WHEN 'cs_unpaid' THEN 'Unpaid nonprofit officer with a C-suite title and under 20 h/week'
        ELSE 'Nonprofit officer title "' || coalesce(p.title, '') || '" does not establish a C-suite role' END""",
    "source_record_id": "o.ein || ':' || o.object_id || ':' || upper(p.person_name)",
    "employment_verification_status": "'source_attested:form' || lower(p.return_type) || '_tax_year_' || p.tax_year",
    "email_verification_status": "'not_checked'", "suppression_status": "'none'",
    "confidence_score": f"""CASE WHEN p.k IN ('c_suite','ed_exec','founder','owner') THEN 80 ELSE 40 END
                            - {staleness_penalty('try_cast(p.tax_period_end AS DATE)')}""",
    "notes": "'Listed on IRS Form ' || p.return_type || ' for the tax period ending ' || p.tax_period_end || coalesce(' (' || p.hours || ' h/week reported)', '') || '. Employment as of that filing year only.'",
})
n = write(con, f"""SELECT {project(CONTACT_COLUMNS, ct)} FROM ppl2 p JOIN org o USING (ein)
                   WHERE p.k <> 'drop' AND len(p.tk) >= 2""", P / "contacts.parquet")
by = dict(con.execute(f"SELECT decision_maker_class, count(*) FROM read_parquet('{P}/contacts.parquet') GROUP BY 1").fetchall())
log_processing(P / "contacts.parquet", n, {"companies": n_comp, "by_class": by})
