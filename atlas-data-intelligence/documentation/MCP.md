# MCP server

`mcp/atlas_mcp.py` is a stdio MCP server (JSON-RPC 2.0, protocol `2025-06-18`). It has no dependencies beyond
Python and `duckdb`.

## Tools

| Tool | Purpose |
|---|---|
| `search_executives` | Owners, founders and C-suite, with every filter in API.md |
| `search_companies` | Master company database (`has_executive`, `has_website`) |
| `search_by_industry` | Executives in an industry (and optionally a state) |
| `search_by_geography` | Executives by state, city or ZIP |
| `search_by_title` | Executives by title text or decision-maker class |
| `search_by_company_size` | Executives at companies within an employee range |
| `search_by_revenue` | Executives at companies reporting a revenue range (SEC Form D) |
| `find_company_executives` | People at a company, by id, name or web domain (`include_ambiguous`) |
| `get_verified_emails` | Executives with `verified`/`deliverable` email |
| `find_missing_contact_info` | Executives missing email, phone, domain or industry |
| `enrich_records` | Match a list of your records to Atlas companies and people |
| `get_source_evidence` | Provenance for a contact or company |
| `detect_duplicates` | Merged duplicate person records |
| `export_records` | CSV text of matching executives (max 100,000 rows) |
| `database_statistics` | Headline counts |
| `data_freshness` | Per-source download and publication dates |

## Modes

**Local** (same host as the warehouse) — reads `warehouse/atlas.duckdb` read-only.
To require a token, write one to `mcp/.local_token` (mode 600, gitignored):

```bash
python3 -c "import secrets;print(secrets.token_urlsafe(32))" > mcp/.local_token && chmod 600 mcp/.local_token
```

Clients then pass it as `ATLAS_MCP_TOKEN`. Without `mcp/.local_token`, local mode does not check a token. That is
acceptable only on a single-user host.

**Remote** — set `ATLAS_API_URL` and `ATLAS_API_KEY`. Every tool call is forwarded to the authenticated REST API, so
the client machine needs no data.

## Connect Claude Code

```bash
# local
claude mcp add atlas-data -e ATLAS_MCP_TOKEN=$(cat /opt/atlas-data-intelligence/mcp/.local_token) \
  -- python3 /opt/atlas-data-intelligence/mcp/atlas_mcp.py
# remote (API behind TLS)
claude mcp add atlas-data -e ATLAS_API_URL=https://atlas-data.example.internal -e ATLAS_API_KEY=atlas_xxx \
  -- python3 /path/to/atlas_mcp.py
```

Or commit a project `.mcp.json` that has **no** secrets in it (the key comes from the environment):

```json
{"mcpServers": {"atlas-data": {"command": "python3", "args": ["/opt/atlas-data-intelligence/mcp/atlas_mcp.py"],
  "env": {"ATLAS_API_URL": "https://atlas-data.example.internal", "ATLAS_API_KEY": "${ATLAS_API_KEY}"}}}}
```

## Claude Desktop

Add the same `command`/`args`/`env` block under `mcpServers` in `claude_desktop_config.json`.

## Grok bot, Activepieces, Floqer and other agents

Clients without MCP support should call the REST API directly with their own API key (one key per integration, so
each can be revoked separately). For example, an Activepieces HTTP step can send `GET /v1/executives/search?...` with
the header `Authorization: Bearer {{secret}}`.

## Smoke test

```bash
printf '%s\n' '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-06-18"}}' \
  '{"jsonrpc":"2.0","id":2,"method":"tools/list"}' \
  '{"jsonrpc":"2.0","id":3,"method":"tools/call","params":{"name":"database_statistics","arguments":{}}}' \
  | ATLAS_MCP_TOKEN=$(cat mcp/.local_token) python3 mcp/atlas_mcp.py
```
