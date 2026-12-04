#!/usr/bin/env python3
"""Paginated, resumable, count-verified Socrata (SODA) dataset download.

Usage: python3 scripts/fetch_socrata.py <source_id> <domain> <dataset_id> [--where SOQL] [--select COLS] [--page 200000]

Writes raw-data/<source_id>/pages/page_00000.csv ... (one file per page, each with
header) so an interrupted run resumes at the first missing page. After all
pages are present, the total row count is compared to the server count and the
result is recorded in source-manifests/<source_id>.json and the acquisition log.
"""
import argparse, csv, hashlib, io, json, subprocess, sys, time, urllib.parse
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from fetch import log, now, ROOT

UA = "AtlasDataIntelligence/1.0 (open-data bulk research)"


def get(url, out=None, tries=6):
    for i in range(tries):
        args = ["curl", "-sS", "--fail", "-m", "900", "-A", UA, url]
        if out:
            args[1:1] = ["-o", str(out)]
        r = subprocess.run(args, capture_output=True, text=not out)
        if r.returncode == 0:
            return r.stdout if not out else True
        time.sleep(min(120, 5 * 2 ** i))
    raise RuntimeError(f"failed: {url} :: {r.stderr[-300:] if r.stderr else ''}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("source_id"); ap.add_argument("domain"); ap.add_argument("dataset")
    ap.add_argument("--where"); ap.add_argument("--page", type=int, default=200000)
    ap.add_argument("--select", help="comma-separated columns to download (e.g. to leave out personal address columns)")
    a = ap.parse_args()
    base = f"https://{a.domain}/resource/{a.dataset}"
    q = {"$select": "count(*)"}
    if a.where:
        q["$where"] = a.where
    total = int(json.loads(get(base + ".json?" + urllib.parse.urlencode(q)))[0]["count"])
    log({"source": a.source_id, "status": "start", "url": base, "expected_rows": total, "method": "soda_paged"})
    pages = ROOT / "raw-data" / a.source_id / "pages"
    pages.mkdir(parents=True, exist_ok=True)
    n_pages = (total + a.page - 1) // a.page
    got = 0
    for p in range(n_pages):
        f = pages / f"page_{p:05d}.csv"
        if not f.exists():
            qp = {"$limit": a.page, "$offset": p * a.page, "$order": ":id"}
            if a.where:
                qp["$where"] = a.where
            if a.select:
                qp["$select"] = a.select
            tmp = f.with_suffix(".part")
            get(base + ".csv?" + urllib.parse.urlencode(qp), out=tmp)
            tmp.rename(f)
        with open(f, newline="", encoding="utf-8", errors="replace") as fh:
            rows = sum(1 for _ in csv.reader(fh)) - 1
        got += rows
        print(f"{a.source_id} page {p+1}/{n_pages} rows={rows} cum={got}", flush=True)
    ok = got == total
    files = sorted(pages.glob("page_*.csv"))
    h = hashlib.sha256()
    for f in files:
        h.update(f.read_bytes())
    size = sum(f.stat().st_size for f in files)
    manifest = {"source": a.source_id, "url": base, "method": "SODA paged CSV ordered by :id", "where": a.where, "select": a.select,
                "expected_rows": total, "downloaded_rows": got, "complete": ok, "files": len(files), "bytes": size,
                "sha256_concat": h.hexdigest(), "downloaded_at": now()}
    (ROOT / "source-manifests" / f"{a.source_id}.json").write_text(json.dumps(manifest, indent=2))
    log({"source": a.source_id, "status": "downloaded" if ok else "incomplete", "rows": got, "expected_rows": total, "bytes": size})
    sys.exit(0 if ok else 2)


if __name__ == "__main__":
    main()
