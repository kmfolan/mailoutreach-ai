#!/usr/bin/env python3
"""Paged, resumable ArcGIS FeatureServer layer download (attributes only, no geometry).

  python3 -I scripts/fetch_arcgis.py <source_id> <layer_url> [--fields a,b,c] [--page 2000]

Writes raw-data/<source_id>/pages/page_NNNNN.jsonl; verifies the total against returnCountOnly.
"""
import argparse, json, subprocess, time, urllib.parse, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from fetch import log, ROOT

ap = argparse.ArgumentParser(); ap.add_argument("source_id"); ap.add_argument("url")
ap.add_argument("--fields", default="*"); ap.add_argument("--page", type=int, default=2000)
a = ap.parse_args()
UA = "AtlasDataIntelligence/1.0 (open-data bulk research)"

def get(params):
    q = a.url.rstrip("/") + "/query?" + urllib.parse.urlencode(params)
    for i in range(6):
        r = subprocess.run(["curl", "-sS", "--fail", "-m", "300", "-A", UA, q], capture_output=True, text=True)
        if r.returncode == 0:
            try:
                d = json.loads(r.stdout)
                if "error" not in d: return d
            except Exception: pass
        time.sleep(5 * 2 ** i)
    raise SystemExit(f"failed {q}")

total = get({"where": "1=1", "returnCountOnly": "true", "f": "json"})["count"]
out = ROOT / "raw-data" / a.source_id / "pages"; out.mkdir(parents=True, exist_ok=True)
log({"source": a.source_id, "status": "start", "url": a.url, "expected_rows": total, "method": "arcgis_paged"})
n = 0
for i, off in enumerate(range(0, total, a.page)):
    f = out / f"page_{i:05d}.jsonl"
    if not f.exists():
        d = get({"where": "1=1", "outFields": a.fields, "returnGeometry": "false", "orderByFields": "OBJECTID",
                 "resultOffset": off, "resultRecordCount": a.page, "f": "json"})
        tmp = f.with_suffix(".part")
        tmp.write_text("".join(json.dumps(x["attributes"]) + "\n" for x in d["features"])); tmp.rename(f)
        time.sleep(0.3)
    n += sum(1 for _ in f.open())
status = "downloaded" if n == total else "count_mismatch"
log({"source": a.source_id, "status": status, "rows": n, "expected_rows": total})
print(a.source_id, status, n, total)
