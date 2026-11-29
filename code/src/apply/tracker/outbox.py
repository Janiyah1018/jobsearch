"""Outbox of tracker changes: .data/state/changes/*.jsonl, append-only.

Change line (one per cell):
  {"schema": 1, "type": "change", "id": "chg-...", "ts": ISO-ET, "key": {"row", "company", "title", "g_serial", "url"},
   "field": "L" | "M" | "I" | "D", "old": <cell value the change was based on>, "new": <full new cell value>,
   "append": <for M: the text appended>, "kind": "rejection|oa|interview|offer|confirmation|normalize|jd|...",
   "source": "mail_sync:<account>:<message id>" | "p4:<run>/<job>" | ..., "evidence": "..."}
Outcome line (written by apply-outbox, same files dir, `_outcomes.jsonl`):
  {"schema": 1, "type": "outcome", "id": "chg-...", "status": "applied" | "conflict" | "dropped", "at": ISO-ET,
   "detail": "..."}
A change is pending until it has an outcome. Nothing is ever rewritten or deleted.
"""
from __future__ import annotations

import json
import secrets
from datetime import datetime
from pathlib import Path
from typing import Iterable, Optional
from zoneinfo import ZoneInfo

from apply import config

ET = ZoneInfo("America/New_York")
OUTCOMES = "_outcomes.jsonl"
FIELDS = {"L", "M", "I", "D", "ROW", "ACCOUNT"}
# ROW: append a new tracker row; `new` is a JSON object {company, url, role, status, note, resume_rel, shot_rel, date}.
# ACCOUNT: append a 公司账号 row; `new` is {company, email, password_source: shared|generated, password_file: <basename>}.
#          The password value never enters the outbox; apply-outbox reads it from this machine's secrets dir.


def changes_dir() -> Path:
    return config.path("changes_dir")


def _now() -> datetime:
    return datetime.now(ET)


def _read(p: Path) -> list[dict]:
    if not p.exists():
        return []
    out = []
    for line in p.read_text(encoding="utf-8").splitlines():
        if line.strip():
            try:
                out.append(json.loads(line))
            except ValueError:
                continue
    return out


def all_changes(d: Optional[Path] = None) -> list[dict]:
    d = Path(d or changes_dir())
    if not d.exists():
        return []
    out = []
    for p in sorted(d.glob("*.jsonl")):
        if p.name != OUTCOMES:
            out += [c for c in _read(p) if c.get("type") == "change"]
    return sorted(out, key=lambda c: (c.get("ts") or "", c.get("id") or ""))


def outcomes(d: Optional[Path] = None) -> dict[str, dict]:
    d = Path(d or changes_dir())
    return {o["id"]: o for o in _read(d / OUTCOMES) if o.get("id")}


def pending(d: Optional[Path] = None) -> list[dict]:
    done = outcomes(d)
    return [c for c in all_changes(d) if c["id"] not in done]


def make_change(key: dict, field: str, old: str, new: str, source: str, kind: str = "", append: str = "",
                evidence: str = "", **extra) -> dict:
    if field not in FIELDS:
        raise ValueError(f"field must be one of {sorted(FIELDS)}")
    t = _now()
    c = {"schema": 1, "type": "change", "id": f"chg-{t.strftime('%Y%m%dT%H%M%S')}-{secrets.token_hex(3)}",
         "ts": t.isoformat(timespec="seconds"),
         "key": {k: key.get(k) for k in ("row", "company", "title", "g_serial", "url") if key.get(k) not in (None, "")},
         "field": field, "old": old or "", "new": new or "", "kind": kind, "source": source}
    if append:
        c["append"] = append
    if evidence:
        c["evidence"] = evidence[:300]
    c.update({k: v for k, v in extra.items() if v not in (None, "")})
    return c


def _same(a: dict, b: dict) -> bool:
    if a.get("field") in ("ROW", "ACCOUNT") or b.get("field") in ("ROW", "ACCOUNT"):
        return a.get("field") == b.get("field") and a.get("new") == b.get("new")
    ka, kb = a.get("key") or {}, b.get("key") or {}
    same_key = (ka.get("row") and ka.get("row") == kb.get("row")) or (ka.get("url") and ka.get("url") == kb.get("url"))
    return bool(same_key) and a.get("field") == b.get("field") and a.get("new") == b.get("new")


def enqueue(changes: Iterable[dict], d: Optional[Path] = None) -> list[dict]:
    """Append changes; skips one identical to a pending change (same row/url, field, new). Returns those written."""
    d = Path(d or changes_dir())
    d.mkdir(parents=True, exist_ok=True)
    pend = pending(d)
    out = []
    with open(d / f"{_now().strftime('%Y-%m-%d')}.jsonl", "a", encoding="utf-8") as fh:
        for c in changes:
            if any(_same(c, p) for p in pend + out):
                continue
            fh.write(json.dumps(c, ensure_ascii=False) + "\n")
            out.append(c)
    return out


def record_outcome(change_id: str, status: str, detail: str = "", d: Optional[Path] = None, **extra) -> dict:
    d = Path(d or changes_dir())
    d.mkdir(parents=True, exist_ok=True)
    o = {"schema": 1, "type": "outcome", "id": change_id, "status": status, "at": _now().isoformat(timespec="seconds"),
         "detail": detail}
    o.update(extra)
    with open(d / OUTCOMES, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(o, ensure_ascii=False) + "\n")
    return o


def status(d: Optional[Path] = None) -> dict:
    ch, oc = all_changes(d), outcomes(d)
    by = {"pending": 0, "applied": 0, "conflict": 0, "dropped": 0}
    for c in ch:
        st = oc[c["id"]]["status"] if c["id"] in oc else "pending"
        by[st] = by.get(st, 0) + 1
    return {"changes": len(ch), **by,
            "pending_items": [{k: c.get(k) for k in ("id", "ts", "key", "field", "old", "new", "kind", "source")}
                              for c in ch if c["id"] not in oc]}


def changes_from_update(u: dict, source: str) -> list[dict]:
    """mail_sync proposal (row, company, title, g_serial, old/new status+note, kind, message_id, ...) -> L and/or M changes."""
    key = {"row": u.get("row"), "company": u.get("company"), "title": u.get("title"), "g_serial": u.get("g_serial")}
    ev = u.get("evidence") or u.get("subject") or ""
    extra = {"message_id": u.get("message_id"), "email_date": u.get("email_date"), "subject": u.get("subject")}
    out = []
    if (u.get("new_status") or "") != (u.get("old_status") or "") and u.get("new_status"):
        out.append(make_change(key, "L", u.get("old_status") or "", u["new_status"], source, u.get("kind", ""),
                               evidence=ev, **extra))
    old_n, new_n = u.get("old_note") or "", u.get("new_note") or ""
    if new_n != old_n:
        app = new_n[len(old_n):].lstrip(" ;") if new_n.startswith(old_n) else new_n
        out.append(make_change(key, "M", old_n, new_n, source, u.get("kind", ""), append=app, evidence=ev, **extra))
    return out


def row_change(row: dict, source: str) -> dict:
    """A submitted application -> ROW change (new tracker row). `row` is orchestrate.archive_submitted()['tracker_row']."""
    entry = {k: row.get(k, "") for k in ("company", "url", "role", "status", "note", "resume_rel", "shot_rel")}
    entry["status"] = entry["status"] or "Applied"
    entry["date"] = (row.get("submitted_at") or "")[:10]
    return make_change({"company": row.get("company"), "title": row.get("role"), "url": row.get("url")}, "ROW", "",
                       json.dumps(entry, ensure_ascii=False, sort_keys=True), source, "append", job_key=row.get("job_key"))


def account_change(acct: dict, source: str) -> dict:
    """A new ATS account -> ACCOUNT change. Only where the password is kept, never the value."""
    pf = acct.get("password_file") or ""
    entry = {"company": acct.get("company", ""), "email": acct.get("email", ""),
             "password_source": "shared" if acct.get("password_source") == "shared" else "generated",
             "password_file": "" if acct.get("password_source") == "shared" else Path(pf).name}
    return make_change({"company": acct.get("company")}, "ACCOUNT", "", json.dumps(entry, ensure_ascii=False, sort_keys=True),
                       source, "account")
