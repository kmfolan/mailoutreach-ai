# Data quality report
_Generated 2026-12-04 15:23 UTC from `warehouse/atlas.duckdb`._

## Headline

| Metric | Value |
|---|---|
| companies_total | 38,514,881 |
| companies_us | 30,341,248 |
| companies_us_with_website | 10,548,140 |
| companies_with_identified_executive | 7,175,330 |
| contacts_total | 16,291,124 |
| decision_makers_total | 11,035,789 |
| decision_makers_us | 5,544,503 |
| decision_makers_us_exportable | 5,531,734 |
| held_for_legal_review | 112,177 |
| decision_makers_international | 5,491,286 |
| owners | 8,822,512 |
| founders | 28,287 |
| c_suite | 2,184,990 |
| ambiguous_roles | 5,255,335 |
| executives_with_business_email | 0 |
| executives_with_verified_email | 0 |
| executives_with_company_email | 155,694 |
| executives_with_company_domain | 521,001 |
| executives_with_business_phone | 1,519,166 |
| executives_multi_source | 105,423 |
| company_source_rows | 34,571,829 |
| master_companies | 30,341,248 |
| companies_merged_multi_source | 3,152,366 |
| contact_source_rows | 11,191,073 |
| contact_rows_without_last_name_excluded | 0 |
| unique_contacts | 10,295,274 |
| duplicate_contact_records_removed | 895,798 |
| conflicting_contact_groups | 30,144 |
| suppressed | 1 |

## Field coverage — US executives

| Field | Records | Share |
|---|---|---|
| US executives | 5,544,503 |  |
| company domain | 520,433 | 9.4% |
| person business email | 0 | 0.0% |
| company email | 155,625 | 2.8% |
| business phone | 1,511,844 | 27.3% |
| industry | 4,588,716 | 82.8% |
| NAICS code | 387,479 | 7.0% |
| employee count | 579,379 | 10.4% |
| revenue range | 316,641 | 5.7% |
| year established | 5,390,097 | 97.2% |
| ZIP | 5,538,520 | 99.9% |
| street address | 2,839,724 | 51.2% |
| corroborated by 2+ sources | 105,165 | 1.9% |

**Read this first:** the public registries used here almost never publish a person's business email. `business_email` is filled only where the source published one. No address was generated from a naming pattern, so the verified-email list is empty until person-level emails come from an approved enrichment provider (Floqer or similar, within contract limits) and are checked with Reacher.

## Confidence distribution (executives)

| Score | Executives |
|---|---|
| 80-100 | 4,981,217 |
| 60-79 | 3,985,096 |
| 40-59 | 2,069,476 |

## Employment evidence

| employment_verification_status | Executives |
|---|---|
| statutory_register:notified <date> | 5,479,024 |
| source_attested:<date> | 3,620,081 |
| source_attested:pa_dos_current_registration | 894,936 |
| source_attested:biennial_statement_date_unpublished | 455,216 |
| source_attested:dc_beneficial_owner_active_entity | 216,365 |
| source_attested:form990_tax_year_2024 | 159,079 |
| source_attested:form990_tax_year_2025 | 64,941 |
| source_attested:active_business_license | 31,213 |
| source_attested:form990ez_tax_year_2025 | 22,826 |
| source_attested:hpd_registration | 19,620 |
| source_attested:ny_dmv_registration_current | 17,276 |
| source_attested:form990ez_tax_year_2024 | 15,342 |
| source_attested:wa_lni_principal_since_<date> | 11,818 |
| source_attested:or_ccb_license_active | 6,375 |
| source_attested:form990pf_tax_year_2024 | 5,298 |
| source_attested:form990pf_tax_year_2025 | 5,062 |
|  | 4,602 |
| source_attested:trade_name_affidavit | 3,284 |
| source_attested:form990_tax_year_2023 | 2,247 |
| source_attested:form990ez_tax_year_2023 | 692 |
| source_attested:form990_tax_year_2022 | 147 |
| source_attested:unknown | 143 |
| source_attested:form990pf_tax_year_2023 | 121 |
| source_attested:form990ez_tax_year_2022 | 65 |
| source_attested:form990pf_tax_year_2022 | 13 |
| source_attested:form990_tax_year_2021 | 2 |
| source_attested:form990ez_tax_year_2021 | 1 |

## Email verification (executives with a person email)

| Status | Executives |
|---|---|
| not_checked | 0 |

## By source (records merged into contacts)

| Source | Person records | Decision-makers | Ambiguous |
|---|---|---|---|
| uk_companies_house_psc | 5,995,850 | 5,479,024 | 516,826 |
| nppes_full | 3,655,801 | 3,489,954 | 165,847 |
| fmcsa_company_census | 2,440,481 | 48,791 | 2,391,690 |
| pa_dos_registered_businesses | 1,355,635 | 905,678 | 449,957 |
| irs_990 | 836,113 | 287,033 | 549,080 |
| ct_principals | 554,385 | 29,710 | 524,675 |
| ny_active_corps | 462,453 | 462,453 | 0 |
| sec_form_d | 423,498 | 93,142 | 330,356 |
| dc_corporate_registrations | 216,819 | 216,819 | 0 |
| wa_lni_contractors | 112,177 | 12,769 | 99,408 |
| fl_dbpr_construction | 86,008 | 212 | 85,796 |
| nyc_hpd_contacts | 82,343 | 20,276 | 62,067 |
| sec_insider_345 | 51,870 | 41,535 | 10,335 |
| or_ccb_licenses | 44,439 | 6,551 | 37,888 |
| chicago_business_owners | 39,812 | 31,791 | 8,021 |
| tx_tdlr_licenses | 19,563 | 0 | 19,563 |
| ny_dmv_facilities | 17,285 | 17,285 | 0 |
| fl_dbpr_electrical | 16,480 | 46 | 16,434 |
| tx_trec_licenses | 13,817 | 0 | 13,817 |
| nyc_sbs_certified | 11,726 | 1,415 | 10,311 |
| de_trade_names | 4,291 | 3,378 | 913 |

## By industry — US executives

| Industry | Executives | With domain | With phone |
|---|---|---|---|
| Medical practices | 2,540,707 | 70,831 | 501,703 |
| (unclassified) | 955,787 | 32,834 | 39,318 |
| Healthcare organizations | 857,700 | 94,151 | 554,319 |
| Nonprofits | 205,327 | 135,911 | 100,849 |
| Dental practices | 189,015 | 13,449 | 69,834 |
| Professional services | 118,067 | 20,131 | 18,736 |
| Real estate development | 86,184 | 2,272 | 19,377 |
| Transportation | 49,934 | 10,381 | 6,654 |
| Financial services | 46,627 | 15,328 | 38,267 |
| Retail | 46,180 | 10,275 | 11,935 |
| Restaurants | 40,307 | 5,622 | 6,584 |
| Education | 37,287 | 22,576 | 16,784 |
| Commercial construction | 33,692 | 3,429 | 5,378 |
| General contractors | 33,666 | 5,497 | 18,907 |
| Technology | 31,617 | 3,733 | 15,922 |
| Wholesale distribution | 26,517 | 6,480 | 5,790 |
| Automotive dealerships | 26,053 | 5,838 | 7,292 |
| Real estate | 20,717 | 81 | 86 |
| Manufacturing | 16,652 | 8,123 | 9,547 |
| Hospitality | 12,283 | 3,997 | 4,250 |
| IT services | 12,220 | 4,224 | 3,882 |
| Residential builders | 11,777 | 1,475 | 5,205 |
| Legal services | 11,334 | 3,775 | 3,605 |
| Personal care services | 10,390 | 357 | 165 |
| Landscaping | 9,486 | 1,075 | 1,743 |
| Telecommunications | 8,711 | 1,286 | 1,401 |
| Automotive repair | 8,613 | 1,360 | 2,231 |
| Private schools | 8,271 | 7,242 | 6,932 |
| Software | 8,256 | 3,169 | 3,833 |
| Metal fabrication | 7,534 | 1,727 | 1,835 |
| Accounting | 7,093 | 1,583 | 1,467 |
| Engineering | 6,329 | 2,622 | 1,861 |
| HVAC | 5,721 | 1,351 | 1,336 |
| Architecture | 4,865 | 1,415 | 1,106 |
| Logistics | 4,746 | 573 | 773 |
| Mining & Energy | 4,030 | 800 | 3,715 |
| Electrical contractors | 3,868 | 1,271 | 1,260 |
| Plumbing | 3,689 | 180 | 405 |
| Property management | 3,666 | 285 | 288 |
| Electronics manufacturing | 3,642 | 2,023 | 2,620 |
| Personal & consumer services | 3,057 | 2,198 | 2,855 |
| Roofing | 2,424 | 494 | 578 |
| Warehousing | 2,370 | 307 | 346 |
| Agriculture | 2,195 | 894 | 1,471 |
| Industrial equipment | 2,130 | 1,253 | 1,550 |
| Utilities | 2,043 | 1,203 | 1,596 |
| Home services | 1,985 | 1,448 | 1,862 |
| Veterinary practices | 1,501 | 585 | 580 |
| Cybersecurity | 1,482 | 615 | 478 |
| Plastics manufacturing | 1,358 | 400 | 453 |
| Government | 841 | 637 | 552 |
| Automotive manufacturing | 816 | 443 | 677 |
| Aerospace | 689 | 335 | 464 |
| Heavy equipment dealerships | 682 | 147 | 144 |
| Machine shops | 648 | 138 | 197 |
| E-commerce | 548 | 152 | 299 |
| CNC machining | 481 | 253 | 277 |
| Transportation & logistics | 359 | 115 | 109 |
| Defense manufacturing | 181 | 35 | 58 |
| Restaurants & bars | 92 | 48 | 55 |
| SaaS | 61 | 1 | 48 |

## By state — US executives

| State | Executives |
|---|---|
| PA | 1,027,116 |
| NY | 784,664 |
| CA | 508,959 |
| FL | 349,458 |
| TX | 278,678 |
| OH | 196,011 |
| IL | 168,710 |
| NJ | 122,994 |
| DC | 121,843 |
| MI | 117,780 |
| NC | 109,019 |
| MA | 108,115 |
| GA | 106,674 |
| WA | 102,233 |
| MD | 101,067 |
| VA | 96,890 |
| CO | 80,279 |
| AZ | 76,451 |
| OR | 62,649 |
| TN | 58,225 |
| MN | 57,456 |
| IN | 54,922 |
| MO | 53,745 |
| LA | 51,444 |
| WI | 50,537 |
| NV | 49,721 |
| OK | 48,103 |
| CT | 47,181 |
| SC | 45,076 |
| KY | 42,066 |
| AL | 36,961 |
| UT | 36,513 |
| PR | 33,380 |
| NE | 32,869 |
| AR | 30,920 |
| WV | 30,338 |
| NM | 26,876 |
| KS | 26,421 |
| IA | 23,583 |
| MS | 23,266 |
| ID | 19,810 |
| ME | 18,156 |
| HI | 17,743 |
| DE | 16,132 |
| MT | 14,176 |
| NH | 13,961 |
| RI | 12,768 |
| AK | 11,556 |
| ND | 9,528 |
| WY | 9,229 |
| VT | 9,055 |
| SD | 7,969 |
|  | 2,440 |
| VI | 708 |
| AE | 658 |
| AP | 603 |
| GU | 442 |
| AA | 126 |
| MP | 111 |
| AS | 60 |
| NotSet | 18 |
| UN | 9 |
| MH | 6 |
| FM | 5 |
| N/A | 3 |
| QC | 2 |
| wa | 2 |
| US | 2 |
| USA | 2 |
| FLORIDA | 2 |
| CALIFORNIA | 2 |
| PW | 2 |
| na | 1 |
| TEXAS | 1 |
| NA | 1 |
| 10025 | 1 |
| OREGON | 1 |
| UNITED STATES | 1 |
| BC | 1 |
| CG | 1 |
| PUERTO RICO | 1 |
| LK | 1 |
| n/a | 1 |
| Pa | 1 |
| MASSACHUSETTS | 1 |
| RD | 1 |
| US NAVY | 1 |
| PH | 1 |
| NO | 1 |
| NEW YORK | 1 |
| GEORGIA | 1 |
| CONNECTICUT | 1 |
| Wa | 1 |
| HAWAII | 1 |
| OKLAHOMA | 1 |
| CALIFORNIA (CA) | 1 |

## Top ambiguity reasons

| Reason | Records |
|---|---|
| FMCSA company officer listed without a title (organization type not reported) | 2,237,648 |
| PSC via voting/appointment rights or significant influence, not share ownership | 516,826 |
| Nonprofit president with no reported compensation and under 30 h/week (likely a volunteer board officer) | 401,020 |
| PA DOS party role "Governor" does not establish ownership or a C-suite role | 388,854 |
| CT registry principal; designation blank does not state title or ownership (sole listed principal of an LLC - likely owner, unconfirmed) | 231,356 |
| CT registry principal; designation blank does not state title or ownership | 160,558 |
| FMCSA company officer listed without a title (CORPORATION) | 110,549 |
| Form D relationship "Executive Officer" without a specific title | 106,779 |
| Florida DBPR qualifier for the business; a qualifier may be an employee, so ownership is not stated | 101,224 |
| CT registry principal; designation "Officer" does not state title or ownership | 97,043 |
| WA L&I principal of a Limited Liability Company (member, manager or officer); title not published | 64,730 |
| Historical: listed as a former, past or incoming officer on the Form 990 for tax year 2024 | 41,053 |
| Unpaid nonprofit officer with a C-suite title and under 20 h/week | 40,140 |
| Oregon CCB Responsible Managing Individual: may be an owner or an employee; ownership not stated | 37,873 |
| Nonprofit executive director with no reported compensation and under 30 h/week (possibly volunteer) | 33,811 |
| WA L&I principal of a Corporation (member, manager or officer); title not published | 31,471 |
| Form D relationship "Executive Officer, Director" without a specific title | 31,330 |
| HPD HeadOfficer of a building-owner entity with no title | 28,903 |
| NPPES authorized-official title does not state ownership or C-suite role: EXECUTIVE DIRECTOR | 28,369 |
| CT registry principal; designation "Officer;Director" does not state title or ownership | 27,867 |
| FMCSA company officer listed without a title (INDIVIDUAL) | 20,599 |
| Texas A/C contractor license holder for the business; Texas allows an employed licensee to hold the license, so ownership is not stated | 19,562 |
| PA DOS party role "Member" does not establish ownership or a C-suite role | 19,351 |
| Historical: listed as a former, past or incoming officer on the Form 990 for tax year 2025 | 16,438 |
| Texas designated broker of a broker company: must be an officer, manager or general partner of the entity, but title and ownership are not stated | 13,817 |

## Deduplication and conflicts

| Metric | Value |
|---|---|
| company_source_rows | 34,571,829 |
| master_companies | 30,341,248 |
| companies_merged_multi_source | 3,152,366 |
| contact_source_rows | 11,191,073 |
| contact_rows_without_last_name_excluded | 0 |
| unique_contacts | 10,295,274 |
| duplicate_contact_records_removed | 895,798 |
| conflicting_contact_groups | 30,144 |
| suppressed | 1 |

Details: `duplicate-reports/contact_duplicates.csv`, `contact_conflicts.csv`, `company_merges.csv`.

## Known limitations

* **Currency.** NY DOS CEO names come from the latest biennial statement, whose date is not published. PPP employee counts are from 2020–21. NPPES authorized officials are updated by providers irregularly.
* **Industry.** NAICS, NPPES taxonomy, UK SIC and Overture categories are reliable. Classifications with `industry_basis = company_name_keywords` are inferred from the name and are lower confidence. Many registry companies stay unclassified rather than being guessed.
* **Company matching** uses an exact normalized name + state + ZIP (city fallback). Chains with differently named legal entities are not merged.
* **Ambiguous roles** (FMCSA officers, CT principals, NYC certification contacts, Form D unnamed executives, licensed professionals) are kept separately and need research before outreach.
