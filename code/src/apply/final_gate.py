"""Project-level final gate, run before ANY Submit (generic runner and Workday), in addition to a caller's confirm_submit.

Workday re-uses field keys (wd0, wd1, ...) on every wizard step, so answers are tracked per (step/page, label, key),
never per key alone: a failure on step 1 cannot be hidden by a later step's field with the same key.

Blocks (-> PENDING, nothing clicked) when:
  * any required item is still pending for the applicant (any step);
  * the LATEST fill of any field on any step/page reported ok=False (wrong or empty value left on the form).
"""
from __future__ import annotations

from typing import Iterable


def answer_slot(entry: dict) -> tuple:
    """Identity of one form answer: step (Workday) or page number, then label and key."""
    where = entry.get("step") or f"page {entry.get('page')}"
    return (str(where), str(entry.get("label") or ""), str(entry.get("key") or ""))


def latest_answers(filled: Iterable[dict]) -> dict[tuple, dict]:
    """Last fill per (step/page, label, key). Later entries in res.filled are later attempts."""
    out: dict[tuple, dict] = {}
    for e in filled or []:
        out[answer_slot(e)] = e
    return out


def _stale_empty_retry(filled: Iterable[dict]) -> set[tuple]:
    """Same (step, label, key): an earlier fill was ok with a visible value, then a later retry reported ok=False
    with an empty actual (failed re-open / could not re-read chips). Do not treat the retry as having cleared the field."""
    groups: dict[tuple, list] = {}
    for e in filled or []:
        groups.setdefault(answer_slot(e), []).append(e)
    out: set[tuple] = set()
    for slot, evts in groups.items():
        last = evts[-1]
        if last.get("ok", True) or str(last.get("actual") or "").strip():
            continue
        if any(e.get("ok", True) and str(e.get("actual") or "").strip() for e in evts[:-1]):
            out.add(slot)
    return out


def _superseded(latest: dict[tuple, dict]) -> set[tuple]:
    """A failed fill whose field was re-rendered with a NEW key (tab switch / React remount) and then filled OK in a
    strictly later attempt on the same step/page with the same label. One later OK fill clears at most one failure,
    so two failed same-label entries need two later OK fills."""
    ok_later: dict[tuple, list] = {}
    for (where, label, key), e in latest.items():
        if e.get("ok", True) and e.get("attempt"):
            ok_later.setdefault((where, label), []).append((int(e["attempt"]), key))
    out: set[tuple] = set()
    for slot, e in sorted(latest.items(), key=lambda kv: int(kv[1].get("attempt") or 0)):
        if e.get("ok", True) or not e.get("attempt"):
            continue
        cands = ok_later.get(slot[:2], [])
        hit = next((c for c in cands if c[0] > int(e["attempt"]) and c[1] != slot[2]), None)
        if hit:
            cands.remove(hit)
            out.add(slot)
    return out


def gate_problems(filled: Iterable[dict], pending: dict) -> list[str]:
    problems: list[str] = []
    # fills that failed because the wizard had already moved to the next step (late advance) belong to a page that
    # is gone; the earlier attempt's answers for that step stand
    filled = [e for e in (filled or []) if not e.get("stale")]
    for p in (pending or {}).values():
        if p.get("required"):
            where = p.get("step") or f"page {p.get('page')}"
            problems.append(f"required item pending on {where}: {str(p.get('field'))[:80]} ({str(p.get('reason'))[:80]})")
    latest = latest_answers(filled)
    stale = _superseded(latest) | _stale_empty_retry(filled)
    for (where, label, _key), e in latest.items():
        if not e.get("ok", True) and (where, label, _key) not in stale:
            problems.append(f"fill failed on {where}: {label[:80]} -> {str(e.get('note') or e.get('actual') or '')[:80]}")
    return problems


def check(res, pending: dict) -> bool:
    """True when the form may be submitted. Otherwise appends the reasons to res.errors and res.gate_problems."""
    problems = gate_problems(getattr(res, "filled", []), pending)
    if problems:
        res.errors.append("project final gate blocked Submit: " + "; ".join(problems[:8])[:900])
        try:
            res.gate_problems = problems
        except Exception:  # noqa: BLE001
            pass
    return not problems
