#!/usr/bin/env python3
"""Atlas Data Intelligence MCP server (stdio, JSON-RPC 2.0, no SDK dependency).

Modes
  local  (default): queries warehouse/atlas.duckdb directly (read-only). Requires ATLAS_MCP_TOKEN
                    to match the token configured by the operator (prevents accidental exposure
                    when the server binary is shared).
  remote: set ATLAS_API_URL (e.g. https://data.atlasstudios.internal) and ATLAS_API_KEY; every
          tool call is forwarded to the authenticated REST API.
"""
import json, os, sys, urllib.parse, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "api"))
API_URL = os.environ.get("ATLAS_API_URL")
API_KEY = os.environ.get("ATLAS_API_KEY")
PROTOCOL = "2025-06-18"

FILTER_PROPS = {
    "q": {"type": "string", "description": "Free text matched against person and company names"},
    "industry": {"type": "string", "description": "Industry name(s), comma-separated, e.g. 'Dental practices,HVAC'"},
    "subindustry": {"type": "string"}, "naics": {"type": "string", "description": "NAICS prefix, e.g. 3327"},
    "state": {"type": "string", "description": "US state code(s), comma-separated"}, "city": {"type": "string"},
    "zip": {"type": "string"}, "title": {"type": "string", "description": "Job title text, e.g. 'CFO' or 'Owner'"},
    "decision_maker_class": {"type": "string", "description": "owner, founder, c_suite (default all three) or ambiguous"},
    "company": {"type": "string"}, "domain": {"type": "string"},
    "min_employees": {"type": "integer"}, "max_employees": {"type": "integer"},
    "revenue": {"type": "string", "description": "Revenue range text, e.g. '$1,000,001 - $5,000,000'"},
    "min_confidence": {"type": "integer"}, "has_email": {"type": "boolean"}, "has_phone": {"type": "boolean"},
    "limit": {"type": "integer", "description": "max 500"}, "offset": {"type": "integer"},
}
def schema(props, required=()):
    return {"type": "object", "properties": props, "required": list(required)}

TOOLS = [
    ("search_executives", "Search qualifying decision-makers (owners, founders, C-suite) with filters for industry, geography, title, company size and revenue.",
     schema(FILTER_PROPS), "/v1/executives/search"),
    ("search_companies", "Search the master company database.",
     schema({k: FILTER_PROPS[k] for k in ("q", "industry", "naics", "state", "city", "zip", "domain", "min_employees", "max_employees", "revenue", "limit", "offset")}
            | {"has_executive": {"type": "boolean"}, "has_website": {"type": "boolean"}}), "/v1/companies/search"),
    ("search_by_industry", "List executives in an industry (optionally a state).", schema({k: FILTER_PROPS[k] for k in ("industry", "subindustry", "state", "limit", "offset")}, ["industry"]), "/v1/executives/search"),
    ("search_by_geography", "List executives by state/city/zip.", schema({k: FILTER_PROPS[k] for k in ("state", "city", "zip", "industry", "limit", "offset")}), "/v1/executives/search"),
    ("search_by_title", "List executives by job title or decision-maker class.", schema({k: FILTER_PROPS[k] for k in ("title", "decision_maker_class", "industry", "state", "limit")}), "/v1/executives/search"),
    ("search_by_company_size", "List executives at companies within an employee range.", schema({k: FILTER_PROPS[k] for k in ("min_employees", "max_employees", "industry", "state", "limit")}), "/v1/executives/search"),
    ("search_by_revenue", "List executives at companies reporting a revenue range (SEC Form D).", schema({k: FILTER_PROPS[k] for k in ("revenue", "industry", "state", "limit")}, ["revenue"]), "/v1/executives/search"),
    ("find_company_executives", "Find decision-makers at a specific company by id, name or web domain.",
     schema({"company_id": {"type": "string"}, "company_name": {"type": "string"}, "domain": {"type": "string"},
             "include_ambiguous": {"type": "boolean"}}), None),
    ("get_verified_emails", "Return executives whose business email passed SMTP verification.", schema({k: FILTER_PROPS[k] for k in ("industry", "state", "limit")}), "/v1/emails/verified"),
    ("find_missing_contact_info", "List executives missing a business email, phone or company domain.",
     schema({"field": {"type": "string", "enum": ["email", "phone", "domain", "industry"]}} | {k: FILTER_PROPS[k] for k in ("industry", "state", "limit")}), "/v1/executives/missing"),
    ("enrich_records", "Match your records (company_name/domain/state/zip/first_name/last_name/email) to Atlas companies and executives.",
     schema({"records": {"type": "array", "items": {"type": "object"}}}, ["records"]), "POST /v1/enrich"),
    ("get_source_evidence", "Return provenance (source records, URLs, dates, licenses) for a contact or company.",
     schema({"contact_id": {"type": "string"}, "company_id": {"type": "string"}}), None),
    ("detect_duplicates", "Show merged/duplicate person records by name, company or domain.",
     schema({"first_name": {"type": "string"}, "last_name": {"type": "string"}, "company_name": {"type": "string"}, "domain": {"type": "string"}}), "/v1/duplicates"),
    ("export_records", "Export matching executives as CSV text (requires export scope in remote mode; max 100k rows).", schema(FILTER_PROPS), "/v1/export"),
    ("database_statistics", "Counts of companies, decision-makers by class, industry, state, emails.", schema({}), "/v1/stats"),
    ("data_freshness", "Last download date, publication date and refresh cadence of every source.", schema({}), "/v1/freshness"),
]


def call_remote(path, args):
    method = "GET"
    if path.startswith("POST "):
        method, path = "POST", path[5:]
    url = API_URL.rstrip("/") + path
    data = None
    if method == "GET":
        if args:
            url += "?" + urllib.parse.urlencode({k: (str(v).lower() if isinstance(v, bool) else v) for k, v in args.items()})
    else:
        data = json.dumps(args).encode()
    req = urllib.request.Request(url, data=data, method=method, headers={"Authorization": f"Bearer {API_KEY}", "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=120) as r:
        body = r.read()
        return body.decode() if "csv" in r.headers.get("Content-Type", "") else json.loads(body)


def call_local(name, a):
    import atlas_query as q
    if name in ("search_executives", "search_by_industry", "search_by_geography", "search_by_title", "search_by_company_size", "search_by_revenue"):
        return q.search_executives(**a)
    if name == "search_companies":
        return q.search_companies(**a)
    if name == "find_company_executives":
        return q.executives_at_company(**a)
    if name == "get_verified_emails":
        return q.verified_emails(**a)
    if name == "find_missing_contact_info":
        return q.missing_contact_info(a.pop("field", "email"), **a)
    if name == "enrich_records":
        return q.enrich(a.get("records"))
    if name == "get_source_evidence":
        return q.source_evidence(**a)
    if name == "detect_duplicates":
        return q.detect_duplicates(**a)
    if name == "export_records":
        cols, rows = q.export_rows(**a)
        import csv, io
        buf = io.StringIO(); w = csv.writer(buf); w.writerow(cols); w.writerows(rows)
        return buf.getvalue()
    if name == "database_statistics":
        return q.stats()
    if name == "data_freshness":
        return q.freshness()
    raise ValueError(f"unknown tool {name}")


def handle(msg):
    mid, method, params = msg.get("id"), msg.get("method"), msg.get("params") or {}
    if method == "initialize":
        return {"protocolVersion": params.get("protocolVersion", PROTOCOL), "capabilities": {"tools": {"listChanged": False}},
                "serverInfo": {"name": "atlas-data-intelligence", "version": "1.0.0"},
                "instructions": "Search Atlas Studios' self-hosted B2B database of owners, founders and C-suite executives. "
                                "Results come from public registries (CMS NPPES, SEC Form D, NY DOS, FMCSA, CT SOTS, Chicago business licenses, "
                                "NYC HPD/SBS, Delaware trade names, UK Companies House) matched to Overture places, SBA PPP and GLEIF. "
                                "Person-level emails are almost never published by these sources; business_email is usually null. "
                                "Use get_source_evidence before relying on a record; respect each record's licensing_restrictions and never contact suppressed people."}
    if method == "tools/list":
        return {"tools": [{"name": n, "description": d, "inputSchema": s} for n, d, s, _ in TOOLS]}
    if method == "tools/call":
        name, args = params.get("name"), dict(params.get("arguments") or {})
        tool = next((t for t in TOOLS if t[0] == name), None)
        if not tool:
            return {"content": [{"type": "text", "text": f"Unknown tool: {name}"}], "isError": True}
        try:
            if API_URL:
                path = tool[3]
                if name == "find_company_executives":
                    path = f"/v1/companies/{args.pop('company_id')}/executives" if args.get("company_id") else "/v1/executives/search"
                    if "company_name" in args: args["company"] = args.pop("company_name")
                    if args.get("include_ambiguous"): args["class"] = "owner,founder,c_suite,ambiguous"
                elif name == "get_source_evidence":
                    path = f"/v1/executives/{args['contact_id']}/evidence" if args.get("contact_id") else f"/v1/companies/{args['company_id']}/evidence"
                    args = {}
                res = call_remote(path, args)
            else:
                res = call_local(name, args)
            text = res if isinstance(res, str) else json.dumps(res, default=str, indent=1)
            return {"content": [{"type": "text", "text": text}], "isError": False}
        except Exception as e:  # report tool errors to the model, not as protocol errors
            return {"content": [{"type": "text", "text": f"Error: {e}"}], "isError": True}
    if method in ("ping",):
        return {}
    if mid is None:
        return None  # notification
    raise KeyError(method)


def main():
    if not API_URL:
        tok_file = ROOT / "mcp" / ".local_token"
        expected = os.environ.get("ATLAS_MCP_TOKEN_EXPECTED") or (tok_file.read_text().strip() if tok_file.exists() else None)
        if expected and os.environ.get("ATLAS_MCP_TOKEN") != expected:
            sys.stderr.write("ATLAS_MCP_TOKEN missing or wrong; refusing local access\n"); sys.exit(1)
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except json.JSONDecodeError:
            continue
        try:
            res = handle(msg)
            if res is None or msg.get("id") is None:
                continue
            out = {"jsonrpc": "2.0", "id": msg["id"], "result": res}
        except KeyError as e:
            out = {"jsonrpc": "2.0", "id": msg.get("id"), "error": {"code": -32601, "message": f"Method not found: {e}"}}
        except Exception as e:
            out = {"jsonrpc": "2.0", "id": msg.get("id"), "error": {"code": -32603, "message": str(e)}}
        sys.stdout.write(json.dumps(out, default=str) + "\n"); sys.stdout.flush()


if __name__ == "__main__":
    main()
