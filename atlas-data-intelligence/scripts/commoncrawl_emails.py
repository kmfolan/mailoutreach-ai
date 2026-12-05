#!/usr/bin/env python3
"""Find business emails that companies publish on their own websites, using the Common Crawl archive.

Common Crawl (commoncrawl.org, Terms of Use: free reuse of the crawl) re-hosts web pages it fetched while honouring
robots.txt. Nothing here contacts a company's site, guesses an address or checks a mailbox.

Stages (each resumable; re-running skips finished work):
  targets  exportable US executives whose company has a web domain. Domains shared by more than 3 companies
           (registered-agent firms, franchisors, health systems, email hosts) are left out: an address there would
           not belong to the company.
  index    scan the crawl's columnar index (one checkpoint per index file) for HTML pages on those domains:
           home, contact, about, team/leadership/staff/provider pages.
  fetch    read those pages from the archive with HTTP range requests (one checkpoint per batch) and keep every
           address on the company's own domain, with the page URL and crawl date as evidence.
  match    attach an address to an executive only when its local part is built from that person's name at their
           own company's domain (first.last, flast, firstl, lastf, dr+last ...). A first or last name alone is accepted
           only when no other executive at the company shares it, and is labelled as such. Role inboxes (info@, office@,
           contact@ ...) become the company email. Every other address is dropped.

Status written: email_source 'company_website_via_commoncrawl', email_verification_status 'not_checked'. A published
address is not proof the mailbox still works or that the person still holds the role.

usage: commoncrawl_emails.py targets|index|fetch|match|all [--crawl CC-MAIN-2026-47] [--workers 16]
"""
import argparse, gzip, html, io, json, re, sys, time, urllib.parse
from concurrent.futures import ThreadPoolExecutor, as_completed
import duckdb, requests
from pipeline_common import ROOT, TODAY, log_processing

OUT = ROOT / "processed-data" / "commoncrawl_emails"
DATA = "https://data.commoncrawl.org/"
FREEMAIL = {"gmail.com", "yahoo.com", "hotmail.com", "outlook.com", "aol.com", "icloud.com", "msn.com", "live.com",
            "comcast.net", "att.net", "sbcglobal.net", "verizon.net", "bellsouth.net", "me.com", "ymail.com",
            "protonmail.com", "gmx.com", "mail.com", "cox.net", "charter.net", "earthlink.net", "juno.com",
            "yandex.ru", "mail.ru", "qq.com", "163.com", "gmx.de", "web.de", "rocketmail.com", "frontier.com",
            "windstream.net", "optonline.net", "roadrunner.com", "twc.com", "rr.com", "centurylink.net", "q.com"}
# platforms and directories a source sometimes records as a company's website: their pages are not the company's own
PLATFORMS = {"facebook.com", "linkedin.com", "google.com", "yelp.com", "wix.com", "wixsite.com", "squarespace.com",
             "godaddy.com", "instagram.com", "twitter.com", "x.com", "youtube.com", "amazon.com", "wordpress.com",
             "blogspot.com", "weebly.com", "healthgrades.com", "zocdoc.com", "vitals.com", "npiprofile.com",
             "npidb.org", "bbb.org", "yellowpages.com", "mapquest.com", "manta.com", "bizapedia.com", "opencorporates.com",
             "sec.gov", "usps.com", "apple.com", "microsoft.com", "shopify.com", "myshopify.com", "square.site",
             "business.site", "carrd.co", "webs.com", "tripod.com", "angelfire.com", "github.io", "medium.com",
             "etsy.com", "ebay.com", "tiktok.com", "pinterest.com", "nextdoor.com", "angi.com", "homeadvisor.com",
             "thumbtack.com", "houzz.com", "doximity.com", "webmd.com", "psychologytoday.com", "sharecare.com"}
MAX_PAGES_PER_DOMAIN_IN_INDEX = 20000  # more candidate pages than this in one crawl = a large platform, not one firm
ROLE = ["info", "contact", "office", "hello", "admin", "frontdesk", "front.desk", "appointments", "appointment",
        "reception", "team", "sales", "inquiries", "inquiry", "enquiries", "mail", "help", "support", "service",
        "customerservice", "billing", "careers", "jobs", "hr", "marketing", "media", "press", "orders", "general",
        "staff", "scheduling", "schedule", "booking", "bookings", "questions", "connect", "mailbox", "email"]
ROLE_PRIORITY = ["info", "contact", "office", "hello", "frontdesk", "front.desk", "appointments", "reception",
                 "inquiries", "inquiry", "general", "mail", "sales"]
# pages most likely to name owners/executives with their addresses
PAGE_RE = r"(team|leadership|staff|people|about|our-?story|who-?we-?are|meet|provider|doctor|physician|dentist|attorney|founder|owner|management|executive|bio|contact)"
EMAIL_RE = re.compile(r"(?<![\w.%+-])([a-z0-9][a-z0-9._%+-]{0,63})@((?:[a-z0-9-]+\.)+[a-z]{2,24})(?![\w-])", re.I)
OBFUSCATED_RE = re.compile(r"([a-z0-9][a-z0-9._-]{0,63})\s*[\[\(\{]\s*at\s*[\]\)\}]\s*((?:[a-z0-9-]+\s*[\[\(\{]?\s*(?:dot|\.)\s*[\]\)\}]?\s*)+[a-z]{2,24})", re.I)
BAD_TLD = {"png", "jpg", "jpeg", "gif", "svg", "webp", "css", "js", "ico", "pdf", "woff", "woff2", "ttf", "mp4"}


def reg_domain(d):
    """Registered domain of a host (US-focused; matches Common Crawl's url_host_registered_domain for .com/.org/...)."""
    d = (d or "").lower().strip().rstrip(".")
    d = re.sub(r"^https?://", "", d).split("/")[0].split(":")[0]
    if d.startswith("www."):
        d = d[4:]
    p = d.split(".")
    if len(p) >= 3 and len(p[-1]) == 2 and p[-2] in {"co", "com", "org", "net", "gov", "edu", "ac"}:
        return ".".join(p[-3:])
    return ".".join(p[-2:]) if len(p) >= 2 else None


def con_():
    c = duckdb.connect()
    c.execute("LOAD httpfs; SET http_timeout=180000; SET http_retries=8; SET threads=4; SET memory_limit='3GB'")
    c.create_function("reg_domain", reg_domain, ["VARCHAR"], "VARCHAR", null_handling="special")
    return c


def stage_targets(a):
    OUT.mkdir(parents=True, exist_ok=True)
    c = con_()
    c.execute(f"ATTACH '{ROOT}/warehouse/atlas.duckdb' AS w (READ_ONLY)")
    c.execute("""CREATE TABLE t AS SELECT contact_id, company_id, first_name, last_name, full_name, company_name,
                   normalized_job_title, decision_maker_class, hq_state, company_domain, reg_domain(company_domain) AS rd
                 FROM w.contacts WHERE decision_maker_class IN ('owner','founder','c_suite') AND suppression_status = 'none'
                   AND country = 'US' AND company_domain IS NOT NULL""")
    fm = ",".join(f"'{x}'" for x in FREEMAIL)
    pl = ",".join(f"'{x}'" for x in PLATFORMS)
    c.execute(f"""CREATE TABLE d AS SELECT rd, count(DISTINCT company_id) n_companies FROM t WHERE rd IS NOT NULL
                  AND rd NOT IN ({fm}) AND rd NOT IN ({pl}) AND NOT regexp_matches(rd, '\\.(gov|mil)$') GROUP BY 1""")
    c.execute(f"COPY (SELECT * FROM d WHERE n_companies <= 3) TO '{OUT}/domains.parquet' (FORMAT PARQUET)")
    c.execute(f"COPY (SELECT t.* FROM t JOIN d USING (rd) WHERE n_companies <= 3) TO '{OUT}/targets.parquet' (FORMAT PARQUET)")
    r = c.execute(f"""SELECT (SELECT count(*) FROM t), (SELECT count(*) FROM read_parquet('{OUT}/targets.parquet')),
        (SELECT count(*) FROM read_parquet('{OUT}/domains.parquet')), (SELECT count(*) FROM d WHERE n_companies > 3),
        (SELECT sum(n_companies) FROM d WHERE n_companies > 3)""").fetchone()
    print(f"executives with a domain {r[0]:,}; kept {r[1]:,} on {r[2]:,} domains; "
          f"dropped {r[3]:,} shared domains covering {r[4]:,} companies")
    (OUT / "targets_stats.json").write_text(json.dumps(dict(zip(
        ["executives_with_domain", "targets", "domains", "shared_domains_dropped", "companies_on_shared_domains"], r))))


def stage_index(a):
    paths = [l.strip() for l in io.TextIOWrapper(gzip.GzipFile(fileobj=io.BytesIO(
        requests.get(f"{DATA}crawl-data/{a.crawl}/cc-index-table.paths.gz", timeout=120).content))) if "subset=warc/" in l]
    idx = OUT / "index" / a.crawl
    idx.mkdir(parents=True, exist_ok=True)
    c = con_()
    c.execute(f"CREATE TABLE dom AS SELECT rd FROM read_parquet('{OUT}/domains.parquet')")
    todo = [(i, p) for i, p in enumerate(paths) if not (idx / f"part{i:04d}.parquet").exists()]
    print(f"{len(paths)} index files, {len(todo)} to scan", flush=True)
    t0 = time.time()
    for n, (i, p) in enumerate(todo, 1):
        for attempt in range(6):
            try:
                tmp = idx / f"part{i:04d}.tmp"
                c.execute(f"""COPY (SELECT url_host_registered_domain AS rd, url, url_path, fetch_time, warc_filename,
                        warc_record_offset, warc_record_length
                      FROM read_parquet('{DATA}{p}') WHERE fetch_status = 200 AND content_mime_detected = 'text/html'
                        AND url_host_registered_domain IN (SELECT rd FROM dom)
                        AND (url_path IN ('/', '') OR regexp_matches(lower(url_path), '{PAGE_RE}')))
                    TO '{tmp}' (FORMAT PARQUET)""")
                tmp.rename(idx / f"part{i:04d}.parquet")
                break
            except Exception as e:  # network hiccup: back off and retry this file
                print(f"  file {i} attempt {attempt + 1}: {str(e)[:160]}", flush=True)
                time.sleep(20 * (attempt + 1))
        else:
            print(f"  file {i} skipped after 6 attempts; re-run to retry", flush=True)
        if n % 10 == 0:
            print(f"  {n}/{len(todo)} files, {time.time() - t0:.0f}s", flush=True)
    done = len(list(idx.glob("part*.parquet")))
    rows = c.execute(f"SELECT count(*), count(DISTINCT rd) FROM read_parquet('{idx}/part*.parquet')").fetchone()
    print(f"index: {done}/{len(paths)} files scanned; {rows[0]:,} candidate pages on {rows[1]:,} domains")


def page_score(path):
    p = (path or "/").lower()
    if re.search(r"(^|[/_.-])(our-?)?(team|leadership|staff|people|meet|providers?|doctors?|physicians?|dentists?|attorneys?|founders?|owners?|management|executives?|bios?)([/_.-]|$)", p):
        return 4
    if re.search(r"(about|our-?story|who-?we-?are)", p):
        return 3
    if "contact" in p:
        return 2
    return 1 if p in ("/", "") else 0


ENTITIES = (("%40", "@"), ("&#64;", "@"), ("&#x40;", "@"), ("&commat;", "@"), ("&#46;", "."), ("&#x2e;", "."), ("&period;", "."))


def extract(body):
    # cheap decoding of the usual ways an @ is hidden in HTML; full unescaping of every page was the bottleneck
    text = body
    for a, b in ENTITIES:
        if a in text:
            text = text.replace(a, b)
    found = {m.group(1).lower() + "@" + m.group(2).lower() for m in EMAIL_RE.finditer(text)} if "@" in text else set()
    low = text.lower()
    if "at]" in low or "at)" in low or "at}" in low:
        for m in OBFUSCATED_RE.finditer(text):
            dom = re.sub(r"\s*[\[\(\{]?\s*(dot|\.)\s*[\]\)\}]?\s*", ".", m.group(2), flags=re.I).lower()
            found.add(m.group(1).lower() + "@" + dom)
    return {e for e in found if e.rsplit(".", 1)[-1] not in BAD_TLD and ".." not in e}


def fetch_one(sess, row):
    rd, url, fname, off, ln, ftime = row
    for attempt in range(5):
        try:
            r = sess.get(DATA + fname, headers={"Range": f"bytes={off}-{off + ln - 1}"}, timeout=60)
            if r.status_code in (429, 500, 502, 503, 504):
                time.sleep(2 ** attempt * 3)
                continue
            r.raise_for_status()
            raw = gzip.decompress(r.content)
            body = raw.split(b"\r\n\r\n", 2)[-1].decode("utf-8", "replace")  # WARC header, HTTP header, body
            return [(rd, e, url, ftime) for e in extract(body) if reg_domain(e.split("@", 1)[1]) == rd], None
        except Exception as e:
            err = str(e)[:200]
            time.sleep(2 ** attempt)
    return [], err


def stage_fetch(a):
    c = con_()
    idx = OUT / "index" / a.crawl
    pages_f = OUT / f"pages_{a.crawl}.parquet"
    if not pages_f.exists():
        c.create_function("page_score", page_score, ["VARCHAR"], "INTEGER", null_handling="special")
        c.execute(f"""CREATE TABLE pg AS SELECT * FROM read_parquet('{idx}/part*.parquet')
              WHERE rd IN (SELECT rd FROM read_parquet('{OUT}/domains.parquet'))
              QUALIFY row_number() OVER (PARTITION BY url ORDER BY fetch_time DESC) = 1""")
        c.execute(f"""DELETE FROM pg WHERE rd IN (SELECT rd FROM pg GROUP BY 1 HAVING count(*) > {MAX_PAGES_PER_DOMAIN_IN_INDEX})""")
        c.execute(f"""COPY (SELECT rd, url, warc_filename, warc_record_offset, warc_record_length, fetch_time::DATE AS fetched
              FROM (SELECT *, page_score(url_path) AS s FROM pg)
              QUALIFY row_number() OVER (PARTITION BY rd ORDER BY s DESC, length(url), url) <= {a.pages_per_domain})
            TO '{pages_f}' (FORMAT PARQUET)""")
    rows = c.execute(f"SELECT rd, url, warc_filename, warc_record_offset, warc_record_length, fetched FROM read_parquet('{pages_f}') ORDER BY url").fetchall()
    bdir = OUT / "found" / a.crawl
    bdir.mkdir(parents=True, exist_ok=True)
    B = 5000
    batches = [(i, rows[i * B:(i + 1) * B]) for i in range((len(rows) + B - 1) // B)]
    k, n_shards = (int(x) for x in a.shard.split("/"))
    todo = [(i, b) for i, b in batches if i % n_shards == k and not (bdir / f"batch{i:05d}.json").exists()]
    print(f"{len(rows):,} pages in {len(batches)} batches, {len(todo)} to fetch", flush=True)
    sess = requests.Session()
    sess.headers["User-Agent"] = "atlas-data-intelligence/1.0 (business-contact research; Common Crawl range reads)"
    t0 = time.time()
    for n, (i, b) in enumerate(todo, 1):
        out, errs = [], 0
        with ThreadPoolExecutor(a.workers) as ex:
            for f in as_completed([ex.submit(fetch_one, sess, r) for r in b]):
                res, err = f.result()
                out += res
                errs += err is not None
        (bdir / f"batch{i:05d}.tmp").write_text(json.dumps({"pages": len(b), "errors": errs, "found": [
            [rd, e, u, str(ft)] for rd, e, u, ft in out]}))
        (bdir / f"batch{i:05d}.tmp").rename(bdir / f"batch{i:05d}.json")
        if n % 5 == 0 or n == len(todo):
            print(f"  batch {n}/{len(todo)}: {time.time() - t0:.0f}s, last batch {len(out)} addresses, {errs} errors", flush=True)


def local_patterns(fn, ln):
    f = re.sub(r"[^a-z]", "", (fn or "").lower().split(" ")[0] if fn else "")
    l = re.sub(r"[^a-z]", "", (ln or "").lower().replace(" ", "").split("-")[0] if ln else "")
    if len(f) < 2 or len(l) < 2:
        return {}, f, l
    full = {f + l, f"{f}.{l}", f"{f}_{l}", f"{f}-{l}", f[0] + l, f"{f[0]}.{l}", f"{f[0]}_{l}", f + l[0], f"{f}.{l[0]}",
            l + f, f"{l}.{f}", f"{l}_{f}", l + f[0], f"{l}.{f[0]}", "dr" + l, f"dr.{l}", "dr" + f, f"dr.{f}"}
    return {p: "name_match" for p in full}, f, l


def stage_match(a):
    c = con_()
    rows = []
    for p in sorted((OUT / "found" / a.crawl).glob("batch*.json")):
        rows += json.loads(p.read_text())["found"]
    c.execute("CREATE TABLE f (rd VARCHAR, email VARCHAR, url VARCHAR, fetched VARCHAR)")
    c.executemany("INSERT INTO f VALUES (?,?,?,?)", rows)
    c.execute("""CREATE TABLE fe AS SELECT rd, email, split_part(email, '@', 1) AS lp, min(url) AS url, max(fetched) AS fetched,
                   count(DISTINCT url) AS n_pages FROM f GROUP BY ALL""")
    tg = c.execute(f"SELECT contact_id, company_id, first_name, last_name, rd FROM read_parquet('{OUT}/targets.parquet')").fetchall()
    emails = {}
    for rd, email, lp, url, fetched, n_pages in c.execute("SELECT rd, email, lp, url, fetched, n_pages FROM fe").fetchall():
        emails.setdefault(rd, []).append((email, lp.lower(), url, fetched, n_pages))
    by_dom = {}
    for t in tg:
        by_dom.setdefault(t[4], []).append(t)
    person, company = [], []
    for rd, people in by_dom.items():
        em = emails.get(rd)
        if not em:
            continue
        firsts, lasts, pats = {}, {}, []
        for cid, coid, fn, ln, _ in people:
            p, f, l = local_patterns(fn, ln)
            pats.append((cid, p, f, l))
            firsts[f] = firsts.get(f, 0) + 1
            lasts[l] = lasts.get(l, 0) + 1
        claims = {}
        for email, lp, url, fetched, n_pages in em:
            for cid, p, f, l in pats:
                if lp in p:
                    claims.setdefault(email, []).append((cid, "name_match", url, fetched, n_pages))
                elif lp == l and lasts.get(l) == 1 and len(l) >= 3 and p:
                    claims.setdefault(email, []).append((cid, "last_name_only", url, fetched, n_pages))
                elif lp == f and firsts.get(f) == 1 and len(f) >= 3 and p:
                    claims.setdefault(email, []).append((cid, "first_name_only", url, fetched, n_pages))
        for email, cl in claims.items():
            if len({x[0] for x in cl}) == 1:  # an address that fits two executives is not attached to either
                cid, mt, url, fetched, n_pages = cl[0]
                person.append((cid, email, mt, url, fetched, n_pages))
        role = sorted([e for e in em if e[1] in ROLE],
                      key=lambda e: ROLE_PRIORITY.index(e[1]) if e[1] in ROLE_PRIORITY else 99)
        if role:
            for coid in {p[1] for p in people}:
                company.append((coid, role[0][0], role[0][2], role[0][3]))
    c.execute("CREATE TABLE pm (contact_id VARCHAR, email VARCHAR, match_type VARCHAR, source_url VARCHAR, fetched VARCHAR, n_pages INT)")
    c.executemany("INSERT INTO pm VALUES (?,?,?,?,?,?)", person)
    # one address per person: name match over first-name-only, then most pages
    c.execute("""CREATE TABLE pm1 AS SELECT * FROM pm QUALIFY row_number() OVER (PARTITION BY contact_id
                   ORDER BY match_type = 'name_match' DESC, n_pages DESC, email) = 1""")
    c.execute("CREATE TABLE cm (company_id VARCHAR, company_email VARCHAR, source_url VARCHAR, fetched VARCHAR)")
    c.executemany("INSERT INTO cm VALUES (?,?,?,?)", company)
    src = f"company_website_via_commoncrawl:{a.crawl}"
    c.execute(f"""COPY (SELECT t.contact_id, t.company_id, t.full_name, t.first_name, t.last_name, t.normalized_job_title,
            t.decision_maker_class, t.company_name, t.company_domain, t.hq_state, pm1.email AS business_email,
            pm1.match_type AS email_match_type, '{src}' AS email_source, pm1.source_url AS email_source_url,
            pm1.fetched::DATE AS email_seen_date, 'not_checked' AS email_verification_status, DATE '{TODAY}' AS date_acquired
          FROM pm1 JOIN read_parquet('{OUT}/targets.parquet') t USING (contact_id)) TO '{OUT}/executive_emails.parquet' (FORMAT PARQUET)""")
    c.execute(f"""COPY (SELECT DISTINCT company_id, company_email, '{src}' AS email_source, source_url AS email_source_url,
            fetched::DATE AS email_seen_date, DATE '{TODAY}' AS date_acquired FROM cm) TO '{OUT}/company_emails.parquet' (FORMAT PARQUET)""")
    r = c.execute(f"""SELECT (SELECT count(*) FROM fe), (SELECT count(DISTINCT rd) FROM fe),
        (SELECT count(*) FROM read_parquet('{OUT}/executive_emails.parquet')),
        (SELECT count(*) FILTER (WHERE email_match_type = 'name_match') FROM read_parquet('{OUT}/executive_emails.parquet')),
        (SELECT count(*) FROM read_parquet('{OUT}/company_emails.parquet'))""").fetchone()
    stats = dict(zip(["addresses_on_company_domains", "domains_with_addresses", "executives_with_email",
                      "executives_name_match", "companies_with_role_inbox"], r))
    print(stats)
    log_processing(OUT / "executive_emails.parquet", r[2], {"crawl": a.crawl, **stats})


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("stage", choices=["targets", "index", "fetch", "match", "all"])
    ap.add_argument("--crawl", default="CC-MAIN-2026-47")
    ap.add_argument("--workers", type=int, default=16)
    ap.add_argument("--pages-per-domain", type=int, default=6)
    ap.add_argument("--shard", default="0/1", help="k/N: this process fetches batches where batch %% N == k")
    a = ap.parse_args()
    for s in (["targets", "index", "fetch", "match"] if a.stage == "all" else [a.stage]):
        globals()["stage_" + s](a)
