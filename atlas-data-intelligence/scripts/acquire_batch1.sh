#!/usr/bin/env bash
# Batch 1: large US sources with named people. Runs sequential-per-host, parallel across hosts.
cd "$(dirname "$0")/.."
F="python3 -I scripts/fetch.py"
( $F nppes_full https://download.cms.gov/nppes/NPPES_Data_Dissemination_November_2026_V2.zip ) &
( $F ct_principals "https://data.ct.gov/api/views/ka36-64k6/rows.csv?accessType=DOWNLOAD" --name ct_principals.csv
  $F ct_business_master "https://data.ct.gov/api/views/n7gp-d28j/rows.csv?accessType=DOWNLOAD" --name ct_business_master.csv ) &
( $F ny_active_corps "https://data.ny.gov/api/views/n9v6-gdp6/rows.csv?accessType=DOWNLOAD" --name ny_active_corps.csv ) &
( $F fmcsa_company_census "https://data.transportation.gov/api/views/az4n-8mr2/rows.csv?accessType=DOWNLOAD" --name fmcsa_company_census.csv ) &
( $F or_active_businesses "https://data.oregon.gov/api/views/tckn-sxa6/rows.csv?accessType=DOWNLOAD" --name or_active_businesses.csv ) &
( $F sec_company_tickers https://www.sec.gov/files/company_tickers_exchange.json
  for y in 2026 2025 2024 2023 2022 2021 2020; do for q in 4 3 2 1; do
    $F sec_form_d "https://www.sec.gov/files/structureddata/data/form-d-data-sets/${y}q${q}_d.zip"; sleep 1; done; done ) &
wait
echo BATCH1_DONE
