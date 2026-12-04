#!/usr/bin/env bash
# Snapshot the query store + masters (not raw data, which can be re-downloaded). Keeps the last $KEEP snapshots.
# Off-host copy: set BACKUP_RSYNC_TARGET=user@host:/path (no cloud service is configured or paid for).
set -euo pipefail
cd "$(dirname "$0")/.."
KEEP=${KEEP:-3}; TS=$(date -u +%Y%m%dT%H%M%SZ); D=backups/$TS; mkdir -p "$D"
cp warehouse/atlas.duckdb "$D/" 2>/dev/null || true
cp processed-data/master_*.parquet "$D/" 2>/dev/null || true
cp verified-contacts/suppression_list.csv verified-contacts/email_verification_results.parquet "$D/" 2>/dev/null || true
cp api/keys.json "$D/" 2>/dev/null && chmod 600 "$D/keys.json" || true
(cd "$D" && sha256sum * > SHA256SUMS)
ls -1d backups/*/ | sort | head -n -"$KEEP" | xargs -r rm -rf
[ -n "${BACKUP_RSYNC_TARGET:-}" ] && rsync -a "$D" "$BACKUP_RSYNC_TARGET/" || true
echo "backup: $D"
