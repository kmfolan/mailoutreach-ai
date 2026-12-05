#!/usr/bin/env python3
"""Verify emails in batches with the existing self-hosted Reacher instance (check-if-email-exists).

  python3 scripts/verify_emails.py                      # US exportable executives' business emails (warehouse)
  python3 scripts/verify_emails.py --include-company-emails
  python3 scripts/verify_emails.py --csv executives_website_emails.csv --column business_email   # e.g. on the VPS
  python3 scripts/verify_emails.py --status             # progress so far, no checks
  python3 scripts/verify_emails.py --apply-warehouse    # after checking: write statuses into the warehouse

Secret (never printed or written anywhere): REACHER_SECRET if set, else read from the VPS configuration file
REACHER_ENV_FILE (default /opt/atlas-reacher/.env; keys RCH__HEADER_SECRET, RCH_HEADER_SECRET, REACHER_SECRET,
HEADER_SECRET, or the one named by REACHER_SECRET_KEY). Sent only in the x-reacher-secret header.
Where a network proxy injects the header (cloud sessions with a saved network secret), set REACHER_SECRET to any
placeholder.

Progress is saved after every check to verified-contacts/reacher/results.jsonl (append-only), so an interrupted run
resumes where it stopped. Temporary failures (timeouts, connection errors, HTTP 408/425/429/5xx) are retried with
exponential backoff; an inconclusive answer (greylisting, blocked probe) is retried in later passes. A rejected
secret stops the run before any Reacher result is recorded.

Classification (deliverability -> warehouse email_verification_status):
  deliverable    is_reachable=safe                                      -> verified
  undeliverable  is_reachable=invalid (no mailbox, no MX, bad syntax)   -> invalid
  catch_all      smtp.is_catch_all (domain accepts any address)         -> catch-all
  risky          role account, disposable domain or full inbox          -> risky
  unknown        no conclusive answer after retries                     -> unknown
Deliverability is not proof that the person still holds the role.
"""
import argparse, csv, datetime as dt, json, os, random, re, sys, threading, time, urllib.error, urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "verified-contacts" / "reacher"
RESULTS = OUT / "results.jsonl"
SECRET_KEYS = ["RCH__HEADER_SECRET", "RCH_HEADER_SECRET", "REACHER_SECRET", "HEADER_SECRET", "X_REACHER_SECRET"]
RETRYABLE_HTTP = {408, 425, 429, 500, 502, 503, 504}
EMAIL_RE = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]{2,}$")
STATUS = {"deliverable": "verified", "undeliverable": "invalid", "catch_all": "catch-all", "risky": "risky", "unknown": "unknown"}


class Fatal(Exception):
    """Configuration problem (no secret, secret rejected): stop, record nothing."""


def load_secret():
    if os.environ.get("REACHER_SECRET"):
        return os.environ["REACHER_SECRET"]
    path = Path(os.environ.get("REACHER_ENV_FILE", "/opt/atlas-reacher/.env"))
    try:
        text = path.read_text()
    except OSError:
        raise Fatal(f"no Reacher secret: REACHER_SECRET is not set and {path} cannot be read")
    values = {}
    for line in text.splitlines():
        m = re.match(r"^\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*?)\s*$", line)
        if m:
            values[m.group(1)] = re.sub(r"^(['\"])(.*)\1$", r"\2", m.group(2))
    keys = [os.environ["REACHER_SECRET_KEY"]] if os.environ.get("REACHER_SECRET_KEY") else SECRET_KEYS
    for k in keys:
        if values.get(k):
            return values[k]
    raise Fatal(f"no Reacher secret found in {path} (looked for {', '.join(keys)}; set REACHER_SECRET_KEY)")


def classify(r):
    smtp, misc, mx, syn = (r.get(k) or {} for k in ("smtp", "misc", "mx", "syntax"))
    reach = r.get("is_reachable")
    if reach == "safe":
        d, why = "deliverable", "mailbox exists"
    elif reach == "invalid":
        d = "undeliverable"
        why = ("invalid syntax" if syn.get("is_valid_syntax") is False else "domain does not accept mail"
               if mx.get("accepts_mail") is False else "mailbox disabled" if smtp.get("is_disabled") else "mailbox does not exist")
    elif smtp.get("is_catch_all"):
        d, why = "catch_all", "domain accepts every address"
    elif reach == "risky":
        d = "risky"
        why = ", ".join(x for x, f in (("role account", misc.get("is_role_account")), ("disposable domain", misc.get("is_disposable")),
                                       ("full inbox", smtp.get("has_full_inbox"))) if f) or "risky"
    else:
        d = "unknown"
        why = "could not connect to the mail server" if smtp.get("can_connect_smtp") is False else "inconclusive SMTP answer"
    return {"deliverability": d, "status": STATUS[d], "reason": why, "is_reachable": reach,
            "catch_all": smtp.get("is_catch_all"), "role_account": misc.get("is_role_account"),
            "disposable": misc.get("is_disposable"), "full_inbox": smtp.get("has_full_inbox"),
            "mx_accepts_mail": mx.get("accepts_mail"), "can_connect_smtp": smtp.get("can_connect_smtp")}


def check(email, url, secret, a):
    body = json.dumps({"to_email": email}).encode()
    last = None
    for attempt in range(1, a.max_attempts + 1):
        req = urllib.request.Request(url, data=body, method="POST",
                                     headers={"Content-Type": "application/json", "x-reacher-secret": secret})
        try:
            with urllib.request.urlopen(req, timeout=a.timeout) as resp:
                return classify(json.loads(resp.read())), attempt, None
        except urllib.error.HTTPError as e:
            if e.code in (401, 403):
                raise Fatal(f"Reacher rejected the secret (HTTP {e.code})")
            last = f"HTTP {e.code}"
            if e.code not in RETRYABLE_HTTP:
                break
        except (urllib.error.URLError, TimeoutError, ConnectionError, OSError) as e:
            last = f"network: {getattr(e, 'reason', e)}"[:200]
        except json.JSONDecodeError:
            last = "response was not JSON"
        if attempt < a.max_attempts:
            time.sleep(min(60, 2 * 2 ** (attempt - 1)) + random.random())
    return {"deliverability": "unknown", "status": "unknown", "reason": "verification failed after retries"}, a.max_attempts, last


def read_results():
    latest = {}
    if RESULTS.exists():
        with RESULTS.open() as f:
            for line in f:
                try:
                    r = json.loads(line)
                except json.JSONDecodeError:
                    continue  # a line cut by an interruption
                latest[r["email"]] = r
    return latest


def target_emails(a):
    if a.csv:
        with open(a.csv, newline="") as f:
            return [r[a.column].strip().lower() for r in csv.DictReader(f) if (r.get(a.column) or "").strip()]
    import duckdb
    con = duckdb.connect(str(ROOT / "warehouse" / "atlas.duckdb"), read_only=True)
    cols = "business_email" + (", company_email" if a.include_company_emails else "")
    rows = con.execute(f"""SELECT DISTINCT lower(e) FROM (SELECT unnest([{cols}]) e FROM executives
        WHERE country = 'US' AND suppression_status = 'none') WHERE e IS NOT NULL""").fetchall()
    return [r[0] for r in rows]


def interleave(emails):
    groups = {}
    for e in emails:
        groups.setdefault(e.split("@")[-1], []).append(e)
    lists, out = list(groups.values()), []
    for i in range(max((len(l) for l in lists), default=0)):
        out += [l[i] for l in lists if i < len(l)]
    return out


def summarize(latest, emails=None):
    keys = emails if emails is not None else latest.keys()
    c = {k: 0 for k in ("deliverable", "undeliverable", "catch_all", "risky", "unknown", "not_checked")}
    for e in keys:
        r = latest.get(e)
        c[r["deliverability"] if r else "not_checked"] += 1
    return c


def run(a):
    secret = load_secret()
    url = os.environ.get("REACHER_URL", "https://reacher.srv1564920.hstgr.cloud").rstrip("/") + "/v0/check_email"
    OUT.mkdir(parents=True, exist_ok=True)
    emails = list(dict.fromkeys(target_emails(a)))
    lock = threading.Lock()
    for p in range(1, a.unknown_passes + 2):
        latest = read_results()
        if p == 1:   # addresses never checked
            todo = [e for e in emails if e not in latest]
        else:        # later passes: inconclusive answers only
            todo = [e for e in emails if latest.get(e, {}).get("deliverability") == "unknown"]
        if a.limit:
            todo = todo[:a.limit]
        print(f"pass {p}: {len(emails):,} addresses, {len(todo):,} to check", flush=True)
        if not todo:
            if p == 1:
                continue  # resumed run with nothing new: go straight to retrying earlier unknowns
            break
        todo = interleave(todo)
        t0 = time.time()
        with RESULTS.open("a") as out:
            for b in range(0, len(todo), a.batch_size):
                batch = todo[b:b + a.batch_size]
                with ThreadPoolExecutor(a.concurrency) as ex:
                    futs = {}
                    for e in batch:
                        if not EMAIL_RE.match(e):
                            res, att, err = {"deliverability": "undeliverable", "status": "invalid", "reason": "invalid syntax"}, 0, None
                            with lock:
                                out.write(json.dumps({"email": e, **res, "attempts": att, "error": err, "pass": p,
                                                      "checked_at": dt.datetime.now(dt.timezone.utc).isoformat()}) + "\n")
                            continue
                        futs[ex.submit(check, e, url, secret, a)] = e
                    for f in as_completed(futs):
                        res, att, err = f.result()  # Fatal propagates and stops the run
                        with lock:
                            out.write(json.dumps({"email": futs[f], **res, "attempts": att, "error": err, "pass": p,
                                                  "checked_at": dt.datetime.now(dt.timezone.utc).isoformat()}) + "\n")
                            out.flush()
                os.fsync(out.fileno())
                done = min(b + a.batch_size, len(todo))
                print(f"  {done:,}/{len(todo):,} checked ({time.time() - t0:.0f}s) {summarize(read_results(), todo[:done])}", flush=True)
        if p <= a.unknown_passes and a.unknown_delay_min > 0 and any(
                read_results().get(e, {}).get("deliverability") == "unknown" for e in emails):
            print(f"  waiting {a.unknown_delay_min} min before retrying inconclusive results", flush=True)
            time.sleep(a.unknown_delay_min * 60)
    final = read_results()
    print(json.dumps({"total": len(emails), **summarize(final, emails)}))
    write_outputs(final, emails, a)


def write_outputs(latest, emails, a):
    OUT.mkdir(parents=True, exist_ok=True)
    rows = [latest[e] for e in emails if e in latest]
    with (OUT / "latest_results.csv").open("w", newline="") as f:
        cols = ["email", "deliverability", "status", "reason", "is_reachable", "catch_all", "role_account", "disposable",
                "full_inbox", "mx_accepts_mail", "can_connect_smtp", "attempts", "error", "checked_at"]
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    try:
        import pyarrow as pa, pyarrow.parquet as pq
    except ImportError:
        return
    if rows:
        pq.write_table(pa.Table.from_pylist([{
            "email": r["email"], "status": r["status"], "reacher_is_reachable": r.get("is_reachable"),
            "deliverability": r["deliverability"], "reason": r.get("reason"), "catch_all": r.get("catch_all"),
            "checked_at": dt.datetime.fromisoformat(r["checked_at"]).replace(tzinfo=None)} for r in rows]),
            ROOT / "verified-contacts" / "email_verification_results.parquet")  # read by build_master.py on rebuild


def apply_warehouse():
    import duckdb
    res = ROOT / "verified-contacts" / "email_verification_results.parquet"
    if not res.exists():
        raise SystemExit("no results yet")
    con = duckdb.connect(str(ROOT / "warehouse" / "atlas.duckdb"))
    con.execute(f"CREATE TEMP TABLE v AS SELECT email, arg_max(status, checked_at) status, max(checked_at)::DATE d FROM read_parquet('{res}') GROUP BY 1")
    for t in ("contacts", "executives"):
        con.execute(f"""UPDATE {t} SET email_verification_status = v.status, email_verification_date = v.d
                        FROM v WHERE lower({t}.business_email) = v.email""")
    con.execute("CHECKPOINT")
    stats_f = ROOT / "logs" / "warehouse_stats.json"
    stats = json.loads(stats_f.read_text())
    stats["executives_with_verified_email"] = con.execute(
        "SELECT count(*) FROM executives WHERE email_verification_status IN ('verified','deliverable')").fetchone()[0]
    stats["executives_by_email_verification_status"] = dict(con.execute(
        "SELECT email_verification_status, count(*) FROM executives WHERE business_email IS NOT NULL GROUP BY 1").fetchall())
    stats_f.write_text(json.dumps(stats, indent=2, default=int))
    con.execute("DELETE FROM meta_stats")
    con.execute("INSERT INTO meta_stats SELECT ?", [json.dumps(stats, default=int)])
    print(json.dumps({k: stats[k] for k in ("executives_with_verified_email", "executives_by_email_verification_status")}))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--csv", help="read addresses from this CSV instead of the warehouse")
    ap.add_argument("--column", default="business_email")
    ap.add_argument("--include-company-emails", action="store_true")
    ap.add_argument("--batch-size", type=int, default=200)
    ap.add_argument("--concurrency", type=int, default=4)
    ap.add_argument("--timeout", type=int, default=90)
    ap.add_argument("--max-attempts", type=int, default=4)
    ap.add_argument("--unknown-passes", type=int, default=2, help="extra passes for inconclusive results")
    ap.add_argument("--unknown-delay-min", type=float, default=15)
    ap.add_argument("--limit", type=int, default=0, help="check at most this many per pass (0 = all)")
    ap.add_argument("--status", action="store_true")
    ap.add_argument("--apply-warehouse", action="store_true")
    a = ap.parse_args()
    try:
        if a.status:
            emails = list(dict.fromkeys(target_emails(a)))
            print(json.dumps({"total": len(emails), **summarize(read_results(), emails)}))
        elif a.apply_warehouse:
            apply_warehouse()
        else:
            run(a)
    except Fatal as e:
        print(f"stopped: {e}", file=sys.stderr)
        sys.exit(2)
