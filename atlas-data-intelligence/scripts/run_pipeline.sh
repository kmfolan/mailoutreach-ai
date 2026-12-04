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
fi
log "process";  python3 scripts/process_nppes.py; python3 scripts/process_sec_form_d.py; python3 scripts/process_uk.py
python3 scripts/process_registries.py ny ct fmcsa or; python3 scripts/process_city_sources.py
python3 scripts/process_company_only.py; python3 scripts/process_overture.py
log "master";   python3 scripts/build_master.py
log "export";   python3 scripts/export.py
log "warehouse"; python3 scripts/build_warehouse.py
log "reports"; python3 scripts/make_reports.py
log "backup";   scripts/backup.sh
log "done"
