# Execution report — Atlas B2B data acquisition, run of 2026-12-04

Exact per-source figures are in `PROGRESS_LOG.md`, `DATA_QUALITY_REPORT.md` and `source_inventory.csv`, generated
from the data by `scripts/make_reports.py`. This page summarizes them and records decisions and blockers.

## Result

| | Count |
|---|---|
| US master companies (deduplicated across 28.5M source rows) | **25,105,343** |
| — with a website/domain | 10,223,054 |
| International companies (UK Companies House + GLEIF) | 8,173,633 |
| US qualifying decision-makers (owner / founder / C-suite) | **4,090,799** |
| International qualifying decision-makers (UK PSC owners, Form D non-US) | 5,487,347 |
| Ambiguous roles held separately for research (US) | 3,439,683 |
| Person records removed as duplicates | 287,350 |
| People with a published person-level business email | **0** |
| Verified emails | **0** (no Reacher host available) |
| Money spent | **$0** |

### What the US decision-maker set is made of

| Source | Decision-makers | Notes |
|---|---|---|
| CMS NPPES | 3,484,814 | Authorized officials of healthcare organizations (CEO/President/Owner…) and sole-proprietor practitioners. Sole proprietors' addresses and phones are withheld |
| NY Department of State | 457,512 | "CEO name" from the biennial statement. The filing date is not published, so currency is unknown |
| SEC Form D | 77,274 | Executive officers and promoters with titles, from 2020 Q1–2026 Q1 filings (25 quarterly files). Fund GPs/managers go to ambiguous |
| City of Chicago | 31,546 | Owners on active business licenses |
| NYC HPD | 19,677 | Officers of corporate building-owner entities |
| FMCSA | 16,632 | Sole-proprietor carriers whose officer matches the legal name |
| Delaware trade names | 3,344 | Affiant name + title |

**About 86% of US decision-makers are in healthcare.** NPPES is the only large free US source that names
owners and officers nationwide. Non-healthcare coverage is strongest in NY (NY DOS CEO names), IL (Chicago), CT
(principals, which stay ambiguous because CT publishes no titles) and NYC. **States without a free registry feed
that names officers have little non-healthcare coverage** (for example TX, FL, CA and GA, whose registries are
search-only or paid).

## Infrastructure findings

| System | Finding | Action |
|---|---|---|
| Supabase `atlas-crm` | Production CRM project | **Not modified.** The warehouse is standalone |
| Floqer | Account accessible (admin) | Not used. Enrichment credits cost money and need your approval |
| Vercel | Team accessible | Not used (no infrastructure created) |
| VPS / DigitalOcean | No access from this session | The warehouse lives in this cloud container (see blocker 1) |
| Reacher, LeadOcean, Crawl4AI, Scrapling, Grok bot, Activepieces | Not reachable or not found from this session | Integration points documented (Reacher: `scripts/verify_emails.py`; Grok/Activepieces: REST API) |
| GitHub | `kmfolan/mailoutreach-ai` | Code + docs committed on branch `ccr-1cf18af0-w6s59s` (no data) |

## Decisions

* **Warehouse: DuckDB + Parquet** (rationale in README). The 14 GB `warehouse/atlas.duckdb` answers filtered searches
  in about 0.05–0.4 s.
* **Socrata bulk exports were discarded.** `rows.csv` exports from data.ny.gov, data.ct.gov, data.oregon.gov and
  data.transportation.gov were silently truncated (FMCSA stopped at 475,839 of 4.5M lines). All were downloaded again
  page by page through the SODA API, with row counts verified against the server (`expected_rows == rows` in
  `logs/acquisition_log.jsonl`).
* **Conservative role mapping.** CT principals (no titles published), FMCSA officers of non-sole-proprietor carriers,
  Form D "Executive Officer" without a title, NYC SBS contacts and UK PSCs without a share band are **ambiguous**,
  not executives. Registered agents, organizers and authorized representatives (Oregon, NY) were not imported as
  people at all.
* **No email construction.** Pattern-guessed addresses were never generated. Person emails require an approved
  enrichment provider followed by Reacher verification.
* **Privacy exclusions** are listed in README. NYC HPD individual and joint owners were excluded entirely.

## Problems found and fixed during the run

* Truncated Socrata exports: replaced with count-verified paged downloads.
* A dedupe bug would have merged every contact lacking a company domain into a single record (window partition over
  NULL). It was fixed before the first build.
* The golden-company build exhausted the disk once (38 GB temp spill). It was rebuilt to stream singletons and
  aggregate only the 2.6M multi-source groups. Every heavy job now runs with a DuckDB temp-size cap.
* Name-keyword industry rules misfired on Chicago license text ("Electronic Cigarettes" became Electronics
  manufacturing, "Self-Defense" became Defense manufacturing). The rules were tightened, a Personal-care category
  was added, and the affected sources were reprocessed.
* 448k FMCSA ambiguous records had no reason because of a NULL boolean. Fixed and rebuilt; all ambiguous records now
  carry a reason.

## Not acquired, and why

| Source | Blocker |
|---|---|
| People Data Labs free company dataset | Requires an account plus acceptance of the PDL license: **needs your approval** (company-only data) |
| happierleads, bigdatalowcost, uscompanieslist, emailproleads, smbs, datacandy, retaileads | **Paid**: not purchased. emailproleads and bigdatalowcost also have unverified consent and provenance |
| SAM.gov entity extract | Needs a free SAM.gov API key registered by you |
| Kaggle | Needs a Kaggle API key; most contact datasets there have unclear commercial licensing |
| Hugging Face | No dataset found that has both a clear commercial license and named executives (LinkedIn-scrape sets violate the source's terms) |
| USAspending "highly compensated officers" | Names without titles; deferred |
| census.gov NAICS reference | HTTP 403 to automated clients; NAICS sector names embedded in code |
| SEC Form D 2026 Q2–Q4 | Not yet published (HTTP 404) |
| Other state registries (TX, FL, CA, GA, …) | No free bulk download that names officers. Several are search-only behind CAPTCHAs (not circumvented) or sold as paid bulk products |
| 1,833 Socrata catalog candidates | Screened by `discover_sources.py`; 91 had person + title columns. The five strongest were added this run; the rest are in `source-manifests/discovered_candidates.csv` |

## Blockers that need you

1. **Durability.** This cloud container is ephemeral. The 14 GB warehouse, 14 GB of raw downloads and all exports
   live only here and will be deleted when the session ends. The code is in git and can rebuild everything
   (`scripts/run_pipeline.sh`; expect a few hours on a 4-core, 16 GB host). For a permanent copy, provide a host (for example a VPS with 100 GB
   disk) and run the pipeline there. **Not done: provisioning would incur cost.**
2. **Email discovery and verification.** No public source here publishes person-level emails. Options needing approval:
   (a) Floqer enrichment on a chosen segment, within your contract limits; (b) a Reacher instance on a host with
   outbound port 25 (`scripts/verify_emails.py` is ready).
3. **Approvals** for PDL signup, a SAM.gov key, a Kaggle key, or any paid list.
4. **API exposure.** The API binds to localhost. Exposing it to the Grok bot or Activepieces needs a host plus
   Nginx/TLS (see API.md). No keys are left configured; create your own with `--new-key`.
5. **Backup** (`scripts/backup.sh`) was not run here: a 14 GB copy does not fit the remaining session disk. Run it on
   the permanent host.

## Compliance reminders

Public-record data is not consent to contact. See LICENSING_REPORT.md for CAN-SPAM, TCPA and UK GDPR/PECR
obligations. Nothing in this system sends messages, and every export respects `suppression_list.csv`.
