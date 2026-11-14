"""Stuck-page fallback for the Workday wizard (2026-11-14).

When a step still does not advance after the normal planner retries, ONE more LLM call (deepseek-flash, the same client
and metrics as the planner) reads a structured snapshot of the page -- heading, page errors, required-but-empty fields,
fields with errors, the last failed fills -- and proposes field fixes. The proposal is NOT trusted:

* it goes through `answer_planner.enforce`, so every code-level standing rule (AI-use pending, SSN, salary, names,
  covenants, export control, major chain, ...) still wins;
* it may only touch fields that are blocking (error text, required-and-empty, or a failed fill on this step);
* it may never answer a field that is pending for Ryan, and it may only re-answer a field that the planner already
  tried on this step or that a code rule (enforced) answers; any other answer becomes "pending" (required) or "skip";
* it never writes new free text (essays) unless re-fixing a text the planner already wrote;
* it never clicks anything: the wizard loop fills the actions and presses Save and Continue through the usual path,
  which re-checks `on_review()` first and never clicks Submit; Submit stays SubmitGuard-only after the final gate.

Capped per step (FALLBACK_PER_STEP) and per job (FALLBACK_PER_JOB); every use is recorded in res.stuck_fallback and
metrics.json. Disable with APPLY_STUCK_FALLBACK=0.
"""
from __future__ import annotations

import json
import logging
import os
from typing import Optional

from . import rules

log = logging.getLogger("apply.stuck_fallback")

FALLBACK_PER_STEP = 1
FALLBACK_PER_JOB = 3

STUCK_INSTRUCTIONS = (
    "STUCK-PAGE MODE. This step did NOT advance after several Save and Continue attempts. stuck_snapshot lists the page "
    "errors, the required fields that are still empty, the fields showing errors, and the fills that failed. Find the cause "
    "and return corrected actions ONLY for those blocking fields (every other key: action \"skip\"). Typical causes: an "
    "invalid format (date, phone, number), an option text that does not exactly match the field's options, a required "
    "field that appeared after an earlier answer, or a dropdown left unconfirmed. Follow all hard rules: never invent a "
    "fact; if a blocking required field needs a fact you do not have, return \"pending\". Also return a short "
    "\"diagnosis\" string. You cannot click buttons and must never try to submit the application."
)


def enabled() -> bool:
    return os.environ.get("APPLY_STUCK_FALLBACK", "1").strip() not in ("0", "false", "no", "off")


def blocking_fields(snap, step: str, filled: list[dict], page_errors: list[str]) -> dict[str, str]:
    """key -> why the field blocks the step (error text / required empty / failed fill on this step)."""
    failed_labels = {}
    for e in filled or []:
        if e.get("step") == step and not e.get("stale"):
            failed_labels[e.get("label")] = e  # latest fill per label on this step
    out: dict[str, str] = {}
    for f in snap.fields:
        if f.errors:
            out[f.key] = "error: " + "; ".join(f.errors)[:200]
        elif f.required and not str(f.value or "").strip():
            out[f.key] = "required and empty"
        else:
            last = failed_labels.get(f.label)
            if last is not None and not last.get("ok", True):
                out[f.key] = f"last fill failed: {str(last.get('note') or last.get('actual') or '')[:160]}"
    return out


def snapshot(snap, step: str, blocking: dict[str, str], page_errors: list[str], history: list[str]) -> dict:
    """Structured, size-capped view of the stuck page for the LLM (and for the run record)."""
    return {
        "step": step,
        "page_errors": [str(e)[:200] for e in (page_errors or [])][:10],
        "blocking": [dict(f.for_llm(), why=blocking[f.key]) for f in snap.fields if f.key in blocking][:25],
        "previous_attempt_notes": [h[:600] for h in (history or [])[-4:]],
    }


def propose(planner, snap, step: str, history: list[str], page_errors: list[str], filled: list[dict],
            pending: dict, attempt: int) -> tuple[list, dict]:
    """One LLM call -> (planned actions after enforce + fallback restrictions, record for res.stuck_fallback)."""
    from .answer_planner import PlannedAction, build_messages, enforce
    blocking = blocking_fields(snap, step, filled, page_errors)
    snap_view = snapshot(snap, step, blocking, page_errors, history)
    record = {"step": step, "attempt": attempt + 1, "blocking": list(blocking.values())[:20], "diagnosis": "",
              "proposed": [], "applied": [], "dropped": []}
    if not blocking and not page_errors:
        record["diagnosis"] = "nothing blocking found in the snapshot; no LLM call"
        return [], record
    messages = build_messages(planner.ctx, snap, attempt, history)
    page = json.loads(messages[-1]["content"])
    page["mode"] = "STUCK_PAGE_DIAGNOSIS"
    page["instructions"] = STUCK_INSTRUCTIONS
    page["stuck_snapshot"] = snap_view
    messages[-1] = {"role": "user", "content": json.dumps(page, ensure_ascii=False)}
    try:
        data = planner.client.complete_json(messages) or {}
    except Exception as e:  # noqa: BLE001
        record["diagnosis"] = f"fallback LLM call failed: {e}"[:300]
        return [], record
    record["diagnosis"] = str(data.get("diagnosis") or "")[:500]
    raw = [a for a in (data.get("actions") or data.get("fixes") or []) if isinstance(a, dict)]
    record["proposed"] = [{"key": a.get("key"), "action": a.get("action"), "value": a.get("value")} for a in raw][:30]
    planned = enforce(list(snap.fields), raw, planner.ctx)
    tried = {e.get("label") for e in filled or [] if e.get("step") == step and not e.get("stale")}
    out = []
    for pa in planned:
        f = snap.field(pa.key)
        if f is None:
            continue
        pk = f"{step}:{f.label}:{f.entry_index}"
        if f.key not in blocking:
            out.append(PlannedAction(f.key, "skip", None, "fallback: field is not blocking"))
            continue
        if pk in pending:  # a decision left for Ryan stays his
            out.append(PlannedAction(f.key, "pending", None, pending[pk].get("reason") or "pending for Ryan"))
            record["dropped"].append(f"{f.label[:60]}: pending for Ryan")
            continue
        if pa.action in ("fill", "select", "check", "uncheck") and not pa.enforced and f.label not in tried:
            # an answer nobody (rules / planner) gave before: not the fallback's call
            why = "fallback: question not answered by the planner or a standing rule; left for Ryan"
            out.append(PlannedAction(f.key, "pending" if f.required else "skip", None, why))
            record["dropped"].append(f"{f.label[:60]}: new answer not covered by rules")
            continue
        if f.type == "textarea" and pa.action == "fill" and not pa.enforced and f.label not in tried:
            out.append(PlannedAction(f.key, "pending" if f.required else "skip", None, "fallback: no new free text"))
            record["dropped"].append(f"{f.label[:60]}: new free text")
            continue
        out.append(pa)
        if pa.action not in ("skip",):
            record["applied"].append({"label": f.label[:80], "action": pa.action,
                                      "value": pa.value if not rules.is_ssn_question(f.label) else None,
                                      "enforced": pa.enforced})
    return out, record
