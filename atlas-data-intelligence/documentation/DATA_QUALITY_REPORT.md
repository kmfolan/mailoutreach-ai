# Data quality report
_Generated 2026-12-04 06:09 UTC from `warehouse/atlas.duckdb`._

## Headline

| Metric | Value |
|---|---|
| companies_total | 33,278,976 |
| companies_us | 25,105,343 |
| companies_us_with_website | 10,223,054 |
| companies_with_identified_executive | 5,977,698 |
| contacts_total | 13,597,540 |
| decision_makers_total | 9,578,146 |
| decision_makers_us | 4,090,799 |
| decision_makers_international | 5,487,347 |
| owners | 8,514,684 |
| founders | 15,672 |
| c_suite | 1,047,790 |
| ambiguous_roles | 4,019,394 |
| executives_with_business_email | 0 |
| executives_with_verified_email | 0 |
| executives_with_company_email | 61,218 |
| executives_with_company_domain | 172,762 |
| executives_with_business_phone | 1,191,636 |
| executives_multi_source | 26,931 |
| company_source_rows | 28,490,789 |
| master_companies | 25,105,343 |
| companies_merged_multi_source | 2,612,667 |
| contact_source_rows | 7,889,043 |
| contact_rows_without_last_name_excluded | 0 |
| unique_contacts | 7,601,690 |
| duplicate_contact_records_removed | 287,352 |
| conflicting_contact_groups | 11,742 |
| suppressed | 0 |

## Field coverage — US executives

| Field | Records | Share |
|---|---|---|
| US executives | 4,090,799 |  |
| company domain | 172,694 | 4.2% |
| person business email | 0 | 0.0% |
| company email | 61,150 | 1.5% |
| business phone | 1,185,534 | 29.0% |
| industry | 3,831,768 | 93.7% |
| NAICS code | 211,908 | 5.2% |
| employee count | 232,845 | 5.7% |
| revenue range | 11,445 | 0.3% |
| year established | 4,016,678 | 98.2% |
| ZIP | 4,089,313 | 100.0% |
| street address | 1,526,509 | 37.3% |
| corroborated by 2+ sources | 26,931 | 0.7% |

**Read this first:** the public registries used here almost never publish a person's business email. `business_email` is filled only where the source published one. No address was generated from a naming pattern, so the verified-email list is empty until person-level emails come from an approved enrichment provider (Floqer or similar, within contract limits) and are checked with Reacher.

## Confidence distribution (executives)

| Score | Executives |
|---|---|
| 80-100 | 4,628,328 |
| 60-79 | 3,614,654 |
| 40-59 | 1,335,164 |

## Employment evidence

| employment_verification_status | Executives |
|---|---|
| statutory_register:notified <date> | 5,479,024 |
| source_attested:<date> | 3,582,220 |
| source_attested:biennial_statement_date_unpublished | 457,512 |
| source_attested:active_business_license | 31,546 |
| source_attested:hpd_registration | 19,677 |
|  | 4,679 |
| source_attested:trade_name_affidavit | 3,344 |
| source_attested:unknown | 144 |

## Email verification (executives with a person email)

| Status | Executives |
|---|---|
| not_checked | 0 |

## By source (records merged into contacts)

| Source | Person records | Decision-makers | Ambiguous |
|---|---|---|---|
| uk_companies_house_psc | 5,995,850 | 5,479,024 | 516,826 |
| nppes_full | 3,656,502 | 3,487,743 | 168,759 |
| fmcsa_company_census | 2,440,493 | 30,512 | 2,409,981 |
| ct_principals | 554,415 | 6,323 | 548,092 |
| ny_active_corps | 462,454 | 462,454 | 0 |
| sec_form_d | 393,337 | 83,303 | 310,034 |
| nyc_hpd_contacts | 82,361 | 20,277 | 62,084 |
| chicago_business_owners | 39,815 | 31,656 | 8,159 |
| nyc_sbs_certified | 11,726 | 1,308 | 10,418 |
| de_trade_names | 4,291 | 3,370 | 921 |

## By industry — US executives

| Industry | Executives | With domain | With phone |
|---|---|---|---|
| Medical practices | 2,520,561 | 62,600 | 492,808 |
| Healthcare organizations | 803,137 | 52,076 | 514,973 |
| (unclassified) | 259,031 | 963 | 10,940 |
| Dental practices | 184,006 | 12,823 | 69,016 |
| Real estate development | 43,103 | 461 | 16,083 |
| Professional services | 41,435 | 5,165 | 5,665 |
| Retail | 26,665 | 4,973 | 5,747 |
| Transportation | 26,376 | 4,421 | 2,121 |
| Financial services | 24,480 | 2,477 | 22,607 |
| Real estate | 20,762 | 71 | 85 |
| Technology | 18,068 | 2,477 | 13,637 |
| Restaurants | 18,065 | 2,244 | 2,579 |
| Wholesale distribution | 11,695 | 2,538 | 2,494 |
| Commercial construction | 10,199 | 1,118 | 1,149 |
| General contractors | 7,904 | 2,022 | 2,002 |
| Automotive dealerships | 7,681 | 1,807 | 2,169 |
| Residential builders | 7,216 | 746 | 3,963 |
| Manufacturing | 5,845 | 2,288 | 3,071 |
| Personal care services | 5,520 | 307 | 34 |
| Hospitality | 3,787 | 767 | 956 |
| Legal services | 3,534 | 968 | 1,033 |
| Accounting | 3,526 | 417 | 483 |
| Landscaping | 3,236 | 410 | 336 |
| IT services | 3,171 | 960 | 921 |
| Telecommunications | 2,737 | 207 | 413 |
| HVAC | 2,594 | 670 | 560 |
| Education | 2,341 | 524 | 539 |
| Mining & Energy | 2,272 | 236 | 2,219 |
| Metal fabrication | 1,958 | 511 | 486 |
| Electrical contractors | 1,849 | 526 | 514 |
| Architecture | 1,833 | 355 | 298 |
| Software | 1,654 | 355 | 545 |
| Logistics | 1,467 | 216 | 291 |
| Plumbing | 1,445 | 74 | 105 |
| Engineering | 1,410 | 393 | 317 |
| Nonprofits | 1,245 | 209 | 184 |
| Property management | 1,116 | 63 | 53 |
| Personal & consumer services | 1,105 | 725 | 959 |
| Home services | 841 | 563 | 734 |
| Agriculture | 775 | 187 | 557 |
| Warehousing | 711 | 114 | 127 |
| Electronics manufacturing | 650 | 287 | 295 |
| Roofing | 556 | 173 | 160 |
| Cybersecurity | 547 | 209 | 208 |
| Veterinary practices | 471 | 188 | 187 |
| Industrial equipment | 451 | 255 | 233 |
| Plastics manufacturing | 370 | 116 | 109 |
| E-commerce | 217 | 22 | 69 |
| CNC machining | 194 | 108 | 116 |
| Machine shops | 181 | 47 | 64 |
| Heavy equipment dealerships | 179 | 30 | 29 |
| Utilities | 143 | 54 | 71 |
| Private schools | 134 | 62 | 53 |
| Aerospace | 113 | 37 | 43 |
| Government | 96 | 39 | 38 |
| Automotive manufacturing | 66 | 36 | 31 |
| SaaS | 50 | 1 | 46 |
| Defense manufacturing | 25 | 3 | 9 |

## By state — US executives

| State | Executives |
|---|---|
| NY | 732,488 |
| CA | 459,370 |
| FL | 327,410 |
| TX | 251,949 |
| OH | 183,057 |
| IL | 152,625 |
| PA | 114,607 |
| NJ | 111,681 |
| MI | 108,212 |
| NC | 98,566 |
| GA | 94,902 |
| MA | 92,559 |
| WA | 81,874 |
| MD | 75,091 |
| VA | 73,185 |
| CO | 70,291 |
| AZ | 69,758 |
| OR | 50,770 |
| TN | 50,619 |
| MN | 48,881 |
| LA | 48,277 |
| IN | 47,854 |
| NV | 47,169 |
| MO | 46,515 |
| OK | 44,706 |
| WI | 43,920 |
| CT | 41,642 |
| SC | 40,745 |
| KY | 38,544 |
| AL | 33,570 |
| UT | 33,376 |
| PR | 32,869 |
| NE | 30,487 |
| AR | 28,882 |
| WV | 28,839 |
| NM | 25,003 |
| KS | 23,145 |
| DC | 21,949 |
| MS | 21,613 |
| IA | 20,312 |
| ID | 18,158 |
| HI | 16,225 |
| ME | 16,036 |
| DE | 13,435 |
| NH | 12,167 |
| MT | 12,127 |
| RI | 10,970 |
| AK | 10,335 |
| ND | 8,534 |
| WY | 8,297 |
| VT | 7,602 |
| SD | 6,768 |
| AE | 651 |
| VI | 642 |
| AP | 601 |
| GU | 420 |
|  | 205 |
| AA | 126 |
| MP | 99 |
| AS | 49 |
| MH | 6 |
| FM | 5 |
| N/A | 2 |
| FLORIDA | 2 |
| USA | 2 |
| US | 2 |
| QC | 2 |
| CALIFORNIA | 2 |
| CG | 1 |
| PUERTO RICO | 1 |
| UNITED STATES | 1 |
| MASSACHUSETTS | 1 |
| TEXAS | 1 |
| PW | 1 |
| NA | 1 |
| 10025 | 1 |
| OREGON | 1 |
| NEW YORK | 1 |
| OKLAHOMA | 1 |
| CALIFORNIA (CA) | 1 |
| US NAVY | 1 |
| GEORGIA | 1 |
| HAWAII | 1 |
| CONNECTICUT | 1 |
| NO | 1 |

## Top ambiguity reasons

| Reason | Records |
|---|---|
| FMCSA company officer listed without a title (organization type not reported) | 2,262,343 |
| PSC via voting/appointment rights or significant influence, not share ownership | 516,826 |
| CT registry principal; designation blank does not state title or ownership (sole listed principal of an LLC - likely owner, unconfirmed) | 232,562 |
| CT registry principal; designation blank does not state title or ownership | 165,591 |
| FMCSA company officer listed without a title (CORPORATION) | 113,413 |
| CT registry principal; designation "Officer" does not state title or ownership | 110,191 |
| Form D relationship "Executive Officer" without a specific title | 102,470 |
| CT registry principal; designation "Officer;Director" does not state title or ownership | 33,707 |
| NPPES authorized-official title does not state ownership or C-suite role: EXECUTIVE DIRECTOR | 30,868 |
| Form D relationship "Executive Officer, Director" without a specific title | 30,639 |
| HPD HeadOfficer of a building-owner entity with no title | 28,917 |
| FMCSA company officer listed without a title (INDIVIDUAL) | 20,830 |
| NPPES authorized-official title does not state ownership or C-suite role: MEMBER | 12,565 |
| NPPES authorized-official title does not state ownership or C-suite role: DENTIST | 12,003 |
| NPPES authorized-official title does not state ownership or C-suite role: PHYSICIAN | 11,941 |
| Form D relationship "Executive Officer, Promoter" without a specific title | 11,611 |
| HPD Officer of a building-owner entity with no title | 10,520 |
| NPPES authorized-official title does not state ownership or C-suite role: PARTNER | 8,989 |
| HPD HeadOfficer of a building-owner entity titled "MEMBER" | 7,993 |
| Form D relationship "Executive Officer, Director, Promoter" without a specific title | 6,024 |
| NPPES authorized-official title does not state ownership or C-suite role: MD | 5,562 |
| NPPES authorized-official title does not state ownership or C-suite role: DOCTOR | 5,457 |
| Fund GP/manager role (EXECUTIVE OFFICER OF THE INVESTMENT MANAGER) - not an operating-company owner | 5,354 |
| NPPES authorized-official title does not state ownership or C-suite role: CHIROPRACTOR | 5,228 |
| FMCSA company officer listed without a title (PARTNERSHIP) | 4,912 |

## Deduplication and conflicts

| Metric | Value |
|---|---|
| company_source_rows | 28,490,789 |
| master_companies | 25,105,343 |
| companies_merged_multi_source | 2,612,667 |
| contact_source_rows | 7,889,043 |
| contact_rows_without_last_name_excluded | 0 |
| unique_contacts | 7,601,690 |
| duplicate_contact_records_removed | 287,352 |
| conflicting_contact_groups | 11,742 |
| suppressed | 0 |

Details: `duplicate-reports/contact_duplicates.csv`, `contact_conflicts.csv`, `company_merges.csv`.

## Known limitations

* **Currency.** NY DOS CEO names come from the latest biennial statement, whose date is not published. PPP employee counts are from 2020–21. NPPES authorized officials are updated by providers irregularly.
* **Industry.** NAICS, NPPES taxonomy, UK SIC and Overture categories are reliable. Classifications with `industry_basis = company_name_keywords` are inferred from the name and are lower confidence. Many registry companies stay unclassified rather than being guessed.
* **Company matching** uses an exact normalized name + state + ZIP (city fallback). Chains with differently named legal entities are not merged.
* **Ambiguous roles** (FMCSA officers, CT principals, NYC certification contacts, Form D unnamed executives, licensed professionals) are kept separately and need research before outreach.
