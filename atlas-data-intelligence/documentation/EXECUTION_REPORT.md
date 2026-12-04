# Execution report — Atlas B2B data acquisition, runs of 2026-12-04 (phase 1 + phase 2)

Exact per-source figures are in `PROGRESS_LOG.md`, `DATA_QUALITY_REPORT.md` and `source_inventory.csv`, generated
from the data by `scripts/make_reports.py`. This page summarizes them and records decisions and blockers.

## Result (after phase 2, the prioritized acquisition directory brief)

| | Phase 1 | **Now** |
|---|---|---|
| US master companies (deduplicated) | 25,105,343 | **30,341,248** (from 34,571,829 source rows; 3,152,366 multi-source merges) |
| — with a website/domain | 10,223,054 | 10,548,140 |
| — with a business telephone | – | 13,495,240 |
| International companies (UK Companies House + GLEIF) | 8,173,633 | 8,173,633 |
| **US qualifying decision-makers (owner / founder / C-suite), exportable** | 4,090,799 | **5,531,734** at 5,231,941 companies |
| — of which owner / C-suite / founder | – | 3,327,050 / 2,176,580 / 28,104 |
| — share that is healthcare-only (NPPES) | 86% | **63%** |
| International qualifying decision-makers | 5,487,347 | 5,491,286 |
| Ambiguous roles held separately for research (US, exportable) | 3,439,683 | 4,573,165 |
| Person records removed as duplicates | 287,350 | 895,798 (30,144 groups with conflicting titles reported) |
| Held for legal review (Washington L&I), not exported | – | 112,177 person records |
| People with a published person-level business email | 0 | **0** |
| Executives whose company has a published inbox / a known domain | – | 154,686 / 367,208 |
| Verified emails | 0 | **0** (no Reacher host and no enrichment credits approved) |
| Money spent | $0 | **$0** |

### What the US decision-maker set is made of

A person merged from several sources counts once under each source.

| Source | Exportable decision-makers | Notes |
|---|---|---|
| CMS NPPES | 3,487,664 | Authorized officials of healthcare organizations and sole-proprietor practitioners. Sole proprietors' addresses and phones are withheld |
| **Pennsylvania DOS** (new) | 905,651 | Officers filed on current registrations (President/CEO/CFO… → C-suite; Owner, Sole Member, General Partner → owner). Organizers, incorporators, secretaries, treasurers, VPs and directors excluded; Member/Partner/Officer → ambiguous |
| NY Department of State | 462,366 | "CEO name" from the biennial statement. Filing date not published, so currency is unknown |
| **IRS Form 990 e-file** (new) | 286,464 | Officers of nonprofits (CEO/Executive Director/President/CFO/Founder) from 27 monthly XML archives, latest return per EIN. Board members and trustees → ambiguous |
| **DC beneficial owners** (new) | 215,026 | Beneficial owners of active DC-registered entities (DC requires owners to be listed). Owner addresses were not downloaded |
| SEC Form D | 86,889 | Executive officers and promoters with titles. Fund GPs/managers → ambiguous |
| FMCSA | 48,251 | Sole-proprietor carriers whose officer matches the legal name (plus merges) |
| **SEC Forms 3/4/5** (new) | 39,242 | Officers (CEO/CFO/COO/President…) of public issuers only; 10% holders and directors without an officer title → ambiguous. Issuer addresses from the SEC submissions bulk file |
| City of Chicago | 31,769 | Owners on active business licenses |
| CT principals | 29,145 | CT principals are ambiguous alone; these qualified through a merge with another source |
| NYC HPD | 20,276 | Officers of corporate building-owner entities |
| **NY DMV facilities** (new) | 17,284 | Personal owner names on current repair-shop/dealer registrations; government facilities removed |
| **Oregon CCB** (new) | 6,454 | Contractor licences where the responsible managing individual is the named owner; other RMIs → ambiguous |
| Delaware trade names | 3,376 | Affiant name + title |
| NYC SBS, FL DBPR | 1,618 | Mostly through merges; FL qualifiers are ambiguous on their own |

## Phase 2 — what was done against the prioritized brief

| Priority | Done | Not done / blocked |
|---|---|---|
| P1 executive data | PA DOS (2.40M businesses), DC registrations + beneficial owners, SEC Forms 3/4/5 (2022 Q1 – 2026 Q3) with issuer profiles from the SEC bulk submissions file, IRS 990 (2.01M organizations, 27/27 archives), NY DOS, CT, Form D and NPPES already loaded | **Florida Sunbiz**: bulk files are on a public SFTP (port 22 blocked here) and the website is behind Cloudflare. Not circumvented |
| P2 licensing | WA L&I contractors + principals, OR CCB, NY DMV, FL DBPR construction + electrical, TX TDLR, TX TREC broker companies, TX TABC. No licence holder is treated as an owner without evidence (qualifiers, RMIs, designated brokers, A/C licence holders → ambiguous) | **CA CSLB** personnel list (F5 firewall, manual browser download is free). **WA held for legal review** (below) |
| P3 tech/founders | YC open-source company list inspected | Not integrated: licence unclear. No leaked or scraped founder datasets were used |
| P4 commercial samples | HappierLeads: 154 free sample CSVs downloaded and **evaluated only** (4,402 rows, 1,066 US, 395 executive titles, 2,266 rows whose domain is already in the master). Seven other vendors documented (fields, licence, price). See COMMERCIAL_SAMPLES_EVALUATION.md | No full database bought, no account created, no form submitted. Samples are **not imported**: no licence covers them |
| P5 FMCSA | Census + officers loaded in phase 1 | Enrichment queue = `unverified-contacts/` (executives with a domain but no email); waiting on an approved enrichment provider |
| P6 company universe | CO business entities (1.08M, companies only: only registered agents are named), plus the phase-1 states | **Illinois** (site refuses automated access), **Iowa** (download redirects to a host not on this network allowlist), **Virginia SCC** (consent page), and paid state bulk products (GA, KY, NC, …) |
| P7 existing Atlas tools | 91 Atlas Reports prospect domains consolidated as companies (`atlas_reports_existing`); 5 existing-client domains added to `suppression_list.csv`. Supabase was read-only | CRM leads are encrypted and tenant-owned: not copied. Floqer (1,105 credits) **not spent**. LeadOcean and Reacher are not reachable from here |
| P8 source registry | `source_inventory.csv` (built from `scripts/sources.json`, 59 entries) now records URLs, industry, geography, format, size, rows, companies, qualifying executives, business emails, last updated, licence, refresh, cost and blockers for every source, including blocked ones | – |

### Decisions made in phase 2

* **Washington legal hold.** RCW 42.56.070(8) bars the use of lists of individuals obtained from Washington agencies
  for commercial purposes. WA L&I data was processed but every WA person record is `hold_legal_review`. A person
  merged with a WA record inherits the hold (4,050 merged records, 951 of which would otherwise have been exported).
  Held records stay in the warehouse and are excluded from all exports and API/MCP searches. **Needs your legal review.**
* **Exports now respect suppression and holds everywhere.** The ambiguous-roles and international exports previously
  ignored `suppression_status`, and the API's duplicate-detection and enrich endpoints did not filter it. All four were fixed.
* **No home addresses from licensing data.** FL DBPR street addresses are not kept; PA street addresses are kept only
  for corporations, LLCs and partnerships (fictitious-name filings can carry a home address).
* **Government entities removed** from NY DMV owners.

### Problems fixed in phase 2

* SEC per-CIK profile fetching was too slow (about 50/min); switched to the SEC bulk `submissions.zip`.
* IRS 990 archives returned HTTP 416 on resume once complete; `fetch.py` now treats a full-size partial file as done.
* A role-word bug put "ORGANIZER"/"MEMBER" inside DC names; role words are now stripped.
* The master build ran out of temp space; the join was narrowed and the temp cap raised. The warehouse build then
  filled the disk; rebuildable intermediates were deleted and the raw PPP CSVs were gzip-compressed (lossless, logged).

## Infrastructure findings

| System | Finding | Action |
|---|---|---|
| Supabase `atlas-crm` | Production CRM project | **Not modified.** The warehouse is standalone |
| Supabase `meridian-staging` | Security advisor: table `public.schema_migrations` has row-level security disabled, so it is readable through the public API | **Not changed.** Your decision: `ALTER TABLE "public"."schema_migrations" ENABLE ROW LEVEL SECURITY;` |
| Floqer | Account accessible (admin) | Not used. Enrichment credits cost money and need your approval |
| Vercel | Team accessible | Not used (no infrastructure created) |
| VPS / DigitalOcean | No access from this session | The warehouse lives in this cloud container (see blocker 1) |
| Reacher, LeadOcean, Crawl4AI, Scrapling, Grok bot, Activepieces | Not reachable or not found from this session | Integration points documented (Reacher: `scripts/verify_emails.py`; Grok/Activepieces: REST API) |
| GitHub | `kmfolan/mailoutreach-ai` | Code + docs committed on branch `ccr-1cf18af0-w6s59s` (no data) |

## Decisions

* **Warehouse: DuckDB + Parquet** (rationale in README). The 16 GB `warehouse/atlas.duckdb` answers filtered searches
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
| happierleads, bigdatalowcost, uscompanieslist, emailproleads, smbs, datacandy, retaileads, avocadata | **Paid**: not purchased. HappierLeads free samples evaluated only (COMMERCIAL_SAMPLES_EVALUATION.md) |
| SAM.gov entity extract | Needs a free SAM.gov API key registered by you |
| Kaggle | Needs a Kaggle API key; most contact datasets there have unclear commercial licensing |
| Hugging Face | No dataset found that has both a clear commercial license and named executives (LinkedIn-scrape sets violate the source's terms) |
| USAspending "highly compensated officers" | Names without titles; deferred |
| census.gov NAICS reference | HTTP 403 to automated clients; NAICS sector names embedded in code |
| SEC Form D 2026 Q2–Q4 | Not yet published (HTTP 404) |
| Florida Sunbiz bulk data | Public SFTP (port 22 blocked here); website behind Cloudflare (not circumvented) |
| Illinois SOS bulk | Server drops automated connections and its terms prohibit automated access |
| Iowa business entities | Download redirects to storage.googleapis.com, which this network does not allow (companies only anyway) |
| Virginia SCC data | Requires accepting a consent page |
| CA CSLB personnel list | F5 firewall blocks automated download; free manual download |
| Y Combinator OSS company list | Licence unclear: not integrated |
| Other state registries (GA, KY, NC, …) | No free bulk download that names officers. Several are search-only behind CAPTCHAs (not circumvented) or sold as paid bulk products |
| 1,833 Socrata catalog candidates | Screened by `discover_sources.py`; 91 had person + title columns. The five strongest were added this run; the rest are in `source-manifests/discovered_candidates.csv` |

## Blockers that need you

1. **Durability.** This cloud container is ephemeral. The warehouse, about 18 GB of raw downloads and all exports live
   only here and are deleted when the session ends. The code is in git and rebuilds everything
   (`scripts/run_pipeline.sh`; a few hours on a 4-core, 16 GB host with about 75 GB of disk). **Provide a permanent
   host** (for example a VPS with 100 GB of disk). Not done: it would incur cost.
2. **Email discovery and verification.** No free public source publishes person-level emails, so 0 of 5.5M
   executives have one. Options that need approval: (a) spend Floqer credits (1,105 available) on a chosen segment;
   (b) run Reacher on a host with outbound port 25 (`scripts/verify_emails.py` is ready); (c) a paid list.
3. **Washington legal review** (RCW 42.56.070(8)) before any WA L&I record is used.
4. **Free sources that need a person:** Florida Sunbiz (SFTP credentials are public, but port 22 is blocked here, so run
   it on the permanent host), CA CSLB personnel (manual browser download), Virginia SCC (accept the terms),
   People Data Labs free company dataset (web form), a SAM.gov API key and a Kaggle API key.
5. **Purchases (not made):** HappierLeads full database ($999 for one industry, $4,999 for all); paid state bulk files
   (for example GA about $1,000, KY about $2,000/month, NC about $2,000/year).
6. **API exposure.** The API binds to localhost. Exposing it needs a host plus Nginx/TLS (see API.md).
7. **Backup** (`scripts/backup.sh`) was not run here: there is not enough disk for a copy. Run it on the permanent host.

## Compliance reminders

Public-record data is not consent to contact. See LICENSING_REPORT.md for CAN-SPAM, TCPA and UK GDPR/PECR
obligations. Nothing in this system sends messages, and every export respects `suppression_list.csv`.
