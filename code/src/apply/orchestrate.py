"""P4 orchestrator: scrape -> P2 (zero LLM) -> select top N -> dedupe -> P1 (standard job_runner) -> archive ->
Excel (live only where config tracking.live_excel_write is on, else staged) -> mail_sync snapshot -> run summary.  Schema and CLI: docs/P4_ORCHESTRATOR.md.

    python -m apply.orchestrate [run] --n 10 [--dry-run | --fill-only | --submit] [--platforms workday]
    python -m apply.orchestrate excel-done <run_id> --tracker-rows 123-127 [--account-rows 42-43]
    python -m apply.orchestrate list

* Dry run (plan) is the default: no browser, no LLM, nothing opened or submitted.
* --fill-only runs P1 without Submit (real sites: may create ATS accounts / drafts; uses the LLM).
* --submit clicks Submit once per job through job_runner -> runner -> final_gate -> SubmitGuard (the only Submit path).
* Never applies twice: tracker + mail_sync snapshot (url key / job id / company+title), every earlier job dir with
  run/submit.attempted or a submit-mode job.json, and exclude_urls.txt files under the ledger roots.
  UNCONFIRMED is never retried. Captchas / the applicant-only questions are reported as pending_applicant.
* Never prints secrets: the Workday password file value, DEEPSEEK_API_KEY, the 公司账号 PW column.
"""
from __future__ import annotations

import argparse
import contextlib
import hashlib
import io
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import time
from datetime import date, datetime, timedelta
from pathlib import Path
from urllib.parse import quote
from zoneinfo import ZoneInfo

from . import config
from . import templates as tpl_mod

ET = ZoneInfo("America/New_York")
SCHEMA_VERSION = 1
REPO = config.repo_root()
DEFAULT_RUN_ROOT = config.path("p4_runs")
JOB_TIMEOUT_S = int(config.get("run", "job_timeout_s", 2400))

# job status enum (jobs.json "status")
SUBMITTED_AUTONOMOUS = "submitted_autonomous"
SUBMITTED_AFTER_FALLBACK = "submitted_after_fallback"
PENDING_APPLICANT = "pending_applicant"
UNCONFIRMED = "unconfirmed"
FAILED = "failed"
SKIPPED = "skipped"
PLANNED = "planned"      # dry run: selected, nothing opened
READY = "ready"          # --fill-only: every step filled, stopped before Submit
STATUSES = [SUBMITTED_AUTONOMOUS, SUBMITTED_AFTER_FALLBACK, PENDING_APPLICANT, UNCONFIRMED, FAILED, SKIPPED, PLANNED, READY]

# P2 template key -> (template PDF, role category, archive category). Built from config/templates.json only.
TEMPLATES = {t.p2_key: (str(t.pdf), t.role_category, t.archive_category) for t in tpl_mod.all_templates().values()}
_default_swe = tpl_mod.for_direction("SWE")
TEMPLATES.setdefault("SWE", (str(_default_swe.pdf), _default_swe.role_category, _default_swe.archive_category))

# selection review (ported from the trial 3/4 make_list.py). BLOCKING kinds skip the job; others are informational.
REVIEW_CHECKS = [
    ("visa", re.compile(r"u\.?s\.? citizens?(hip)? (is |are )?(required|only)|must be (a )?u\.?s\.? citizen|citizenship (is )?required|"
                        r"security clearance|secret clearance|green card|permanent resident|u\.?s\.? person|export control|\bitar\b|"
                        # an explicit CPT/OPT exclusion blocks; a plain "no sponsorship" does not (CPT internships, FORM_ANSWERS)
                        r"\b(not|no|without|ineligible|unable)\b[^.]{0,80}(\bcpt\b|/opt\b|\bopt/|stem opt)|"
                        r"(\bcpt\b|stem opt)[^.]{0,60}\b(not eligible|ineligible|do not apply|don't apply|cannot|will not)|"
                        r"(do not|don't) apply[^\n]{0,160}(\bcpt\b|\bopt\b|stem opt)", re.I)),
    ("season", re.compile(r"\b(fall|spring|winter) (20)?2[67]\b|(6|six)[- ]month (internship|co-?op|assignment)|january 2027|year-?round|"
                          r"part[- ]time during the (school|academic) year", re.I)),
    ("onsite", re.compile(r"\b(5|five) days (a week )?(in|on)[- ]?(the )?(office|site)|fully (in[- ]office|on-?site)|100% on-?site|"
                          r"must (be able to )?relocate|must be available to work on-?site|daily on-?site", re.I)),
]
BLOCKING_FLAGS = {"visa", "season", "seniority", "PM", "location", "duplicate"}
NONUS = re.compile(r"\b(uk|united kingdom|london|canada|toronto|vancouver|montreal|india|bangalore|bengaluru|hyderabad|germany|berlin|"
                   r"munich|ireland|dublin|singapore|china|shanghai|japan|tokyo|israel|tel aviv|poland|netherlands|amsterdam|france|paris|"
                   r"mexico|brazil|australia|sydney|spain|madrid|switzerland|zurich|taiwan|korea|alberta|ontario|quebec|british columbia|"
                   r"edmonton|calgary|ottawa)\b|, (AB|ON|QC|BC|MB|SK|NS)$", re.I)


def now_et() -> datetime:
    return datetime.now(ET)


def iso(dt: datetime | None = None) -> str:
    return (dt or now_et()).isoformat(timespec="seconds")


def slug(s: str, n: int = 40) -> str:
    return re.sub(r"[^a-z0-9]+", "-", (s or "").lower()).strip("-")[:n]


def safe_name(s: str) -> str:
    return re.sub(r'[\\/:*?"<>|]+', "-", s or "").strip()


def job_id(url: str, ats: str = "") -> str:
    """Posting id used in archive folder names (same as the trial 3/4 collect_batch.py)."""
    u = (url or "").rstrip("/")
    m = re.search(r"/jobs/(\d+)", u) if ats == "greenhouse" or "greenhouse" in u else None
    if m:
        return m.group(1)
    m = re.search(r"ashbyhq\.com/[^/]+/([0-9a-f-]{36})", u)
    if m:
        return m.group(1)
    m = re.search(r"_((?:[A-Za-z]*\d+_)?[A-Za-z0-9-]+?)(?:-\d)?(?:/apply)?(?:\?|$)", u)
    if m:
        return m.group(1)
    return hashlib.sha256(u.encode()).hexdigest()[:10]


def write_json(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    os.replace(tmp, path)


def _git_head() -> str:
    try:
        return subprocess.run(["git", "-C", str(REPO), "rev-parse", "--short", "HEAD"], capture_output=True, text=True,
                              timeout=10).stdout.strip()
    except Exception:  # noqa: BLE001
        return ""


def in_workday_maintenance(t: datetime | None = None) -> bool:
    """Workday's weekly maintenance: Saturday 02:00-05:00 ET."""
    t = (t or now_et()).astimezone(ET)
    return t.weekday() == 5 and 2 <= t.hour < 5


# ---------------------------------------------------------------- dedupe ledger
class Ledger:
    """Everything we must not open again: tracker rows, the mail_sync snapshot, earlier attempts."""

    def __init__(self, tracker: str = "", snapshot: str = "", roots: list[Path] | None = None, today: date | None = None,
                 attempts: str | Path | None = None):
        from .p2 import tracker_read as tr
        self.tr = tr
        self.today = today or date.today()
        self.rows: list[dict] = []   # {company, title, urls, date, src}
        if tracker and Path(tracker).exists():
            for rn, d in tr.rows(tracker).items():
                if rn < 6 or not (d.get("D") or "").strip() or (d.get("D") or "").strip().lower() in {"company", "none"}:
                    continue
                try:
                    dt = date(1899, 12, 30) + timedelta(days=int(float(d.get("G"))))
                except (TypeError, ValueError):
                    dt = None
                self.rows.append({"company": d.get("D") or "", "title": d.get("F") or "", "urls": tr._row_urls(d),
                                  "date": dt, "src": f"tracker row {rn}"})
        if snapshot and Path(snapshot).exists():
            for r in json.loads(Path(snapshot).read_text(encoding="utf-8")):
                urls = [u for u in (r.get("Q_link"), r.get("Q"), r.get("E_link"), r.get("E"), r.get("url"))
                        if isinstance(u, str) and u.startswith("http")]
                try:
                    dt = date.fromisoformat(r["app_date"]) if r.get("app_date") else None
                except ValueError:
                    dt = None
                self.rows.append({"company": r.get("company", ""), "title": r.get("title", ""), "urls": urls, "date": dt,
                                  "src": f"snapshot row {r.get('row')}"})
        self.attempted: dict[str, str] = {}  # url key -> where
        self.attempted_urls: list[str] = []
        self.attempted_ct: list[tuple[str, str, str]] = []   # (company, title, where) of earlier submit attempts
        if attempts:
            self._read_attempts(Path(attempts))
        for root in roots or []:
            self._scan(Path(root))

    def _read_attempts(self, path: Path) -> None:
        """.data/state/attempts.jsonl: one JSON object per line, kind exclude_list | submit_attempted."""
        if not path.exists():
            return
        for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            try:
                r = json.loads(line)
            except ValueError:
                continue
            if not isinstance(r, dict) or not r.get("url"):
                continue
            where = f"{path.name}:{n} ({r.get('kind', '')}{', ' + r['source'] if r.get('source') else ''})"
            self.add_attempt(r["url"], where)
            if r.get("kind") == "submit_attempted" and r.get("company") and r.get("title"):
                self.attempted_ct.append((r["company"], r["title"], where))

    def _key(self, url: str) -> str:
        return self.tr.apply_url_key(re.sub(r"#.*$", "", url or "").strip()) if url else ""

    def add_attempt(self, url: str, where: str) -> None:
        k = self._key(url)
        if k:
            self.attempted.setdefault(k, where)
            self.attempted_urls.append(url)

    def _scan(self, root: Path) -> None:
        if not root.exists():
            return
        for p in root.rglob("exclude_urls.txt"):   # trial-run lists (P4 writes p2_exclude_urls.txt, not scanned)
            for line in p.read_text(encoding="utf-8", errors="ignore").splitlines():
                if line.strip().startswith("http"):
                    self.add_attempt(line.strip(), str(p))
        for p in root.rglob("job.json"):
            try:
                j = json.loads(p.read_text(encoding="utf-8"))
            except Exception:  # noqa: BLE001
                continue
            if not isinstance(j, dict) or not j.get("url"):
                continue
            locked = (p.parent / "run" / "submit.attempted").exists()
            if j.get("submit") or locked:
                where = str(p.parent) + (" (submit.attempted)" if locked else " (submit run)")
                self.add_attempt(j["url"], where)
                if j.get("company") and j.get("title"):
                    self.attempted_ct.append((j["company"], j["title"], where))

    def duplicate(self, company: str, title: str, url: str) -> str:
        """Why this posting must not be opened ('' when it may)."""
        k = self._key(url)
        if k and k in self.attempted:
            return f"attempted before: {self.attempted[k]}"
        for c, t, where in self.attempted_ct:
            if company and title and self.tr.same_company(c, company) and self.tr.titles_same(t, title):
                return f"attempted before: {where} (same company+title)"
        ids = set(re.findall(r"[0-9a-f]{8}-[0-9a-f-]{27}|\d{7,}", url or ""))
        for r in self.rows:
            if k and any(self._key(u) == k for u in r["urls"]):
                return f"already in {r['src']} (same url key)"
            if ids and any(i in " ".join(r["urls"]) for i in ids):
                return f"already in {r['src']} (same job id)"
            if self.tr.same_company(r["company"], company) and self.tr.titles_same(r["title"], title):
                return f"already in {r['src']} (same company+title)"
        return ""

    def company_count_90d(self, company: str) -> int:
        cut = self.today - timedelta(days=90)
        seen = set()
        for r in self.rows:
            if self.tr.same_company(r["company"], company) and (r["date"] is None or r["date"] >= cut):
                seen.add((self.tr.norm(r["title"]), r["date"]))
        return len(seen)


# ---------------------------------------------------------------- selection
# Term that starts before May in the title, e.g. "(Jan - June 2027)", "Spring 2027", "Winter/Spring".
OFF_CYCLE_TITLE = re.compile(r"\b(jan(uary)?|feb(ruary)?|mar(ch)?|apr(il)?)\.?\s*(-|–|to|through)\s*\w+|\b(spring|winter)\s*(20\d\d)?\b", re.I)


def review_flags(c: dict, jd_text: str = "") -> list[str]:
    title = c.get("role") or c.get("title") or ""
    text = " ".join([title, jd_text or ""])
    flags = []
    for kind, rx in REVIEW_CHECKS:
        m = rx.search(text)
        if kind == "season" and re.search(r"co-?op", title, re.I):
            m = re.search(r"co-?op", title, re.I)
        if m:
            i = m.start()
            flags.append(f"{kind}: '{m.group(0)}' …{text[max(0, i - 60): i + 80].replace(chr(10), ' ').strip()}…")
    off = OFF_CYCLE_TITLE.search(title)
    if off and not any(f.startswith("season:") for f in flags):
        flags.append(f"season: off-cycle term in title '{off.group(0)}' (earliest start May 2027)")
    if re.search(r"\b(senior|staff|principal|lead)\b", title, re.I) or re.search(
            r"ph\.?d\.? (students?|candidates?) (only|currently)|graduate students only|master'?s (degree )?(students?|program) only|"
            r"currently (enrolled|pursuing) (in )?a (master|ph\.?d)", text, re.I):
        flags.append("seniority: graduate-only or senior title")
    if re.search(r"\bproduct manag|\bprogram manag|\bproject manag|\bAPM\b", title, re.I):
        flags.append("PM: product/program/project manager title")
    loc = c.get("location", "") or ""
    if NONUS.search(loc) and not re.search(r"united states|\busa?\b", loc, re.I):
        flags.append(f"location: non-US? ({loc})")
    for f in c.get("flags", []) or []:
        flags.append(f"p2: {f}")
    return flags


def blocking(flags: list[str], allow: set[str]) -> list[str]:
    return [f for f in flags if f.split(":")[0] in BLOCKING_FLAGS - allow]


def append_attempt(path: Path, rec: dict) -> None:
    """Append one record to the dedupe ledger (.data/state/attempts.jsonl)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(dict({"schema": 1}, **rec), ensure_ascii=False) + "\n")


def resolve_resume(c: dict, templates_dir: Path | None = None) -> tuple[str, str, str]:
    """(pdf path, role category, archive category). Uses P2's template_pdf when it exists on this machine.
    templates_dir: legacy layout only (old <dir>/<rel> resolution); None = config/templates.json paths."""
    key = c.get("template_key") or c.get("template") or ""
    rel, cat, adir = TEMPLATES.get(key) or TEMPLATES.get({"SWE": "SWE_2028", "AI": "AI", "DATA": "General Data"}.get(
        c.get("direction", ""), "General Data"))
    pdf = c.get("template_pdf") or ""
    if not (pdf and Path(pdf).exists()):
        pdf = rel if Path(rel).is_absolute() or templates_dir is None else str(Path(templates_dir) / rel)
    return pdf, cat, adir


def select(ranked: list[dict], ledger: Ledger, n: int, platforms: set[str] | None, allow_flags: set[str],
           jd_lookup, directions: set[str] | None = None) -> list[dict]:
    """Walk P2's ranked list; returns job records (selected ones first get seq 1..n; the rest are skipped with a reason).
    Only candidates actually looked at are returned (stop once n are selected)."""
    out, taken_company = [], {}
    seen_titles = set()
    for c in ranked:
        if sum(1 for j in out if j["selected"]) >= n:
            break
        rec = {"rank": c.get("rank"), "company": c.get("company", ""), "title": c.get("role", ""), "url": c.get("url", ""),
               "platform": c.get("ats", ""), "location": c.get("location", ""), "rank_score": c.get("rank_score"),
               "fit_score": c.get("score"), "posted": c.get("listed_age", ""), "template": c.get("template_key", ""),
               "grad_year_on_resume": c.get("grad_year_on_resume"), "pay": c.get("pay", ""),
               "direction": c.get("direction", ""), "selected": False, "status": SKIPPED, "reason": ""}
        rec["review_flags"] = review_flags(c, jd_lookup(rec["url"]))
        why = ""
        if platforms and rec["platform"] not in platforms:
            why = f"platform {rec['platform']} not in --platforms"
        if not why and directions and rec["direction"].lower() not in directions:
            why = f"direction {rec['direction'] or '?'} not in --directions"
        if not why:
            why = ledger.duplicate(rec["company"], rec["title"], rec["url"])
        key = (ledger.tr.company_key(rec["company"]), ledger.tr.norm(rec["title"]))
        if not why and key in seen_titles:
            why = "duplicate: same company+title as a higher-ranked posting in this run"
        if not why:
            used = ledger.company_count_90d(rec["company"]) + taken_company.get(ledger.tr.company_key(rec["company"]), 0)
            if used >= 2:
                why = f"company cap: {used} applications in 90 days (max 2)"
        if not why:
            bad = blocking(rec["review_flags"], allow_flags)
            if bad:
                why = "review flag: " + "; ".join(bad)[:300]
        if why:
            rec["reason"] = why
        else:
            rec["selected"] = True
            rec["status"] = PLANNED
            taken_company[ledger.tr.company_key(rec["company"])] = taken_company.get(ledger.tr.company_key(rec["company"]), 0) + 1
            seen_titles.add(key)
        out.append(rec)
    seq = 0
    for r in out:
        if r["selected"]:
            seq += 1
            r["seq"] = seq
    return out


# ---------------------------------------------------------------- P1 result -> job record
def classify(result: dict | None, metrics: dict | None, rc: int | None) -> tuple[str, str]:
    """(status enum, reason) from the job_runner outputs."""
    if rc == 2 and not result:
        return SKIPPED, "job_runner refused (submit lock or tracker duplicate)"
    if not result:
        return FAILED, f"no result.json (exit code {rc})"
    st, reason = result.get("status", ""), result.get("reason", "") or ""
    if st == "SUBMITTED":
        sf = (metrics or {}).get("stuck_fallback") or {}
        used = int(sf.get("uses") or 0) or len(result.get("stuck_fallback") or [])
        return (SUBMITTED_AFTER_FALLBACK if used else SUBMITTED_AUTONOMOUS), ""
    if st == "UNCONFIRMED":
        return UNCONFIRMED, reason or "Submit clicked once, no confirmation page or receipt email; never retried"
    if st in ("PENDING", "CAPTCHA", "LOGIN_REQUIRED"):
        return PENDING_APPLICANT, reason
    if st == "READY_TO_SUBMIT":
        return READY, reason
    return FAILED, reason or st


def pending_items(result: dict | None, status: str, job_dir: Path) -> list[dict]:
    """the applicant-facing items: {kind, question, reason, page, required, screenshot}."""
    if not result:
        return []
    st = result.get("status", "")
    shots = sorted(str(p) for p in (job_dir / "run").glob("pending-step*.png")) if (job_dir / "run").exists() else []
    shot = result.get("screenshot") or (shots[-1] if shots else "")
    items = []
    if st == "CAPTCHA":
        items.append({"kind": "captcha", "question": "", "reason": result.get("reason", ""), "page": None, "required": True,
                      "screenshot": shot})
    elif st == "LOGIN_REQUIRED":
        items.append({"kind": "login", "question": "", "reason": result.get("reason", ""), "page": None, "required": True,
                      "screenshot": shot})
    elif status == UNCONFIRMED:
        items.append({"kind": "unconfirmed", "question": "", "reason": result.get("reason", "") or
                      "Submit clicked, no confirmation; check Candidate Home / mail. Never resubmit.", "page": None,
                      "required": True, "screenshot": shot})
    for p in result.get("pending_items") or []:
        items.append({"kind": "question", "question": p.get("field", ""), "reason": p.get("reason", ""),
                      "page": p.get("page"), "required": p.get("required"), "screenshot": shot})
    return items


def llm_usage(metrics: dict | None) -> dict:
    m = metrics or {}
    prev = m.get("previous_runs") or []
    t = m.get("tokens") or {}
    cost = m.get("est_cost_usd")
    return {"requests": int(m.get("llm_requests") or 0), "est_cost_usd": cost if cost is not None else 0.0,
            "input_tokens": int(t.get("input") or 0), "cached_input_tokens": int(t.get("cached_input") or 0),
            "output_tokens": int(t.get("output") or 0), "model": m.get("model", ""), "attempts": 1 + len(prev)}


def folder_name(company: str) -> str:
    """'Garda Capital Partners' -> 'Garda-Capital-Partners' (same style as the migrated applications/ folders)."""
    s = re.sub(r'[\\/:*?"<>|,&\'()]+', " ", company or "").strip()
    return re.sub(r"\s+", "-", s) or "Company"


def jd_record(url: str, cache_dir: Path | None, fetch: bool = True) -> dict | None:
    """JD for a posting: P2's jd_cache entry with this apply_url (any file), else a fresh read-only fetch."""
    from .p2 import tracker_read as tr
    key = tr.apply_url_key(url or "")
    if cache_dir and Path(cache_dir).exists():
        for p in Path(cache_dir).glob("*.json"):
            try:
                d = json.loads(p.read_text(encoding="utf-8"))
            except Exception:  # noqa: BLE001
                continue
            if d.get("jd") and (d.get("apply_url") == url or (key and tr.apply_url_key(d.get("apply_url", "")) == key)):
                return dict(d, _source=f"jd_cache/{p.name}")
    if fetch:
        try:
            from .p2 import jd_fetch
            d = jd_fetch.fetch(url)
            if d.get("jd"):
                return dict(d, _source="fetched at archive time")
        except Exception:  # noqa: BLE001
            return None
    return None


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def archive_submitted(job: dict, result: dict, job_dir: Path, archive: Path, jd: dict | None = None) -> dict:
    """One folder per submitted application (rules/WORKFLOW.md §5), staged under
    <archive>/applications/<YYYY>/<YYYY-MM-DD>_<Company>_<job id>/: the uploaded resume, the confirmation (screenshot or
    receipt email), jd.txt (first lines: URL + fetch date) and meta.json. p4_excel.copy_archive puts it at
    <data root>/applications/... on the machine that owns the data, where the tracker's ../applications/... links resolve.
    Returns {tracker_row, resume_archive, confirmation_archive, application_folder, jd_rel}."""
    jid = job_id(job["url"], job["platform"])
    when = (result.get("submit_clicked_at") or "")[:10] or now_et().date().isoformat()
    rel_folder = Path("applications") / when[:4] / f"{when}_{folder_name(job['company'])}_{safe_name(jid)}"
    folder = archive / rel_folder
    folder.mkdir(parents=True, exist_ok=True)
    files = {}
    from .applicant import load as _load_applicant
    resume_name = _load_applicant().archive_resume_name
    shutil.copy2(job["resume_pdf"], folder / resume_name)
    files["resume"] = resume_name
    shot = None
    if result.get("screenshot") and Path(result["screenshot"]).exists():
        shot = folder / "submission-confirmation.png"
        shutil.copy2(result["screenshot"], shot)
    elif (job_dir / "run" / "receipt-email.txt").exists():
        shot = folder / "receipt-email.txt"
        shutil.copy2(job_dir / "run" / "receipt-email.txt", shot)
    if shot:
        files["confirmation"] = shot.name
    jd_saved = bool(jd and jd.get("jd"))
    if jd_saved:
        fetched = jd.get("fetched_at") or iso()
        (folder / "jd.txt").write_text(f"URL: {jd.get('apply_url') or job['url']}\nFetched: {fetched} ({jd.get('_source', '')})\n"
                                       f"Title: {jd.get('title') or job['title']}\n\n{jd['jd'].strip()}\n", encoding="utf-8")
        files["jd"] = "jd.txt"
    rel = lambda p: "../" + "/".join(quote(x, safe="()") for x in p.relative_to(archive).parts)  # noqa: E731
    meta = {"schema": 1, "tracker_row": None, "company": job["company"], "title": job["title"], "applied_date": when,
            "job_id": jid, "platform": job["platform"], "url": job["url"],
            "submitted_at": result.get("submit_clicked_at", ""), "confirmation_text": (result.get("confirmation_text") or "")[:300],
            "template": job.get("template", ""), "run": {"job_key": job.get("job_key", ""), "job_dir": str(job_dir)},
            "files": sorted(files.values()), "sha256": {n: _sha(folder / n) for n in files.values()},
            "jd_saved": jd_saved, "jd_source": (jd or {}).get("_source", "") if jd_saved else ""}
    write_json(folder / "meta.json", meta)
    conf = (result.get("confirmation_text") or "").strip()
    plat = (job["platform"] or "ATS").capitalize()
    note = f'{plat} confirmed: "{conf}"' if conf else f"{plat}: submitted (receipt email)"
    jd_rel = rel(folder / "jd.txt") if jd_saved else ""
    row = {"company": job["company"], "url": job["url"], "role": job["title"], "status": "Applied", "note": note,
           "resume_rel": rel(folder / resume_name), "shot_rel": rel(shot) if shot else "", "jd_rel": jd_rel,
           "submitted_at": result.get("submit_clicked_at", ""), "job_key": job["job_key"]}
    return {"tracker_row": row, "resume_archive": str(folder / resume_name),
            "confirmation_archive": str(shot) if shot else "", "application_folder": rel_folder.as_posix(),
            "jd_rel": jd_rel}


def account_rows(job_dir: Path) -> list[dict]:
    """New ATS accounts from account.json. Never contains a password value (only where it is kept)."""
    p = job_dir / "account.json"
    if not p.exists():
        return []
    out = []
    for a in json.loads(p.read_text(encoding="utf-8")):
        out.append({"company": re.sub(r"\s*\(ATS\)$", "", a.get("company", "")).strip(), "email": a.get("email", ""),
                    "password_source": a.get("source", ""), "password_file": a.get("password_file", "")})
    return out


# ---------------------------------------------------------------- the run
class Run:
    def __init__(self, a: argparse.Namespace):
        self.a = a
        self.mode = "submit" if a.submit else ("fill" if a.fill_only else "plan")
        self.t0 = time.time()
        stamp = now_et().strftime("%Y%m%d-%H%M%S")
        self.run_id = f"{stamp}-{self.mode}"
        self.root = Path(a.run_root)
        self.dir = self.root / self.run_id
        self.dir.mkdir(parents=True, exist_ok=True)
        self.jobs: list[dict] = []
        self.run = {
            "schema_version": SCHEMA_VERSION, "run_id": self.run_id, "mode": self.mode, "status": "running",
            "started_at": iso(), "ended_at": None, "duration_s": None, "host": socket.gethostname(), "git_head": _git_head(),
            "run_dir": str(self.dir),
            "config": {"n": a.n, "platforms": sorted(self._platforms() or []), "max_age_days": a.max_age_days,
                       "p2_top": a.p2_top, "max_fetch": a.max_fetch, "per_company": 2, "feeds": a.feeds or None,
                       "scraper_root": str(a.scraper_root), "tracker": a.tracker, "tracker_snapshot": a.snapshot,
                       "templates_dir": str(a.templates_dir), "all_info": str(a.all_info), "ledger_roots": a.ledger_root,
                       "attempts": getattr(a, "attempts", ""),
                       "allow_flags": sorted(self._allow()), "llm_backend": str(config.get("llm", "backend", "deepseek")),
                       "llm_model": str(config.get("llm", "openai_model" if str(config.get("llm", "backend", "deepseek")).lower() == "openai" else "deepseek_model", "")),
                       "headless": a.headless,
                       "job_timeout_s": a.job_timeout},
            "phases": {}, "counts": {}, "cost": {}, "pending_for_applicant": [], "excel": {}, "snapshot": {}, "error": None,
            "outputs": {"run_json": str(self.dir / "run.json"), "jobs_json": str(self.dir / "jobs.json"),
                        "summary_md": str(self.dir / "summary.md"), "index": str(self.root / "index.jsonl")},
        }
        self.save()

    def _platforms(self):
        return {p.strip().lower() for p in (self.a.platforms or "").split(",") if p.strip()} or None

    def _allow(self):
        return {p.strip() for p in (self.a.allow_flags or "").split(",") if p.strip()}

    def save(self) -> None:
        write_json(self.dir / "run.json", self.run)
        write_json(self.dir / "jobs.json", {"schema_version": SCHEMA_VERSION, "run_id": self.run_id, "jobs": self.jobs})

    @contextlib.contextmanager
    def phase(self, name: str):
        ph = {"status": "running", "started_at": iso()}
        self.run["phases"][name] = ph
        self.save()
        t = time.time()
        try:
            yield ph
            if ph["status"] == "running":
                ph["status"] = "ok"
        except Exception as e:
            ph["status"] = "error"
            ph["error"] = f"{type(e).__name__}: {str(e)[:300]}"
            raise
        finally:
            ph["duration_s"] = round(time.time() - t, 1)
            self.save()

    # -- 1. scrape
    def scrape(self) -> Path:
        out = self.dir / "feed_jobs.json"
        with self.phase("scrape") as ph:
            if self.a.feeds:
                rows = json.loads(Path(self.a.feeds).read_text(encoding="utf-8"))
                ph.update(source="--feeds " + self.a.feeds)
            else:
                rows, stats = scrape_feeds(Path(self.a.scraper_root))
                ph.update(source="scraper", sources=stats)
                if not rows:
                    raise RuntimeError("scraper returned no rows")
            from .p2.rank import freshness_days
            win = []
            for r in rows:
                d = r.get("age_days", freshness_days(r.get("listed_age", "")))
                r["age_days"] = d
                if not r.get("closed") and d is not None and d <= self.a.max_age_days:
                    win.append(r)
            led = self.ledger()   # drop earlier attempts / tracker rows before P2 spends ranked slots on them
            keep = [r for r in win if not led.duplicate(r.get("company", ""), r.get("title", ""), r.get("apply_url", ""))]
            write_json(out, keep)
            ph.update(rows=len(rows), in_window=len(win), after_ledger=len(keep))
        return out

    def ledger(self) -> Ledger:
        if getattr(self, "_ledger", None) is None:
            self._ledger = Ledger(self.a.tracker, self.a.snapshot, [Path(p) for p in self.a.ledger_root] + [self.root],
                                  attempts=getattr(self.a, "attempts", "") or None)
        return self._ledger

    # -- 2. P2
    def p2(self, feeds: Path) -> dict:
        from .p2 import run as p2run
        with self.phase("p2") as ph:
            excl = self.dir / "p2_exclude_urls.txt"   # earlier attempts: keep them out of P2's ranked slots
            excl.write_text("\n".join(sorted(set(self.ledger().attempted_urls))) + "\n", encoding="utf-8")
            if getattr(self.a, "templates_dir", ""):   # legacy: a dir holding a hand-made {key: text file} templates.json
                tpl = Path(self.a.templates_dir) / "templates.json"
            else:
                tpl = tpl_mod.p2_resume_text_json(self.dir / "p2_template_text.json")
            cand = self.dir / "candidates.json"
            argv = ["--feeds", str(feeds), "--resume-text", str(tpl), "--all-info", str(self.a.all_info), "--out", str(cand),
                    "--top", str(self.a.p2_top), "--max-fetch", str(self.a.max_fetch), "--jd-cache", str(self.root / "jd_cache"),
                    "--per-company", "2", "--exclude-urls", str(excl), "--ats", ",".join(sorted(self._platforms() or {"greenhouse", "ashby", "workday"}))]
            if self.a.tracker and Path(self.a.tracker).exists():
                argv += ["--tracker", self.a.tracker]
            buf = io.StringIO()
            env_key = os.environ.pop("DEEPSEEK_API_KEY", None)   # P2 is zero-LLM by design; make it impossible
            env_oai = os.environ.pop("OPENAI_API_KEY", None)
            try:
                with contextlib.redirect_stdout(buf):
                    rc = p2run.main(argv)
            finally:
                if env_key is not None:
                    os.environ["DEEPSEEK_API_KEY"] = env_key
                if env_oai is not None:
                    os.environ["OPENAI_API_KEY"] = env_oai
            (self.dir / "p2.log").write_text(buf.getvalue(), encoding="utf-8")
            if rc != 0:
                raise RuntimeError(f"P2 exited {rc}")
            d = json.loads(cand.read_text(encoding="utf-8"))
            ph.update(stats=d.get("stats", {}), ranked=len(d.get("ranked", [])), llm_calls=0,
                      candidates_json=str(cand))
        return d

    # -- 3. select
    def select(self, p2: dict) -> list[dict]:
        with self.phase("select") as ph:
            ledger = self.ledger()
            cache = self.root / "jd_cache"

            by_apply_url = {}
            for p in cache.glob("*.json") if cache.exists() else []:
                try:
                    d = json.loads(p.read_text(encoding="utf-8"))
                    by_apply_url[d.get("apply_url", "")] = d.get("jd", "") or ""
                except Exception:  # noqa: BLE001
                    continue

            def jd_text(url):
                return by_apply_url.get(url, "")
            dirs = {x.strip().lower() for x in (getattr(self.a, "directions", "") or "").split(",") if x.strip()} or None
            recs = select(p2.get("ranked", []), ledger, self.a.n, self._platforms(), self._allow(), jd_text, dirs)
            by_url = {c.get("url"): c for c in p2.get("ranked", [])}
            for r in recs:
                c = by_url.get(r["url"], {})
                pdf, cat, adir = resolve_resume(c, Path(self.a.templates_dir) if getattr(self.a, "templates_dir", "") else None)
                r.update(job_key=f"{r['seq']:02d}-{slug(r['company'])}" if r.get("seq") else f"x{r['rank']:02d}-{slug(r['company'])}",
                         resume_pdf=pdf, role_category=cat, archive_dir=adir,
                         pending=[], llm=llm_usage(None), stuck_fallback={"uses": 0, "advanced": 0},
                         timings={}, artifacts={}, accounts_created=[], submit_clicked_at="", confirmation_text="",
                         runner_status="")
                if r["selected"] and not Path(pdf).exists():
                    r.update(selected=False, status=SKIPPED, reason=f"resume template missing: {pdf}")
            self.jobs = recs
            ph.update(looked_at=len(recs), selected=sum(1 for r in recs if r["selected"]),
                      ledger={"tracker_rows": len(ledger.rows), "attempted_urls": len(ledger.attempted)})
        return [r for r in recs if r["selected"]]

    # -- 4. P1
    def p1(self, selected: list[dict]) -> None:
        with self.phase("p1") as ph:
            if self.mode == "plan":
                ph.update(status="skipped", note="dry run: nothing opened")
                return
            if any(j["platform"] == "workday" for j in selected) and in_workday_maintenance() and not self.a.ignore_maintenance:
                for j in selected:
                    if j["platform"] == "workday":
                        j.update(status=SKIPPED, reason="Workday weekly maintenance (Sat 02:00-05:00 ET)")
                selected = [j for j in selected if j["platform"] != "workday"]
            for j in selected:
                self.run_one(j)
                self.save()
            ph.update(jobs=len(selected))

    def run_one(self, j: dict) -> None:
        jd = self.dir / "jobs" / j["job_key"]
        jd.mkdir(parents=True, exist_ok=True)
        argv = [sys.executable, "-m", "apply.job_runner", "--url", j["url"], "--resume", j["resume_pdf"],
                "--role-category", j["role_category"], "--job-dir", str(jd), "--company", j["company"], "--title", j["title"],
                "--all-info", str(self.a.all_info)]
        if self.a.tracker and Path(self.a.tracker).exists():
            argv += ["--tracker", self.a.tracker]
        if j.get("grad_year_on_resume") in (2028, 2029):
            argv += ["--grad-year-on-resume", str(j["grad_year_on_resume"])]
        if self.mode == "submit":
            argv.append("--submit")
        if self.a.headless:
            argv.append("--headless")
        env = dict(os.environ)
        env["PYTHONPATH"] = str(REPO / "src") + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
        if config.get("browser", "display"):
            env.setdefault("DISPLAY", str(config.get("browser", "display")))
        started = now_et()
        j["timings"] = {"started_at": iso(started)}
        j["status"] = "running"
        self.save()
        log = jd / "stdout.log"
        rc = None
        with open(log, "w", encoding="utf-8") as fh:
            try:
                rc = subprocess.run(argv, stdout=fh, stderr=subprocess.STDOUT, env=env, timeout=self.a.job_timeout,
                                    cwd=str(REPO)).returncode
            except subprocess.TimeoutExpired:
                rc = None
                fh.write(f"\nORCHESTRATOR: timeout after {self.a.job_timeout}s\n")
        self.collect(j, jd, rc)
        j["timings"].update(ended_at=iso(), duration_s=round((now_et() - started).total_seconds(), 1))
        if rc is None and j["status"] == FAILED:
            j["reason"] = f"timeout after {self.a.job_timeout}s; " + j["reason"]

    def collect(self, j: dict, jd: Path, rc) -> None:
        rp, mp = jd / "result.json", jd / "run" / "metrics.json"
        result = json.loads(rp.read_text(encoding="utf-8")) if rp.exists() else None
        metrics = json.loads(mp.read_text(encoding="utf-8")) if mp.exists() else None
        st, reason = classify(result, metrics, rc)
        if st == SKIPPED and (jd / "stdout.log").exists():
            m = re.search(r"^REFUSE: (.*)$", (jd / "stdout.log").read_text(encoding="utf-8", errors="ignore"), re.M)
            reason = m.group(1) if m else reason
        if self.mode == "fill" and st == READY:
            reason = reason or "filled to the last page; Submit not clicked (--fill-only)"
        sf = (metrics or {}).get("stuck_fallback") or {}
        j.update(status=st, reason=reason[:500], runner_status=(result or {}).get("status", ""),
                 pending=pending_items(result, st, jd), llm=llm_usage(metrics),
                 stuck_fallback={"uses": int(sf.get("uses") or 0), "advanced": int(sf.get("advanced") or 0)},
                 submit_clicked_at=(result or {}).get("submit_clicked_at", ""),
                 confirmation_text=(result or {}).get("confirmation_text", ""),
                 accounts_created=account_rows(jd))
        run_dir = jd / "run"
        j["artifacts"] = {"job_dir": str(jd), "result_json": str(rp) if rp.exists() else "",
                          "metrics_json": str(mp) if mp.exists() else "", "log": str(jd / "stdout.log"),
                          "screenshots": sorted(str(p) for p in run_dir.glob("*.png")) if run_dir.exists() else [],
                          "confirmation": (result or {}).get("screenshot", "") if st.startswith("submitted") else "",
                          "submit_lock": str(run_dir / "submit.attempted") if (run_dir / "submit.attempted").exists() else ""}
        if self.mode == "submit" and getattr(self.a, "attempts", "") and (
                (run_dir / "submit.attempted").exists() or st in (SUBMITTED_AUTONOMOUS, SUBMITTED_AFTER_FALLBACK, UNCONFIRMED)):
            append_attempt(Path(self.a.attempts), {"kind": "submit_attempted", "url": j["url"], "company": j["company"],
                                                   "title": j["title"], "runner_status": (result or {}).get("status", ""),
                                                   "status": st, "at": iso(), "source": f"{self.run_id}/{j['job_key']}"})
        if st in (SUBMITTED_AUTONOMOUS, SUBMITTED_AFTER_FALLBACK):
            jdrec = jd_record(j["url"], self.root / "jd_cache", fetch=getattr(self.a, "fetch_jd", True))
            arc = archive_submitted(j, result, jd, self.dir / "pc_stage" / "archive", jdrec)
            j["tracker_row"] = arc.pop("tracker_row")
            j["artifacts"].update(arc)
            if arc.get("jd_rel"):   # tracker column I -> jd.txt, applied by `bin/apply tracker apply-outbox` once the row exists
                from .tracker import outbox
                written_i = outbox.enqueue([outbox.make_change({"company": j["company"], "title": j["title"], "url": j["url"]}, "I", "",
                                                   arc["jd_rel"], f"p4:{self.run_id}/{j['job_key']}", "jd")])
                from .inbox import stage as _stage_inbox
                _stage_inbox(self.run_id, written_i, self.dir / "pc_stage" / "archive")

    # -- 5. Excel + 6. snapshot
    def excel(self) -> None:
        """Queue tracker rows (ROW) and new ATS accounts (ACCOUNT) in the outbox (.data/state/changes/). The machine that owns
        the Excel (the applicant's Mac) applies them with `bin/apply tracker apply-outbox`; the application folders staged under
        pc_stage/archive/applications/ are copied to <data root>/applications/ there (copy_archive below when this
        machine is that machine)."""
        with self.phase("excel") as ph:
            from .tracker import outbox
            rows = [j for j in self.jobs if j.get("tracker_row")]
            accts = [(j, a) for j in self.jobs for a in j.get("accounts_created") or []]
            stage = self.dir / "pc_stage"
            if not rows and not accts:
                ph.update(status="skipped", note="nothing to write")
                self.run["excel"] = {"status": "nothing_to_write"}
                self.run["snapshot"] = {"status": "unchanged"}
                return
            changes = [outbox.row_change(j["tracker_row"], f"p4:{self.run_id}/{j['job_key']}") for j in rows]
            changes += [outbox.account_change(a, f"p4:{self.run_id}/{j['job_key']}") for j, a in accts]
            written = outbox.enqueue(changes)
            from .inbox import stage as _stage_inbox
            _stage_inbox(self.run_id, written, stage / "archive")
            for j in rows:
                j["artifacts"]["outbox_row_change"] = next((c["id"] for c in written if c.get("job_key") == j["job_key"]), "")
            copied = []
            if config.flag("tracking", "live_excel_write") and not self.a.stage_only:
                from .p4_excel import copy_archive
                copied = copy_archive(stage, config.data_root())
            self.run["excel"] = {
                "status": "queued", "outbox_changes": len(written), "tracker_rows": len(rows), "account_rows": len(accts),
                "archive_stage": str(stage / "archive"), "archive_copied": len(copied),
                "next_step": "on the machine that owns the Excel: copy pc_stage/archive/applications/* to "
                             "<data root>/applications/ (if not copied), then `code/bin/apply tracker apply-outbox` "
                             "(--dry-run first). See docs/MAIL_SYNC.md."}
            self.run["snapshot"] = {"status": "pending_apply_outbox"}
            ph.update(excel_status="queued", outbox_changes=len(written))

    # -- 7. summary
    def finish(self, error: str | None = None) -> None:
        by = {s: 0 for s in STATUSES}
        for j in self.jobs:
            by[j["status"]] = by.get(j["status"], 0) + 1
        sel = [j for j in self.jobs if j.get("seq")]
        self.run["counts"] = {"looked_at": len(self.jobs), "selected": len(sel), "by_status": by,
                              "submitted": by[SUBMITTED_AUTONOMOUS] + by[SUBMITTED_AFTER_FALLBACK],
                              "stuck_fallback_uses": sum(j["stuck_fallback"]["uses"] for j in self.jobs),
                              "stuck_fallback_advanced": sum(j["stuck_fallback"]["advanced"] for j in self.jobs)}
        self.run["cost"] = {"llm_requests": sum(j["llm"]["requests"] for j in self.jobs),
                            "est_cost_usd": round(sum(float(j["llm"]["est_cost_usd"] or 0) for j in self.jobs), 6),
                            "input_tokens": sum(j["llm"]["input_tokens"] for j in self.jobs),
                            "cached_input_tokens": sum(j["llm"]["cached_input_tokens"] for j in self.jobs),
                            "output_tokens": sum(j["llm"]["output_tokens"] for j in self.jobs),
                            "note": "P1 only (final attempt per job); P2 makes 0 LLM calls"}
        pend = []
        for j in self.jobs:
            for p in j.get("pending") or []:
                pend.append(dict(p, job_key=j["job_key"], company=j["company"], title=j["title"], url=j["url"]))
            if j["status"] == FAILED:
                pend.append({"kind": "failed", "question": "", "reason": j["reason"], "job_key": j["job_key"],
                             "company": j["company"], "title": j["title"], "url": j["url"], "page": None, "required": None,
                             "screenshot": (j["artifacts"].get("screenshots") or [""])[-1]})
        self.run["pending_for_applicant"] = pend
        self.run["status"] = "error" if error else "ok"
        self.run["error"] = error
        self.run["ended_at"] = iso()
        self.run["duration_s"] = round(time.time() - self.t0, 1)
        self.save()
        (self.dir / "summary.md").write_text(summary_md(self.run, self.jobs), encoding="utf-8")
        line = {"schema_version": SCHEMA_VERSION, "run_id": self.run_id, "mode": self.mode, "status": self.run["status"],
                "started_at": self.run["started_at"], "ended_at": self.run["ended_at"], "duration_s": self.run["duration_s"],
                "run_dir": str(self.dir), "counts": self.run["counts"], "cost_usd": self.run["cost"]["est_cost_usd"],
                "pending_for_applicant": len(pend), "excel": self.run["excel"].get("status", "")}
        with open(self.root / "index.jsonl", "a", encoding="utf-8") as fh:
            fh.write(json.dumps(line, ensure_ascii=False) + "\n")


def scrape_feeds(scraper_root: Path) -> tuple[list[dict], list[dict]]:
    """the applicant's scraper (src/workflow.py fetch_source/parse_feed) over config/sources.json; Lever dropped. No LLM."""
    import importlib.util
    from concurrent.futures import ThreadPoolExecutor
    spec = importlib.util.spec_from_file_location("p4_scraper_workflow", scraper_root / "src" / "workflow.py")
    wf = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(wf)
    try:
        wf.STATE_DIR = str(config.path("scraper_state"))   # <project>/.data/scraper
    except KeyError:
        pass
    from .applicant import load as _load_applicant
    sources = {"feeds": list(_load_applicant().sources.get("feeds") or [])}
    tasks = [(f, p) for f in sources["feeds"] for p in f["paths"]]
    with ThreadPoolExecutor(max_workers=3) as pool:
        results = list(pool.map(lambda t: wf.fetch_source(scraper_root, *t), tasks))
    rows, stats = [], []
    for r in results:
        stats.append({"source": r["source"], "parsed": len(r["jobs"]), "error": r["error"]})
        for j in r["jobs"]:
            if not wf.is_lever_url(j["apply_url"]):
                rows.append(dict(j, feed=r["source"]))
    from .p2.rank import freshness_days
    for r in rows:
        r["age_days"] = freshness_days(r.get("listed_age", ""))
    rows.sort(key=lambda r: (r["age_days"] is None, r["age_days"] if r["age_days"] is not None else 999))
    return rows, stats


def summary_md(run: dict, jobs: list[dict]) -> str:
    c = run["counts"]
    out = [f"# P4 run {run['run_id']} ({run['mode']}) — {run['status']}", "",
           f"{run['started_at']} → {run['ended_at']} ({run['duration_s']}s). Selected {c.get('selected', 0)} of "
           f"{c.get('looked_at', 0)} looked at; submitted {c.get('submitted', 0)}. LLM {run['cost'].get('llm_requests', 0)} "
           f"calls, ${run['cost'].get('est_cost_usd', 0)}. Excel: {run['excel'].get('status', '')}.", "",
           "| # | Company | Title | Platform | Status | Reason |", "|---|---|---|---|---|---|"]
    for j in jobs:
        out.append(f"| {j.get('seq', '–')} | {j['company']} | [{j['title']}]({j['url']}) | {j['platform']} | {j['status']} | "
                   f"{(j.get('reason') or '').replace('|', '/')[:160]} |")
    if run["pending_for_applicant"]:
        out += ["", "## Pending for the applicant", ""]
        for p in run["pending_for_applicant"]:
            out.append(f"- **{p['company']}** — {p['title']}: [{p['kind']}] {p.get('question') or ''} {p.get('reason') or ''}".rstrip())
    if run.get("error"):
        out += ["", f"**Error:** {run['error']}"]
    return "\n".join(out) + "\n"


# ---------------------------------------------------------------- CLI
def _default(env: str, *cands: Path) -> str:
    if os.environ.get(env):
        return os.environ[env]
    for c in cands:
        if c and Path(c).exists():
            return str(c)
    return str(cands[-1]) if cands else ""


def _default_tracker() -> str:
    """config paths.tracker (env APPLY_TRACKER) when that file is on this machine; else '' (snapshot still dedupes)."""
    t = config.path("tracker")
    return str(t) if t.exists() else ""


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="python -m apply.orchestrate", description="P4 end-to-end orchestrator (dry run by default).")
    m = ap.add_mutually_exclusive_group()
    m.add_argument("--dry-run", action="store_true", help="default: scrape + P2 + select + dedupe; no browser, no LLM")
    m.add_argument("--fill-only", action="store_true", help="P1 without Submit (real sites; may create accounts/drafts)")
    m.add_argument("--submit", action="store_true", help="real submission (one Submit per job via SubmitGuard)")
    from . import policy as _policy
    _batch = _policy.batch()
    ap.add_argument("--n", type=int, default=int(_batch.get("p4_n", 10)), help="jobs to select")
    ap.add_argument("--platforms", default="", help="comma list, e.g. workday or greenhouse,ashby (default: all three)")
    ap.add_argument("--directions", default="", help="comma list of P2 directions to keep, e.g. SWE (default: all)")
    ap.add_argument("--max-age-days", type=int, default=int(_batch.get("max_age_days", 7)), help="feed freshness window")
    ap.add_argument("--p2-top", type=int, default=int(_batch.get("p4_top", 40)), help="P2 ranked list size the selection walks")
    ap.add_argument("--max-fetch", type=int, default=int(_batch.get("p4_jd_fetch_cap", 450)), help="P2 JD fetch cap")
    ap.add_argument("--feeds", default="", help="reuse a feed_jobs.json instead of scraping")
    ap.add_argument("--allow-flags", default="", help="review-flag kinds NOT to skip on, e.g. season")
    ap.add_argument("--run-root", default=str(config.path("p4_runs")))
    ap.add_argument("--scraper-root", default=str(config.path("scraper_root")))
    ap.add_argument("--templates-dir", default=os.environ.get("APPLY_TEMPLATES_DIR", ""),
                    help="legacy only: dir with a hand-made templates.json {key: text file}; default derives text from "
                         "config/templates.json PDFs")
    ap.add_argument("--all-info", default=str(config.path("all_info")))
    ap.add_argument("--attempts", default=str(config.path("attempts")),
                    help="dedupe ledger JSONL (read; submit attempts appended)")
    ap.add_argument("--tracker", default=_default_tracker(), help="tracker xlsx for dedupe (read only; live file on the PC)")
    ap.add_argument("--snapshot", default=str(config.path("tracker_snapshot")),
                    help="mail_sync tracker_rows.json, also used for dedupe")
    ap.add_argument("--ledger-root", action="append", default=None,
                    help="dirs scanned for earlier attempts (job.json/submit.attempted/exclude_urls.txt); repeatable")
    ap.add_argument("--headless", action="store_true", default=config.flag("browser", "headless"))
    ap.add_argument("--job-timeout", type=int, default=JOB_TIMEOUT_S)
    ap.add_argument("--ignore-maintenance", action="store_true")
    ap.add_argument("--stage-only", action="store_true", help="never write live Excel even on the PC; stage instead")
    return ap


def cmd_run(argv) -> int:
    a = build_parser().parse_args(argv)
    if a.ledger_root is None:
        a.ledger_root = [str(p) for p in config.paths_list("legacy_ledger_roots") if p.exists()]
    root = Path(a.run_root)
    root.mkdir(parents=True, exist_ok=True)
    lock = root / ".lock"
    try:
        fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        os.write(fd, f"{os.getpid()} {iso()}".encode())
        os.close(fd)
    except FileExistsError:
        print(f"REFUSE: another P4 run holds {lock} (one browser session at a time); delete it only if that run is dead")
        return 2
    run = None
    try:
        run = Run(a)
        print("RUN", run.run_id, run.dir, flush=True)
        feeds = run.scrape()
        p2 = run.p2(feeds)
        sel = run.select(p2)
        run.p1(sel)
        if run.mode == "submit":
            run.excel()
        else:
            run.run["excel"] = {"status": "skipped", "note": f"{run.mode} mode writes nothing"}
            run.run["snapshot"] = {"status": "unchanged"}
        run.finish()
    except Exception as e:  # noqa: BLE001
        if run:
            run.finish(f"{type(e).__name__}: {str(e)[:500]}")
        print("ERROR", type(e).__name__, str(e)[:500], flush=True)
        return 1
    finally:
        lock.unlink(missing_ok=True)
    c = run.run["counts"]
    print("DONE", run.run_id, json.dumps({"selected": c["selected"], "by_status": {k: v for k, v in c["by_status"].items() if v},
                                          "pending_for_applicant": len(run.run["pending_for_applicant"]),
                                          "cost_usd": run.run["cost"]["est_cost_usd"], "excel": run.run["excel"].get("status")}),
          flush=True)
    print(str(run.dir / "summary.md"))
    return 0


def _rows(spec: str) -> list[int]:
    out = []
    for part in (spec or "").split(","):
        if "-" in part:
            a, b = part.split("-")
            out += list(range(int(a), int(b) + 1))
        elif part.strip():
            out.append(int(part))
    return out


def cmd_excel_done(argv) -> int:
    ap = argparse.ArgumentParser(prog="python -m apply.orchestrate excel-done")
    ap.add_argument("run_id")
    ap.add_argument("--tracker-rows", default="", help="rows written, in tracker_rows.json order, e.g. 123-127")
    ap.add_argument("--account-rows", default="")
    ap.add_argument("--run-root", default=str(config.path("p4_runs")))
    ap.add_argument("--snapshot-refreshed", action="store_true")
    a = ap.parse_args(argv)
    d = Path(a.run_root) / a.run_id
    run = json.loads((d / "run.json").read_text(encoding="utf-8"))
    jobs = json.loads((d / "jobs.json").read_text(encoding="utf-8"))
    tr = _rows(a.tracker_rows)
    staged = json.loads((d / "pc_stage" / "tracker_rows.json").read_text(encoding="utf-8")) if (d / "pc_stage" / "tracker_rows.json").exists() else []
    if tr and len(tr) != len(staged):
        print(f"REFUSE: {len(tr)} rows given, {len(staged)} staged")
        return 2
    by_key = {r["job_key"]: rn for r, rn in zip(staged, tr)}
    for j in jobs["jobs"]:
        if j["job_key"] in by_key:
            j.setdefault("artifacts", {})["tracker_row"] = by_key[j["job_key"]]
    run["excel"].update(status="written", tracker_rows_written=tr, account_rows_written=_rows(a.account_rows), written_at=iso())
    if a.snapshot_refreshed:
        run["snapshot"] = {"status": "refreshed", "path": run.get("snapshot", {}).get("path", ""), "at": iso()}
    write_json(d / "run.json", run)
    write_json(d / "jobs.json", jobs)
    with open(Path(a.run_root) / "index.jsonl", "a", encoding="utf-8") as fh:
        fh.write(json.dumps({"schema_version": SCHEMA_VERSION, "run_id": a.run_id, "event": "excel_written",
                             "at": iso(), "tracker_rows": tr, "account_rows": _rows(a.account_rows)}) + "\n")
    print("OK", a.run_id, "excel written", tr)
    return 0


def cmd_list(argv) -> int:
    root = Path(argv[0]) if argv else config.path("p4_runs")
    p = root / "index.jsonl"
    print(p.read_text(encoding="utf-8") if p.exists() else "(no runs)")
    return 0


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv and argv[0] == "excel-done":
        return cmd_excel_done(argv[1:])
    if argv and argv[0] == "list":
        return cmd_list(argv[1:])
    if argv and argv[0] == "run":
        argv = argv[1:]
    return cmd_run(argv)


if __name__ == "__main__":
    sys.exit(main())
