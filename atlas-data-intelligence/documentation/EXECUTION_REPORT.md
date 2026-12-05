# Execution report — Atlas B2B data acquisition, runs of 2026-12-04 (phases 1–3)

Exact per-source figures are in `PROGRESS_LOG.md`, `DATA_QUALITY_REPORT.md` and `source_inventory.csv`, generated
from the data by `scripts/make_reports.py`. This page summarizes them and records decisions and blockers.

## Result (after phase 3, the second pass through the prioritized acquisition directory)

| | Phase 1 | Phase 2 | **Now (phase 3)** |
|---|---|---|---|
| US master companies (deduplicated) | 25,105,343 | 30,341,248 | **30,355,739** |
| — with a website/domain | 10,223,054 | 10,548,140 | 10,548,140 |
| — with a business telephone | – | 13,495,240 | see DATA_QUALITY_REPORT.md |
| International companies (UK Companies House + GLEIF) | 8,173,633 | 8,173,633 | 8,173,633 |
| **US qualifying decision-makers (owner / founder / C-suite), exportable** | 4,090,799 | 5,531,734 | **5,543,804** at 5,236,839 companies |
| — of which owner / C-suite / founder | – | 3,327,050 / 2,176,580 / 28,104 | 3,330,049 / 2,184,307 / 29,448 |
| — share that is healthcare-only (NPPES) | 86% | 63% | 63% |
| International qualifying decision-makers | 5,487,347 | 5,491,286 | 5,491,297 |
| Ambiguous roles held separately for research (US, exportable) | 3,439,683 | 4,573,165 | 4,602,342 |
| Person records removed as duplicates | 287,350 | 895,798 | 913,855 (31,680 groups with conflicting titles reported) |
| Held for legal review (Washington L&I), not exported | – | 112,177 | 112,177 |
| People with a published person-level business email | 0 | 0 | **13,137** (2026-12-05: published on their own company's website, via Common Crawl) |
| Executives whose company has a published inbox / a known domain | – | 154,686 / 367,208 | 212,822 / 525,053 (all classes, incl. international; inboxes include 49,432 companies' website role inboxes) |
| US exportable executives with any email (personal business or company inbox) | – | – | **218,276** |
| Verified emails | 0 | 0 | **0** (no Reacher host and no enrichment provider enabled) |
| Money spent | $0 | $0 | **$0** |

### Emails from company websites (2026-12-05, free)

No free registry publishes owners' emails, so the one free, licensed source used is the companies' own websites as
archived by Common Crawl (crawl CC-MAIN-2026-47, Terms of Use: free reuse; the crawler honours robots.txt).
`scripts/commoncrawl_emails.py`, `scripts/attach_web_emails.py`.

| Step | Count |
|---|---|
| Exportable US executives whose company has a web domain | 523,188 |
| Searched (domain not shared by >3 companies, not a platform, free-mail or .gov domain) | 483,136 executives on 349,262 domains |
| Domains with archived home/contact/about/team pages in the crawl | 173,768 (4,077,401 candidate pages) |
| Pages read (up to 6 per domain, newest capture) | 577,670 (1,777 failed after retries and were skipped) |
| Addresses on the company's own domain | 247,794 on 84,775 domains |
| **Executives given a business email** | **13,137**: 7,355 built from first and last name, 5,502 first name only, 280 last name only (each only when no other executive at the company shares the name) |
| — by class | c_suite 10,761 · owner 2,099 · founder 277 |
| Companies given a role inbox (info@, office@ …) where they had none | 49,432 |

Every address keeps its page URL and crawl date (`notes`; `unverified-contacts/executives_website_emails.csv`).
None is generated and none has been SMTP-checked: `email_verification_status` is `not_checked`. The yield is low because
63% of US decision-makers are NPPES practitioners and sole proprietors with no website on record, and because small
sites more often publish only info@ or a contact form. Domains shared by many companies (CSC, Wolters Kluwer and other
registered-agent firms recorded as a company's domain by some registries) were excluded so no executive gets an agent's
address.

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
| **Colorado charities** (phase 3) | 19,778 | CEOs, CFOs, COOs and founders on the latest registration of charities, paid solicitors and fundraising consultants (count includes merges with other sources) |
| **NYC Local Law 44** (phase 3) | 3,928 | Principal owners and C-suite officers of developers and contractors on HPD-assisted projects |
| NYC SBS, FL DBPR | 1,618 | Mostly through merges; FL qualifiers are ambiguous on their own |

## Phase 3 — second pass through the prioritized brief

| Priority | Done | Not done / blocked |
|---|---|---|
| P1 executive data | **Colorado charities** (data.colorado.gov mr4v-jz8u, public domain): 3,473,791 filing rows downloaded and count-verified; only people on each organization's latest registration are current. 29,699 organizations, 54,244 people (14,346 C-suite, 1,662 founders, 226 owners, 38,010 ambiguous). **NYC Local Law 44** development teams (HPD): 28,988 rows; 7,875 developers, general contractors and subcontractors with 3,149 principal owners and 1,178 C-suite officers. **Healthcare niche exports** from NPPES (12 files, below). **Nonprofit niche exports** from IRS 990 (5 files), with the tax year of each return on every record | **Florida Sunbiz** still blocked (website 403, SFTP port 22 unreachable). Not circumvented |
| P2 licensing | CSLB fetcher written (`fetch_cslb.py`) | **CA CSLB**: the first Personnel download was cut off mid-file (303,781 rows of a larger file) and every later request was rejected by the F5 firewall. The partial file is kept but **not processed**; the registry shows it as partial. A free manual browser download fixes it |
| P3 tech/founders | Hugging Face `datahiveai/ycombinator-companies` checked | **Rejected**: licence CC BY-NC 2.0 (no commercial use), and it is a third-party scrape |
| P5 FMCSA + enrichment | **Persistent enrichment queue** (`queue/enrichment_queue.duckdb`): 11,827,756 `find_executives` tasks (US companies with no qualifying executive and a domain or USDOT number; FMCSA carriers first) and 94,313 `verify_email` tasks. It survives restarts, never re-requests completed work, and skips companies that have gained an executive (719 so far) | No provider enabled: LeadOcean, Floqer and Reacher are configured but **disabled** until you enter each plan's limits |
| P6 company universe | NAICS 2022 reference: 2,125 codes, 1,150 concordance rows (2022→2017), 20,373 index entries, as warehouse tables | **Iowa** dataset 554 now returns 404 |
| P7 existing Atlas tools | Queue enforces each provider's rolling window (LeadOcean: 5 hours) and weekly quota, and gives no work once either is used up | Limits are not filled in: LeadOcean's plan quotas are not visible from here |
| P8 source registry | 62 sources (`source_inventory.csv`), now including Colorado charities, NYC LL44, NAICS, the CSLB partial and the rejected YC dataset, with industry, geography, format, cost, commercial permissions and blockers | – |

### Healthcare niche exports (`healthcare-exports/`, NUCC taxonomy published by CMS)

Niches overlap: a five-location dermatology group is in Dermatology and Multi-location. An NPPES authorized official counts as an
executive only when the filed title says so.

| Niche | Executives | Owners | C-suite | Organizations |
|---|---:|---:|---:|---:|
| Dental practices | 205,659 | 165,891 | 39,662 | 204,762 |
| Orthodontics | 10,534 | 8,583 | 1,943 | 10,501 |
| Dental service organizations (DSO *candidates*: dental organizations with 3+ locations; NPPES does not say DSO) | 5,552 | 2,856 | 2,693 | 5,451 |
| Medical practices (primary care) | 176,605 | 128,054 | 48,129 | 175,039 |
| Dermatology | 9,507 | 7,102 | 2,368 | 9,475 |
| Plastic surgery | 10,159 | 5,299 | 4,836 | 10,101 |
| Physical therapy | 261,046 | 245,049 | 15,381 | 260,642 |
| Behavioral health | 929,437 | 862,806 | 61,306 | 925,313 |
| Healthcare groups (organization-level group practices, clinics, centers) | 338,410 | 151,834 | 183,843 | 332,676 |
| Medical laboratories | 11,327 | 4,782 | 6,447 | 10,946 |
| Specialty practices (physician specialists) | 294,343 | 222,435 | 71,336 | 292,963 |
| Multi-location healthcare organizations (3+ locations) | 122,507 | 23,017 | 98,757 | 105,111 |

### Nonprofit niche exports (`nonprofit-exports/`, IRS Form 990)

| Niche | Executives | Organizations |
|---|---:|---:|
| Private schools | 7,448 | 5,649 |
| Educational organizations | 29,033 | 21,143 |
| Healthcare nonprofits | 47,749 | 27,010 |
| Associations (trade, professional, business leagues, chambers) | 5,730 | 4,388 |
| All nonprofits | 286,881 | 212,126 |

### Decisions made in phase 3

* **Board offices are not management.** "Board President", "Chair of the Board" and similar titles without a CEO, founder,
  owner or executive-director title are now ambiguous in every source.
* **Colorado nonprofit presidents and executive directors are ambiguous.** Colorado publishes no pay or hours, so a paid
  chief executive cannot be told apart from a volunteer officer. A person also named on an IRS 990 keeps the 990 class.
* **Not-for-profit housing sponsors have no owners.** NYC LL44 principal owners of Housing Development Fund Corporations,
  churches and foundations are ambiguous.
* **No personal addresses.** Colorado personal mailing addresses were never downloaded; organization addresses come from
  the IRS Exempt Organizations Business Master File by EIN. NYC LL44 company locations come from the entity's own row.
* Exports of 100,000+ rows are written as `.csv.gz` to fit the disk allowance.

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
| SEC Form D 2026 Q2–Q4 | Not yet published (HTTP 404) |
| Florida Sunbiz bulk data | Public SFTP (port 22 blocked here); website behind Cloudflare (not circumvented) |
| Illinois SOS bulk | Server drops automated connections and its terms prohibit automated access |
| Iowa business entities | Dataset 554 now returns HTTP 404 (earlier it redirected to a host this network does not allow). Companies only anyway |
| Virginia SCC data | Requires accepting a consent page |
| CA CSLB licence master + personnel | F5 firewall rejects automated requests; one cut-off partial file kept, not processed. Free manual download |
| Y Combinator OSS company list | Licence unclear: not integrated |
| Hugging Face YC companies dataset | CC BY-NC 2.0 (non-commercial): rejected |
| Other state registries (GA, KY, NC, …) | No free bulk download that names officers. Several are search-only behind CAPTCHAs (not circumvented) or sold as paid bulk products |
| 1,833 Socrata catalog candidates | Screened by `discover_sources.py`; 91 had person + title columns. The five strongest were added this run; the rest are in `source-manifests/discovered_candidates.csv` |

## Blockers that need you

1. **Durability.** This cloud container is ephemeral. The warehouse, about 18 GB of raw downloads and all exports live
   only here and are deleted when the session ends. The code is in git and rebuilds everything
   (`scripts/run_pipeline.sh`; a few hours on a 4-core, 16 GB host with about 75 GB of disk). **Provide a permanent
   host** (for example a VPS with 100 GB of disk). Not done: it would incur cost.
2. **Email discovery and verification.** No free public source publishes person-level emails, so 0 of 5.5M
   executives have one. The enrichment queue is ready (`scripts/enrichment_queue.py`); enable a provider and enter its
   quotas in `scripts/enrichment_providers.json`. Options that need approval: (a) spend Floqer credits (1,105 available) on a chosen segment;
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
