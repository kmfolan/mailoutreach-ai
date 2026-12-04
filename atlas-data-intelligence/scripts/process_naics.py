#!/usr/bin/env python3
"""Census NAICS 2022 reference -> processed-data/reference/naics_2022.parquet (+ 2022->2017 concordance, index file).

Parses the .xlsx files with the standard library (zip + XML), so no spreadsheet package is needed. Also checks every
prefix of atlas_normalize.NAICS_MAP against the official code list and reports prefixes that are not NAICS 2022 codes.
Public domain (U.S. Census Bureau).
"""
import re, sys, zipfile, xml.etree.ElementTree as ET
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from atlas_normalize import NAICS_MAP
import pyarrow as pa, pyarrow.parquet as pq

ROOT = Path(__file__).resolve().parent.parent
RAW, OUT = ROOT / "raw-data/census_naics", ROOT / "processed-data/reference"
NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}


def sheet_rows(path):
    z = zipfile.ZipFile(path)
    ss = [("".join(t.text or "" for t in si.iter(f"{{{NS['m']}}}t"))) for si in
          ET.fromstring(z.read("xl/sharedStrings.xml")).findall("m:si", NS)] if "xl/sharedStrings.xml" in z.namelist() else []
    root = ET.fromstring(z.read("xl/worksheets/sheet1.xml"))
    for row in root.iter(f"{{{NS['m']}}}row"):
        vals = {}
        for c in row.findall("m:c", NS):
            col = re.match(r"[A-Z]+", c.get("r")).group(0)
            v = c.find("m:v", NS); t = c.get("t")
            if t == "inlineStr":
                txt = "".join(x.text or "" for x in c.iter(f"{{{NS['m']}}}t"))
            elif v is None:
                continue
            else:
                txt = ss[int(v.text)] if t == "s" else v.text
            vals[col] = txt.strip() if txt else None
        yield vals


def clean_code(v):
    v = (v or "").strip()
    return v[:-2] if re.fullmatch(r"\d+\.0", v) else v


OUT.mkdir(parents=True, exist_ok=True)
codes = []
for r in sheet_rows(RAW / "2-6%20digit_2022_Codes.xlsx"):
    code, title = clean_code(r.get("B")), r.get("C")
    if code and title and re.fullmatch(r"\d{2,6}(-\d{2})?", code):
        title = re.sub(r"T$", "", title).strip()           # Census marks trilateral titles with a trailing 'T'
        codes.append({"naics_code": code, "title": title, "level": len(code.split("-")[0]), "sector": code[:2]})
pq.write_table(pa.Table.from_pylist(codes), OUT / "naics_2022.parquet")

conc = []
for i, r in enumerate(sheet_rows(RAW / "2022_to_2017_NAICS.xlsx")):
    a, b = clean_code(r.get("A")), clean_code(r.get("C"))
    if re.fullmatch(r"\d{6}", a or "") and re.fullmatch(r"\d{6}", b or ""):
        conc.append({"naics_2022": a, "title_2022": r.get("B"), "naics_2017": b, "title_2017": r.get("D")})
pq.write_table(pa.Table.from_pylist(conc), OUT / "naics_2022_to_2017.parquet")

idx = []
for r in sheet_rows(RAW / "2022_NAICS_Index_File.xlsx"):
    a = clean_code(r.get("A"))
    if re.fullmatch(r"\d{6}", a or "") and r.get("B"):
        idx.append({"naics_code": a, "index_entry": r["B"]})
pq.write_table(pa.Table.from_pylist(idx), OUT / "naics_2022_index.parquet")

valid = {c["naics_code"] for c in codes} | {p for c in codes for p in ([c["naics_code"].split("-")[0]] +
                                             [f"{x}" for x in range(int(c["naics_code"][:2]), int(c["naics_code"][3:5]) + 1)]
                                             if "-" in c["naics_code"] else [])}
bad = sorted({p for p, _, _ in NAICS_MAP if p not in valid and not any(v.startswith(p) for v in valid)})
print(f"naics codes {len(codes)}, concordance rows {len(conc)}, index entries {len(idx)}")
print("NAICS_MAP prefixes not found in NAICS 2022:", bad or "none")
