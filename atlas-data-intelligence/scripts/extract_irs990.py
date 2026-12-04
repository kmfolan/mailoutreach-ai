#!/usr/bin/env python3
"""Stream-extract officers and organization headers from IRS Form 990 e-file XML zips.

  python3 -I scripts/extract_irs990.py raw-data/irs_990_xml/2026_TEOS_XML_10A.zip [...]

For each zip writes processed-data/irs_990/parts/<zip-stem>.parquet: one row per listed person per
return (Form 990 Part VII Section A, 990-EZ Part IV, 990-PF Part VIII, plus the return signer), and
one row with person fields NULL for every return so organizations without listed people are kept.
990-T returns are skipped (no officer list). Members are parsed in a process pool; nothing is
extracted to disk.
"""
import sys, zipfile
from multiprocessing import Pool
from pathlib import Path

import pyarrow as pa, pyarrow.parquet as pq
from lxml import etree

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "processed-data/irs_990/parts"
FIELDS = ["object_id", "ein", "return_type", "tax_year", "tax_period_end", "return_ts", "org_name", "org_name2",
          "in_care_of", "phone", "address1", "city", "state", "zip", "foreign_country", "website", "formation_year",
          "domicile_state", "total_employees", "total_revenue", "mission", "principal_officer",
          "person_name", "title", "hours", "comp_org", "comp_related", "officer_ind", "key_employee_ind",
          "highest_comp_ind", "trustee_ind", "former_ind", "person_role_source"]

PERSON_GROUPS = {  # group local-name -> (hours tag, comp tag)
    "Form990PartVIISectionAGrp": ("AverageHoursPerWeekRt", "ReportableCompFromOrgAmt"),
    "OfficerDirectorTrusteeEmplGrp": ("AverageHrsPerWkDevotedToPosRt", "CompensationAmt"),   # 990-EZ
    "OfficerDirTrstKeyEmplGrp": ("AverageHrsPerWkDevotedToPosRt", "CompensationAmt"),        # 990-PF
}


def ln(el):
    t = el.tag
    return t.split("}", 1)[1] if isinstance(t, str) and "}" in t else t


def child(el, *names):
    if el is None:
        return None
    for c in el:
        if ln(c) in names:
            return c
    return None


def text(el, *path):
    for p in path:
        el = child(el, p)
        if el is None:
            return None
    return (el.text or "").strip() or None if el is not None else None


def first_desc(root, name):
    for e in root.iter():
        if ln(e) == name:
            return e
    return None


_Z = None
_DIR = None


def _init(zpath, xdir=None):
    global _Z, _DIR
    _DIR = Path(xdir) if xdir else None
    _Z = None if xdir else zipfile.ZipFile(zpath)


def parse(name):
    try:
        raw = (_DIR / name).read_bytes() if _DIR else _Z.read(name)
        root = etree.fromstring(raw, parser=etree.XMLParser(recover=True, huge_tree=True))
    except Exception:
        return []
    hdr = child(root, "ReturnHeader")
    if hdr is None:
        return []
    rtype = text(hdr, "ReturnTypeCd")
    if rtype not in ("990", "990EZ", "990PF"):
        return []
    filer = child(hdr, "Filer")
    us = child(filer, "USAddress"); fa = child(filer, "ForeignAddress")
    data = child(root, "ReturnData")
    form = None
    for c in (data if data is not None else []):
        if ln(c) in ("IRS990", "IRS990EZ", "IRS990PF"):
            form = c; break
    def ftxt(*names):
        for n in names:
            e = first_desc(form, n) if form is not None else None
            if e is not None and (e.text or "").strip():
                return e.text.strip()
        return None
    base = {
        "object_id": name.split("_")[0], "ein": text(filer, "EIN"), "return_type": rtype,
        "tax_year": text(hdr, "TaxYr"), "tax_period_end": text(hdr, "TaxPeriodEndDt"), "return_ts": text(hdr, "ReturnTs"),
        "org_name": text(filer, "BusinessName", "BusinessNameLine1Txt"), "org_name2": text(filer, "BusinessName", "BusinessNameLine2Txt"),
        "in_care_of": text(filer, "InCareOfNm"), "phone": text(filer, "PhoneNum"),
        "address1": text(us, "AddressLine1Txt") or text(fa, "AddressLine1Txt"),
        "city": text(us, "CityNm") or text(fa, "CityNm"), "state": text(us, "StateAbbreviationCd"),
        "zip": text(us, "ZIPCd"), "foreign_country": text(fa, "CountryCd"),
        "website": ftxt("WebsiteAddressTxt", "WebsiteAddress"), "formation_year": ftxt("FormationYr"),
        "domicile_state": ftxt("LegalDomicileStateCd"), "total_employees": ftxt("TotalEmployeeCnt"),
        "total_revenue": ftxt("CYTotalRevenueAmt", "TotalRevenueAmt", "TotalRevenueAndExpensesAmt"),
        "mission": ftxt("ActivityOrMissionDesc", "MissionDesc", "PrimaryExemptPurposeTxt"),
        "principal_officer": ftxt("PrincipalOfficerNm"),
    }
    rows = [dict(base)]  # organization row (no person)
    if form is not None:
        for e in form.iter():
            g = ln(e)
            if g not in PERSON_GROUPS:
                continue
            nm = text(e, "PersonNm")
            if not nm:          # organization trustees (BusinessName) are not people
                continue
            htag, ctag = PERSON_GROUPS[g]
            r = dict(base)
            r.update({"person_name": nm, "title": text(e, "TitleTxt"), "hours": text(e, htag), "comp_org": text(e, ctag),
                      "comp_related": text(e, "ReportableCompFromRltdOrgAmt"),
                      "officer_ind": "1" if child(e, "OfficerInd") is not None else None,
                      "key_employee_ind": "1" if child(e, "KeyEmployeeInd") is not None else None,
                      "highest_comp_ind": "1" if child(e, "HighestCompensatedEmployeeInd") is not None else None,
                      "trustee_ind": "1" if (child(e, "IndividualTrusteeOrDirectorInd") is not None or child(e, "InstitutionalTrusteeInd") is not None) else None,
                      "former_ind": "1" if child(e, "FormerOfcrDirectorTrusteeInd") is not None else None,
                      "person_role_source": g})
            rows.append(r)
    bo = child(hdr, "BusinessOfficerGrp")
    if bo is not None and text(bo, "PersonNm"):
        r = dict(base)
        r.update({"person_name": text(bo, "PersonNm"), "title": text(bo, "PersonTitleTxt"), "person_role_source": "ReturnSigner"})
        rows.append(r)
    return rows


def run(zpath):
    zpath = Path(zpath)
    OUT.mkdir(parents=True, exist_ok=True)
    out = OUT / f"{zpath.stem}.parquet"
    with zipfile.ZipFile(zpath) as z:
        names = [n for n in z.namelist() if n.endswith(".xml")]
        deflate64 = any(i.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED, zipfile.ZIP_BZIP2, zipfile.ZIP_LZMA) for i in z.infolist())
    xdir = None
    if deflate64:  # Python's zipfile cannot read Deflate64; expand with Info-ZIP into a scratch dir
        import shutil, subprocess
        xdir = ROOT / "warehouse/stage/irs_tmp" / zpath.stem
        shutil.rmtree(xdir, ignore_errors=True); xdir.mkdir(parents=True)
        subprocess.run(["unzip", "-qq", "-o", str(zpath), "-d", str(xdir)], check=True)
    cols = {f: [] for f in FIELDS}
    with Pool(int(__import__("os").environ.get("ATLAS_THREADS", 4)), initializer=_init, initargs=(str(zpath), str(xdir) if xdir else None)) as pool:
        for rows in pool.imap_unordered(parse, names, chunksize=200):
            for r in rows:
                for f in FIELDS:
                    cols[f].append(r.get(f))
    if xdir:
        __import__("shutil").rmtree(xdir, ignore_errors=True)
    pq.write_table(pa.table({f: pa.array(v, pa.string()) for f, v in cols.items()}), out, compression="zstd")
    print(f"{zpath.name}: {len(names)} returns -> {len(cols['ein'])} rows -> {out.relative_to(ROOT)}", flush=True)


if __name__ == "__main__":
    for p in sys.argv[1:]:
        run(p)
