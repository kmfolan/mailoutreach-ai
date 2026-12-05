#!/usr/bin/env python3
"""Persistent, resumable enrichment queue (P5 / P7).

  python3 scripts/enrichment_queue.py build                 # add new work from the warehouse (idempotent)
  python3 scripts/enrichment_queue.py status                # counts by task / status / provider, quota usage
  python3 scripts/enrichment_queue.py lease PROVIDER [N]    # hand out up to N pending tasks, within the provider's quota
  python3 scripts/enrichment_queue.py record TASK_ID done|failed|no_result [--result JSON] [--error TEXT]
  python3 scripts/enrichment_queue.py requeue-expired       # put leases that timed out back to pending

State lives in queue/enrichment_queue.duckdb, so work resumes after a restart and nothing that is done is ever
requested again (task_id = hash(task, company or email); 'build' only inserts task_ids it has never seen).

Tasks
  find_executives  US companies in the warehouse with no qualifying executive, that an enrichment provider can look
                   up: a company domain, or an FMCSA carrier (USDOT number). Priority favours FMCSA carriers, companies
                   with a domain, larger companies and multi-source companies.
  verify_email     published emails attached to exportable executives that have not been verified (Reacher).

Quotas come from scripts/enrichment_providers.json. A provider gets work only if enabled and its quota is set; every
lease is counted against the rolling window (window_hours / per_window) and the 7-day total (per_week). This script
never calls a provider itself and never creates email addresses: a runner calls the provider for leased tasks and
records what the provider actually returned.
"""
import argparse, datetime as dt, hashlib, json, sys
from pathlib import Path
import duckdb

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / "queue" / "enrichment_queue.duckdb"
WH = ROOT / "warehouse" / "atlas.duckdb"
CFG = json.loads((ROOT / "scripts" / "enrichment_providers.json").read_text())["providers"]
now = lambda: dt.datetime.now(dt.timezone.utc).replace(tzinfo=None)

DDL = """
CREATE TABLE IF NOT EXISTS tasks (
  task_id VARCHAR PRIMARY KEY, task VARCHAR, company_id VARCHAR, company_name VARCHAR, company_domain VARCHAR,
  usdot_number VARCHAR, email VARCHAR, contact_id VARCHAR, hq_state VARCHAR, industry VARCHAR, source_ids VARCHAR,
  priority INTEGER, status VARCHAR DEFAULT 'pending', provider VARCHAR, attempts INTEGER DEFAULT 0,
  leased_at TIMESTAMP, lease_expires TIMESTAMP, completed_at TIMESTAMP, result_json VARCHAR, error VARCHAR,
  created_at TIMESTAMP, updated_at TIMESTAMP);
CREATE TABLE IF NOT EXISTS usage (provider VARCHAR, task_id VARCHAR, leased_at TIMESTAMP);
CREATE TABLE IF NOT EXISTS runs (ts TIMESTAMP, action VARCHAR, detail VARCHAR);
"""


def connect():
    DB.parent.mkdir(exist_ok=True)
    con = duckdb.connect(str(DB))
    con.execute(DDL)
    return con


def build(con):
    if not WH.exists():
        sys.exit("warehouse/atlas.duckdb not found: run build_warehouse.py first")
    con.execute(f"ATTACH '{WH}' AS wh (READ_ONLY)")
    before = con.execute("SELECT count(*) FROM tasks").fetchone()[0]
    ts = now()
    con.execute(f"""INSERT INTO tasks (task_id, task, company_id, company_name, company_domain, usdot_number, hq_state, industry,
                                       source_ids, priority, status, created_at, updated_at)
      SELECT md5('find_executives|' || company_id), 'find_executives', company_id, company_name, company_domain,
             CASE WHEN list_contains(source_ids, 'fmcsa_company_census')
                  THEN regexp_extract(array_to_string(sources, ';'), 'fmcsa_company_census:([0-9]+)', 1) END,
             hq_state, industry, array_to_string(source_ids, ';'),
             30 * list_contains(source_ids, 'fmcsa_company_census')::INT + 20 * (company_domain IS NOT NULL)::INT
               + 10 * (coalesce(employee_count_num, 0) >= 10)::INT + 5 * (source_count > 1)::INT,
             'pending', TIMESTAMP '{ts}', TIMESTAMP '{ts}'
      FROM wh.companies c
      WHERE country = 'US' AND executive_count = 0
        AND (company_domain IS NOT NULL OR list_contains(source_ids, 'fmcsa_company_census'))
        AND NOT EXISTS (SELECT 1 FROM tasks t WHERE t.task_id = md5('find_executives|' || c.company_id))""")
    con.execute(f"""INSERT INTO tasks (task_id, task, company_id, company_name, company_domain, email, contact_id, hq_state, industry,
                                       source_ids, priority, status, created_at, updated_at)
      SELECT md5('verify_email|' || lower(em)), 'verify_email', any_value(company_id), any_value(company_name), any_value(company_domain),
             lower(em), any_value(contact_id), any_value(hq_state), any_value(industry), NULL, 10 + 10 * bool_or(is_person)::INT,
             'pending', TIMESTAMP '{ts}', TIMESTAMP '{ts}'
      FROM (SELECT *, coalesce(business_email, company_email) em, business_email IS NOT NULL is_person FROM wh.contacts
            WHERE decision_maker_class IN ('owner','founder','c_suite') AND coalesce(suppression_status,'none') = 'none'
              AND coalesce(business_email, company_email) IS NOT NULL
              AND coalesce(email_verification_status, 'not_checked') NOT IN ('verified', 'deliverable', 'undeliverable'))
      WHERE NOT EXISTS (SELECT 1 FROM tasks t WHERE t.task_id = md5('verify_email|' || lower(em)))
      GROUP BY lower(em)""")
    # companies that have since gained an executive no longer need lookup
    con.execute(f"""UPDATE tasks SET status = 'skipped', error = 'executive now present in warehouse', updated_at = TIMESTAMP '{ts}'
      WHERE task = 'find_executives' AND status = 'pending'
        AND company_id IN (SELECT company_id FROM wh.companies WHERE executive_count > 0)""")
    added = con.execute("SELECT count(*) FROM tasks").fetchone()[0] - before
    con.execute("INSERT INTO runs VALUES (?, 'build', ?)", [ts, json.dumps({"added": added})])
    print(json.dumps({"added": added}))


def quota_left(con, name):
    p = CFG.get(name)
    if not p:
        sys.exit(f"unknown provider {name}")
    if not p.get("enabled"):
        return 0, f"{name} is disabled in enrichment_providers.json ({p.get('note')})"
    if not p.get("per_window") or not p.get("per_week"):
        return 0, f"{name}: set per_window and per_week from your plan before leasing work"
    t = now()
    used_w = con.execute("SELECT count(*) FROM usage WHERE provider = ? AND leased_at > ?",
                         [name, t - dt.timedelta(hours=p["window_hours"])]).fetchone()[0]
    used_k = con.execute("SELECT count(*) FROM usage WHERE provider = ? AND leased_at > ?",
                         [name, t - dt.timedelta(days=7)]).fetchone()[0]
    left = min(p["per_window"] - used_w, p["per_week"] - used_k)
    if left <= 0:
        nxt = con.execute("SELECT min(leased_at) FROM usage WHERE provider = ? AND leased_at > ?",
                          [name, t - dt.timedelta(hours=p["window_hours"])]).fetchone()[0]
        return 0, f"{name}: quota used ({used_w}/{p['per_window']} this window, {used_k}/{p['per_week']} this week); next slot after {nxt + dt.timedelta(hours=p['window_hours']) if nxt else 'window reset'}"
    return left, None


def lease(con, name, n):
    left, why = quota_left(con, name)
    if why:
        print(json.dumps({"leased": [], "reason": why})); return
    p, t = CFG[name], now()
    rows = con.execute(f"""SELECT task_id, task, company_id, company_name, company_domain, usdot_number, email, hq_state, industry
        FROM tasks WHERE status = 'pending' AND task IN (SELECT unnest(?::VARCHAR[]))
        ORDER BY priority DESC, task_id LIMIT ?""", [p["tasks"], min(n, left)]).fetchall()
    ids = [r[0] for r in rows]
    if ids:
        con.execute("""UPDATE tasks SET status = 'leased', provider = ?, attempts = attempts + 1, leased_at = ?, lease_expires = ?,
                       updated_at = ? WHERE task_id IN (SELECT unnest(?::VARCHAR[]))""",
                    [name, t, t + dt.timedelta(minutes=p.get("lease_minutes", 60)), t, ids])
        con.executemany("INSERT INTO usage VALUES (?, ?, ?)", [[name, i, t] for i in ids])
    cols = ["task_id", "task", "company_id", "company_name", "company_domain", "usdot_number", "email", "hq_state", "industry"]
    print(json.dumps({"leased": [dict(zip(cols, r)) for r in rows]}, default=str))


def record(con, task_id, status, result, error):
    if status not in ("done", "failed", "no_result"):
        sys.exit("status must be done, failed or no_result")
    t = now()
    n = con.execute("""UPDATE tasks SET status = ?, result_json = ?, error = ?, completed_at = ?, updated_at = ?
                       WHERE task_id = ? RETURNING task_id""", [status, result, error, t, t, task_id]).fetchall()
    print(json.dumps({"updated": len(n)}))


def requeue(con):
    t = now()
    n = con.execute("""UPDATE tasks SET status = 'pending', updated_at = ? WHERE status = 'leased' AND lease_expires < ?
                       RETURNING task_id""", [t, t]).fetchall()
    print(json.dumps({"requeued": len(n)}))


def status(con):
    out = {"by_task_status": [list(r) for r in con.execute(
        "SELECT task, status, count(*) FROM tasks GROUP BY 1, 2 ORDER BY 1, 2").fetchall()],
           "pending_by_priority": [list(r) for r in con.execute(
        "SELECT task, priority, count(*) FROM tasks WHERE status = 'pending' GROUP BY 1, 2 ORDER BY 1, 2 DESC").fetchall()],
           "providers": {k: (quota_left(con, k)[1] or f"{quota_left(con, k)[0]} leases available now") for k in CFG}}
    print(json.dumps(out, indent=2, default=str))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["build", "status", "lease", "record", "requeue-expired"])
    ap.add_argument("args", nargs="*")
    ap.add_argument("--result"); ap.add_argument("--error")
    a = ap.parse_args()
    con = connect()
    if a.cmd == "build": build(con)
    elif a.cmd == "status": status(con)
    elif a.cmd == "lease": lease(con, a.args[0], int(a.args[1]) if len(a.args) > 1 else 100)
    elif a.cmd == "record": record(con, a.args[0], a.args[1], a.result, a.error)
    else: requeue(con)
