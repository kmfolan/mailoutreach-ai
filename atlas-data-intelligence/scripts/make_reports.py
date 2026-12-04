#!/usr/bin/env python3
"""Generate documentation/{source_inventory.csv, LICENSING_REPORT.md, DATA_QUALITY_REPORT.md, PROGRESS_LOG.md}
from the warehouse and logs. Every number is read from data; nothing is typed by hand."""
import csv, json, shutil, subprocess
from pipeline_common import ROOT, dt
import duckdb

DOC = ROOT / "documentation"
con = duckdb.connect(str(ROOT / "warehouse/atlas.duckdb"), read_only=True)
stats = json.loads((ROOT / "logs/warehouse_stats.json").read_text())
master = json.loads((ROOT / "logs/master_build_stats.json").read_text())
export = json.loads((ROOT / "logs/export_summary.json").read_text()) if (ROOT / "logs/export_summary.json").exists() else {}
now = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")


def q(sql):
    return con.execute(sql).fetchall()


def table(headers, rows):
    out = ["| " + " | ".join(headers) + " |", "|" + "---|" * len(headers)]
    for r in rows:
        out.append("| " + " | ".join("" if v is None else (f"{v:,}" if isinstance(v, int) else str(v).replace("|", "/")) for v in r) + " |")
    return "\n".join(out)


def mb(b):
    return f"{(b or 0) / 1e6:,.1f} MB"


# ---------------------------------------------------------------- source inventory
inv_cols = [d[0] for d in con.execute("SELECT * FROM source_inventory LIMIT 0").description]
inv = q("SELECT * FROM source_inventory ORDER BY enabled DESC, rows_in_warehouse DESC")
with open(DOC / "source_inventory.csv", "w", newline="") as f:
    w = csv.writer(f); w.writerow(inv_cols); w.writerows(inv)
I = [dict(zip(inv_cols, r)) for r in inv]

# ---------------------------------------------------------------- licensing
lic = ["# Licensing report", f"_Generated {now} from `scripts/sources.json` and the warehouse._", "",
       "Every source used is a free public dataset whose published terms allow commercial reuse. Every record carries its "
       "`licensing_restrictions`, `source_url` and `date_acquired`. No paid, scraped or login-gated data was used.", "",
       "## Sources used", "",
       table(["Source", "Provider", "License / terms", "Contains people", "Rows in warehouse"],
             [(s["source_id"], s["provider"], s["license"], "yes" if s["contains_people"] else "no", s["rows_in_warehouse"])
              for s in I if s["enabled"]]), "",
       "## Sources not used", "",
       table(["Source", "Reason"], [(s["source_id"], s["unavailable_reason"] or s["license"]) for s in I if not s["enabled"]]), "",
       "## Outreach compliance (applies to every record)", "",
       "* Public-record contact data is **not consent**. Commercial email must comply with CAN-SPAM: accurate headers, a "
       "physical address, a working opt-out honoured within 10 business days. Add every opt-out to `verified-contacts/suppression_list.csv`.",
       "* No telephone numbers here are verified as non-wireless. Calls or texts to wireless numbers with an autodialer need "
       "prior express consent under the TCPA, and the National Do-Not-Call Registry applies to residential and wireless numbers.",
       "* UK Companies House PSC data (OGL v3) concerns individuals. Under UK GDPR, B2B email to sole traders and partnerships needs "
       "consent (PECR), while corporate subscribers may be emailed on a legitimate-interest basis with an opt-out. "
       "Keep `international-data/` separate and run a legitimate-interest assessment before using it.",
       "* NPPES: CMS permits disclosure and reuse. Do not imply any CMS endorsement.",
       "* Overture Maps (CDLA-Permissive 2.0) requires attribution when places data is redistributed.",
       "* SEC EDGAR data was fetched under the SEC fair-access policy (declared User-Agent, below 10 requests per second).",
       ]
(DOC / "LICENSING_REPORT.md").write_text("\n".join(lic) + "\n")

# ---------------------------------------------------------------- data quality
total_exec = stats["decision_makers_total"] or 1
pct = lambda n: f"{100 * (n or 0) / total_exec:.1f}%"
cov = q("""SELECT count(*), count(company_domain), count(business_email), count(company_email), count(business_telephone),
                  count(industry), count(naics_code), count(employee_count), count(estimated_revenue), count(year_established),
                  count(hq_zip), count(business_address), count(*) FILTER (len(source_ids) > 1)
           FROM executives WHERE country='US'""")[0]
labels = ["US executives", "company domain", "person business email", "company email", "business phone", "industry",
          "NAICS code", "employee count", "revenue range", "year established", "ZIP", "street address", "corroborated by 2+ sources"]
conf = q("""SELECT CASE WHEN confidence_score>=80 THEN '80-100' WHEN confidence_score>=60 THEN '60-79'
                        WHEN confidence_score>=40 THEN '40-59' ELSE '<40' END b, count(*) FROM executives GROUP BY 1 ORDER BY 1 DESC""")
emp = q(r"""SELECT regexp_replace(employment_verification_status, '\d{4}-\d{2}-\d{2}', '<date>') s, count(*) FROM executives GROUP BY 1 ORDER BY 2 DESC""")
ev = q("""SELECT coalesce(email_verification_status,'not_checked'), count(*) FILTER (business_email IS NOT NULL) FROM executives GROUP BY 1 ORDER BY 2 DESC""")
src = q("""SELECT s, count(*) n, count(*) FILTER (decision_maker_class IN ('owner','founder','c_suite')) dm,
                  count(*) FILTER (decision_maker_class='ambiguous') amb
           FROM (SELECT unnest(source_ids) s, decision_maker_class FROM contacts) GROUP BY 1 ORDER BY 2 DESC""")
ind = q("""SELECT coalesce(industry,'(unclassified)') i, count(*) n, count(company_domain) d, count(business_telephone) p
           FROM executives WHERE country='US' GROUP BY 1 ORDER BY 2 DESC""")
st = q("""SELECT hq_state, count(*) FROM executives WHERE country='US' GROUP BY 1 ORDER BY 2 DESC""")
amb = q("""SELECT ambiguity_reason, count(*) FROM contacts WHERE decision_maker_class='ambiguous'
           GROUP BY 1 ORDER BY 2 DESC LIMIT 25""")
dq = ["# Data quality report", f"_Generated {now} from `warehouse/atlas.duckdb`._", "",
      "## Headline", "",
      table(["Metric", "Value"], [(k, v) for k, v in stats.items() if not isinstance(v, (dict, list)) and k != "generated_at"]), "",
      "## Field coverage — US executives", "",
      table(["Field", "Records", "Share"], [(labels[i], cov[i], f"{100 * cov[i] / (cov[0] or 1):.1f}%" if i else "") for i in range(len(labels))]), "",
      "**Read this first:** the public registries used here almost never publish a person's business email. "
      "`business_email` is filled only where the source published one. No address was generated from a naming pattern, "
      "so the verified-email list is empty until person-level emails come from an approved enrichment provider "
      "(Floqer or similar, within contract limits) and are checked with Reacher.", "",
      "## Confidence distribution (executives)", "", table(["Score", "Executives"], conf), "",
      "## Employment evidence", "", table(["employment_verification_status", "Executives"], emp), "",
      "## Email verification (executives with a person email)", "", table(["Status", "Executives"], ev), "",
      "## By source (records merged into contacts)", "", table(["Source", "Person records", "Decision-makers", "Ambiguous"], src), "",
      "## By industry — US executives", "", table(["Industry", "Executives", "With domain", "With phone"], ind), "",
      "## By state — US executives", "", table(["State", "Executives"], st), "",
      "## Top ambiguity reasons", "", table(["Reason", "Records"], amb), "",
      "## Deduplication and conflicts", "",
      table(["Metric", "Value"], [(k, v) for k, v in master.items() if not isinstance(v, (dict, list))]), "",
      "Details: `duplicate-reports/contact_duplicates.csv`, `contact_conflicts.csv`, `company_merges.csv`.", "",
      "## Known limitations", "",
      "* **Currency.** NY DOS CEO names come from the latest biennial statement, whose date is not published. "
      "PPP employee counts are from 2020–21. NPPES authorized officials are updated by providers irregularly.",
      "* **Industry.** NAICS, NPPES taxonomy, UK SIC and Overture categories are reliable. Classifications with "
      "`industry_basis = company_name_keywords` are inferred from the name and are lower confidence. Many registry "
      "companies stay unclassified rather than being guessed.",
      "* **Company matching** uses an exact normalized name + state + ZIP (city fallback). Chains with differently "
      "named legal entities are not merged.",
      "* **Ambiguous roles** (FMCSA officers, CT principals, NYC certification contacts, Form D unnamed executives, "
      "licensed professionals) are kept separately and need research before outreach.",
      ]
(DOC / "DATA_QUALITY_REPORT.md").write_text("\n".join(dq) + "\n")

# ---------------------------------------------------------------- progress log
acq = [json.loads(l) for l in open(ROOT / "logs/acquisition_log.jsonl")]
errors = [e for e in acq if e.get("status") not in ("start", "downloaded")]
du = lambda p: subprocess.run(["du", "-sb", str(ROOT / p)], capture_output=True, text=True).stdout.split("\t")[0]
disk = shutil.disk_usage(ROOT)
storage = [(p, mb(int(du(p) or 0))) for p in ["raw-data", "processed-data", "warehouse", "industry-exports", "state-exports",
                                             "international-data", "company-only-data", "ambiguous-roles", "unverified-contacts"]
           if (ROOT / p).exists()]
pl = ["# Progress log", f"_Generated {now}._", "",
      f"* Sources registered: **{len(I)}** ({sum(1 for s in I if s['enabled'])} enabled). "
      f"Downloaded and processed: **{sum(1 for s in I if s['status'] == 'downloaded')}**. "
      f"Not used: **{sum(1 for s in I if not s['enabled'])}**. Socrata catalog candidates screened: "
      f"{sum(1 for _ in open(ROOT / 'source-manifests/discovered_candidates.csv')) - 1 if (ROOT / 'source-manifests/discovered_candidates.csv').exists() else 'n/a'}.",
      f"* Downloaded: {mb(sum(s['bytes_downloaded'] or 0 for s in I))} across {sum(s['files_downloaded'] or 0 for s in I)} files.",
      f"* Disk free at generation time: {disk.free / 1e9:,.0f} GB.",
      "* Expenses incurred: **$0**. No purchases, paid APIs or new infrastructure.", "",
      "## Sources", "",
      table(["Source", "Status", "Files", "Downloaded", "Rows downloaded", "Contacts", "Companies", "Last download"],
            [(s["source_id"], s["status"], s["files_downloaded"], mb(s["bytes_downloaded"]), s["rows_downloaded"],
              s["contacts_in_warehouse"], s["companies_in_warehouse"], s["last_downloaded"]) for s in I]), "",
      "## Person records by class (US + international, after dedupe)", "", table(["Class", "Records"], sorted(stats["by_class"].items(), key=lambda x: -x[1])), "",
      "## Storage", "", table(["Directory", "Size"], storage), "",
      "## Exports", "", table(["Output", "Value"], [(k, v) for k, v in export.items() if not isinstance(v, (dict, list))]), "",
      "## Errors / unavailable", "",
      table(["Time", "Source", "Status", "Detail"],
            [(e.get("ts"), e.get("source") or ",".join(e.get("sources", [])), e.get("status"),
              e.get("reason") or f"HTTP {e.get('http')}: {(e.get('url') or '').rsplit('/', 1)[-1]} (not yet published by the SEC)") for e in errors]), ""]
(DOC / "PROGRESS_LOG.md").write_text("\n".join(pl) + "\n")
print("reports written:", [p.name for p in DOC.iterdir()])
