#!/usr/bin/env python3
"""Discover candidate open datasets (state/city business registries, officer lists, professional and
contractor licensing) via the Socrata Discovery API, and flag those exposing person + title columns.

Output: source-manifests/discovered_candidates.csv  (review before enabling in scripts/sources.json;
a host must also be allowed by the environment's network policy).
"""
import csv, json, subprocess, sys, urllib.parse
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
QUERIES = ["business entities", "corporations", "business registry", "principals", "officers", "business licenses",
           "contractor licenses", "professional licenses", "licensed contractors", "dental license", "medical license",
           "engineer license", "architect license", "plumber license", "electrician license", "hvac license",
           "manufacturers", "registered businesses", "active businesses", "certified small business", "minority owned business",
           "vendor list", "suppliers"]
PERSON_HINTS = ("first_name", "firstname", "last_name", "lastname", "owner", "officer", "principal", "president",
                "ceo", "chairman", "licensee", "contact_name", "name_of", "applicant")
TITLE_HINTS = ("title", "designation", "position", "role", "officer_type", "associated_name_type")
seen, rows = set(), []
for q in QUERIES:
    for off in (0, 100):
        url = "https://api.us.socrata.com/api/catalog/v1?" + urllib.parse.urlencode({"q": q, "only": "dataset", "limit": 100, "offset": off})
        r = subprocess.run(["curl", "-s", "-m", "60", url], capture_output=True, text=True)
        try:
            res = json.loads(r.stdout).get("results", [])
        except json.JSONDecodeError:
            continue
        for x in res:
            rid = x["resource"]["id"]; dom = x["metadata"]["domain"]
            if (dom, rid) in seen:
                continue
            seen.add((dom, rid))
            cols = [c.lower() for c in x["resource"].get("columns_field_name", [])]
            has_person = any(any(h in c for h in PERSON_HINTS) for c in cols)
            has_title = any(any(h in c for h in TITLE_HINTS) for c in cols)
            rows.append({"domain": dom, "dataset_id": rid, "name": x["resource"]["name"], "updated": x["resource"].get("updatedAt", "")[:10],
                         "query": q, "has_person_columns": has_person, "has_title_columns": has_title,
                         "page_views_total": x["resource"].get("page_views", {}).get("page_views_total"),
                         "columns": ";".join(cols[:60]), "license": (x.get("metadata", {}).get("license") or ""),
                         "url": f"https://{dom}/d/{rid}"})
rows.sort(key=lambda r: (not (r["has_person_columns"] and r["has_title_columns"]), not r["has_person_columns"], r["domain"]))
out = ROOT / "source-manifests" / "discovered_candidates.csv"
with open(out, "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
print(f"{len(rows)} candidate datasets; {sum(1 for r in rows if r['has_person_columns'] and r['has_title_columns'])} with person+title columns -> {out}")
