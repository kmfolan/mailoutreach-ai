#!/usr/bin/env python3
"""Resumable, logged downloader for Atlas Data Intelligence.

Usage:
  python3 -I scripts/fetch.py <source_id> <url> [--name FILE] [--ua UA]

- Downloads into raw-data/<source_id>/ using curl with resume (-C -) and retries.
- Validates: HTTP success, non-empty file, zip integrity (for .zip).
- Records sha256, size, timestamps in source-manifests/<source_id>.json and
  appends an event to logs/acquisition_log.jsonl.
- Never bypasses auth/CAPTCHA: a 401/403/429 is logged as 'unavailable'.
"""
import argparse, datetime as dt, hashlib, json, os, subprocess, sys, zipfile, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_UA = os.environ.get("SEC_USER_AGENT", "AtlasDataIntelligence/1.0 data-ops@example.org")


def now():
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")


def log(event):
    event["ts"] = now()
    (ROOT / "logs").mkdir(exist_ok=True)
    with open(ROOT / "logs" / "acquisition_log.jsonl", "a") as f:
        f.write(json.dumps(event) + "\n")
    print(json.dumps(event), flush=True)


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(8 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def fetch(source_id, url, name=None, ua=DEFAULT_UA, retries=5):
    dest_dir = ROOT / "raw-data" / source_id
    dest_dir.mkdir(parents=True, exist_ok=True)
    name = name or url.split("?")[0].rstrip("/").split("/")[-1]
    if name in ("rows.csv",):
        name = f"{source_id}.csv"
    dest = dest_dir / name
    part = dest.with_suffix(dest.suffix + ".part")
    if dest.exists() and dest.stat().st_size > 0:
        log({"source": source_id, "status": "already_present", "file": str(dest.relative_to(ROOT)), "bytes": dest.stat().st_size})
        return dest
    log({"source": source_id, "status": "start", "url": url})
    code = None
    for attempt in range(1, retries + 1):
        r = subprocess.run(
            ["curl", "-sSL", "-C", "-", "--retry", "3", "--retry-delay", "5", "-A", ua,
             "-o", str(part), "-w", "%{http_code}", url],
            capture_output=True, text=True)
        code = r.stdout.strip()[-3:]
        if code in ("200", "206") or (r.returncode == 33):  # 33 = range not satisfiable (already complete)
            break
        if code == "416" and part.exists():  # server refuses the resume range: complete if size matches Content-Length
            h = subprocess.run(["curl", "-sIL", "-A", ua, url], capture_output=True, text=True).stdout.lower()
            cl = [l.split(":", 1)[1].strip() for l in h.splitlines() if l.startswith("content-length:")]
            if cl and cl[-1].isdigit() and int(cl[-1]) == part.stat().st_size:
                break
        if code in ("401", "403", "404", "429"):
            log({"source": source_id, "status": "unavailable", "http": code, "url": url, "stderr": r.stderr[-300:]})
            part.unlink(missing_ok=True)
            return None
        time.sleep(min(60, 5 * 2 ** attempt))
    else:
        log({"source": source_id, "status": "failed", "http": code, "url": url})
        return None
    if not part.exists() or part.stat().st_size == 0:
        log({"source": source_id, "status": "failed_empty", "url": url})
        return None
    if name.endswith(".zip"):
        try:
            with zipfile.ZipFile(part) as z:
                bad = z.testzip()
            if bad:
                raise zipfile.BadZipFile(bad)
        except NotImplementedError:  # e.g. Deflate64 (IRS TEOS zips): verify with Info-ZIP instead
            if subprocess.run(["unzip", "-tqq", str(part)], capture_output=True).returncode != 0:
                log({"source": source_id, "status": "corrupt_zip", "error": "unzip -t failed"})
                return None
        except zipfile.BadZipFile as e:
            log({"source": source_id, "status": "corrupt_zip", "error": str(e)})
            return None
    part.rename(dest)
    digest = sha256(dest)
    manifest_path = ROOT / "source-manifests" / f"{source_id}.json"
    manifest = json.loads(manifest_path.read_text()) if manifest_path.exists() else {"source": source_id, "files": []}
    manifest["files"].append({"file": str(dest.relative_to(ROOT)), "url": url, "bytes": dest.stat().st_size,
                              "sha256": digest, "downloaded_at": now()})
    manifest_path.write_text(json.dumps(manifest, indent=2))
    log({"source": source_id, "status": "downloaded", "file": str(dest.relative_to(ROOT)), "bytes": dest.stat().st_size, "sha256": digest})
    return dest


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("source_id"); ap.add_argument("url")
    ap.add_argument("--name"); ap.add_argument("--ua", default=DEFAULT_UA)
    a = ap.parse_args()
    sys.exit(0 if fetch(a.source_id, a.url, a.name, a.ua) else 1)
