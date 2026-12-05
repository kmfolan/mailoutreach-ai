#!/usr/bin/env bash
# Batch 2: company-only US data (SBA PPP), global LEI (GLEIF), UK Companies House (basic + PSC owners)
cd "$(dirname "$0")/.."
F="python3 -I scripts/fetch.py"
( base=https://data.sba.gov/sites/default/files/distribution/SBA-OCA-2022-07-001
  $F sba_ppp_foia $base/public_150k_plus_240930.csv
  for i in $(seq 1 12); do $F sba_ppp_foia $base/public_up_to_150k_${i}_240930.csv; done ) &
( url=$(curl -s https://goldencopy.gleif.org/api/v2/golden-copies/publishes/latest | python3 -c "import sys,json;print(json.load(sys.stdin)['data']['lei2']['full_file']['csv']['url'])")
  $F gleif_golden_copy "$url" ) &
( for f in $(curl -s https://download.companieshouse.gov.uk/en_output.html | grep -oE 'BasicCompanyData-[0-9-]+-part[0-9]+_[0-9]+\.zip' | sort -u); do
    $F uk_companies_house_basic https://download.companieshouse.gov.uk/$f; done
  for f in $(curl -s https://download.companieshouse.gov.uk/en_pscdata.html | grep -oE 'psc-snapshot-[0-9-]+_[0-9]+of[0-9]+\.zip' | sort -u); do
    $F uk_companies_house_psc https://download.companieshouse.gov.uk/$f; done ) &
wait; echo BATCH2_DONE
