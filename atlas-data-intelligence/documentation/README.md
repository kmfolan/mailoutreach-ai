# Atlas Data Intelligence — B2B owner & executive database

A self-hosted database of US (and some international) companies and their **owners, founders and C-suite
executives**. It is built only from free public datasets whose terms allow commercial reuse. Nothing was purchased.

| Document | Contents |
|---|---|
| `README.md` (this file) | Architecture, directory layout, how to run, operations |
| `SCHEMA.md` | Every table and field, decision-maker classes, verification statuses |
| `API.md` | REST API: auth, endpoints, examples |
| `MCP.md` | MCP server: tools, connecting Claude Code / Claude Desktop / Grok |
| `DATA_QUALITY_REPORT.md` | Counts, coverage, conflicts, known gaps (generated after each build) |
| `LICENSING_REPORT.md` | Per-source license, usage limits and outreach compliance |
| `EXECUTION_REPORT.md` | What was acquired and processed in this run, what was unavailable and why |
| `source_inventory.csv` | Permanent source registry: one row per source with status, URLs, industry, geography, format, bytes, rows, companies, qualifying executives, business emails, last updated, licence, refresh, cost, blockers |
| `COMMERCIAL_SAMPLES_EVALUATION.md` | Free vendor samples: fields, overlap with the master, licence and price (samples are not imported) |

## Architecture decision

| Option | Verdict |
|---|---|
| **DuckDB + Parquet (chosen)** | Columnar, single file, no server, no cost. Scans 10M+ rows in well under a second on a small VPS. Streams files larger than RAM, and reads and writes Parquet natively. Raw files stay separate from processed ones. Backup means copying files. |
| PostgreSQL | Better for many concurrent writers and row-level updates. Here the workload is read-heavy analytics with batch rebuilds, and a 50M-row Postgres needs tuning and indexes. Can be added later: `COPY` the Parquet masters in. The production Supabase `atlas-crm` project was **not** touched. |
| ClickHouse | Excellent at this scale, but it is a server to operate and secure. It's overkill at the current size (tens of millions of rows). |

Layers:

```
raw-data/<source>/            immutable downloads (+ source-manifests/<source>.json with sha256, url, size, date)
processed-data/<source>/      standardized Parquet per source (companies.parquet, contacts.parquet)
processed-data/master_*.parquet  matched + deduplicated golden records (build_master.py)
warehouse/atlas.duckdb        query store for the API and MCP server (build_warehouse.py, atomic rebuild)
industry-exports/ state-exports/ verified-contacts/ unverified-contacts/ ambiguous-roles/
international-data/ company-only-data/ duplicate-reports/   deliverable CSV/Parquet files (export.py)
api/   REST API (stdlib + duckdb)        mcp/   MCP stdio server
scripts/  acquisition, processing, build, export, verification, backup, schedule
logs/  acquisition_log.jsonl, processing_log.jsonl, master_build_stats.json, warehouse_stats.json, api_audit.jsonl
```

## Pipeline

```
discover_sources.py      Socrata catalog scan -> source-manifests/discovered_candidates.csv
fetch.py / fetch_socrata.py   resumable downloads; Socrata via paged SODA with server-side row-count verification
process_*.py             per-source normalization -> standardized schema
  atlas_normalize.classify_title()   title -> normalized title + class (owner/founder/c_suite/ambiguous/nonqualifying)
build_master.py          company matching, golden records, contact dedupe, conflicts, suppression
export.py                industry/state CSVs, verified/unverified/missing-email, ambiguous roles, international
build_warehouse.py       warehouse/atlas.duckdb + source_inventory + meta_stats
verify_emails.py         optional Reacher SMTP verification (needs a Reacher host with outbound port 25)
run_pipeline.sh          everything above, in order; backup.sh snapshots the warehouse
schedule.example.cron    refresh schedule, NOT installed
```

Run on a fresh host (Python ≥3.10, `pip install duckdb pyarrow`, ~75 GB free disk, 16 GB RAM recommended):

```bash
scripts/run_pipeline.sh                  # full acquisition + build (several hours, ~15 GB raw)
SKIP_ACQUIRE=1 scripts/run_pipeline.sh   # rebuild from data already on disk
python3 api/server.py --new-key claude-code --scopes read,export   # prints the key once
python3 api/server.py                    # http://127.0.0.1:8765
```

## Rules enforced in code

* **Never fabricated.** Unknown fields are NULL. No email is ever constructed from a naming pattern.
  `business_email` holds only an address published by the source for that person.
  `company_email` holds a published company inbox. Free-mail domains (gmail, yahoo, …) are excluded.
* **Private data excluded.** These are dropped: residential and home addresses (NY CEO address, CT residence address,
  UK PSC address, sole-proprietor street addresses, Chicago home-occupation premises), cell phones (FMCSA),
  dates of birth and nationality (UK PSC), and individual building owners (NYC HPD).
* **Roles are not assumed.** Registered agents, incorporators, organizers, authorized representatives, secretaries,
  treasurers, VPs, directors and managers are excluded. Licensed professionals (NPPES individuals who are not sole
  proprietors), bare "Member", "Shareholder", "Partner" and "Officer" designations, and certification contacts go to
  `ambiguous-roles/` with an `ambiguity_reason`. They never go to the executive lists.
* **Legal holds.** A source whose commercial use is legally uncertain is processed but tagged
  `suppression_status = 'hold_legal_review'` (currently Washington L&I, pending review of RCW 42.56.070(8)). A merged
  person record inherits the hold if any of its source records is held (`HOLD_SOURCES` in `build_master.py`).
  Held records stay in the warehouse but are excluded from every export.
* **Suppression.** `verified-contacts/suppression_list.csv` (type `email`/`domain`/`contact_id`) is applied at every
  build. Suppressed records are never returned by the API, MCP server or exports.
* **No automatic outreach.** Nothing in this system sends email or contacts anyone.
* **Licensing.** Every record carries `licensing_restrictions`, `source_id`, `source_url`, `source_publication_date` and
  `date_acquired`. Disabled sources in `scripts/sources.json` record why they were not used.

## Security

* The API binds to `127.0.0.1`. Put Nginx with TLS and an IP allowlist in front before exposing it.
* API keys are stored only as SHA-256 hashes in `api/keys.json` (mode 600, gitignored), with `read`/`export` scopes.
  Each key is limited to 120 requests per minute. Every request and export is written to `logs/api_audit.jsonl`.
* All SQL is parameterized. The DuckDB file is opened read-only by the API and MCP server.
* The MCP server in local mode requires `ATLAS_MCP_TOKEN` to match `mcp/.local_token` when that file exists.
  In remote mode it uses an API key.
* Data directories are gitignored. Only code, docs and source manifests are committed.

## Backups

`scripts/backup.sh` copies `warehouse/atlas.duckdb`, the master Parquet files, the suppression list, verification
results and API key hashes to `backups/<timestamp>/` with SHA-256 sums, and keeps the last 3 snapshots. Set
`BACKUP_RSYNC_TARGET=user@host:/path` for an off-host copy. Raw data is not backed up because it can be downloaded again.
