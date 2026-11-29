"""Turn a classified, matched email into an Excel update or a review-list item."""
from __future__ import annotations

import re
from datetime import datetime
from typing import Optional
from zoneinfo import ZoneInfo

ET = ZoneInfo("America/New_York")

CANONICAL = ("Applied", "OA", "Interview", "Rejected", "Offer")
LEGACY_STATUS = {
    "rej": "Rejected",
    "rejected": "Rejected",
    "waiting first round": "Applied",
    "applied": "Applied",
    "oa": "OA",
    "interview": "Interview",
    "offer": "Offer",
}
APPLIED_LIKE = {"", "applied", "waiting first round"}
# Statuses that a confirmation must not overwrite (other than filling empty / normalizing applied-like).
DECISION = {"OA", "Interview", "Rejected", "Offer"}


def canonical_status(raw: str) -> Optional[str]:
    s = (raw or "").strip()
    if s in CANONICAL:
        return s
    return LEGACY_STATUS.get(s.lower())


def note_date(rec: dict) -> str:
    """MM-DD in America/New_York from the email date."""
    dt = rec.get("date_dt")
    if dt is None and rec.get("date"):
        try:
            dt = datetime.fromisoformat(rec["date"].replace("Z", "+00:00"))
        except ValueError:
            dt = None
    if dt is None:
        dt = datetime.now(ET)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=ET)
    return dt.astimezone(ET).strftime("%m-%d")


def sanitize_subject(subject: str) -> str:
    s = re_sub_ws(subject or "")
    return s.replace("\n", " ").replace("\r", " ").replace('"', "")[:80]


def re_sub_ws(s: str) -> str:
    return re.sub(r"\s+", " ", (s or "").strip())


def confirmation_note(rec: dict) -> str:
    return f"{note_date(rec)} 收到确认"


def event_note(rec: dict, category: str) -> str:
    label = {"rejection": "拒信", "interview": "面试邀请", "oa": "OA", "offer": "Offer",
             "confirmation": "收到确认"}.get(category, category)
    subj = sanitize_subject(rec.get("subject") or "")
    prefix = f"{note_date(rec)} {label}"
    return f"{prefix}: {subj}" if subj else prefix


def append_note(old: str, extra: str) -> str:
    old = (old or "").strip()
    extra = (extra or "").strip()
    if not extra:
        return old
    if extra in old:
        return old
    return f"{old}; {extra}" if old else extra


def legacy_normalize_updates(rows: list[dict]) -> list[dict]:
    """Map known old status spellings onto the canonical five. Unknown values are left alone."""
    out = []
    for r in rows:
        raw = (r.get("status") or "").strip()
        new = canonical_status(raw)
        if new and raw != new:
            out.append({
                "row": r["row"],
                "company": r["company"],
                "title": r["title"],
                "old_status": raw,
                "new_status": new,
                "old_note": r.get("note") or "",
                "new_note": append_note(r.get("note") or "", f"状态用词统一：{raw} → {new}"),
                "g_serial": r.get("g_serial") or "",
                "kind": "normalize",
                "message_id": None,
                "subject": "",
                "email_date": "",
                "folder": "",
                "evidence": f"legacy status {raw!r}",
            })
    return out


def propose_for_email(rec: dict, classification: dict, match: dict) -> dict:
    """Return {action: write|review|skip, update?, review?}."""
    cat = classification.get("final") or classification.get("category")
    writeable = bool(classification.get("writeable"))
    kind = match.get("kind")
    row = match.get("row")
    cands = match.get("candidates") or []

    base_review = {
        "action": "review",
        "update": None,
        "review": {
            "message_id": rec.get("id"),
            "account": rec.get("account") or "",
            "from": rec.get("from"),
            "subject": rec.get("subject"),
            "date": rec.get("date"),
            "folder": rec.get("folder"),
            "category": cat,
            "confidence": classification.get("confidence"),
            "rule": classification.get("rule"),
            "reason": classification.get("reason") or match.get("reason"),
            "match_reason": match.get("reason"),
            "candidates": [{"row": c["row"], "company": c["company"], "title": c["title"], "status": c["status"]} for c in cands],
            "llm_company": classification.get("company") or "",
            "llm_title": classification.get("job_title") or "",
            "evidence": classification.get("evidence") or "",
        },
    }

    if cat in ("noise", "other") or not writeable:
        if cat == "noise" and writeable is False and classification.get("reason") != "rule_llm_disagree":
            return {"action": "skip", "update": None, "review": None, "reason": classification.get("reason") or "noise"}
        if cat == "noise" and not classification.get("reason"):
            return {"action": "skip", "update": None, "review": None, "reason": "noise"}
        if not writeable:
            return {**base_review, "review": {**base_review["review"], "reason": classification.get("reason") or "not_writeable"}}
        return {"action": "skip", "update": None, "review": None, "reason": cat}

    if kind != "matched" or row is None:
        return {**base_review, "review": {**base_review["review"], "reason": match.get("reason") or kind}}

    current_raw = (row.get("status") or "").strip()
    current = canonical_status(current_raw) or current_raw
    new_status, note, reason = _status_transition(current_raw, current, cat, rec)
    if reason == "conflict":
        return {**base_review, "review": {**base_review["review"], "reason": "status_conflict",
                                          "candidates": [{"row": row["row"], "company": row["company"],
                                                          "title": row["title"], "status": current_raw}]}}
    if reason == "noop":
        return {"action": "skip", "update": None, "review": None, "reason": "no_change"}

    return {
        "action": "write",
        "update": {
            "row": row["row"],
            "company": row["company"],
            "title": row["title"],
            "old_status": current_raw,
            "new_status": new_status,
            "old_note": row.get("note") or "",
            "new_note": append_note(row.get("note") or "", note),
            "g_serial": row.get("g_serial") or "",
            "kind": cat,
            "message_id": rec.get("id"),
            "subject": rec.get("subject") or "",
            "email_date": rec.get("date") or "",
            "folder": rec.get("folder") or "",
            "evidence": classification.get("evidence") or rec.get("subject") or "",
        },
        "review": None,
    }


def _status_transition(current_raw: str, current: str, cat: str, rec: dict) -> tuple[str, str, str]:
    """Return (new_status, note, reason) where reason is ok | noop | conflict."""
    applied_like = (current_raw or "").strip().lower() in APPLIED_LIKE or current == "Applied"
    empty = not (current_raw or "").strip()

    if cat == "confirmation":
        note = confirmation_note(rec)
        if empty:
            return "Applied", note, "ok"
        if applied_like:
            # Keep/normalize to Applied; append the confirmation note.
            return "Applied", note, "ok"
        # Already OA / Interview / Rejected / Offer: note only, do not change L.
        if current in DECISION:
            return current if current in ("Applied", "OA", "Interview", "Rejected", "Offer") else current_raw, note, "ok"
        return current_raw or "Applied", note, "ok"

    target = {"rejection": "Rejected", "interview": "Interview", "oa": "OA", "offer": "Offer"}[cat]
    note = event_note(rec, cat)

    if current == target or current_raw == target:
        return target, note, "ok"

    if cat == "rejection":
        if current in ("Offer",) or current_raw in ("Offer",):
            return current, note, "conflict"
        return "Rejected", note, "ok"

    if cat == "interview":
        if current in ("Rejected", "Offer"):
            return current, note, "conflict"
        return "Interview", note, "ok"

    if cat == "oa":
        if current in ("Interview", "Rejected", "Offer"):
            return current, note, "conflict"
        return "OA", note, "ok"

    if cat == "offer":
        if current == "Rejected":
            return current, note, "conflict"
        return "Offer", note, "ok"

    return current_raw, note, "noop"


def merge_row_updates(updates: list[dict]) -> list[dict]:
    """Collapse several updates to the same row: keep the latest email for L, append all notes, do not drop flags."""
    # Apply in chronological order so Rejected after confirmation wins.
    def _key(u):
        return u.get("email_date") or ""

    by: dict[int, dict] = {}
    order = []
    for u in sorted(updates, key=_key):
        rn = u["row"]
        if rn not in by:
            by[rn] = dict(u)
            order.append(rn)
            continue
        cur = by[rn]
        # Notes accumulate
        cur["new_note"] = append_note(cur["new_note"], _note_delta(u))
        # Status: confirmation never overrides a decision already chosen; decisions may override Applied.
        if u["kind"] == "confirmation":
            if not cur.get("new_status"):
                cur["new_status"] = "Applied"
        elif u["kind"] in ("rejection", "interview", "oa", "offer", "normalize"):
            # later decision wins if not a weaker confirmation
            if cur["kind"] == "confirmation" or cur["kind"] == "normalize" or _later_wins(cur["new_status"], u["new_status"]):
                cur["new_status"] = u["new_status"]
                cur["kind"] = u["kind"]
                cur["message_id"] = u.get("message_id") or cur.get("message_id")
                cur["subject"] = u.get("subject") or cur.get("subject")
                cur["email_date"] = u.get("email_date") or cur.get("email_date")
                cur["evidence"] = u.get("evidence") or cur.get("evidence")
                cur["folder"] = u.get("folder") or cur.get("folder")
        if not cur.get("old_status") and u.get("old_status") is not None:
            cur["old_status"] = u["old_status"]
    return [by[rn] for rn in order]


def _note_delta(u: dict) -> str:
    old, new = u.get("old_note") or "", u.get("new_note") or ""
    if new.startswith(old) and len(new) > len(old):
        rest = new[len(old):].lstrip(" ;")
        return rest
    return new


def _later_wins(old_status: str, new_status: str) -> bool:
    if old_status == new_status:
        return False
    # Offer/Rejected/Interview/OA should replace Applied; do not let Applied replace them.
    if new_status == "Applied" and old_status in DECISION:
        return False
    return True
