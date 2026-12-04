#!/usr/bin/env bash
# Batch 5: state licensing files that name a business AND an owner / principal / qualifier (plain GET, no login).
set -u
cd "$(dirname "$0")/.."
S="python3 -I scripts/fetch_socrata.py"
$S wa_lni_contractors data.wa.gov m8qx-ubtq
$S wa_lni_principals data.wa.gov 4xk5-x9j6
$S or_ccb_licenses data.oregon.gov g77e-6bhs
$S ny_dmv_facilities data.ny.gov nhjr-rpi2
$S tx_tabc_licenses data.texas.gov kguh-7q9z
$S tx_trec_licenses data.texas.gov s7ft-44qi --where "license_type='Broker Company'"
F="https://www2.myfloridalicense.com/sto/file_download/extracts"
python3 -I scripts/fetch.py fl_dbpr_construction "$F/CONSTRUCTIONLICENSE_1.csv"
python3 -I scripts/fetch.py fl_dbpr_electrical "$F/lic08el.csv"
echo BATCH5_DONE
