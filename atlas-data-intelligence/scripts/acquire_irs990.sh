#!/usr/bin/env bash
# IRS Form 990 e-file XML (TEOS) 2025-2026 releases + EO Business Master File.
# Each zip is downloaded (sha256 logged by fetch.py), streamed through extract_irs990.py, then deleted to save
# disk unless IRS_KEEP_ZIPS=1. Resumable: zips whose parts/*.parquet exists are skipped.
cd "$(dirname "$0")/.."
for r in 1 2 3 4; do python3 -I scripts/fetch.py irs_eo_bmf "https://www.irs.gov/pub/irs-soi/eo$r.csv"; done
while read -r u; do
  stem=$(basename "$u" .zip)
  [ -f "processed-data/irs_990/parts/$stem.parquet" ] && { echo "skip $stem"; continue; }
  python3 -I scripts/fetch.py irs_990_xml "$u" || continue
  python3 scripts/extract_irs990.py "raw-data/irs_990_xml/$stem.zip" && \
    { [ "${IRS_KEEP_ZIPS:-0}" = 1 ] || { rm -f "raw-data/irs_990_xml/$stem.zip";
      echo "{\"source\": \"irs_990_xml\", \"status\": \"extracted_and_removed\", \"file\": \"raw-data/irs_990_xml/$stem.zip\", \"ts\": \"$(date -u +%FT%T+00:00)\"}" >> logs/acquisition_log.jsonl; }; }
done < scripts/irs990_urls.txt
