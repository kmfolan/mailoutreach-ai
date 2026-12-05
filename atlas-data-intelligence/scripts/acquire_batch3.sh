#!/usr/bin/env bash
# Batch 3: SEC insider transactions (Forms 3/4/5) 2022Q1-2026Q3 + new Form D quarters. Resumable (fetch.py skips completed files).
cd "$(dirname "$0")/.."
F="python3 -I scripts/fetch.py"
for p in 2026q3:datastandardsinnovation 2026q2:datastandardsinnovation 2026q1:structureddata 2025q4:structureddata 2025q3:structureddata 2025q2:structureddata 2025q1:structureddata \
         2024q4:structureddata 2024q3:structureddata 2024q2:structureddata 2024q1:structureddata 2023q4:structureddata 2023q3:structureddata 2023q2:structureddata \
         2023q1:structureddata 2022q4:structureddata 2022q3:structureddata 2022q2:structureddata 2022q1:structureddata; do
  q=${p%%:*}; d=${p##*:}
  $F sec_insider_345 "https://www.sec.gov/files/$d/data/insider-transactions-data-sets/${q}_form345.zip"; sleep 1
done
