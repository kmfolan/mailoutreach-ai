#!/usr/bin/env python3
"""Verify business emails with a self-hosted Reacher instance (https://github.com/reacherhq/check-if-email-exists).

  REACHER_URL=http://<host>:8080  [REACHER_SECRET=...]  python3 scripts/verify_emails.py [--limit 1000] [--rps 2]

Reads executives that have a business_email whose status is 'not_checked' (or older than --recheck-days),
calls POST {REACHER_URL}/v0/check_email, and writes results to
  verified-contacts/email_verification_results.parquet  (append-only history)
which build_master.py / build_warehouse.py merge back by email.

Status mapping (deliverability only - NOT proof of current employment):
  is_reachable=safe                       -> verified   (mailbox exists, not catch-all)
  is_reachable=risky & is_catch_all       -> catch-all
  is_reachable=risky (role/disposable/full)-> risky
  is_reachable=invalid                    -> invalid
  is_reachable=unknown / errors           -> unknown
  not sent to Reacher                     -> not_checked
'deliverable' is reserved for a positive result from a second verifier/provider confirming 'safe'.
Addresses constructed from naming patterns are never written to business_email by this pipeline,
so they cannot be marked verified here. Run Reacher from a host with outbound port 25 open.
"""
import argparse, json, os, time, urllib.request
from pipeline_common import *

ap = argparse.ArgumentParser()
ap.add_argument("--limit", type=int, default=1000)
ap.add_argument("--rps", type=float, default=2.0)
ap.add_argument("--recheck-days", type=int, default=90)
a = ap.parse_args()

url = os.environ.get("REACHER_URL")
if not url:
    raise SystemExit("REACHER_URL not set - no Reacher instance configured. Nothing verified.")
secret = os.environ.get("REACHER_SECRET")
con = connect()
res_path = ROOT / "verified-contacts/email_verification_results.parquet"
prev = f"SELECT email, max(checked_at) last FROM read_parquet('{res_path}') GROUP BY 1" if res_path.exists() else "SELECT NULL::VARCHAR email, NULL::TIMESTAMP last WHERE false"
emails = [r[0] for r in con.execute(f"""
  SELECT DISTINCT lower(e.business_email) FROM read_parquet('{ROOT}/processed-data/master_executives.parquet') e
  LEFT JOIN ({prev}) p ON p.email = lower(e.business_email)
  WHERE e.business_email IS NOT NULL AND (p.last IS NULL OR p.last < now() - INTERVAL {a.recheck_days} DAY)
  LIMIT {a.limit}""").fetchall()]
print(f"{len(emails)} emails to check", flush=True)

def classify(r):
    reach = r.get("is_reachable")
    if reach == "safe":
        return "verified"
    if reach == "invalid":
        return "invalid"
    if reach == "risky":
        return "catch-all" if (r.get("smtp") or {}).get("is_catch_all") else "risky"
    return "unknown"

out = []
for e in emails:
    req = urllib.request.Request(url.rstrip("/") + "/v0/check_email", data=json.dumps({"to_email": e}).encode(),
                                 headers={"Content-Type": "application/json", **({"x-reacher-secret": secret} if secret else {})})
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            r = json.loads(resp.read())
        status, raw = classify(r), r.get("is_reachable")
    except Exception as ex:
        status, raw = "unknown", f"error: {ex}"[:200]
    out.append({"email": e, "status": status, "reacher_is_reachable": raw, "checked_at": dt.datetime.now(dt.timezone.utc).replace(tzinfo=None)})
    time.sleep(1.0 / a.rps)

if out:
    import pyarrow as pa, pyarrow.parquet as pq
    t = pa.Table.from_pylist(out)
    if res_path.exists():
        t = pa.concat_tables([pq.read_table(res_path), t])
    pq.write_table(t, res_path)
print(json.dumps({s: sum(1 for o in out if o["status"] == s) for s in {o["status"] for o in out}}))
