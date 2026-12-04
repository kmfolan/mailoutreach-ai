#!/usr/bin/env python3
"""Generate deliverable exports from the master warehouse tables.

Qualifying decision-makers = decision_maker_class in (owner, founder, c_suite),
suppression_status = 'none' (suppressed and hold_legal_review records are excluded). Ambiguous roles are exported separately and
never mixed into the primary lists.
"""
import re, shutil
from pipeline_common import *

P = ROOT / "processed-data"
con = connect(threads=4, mem="9GB")
con.execute(f"SET max_temp_directory_size='{os.environ.get('ATLAS_MAX_TEMP', '20GB')}'")
con.execute(f"CREATE VIEW mc AS SELECT * FROM read_parquet('{P}/master_contacts_all.parquet')")
con.execute(f"CREATE VIEW comp AS SELECT * FROM read_parquet('{P}/master_companies.parquet')")

EXPORT_COLS = ["contact_id", "master_company_id AS company_id", "first_name", "last_name", "full_name", "original_job_title",
               "normalized_job_title", "decision_maker_class", "company_name", "legal_company_name", "parent_company",
               "company_website", "company_domain", "business_email", "company_email", "business_telephone",
               "professional_profile_url", "company_profile_url", "industry", "subindustry", "industry_basis", "naics_code",
               "sic_code", "employee_count", "estimated_revenue", "year_established", "number_of_locations", "hq_city",
               "hq_state", "hq_zip", "country", "business_address", "source_provider", "array_to_string(source_ids, ';') AS source_ids",
               "source_count", "source_url", "source_publication_date", "date_acquired", "employment_verification_status",
               "email_verification_status", "email_verification_date", "confidence_score", "licensing_restrictions",
               "suppression_status", "last_updated", "all_titles", "notes"]
SEL = ", ".join(EXPORT_COLS)
OKS = "coalesce(suppression_status,'none') = 'none'"   # not suppressed, not on legal hold
QUAL = "decision_maker_class IN ('owner','founder','c_suite') AND coalesce(suppression_status,'none') = 'none'"

def copy(sql, path, fmt="csv"):
    path = Path(path); path.parent.mkdir(parents=True, exist_ok=True)
    opts = "(HEADER)" if fmt == "csv" else "(FORMAT PARQUET, COMPRESSION ZSTD)"
    con.execute(f"COPY ({sql}) TO '{path}' {opts}")
    return con.execute(f"SELECT count(*) FROM ({sql})").fetchone()[0]

def gz(n):   # large CSV exports are written gzip-compressed (disk); small ones stay plain for spreadsheets
    return ".csv.gz" if n >= 100000 else ".csv"

def slug(s):
    return re.sub(r"[^A-Za-z0-9]+", "_", s or "Unclassified").strip("_")

summary = {}
for d in ["industry-exports", "state-exports", "ambiguous-roles"]:
    shutil.rmtree(ROOT / d, ignore_errors=True)

# masters
summary["master_executives_us"] = copy(f"SELECT {SEL} FROM mc WHERE {QUAL} AND country = 'US' ORDER BY industry, hq_state, company_name",
                                       P / "master_executives.parquet", "parquet")
summary["master_executives_us_csv"] = copy(f"SELECT * FROM read_parquet('{P}/master_executives.parquet')", P / "master_executives.csv.gz")
summary["master_companies_us"] = con.execute("SELECT count(*) FROM comp").fetchone()[0]

# industry exports (+ subindustry files with >= 250 rows)
con.execute(f"CREATE TABLE ex AS SELECT * FROM read_parquet('{P}/master_executives.parquet')")
ind_counts = con.execute("SELECT coalesce(industry,'Unclassified'), count(*) FROM ex GROUP BY 1 ORDER BY 2 DESC").fetchall()
summary["industries"] = {}
for ind, n in ind_counts:
    cond = "industry IS NULL" if ind == "Unclassified" else f"industry = '{ind.replace(chr(39), chr(39)*2)}'"
    copy(f"SELECT * FROM ex WHERE {cond} ORDER BY hq_state, company_name", ROOT / f"industry-exports/{slug(ind)}{gz(n)}")
    summary["industries"][ind] = n
    for sub, m in con.execute(f"SELECT subindustry, count(*) FROM ex WHERE {cond} AND subindustry IS NOT NULL GROUP BY 1 HAVING count(*) >= 250").fetchall():
        copy(f"SELECT * FROM ex WHERE {cond} AND subindustry = '{sub.replace(chr(39), chr(39)*2)}' ORDER BY hq_state",
             ROOT / f"industry-exports/subindustries/{slug(ind)}__{slug(sub)}{gz(m)}")

# state exports
summary["states"] = {}
for st, n in con.execute("SELECT hq_state, count(*) FROM ex WHERE hq_state ~ '^[A-Z]{2}$' GROUP BY 1 ORDER BY 1").fetchall():
    copy(f"SELECT * FROM ex WHERE hq_state = '{st}' ORDER BY industry, company_name", ROOT / f"state-exports/{st}{gz(n)}")
    summary["states"][st] = n

# email sets
summary["verified_executive_emails"] = copy(
    f"SELECT * FROM ex WHERE business_email IS NOT NULL AND email_verification_status IN ('verified','deliverable')",
    ROOT / "verified-contacts/verified_executive_emails.csv")
summary["executives_with_unverified_business_email"] = copy(
    f"SELECT * FROM ex WHERE business_email IS NOT NULL AND email_verification_status NOT IN ('verified','deliverable')",
    ROOT / "unverified-contacts/executives_unverified_business_email.csv")
summary["executives_with_company_inbox_only"] = copy(
    f"SELECT * FROM ex WHERE business_email IS NULL AND company_email IS NOT NULL",
    ROOT / "unverified-contacts/executives_company_inbox_only.csv")
summary["executives_with_domain_no_email"] = copy(
    f"SELECT * FROM ex WHERE business_email IS NULL AND company_email IS NULL AND company_domain IS NOT NULL",
    ROOT / "unverified-contacts/executives_domain_known_no_email.csv")
summary["missing_email_executives"] = copy(f"SELECT * FROM ex WHERE business_email IS NULL", ROOT / "unverified-contacts/missing_email_executives.parquet", "parquet")

# ambiguous roles
summary["ambiguous_roles_us"] = copy(f"SELECT {SEL}, ambiguity_reason FROM mc WHERE decision_maker_class = 'ambiguous' AND country = 'US' AND {OKS}",
                                     ROOT / "ambiguous-roles/ambiguous_roles_us.parquet", "parquet")
for src, n in con.execute(f"SELECT source_id, count(*) FROM mc WHERE decision_maker_class='ambiguous' AND country='US' AND {OKS} GROUP BY 1").fetchall():
    copy(f"SELECT {SEL}, ambiguity_reason FROM mc WHERE decision_maker_class='ambiguous' AND country='US' AND {OKS} AND source_id='{src}'",
         ROOT / (f"ambiguous-roles/ambiguous_{src}.csv" + (".gz" if n > 500000 else "")))
copy(f"SELECT ambiguity_reason, count(*) n FROM mc WHERE decision_maker_class='ambiguous' AND {OKS} GROUP BY 1 ORDER BY n DESC LIMIT 500",
     ROOT / "ambiguous-roles/ambiguity_reasons_summary.csv")

# international
intl_parts = [f"SELECT {SEL}, ambiguity_reason FROM mc WHERE coalesce(country,'') <> 'US' AND {OKS}"]
uk = ROOT / "international-data/uk_psc_owners.parquet"
if uk.exists():
    uk_sel = (SEL.replace("master_company_id AS company_id", "company_id")
                 .replace("array_to_string(source_ids, ';') AS source_ids", "source_id AS source_ids")
                 .replace("source_count", "1 AS source_count").replace("all_titles", "original_job_title AS all_titles"))
    assert "array_to_string" not in uk_sel and "master_company_id" not in uk_sel
    intl_parts.append(f"SELECT {uk_sel}, ambiguity_reason FROM read_parquet('{uk}')")
con.execute(f"CREATE VIEW intl AS {' UNION ALL BY NAME '.join(intl_parts)}")
summary["international_contacts"] = copy("SELECT * FROM intl", ROOT / "international-data/international_contacts.parquet", "parquet")
summary["international_qualifying"] = copy(f"SELECT * FROM intl WHERE {QUAL}", ROOT / "international-data/international_executives.csv.gz")

# company-only (no qualifying executive)
summary["companies_without_executive"] = copy(
    f"SELECT c.* EXCLUDE (sources) FROM comp c WHERE NOT EXISTS (SELECT 1 FROM ex WHERE ex.company_id = c.master_company_id)",
    ROOT / "company-only-data/companies_without_identified_executive.parquet", "parquet")

(ROOT / "logs" / "export_summary.json").write_text(json.dumps(summary, indent=2, default=int))
print(json.dumps({k: v for k, v in summary.items() if not isinstance(v, dict)}, indent=2, default=int))
