#!/usr/bin/env python3
"""Download the California CSLB public data portal files (free, no account):

  python3 -I scripts/fetch_cslb.py [M] [P] [W]      M = License Master, P = Personnel, W = Workers' Compensation

The portal is an ASP.NET form: select the file type, then click the CSV link. This script does exactly those two
steps (same requests a browser makes); it does not bypass any control. Files go to raw-data/ca_cslb_<kind>/ with a
manifest and an acquisition_log event. Email addresses are not published by CSLB (B&P Code s.27).
"""
import re, subprocess, sys, urllib.parse, tempfile, os
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from fetch import ROOT, log, sha256, now
import json

URL = "https://web.cslb.ca.gov/Onlineservices/DataPortal/ContractorList"
KIND = {"M": ("ca_cslb_license_master", "lbtnLicMastercsv", "MasterLicenseData.csv"),
        "P": ("ca_cslb_personnel", "lbtnPersonnelcsv", "PersonnelData.csv"),
        "W": ("ca_cslb_workers_comp", "lbtnWCcsv", "WorkersCompData.csv")}
UA = "Mozilla/5.0 (X11; Linux x86_64) AtlasDataIntelligence/1.0"


def curl(args, out=None):
    cmd = ["curl", "-s", "-L", "-m", "900", "-A", UA, "-c", JAR, "-b", JAR] + (["-o", out] if out else []) + args
    r = subprocess.run(cmd, capture_output=True)
    return r.stdout.decode("utf-8", "replace")


def fields(h):
    g = lambda n: (re.search(rf'name="{re.escape(n)}"[^>]*value="([^"]*)"', h) or [None, ""])[1]
    return {n: g(n) for n in ("__VIEWSTATE", "__VIEWSTATEGENERATOR", "__EVENTVALIDATION")}


def post(h, extra):
    data = urllib.parse.urlencode({"__EVENTARGUMENT": "", **fields(h), **extra})
    return data


for code in (sys.argv[1:] or ["M", "P"]):
    src, _, fname = KIND[code]
    JAR = tempfile.mktemp()
    page = curl([URL])
    sel = curl(["-X", "POST", "--data", post(page, {"__EVENTTARGET": "ctl00$MainContent$ddlStatus",
                                                     "ctl00$MainContent$ddlStatus": code}), URL])
    m = re.search(r"__doPostBack\(&#39;(ctl00\$MainContent\$lbtn[A-Za-z]*csv)&#39;", sel, re.I)
    if not m:
        log({"source": src, "status": "unavailable", "url": URL, "error": "CSV link not found after selecting file type"})
        continue
    dest_dir = ROOT / "raw-data" / src; dest_dir.mkdir(parents=True, exist_ok=True)
    dest = dest_dir / fname; part = dest.with_suffix(".part")
    curl(["-X", "POST", "--data", post(sel, {"__EVENTTARGET": m.group(1), "ctl00$MainContent$ddlStatus": code}), URL], out=str(part))
    os.unlink(JAR)
    head = part.read_bytes()[:400] if part.exists() else b""
    if not part.exists() or part.stat().st_size < 1000 or b"<html" in head.lower():
        log({"source": src, "status": "unavailable", "url": URL, "error": f"download did not return a CSV ({head[:120]!r})"})
        continue
    part.rename(dest)
    rows = sum(1 for _ in open(dest, "rb")) - 1
    asof = re.search(r"(?:as of|updated|current as of)[^0-9]{0,40}(\d{1,2}/\d{1,2}/\d{4})", re.sub(r"<[^>]+>", " ", sel), re.I)
    digest = sha256(dest)
    mp = ROOT / "source-manifests" / f"{src}.json"
    man = json.loads(mp.read_text()) if mp.exists() else {"source": src, "files": []}
    man["files"].append({"file": str(dest.relative_to(ROOT)), "url": URL, "form_selection": code, "bytes": dest.stat().st_size,
                         "rows": rows, "sha256": digest, "source_as_of": asof.group(1) if asof else None, "downloaded_at": now()})
    mp.write_text(json.dumps(man, indent=2))
    log({"source": src, "status": "downloaded", "file": str(dest.relative_to(ROOT)), "bytes": dest.stat().st_size, "rows": rows,
         "sha256": digest, "source_as_of": asof.group(1) if asof else None})
