#!/usr/bin/env bash
# Atlas Data Intelligence - full refresh. Every step is resumable/idempotent.
#   scripts/run_pipeline.sh            # acquire + process + build + export
#   SKIP_ACQUIRE=1 scripts/run_pipeline.sh   # rebuild from data already on disk
# No paid service is called. Email verification (Reacher) is a separate, opt-in step.
set -euo pipefail
cd "$(dirname "$0")/.."
export ATLAS_MEM=${ATLAS_MEM:-8GB} ATLAS_THREADS=${ATLAS_THREADS:-4}
log(){ echo "[$(date -u +%FT%TZ)] $*" | tee -a logs/pipeline_runs.log; }
df -h . | tail -1 | tee -a logs/pipeline_runs.log
if [ -z "${SKIP_ACQUIRE:-}" ]; then
  log "acquire: bulk files (NPPES, SEC Form D, GLEIF, UK CH, PPP)"; scripts/acquire_batch1.sh; scripts/acquire_batch2.sh
  log "acquire: Socrata registries";  scripts/acquire_socrata.sh; scripts/acquire_socrata2.sh
  log "acquire: SEC insider + Form D quarters, TX TDLR, CO entities"; scripts/acquire_batch3.sh; scripts/acquire_batch4.sh
  log "acquire: state licensing (WA, OR, NY DMV, TX TABC/TREC, FL DBPR)"; scripts/acquire_batch5.sh
  log "acquire: PA DOS, DC registrations + beneficial owners"
  python3 -I scripts/fetch_socrata.py pa_dos_registered_businesses data.pa.gov xvd7-5r2c --page 250000
  B=https://maps2.dcgis.dc.gov/dcgis/rest/services/DCGIS_DATA/Business_Licensing_and_Grants_WebMercator/FeatureServer
  python3 -I scripts/fetch_arcgis.py dc_beneficial_owners $B/2 --fields NAME,BUSINESSNAME,MODELTYPE,LOCALE,INITIALFILENUMBER,STATUS,DCS_LAST_MOD_DTTM,OBJECTID
  python3 -I scripts/fetch_arcgis.py dc_corporate_registrations $B/0 --fields FILE_NUMBER,ENTITY_STATUS,LOCALE,MODELTYPE,BUSINESS_NAME,BUSNIESS_ADDRESS_LINE1,BUSINESS_CITY,BUSINESS_STATE,ZIPCODE,BUSINESS_COUNTRY,EFFECTIVE_DATE,LATESTREPORT_YEARFILED,OBJECTID
  log "acquire: IRS 990 e-file (streamed, zips removed after extraction)"; scripts/acquire_irs990.sh
  log "acquire: NAICS 2022 reference, CO charity persons, NYC Local Law 44 teams"
  for u in "2022NAICS/2-6%20digit_2022_Codes.xlsx" concordances/2022_to_2017_NAICS.xlsx 2022NAICS/2022_NAICS_Index_File.xlsx; do
    python3 -I scripts/fetch.py census_naics "https://www.census.gov/naics/$u"; done
  python3 -I scripts/fetch_socrata.py co_charity_persons data.colorado.gov mr4v-jz8u --page 250000 \
    --select entityid,entitytype,documentid,fein,name,title,businessname,firstname,middlename,lastname,principaladdress,principalcity,principalstate,principalzipcode,phone,subcontractor,inbusiness,persontype
  python3 -I scripts/fetch_socrata.py nyc_ll44_development_team data.cityofnewyork.us 6anw-twe4 --page 50000 \
    --select developmentteamdwid,projectid,type,entityname,firstname,lastname,entityindividualindicator,parententityname,individualrole,individualtitle,individualofficerequivalence,city,state,zip,tradetype,borough
  python3 -I scripts/fetch_cslb.py || log "CSLB blocked by its firewall: download the files manually (see sources.json ca_cslb_personnel)"
  log "acquire: SEC issuer profiles from bulk submissions"
  python3 -I scripts/fetch.py sec_submissions_bulk https://www.sec.gov/Archives/edgar/daily-index/bulkdata/submissions.zip
fi
log "process";  python3 scripts/process_nppes.py; python3 scripts/process_sec_form_d.py; python3 scripts/process_uk.py
python3 scripts/process_registries.py ny ct fmcsa or; python3 scripts/process_city_sources.py
python3 scripts/process_company_only.py; python3 scripts/process_overture.py
python3 scripts/process_sec_insider.py   # writes warehouse/stage/insider/issuer_ciks.txt
[ -f raw-data/sec_submissions_bulk/submissions.zip ] && python3 -I scripts/sec_profiles_from_bulk.py warehouse/stage/insider/issuer_ciks.txt && python3 scripts/process_sec_insider.py
python3 scripts/process_irs990.py; python3 scripts/process_state_sources.py tx co
python3 scripts/process_licensing.py; python3 scripts/process_pa_dos.py; python3 scripts/process_dc.py
python3 scripts/process_atlas_existing.py
python3 scripts/process_naics.py; python3 scripts/process_co_charity.py; python3 scripts/process_nyc_ll44.py
log "master";   python3 scripts/build_master.py
python3 -I scripts/evaluate_samples.py
log "export";   python3 scripts/export.py
log "niche exports"; python3 scripts/export_healthcare_niches.py; python3 scripts/export_nonprofit_niches.py
log "warehouse"; python3 scripts/build_warehouse.py
log "website emails (Common Crawl; resumable)"; python3 scripts/commoncrawl_emails.py all && python3 scripts/attach_web_emails.py
log "enrichment queue (adds new work only; never calls a provider)"; python3 scripts/enrichment_queue.py build
log "reports"; python3 scripts/make_reports.py
log "backup";   scripts/backup.sh
log "done"
