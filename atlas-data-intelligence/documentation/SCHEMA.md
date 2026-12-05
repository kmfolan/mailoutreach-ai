# Database schema

Query store: `warehouse/atlas.duckdb`. Masters are also stored as Parquet in `processed-data/master_companies.parquet`
and `processed-data/master_contacts_all.parquet`. Exported CSVs use the same columns.

## `contacts` — every person record (US + international)

| Field | Type | Meaning |
|---|---|---|
| contact_id | VARCHAR | Stable id: hash of normalized name + source company key |
| company_id | VARCHAR | Master company id (`companies.company_id`) |
| source_company_id | VARCHAR | Company id within the originating source |
| first_name, last_name, full_name | VARCHAR | As published, title-cased; suffixes and credentials removed from first and last |
| original_job_title | VARCHAR | Title exactly as published by the source |
| normalized_job_title | VARCHAR | e.g. `Chief Executive Officer`, `Owner`, `Managing Member (Owner)`, `Proprietor`, `President` |
| all_roles | VARCHAR | All qualifying roles found in a combined title (`Founder; Chief Executive Officer`) |
| decision_maker_class | VARCHAR | `owner` · `founder` · `c_suite` · `ambiguous` (nonqualifying records are not stored) |
| ambiguity_reason | VARCHAR | Why an `ambiguous` record could not be classified |
| company_name, legal_company_name, parent_company | VARCHAR | |
| company_website, company_domain | VARCHAR | Domain from the source or from a matched Overture place / registry record |
| business_email | VARCHAR | Person-level business email **published by the source**, or published on the company's own website and matched to the person's name (Common Crawl; page URL, crawl date and match type in `notes`). Never pattern-generated |
| company_email | VARCHAR | Published company inbox (CT registry, FMCSA, Overture, or a role inbox such as info@ on the company's own website via Common Crawl); not a personal address |
| business_telephone | VARCHAR | 10-digit business phone; withheld for sole proprietors when it may be personal |
| professional_profile_url, company_profile_url | VARCHAR | Registry page links where available |
| industry, subindustry | VARCHAR | Atlas industry taxonomy (`documentation/DATA_QUALITY_REPORT.md` lists the values) |
| industry_basis | VARCHAR | How industry was derived: `naics:<code>`, `nppes_taxonomy:<code>`, `uk_sic:<code>`, `sec_industry_group`, `company_name_keywords`, `license_business_activity`, `overture_category`, ... |
| naics_code, sic_code | VARCHAR | |
| employee_count | VARCHAR | As reported, with the reporting basis (e.g. `12 (jobs reported to SBA, 2020-21)`) |
| employee_count_num | INTEGER | Numeric part of `employee_count`, used for filtering |
| estimated_revenue | VARCHAR | Only where a source publishes it (SEC Form D revenue range) |
| year_established, number_of_locations | INTEGER | Locations = Overture places sharing the company domain, or Chicago license sites |
| hq_city, hq_state, hq_zip, country, business_address | VARCHAR | Business address only, never residential |
| source_provider, source_id, source_record_id, source_url | VARCHAR | Provenance of the kept record |
| source_ids | VARCHAR[] | Every source that contributed a merged duplicate |
| sources | VARCHAR[] | Every `source_id:source_record_id` merged into this record |
| source_count | INTEGER | Number of merged records |
| source_publication_date, date_acquired, last_updated | DATE | |
| employment_verification_status | VARCHAR | Evidence the person held the role, never a deliverability claim: `source_attested:<date>` (NPPES last update, SEC Form D filing date, FMCSA MCS-150 date), `source_attested:biennial_statement_date_unpublished` (NY DOS), `registry_listing:<date>` (CT principals), `statutory_register:notified <date>` (UK PSC), `source_attested:active_business_license` (Chicago), `source_attested:hpd_registration`, `source_attested:trade_name_affidavit` (DE), `source_attested:certification_contact` (NYC SBS), `source_attested:unknown` (FMCSA record without a date). NULL for Form D filings without a date |
| email_verification_status | VARCHAR | `not_checked` · `verified` · `deliverable` · `risky` · `catch-all` · `invalid` · `unknown` (below) |
| email_verification_date | DATE | |
| confidence_score | INTEGER 0–100 | Source reliability and role clarity, minus a staleness penalty, plus 10 if corroborated by 2+ sources |
| licensing_restrictions | VARCHAR | Terms attached to the source |
| suppression_status | VARCHAR | `none` · `suppressed` (suppression list) · `hold_legal_review` (source under legal review; kept in the warehouse, excluded from exports and API searches) |
| notes | VARCHAR | Caveats, e.g. "currency unknown", "phone withheld" |
| all_titles | VARCHAR | All titles seen for the person across merged records |

## `executives`
Rows of `contacts` where `decision_maker_class IN ('owner','founder','c_suite')` and the record is not suppressed. Records on `hold_legal_review` are included here (for internal review) but are not returned by API/MCP searches or exports.

## `companies` — US golden companies + UK Companies House + GLEIF international
Same company columns as above plus `dba_name`, `entity_type`, `status`, `source_ids`, `sources`, `source_count`,
`source_providers`, `name_key` (normalized name without legal suffixes), `employee_count_num` and `executive_count`.

## `source_inventory`
One row per registered source: name, provider, URL, landing page, license, refresh cadence, enabled, status,
files and bytes downloaded, last download date, warehouse row counts, `unavailable_reason` and `days_since_download`.

## NAICS 2022 reference (US Census Bureau, public domain)
* `naics_2022` — `naics_code`, `title`, `level` (2–6 digits), `sector` (2-digit sector code; 31–33, 44–45 and 48–49
  are each one sector). 2,125 codes.
* `naics_2022_to_2017` — `naics_2022`, `title_2022`, `naics_2017`, `title_2017` (Census concordance; one 2022 code can
  map to several 2017 codes). Use it for sources that report 2017 codes, such as SBA PPP.
* `naics_2022_index` — `naics_code`, `index_entry`: the Census index of business activities, for mapping free-text
  descriptions to a code.

## Enrichment queue (`queue/enrichment_queue.duckdb`, separate file)
* `tasks` — `task_id` (md5 of task + company or email), `task` (`find_executives` / `verify_email`), company fields,
  `usdot_number`, `email`, `priority`, `status` (`pending`, `leased`, `done`, `no_result`, `failed`, `skipped`),
  `provider`, `attempts`, lease times, `result_json` (exactly what the provider returned), `error`.
* `usage` — one row per lease (provider, task, time): the basis for window and weekly quota checks.
* `runs` — build history.

## `meta_stats`
One JSON document of headline counts (also written to `logs/warehouse_stats.json`).

## Decision-maker classes

| Class | Includes |
|---|---|
| owner | Owner, Co-owner, Business owner, Sole owner, Proprietor/Sole proprietor, Managing member (LLC), General/Managing partner, UK PSC with ownership-of-shares band |
| founder | Founder, Co-founder (and combined titles such as `CEO/Founder`) |
| c_suite | CEO, COO, CFO, CMO, CTO, CIO, CRO, CGO, CSO, CCO, CDO, CLO, CHRO, CPO and other Chief … Officer titles; President; Chairman & CEO. CMO means Chief Medical Officer for healthcare sources |
| ambiguous | Has a possible ownership or authority signal but no qualifying title: Member, Shareholder, Partner, Limited partner, Officer, Principal officer, unnamed Form D executive officer, fund GP/manager, licensed professional, certification contact, UK PSC with control but no share band |
| excluded | General managers, VPs, directors, managers, secretaries, treasurers, sales and admin staff, registered agents, incorporators, organizers, authorized representatives, consultants |

## Email verification statuses

| Status | Meaning |
|---|---|
| not_checked | No verification run (the default for every address today) |
| verified | Reacher SMTP check `safe`: the mailbox exists and the domain is not catch-all |
| deliverable | `safe` confirmed by a second, independent verifier |
| risky | Reacher `risky` (role account, disposable, or full inbox) |
| catch-all | The domain accepts every address, so the mailbox cannot be confirmed |
| invalid | The mailbox does not exist or the domain has no MX record |
| unknown | The server did not answer conclusively (greylisting, timeout, block) |

Deliverability is **not** proof of employment. `employment_verification_status` is tracked separately.
