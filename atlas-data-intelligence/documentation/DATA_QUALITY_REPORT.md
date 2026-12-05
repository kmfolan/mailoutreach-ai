# Data quality report
_Generated 2026-12-04 16:24 UTC from `warehouse/atlas.duckdb`._

## Headline

| Metric | Value |
|---|---|
| companies_total | 38,529,372 |
| companies_us | 30,355,739 |
| companies_us_with_website | 10,548,140 |
| companies_with_identified_executive | 7,180,523 |
| contacts_total | 16,332,390 |
| decision_makers_total | 11,047,870 |
| decision_makers_us | 5,556,573 |
| decision_makers_us_exportable | 5,543,804 |
| held_for_legal_review | 112,177 |
| decision_makers_international | 5,491,297 |
| owners | 8,825,523 |
| founders | 29,631 |
| c_suite | 2,192,716 |
| ambiguous_roles | 5,284,520 |
| executives_with_business_email | 0 |
| executives_with_verified_email | 0 |
| executives_with_company_email | 156,792 |
| executives_with_company_domain | 525,053 |
| executives_with_business_phone | 1,533,452 |
| executives_multi_source | 114,031 |
| company_source_rows | 34,609,398 |
| master_companies | 30,355,739 |
| companies_merged_multi_source | 3,160,687 |
| contact_source_rows | 11,250,396 |
| contact_rows_without_last_name_excluded | 0 |
| unique_contacts | 10,336,540 |
| duplicate_contact_records_removed | 913,855 |
| conflicting_contact_groups | 31,680 |
| suppressed | 1 |

## Field coverage — US executives

| Field | Records | Share |
|---|---|---|
| US executives | 5,556,573 |  |
| company domain | 524,485 | 9.4% |
| person business email | 0 | 0.0% |
| company email | 156,723 | 2.8% |
| business phone | 1,526,138 | 27.5% |
| industry | 4,601,966 | 82.8% |
| NAICS code | 389,824 | 7.0% |
| employee count | 583,654 | 10.5% |
| revenue range | 319,914 | 5.8% |
| year established | 5,395,614 | 97.1% |
| ZIP | 5,549,820 | 99.9% |
| street address | 2,838,787 | 51.1% |
| corroborated by 2+ sources | 113,773 | 2.0% |

**Read this first:** the public registries used here almost never publish a person's business email. `business_email` is filled only where the source published one. No address was generated from a naming pattern, so the verified-email list is empty until person-level emails come from an approved enrichment provider (Floqer or similar, within contract limits) and are checked with Reacher.

## Confidence distribution (executives)

| Score | Executives |
|---|---|
| 80-100 | 4,982,106 |
| 60-79 | 3,989,822 |
| 40-59 | 2,075,942 |

## Employment evidence

| employment_verification_status | Executives |
|---|---|
| statutory_register:notified <date> | 5,479,024 |
| source_attested:<date> | 3,619,437 |
| source_attested:pa_dos_current_registration | 894,834 |
| source_attested:biennial_statement_date_unpublished | 455,046 |
| source_attested:dc_beneficial_owner_active_entity | 216,365 |
| source_attested:form990_tax_year_2024 | 159,043 |
| source_attested:form990_tax_year_2025 | 64,914 |
| source_attested:active_business_license | 31,213 |
| source_attested:form990ez_tax_year_2025 | 22,820 |
| source_attested:hpd_registration | 19,549 |
| source_attested:ny_dmv_registration_current | 17,276 |
| source_attested:form990ez_tax_year_2024 | 15,333 |
| source_attested:wa_lni_principal_since_<date> | 11,818 |
| source_attested:or_ccb_license_active | 6,375 |
| source_attested:form990pf_tax_year_2024 | 5,297 |
| source_attested:form990pf_tax_year_2025 | 5,062 |
| source_attested:co_charity_registration_2026 | 4,624 |
|  | 4,598 |
| source_attested:trade_name_affidavit | 3,285 |
| source_attested:form990_tax_year_2023 | 2,247 |
| source_attested:co_charity_registration_2025 | 1,118 |
| source_attested:form990ez_tax_year_2023 | 692 |
| source_attested:co_charity_registration_2024 | 456 |
| source_attested:co_charity_registration_2023 | 373 |
| source_attested:co_charity_registration_2022 | 269 |
| source_attested:co_charity_registration_2021 | 264 |
| source_attested:co_charity_registration_2018 | 226 |
| source_attested:co_charity_registration_2020 | 217 |
| source_attested:co_charity_registration_2019 | 205 |
| source_attested:co_charity_registration_2016 | 184 |
| source_attested:co_charity_registration_2017 | 175 |
| source_attested:co_charity_registration_2015 | 168 |
| source_attested:co_charity_registration_2013 | 148 |
| source_attested:form990_tax_year_2022 | 147 |
| source_attested:unknown | 143 |
| source_attested:co_charity_registration_2014 | 129 |
| source_attested:co_charity_registration_2011 | 128 |
| source_attested:form990pf_tax_year_2023 | 121 |
| source_attested:co_charity_registration_2008 | 104 |
| source_attested:co_charity_registration_2009 | 102 |
| source_attested:co_charity_registration_2012 | 101 |
| source_attested:hpd_ll44_project_52122 | 95 |
| source_attested:co_charity_registration_2010 | 69 |
| source_attested:hpd_ll44_project_49722 | 66 |
| source_attested:hpd_ll44_project_49938 | 65 |
| source_attested:form990ez_tax_year_2022 | 65 |
| source_attested:co_charity_registration_2007 | 61 |
| source_attested:hpd_ll44_project_55249 | 55 |
| source_attested:hpd_ll44_project_48646 | 52 |
| source_attested:co_charity_registration_2005 | 48 |
| source_attested:co_charity_registration_2006 | 46 |
| source_attested:hpd_ll44_project_48003 | 44 |
| source_attested:hpd_ll44_project_59495 | 43 |
| source_attested:hpd_ll44_project_58955 | 43 |
| source_attested:hpd_ll44_project_63775 | 43 |
| source_attested:hpd_ll44_project_51778 | 39 |
| source_attested:hpd_ll44_project_57772 | 37 |
| source_attested:hpd_ll44_project_58015 | 35 |
| source_attested:co_charity_registration_2004 | 34 |
| source_attested:hpd_ll44_project_52435 | 34 |
| source_attested:hpd_ll44_project_55431 | 34 |
| source_attested:hpd_ll44_project_67079 | 34 |
| source_attested:co_charity_registration_2003 | 31 |
| source_attested:hpd_ll44_project_44285 | 31 |
| source_attested:hpd_ll44_project_58954 | 30 |
| source_attested:hpd_ll44_project_48906 | 29 |
| source_attested:hpd_ll44_project_46299 | 25 |
| source_attested:hpd_ll44_project_48607 | 25 |
| source_attested:hpd_ll44_project_45223 | 24 |
| source_attested:hpd_ll44_project_58480 | 24 |
| source_attested:hpd_ll44_project_51868 | 24 |
| source_attested:hpd_ll44_project_49575 | 23 |
| source_attested:hpd_ll44_project_48731 | 22 |
| source_attested:hpd_ll44_project_52758 | 22 |
| source_attested:hpd_ll44_project_52667 | 22 |
| source_attested:hpd_ll44_project_52737 | 21 |
| source_attested:hpd_ll44_project_52656 | 21 |
| source_attested:hpd_ll44_project_62039 | 21 |
| source_attested:hpd_ll44_project_63913 | 21 |
| source_attested:hpd_ll44_project_59388 | 20 |
| source_attested:hpd_ll44_project_63941 | 20 |
| source_attested:hpd_ll44_project_58891 | 20 |
| source_attested:hpd_ll44_project_45303 | 20 |
| source_attested:hpd_ll44_project_63800 | 20 |
| source_attested:hpd_ll44_project_49690 | 20 |
| source_attested:hpd_ll44_project_65210 | 20 |
| source_attested:co_charity_registration_2002 | 20 |
| source_attested:hpd_ll44_project_48910 | 20 |
| source_attested:hpd_ll44_project_52999 | 20 |
| source_attested:hpd_ll44_project_51719 | 20 |
| source_attested:hpd_ll44_project_52610 | 19 |
| source_attested:hpd_ll44_project_44282 | 19 |
| source_attested:hpd_ll44_project_52852 | 19 |
| source_attested:hpd_ll44_project_51652 | 19 |
| source_attested:hpd_ll44_project_60427 | 18 |
| source_attested:hpd_ll44_project_48765 | 18 |
| source_attested:hpd_ll44_project_52723 | 18 |
| source_attested:hpd_ll44_project_51177 | 18 |
| source_attested:hpd_ll44_project_58450 | 17 |
| source_attested:hpd_ll44_project_50026 | 17 |
| source_attested:hpd_ll44_project_49607 | 17 |
| source_attested:hpd_ll44_project_61903 | 17 |
| source_attested:hpd_ll44_project_53245 | 15 |
| source_attested:hpd_ll44_project_58860 | 15 |
| source_attested:hpd_ll44_project_48625 | 15 |
| source_attested:hpd_ll44_project_48012 | 15 |
| source_attested:hpd_ll44_project_53157 | 15 |
| source_attested:hpd_ll44_project_44405 | 15 |
| source_attested:hpd_ll44_project_65983 | 15 |
| source_attested:hpd_ll44_project_61728 | 15 |
| source_attested:hpd_ll44_project_52893 | 15 |
| source_attested:hpd_ll44_project_44348 | 15 |
| source_attested:hpd_ll44_project_64027 | 14 |
| source_attested:hpd_ll44_project_51607 | 14 |
| source_attested:hpd_ll44_project_50509 | 14 |
| source_attested:hpd_ll44_project_48132 | 14 |
| source_attested:hpd_ll44_project_51302 | 14 |
| source_attested:hpd_ll44_project_63734 | 14 |
| source_attested:hpd_ll44_project_50207 | 14 |
| source_attested:hpd_ll44_project_46264 | 14 |
| source_attested:hpd_ll44_project_62211 | 13 |
| source_attested:hpd_ll44_project_52666 | 13 |
| source_attested:hpd_ll44_project_55263 | 13 |
| source_attested:hpd_ll44_project_48735 | 13 |
| source_attested:hpd_ll44_project_54842 | 13 |
| source_attested:form990pf_tax_year_2022 | 13 |
| source_attested:hpd_ll44_project_49517 | 13 |
| source_attested:hpd_ll44_project_49272 | 13 |
| source_attested:hpd_ll44_project_51561 | 13 |
| source_attested:hpd_ll44_project_50818 | 12 |
| source_attested:hpd_ll44_project_49959 | 12 |
| source_attested:hpd_ll44_project_49625 | 12 |
| source_attested:hpd_ll44_project_51278 | 12 |
| source_attested:hpd_ll44_project_44324 | 12 |
| source_attested:hpd_ll44_project_48794 | 12 |
| source_attested:hpd_ll44_project_44239 | 12 |
| source_attested:hpd_ll44_project_54954 | 12 |
| source_attested:hpd_ll44_project_58555 | 12 |
| source_attested:hpd_ll44_project_52721 | 12 |
| source_attested:hpd_ll44_project_48632 | 11 |
| source_attested:hpd_ll44_project_58733 | 11 |
| source_attested:hpd_ll44_project_50088 | 11 |
| source_attested:hpd_ll44_project_44306 | 11 |
| source_attested:hpd_ll44_project_60327 | 11 |
| source_attested:hpd_ll44_project_44288 | 11 |
| source_attested:hpd_ll44_project_48644 | 11 |
| source_attested:hpd_ll44_project_55036 | 11 |
| source_attested:hpd_ll44_project_58793 | 11 |
| source_attested:hpd_ll44_project_50602 | 11 |
| source_attested:hpd_ll44_project_44388 | 11 |
| source_attested:hpd_ll44_project_64399 | 11 |
| source_attested:hpd_ll44_project_48643 | 11 |
| source_attested:hpd_ll44_project_55050 | 11 |
| source_attested:hpd_ll44_project_49270 | 10 |
| source_attested:hpd_ll44_project_48729 | 10 |
| source_attested:hpd_ll44_project_51301 | 10 |
| source_attested:hpd_ll44_project_54727 | 10 |
| source_attested:hpd_ll44_project_49908 | 10 |
| source_attested:hpd_ll44_project_50329 | 10 |
| source_attested:hpd_ll44_project_44409 | 10 |
| source_attested:hpd_ll44_project_58388 | 10 |
| source_attested:hpd_ll44_project_66145 | 10 |
| source_attested:hpd_ll44_project_63122 | 10 |
| source_attested:hpd_ll44_project_48638 | 10 |
| source_attested:hpd_ll44_project_59058 | 9 |
| source_attested:hpd_ll44_project_49635 | 9 |
| source_attested:hpd_ll44_project_52937 | 9 |
| source_attested:hpd_ll44_project_61842 | 9 |
| source_attested:hpd_ll44_project_50390 | 9 |
| source_attested:hpd_ll44_project_45265 | 9 |
| source_attested:hpd_ll44_project_48013 | 9 |
| source_attested:hpd_ll44_project_50638 | 9 |
| source_attested:hpd_ll44_project_48254 | 9 |
| source_attested:hpd_ll44_project_55479 | 9 |
| source_attested:hpd_ll44_project_62108 | 9 |
| source_attested:hpd_ll44_project_51260 | 9 |
| source_attested:hpd_ll44_project_55464 | 9 |
| source_attested:hpd_ll44_project_63771 | 9 |
| source_attested:hpd_ll44_project_61388 | 9 |
| source_attested:hpd_ll44_project_45326 | 8 |
| source_attested:hpd_ll44_project_62109 | 8 |
| source_attested:hpd_ll44_project_48634 | 8 |
| source_attested:hpd_ll44_project_50248 | 8 |
| source_attested:hpd_ll44_project_50196 | 8 |
| source_attested:hpd_ll44_project_50104 | 8 |
| source_attested:hpd_ll44_project_67287 | 8 |
| source_attested:hpd_ll44_project_51051 | 8 |
| source_attested:hpd_ll44_project_51867 | 8 |
| source_attested:hpd_ll44_project_63209 | 8 |
| source_attested:hpd_ll44_project_50410 | 8 |
| source_attested:hpd_ll44_project_44281 | 8 |
| source_attested:hpd_ll44_project_44369 | 8 |
| source_attested:hpd_ll44_project_51405 | 8 |
| source_attested:hpd_ll44_project_48624 | 8 |
| source_attested:hpd_ll44_project_64736 | 8 |
| source_attested:hpd_ll44_project_61931 | 8 |
| source_attested:hpd_ll44_project_63154 | 8 |
| source_attested:hpd_ll44_project_64671 | 8 |
| source_attested:hpd_ll44_project_48647 | 7 |
| source_attested:hpd_ll44_project_65054 | 7 |
| source_attested:hpd_ll44_project_48754 | 7 |
| source_attested:hpd_ll44_project_61625 | 7 |
| source_attested:hpd_ll44_project_47862 | 7 |
| source_attested:hpd_ll44_project_50282 | 7 |
| source_attested:hpd_ll44_project_49103 | 7 |
| source_attested:hpd_ll44_project_58863 | 7 |
| source_attested:hpd_ll44_project_52597 | 7 |
| source_attested:hpd_ll44_project_59031 | 7 |
| source_attested:hpd_ll44_project_55223 | 7 |
| source_attested:hpd_ll44_project_52782 | 7 |
| source_attested:hpd_ll44_project_46143 | 7 |
| source_attested:hpd_ll44_project_52783 | 7 |
| source_attested:hpd_ll44_project_48929 | 7 |
| source_attested:hpd_ll44_project_64406 | 7 |
| source_attested:hpd_ll44_project_61610 | 7 |
| source_attested:hpd_ll44_project_50424 | 7 |
| source_attested:hpd_ll44_project_48608 | 7 |
| source_attested:hpd_ll44_project_48660 | 6 |
| source_attested:hpd_ll44_project_50370 | 6 |
| source_attested:hpd_ll44_project_65373 | 6 |
| source_attested:hpd_ll44_project_51320 | 6 |
| source_attested:hpd_ll44_project_48657 | 6 |
| source_attested:hpd_ll44_project_63345 | 6 |
| source_attested:hpd_ll44_project_53461 | 6 |
| source_attested:hpd_ll44_project_49147 | 6 |
| source_attested:hpd_ll44_project_58324 | 6 |
| source_attested:hpd_ll44_project_60249 | 6 |
| source_attested:hpd_ll44_project_59946 | 6 |
| source_attested:hpd_ll44_project_52795 | 6 |
| source_attested:hpd_ll44_project_58235 | 6 |
| source_attested:hpd_ll44_project_62102 | 6 |
| source_attested:hpd_ll44_project_67129 | 6 |
| source_attested:hpd_ll44_project_44865 | 6 |
| source_attested:hpd_ll44_project_44339 | 6 |
| source_attested:hpd_ll44_project_65213 | 6 |
| source_attested:hpd_ll44_project_48752 | 6 |
| source_attested:hpd_ll44_project_50414 | 6 |
| source_attested:hpd_ll44_project_58608 | 6 |
| source_attested:hpd_ll44_project_50801 | 6 |
| source_attested:hpd_ll44_project_64436 | 6 |
| source_attested:hpd_ll44_project_44230 | 6 |
| source_attested:hpd_ll44_project_66805 | 6 |
| source_attested:hpd_ll44_project_54709 | 6 |
| source_attested:hpd_ll44_project_61608 | 6 |
| source_attested:hpd_ll44_project_54377 | 5 |
| source_attested:hpd_ll44_project_61611 | 5 |
| source_attested:hpd_ll44_project_52665 | 5 |
| source_attested:hpd_ll44_project_49281 | 5 |
| source_attested:hpd_ll44_project_52722 | 5 |
| source_attested:hpd_ll44_project_50181 | 5 |
| source_attested:hpd_ll44_project_44333 | 5 |
| source_attested:hpd_ll44_project_44280 | 5 |
| source_attested:hpd_ll44_project_54909 | 5 |
| source_attested:hpd_ll44_project_65291 | 5 |
| source_attested:hpd_ll44_project_58638 | 5 |
| source_attested:hpd_ll44_project_53188 | 5 |
| source_attested:hpd_ll44_project_52733 | 5 |
| source_attested:hpd_ll44_project_63289 | 5 |
| source_attested:hpd_ll44_project_63172 | 5 |
| source_attested:hpd_ll44_project_54520 | 5 |
| source_attested:hpd_ll44_project_49445 | 5 |
| source_attested:hpd_ll44_project_49706 | 5 |
| source_attested:hpd_ll44_project_50793 | 5 |
| source_attested:hpd_ll44_project_58623 | 5 |
| source_attested:hpd_ll44_project_44353 | 5 |
| source_attested:hpd_ll44_project_65374 | 5 |
| source_attested:hpd_ll44_project_44218 | 5 |
| source_attested:hpd_ll44_project_59105 | 5 |
| source_attested:hpd_ll44_project_48685 | 5 |
| source_attested:hpd_ll44_project_48775 | 5 |
| source_attested:hpd_ll44_project_61609 | 5 |
| source_attested:hpd_ll44_project_58980 | 5 |
| source_attested:hpd_ll44_project_63014 | 5 |
| source_attested:hpd_ll44_project_51319 | 5 |
| source_attested:hpd_ll44_project_60779 | 5 |
| source_attested:hpd_ll44_project_60049 | 5 |
| source_attested:hpd_ll44_project_49391 | 5 |
| source_attested:hpd_ll44_project_60810 | 5 |
| source_attested:hpd_ll44_project_52979 | 5 |
| source_attested:hpd_ll44_project_52021 | 5 |
| source_attested:hpd_ll44_project_55403 | 5 |
| source_attested:hpd_ll44_project_63367 | 5 |
| source_attested:hpd_ll44_project_61271 | 5 |
| source_attested:hpd_ll44_project_50131 | 5 |
| source_attested:hpd_ll44_project_52083 | 5 |
| source_attested:hpd_ll44_project_50184 | 5 |
| source_attested:hpd_ll44_project_63751 | 5 |
| source_attested:hpd_ll44_project_58966 | 5 |
| source_attested:hpd_ll44_project_53655 | 5 |
| source_attested:hpd_ll44_project_63880 | 4 |
| source_attested:hpd_ll44_project_48128 | 4 |
| source_attested:hpd_ll44_project_51950 | 4 |
| source_attested:hpd_ll44_project_51317 | 4 |
| source_attested:hpd_ll44_project_61297 | 4 |
| source_attested:hpd_ll44_project_52798 | 4 |
| source_attested:hpd_ll44_project_52985 | 4 |
| source_attested:hpd_ll44_project_59474 | 4 |
| source_attested:hpd_ll44_project_53017 | 4 |
| source_attested:hpd_ll44_project_61612 | 4 |
| source_attested:hpd_ll44_project_66769 | 4 |
| source_attested:hpd_ll44_project_57668 | 4 |
| source_attested:hpd_ll44_project_51052 | 4 |
| source_attested:hpd_ll44_project_65599 | 4 |
| source_attested:hpd_ll44_project_52415 | 4 |
| source_attested:hpd_ll44_project_49588 | 4 |
| source_attested:hpd_ll44_project_48746 | 4 |
| source_attested:hpd_ll44_project_50407 | 4 |
| source_attested:hpd_ll44_project_52674 | 4 |
| source_attested:hpd_ll44_project_50735 | 4 |
| source_attested:hpd_ll44_project_45677 | 4 |
| source_attested:hpd_ll44_project_49143 | 4 |
| source_attested:hpd_ll44_project_48679 | 4 |
| source_attested:hpd_ll44_project_51666 | 4 |
| source_attested:hpd_ll44_project_50223 | 4 |
| source_attested:hpd_ll44_project_49285 | 4 |
| source_attested:hpd_ll44_project_58965 | 4 |
| source_attested:hpd_ll44_project_48889 | 4 |
| source_attested:hpd_ll44_project_44602 | 4 |
| source_attested:hpd_ll44_project_49481 | 4 |
| source_attested:hpd_ll44_project_50959 | 4 |
| source_attested:hpd_ll44_project_48877 | 4 |
| source_attested:hpd_ll44_project_61575 | 4 |
| source_attested:hpd_ll44_project_50942 | 4 |
| source_attested:hpd_ll44_project_66858 | 4 |
| source_attested:hpd_ll44_project_47838 | 4 |
| source_attested:hpd_ll44_project_58625 | 4 |
| source_attested:hpd_ll44_project_60342 | 4 |
| source_attested:hpd_ll44_project_49501 | 4 |
| source_attested:hpd_ll44_project_47962 | 4 |
| source_attested:hpd_ll44_project_50330 | 4 |
| source_attested:hpd_ll44_project_52147 | 4 |
| source_attested:hpd_ll44_project_66653 | 4 |
| source_attested:hpd_ll44_project_65543 | 4 |
| source_attested:hpd_ll44_project_53011 | 4 |
| source_attested:hpd_ll44_project_48766 | 4 |
| source_attested:hpd_ll44_project_48788 | 4 |
| source_attested:hpd_ll44_project_58889 | 4 |
| source_attested:hpd_ll44_project_51463 | 4 |
| source_attested:hpd_ll44_project_49060 | 4 |
| source_attested:hpd_ll44_project_51104 | 4 |
| source_attested:hpd_ll44_project_51299 | 4 |
| source_attested:hpd_ll44_project_52735 | 4 |
| source_attested:hpd_ll44_project_50291 | 4 |
| source_attested:hpd_ll44_project_66651 | 3 |
| source_attested:hpd_ll44_project_51680 | 3 |
| source_attested:hpd_ll44_project_51314 | 3 |
| source_attested:hpd_ll44_project_52701 | 3 |
| source_attested:hpd_ll44_project_65280 | 3 |
| source_attested:hpd_ll44_project_59976 | 3 |
| source_attested:hpd_ll44_project_51529 | 3 |
| source_attested:hpd_ll44_project_66144 | 3 |
| source_attested:hpd_ll44_project_49716 | 3 |
| source_attested:hpd_ll44_project_58659 | 3 |
| source_attested:hpd_ll44_project_53077 | 3 |
| source_attested:hpd_ll44_project_50411 | 3 |
| source_attested:hpd_ll44_project_52646 | 3 |
| source_attested:hpd_ll44_project_60000 | 3 |
| source_attested:hpd_ll44_project_51424 | 3 |
| source_attested:hpd_ll44_project_50933 | 3 |
| source_attested:hpd_ll44_project_47841 | 3 |
| source_attested:hpd_ll44_project_67523 | 3 |
| source_attested:hpd_ll44_project_44303 | 3 |
| source_attested:hpd_ll44_project_44295 | 3 |
| source_attested:hpd_ll44_project_49657 | 3 |
| source_attested:hpd_ll44_project_48787 | 3 |
| source_attested:hpd_ll44_project_60824 | 3 |
| source_attested:hpd_ll44_project_48896 | 3 |
| source_attested:hpd_ll44_project_63760 | 3 |
| source_attested:hpd_ll44_project_50753 | 3 |
| source_attested:hpd_ll44_project_50156 | 3 |
| source_attested:hpd_ll44_project_52662 | 3 |
| source_attested:hpd_ll44_project_61593 | 3 |
| source_attested:hpd_ll44_project_58562 | 3 |
| source_attested:hpd_ll44_project_52775 | 3 |
| source_attested:hpd_ll44_project_47948 | 3 |
| source_attested:hpd_ll44_project_44362 | 3 |
| source_attested:hpd_ll44_project_50778 | 3 |
| source_attested:hpd_ll44_project_51064 | 3 |
| source_attested:hpd_ll44_project_51812 | 3 |
| source_attested:hpd_ll44_project_58936 | 3 |
| source_attested:hpd_ll44_project_67154 | 3 |
| source_attested:hpd_ll44_project_60034 | 3 |
| source_attested:hpd_ll44_project_50473 | 3 |
| source_attested:hpd_ll44_project_51274 | 3 |
| source_attested:hpd_ll44_project_44350 | 3 |
| source_attested:hpd_ll44_project_60505 | 3 |
| source_attested:hpd_ll44_project_48768 | 3 |
| source_attested:hpd_ll44_project_51031 | 3 |
| source_attested:hpd_ll44_project_49358 | 3 |
| source_attested:hpd_ll44_project_53277 | 3 |
| source_attested:hpd_ll44_project_44225 | 3 |
| source_attested:hpd_ll44_project_52774 | 3 |
| source_attested:hpd_ll44_project_50777 | 3 |
| source_attested:hpd_ll44_project_51056 | 3 |
| source_attested:hpd_ll44_project_50741 | 3 |
| source_attested:hpd_ll44_project_50655 | 3 |
| source_attested:hpd_ll44_project_48748 | 3 |
| source_attested:hpd_ll44_project_59637 | 3 |
| source_attested:hpd_ll44_project_51382 | 3 |
| source_attested:hpd_ll44_project_49067 | 3 |
| source_attested:hpd_ll44_project_48742 | 3 |
| source_attested:hpd_ll44_project_66834 | 3 |
| source_attested:hpd_ll44_project_67200 | 3 |
| source_attested:hpd_ll44_project_61290 | 3 |
| source_attested:hpd_ll44_project_60319 | 3 |
| source_attested:hpd_ll44_project_49010 | 3 |
| source_attested:hpd_ll44_project_44319 | 3 |
| source_attested:hpd_ll44_project_58876 | 3 |
| source_attested:hpd_ll44_project_53437 | 3 |
| source_attested:hpd_ll44_project_52022 | 3 |
| source_attested:hpd_ll44_project_51590 | 3 |
| source_attested:hpd_ll44_project_54838 | 3 |
| source_attested:hpd_ll44_project_44340 | 3 |
| source_attested:hpd_ll44_project_60020 | 3 |
| source_attested:hpd_ll44_project_52461 | 3 |
| source_attested:hpd_ll44_project_50605 | 2 |
| source_attested:hpd_ll44_project_51378 | 2 |
| source_attested:hpd_ll44_project_50352 | 2 |
| source_attested:hpd_ll44_project_58908 | 2 |
| source_attested:hpd_ll44_project_50609 | 2 |
| source_attested:hpd_ll44_project_48899 | 2 |
| source_attested:hpd_ll44_project_61967 | 2 |
| source_attested:hpd_ll44_project_50580 | 2 |
| source_attested:hpd_ll44_project_48902 | 2 |
| source_attested:hpd_ll44_project_48683 | 2 |
| source_attested:hpd_ll44_project_59032 | 2 |
| source_attested:hpd_ll44_project_55073 | 2 |
| source_attested:hpd_ll44_project_48891 | 2 |
| source_attested:hpd_ll44_project_64756 | 2 |
| source_attested:hpd_ll44_project_57702 | 2 |
| source_attested:hpd_ll44_project_49909 | 2 |
| source_attested:hpd_ll44_project_66929 | 2 |
| source_attested:hpd_ll44_project_50519 | 2 |
| source_attested:hpd_ll44_project_67577 | 2 |
| source_attested:hpd_ll44_project_50568 | 2 |
| source_attested:hpd_ll44_project_58972 | 2 |
| source_attested:hpd_ll44_project_59104 | 2 |
| source_attested:hpd_ll44_project_50868 | 2 |
| source_attested:hpd_ll44_project_60435 | 2 |
| source_attested:hpd_ll44_project_53473 | 2 |
| source_attested:hpd_ll44_project_52223 | 2 |
| source_attested:hpd_ll44_project_58671 | 2 |
| source_attested:hpd_ll44_project_50059 | 2 |
| source_attested:hpd_ll44_project_52752 | 2 |
| source_attested:hpd_ll44_project_51150 | 2 |
| source_attested:hpd_ll44_project_48676 | 2 |
| source_attested:hpd_ll44_project_48579 | 2 |
| source_attested:hpd_ll44_project_55437 | 2 |
| source_attested:hpd_ll44_project_61799 | 2 |
| source_attested:hpd_ll44_project_48732 | 2 |
| source_attested:hpd_ll44_project_49248 | 2 |
| source_attested:hpd_ll44_project_54360 | 2 |
| source_attested:hpd_ll44_project_48733 | 2 |
| source_attested:hpd_ll44_project_50774 | 2 |
| source_attested:hpd_ll44_project_58829 | 2 |
| source_attested:hpd_ll44_project_51357 | 2 |
| source_attested:hpd_ll44_project_49172 | 2 |
| source_attested:hpd_ll44_project_52056 | 2 |
| source_attested:hpd_ll44_project_61848 | 2 |
| source_attested:hpd_ll44_project_52941 | 2 |
| source_attested:hpd_ll44_project_60996 | 2 |
| source_attested:hpd_ll44_project_52119 | 2 |
| source_attested:hpd_ll44_project_48730 | 2 |
| source_attested:hpd_ll44_project_51565 | 2 |
| source_attested:hpd_ll44_project_66005 | 2 |
| source_attested:hpd_ll44_project_52396 | 2 |
| source_attested:hpd_ll44_project_48887 | 2 |
| source_attested:hpd_ll44_project_52661 | 2 |
| source_attested:hpd_ll44_project_48688 | 2 |
| source_attested:hpd_ll44_project_50583 | 2 |
| source_attested:hpd_ll44_project_51990 | 2 |
| source_attested:hpd_ll44_project_48677 | 2 |
| source_attested:hpd_ll44_project_51035 | 2 |
| source_attested:hpd_ll44_project_58548 | 2 |
| source_attested:hpd_ll44_project_47861 | 2 |
| source_attested:hpd_ll44_project_61740 | 2 |
| source_attested:hpd_ll44_project_48686 | 2 |
| source_attested:hpd_ll44_project_58887 | 2 |
| source_attested:hpd_ll44_project_50744 | 2 |
| source_attested:hpd_ll44_project_51300 | 2 |
| source_attested:hpd_ll44_project_47858 | 2 |
| source_attested:hpd_ll44_project_61837 | 2 |
| source_attested:hpd_ll44_project_50611 | 2 |
| source_attested:hpd_ll44_project_67636 | 2 |
| source_attested:hpd_ll44_project_48038 | 2 |
| source_attested:hpd_ll44_project_50938 | 2 |
| source_attested:hpd_ll44_project_45301 | 2 |
| source_attested:hpd_ll44_project_48937 | 2 |
| source_attested:hpd_ll44_project_49570 | 2 |
| source_attested:hpd_ll44_project_50200 | 2 |
| source_attested:hpd_ll44_project_51581 | 2 |
| source_attested:hpd_ll44_project_50623 | 2 |
| source_attested:hpd_ll44_project_64492 | 2 |
| source_attested:hpd_ll44_project_48678 | 2 |
| source_attested:hpd_ll44_project_52539 | 2 |
| source_attested:hpd_ll44_project_62289 | 2 |
| source_attested:hpd_ll44_project_48640 | 2 |
| source_attested:hpd_ll44_project_51779 | 2 |
| source_attested:hpd_ll44_project_61186 | 2 |
| source_attested:form990_tax_year_2021 | 2 |
| source_attested:hpd_ll44_project_54407 | 2 |
| source_attested:hpd_ll44_project_51396 | 2 |
| source_attested:hpd_ll44_project_65212 | 2 |
| source_attested:hpd_ll44_project_52467 | 2 |
| source_attested:hpd_ll44_project_45578 | 2 |
| source_attested:hpd_ll44_project_51123 | 2 |
| source_attested:hpd_ll44_project_50408 | 2 |
| source_attested:hpd_ll44_project_61405 | 2 |
| source_attested:hpd_ll44_project_49628 | 2 |
| source_attested:hpd_ll44_project_51271 | 2 |
| source_attested:hpd_ll44_project_58325 | 2 |
| source_attested:hpd_ll44_project_51726 | 2 |
| source_attested:hpd_ll44_project_48763 | 2 |
| source_attested:hpd_ll44_project_63769 | 2 |
| source_attested:hpd_ll44_project_49544 | 2 |
| source_attested:hpd_ll44_project_51248 | 2 |
| source_attested:hpd_ll44_project_48621 | 2 |
| source_attested:hpd_ll44_project_48755 | 2 |
| source_attested:hpd_ll44_project_44888 | 2 |
| source_attested:hpd_ll44_project_44258 | 2 |
| source_attested:hpd_ll44_project_44357 | 2 |
| source_attested:hpd_ll44_project_58790 | 1 |
| source_attested:hpd_ll44_project_58666 | 1 |
| source_attested:hpd_ll44_project_49455 | 1 |
| source_attested:hpd_ll44_project_54984 | 1 |
| source_attested:hpd_ll44_project_65730 | 1 |
| source_attested:hpd_ll44_project_50206 | 1 |
| source_attested:hpd_ll44_project_51249 | 1 |
| source_attested:hpd_ll44_project_61847 | 1 |
| source_attested:hpd_ll44_project_44265 | 1 |
| source_attested:hpd_ll44_project_48898 | 1 |
| source_attested:hpd_ll44_project_48940 | 1 |
| source_attested:hpd_ll44_project_50675 | 1 |
| source_attested:hpd_ll44_project_51522 | 1 |
| source_attested:hpd_ll44_project_61875 | 1 |
| source_attested:hpd_ll44_project_57533 | 1 |
| source_attested:hpd_ll44_project_50294 | 1 |
| source_attested:hpd_ll44_project_64796 | 1 |
| source_attested:hpd_ll44_project_62203 | 1 |
| source_attested:hpd_ll44_project_48641 | 1 |
| source_attested:hpd_ll44_project_58658 | 1 |
| source_attested:hpd_ll44_project_50157 | 1 |
| source_attested:hpd_ll44_project_53680 | 1 |
| source_attested:hpd_ll44_project_60425 | 1 |
| source_attested:hpd_ll44_project_65357 | 1 |
| source_attested:hpd_ll44_project_49418 | 1 |
| source_attested:hpd_ll44_project_53273 | 1 |
| source_attested:hpd_ll44_project_58823 | 1 |
| source_attested:hpd_ll44_project_48897 | 1 |
| source_attested:hpd_ll44_project_48890 | 1 |
| source_attested:hpd_ll44_project_50186 | 1 |
| source_attested:hpd_ll44_project_51485 | 1 |
| source_attested:hpd_ll44_project_50788 | 1 |
| source_attested:hpd_ll44_project_62209 | 1 |
| source_attested:hpd_ll44_project_51143 | 1 |
| source_attested:hpd_ll44_project_51065 | 1 |
| source_attested:hpd_ll44_project_48908 | 1 |
| source_attested:hpd_ll44_project_52816 | 1 |
| source_attested:hpd_ll44_project_53580 | 1 |
| source_attested:hpd_ll44_project_58864 | 1 |
| source_attested:hpd_ll44_project_48886 | 1 |
| source_attested:hpd_ll44_project_51252 | 1 |
| source_attested:hpd_ll44_project_48928 | 1 |
| source_attested:hpd_ll44_project_50353 | 1 |
| source_attested:hpd_ll44_project_50869 | 1 |
| source_attested:hpd_ll44_project_50795 | 1 |
| source_attested:hpd_ll44_project_60361 | 1 |
| source_attested:hpd_ll44_project_50132 | 1 |
| source_attested:hpd_ll44_project_60963 | 1 |
| source_attested:hpd_ll44_project_50815 | 1 |
| source_attested:hpd_ll44_project_49058 | 1 |
| source_attested:hpd_ll44_project_61678 | 1 |
| source_attested:hpd_ll44_project_51425 | 1 |
| source_attested:hpd_ll44_project_50201 | 1 |
| source_attested:hpd_ll44_project_48973 | 1 |
| source_attested:hpd_ll44_project_47850 | 1 |
| source_attested:hpd_ll44_project_44250 | 1 |
| source_attested:hpd_ll44_project_49026 | 1 |
| source_attested:hpd_ll44_project_49276 | 1 |
| source_attested:hpd_ll44_project_47868 | 1 |
| source_attested:hpd_ll44_project_48690 | 1 |
| source_attested:hpd_ll44_project_60784 | 1 |
| source_attested:hpd_ll44_project_48704 | 1 |
| source_attested:hpd_ll44_project_66558 | 1 |
| source_attested:hpd_ll44_project_55219 | 1 |
| source_attested:hpd_ll44_project_61701 | 1 |
| source_attested:hpd_ll44_project_65227 | 1 |
| source_attested:hpd_ll44_project_48002 | 1 |
| source_attested:hpd_ll44_project_50996 | 1 |
| source_attested:hpd_ll44_project_48895 | 1 |
| source_attested:hpd_ll44_project_51481 | 1 |
| source_attested:hpd_ll44_project_62241 | 1 |
| source_attested:hpd_ll44_project_63808 | 1 |
| source_attested:hpd_ll44_project_59117 | 1 |
| source_attested:hpd_ll44_project_66982 | 1 |
| source_attested:hpd_ll44_project_51380 | 1 |
| source_attested:hpd_ll44_project_58855 | 1 |
| source_attested:hpd_ll44_project_61841 | 1 |
| source_attested:form990ez_tax_year_2021 | 1 |
| source_attested:hpd_ll44_project_61639 | 1 |
| source_attested:hpd_ll44_project_50278 | 1 |
| source_attested:hpd_ll44_project_55026 | 1 |
| source_attested:hpd_ll44_project_51384 | 1 |
| source_attested:hpd_ll44_project_52405 | 1 |
| source_attested:hpd_ll44_project_50347 | 1 |
| source_attested:hpd_ll44_project_52888 | 1 |
| source_attested:hpd_ll44_project_50677 | 1 |
| source_attested:hpd_ll44_project_64252 | 1 |
| source_attested:hpd_ll44_project_58589 | 1 |
| source_attested:hpd_ll44_project_49533 | 1 |
| source_attested:hpd_ll44_project_51617 | 1 |
| source_attested:hpd_ll44_project_50606 | 1 |
| source_attested:hpd_ll44_project_53551 | 1 |
| source_attested:hpd_ll44_project_52000 | 1 |
| source_attested:hpd_ll44_project_52693 | 1 |
| source_attested:hpd_ll44_project_48879 | 1 |
| source_attested:hpd_ll44_project_55433 | 1 |
| source_attested:hpd_ll44_project_50847 | 1 |
| source_attested:hpd_ll44_project_62962 | 1 |
| source_attested:hpd_ll44_project_47772 | 1 |
| source_attested:hpd_ll44_project_65298 | 1 |
| source_attested:hpd_ll44_project_47888 | 1 |
| source_attested:hpd_ll44_project_58631 | 1 |
| source_attested:hpd_ll44_project_51023 | 1 |
| source_attested:hpd_ll44_project_60027 | 1 |
| source_attested:hpd_ll44_project_48014 | 1 |
| source_attested:hpd_ll44_project_49171 | 1 |
| source_attested:hpd_ll44_project_60041 | 1 |
| source_attested:hpd_ll44_project_51179 | 1 |
| source_attested:hpd_ll44_project_55467 | 1 |
| source_attested:hpd_ll44_project_50258 | 1 |
| source_attested:hpd_ll44_project_62163 | 1 |
| source_attested:hpd_ll44_project_51067 | 1 |
| source_attested:hpd_ll44_project_62299 | 1 |
| source_attested:hpd_ll44_project_50813 | 1 |
| source_attested:hpd_ll44_project_50866 | 1 |
| source_attested:hpd_ll44_project_50819 | 1 |
| source_attested:hpd_ll44_project_60434 | 1 |
| source_attested:hpd_ll44_project_48650 | 1 |
| source_attested:hpd_ll44_project_59740 | 1 |
| source_attested:hpd_ll44_project_44431 | 1 |
| source_attested:hpd_ll44_project_63777 | 1 |
| source_attested:hpd_ll44_project_48626 | 1 |
| source_attested:hpd_ll44_project_48639 | 1 |
| source_attested:hpd_ll44_project_48049 | 1 |
| source_attested:hpd_ll44_project_65523 | 1 |
| source_attested:hpd_ll44_project_61877 | 1 |
| source_attested:hpd_ll44_project_57536 | 1 |
| source_attested:hpd_ll44_project_65320 | 1 |
| source_attested:hpd_ll44_project_65337 | 1 |
| source_attested:hpd_ll44_project_65621 | 1 |
| source_attested:hpd_ll44_project_52827 | 1 |
| source_attested:hpd_ll44_project_62204 | 1 |

## Email verification (executives with a person email)

| Status | Executives |
|---|---|
| not_checked | 0 |

## By source (records merged into contacts)

| Source | Person records | Decision-makers | Ambiguous |
|---|---|---|---|
| uk_companies_house_psc | 5,995,850 | 5,479,024 | 516,826 |
| nppes_full | 3,655,802 | 3,489,415 | 166,387 |
| fmcsa_company_census | 2,440,481 | 48,875 | 2,391,606 |
| pa_dos_registered_businesses | 1,355,633 | 905,602 | 450,031 |
| irs_990 | 836,110 | 287,450 | 548,660 |
| ct_principals | 554,385 | 29,846 | 524,539 |
| ny_active_corps | 462,453 | 462,453 | 0 |
| sec_form_d | 423,507 | 93,071 | 330,436 |
| dc_corporate_registrations | 216,819 | 216,819 | 0 |
| wa_lni_contractors | 112,177 | 12,769 | 99,408 |
| fl_dbpr_construction | 86,008 | 212 | 85,796 |
| nyc_hpd_contacts | 82,343 | 20,225 | 62,118 |
| sec_insider_345 | 51,867 | 41,532 | 10,335 |
| co_charity_persons | 51,645 | 19,780 | 31,865 |
| or_ccb_licenses | 44,439 | 6,551 | 37,888 |
| chicago_business_owners | 39,812 | 31,791 | 8,021 |
| tx_tdlr_licenses | 19,563 | 0 | 19,563 |
| ny_dmv_facilities | 17,285 | 17,285 | 0 |
| fl_dbpr_electrical | 16,480 | 46 | 16,434 |
| tx_trec_licenses | 13,817 | 0 | 13,817 |
| nyc_sbs_certified | 11,726 | 1,446 | 10,280 |
| nyc_ll44_development_team | 4,634 | 3,928 | 706 |
| de_trade_names | 4,291 | 3,377 | 914 |

## By industry — US executives

| Industry | Executives | With domain | With phone |
|---|---|---|---|
| Medical practices | 2,540,698 | 70,833 | 501,704 |
| (unclassified) | 954,607 | 32,324 | 38,930 |
| Healthcare organizations | 857,442 | 94,140 | 554,600 |
| Nonprofits | 213,476 | 139,496 | 111,861 |
| Dental practices | 189,031 | 13,464 | 69,861 |
| Professional services | 118,939 | 20,282 | 19,638 |
| Real estate development | 87,682 | 2,374 | 19,499 |
| Transportation | 49,939 | 10,383 | 6,674 |
| Financial services | 46,572 | 15,349 | 38,261 |
| Retail | 46,183 | 10,273 | 11,943 |
| Restaurants | 40,320 | 5,635 | 6,612 |
| Education | 37,810 | 22,828 | 18,275 |
| Commercial construction | 35,549 | 3,765 | 5,713 |
| General contractors | 34,124 | 5,562 | 18,970 |
| Technology | 31,642 | 3,750 | 15,953 |
| Wholesale distribution | 26,518 | 6,473 | 5,813 |
| Automotive dealerships | 26,061 | 5,840 | 7,300 |
| Real estate | 20,649 | 80 | 84 |
| Manufacturing | 16,642 | 8,111 | 9,553 |
| IT services | 12,345 | 4,273 | 4,009 |
| Hospitality | 12,289 | 3,994 | 4,286 |
| Residential builders | 11,759 | 1,466 | 5,201 |
| Legal services | 11,382 | 3,800 | 3,716 |
| Personal care services | 10,391 | 357 | 166 |
| Landscaping | 9,489 | 1,075 | 1,743 |
| Telecommunications | 8,716 | 1,297 | 1,409 |
| Automotive repair | 8,613 | 1,360 | 2,231 |
| Private schools | 8,274 | 7,241 | 6,945 |
| Software | 8,250 | 3,158 | 3,829 |
| Metal fabrication | 7,532 | 1,725 | 1,835 |
| Accounting | 7,093 | 1,582 | 1,466 |
| Engineering | 6,350 | 2,631 | 1,884 |
| HVAC | 5,725 | 1,342 | 1,331 |
| Architecture | 4,865 | 1,413 | 1,106 |
| Logistics | 4,745 | 572 | 772 |
| Mining & Energy | 4,024 | 791 | 3,709 |
| Electrical contractors | 3,866 | 1,268 | 1,256 |
| Plumbing | 3,698 | 183 | 410 |
| Property management | 3,665 | 285 | 288 |
| Electronics manufacturing | 3,657 | 2,024 | 2,621 |
| Personal & consumer services | 3,061 | 2,202 | 2,859 |
| Roofing | 2,425 | 492 | 575 |
| Warehousing | 2,370 | 307 | 346 |
| Agriculture | 2,195 | 894 | 1,474 |
| Industrial equipment | 2,129 | 1,250 | 1,549 |
| Utilities | 2,046 | 1,204 | 1,599 |
| Home services | 1,983 | 1,446 | 1,860 |
| Veterinary practices | 1,503 | 586 | 583 |
| Cybersecurity | 1,488 | 619 | 481 |
| Plastics manufacturing | 1,358 | 400 | 453 |
| Government | 839 | 635 | 567 |
| Automotive manufacturing | 817 | 443 | 678 |
| Aerospace | 689 | 317 | 464 |
| Heavy equipment dealerships | 682 | 147 | 144 |
| Machine shops | 648 | 138 | 197 |
| E-commerce | 553 | 153 | 304 |
| CNC machining | 481 | 253 | 277 |
| Transportation & logistics | 359 | 115 | 109 |
| Defense manufacturing | 182 | 36 | 59 |
| Restaurants & bars | 92 | 48 | 55 |
| SaaS | 61 | 1 | 48 |

## By state — US executives

| State | Executives |
|---|---|
| PA | 1,027,285 |
| NY | 788,335 |
| CA | 509,684 |
| FL | 349,700 |
| TX | 278,903 |
| OH | 196,151 |
| IL | 168,939 |
| NJ | 123,251 |
| DC | 122,441 |
| MI | 117,846 |
| NC | 109,152 |
| MA | 108,387 |
| GA | 106,865 |
| WA | 102,328 |
| MD | 101,297 |
| VA | 97,397 |
| CO | 82,660 |
| AZ | 76,551 |
| OR | 62,689 |
| TN | 58,365 |
| MN | 57,555 |
| IN | 54,978 |
| MO | 53,823 |
| LA | 51,463 |
| WI | 50,585 |
| NV | 49,750 |
| OK | 48,127 |
| CT | 47,259 |
| SC | 45,130 |
| KY | 42,099 |
| AL | 36,986 |
| UT | 36,560 |
| PR | 33,382 |
| NE | 32,888 |
| AR | 30,933 |
| WV | 30,347 |
| NM | 26,897 |
| KS | 26,456 |
| IA | 23,600 |
| MS | 23,277 |
| ID | 19,814 |
| ME | 18,169 |
| HI | 17,758 |
| DE | 16,152 |
| MT | 14,209 |
| NH | 13,968 |
| RI | 12,780 |
| AK | 11,559 |
| ND | 9,528 |
| WY | 9,236 |
| VT | 9,080 |
| SD | 7,986 |
|  | 3,214 |
| VI | 709 |
| AE | 659 |
| AP | 605 |
| GU | 442 |
| AA | 127 |
| MP | 111 |
| AS | 60 |
| NotSet | 18 |
| UN | 9 |
| MH | 6 |
| FM | 5 |
| ON | 4 |
| US | 4 |
| N/A | 3 |
| USA | 2 |
| wa | 2 |
| QC | 2 |
| CALIFORNIA | 2 |
| PW | 2 |
| FLORIDA | 2 |
| n/a | 1 |
| NO | 1 |
| OREGON | 1 |
| Pa | 1 |
| RD | 1 |
| na | 1 |
| TEXAS | 1 |
| NA | 1 |
| 10025 | 1 |
| MASSACHUSETTS | 1 |
| BC | 1 |
| PUERTO RICO | 1 |
| LK | 1 |
| UNITED STATES | 1 |
| OT | 1 |
| GEORGIA | 1 |
| Wa | 1 |
| CONNECTICUT | 1 |
| PH | 1 |
| NEW YORK | 1 |
| HAWAII | 1 |
| US NAVY | 1 |
| OKLAHOMA | 1 |
| CALIFORNIA (CA) | 1 |
| CG | 1 |

## Top ambiguity reasons

| Reason | Records |
|---|---|
| FMCSA company officer listed without a title (organization type not reported) | 2,237,562 |
| PSC via voting/appointment rights or significant influence, not share ownership | 516,826 |
| Nonprofit president with no reported compensation and under 30 h/week (likely a volunteer board officer) | 398,773 |
| PA DOS party role "Governor" does not establish ownership or a C-suite role | 388,842 |
| CT registry principal; designation blank does not state title or ownership (sole listed principal of an LLC - likely owner, unconfirmed) | 231,352 |
| CT registry principal; designation blank does not state title or ownership | 160,544 |
| FMCSA company officer listed without a title (CORPORATION) | 110,546 |
| Form D relationship "Executive Officer" without a specific title | 106,779 |
| Florida DBPR qualifier for the business; a qualifier may be an employee, so ownership is not stated | 101,224 |
| CT registry principal; designation "Officer" does not state title or ownership | 96,927 |
| WA L&I principal of a Limited Liability Company (member, manager or officer); title not published | 64,730 |
| Historical: listed as a former, past or incoming officer on the Form 990 for tax year 2024 | 40,606 |
| Unpaid nonprofit officer with a C-suite title and under 20 h/week | 39,815 |
| Oregon CCB Responsible Managing Individual: may be an owner or an employee; ownership not stated | 37,873 |
| Nonprofit executive director with no reported compensation and under 30 h/week (possibly volunteer) | 33,521 |
| WA L&I principal of a Corporation (member, manager or officer); title not published | 31,471 |
| Form D relationship "Executive Officer, Director" without a specific title | 31,334 |
| HPD HeadOfficer of a building-owner entity with no title | 28,901 |
| NPPES authorized-official title does not state ownership or C-suite role: EXECUTIVE DIRECTOR | 28,347 |
| CT registry principal; designation "Officer;Director" does not state title or ownership | 27,833 |
| FMCSA company officer listed without a title (INDIVIDUAL) | 20,599 |
| Texas A/C contractor license holder for the business; Texas allows an employed licensee to hold the license, so ownership is not stated | 19,562 |
| PA DOS party role "Member" does not establish ownership or a C-suite role | 19,350 |
| Historical: listed as a former, past or incoming officer on the Form 990 for tax year 2025 | 16,297 |
| Nonprofit president: Colorado publishes no compensation or hours, so a paid chief executive cannot be distinguished from a volunteer board officer | 15,576 |

## Deduplication and conflicts

| Metric | Value |
|---|---|
| company_source_rows | 34,609,398 |
| master_companies | 30,355,739 |
| companies_merged_multi_source | 3,160,687 |
| contact_source_rows | 11,250,396 |
| contact_rows_without_last_name_excluded | 0 |
| unique_contacts | 10,336,540 |
| duplicate_contact_records_removed | 913,855 |
| conflicting_contact_groups | 31,680 |
| suppressed | 1 |

Details: `duplicate-reports/contact_duplicates.csv`, `contact_conflicts.csv`, `company_merges.csv`.

## Known limitations

* **Currency.** NY DOS CEO names come from the latest biennial statement, whose date is not published. PPP employee counts are from 2020–21. NPPES authorized officials are updated by providers irregularly.
* **Industry.** NAICS, NPPES taxonomy, UK SIC and Overture categories are reliable. Classifications with `industry_basis = company_name_keywords` are inferred from the name and are lower confidence. Many registry companies stay unclassified rather than being guessed.
* **Company matching** uses an exact normalized name + state + ZIP (city fallback). Chains with differently named legal entities are not merged.
* **Ambiguous roles** (FMCSA officers, CT principals, NYC certification contacts, Form D unnamed executives, licensed professionals) are kept separately and need research before outreach.
