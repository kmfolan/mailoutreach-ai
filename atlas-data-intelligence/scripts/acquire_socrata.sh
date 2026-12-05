#!/usr/bin/env bash
cd "$(dirname "$0")/.."
S="python3 scripts/fetch_socrata.py"
( $S fmcsa_company_census data.transportation.gov az4n-8mr2 --where "status_code='A'" ) &
( $S ny_active_corps data.ny.gov n9v6-gdp6 ) &
( $S ct_business_master data.ct.gov n7gp-d28j --where "status='Active'"; $S ct_principals data.ct.gov ka36-64k6 ) &
( $S or_active_businesses data.oregon.gov tckn-sxa6 ) &
wait; echo SOCRATA_DONE
