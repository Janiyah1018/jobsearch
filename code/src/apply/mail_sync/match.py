"""Match a classified email to tracker rows. Never guess when two rows of the same company could fit."""
from __future__ import annotations

import re
from collections import defaultdict
from datetime import date, timedelta
from typing import Optional

from apply.p2 import tracker_read

def alias_groups() -> tuple[frozenset, ...]:
    """Employer aliases from me/mail.toml. Empty when the applicant listed none."""
    from apply.applicant import load
    groups = []
    for row in load().mail.get("aliases") or []:
        names = [str(n).lower() for n in (row.get("names") or []) if str(n).strip()]
        if len(names) >= 2:
            groups.append(frozenset(names))
    return tuple(groups)

REQ_PATTERNS = [
    re.compile(r"\bJR[-_]?(\d+)\b", re.I),
    re.compile(r"\b(?:req(?:uisition)?(?:\s*(?:id|#|number))?|job\s*id|id)\s*[:#]?\s*([A-Z]{0,4}\d{5,})\b", re.I),
    re.compile(r"\((?:ID|Req)[:\s]+([A-Za-z0-9-]+)\)", re.I),
    re.compile(r"gh_jid=(\d+)", re.I),
    re.compile(r"[?&]token=(\d+)", re.I),
    re.compile(r"/jobs/(\d{6,})", re.I),
    re.compile(r"\b([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})\b", re.I),
]


def extract_ids(text: str) -> set[str]:
    found = set()
    for pat in REQ_PATTERNS:
        for m in pat.finditer(text or ""):
            found.add(m.group(1).lower())
    return found



_SEASON_RE = re.compile(r"\b(summer|winter|fall|autumn|spring)\b", re.I)
_YEAR_RE = re.compile(r"\b(20\d{2})\b")
# Phrases that mention Google/Microsoft as a product, not the employer.
_GENERIC_PRODUCT = re.compile(
    r"google (meet|calendar|maps|docs|drive|mail|hangout)|"
    r"meet\.google\.com|maps\.google|calendar-notification@google|"
    r"calendar\.google|docs\.google|drive\.google|"
    r"microsoft teams|outlook\.office|office 365",
    re.I,
)


def seasons_in(s: str) -> set[str]:
    return {m.group(1).lower().replace("autumn", "fall") for m in _SEASON_RE.finditer(s or "")}


def years_in(s: str) -> set[str]:
    return set(_YEAR_RE.findall(s or ""))


def titles_compatible(a: str, b: str) -> bool:
    """Same role for mail matching. Season/year counts: Winter != Summer."""
    if not (a and b):
        return False
    sa, sb = seasons_in(a), seasons_in(b)
    if sa and sb and sa.isdisjoint(sb):
        return False
    ya, yb = years_in(a), years_in(b)
    if ya and yb and ya.isdisjoint(yb):
        return False
    # Compare without dropping the season words, but ignore punctuation.
    ca = re.sub(r"[^a-z0-9]", "", a.lower())
    cb = re.sub(r"[^a-z0-9]", "", b.lower())
    if ca and ca == cb:
        return True
    return _title_tokens_compatible(a, b)


def _title_tokens_compatible(title: str, text: str) -> bool:
    stop = {"intern", "internship", "software", "engineer", "engineering", "the", "and", "for",
            "of", "a", "an", "us", "early", "careers", "program", "role", "position"}
    ta = [t for t in re.findall(r"[a-z0-9]+", title.lower()) if t not in stop]
    if not ta:
        return False
    blob = text.lower()
    distinctive = [t for t in ta if len(t) >= 4]
    # Season/year tokens are required if present on the title side
    must = [t for t in ta if t in {"summer", "winter", "fall", "spring"} or re.fullmatch(r"20\d{2}", t)]
    if must and not all(t in blob for t in must):
        return False
    if len(distinctive) >= 2:
        return all(t in blob for t in distinctive)
    if len(distinctive) == 1 and len(distinctive[0]) >= 6:
        return distinctive[0] in blob
    return False


def text_without_generic_products(text: str) -> str:
    return _GENERIC_PRODUCT.sub(" ", text or "")

def row_ids(row: dict) -> set[str]:
    blob = " ".join(str(row.get(k) or "") for k in ("F", "E", "Q", "E_link", "Q_link", "M"))
    ids = extract_ids(blob)
    for u in (row.get("Q_link") or "", row.get("Q") or "", row.get("E_link") or "", row.get("E") or ""):
        key = tracker_read.apply_url_key(u)
        if key and ":" in key:
            ids.add(key.split(":", 1)[1].lower())
        ids |= extract_ids(u)
    return {i for i in ids if i}


def _word_boundary_hit(text: str, name: str) -> bool:
    tokens = [t for t in re.findall(r"[A-Za-z0-9]+", name or "") if t.lower() not in {"inc", "llc", "ltd", "corp", "co", "the", "of", "and"}]
    if not tokens:
        return False
    key = tracker_read.company_key(name)
    # Short names (FUTU, Nex, HP, NBA) must not match as a substring of another word
    # ("future", "next", "PHP"). CJK names have no word boundaries and keep the
    # compact-blob check below.
    if any(re.search(r"[\u4e00-\u9fff]", t) for t in tokens):
        blob = re.sub(r"[^a-z0-9\u4e00-\u9fff]", "", text.lower())
        return bool(key) and key in blob
    if not key or len(key) <= 5 or max(len(t) for t in tokens) <= 4:
        pat = r"\b" + r"\s+".join(re.escape(t) for t in tokens) + r"\b"
        return bool(re.search(pat, text, re.I))
    blob = re.sub(r"[^a-z0-9]", "", text.lower())
    return key in blob


def _cjk(name: str) -> str:
    return re.sub(r"[^\u4e00-\u9fff]", "", name or "")


def alias_group(name: str) -> frozenset[str]:
    n = (name or "").strip()
    if not n:
        return frozenset()
    nk, cjk = tracker_read.company_key(n), _cjk(n)
    for g in alias_groups():
        for alias in g:
            if nk and tracker_read.company_key(alias) == nk:
                return g
            if cjk and _cjk(alias) == cjk:
                return g
            if n.lower() == alias.lower():
                return g
    return frozenset()


def alias_names(name: str) -> list[str]:
    """Original name plus any aliases that refer to the same employer."""
    out, seen = [], set()
    for x in [name, *alias_group(name)]:
        k = (x or "").strip().lower()
        if x and k not in seen:
            seen.add(k)
            out.append(x)
    return out


def employer_group_key(name: str) -> str:
    """Stable key for grouping: alias ascii key if any, else company_key, else CJK/name."""
    g = alias_group(name)
    if g:
        ascii_keys = sorted({tracker_read.company_key(x) for x in g if tracker_read.company_key(x)})
        if ascii_keys:
            return ascii_keys[0]
        return sorted(g)[0]
    k = tracker_read.company_key(name)
    if k:
        return k
    cjk = _cjk(name)
    return cjk or (name or "").strip().lower()


def same_employer(a: str, b: str) -> bool:
    """True when two employer names (tracker or email) refer to the same company."""
    if tracker_read.same_company(a, b):
        return True
    ca, cb = _cjk(a), _cjk(b)
    if ca and ca == cb:
        return True
    ga, gb = alias_group(a), alias_group(b)
    return bool(ga and ga == gb)


def mentions_company(text: str, company: str) -> bool:
    """True when `company` appears as a whole token (or a CJK / multi-word glued name).

    A 5-letter key like "strip" must not match inside "Snow Strippers". The compact
    fallback is only for multi-word or long names, e.g. subject "Application toGenius AI".
    """
    if not company or not text:
        return False
    text = text_without_generic_products(text)
    compact = re.sub(r"[^a-z0-9]", "", text.lower())
    for name in alias_names(company):
        if _word_boundary_hit(text, name):
            return True
        cjk = _cjk(name)
        if len(cjk) >= 2 and cjk in text:
            return True
        key = tracker_read.company_key(name)
        tokens = [t for t in re.findall(r"[A-Za-z0-9]+", name or "")
                  if t.lower() not in {"inc", "llc", "ltd", "corp", "co", "the", "of", "and"}]
        # Overlap with the short-name word-boundary guard used to start at len == 5.
        if key and key in compact and (len(tokens) >= 2 or len(key) >= 8):
            return True
    return False


def _from_subject(rec: dict) -> str:
    return " ".join(filter(None, [rec.get("from"), rec.get("subject")]))


def strong_company_mention(rec: dict, company: str, job_context: bool = False) -> bool:
    """A tracker row match needs the company in From/Subject, or a whole-token body
    mention plus job-related context (so a newsletter naming 'Snow Strippers' is not Strip)."""
    if not company:
        return False
    if mentions_company(_from_subject(rec), company):
        return True
    if job_context and mentions_company(" ".join(filter(None, [rec.get("snippet"), rec.get("body")])), company):
        return True
    key = tracker_read.company_key(company)
    frm = rec.get("from") or ""
    # stripe.com matches Stripe, but not 'strip' inside stripe.com
    if key and len(key) >= 4 and re.search(r"[@.]" + re.escape(key) + r"(?:\.|$)", frm, re.I):
        return True
    return False


def text_of(rec: dict) -> str:
    return " ".join(filter(None, [rec.get("from"), rec.get("subject"), rec.get("snippet"), rec.get("body"), rec.get("company"), rec.get("job_title"), rec.get("req_id")]))


def load_open_rows(path) -> list[dict]:
    """Data rows with company or title, plus parsed fields used for matching."""
    rows = []
    for rn, d, name in tracker_read._data_rows(path):
        g = d.get("G")
        app_date = None
        try:
            app_date = date(1899, 12, 30) + timedelta(days=int(float(g)))
        except (TypeError, ValueError):
            pass
        rows.append({
            "row": rn,
            "company": name,
            "title": (d.get("F") or "").strip(),
            "status": (d.get("L") or "").strip(),
            "note": (d.get("M") or "").strip(),
            "email": (d.get("J") or "").strip(),
            "url": (d.get("Q_link") or d.get("Q") or d.get("E_link") or d.get("E") or "").strip(),
            "app_date": app_date,
            "g_serial": str(g or ""),
            "ids": row_ids(d),
            "raw": d,
        })
    return rows


def group_by_company(rows: list[dict]) -> dict[str, list[dict]]:
    by = defaultdict(list)
    for r in rows:
        by[employer_group_key(r["company"])].append(r)
    return by


def company_hits(rec: dict, rows: list[dict], llm_company: str = "", job_context: bool = False) -> list[dict]:
    hits, seen = [], set()
    for r in rows:
        key = employer_group_key(r["company"])
        if not key or key in seen:
            continue
        if (strong_company_mention(rec, r["company"], job_context=job_context)
                or (llm_company and same_employer(llm_company, r["company"]))):
            # include every row of this company
            same = [x for x in rows if same_employer(x["company"], r["company"])]
            for x in same:
                if x["row"] not in seen:
                    hits.append(x)
                    seen.add(x["row"])
            seen.add(key)
    return hits


def match_row(rec: dict, rows: list[dict], classification: dict) -> dict:
    """Return {kind, row, candidates, reason}. kind is matched | ambiguous | unmatched."""
    llm_company = classification.get("company") or ""
    llm_title = classification.get("job_title") or ""
    llm_req = (classification.get("req_id") or "").lower().strip()
    text = text_of(rec) + " " + llm_title + " " + llm_req
    ids = extract_ids(text)
    if llm_req:
        ids.add(llm_req)

    job_ctx = bool(llm_company or llm_title or llm_req) or bool(
        re.search(r"\b(application|applied|applying|applicant|interview|intern(?:ship)?s?|"
                  r"recruiter|recruiting|assessment|hiring|candidate|position)\b",
                  text_of(rec), re.I)
    )
    hits = company_hits(rec, rows, llm_company, job_context=job_ctx)
    if not hits:
        return {"kind": "unmatched", "row": None, "candidates": [], "reason": "no_company"}

    # Req / job id unique among company hits (or all rows if unique globally)
    if ids:
        id_hits = [r for r in hits if r["ids"] & ids]
        if len(id_hits) == 1:
            return {"kind": "matched", "row": id_hits[0], "candidates": id_hits, "reason": "req_id"}
        if len(id_hits) > 1:
            return {"kind": "ambiguous", "row": None, "candidates": id_hits, "reason": "req_id_ambiguous"}

    companies = {employer_group_key(r["company"]) for r in hits}
    if len(companies) > 1:
        return {"kind": "ambiguous", "row": None, "candidates": hits, "reason": "multiple_companies"}

    if len(hits) == 1:
        return {"kind": "matched", "row": hits[0], "candidates": hits, "reason": "single_company_row"}

    # Same company, multiple rows: disambiguate by title
    title_hits = []
    for r in hits:
        if llm_title and titles_compatible(llm_title, r["title"]):
            title_hits.append(r)
        elif r["title"] and titles_compatible(r["title"], rec.get("subject") or ""):
            title_hits.append(r)
        elif r["title"] and titles_compatible(r["title"], text):
            title_hits.append(r)
    # unique title hit
    if len(title_hits) == 1:
        return {"kind": "matched", "row": title_hits[0], "candidates": title_hits, "reason": "company_and_title"}
    if len(title_hits) > 1:
        return {"kind": "ambiguous", "row": None, "candidates": title_hits, "reason": "title_ambiguous"}

    # Company-level signal (e.g. rejection with no role) against several rows -> review, never write all.
    return {"kind": "ambiguous", "row": None, "candidates": hits, "reason": "multi_row_company"}


def _title_in_text(title: str, text: str) -> bool:
    core = tracker_read.title_core(title)
    blob = re.sub(r"[^a-z0-9]", "", text.lower())
    if core and len(core) >= 12 and core in blob:
        return True
    # significant tokens (skip intern/summer/year)
    stop = {"intern", "internship", "summer", "winter", "fall", "spring", "software", "engineer",
            "engineering", "the", "and", "for", "of", "a", "an", "us", "early", "careers", "program"}
    tokens = [t for t in re.findall(r"[a-z0-9]+", title.lower()) if t not in stop and not re.fullmatch(r"20\d{2}", t)]
    distinctive = [t for t in tokens if len(t) >= 4]
    if len(distinctive) >= 2:
        return all(t in text.lower() for t in distinctive)
    if len(distinctive) == 1 and len(distinctive[0]) >= 6:
        return distinctive[0] in text.lower()
    return False


def hydrate_rows(payload: list[dict]) -> list[dict]:
    """Build matcher rows from a JSON snapshot (no live xlsx required)."""
    out = []
    for r in payload:
        d = {
            "F": r.get("title") or "",
            "E": r.get("E") or r.get("url") or "",
            "Q": r.get("Q") or r.get("url") or "",
            "Q_link": r.get("Q_link") or "",
            "E_link": r.get("E_link") or "",
            "M": r.get("note") or "",
        }
        app_date = None
        if r.get("app_date"):
            try:
                app_date = date.fromisoformat(str(r["app_date"])[:10])
            except ValueError:
                app_date = None
        out.append({
            "row": int(r["row"]),
            "company": (r.get("company") or "").strip(),
            "title": (r.get("title") or "").strip(),
            "status": (r.get("status") or "").strip(),
            "note": (r.get("note") or "").strip(),
            "email": (r.get("email") or "").strip(),
            "url": (r.get("url") or d["Q"] or d["E"] or "").strip(),
            "app_date": app_date,
            "g_serial": str(r.get("g_serial") or ""),
            "ids": row_ids(d),
            "raw": r,
        })
    return out
