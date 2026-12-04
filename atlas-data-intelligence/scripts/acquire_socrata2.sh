#!/usr/bin/env bash
# Resume NY/FMCSA paged downloads and fetch city/state owner datasets (resumable).
cd "$(dirname "$0")/.."
S="python3 scripts/fetch_socrata.py"
( $S fmcsa_company_census data.transportation.gov az4n-8mr2 --where "status_code='A'" ) &
( $S ny_active_corps data.ny.gov n9v6-gdp6 ) &
( $S chicago_business_owners data.cityofchicago.org ezma-pppn; $S chicago_business_licenses data.cityofchicago.org uupf-x98q --where "license_status='AAI'" ) &
( $S nyc_sbs_certified data.cityofnewyork.us ci93-uc8s; $S nyc_hpd_contacts data.cityofnewyork.us feu5-w2e2 ) &
( $S de_trade_names data.delaware.gov i7m4-42sn ) &
wait; echo SOCRATA2_DONE
