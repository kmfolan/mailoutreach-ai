"""Atlas Data Intelligence - shared, parameterized query layer (used by REST API and MCP server).

All queries are read-only against warehouse/atlas.duckdb. User input is always
bound as parameters, never interpolated. Suppressed contacts are never returned.
"""
import datetime as dt, json, os, re, threading
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parent.parent
DB_PATH = os.environ.get("ATLAS_DB", str(ROOT / "warehouse" / "atlas.duckdb"))
MAX_LIMIT = int(os.environ.get("ATLAS_MAX_LIMIT", "500"))
MAX_EXPORT = int(os.environ.get("ATLAS_MAX_EXPORT", "100000"))

_con = None
_lock = threading.Lock()

CONTACT_FIELDS = ("contact_id, company_id, first_name, last_name, full_name, original_job_title, normalized_job_title, "
                  "decision_maker_class, company_name, company_website, company_domain, business_email, company_email, "
                  "business_telephone, industry, subindustry, naics_code, employee_count, estimated_revenue, year_established, "
                  "number_of_locations, hq_city, hq_state, hq_zip, country, business_address, source_provider, source_ids, "
                  "source_count, email_verification_status, employment_verification_status, confidence_score, last_updated")
COMPANY_FIELDS = ("company_id, company_name, legal_company_name, company_website, company_domain, company_email, "
                  "business_telephone, industry, subindustry, industry_basis, naics_code, employee_count, estimated_revenue, "
                  "year_established, number_of_locations, hq_city, hq_state, hq_zip, business_address, source_providers, "
                  "source_count, executive_count, last_updated")
CLASSES = {"owner", "founder", "c_suite", "ambiguous"}


def con():
    global _con
    with _lock:
        if _con is None:
            _con = duckdb.connect(DB_PATH, read_only=True)
        return _con.cursor()


def _rows(cur, sql, params):
    res = cur.execute(sql, params)
    cols = [d[0] for d in res.description]
    out = []
    for r in res.fetchall():
        d = {}
        for k, v in zip(cols, r):
            d[k] = v.isoformat() if isinstance(v, (dt.date, dt.datetime)) else v
        out.append(d)
    return out


def _lim(limit, cap=MAX_LIMIT):
    try:
        return max(1, min(int(limit or 50), cap))
    except (TypeError, ValueError):
        return 50


def _contact_filters(f):
    w, p = ["coalesce(suppression_status,'none') = 'none'"], []   # excludes suppressed and hold_legal_review
    if f.get("q"):
        w.append("(full_name ILIKE ? OR company_name ILIKE ?)"); p += [f"%{f['q']}%"] * 2
    if f.get("name"):
        w.append("full_name ILIKE ?"); p.append(f"%{f['name']}%")
    if f.get("company"):
        w.append("company_name ILIKE ?"); p.append(f"%{f['company']}%")
    if f.get("company_id"):
        w.append("company_id = ?"); p.append(f["company_id"])
    if f.get("domain"):
        w.append("company_domain = ?"); p.append(f["domain"].lower().removeprefix("www."))
    if f.get("title"):
        w.append("(normalized_job_title ILIKE ? OR original_job_title ILIKE ?)"); p += [f"%{f['title']}%"] * 2
    cls = f.get("decision_maker_class") or f.get("class")
    if cls:
        cl = [c.strip() for c in str(cls).split(",") if c.strip() in CLASSES]
        if cl:
            w.append(f"decision_maker_class IN ({','.join('?' * len(cl))})"); p += cl
    else:
        w.append("decision_maker_class IN ('owner','founder','c_suite')")
    for key, col in (("industry", "industry"), ("subindustry", "subindustry")):
        if f.get(key):
            vals = [v.strip() for v in str(f[key]).split(",") if v.strip()]
            w.append("(" + " OR ".join(f"{col} ILIKE ?" for _ in vals) + ")"); p += vals
    if f.get("naics"):
        w.append("naics_code LIKE ?"); p.append(f"{f['naics']}%")
    if f.get("state"):
        sts = [s.strip().upper() for s in str(f["state"]).split(",") if s.strip()]
        w.append(f"hq_state IN ({','.join('?' * len(sts))})"); p += sts
    if f.get("city"):
        w.append("hq_city ILIKE ?"); p.append(f["city"])
    if f.get("zip"):
        w.append("hq_zip LIKE ?"); p.append(f"{f['zip']}%")
    if f.get("country"):
        w.append("country = ?"); p.append(f["country"])
    if f.get("min_employees"):
        w.append("employee_count_num >= ?"); p.append(int(f["min_employees"]))
    if f.get("max_employees"):
        w.append("employee_count_num <= ?"); p.append(int(f["max_employees"]))
    if f.get("revenue"):
        w.append("estimated_revenue ILIKE ?"); p.append(f"%{f['revenue']}%")
    if f.get("min_confidence"):
        w.append("confidence_score >= ?"); p.append(int(f["min_confidence"]))
    if str(f.get("has_email", "")).lower() in ("1", "true", "yes"):
        w.append("business_email IS NOT NULL")
    if str(f.get("has_phone", "")).lower() in ("1", "true", "yes"):
        w.append("business_telephone IS NOT NULL")
    if str(f.get("has_domain", "")).lower() in ("1", "true", "yes"):
        w.append("company_domain IS NOT NULL")
    if f.get("source"):
        w.append("list_contains(source_ids, ?)"); p.append(f["source"])
    return " AND ".join(w), p


def search_executives(**f):
    where, p = _contact_filters(f)
    table = "contacts" if (f.get("decision_maker_class") or f.get("class") or "").find("ambiguous") >= 0 else "executives"
    lim, off = _lim(f.get("limit")), int(f.get("offset") or 0)
    cur = con()
    total = cur.execute(f"SELECT count(*) FROM {table} WHERE {where}", p).fetchone()[0]
    rows = _rows(cur, f"SELECT {CONTACT_FIELDS} FROM {table} WHERE {where} ORDER BY confidence_score DESC, company_name LIMIT {lim} OFFSET {off}", p)
    return {"total": total, "limit": lim, "offset": off, "results": rows}


def get_executive(contact_id):
    cur = con()
    r = _rows(cur, "SELECT * FROM contacts WHERE contact_id = ? AND coalesce(suppression_status,'none') <> 'suppressed'", [contact_id])
    return r[0] if r else None


def executives_at_company(company_id=None, company_name=None, domain=None, include_ambiguous=False, limit=100):
    if not (company_id or company_name or domain):
        return {"error": "provide company_id, company_name or domain"}
    f = {"company_id": company_id, "company": company_name, "domain": domain, "limit": limit,
         "class": "owner,founder,c_suite,ambiguous" if include_ambiguous else None}
    return search_executives(**f)


def _company_filters(f):
    w, p = ["1=1"], []
    if f.get("q") or f.get("name"):
        w.append("company_name ILIKE ?"); p.append(f"%{f.get('q') or f.get('name')}%")
    if f.get("domain"):
        w.append("company_domain = ?"); p.append(f["domain"].lower().removeprefix("www."))
    if f.get("industry"):
        vals = [v.strip() for v in str(f["industry"]).split(",") if v.strip()]
        w.append("(" + " OR ".join("industry ILIKE ?" for _ in vals) + ")"); p += vals
    if f.get("naics"):
        w.append("naics_code LIKE ?"); p.append(f"{f['naics']}%")
    if f.get("state"):
        sts = [s.strip().upper() for s in str(f["state"]).split(",")]
        w.append(f"hq_state IN ({','.join('?' * len(sts))})"); p += sts
    if f.get("city"):
        w.append("hq_city ILIKE ?"); p.append(f["city"])
    if f.get("zip"):
        w.append("hq_zip LIKE ?"); p.append(f"{f['zip']}%")
    if f.get("min_employees"):
        w.append("employee_count_num >= ?"); p.append(int(f["min_employees"]))
    if f.get("max_employees"):
        w.append("employee_count_num <= ?"); p.append(int(f["max_employees"]))
    if f.get("revenue"):
        w.append("estimated_revenue ILIKE ?"); p.append(f"%{f['revenue']}%")
    if str(f.get("has_executive", "")).lower() in ("1", "true", "yes"):
        w.append("executive_count > 0")
    if str(f.get("has_website", "")).lower() in ("1", "true", "yes"):
        w.append("company_domain IS NOT NULL")
    return " AND ".join(w), p


def search_companies(**f):
    where, p = _company_filters(f)
    lim, off = _lim(f.get("limit")), int(f.get("offset") or 0)
    cur = con()
    total = cur.execute(f"SELECT count(*) FROM companies WHERE {where}", p).fetchone()[0]
    rows = _rows(cur, f"SELECT {COMPANY_FIELDS} FROM companies WHERE {where} ORDER BY executive_count DESC, source_count DESC, company_name LIMIT {lim} OFFSET {off}", p)
    return {"total": total, "limit": lim, "offset": off, "results": rows}


def get_company(company_id):
    r = _rows(con(), "SELECT * FROM companies WHERE company_id = ?", [company_id])
    return r[0] if r else None


def source_evidence(contact_id=None, company_id=None):
    cur = con()
    if contact_id:
        r = _rows(cur, """SELECT contact_id, full_name, original_job_title, all_titles, sources, source_ids, source_url, source_provider,
                                 source_publication_date, date_acquired, employment_verification_status, licensing_restrictions, notes
                          FROM contacts WHERE contact_id = ?""", [contact_id])
    else:
        r = _rows(cur, "SELECT company_id, company_name, sources, source_ids, source_providers, licensing_restrictions, last_updated FROM companies WHERE company_id = ?", [company_id])
    if not r:
        return None
    ev = r[0]
    ev["source_catalog"] = _rows(cur, "SELECT * FROM source_inventory WHERE list_contains(?, source_id)", [ev.get("source_ids") or []])
    return ev


def missing_contact_info(field="business_email", **f):
    col = {"email": "business_email", "business_email": "business_email", "phone": "business_telephone",
           "business_telephone": "business_telephone", "domain": "company_domain", "website": "company_domain",
           "industry": "industry"}.get(field, "business_email")
    where, p = _contact_filters(f)
    lim = _lim(f.get("limit"))
    cur = con()
    total = cur.execute(f"SELECT count(*) FROM executives WHERE {where} AND {col} IS NULL", p).fetchone()[0]
    rows = _rows(cur, f"SELECT {CONTACT_FIELDS} FROM executives WHERE {where} AND {col} IS NULL ORDER BY confidence_score DESC LIMIT {lim}", p)
    return {"missing_field": col, "total": total, "results": rows}


def verified_emails(**f):
    where, p = _contact_filters(f)
    lim = _lim(f.get("limit"))
    rows = _rows(con(), f"SELECT {CONTACT_FIELDS}, email_verification_date FROM executives WHERE {where} AND business_email IS NOT NULL "
                        f"AND email_verification_status IN ('verified','deliverable') LIMIT {lim}", p)
    return {"results": rows, "note": "Only addresses that passed SMTP verification (Reacher) are returned. Deliverability is not proof of current employment."}


def detect_duplicates(first_name=None, last_name=None, company_name=None, domain=None, limit=50):
    w, p = ["coalesce(suppression_status,'none') = 'none'"], []
    if first_name:
        w.append("lower(first_name) = lower(?)"); p.append(first_name)
    if last_name:
        w.append("lower(last_name) = lower(?)"); p.append(last_name)
    if company_name:
        w.append("company_name ILIKE ?"); p.append(f"%{company_name}%")
    if domain:
        w.append("company_domain = ?"); p.append(domain.lower())
    if len(p) == 0:
        return {"error": "provide at least one of first_name, last_name, company_name, domain"}
    rows = _rows(con(), f"""SELECT contact_id, full_name, normalized_job_title, decision_maker_class, company_name, company_domain, hq_state,
                               source_count, sources, all_titles FROM contacts WHERE {' AND '.join(w)} ORDER BY source_count DESC LIMIT {_lim(limit)}""", p)
    return {"results": rows, "note": "Each row is an already-merged person record; 'sources' lists every source record merged into it."}


def enrich(records):
    """Match caller-supplied records to warehouse companies/executives. records: list of dicts with any of
    company_name, domain, state, zip, first_name, last_name, email."""
    out = []
    cur = con()
    for rec in (records or [])[:200]:
        m = {"input": rec, "company": None, "executives": []}
        dom = (rec.get("domain") or (rec.get("email", "").split("@")[-1] if "@" in rec.get("email", "") else "") or "").lower().removeprefix("www.")
        comp = None
        if dom:
            r = _rows(cur, f"SELECT {COMPANY_FIELDS} FROM companies WHERE company_domain = ? ORDER BY executive_count DESC, source_count DESC LIMIT 1", [dom])
            comp = r[0] if r else None
        if not comp and rec.get("company_name"):
            w, p = ["name_key = name_key_fn(?)"], [rec["company_name"]]
            if rec.get("state"):
                w.append("hq_state = ?"); p.append(rec["state"].upper())
            if rec.get("zip"):
                w.append("hq_zip = ?"); p.append(str(rec["zip"])[:5])
            r = _rows(cur, f"SELECT {COMPANY_FIELDS} FROM companies WHERE {' AND '.join(w)} ORDER BY executive_count DESC, source_count DESC LIMIT 1", p)
            comp = r[0] if r else None
        m["company"] = comp
        if comp:
            w, p = ["company_id = ?", "coalesce(suppression_status,'none') = 'none'"], [comp["company_id"]]
            if rec.get("last_name"):
                w.append("lower(last_name) = lower(?)"); p.append(rec["last_name"])
            if rec.get("first_name"):
                w.append("lower(first_name) = lower(?)"); p.append(rec["first_name"])
            m["executives"] = _rows(cur, f"SELECT {CONTACT_FIELDS} FROM executives WHERE {' AND '.join(w)} LIMIT 25", p)
        m["matched"] = bool(comp)
        out.append(m)
    return {"results": out}


def export_rows(**f):
    where, p = _contact_filters(f)
    lim = _lim(f.get("limit") or MAX_EXPORT, MAX_EXPORT)
    cur = con()
    res = cur.execute(f"SELECT {CONTACT_FIELDS}, licensing_restrictions FROM executives WHERE {where} ORDER BY company_name LIMIT {lim}", p)
    cols = [d[0] for d in res.description]
    return cols, res.fetchall()


def stats():
    cur = con()
    return json.loads(cur.execute("SELECT stats_json FROM meta_stats").fetchone()[0])


def freshness():
    return {"sources": _rows(con(), "SELECT source_id, name, provider, refresh, last_downloaded, source_publication_date, rows_in_warehouse, days_since_download, license FROM source_inventory ORDER BY source_id", [])}
