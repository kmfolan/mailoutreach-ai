#!/usr/bin/env python3
"""Fetch SIC code, state of incorporation and BUSINESS address for SEC issuers (EDGAR company Atom feed).

  python3 -I scripts/fetch_sec_issuer_profiles.py <cik-list-file>
Writes raw-data/sec_issuer_profiles/profiles.jsonl (append, resumable). Rate: <= 4 requests/s with a declared
User-Agent, per the SEC fair-access policy. Only the business address is kept (mailing addresses are dropped).
"""
import json, os, re, sys, time, urllib.request
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "raw-data/sec_issuer_profiles/profiles.jsonl"; OUT.parent.mkdir(parents=True, exist_ok=True)
UA = os.environ.get("SEC_USER_AGENT", "AtlasDataIntelligence/1.0 data-ops@example.org")
done = {json.loads(l)["cik"] for l in open(OUT)} if OUT.exists() else set()
ciks = [c.strip().lstrip("0") for c in open(sys.argv[1]) if c.strip()]
def tag(x, t):
    m = re.search(rf"<{t}>(.*?)</{t}>", x, re.S); return m.group(1).strip() if m else None
import subprocess, threading
from concurrent.futures import ThreadPoolExecutor
lock = threading.Lock(); gate = threading.Lock(); last = [0.0]


def get(cik):
    url = f"https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK={cik}&type=10-K&dateb=&owner=include&count=10&output=atom"
    rec = {"cik": cik, "url": url, "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "status": "error"}
    for attempt in range(4):
        with gate:  # global spacing: <= 4 requests/second across all workers
            wait = 0.27 - (time.time() - last[0])
            if wait > 0: time.sleep(wait)
            last[0] = time.time()
        r = subprocess.run(["curl", "-sS", "--fail", "-m", "20", "-A", UA, url], capture_output=True)
        if r.returncode == 0:
            x = r.stdout.decode("utf8", "replace")
            ci = tag(x, "company-info") or ""
            biz = re.search(r'<address type="business">(.*?)</address>', ci, re.S)
            b = biz.group(1) if biz else ""
            rec.update({"name": tag(ci, "conformed-name"), "sic": tag(ci, "assigned-sic"), "sic_desc": tag(ci, "assigned-sic-desc"),
                        "state_of_incorporation": tag(ci, "state-of-incorporation"), "street1": tag(b, "street1"),
                        "street2": tag(b, "street2"), "city": tag(b, "city"), "state": tag(b, "state"), "zip": tag(b, "zip"),
                        "phone": tag(b, "phone"), "status": "ok"})
            rec.pop("error", None)
            break
        rec["error"] = r.stderr.decode()[-200:]; time.sleep(3 * (attempt + 1))
    return rec


todo = [c for c in ciks if c not in done]
with open(OUT, "a") as f, ThreadPoolExecutor(3) as ex:
    for i, rec in enumerate(ex.map(get, todo)):
        with lock:
            f.write(json.dumps(rec) + "\n"); f.flush()
        if i % 500 == 0: print(i, len(todo), rec.get("status"), flush=True)
