"""Project-level final gate, run before ANY Submit (generic runner and Workday), in addition to a caller's confirm_submit.

Workday re-uses field keys (wd0, wd1, ...) on every wizard step, so answers are tracked per (step/page, label, key),
never per key alone: a failure on step 1 cannot be hidden by a later step's field with the same key.

Blocks (-> PENDING, nothing clicked) when:
  * any required item is still pending for Ryan (any step);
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


def gate_problems(filled: Iterable[dict], pending: dict) -> list[str]:
    problems: list[str] = []
    for p in (pending or {}).values():
        if p.get("required"):
            where = p.get("step") or f"page {p.get('page')}"
            problems.append(f"required item pending on {where}: {str(p.get('field'))[:80]} ({str(p.get('reason'))[:80]})")
    for (where, label, _key), e in latest_answers(filled).items():
        if not e.get("ok", True):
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
