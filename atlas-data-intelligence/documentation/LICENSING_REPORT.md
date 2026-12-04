# Licensing report
_Generated 2026-12-04 16:24 UTC from `scripts/sources.json` and the warehouse._

Every source used is a free public dataset whose published terms allow commercial reuse. Every record carries its `licensing_restrictions`, `source_url` and `date_acquired`. No paid, scraped or login-gated data was used.

## Sources used

| Source | Provider | License / terms | Contains people | Rows in warehouse |
|---|---|---|---|---|
| overture_places | Overture Maps Foundation | CDLA Permissive 2.0 (attribution: Overture Maps Foundation, Meta, Microsoft, Foursquare...) | no | 12,724,935 |
| uk_companies_house_psc | Companies House | Open Government Licence v3.0 | yes | 5,995,850 |
| uk_companies_house_basic | Companies House | Open Government Licence v3.0 | no | 5,579,936 |
| nppes_full | Centers for Medicare & Medicaid Services | US Government public data (FOIA-disclosable under 45 CFR 162.410); no restriction on reuse. Not to be used to misrepresent CMS endorsement. | yes | 5,402,842 |
| sba_ppp_foia | US Small Business Administration via data.sba.gov | US Government public domain | no | 4,886,247 |
| ny_active_corps | NY Department of State via data.ny.gov | data.ny.gov open data terms (free reuse, attribution requested) | yes | 4,747,777 |
| fmcsa_company_census | US DOT FMCSA via data.transportation.gov | US Government public domain | yes | 4,647,609 |
| pa_dos_registered_businesses | Pennsylvania Department of State | Public Domain - U.S. Government Works | yes | 3,739,535 |
| gleif_golden_copy | Global Legal Entity Identifier Foundation | CC0 1.0 | no | 2,908,311 |
| irs_990 | Internal Revenue Service | US Government public domain | yes | 2,754,405 |
| co_business_entities | Colorado SOS | Public domain (Colorado Information Marketplace) | no | 1,071,615 |
| sec_form_d | US Securities and Exchange Commission | US Government public domain; SEC fair-access policy (declared User-Agent, <=10 req/s) | yes | 621,115 |
| or_active_businesses | Oregon Secretary of State via data.oregon.gov | data.oregon.gov open data (public domain) | no | 565,953 |
| ct_principals | CT Secretary of the State via data.ct.gov | data.ct.gov open data (public domain / CT Open Data terms of use) | yes | 554,385 |
| ct_business_master | CT Secretary of the State via data.ct.gov | data.ct.gov open data (public domain / CT Open Data terms of use) | no | 449,444 |
| dc_corporate_registrations | DC DLCP | CC BY 4.0 | yes | 337,457 |
| wa_lni_contractors | Washington L&I | ODC-PDDL (public domain); RCW 42.56.070(8) commercial-list restriction | yes | 185,638 |
| fl_dbpr_construction | Florida DBPR | Florida public records (Ch. 119 F.S.) | yes | 170,149 |
| nyc_hpd_contacts | NYC Dept. of Housing Preservation & Development | NYC Open Data terms of use (free reuse) | yes | 155,173 |
| tx_tdlr_licenses | TDLR | Texas Open Data Portal (public information) | yes | 122,121 |
| or_ccb_licenses | Oregon Construction Contractors Board | Public domain | yes | 90,164 |
| co_charity_persons | Colorado Department of State (data.colorado.gov) | Public domain (Colorado Information Marketplace) | yes | 81,279 |
| tx_tabc_licenses | TABC | Texas Open Data Portal | no | 66,029 |
| sec_insider_345 | SEC | US Government public domain (SEC fair-access policy) | yes | 60,695 |
| chicago_business_owners | City of Chicago Dept. of Business Affairs & Consumer Protection | City of Chicago data portal terms of use (free reuse) | yes | 39,812 |
| ny_dmv_facilities | NY DMV | data.ny.gov terms | yes | 38,672 |
| chicago_business_licenses | City of Chicago Dept. of Business Affairs & Consumer Protection | City of Chicago data portal terms of use (free reuse) | no | 36,245 |
| fl_dbpr_electrical | Florida DBPR | Florida public records (Ch. 119 F.S.) | yes | 33,176 |
| tx_trec_licenses | TREC | Texas Open Data Portal | yes | 27,589 |
| nyc_sbs_certified | NYC Dept. of Small Business Services | NYC Open Data terms of use (free reuse) | yes | 23,497 |
| nyc_ll44_development_team | NYC Department of Housing Preservation and Development | NYC Open Data Terms of Use | yes | 11,458 |
| de_trade_names | Delaware Division of Revenue via data.delaware.gov | Delaware Open Data terms (free reuse) | yes | 10,017 |
| atlas_reports_existing | Atlas (Supabase atlas-reports) | Internal | no | 90 |
| sec_company_tickers | US Securities and Exchange Commission | US Government public domain | no | 0 |
| census_naics | US Census Bureau | Public domain (US federal government work) | no | 0 |
| sec_issuer_profiles | SEC | US Government public domain | no | 0 |
| sec_submissions_bulk | SEC | US Government public domain | no | 0 |
| irs_990_xml | IRS | US Government public domain | yes | 0 |
| irs_eo_bmf | IRS | US Government public domain | no | 0 |
| dc_beneficial_owners | DC DLCP | CC BY 4.0 | yes | 0 |
| wa_lni_principals | Washington L&I | ODC-PDDL | yes | 0 |

## Sources not used

| Source | Reason |
|---|---|
| huggingface | No dataset found with clear commercial license AND named executives; LinkedIn-scrape datasets violate source ToS. |
| smbs | Paid product - purchase requires approval. |
| emailproleads | Paid product - purchase requires approval; provenance/consent of contact data unverified. |
| usaspending_recipients | Officer names are 'highly compensated officers' without titles; deferred to phase 2. |
| uscompanieslist | Paid product - purchase requires approval. |
| datacandy | Paid product - purchase requires approval. |
| bigdatalowcost | Paid product - purchase requires approval; provenance/consent of contact data unverified. |
| happierleads | Paid product - purchase requires approval. |
| retaileads | Paid product - purchase requires approval. |
| kaggle | Downloads require Kaggle account API key; most 'company/contact' datasets are scraped with unclear commercial licensing. |
| happierleads_samples | Evaluation only - not imported (no licence for samples). See COMMERCIAL_SAMPLES_EVALUATION.md |
| yc_oss_companies | Licence unclear (no repo licence; YC ToU) - downloaded, not integrated |
| fl_sunbiz | Blocked: dos.fl.gov and the Sunbiz data pages return 403 (Cloudflare challenge) and SFTP port 22 is not reachable from this network. Remedy: run fetch from a host with SFTP egress using the published shared public login (free). |
| il_sos_bulk | Blocked: server drops automated connections and site terms prohibit automated access; download manually in a browser |
| iowa_business_entities | Dataset 554 now returns 404 from idh-be.iowa.gov (was a redirect to storage.googleapis.com). Companies only, no officers. |
| va_scc_data_sales | Pending: redirects to an interactive consent page; not automated |
| ca_cslb_personnel | Blocked: CSLB Data Portal sits behind an F5 bot firewall ('Request Rejected') after the first request. Not circumvented. Remedy: download License Master + Personnel CSVs manually in a browser (free) into raw-data/ca_cslb_personnel/ and rerun process steps |
| paid_state_registries | Paid or subscription agreement required - needs approval |
| pdl_free_company | Requires account signup + acceptance of PDL license terms; needs user approval. Company-only (no executives). |
| sam_gov | Public extract requires a SAM.gov account API key (free). Needs user to register and supply key. |
| hf_ycombinator_companies | Rejected: CC BY-NC 2.0 forbids commercial use; also a third-party scrape of ycombinator.com, not an authorized redistribution. |

## Outreach compliance (applies to every record)

* Public-record contact data is **not consent**. Commercial email must comply with CAN-SPAM: accurate headers, a physical address, a working opt-out honoured within 10 business days. Add every opt-out to `verified-contacts/suppression_list.csv`.
* No telephone numbers here are verified as non-wireless. Calls or texts to wireless numbers with an autodialer need prior express consent under the TCPA, and the National Do-Not-Call Registry applies to residential and wireless numbers.
* UK Companies House PSC data (OGL v3) concerns individuals. Under UK GDPR, B2B email to sole traders and partnerships needs consent (PECR), while corporate subscribers may be emailed on a legitimate-interest basis with an opt-out. Keep `international-data/` separate and run a legitimate-interest assessment before using it.
* NPPES: CMS permits disclosure and reuse. Do not imply any CMS endorsement.
* Overture Maps (CDLA-Permissive 2.0) requires attribution when places data is redistributed.
* SEC EDGAR data was fetched under the SEC fair-access policy (declared User-Agent, below 10 requests per second).
