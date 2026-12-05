// Email verification through the self-hosted Reacher instance (https://github.com/reacherhq/check-if-email-exists).
//
// Server-side only. The x-reacher-secret value is read from REACHER_SECRET or from the VPS configuration file
// (REACHER_ENV_FILE, default /opt/atlas-reacher/.env). It is never returned by any API, written to the data file,
// or logged.
//
// Deliverability classes (and the warehouse status each maps to):
//   deliverable    is_reachable = safe: the mailbox exists and the domain is not catch-all    -> verified
//   undeliverable  is_reachable = invalid, bad syntax, no MX, disabled mailbox               -> invalid
//   catch_all      the domain accepts every address, so this mailbox cannot be confirmed      -> catch-all
//   risky          role account, disposable domain or full inbox                              -> risky
//   unknown        the server did not answer conclusively (greylisting, timeout, block)       -> unknown (retried)
// Deliverability is not proof that the person still works there.

import fs from "fs";
import path from "path";
import { fileURLToPath } from "url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const dataPath = path.resolve(__dirname, "..", "data", "email-verification.json");

const SECRET_KEYS = ["REACHER_SECRET", "RCH__HEADER_SECRET", "RCH_HEADER_SECRET", "HEADER_SECRET", "X_REACHER_SECRET"];
const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/;
const RETRYABLE_HTTP = new Set([408, 425, 429, 500, 502, 503, 504]);

function num(name, fallback) {
  const v = Number(process.env[name]);
  return Number.isFinite(v) && v > 0 ? v : fallback;
}

export function reacherSettings() {
  return {
    baseUrl: (process.env.REACHER_URL || "https://reacher.srv1564920.hstgr.cloud").replace(/\/+$/, ""),
    envFile: process.env.REACHER_ENV_FILE || "/opt/atlas-reacher/.env",
    timeoutMs: num("REACHER_TIMEOUT_MS", 90_000),
    maxAttempts: num("REACHER_MAX_ATTEMPTS", 4),          // per call, for network errors and 429/5xx
    concurrency: num("REACHER_CONCURRENCY", 4),
    cacheDays: num("REACHER_CACHE_DAYS", 30),
    unknownRetries: num("REACHER_UNKNOWN_RETRIES", 2),     // extra passes for inconclusive results
    unknownRetryDelayMs: num("REACHER_UNKNOWN_RETRY_DELAY_MS", 15 * 60_000),
    maxBulk: num("REACHER_MAX_BULK", 20_000)
  };
}

// ── secret ───────────────────────────────────────────────────────────────────────────────────────────
let cachedSecret = null;

function readEnvFileValue(filePath, keys) {
  try {
    const text = fs.readFileSync(filePath, "utf8");
    const values = {};
    for (const line of text.split(/\r?\n/)) {
      const m = line.match(/^\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*)\s*$/);
      if (m) values[m[1]] = m[2].replace(/^(['"])(.*)\1$/, "$2");
    }
    const wanted = process.env.REACHER_SECRET_KEY ? [process.env.REACHER_SECRET_KEY] : keys;
    for (const k of wanted) if (values[k]) return { value: values[k], source: `vps_env_file:${k}` };
  } catch {
    // file absent or unreadable: the caller reports "not configured"
  }
  return null;
}

function resolveSecret() {
  if (cachedSecret) return cachedSecret;
  if (process.env.REACHER_SECRET) {
    cachedSecret = { value: process.env.REACHER_SECRET, source: "env:REACHER_SECRET" };
  } else {
    cachedSecret = readEnvFileValue(reacherSettings().envFile, SECRET_KEYS);
  }
  return cachedSecret;
}

// ── persistence ──────────────────────────────────────────────────────────────────────────────────────
function loadData() {
  try {
    const parsed = JSON.parse(fs.readFileSync(dataPath, "utf8"));
    return { results: parsed.results || {}, jobs: parsed.jobs || [] };
  } catch {
    return { results: {}, jobs: [] };
  }
}
const data = loadData();
let dirty = 0;

function persist(force = false) {
  dirty += 1;
  if (!force && dirty < 25) return;
  dirty = 0;
  fs.mkdirSync(path.dirname(dataPath), { recursive: true });
  const tmp = `${dataPath}.tmp`;
  fs.writeFileSync(tmp, JSON.stringify(data));
  fs.renameSync(tmp, dataPath);
}

// ── classification ───────────────────────────────────────────────────────────────────────────────────
export function classifyReacherResult(r) {
  const smtp = r?.smtp || {};
  const misc = r?.misc || {};
  const mx = r?.mx || {};
  const syntax = r?.syntax || {};
  const details = {
    isReachable: r?.is_reachable ?? null,
    catchAll: smtp.is_catch_all ?? null,
    deliverableSmtp: smtp.is_deliverable ?? null,
    disabled: smtp.is_disabled ?? null,
    fullInbox: smtp.has_full_inbox ?? null,
    canConnectSmtp: smtp.can_connect_smtp ?? null,
    roleAccount: misc.is_role_account ?? null,
    disposable: misc.is_disposable ?? null,
    mxAcceptsMail: mx.accepts_mail ?? null,
    validSyntax: syntax.is_valid_syntax ?? null,
    suggestion: syntax.suggestion || null
  };
  let deliverability;
  let reason;
  switch (details.isReachable) {
    case "safe":
      deliverability = "deliverable";
      reason = "mailbox exists";
      break;
    case "invalid":
      deliverability = "undeliverable";
      reason = details.validSyntax === false ? "invalid syntax"
        : details.mxAcceptsMail === false ? "domain does not accept mail"
        : details.disabled ? "mailbox disabled" : "mailbox does not exist";
      break;
    case "risky":
      if (details.catchAll) {
        deliverability = "catch_all";
        reason = "domain accepts every address";
      } else {
        deliverability = "risky";
        reason = [details.roleAccount && "role account", details.disposable && "disposable domain",
          details.fullInbox && "full inbox"].filter(Boolean).join(", ") || "risky";
      }
      break;
    default:
      // Reacher can still report catch-all when the overall verdict is unknown
      if (details.catchAll) {
        deliverability = "catch_all";
        reason = "domain accepts every address";
      } else {
        deliverability = "unknown";
        reason = details.canConnectSmtp === false ? "could not connect to the mail server" : "inconclusive SMTP answer";
      }
  }
  const status = { deliverable: "verified", undeliverable: "invalid", catch_all: "catch-all", risky: "risky", unknown: "unknown" }[deliverability];
  return { status, deliverability, reason, details };
}

// ── single check with retries ────────────────────────────────────────────────────────────────────────
const sleep = ms => new Promise(resolve => setTimeout(resolve, ms));

class ReacherError extends Error {
  constructor(message, { retryable = false, httpStatus = null, fatal = false } = {}) {
    super(message);
    this.retryable = retryable;
    this.fatal = fatal;
    this.httpStatus = httpStatus;
  }
}

async function callReacher(email) {
  const s = reacherSettings();
  const secret = resolveSecret();
  if (!secret) {
    throw new ReacherError(`Reacher secret not configured (set REACHER_SECRET or make ${s.envFile} readable by the server)`, { fatal: true });
  }
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), s.timeoutMs);
  let res;
  try {
    res = await fetch(`${s.baseUrl}/v0/check_email`, {
      method: "POST",
      headers: { "Content-Type": "application/json", "x-reacher-secret": secret.value },
      body: JSON.stringify({ to_email: email }),
      signal: controller.signal
    });
  } catch (err) {
    throw new ReacherError(err.name === "AbortError" ? `timeout after ${s.timeoutMs} ms` : `network error: ${err.message}`,
      { retryable: true });
  } finally {
    clearTimeout(timer);
  }
  if (res.status === 401 || res.status === 403) {
    throw new ReacherError("Reacher rejected the secret (HTTP " + res.status + ")", { httpStatus: res.status, fatal: true });
  }
  if (!res.ok) {
    const text = (await res.text().catch(() => "")).slice(0, 200);
    throw new ReacherError(`Reacher HTTP ${res.status}${text ? ": " + text : ""}`,
      { retryable: RETRYABLE_HTTP.has(res.status), httpStatus: res.status });
  }
  return res.json();
}

export async function checkEmailOnce(email) {
  const s = reacherSettings();
  let lastErr;
  for (let attempt = 1; attempt <= s.maxAttempts; attempt += 1) {
    try {
      return { raw: await callReacher(email), attempts: attempt };
    } catch (err) {
      lastErr = err;
      if (!err.retryable || attempt === s.maxAttempts) break;
      const backoff = Math.min(60_000, 2_000 * 2 ** (attempt - 1)) + Math.floor(Math.random() * 1_000);
      await sleep(backoff);
    }
  }
  lastErr.attempts = lastErr.retryable ? s.maxAttempts : 1;
  throw lastErr;
}

function normalizeEmail(email) {
  return String(email || "").trim().toLowerCase();
}

function isFresh(rec, cacheDays) {
  if (!rec || !rec.checkedAt || rec.deliverability === "unknown" || rec.deliverability === "error") return false;
  return Date.now() - Date.parse(rec.checkedAt) < cacheDays * 86_400_000;
}

function storeResult(email, outcome) {
  const prev = data.results[email];
  const rec = {
    email,
    ...outcome,
    checks: (prev?.checks || 0) + 1,
    firstCheckedAt: prev?.firstCheckedAt || outcome.checkedAt,
    history: [...(prev?.history || []), { at: outcome.checkedAt, deliverability: outcome.deliverability }].slice(-5)
  };
  data.results[email] = rec;
  persist();
  return rec;
}

// Verify one address. Returns the stored record (cached when fresh unless force).
export async function verifyEmail(rawEmail, { force = false } = {}) {
  const email = normalizeEmail(rawEmail);
  const s = reacherSettings();
  if (!EMAIL_RE.test(email)) {
    return storeResult(email, { status: "invalid", deliverability: "undeliverable", reason: "invalid syntax",
      details: { validSyntax: false }, attempts: 0, error: null, checkedAt: new Date().toISOString() });
  }
  const cached = data.results[email];
  if (!force && isFresh(cached, s.cacheDays)) return { ...cached, cached: true };
  try {
    const { raw, attempts } = await checkEmailOnce(email);
    return storeResult(email, { ...classifyReacherResult(raw), attempts, error: null, checkedAt: new Date().toISOString() });
  } catch (err) {
    if (err.fatal) throw err; // missing secret or rejected secret: a configuration problem, not a result
    // no conclusive answer after retries: tracked as unknown so a later pass retries it
    return storeResult(email, { status: "unknown", deliverability: "unknown", reason: "verification failed after retries",
      details: {}, attempts: err.attempts || 1, error: err.message, checkedAt: new Date().toISOString() });
  }
}

export function getVerification(rawEmail) {
  return data.results[normalizeEmail(rawEmail)] || null;
}

// ── bulk jobs ────────────────────────────────────────────────────────────────────────────────────────
const running = new Map(); // jobId -> { cancelled }

function interleaveByDomain(emails) {
  // spread addresses of the same domain apart so one mail server is not hit by several checks at once
  const groups = new Map();
  for (const e of emails) {
    const d = e.split("@")[1] || "";
    if (!groups.has(d)) groups.set(d, []);
    groups.get(d).push(e);
  }
  const lists = [...groups.values()];
  const out = [];
  for (let i = 0; out.length < emails.length; i += 1) {
    for (const l of lists) if (i < l.length) out.push(l[i]);
  }
  return out;
}

function jobSummary(job, withResults = false) {
  const counts = { deliverable: 0, undeliverable: 0, catch_all: 0, risky: 0, unknown: 0, pending: 0 };
  for (const e of job.emails) {
    const st = job.items[e];
    if (!st || st.state !== "done") counts.pending += 1;
    else counts[data.results[e]?.deliverability || "unknown"] += 1;
  }
  const { emails, items, ...rest } = job;
  const out = { ...rest, total: emails.length, processed: emails.length - counts.pending, counts };
  if (withResults) out.results = emails.map(e => ({ email: e, ...(items[e] || {}), result: data.results[e] || null }));
  return out;
}

export function createBulkJob(rawEmails, { force = false } = {}) {
  const s = reacherSettings();
  const emails = interleaveByDomain([...new Set((rawEmails || []).map(normalizeEmail).filter(Boolean))]);
  if (emails.length === 0) throw new Error("No email addresses given");
  if (emails.length > s.maxBulk) throw new Error(`At most ${s.maxBulk} addresses per job`);
  if (!resolveSecret()) throw new Error("Reacher secret not configured");
  const job = {
    id: `verify_${Date.now()}_${Math.random().toString(36).slice(2, 8)}`,
    state: "queued", force, createdAt: new Date().toISOString(), startedAt: null, finishedAt: null,
    pass: 1, nextPassAt: null, lastError: null, emails, items: {}
  };
  data.jobs.unshift(job);
  data.jobs = data.jobs.slice(0, 50);
  persist(true);
  runJob(job.id);
  return jobSummary(job);
}

async function runJob(jobId) {
  const job = data.jobs.find(j => j.id === jobId);
  if (!job || running.has(jobId)) return;
  const ctl = { cancelled: false };
  running.set(jobId, ctl);
  const s = reacherSettings();
  job.state = "running";
  job.startedAt = job.startedAt || new Date().toISOString();
  persist(true);
  try {
    const todo = job.emails.filter(e => job.items[e]?.state !== "done");
    let i = 0;
    const worker = async () => {
      while (!ctl.cancelled && i < todo.length) {
        const email = todo[i++];
        job.items[email] = { ...(job.items[email] || {}), state: "checking" };
        try {
          const rec = await verifyEmail(email, { force: job.force && job.pass === 1 });
          job.items[email] = { state: "done", deliverability: rec.deliverability, pass: job.pass };
        } catch (err) {
          // configuration/authentication problem: stop the job rather than burn through the list
          job.items[email] = { state: "pending" };
          job.lastError = err.message;
          ctl.cancelled = true;
          job.state = "failed";
        }
      }
    };
    await Promise.all(Array.from({ length: Math.min(s.concurrency, todo.length || 1) }, worker));
    if (job.state === "failed" || ctl.cancelled) {
      if (job.state !== "failed") job.state = "cancelled";
      job.finishedAt = new Date().toISOString();
      return;
    }
    // inconclusive answers (greylisting, timeouts) are retried in later passes
    const unknown = job.emails.filter(e => data.results[e]?.deliverability === "unknown");
    if (unknown.length && job.pass <= s.unknownRetries) {
      job.pass += 1;
      for (const e of unknown) job.items[e] = { state: "pending" };
      job.force = true;
      job.state = "waiting_retry";
      job.nextPassAt = new Date(Date.now() + s.unknownRetryDelayMs).toISOString();
      setTimeout(() => runJob(jobId), s.unknownRetryDelayMs).unref?.();
      return;
    }
    job.state = "completed";
    job.nextPassAt = null;
    job.finishedAt = new Date().toISOString();
  } finally {
    running.delete(jobId);
    persist(true);
  }
}

export function getBulkJob(jobId, { withResults = false } = {}) {
  const job = data.jobs.find(j => j.id === jobId);
  return job ? jobSummary(job, withResults) : null;
}

export function listBulkJobs() {
  return data.jobs.map(j => jobSummary(j));
}

export function cancelBulkJob(jobId) {
  const job = data.jobs.find(j => j.id === jobId);
  if (!job) return null;
  const ctl = running.get(jobId);
  if (ctl) ctl.cancelled = true;
  if (["queued", "waiting_retry"].includes(job.state)) {
    job.state = "cancelled";
    job.finishedAt = new Date().toISOString();
  }
  persist(true);
  return jobSummary(job);
}

// Resume jobs interrupted by a restart.
export function resumeBulkJobs() {
  for (const job of data.jobs) {
    if (job.state === "running" || job.state === "queued") {
      for (const e of job.emails) if (job.items[e]?.state === "checking") job.items[e] = { state: "pending" };
      runJob(job.id);
    } else if (job.state === "waiting_retry") {
      const wait = Math.max(0, Date.parse(job.nextPassAt || 0) - Date.now());
      setTimeout(() => runJob(job.id), wait).unref?.();
    }
  }
}

// Health without exposing the secret. probe=true sends one real check.
export async function reacherHealth({ probe = false, probeEmail } = {}) {
  const s = reacherSettings();
  const secret = resolveSecret();
  const out = {
    endpoint: `${s.baseUrl}/v0/check_email`,
    secretConfigured: Boolean(secret),
    secretSource: secret ? secret.source.replace(/:.*$/, "") : null,
    concurrency: s.concurrency,
    storedResults: Object.keys(data.results).length,
    activeJobs: data.jobs.filter(j => ["running", "queued", "waiting_retry"].includes(j.state)).length
  };
  const target = normalizeEmail(probeEmail || process.env.REACHER_PROBE_EMAIL || "");
  if (probe && secret && !target) out.probeError = "give probeEmail (or set REACHER_PROBE_EMAIL) to send a test check";
  if (probe && secret && target) {
    const started = Date.now();
    try {
      const { raw } = await checkEmailOnce(target);
      out.reachable = true;
      out.probe = { ms: Date.now() - started, ...classifyReacherResult(raw) };
    } catch (err) {
      out.reachable = false;
      out.probeError = err.message;
    }
  }
  return out;
}

export function flushVerificationData() {
  persist(true);
}
