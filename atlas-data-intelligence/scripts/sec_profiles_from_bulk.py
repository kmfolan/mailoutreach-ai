#!/usr/bin/env python3
"""Fill raw-data/sec_issuer_profiles/profiles.jsonl from the SEC bulk submissions.zip (one download instead of
one EDGAR request per issuer). Keeps only the issuer's BUSINESS address, phone, SIC and state of incorporation.

  python3 -I scripts/sec_profiles_from_bulk.py warehouse/stage/insider/issuer_ciks.txt
"""
import json, sys, zipfile, datetime as dt
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "raw-data/sec_issuer_profiles/profiles.jsonl"
ZIP = ROOT / "raw-data/sec_submissions_bulk/submissions.zip"
done = set()
if OUT.exists():
    for l in OUT.open():
        try: done.add(json.loads(l)["cik"].lstrip("0"))
        except Exception: pass
ciks = [c.strip().lstrip("0") for c in open(sys.argv[1]) if c.strip()]
ts = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
n = miss = 0
with zipfile.ZipFile(ZIP) as z, OUT.open("a") as f:
    names = set(z.namelist())
    for c in ciks:
        if c in done: continue
        m = f"CIK{c.zfill(10)}.json"
        if m not in names:
            f.write(json.dumps({"cik": c, "status": "not_in_bulk", "ts": ts}) + "\n"); miss += 1; continue
        d = json.loads(z.read(m))
        b = (d.get("addresses") or {}).get("business") or {}
        f.write(json.dumps({"cik": c, "url": "https://www.sec.gov/Archives/edgar/daily-index/bulkdata/submissions.zip#" + m, "ts": ts,
            "name": d.get("name"), "sic": d.get("sic") or None, "sic_desc": d.get("sicDescription") or None,
            "state_of_incorporation": d.get("stateOfIncorporation") or None, "street1": b.get("street1"), "street2": b.get("street2"),
            "city": b.get("city"), "state": b.get("stateOrCountry"), "zip": b.get("zipCode"), "phone": d.get("phone") or None,
            "website": d.get("website") or None, "status": "ok"}) + "\n"); n += 1
print(f"profiles added {n}, not in bulk {miss}, already had {len(done)}")
