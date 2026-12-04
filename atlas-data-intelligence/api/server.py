#!/usr/bin/env python3
"""Atlas Data Intelligence REST API (stdlib only + duckdb).

Auth: header `Authorization: Bearer <key>` or `X-API-Key: <key>`.
Keys are configured in api/keys.json (gitignored) as SHA-256 hashes:
  {"keys": [{"name": "claude-code", "sha256": "<hex>", "scopes": ["read", "export"]}]}
Create one with:  python3 api/server.py --new-key <name> [--scopes read,export]
Binds to 127.0.0.1 by default; put Nginx/TLS in front before exposing it.
"""
import argparse, csv, hashlib, hmac, io, json, os, secrets, sys, time, urllib.parse
from collections import defaultdict, deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import atlas_query as q

KEYS_FILE = Path(os.environ.get("ATLAS_KEYS_FILE", Path(__file__).resolve().parent / "keys.json"))
AUDIT = q.ROOT / "logs" / "api_audit.jsonl"
RATE = int(os.environ.get("ATLAS_RATE_PER_MIN", "120"))
_hits = defaultdict(deque)


def load_keys():
    if not KEYS_FILE.exists():
        return []
    return json.loads(KEYS_FILE.read_text()).get("keys", [])


def new_key(name, scopes):
    key = "atlas_" + secrets.token_urlsafe(32)
    data = {"keys": load_keys()}
    data["keys"].append({"name": name, "sha256": hashlib.sha256(key.encode()).hexdigest(), "scopes": scopes,
                         "created": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())})
    KEYS_FILE.write_text(json.dumps(data, indent=2))
    os.chmod(KEYS_FILE, 0o600)
    return key


def authenticate(headers):
    raw = headers.get("X-API-Key") or ""
    auth = headers.get("Authorization") or ""
    if auth.lower().startswith("bearer "):
        raw = auth[7:].strip()
    if not raw:
        return None
    h = hashlib.sha256(raw.encode()).hexdigest()
    for k in load_keys():
        if hmac.compare_digest(h, k["sha256"]):
            return k
    return None


def audit(event):
    event["ts"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    with open(AUDIT, "a") as f:
        f.write(json.dumps(event) + "\n")


class Handler(BaseHTTPRequestHandler):
    server_version = "AtlasDataIntelligence/1.0"

    def log_message(self, *a):
        pass

    def _send(self, code, body, ctype="application/json"):
        data = body if isinstance(body, bytes) else json.dumps(body, default=str).encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def _auth(self, scope="read"):
        key = authenticate(self.headers)
        if not key:
            self._send(401, {"error": "missing or invalid API key"}); return None
        if scope not in key.get("scopes", []):
            self._send(403, {"error": f"key lacks scope '{scope}'"}); return None
        dq = _hits[key["name"]]
        now = time.time()
        while dq and dq[0] < now - 60:
            dq.popleft()
        if len(dq) >= RATE:
            self._send(429, {"error": "rate limit exceeded"}); return None
        dq.append(now)
        return key

    def do_GET(self):
        u = urllib.parse.urlparse(self.path)
        params = {k: v[-1] for k, v in urllib.parse.parse_qs(u.query).items()}
        parts = [p for p in u.path.split("/") if p]
        if u.path == "/health":
            return self._send(200, {"ok": True})
        if not parts or parts[0] != "v1":
            return self._send(404, {"error": "not found"})
        scope = "export" if parts[1:2] == ["export"] else "read"
        key = self._auth(scope)
        if not key:
            return
        try:
            r = self.route_get(parts[1:], params, key)
        except (ValueError, TypeError) as e:
            return self._send(400, {"error": str(e)})
        if r is None:
            return self._send(404, {"error": "not found"})
        if isinstance(r, tuple):
            return self._send(200, r[0], r[1])
        audit({"key": key["name"], "path": u.path, "params": params})
        return self._send(200, r)

    def route_get(self, p, params, key):
        if p == ["stats"]:
            return q.stats()
        if p == ["freshness"]:
            return q.freshness()
        if p == ["executives", "search"] or p == ["executives"]:
            return q.search_executives(**params)
        if p == ["executives", "missing"]:
            return q.missing_contact_info(params.pop("field", "business_email"), **params)
        if p == ["emails", "verified"]:
            return q.verified_emails(**params)
        if p == ["duplicates"]:
            return q.detect_duplicates(**params)
        if len(p) == 2 and p[0] == "executives":
            return q.get_executive(p[1])
        if len(p) == 3 and p[0] == "executives" and p[2] == "evidence":
            return q.source_evidence(contact_id=p[1])
        if p == ["companies", "search"] or p == ["companies"]:
            return q.search_companies(**params)
        if len(p) == 2 and p[0] == "companies":
            return q.get_company(p[1])
        if len(p) == 3 and p[0] == "companies" and p[2] == "executives":
            return q.executives_at_company(company_id=p[1], include_ambiguous=params.get("include_ambiguous") in ("1", "true"))
        if len(p) == 3 and p[0] == "companies" and p[2] == "evidence":
            return q.source_evidence(company_id=p[1])
        if p == ["export"]:
            cols, rows = q.export_rows(**params)
            buf = io.StringIO()
            w = csv.writer(buf); w.writerow(cols); w.writerows(rows)
            audit({"key": key["name"], "event": "export", "params": params, "rows": len(rows)})
            return (buf.getvalue().encode(), "text/csv; charset=utf-8")
        return None

    def do_POST(self):
        u = urllib.parse.urlparse(self.path)
        if u.path != "/v1/enrich":
            return self._send(404, {"error": "not found"})
        key = self._auth("read")
        if not key:
            return
        n = int(self.headers.get("Content-Length") or 0)
        if n > 1_000_000:
            return self._send(413, {"error": "payload too large"})
        try:
            body = json.loads(self.rfile.read(n) or b"{}")
        except json.JSONDecodeError:
            return self._send(400, {"error": "invalid JSON"})
        recs = body.get("records") if isinstance(body, dict) else body
        audit({"key": key["name"], "path": u.path, "records": len(recs or [])})
        return self._send(200, q.enrich(recs))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default=os.environ.get("ATLAS_HOST", "127.0.0.1"))
    ap.add_argument("--port", type=int, default=int(os.environ.get("ATLAS_PORT", "8765")))
    ap.add_argument("--new-key")
    ap.add_argument("--scopes", default="read")
    a = ap.parse_args()
    if a.new_key:
        print(new_key(a.new_key, [s.strip() for s in a.scopes.split(",")]))
        return
    if not load_keys():
        print("No API keys configured. Create one: python3 api/server.py --new-key <name> --scopes read,export", file=sys.stderr)
        sys.exit(1)
    print(f"Atlas API listening on http://{a.host}:{a.port}", flush=True)
    ThreadingHTTPServer((a.host, a.port), Handler).serve_forever()


if __name__ == "__main__":
    main()
