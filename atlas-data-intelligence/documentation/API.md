# REST API

`api/server.py` is a stdlib HTTP server over `warehouse/atlas.duckdb`, opened read-only. Defaults: `127.0.0.1:8765`
(set with `ATLAS_HOST`, `ATLAS_PORT`). Responses are JSON unless stated otherwise.

## Authentication

```bash
python3 api/server.py --new-key claude-code --scopes read          # prints atlas_... once; store it in a secret manager
python3 api/server.py --new-key ops-export  --scopes read,export
python3 api/server.py                                              # refuses to start if no key exists
```

Send the key as `Authorization: Bearer atlas_...` or `X-API-Key: atlas_...`. Only the SHA-256 hash is stored
(`api/keys.json`). Scopes: `read` covers every endpoint except `/v1/export`, which needs `export`. Each key is limited to
`ATLAS_RATE_PER_MIN` requests per minute (default 120, HTTP 429 when exceeded). Every call is appended to
`logs/api_audit.jsonl`. To revoke a key, delete its entry from `keys.json`; no restart is needed.

Exposing the API publicly: keep it on 127.0.0.1 and front it with Nginx (TLS, `allow <office-ip>; deny all;`).

## Endpoints

| Method | Path | Description |
|---|---|---|
| GET | `/health` | Liveness (no auth) |
| GET | `/v1/stats` | Headline statistics (counts by class, industry, state, source, email coverage) |
| GET | `/v1/freshness` | Per-source last download, publication date, refresh cadence, days since download |
| GET | `/v1/executives/search` | Search decision-makers (filters below) |
| GET | `/v1/executives/{contact_id}` | One person record |
| GET | `/v1/executives/{contact_id}/evidence` | Every source record merged into the person, with URLs, dates and license |
| GET | `/v1/executives/missing?field=business_email\|business_telephone\|company_domain\|industry` | Executives missing a field |
| GET | `/v1/emails/verified` | Executives whose email status is `verified` or `deliverable` |
| GET | `/v1/duplicates?first_name=&last_name=&company_name=&domain=` | Records merged during deduplication |
| GET | `/v1/companies/search` | Search companies (`has_executive`, `has_website` and the company filters below) |
| GET | `/v1/companies/{company_id}` | One company |
| GET | `/v1/companies/{company_id}/executives?include_ambiguous=true` | People at a company |
| GET | `/v1/companies/{company_id}/evidence` | Company provenance |
| GET | `/v1/export` | CSV download of matching executives (scope `export`, max 100,000 rows) |
| POST | `/v1/enrich` | Match your records to Atlas: `{"records":[{"company_name","domain","state","zip","first_name","last_name","email"}]}` (max 1 MB) |

### Filters (`/v1/executives/search`, `/v1/export`)

`q` (person or company name), `name`, `company`, `company_id`, `domain`, `title`,
`decision_maker_class` (`owner,founder,c_suite`, default all three; `ambiguous` must be requested explicitly),
`industry` (comma-separated, case-insensitive), `subindustry`, `naics` (prefix), `state` (comma-separated),
`city`, `zip` (prefix), `country`, `min_employees`, `max_employees`, `revenue` (text match on the Form D range),
`min_confidence`, `has_email`, `has_phone`, `has_domain`, `source` (a source_id), `limit` (max 500), `offset`.
Suppressed people are never returned.

## Examples

```bash
K=atlas_xxx; A=http://127.0.0.1:8765
curl -s -H "Authorization: Bearer $K" "$A/v1/stats" | jq .decision_makers_total
curl -s -H "Authorization: Bearer $K" "$A/v1/executives/search?industry=Dental%20practices&state=TX&limit=5"
curl -s -H "Authorization: Bearer $K" "$A/v1/executives/search?title=CFO&min_employees=50&state=NY,NJ"
curl -s -H "Authorization: Bearer $K" "$A/v1/executives/search?naics=2382&city=Chicago&has_phone=true"
curl -s -H "Authorization: Bearer $K" "$A/v1/companies/search?domain=example.com"
curl -s -H "Authorization: Bearer $K" "$A/v1/executives/<contact_id>/evidence"
curl -s -H "Authorization: Bearer $K" -o hvac_tx.csv "$A/v1/export?industry=HVAC&state=TX"
curl -s -H "Authorization: Bearer $K" -H 'Content-Type: application/json' \
     -d '{"records":[{"company_name":"Acme Dental","state":"TX","zip":"78701"}]}' "$A/v1/enrich"
```

Example result row (abridged):

```json
{"contact_id":"3f1c…","full_name":"Jane Doe","normalized_job_title":"Chief Executive Officer",
 "decision_maker_class":"c_suite","company_name":"Doe Dental PLLC","company_domain":"doedental.com",
 "business_email":null,"company_email":null,"business_telephone":"5125550100","industry":"Dental practices",
 "hq_city":"Austin","hq_state":"TX","source_ids":["nppes_full","overture_places"],
 "employment_verification_status":"source_attested:2024-05-14",
 "email_verification_status":"not_checked","confidence_score":85}
```

Errors: `400` bad parameter · `401` missing or invalid key · `403` key lacks the scope · `404` not found ·
`413` payload too large · `429` rate limit exceeded.
