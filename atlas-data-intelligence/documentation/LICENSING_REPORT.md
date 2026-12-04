# Licensing report
_Generated 2026-12-04 06:09 UTC from `scripts/sources.json` and the warehouse._

Every source used is a free public dataset whose published terms allow commercial reuse. Every record carries its `licensing_restrictions`, `source_url` and `date_acquired`. No paid, scraped or login-gated data was used.

## Sources used

| Source | Provider | License / terms | Contains people | Rows in warehouse |
|---|---|---|---|---|
| overture_places | Overture Maps Foundation | CDLA Permissive 2.0 (attribution: Overture Maps Foundation, Meta, Microsoft, Foursquare...) | no | 12,724,935 |
| uk_companies_house_psc | Companies House | Open Government Licence v3.0 | yes | 5,995,850 |
| uk_companies_house_basic | Companies House | Open Government Licence v3.0 | no | 5,579,936 |
| nppes_full | Centers for Medicare & Medicaid Services | US Government public data (FOIA-disclosable under 45 CFR 162.410); no restriction on reuse. Not to be used to misrepresent CMS endorsement. | yes | 5,403,542 |
| sba_ppp_foia | US Small Business Administration via data.sba.gov | US Government public domain | no | 4,886,247 |
| ny_active_corps | NY Department of State via data.ny.gov | data.ny.gov open data terms (free reuse, attribution requested) | yes | 4,747,778 |
| fmcsa_company_census | US DOT FMCSA via data.transportation.gov | US Government public domain | yes | 4,647,621 |
| gleif_golden_copy | Global Legal Entity Identifier Foundation | CC0 1.0 | no | 2,908,311 |
| sec_form_d | US Securities and Exchange Commission | US Government public domain; SEC fair-access policy (declared User-Agent, <=10 req/s) | yes | 574,544 |
| or_active_businesses | Oregon Secretary of State via data.oregon.gov | data.oregon.gov open data (public domain) | no | 565,953 |
| ct_principals | CT Secretary of the State via data.ct.gov | data.ct.gov open data (public domain / CT Open Data terms of use) | yes | 554,415 |
| ct_business_master | CT Secretary of the State via data.ct.gov | data.ct.gov open data (public domain / CT Open Data terms of use) | no | 449,444 |
| nyc_hpd_contacts | NYC Dept. of Housing Preservation & Development | NYC Open Data terms of use (free reuse) | yes | 155,191 |
| chicago_business_owners | City of Chicago Dept. of Business Affairs & Consumer Protection | City of Chicago data portal terms of use (free reuse) | yes | 39,815 |
| chicago_business_licenses | City of Chicago Dept. of Business Affairs & Consumer Protection | City of Chicago data portal terms of use (free reuse) | no | 36,245 |
| nyc_sbs_certified | NYC Dept. of Small Business Services | NYC Open Data terms of use (free reuse) | yes | 23,497 |
| de_trade_names | Delaware Division of Revenue via data.delaware.gov | Delaware Open Data terms (free reuse) | yes | 10,017 |
| sec_company_tickers | US Securities and Exchange Commission | US Government public domain | no | 0 |

## Sources not used

| Source | Reason |
|---|---|
| emailproleads | Paid product - purchase requires approval; provenance/consent of contact data unverified. |
| smbs | Paid product - purchase requires approval. |
| datacandy | Paid product - purchase requires approval. |
| retaileads | Paid product - purchase requires approval. |
| kaggle | Downloads require Kaggle account API key; most 'company/contact' datasets are scraped with unclear commercial licensing. |
| huggingface | No dataset found with clear commercial license AND named executives; LinkedIn-scrape datasets violate source ToS. |
| sam_gov | Public extract requires a SAM.gov account API key (free). Needs user to register and supply key. |
| usaspending_recipients | Officer names are 'highly compensated officers' without titles; deferred to phase 2. |
| census_naics | census.gov returns 403 to automated clients from this network; NAICS sector names embedded in code instead. |
| pdl_free_company | Requires account signup + acceptance of PDL license terms; needs user approval. Company-only (no executives). |
| uscompanieslist | Paid product - purchase requires approval. |
| happierleads | Paid product - purchase requires approval. |
| bigdatalowcost | Paid product - purchase requires approval; provenance/consent of contact data unverified. |

## Outreach compliance (applies to every record)

* Public-record contact data is **not consent**. Commercial email must comply with CAN-SPAM: accurate headers, a physical address, a working opt-out honoured within 10 business days. Add every opt-out to `verified-contacts/suppression_list.csv`.
* No telephone numbers here are verified as non-wireless. Calls or texts to wireless numbers with an autodialer need prior express consent under the TCPA, and the National Do-Not-Call Registry applies to residential and wireless numbers.
* UK Companies House PSC data (OGL v3) concerns individuals. Under UK GDPR, B2B email to sole traders and partnerships needs consent (PECR), while corporate subscribers may be emailed on a legitimate-interest basis with an opt-out. Keep `international-data/` separate and run a legitimate-interest assessment before using it.
* NPPES: CMS permits disclosure and reuse. Do not imply any CMS endorsement.
* Overture Maps (CDLA-Permissive 2.0) requires attribution when places data is redistributed.
* SEC EDGAR data was fetched under the SEC fair-access policy (declared User-Agent, below 10 requests per second).
