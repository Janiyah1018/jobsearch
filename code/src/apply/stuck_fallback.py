"""Stuck-page fallback for the Workday wizard (2026-11-14).

When a step still does not advance after the normal planner retries, ONE more LLM call (deepseek-flash, the same client
and metrics as the planner) reads a structured snapshot of the page -- heading, page errors, required-but-empty fields,
fields with errors, the last failed fills -- and proposes field fixes. The proposal is NOT trusted:

* it goes through `answer_planner.enforce`, so every code-level standing rule (AI-use pending, SSN, salary, names,
  covenants, export control, major chain, ...) still wins;
* it may only touch fields that are blocking (error text, required-and-empty, or a failed fill on this step);
* it may never answer a field that is pending for the applicant, and it may only re-answer a field that the planner already
  tried on this step or that a code rule (enforced) answers; any other answer becomes "pending" (required) or "skip";
* it never writes new free text (essays) unless re-fixing a text the planner already wrote;
* it never clicks anything: the wizard loop fills the actions and presses Save and Continue through the usual path,
  which re-checks `on_review()` first and never clicks Submit; Submit stays SubmitGuard-only after the final gate.

2026-11-15 fixes after trial 3 (2 uses, 0 rescued):
* commit failures are fixed in code, not by the LLM: a blocking field that already SHOWS the value we filled but still
  carries a Workday error (HPE: textarea text visible, "required and must have a value") is re-typed with real key
  events (mode "retype"); no LLM call when that is the only blocker. Before, the filler saw the value and skipped it.
* the LLM sees what was tried: each blocking field carries last_attempt (value / read-back / ok / note) and
  value_shown_but_rejected, like AIHawk's tool-result feedback and career-ops Step 7b's fresh read-back.
* a free-format code rule (graduation date, start date, salary, ...) whose value is not one of a choice field's options
  is a misfire (T-Mobile: '40 hours/week' select got 'May 2028', and enforce overrode the model's correct 'Yes'): the
  model's answer is used if it is one of the options and the planner already answered that field; else pending.

Capped per step (FALLBACK_PER_STEP) and per job (FALLBACK_PER_JOB); every use is recorded in res.stuck_fallback and
metrics.json. Disable with APPLY_STUCK_FALLBACK=0.
"""
from __future__ import annotations

import json
import logging
import os
import re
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


# rules that produce a free-format value (date, money, URL, title); on a choice field with options that do not contain
# it, the rule matched the wrong question. Sensitive rules (record, export, Hispanic, veteran, ...) pick from the
# field's own options or go pending, so they never land here.
FORMAT_RULES = {"graduation", "grad_year", "start_date", "salary", "github", "current_title", "wotc_dob"}
CHOICE_TYPES = ("select", "radio", "button_group", "combobox", "multiselect", "checkbox_group")


def last_attempts(filled: list[dict], step: str) -> dict[str, dict]:
    out = {}
    for e in filled or []:
        if e.get("step") == step and not e.get("stale"):
            out[e.get("label")] = e  # latest fill per label on this step
    return out


def _attempt_view(e: Optional[dict]) -> Optional[dict]:
    if not e:
        return None
    return {"value": e.get("value"), "read_back": str(e.get("actual") or "")[:200], "ok": bool(e.get("ok", True)),
            "note": str(e.get("note") or "")[:160]}


def _same(a, b) -> bool:
    n = lambda v: " ".join(str(v or "").lower().split())
    return bool(n(a)) and n(a) == n(b)


_EMPTY_ERR = re.compile(r"required|must have a value|can ?not be (blank|empty)|is empty|enter a value|"
                        r"please (fill|complete|answer|select)|select one or more", re.I)


def commit_failure(f, last: Optional[dict]) -> bool:
    """The field SHOWS a value but Workday's error says it is empty/required: the widget never registered the input
    (HPE 2026-11-14 textarea). Re-entering the same value with key events is the fix; a new answer is not. A format
    error ('digits only') is a value problem and goes to the LLM as before."""
    shown = str(f.value or "").strip()
    if not f.errors or not shown or not _EMPTY_ERR.search(" ".join(f.errors)):
        return False
    if last is not None and isinstance(last.get("value"), str) and last.get("value").strip():
        return _same(last.get("value"), shown) or _same(last.get("actual"), shown) or f.type in ("text", "textarea")
    return True


def blocking_fields(snap, step: str, filled: list[dict], page_errors: list[str]) -> dict[str, str]:
    """key -> why the field blocks the step (error text / required empty / failed fill on this step)."""
    failed_labels = last_attempts(filled, step)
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


def snapshot(snap, step: str, blocking: dict[str, str], page_errors: list[str], history: list[str],
             filled: Optional[list[dict]] = None) -> dict:
    """Structured, size-capped view of the stuck page for the LLM (and for the run record)."""
    last = last_attempts(filled or [], step)
    rows = []
    for f in snap.fields:
        if f.key not in blocking:
            continue
        row = dict(f.for_llm(), why=blocking[f.key])
        if (la := _attempt_view(last.get(f.label))) is not None:
            row["last_attempt"] = la
        if f.errors and str(f.value or "").strip():
            row["value_shown_but_rejected"] = True
        rows.append(row)
    return {
        "step": step,
        "page_errors": [str(e)[:200] for e in (page_errors or [])][:10],
        "blocking": rows[:25],
        "previous_attempt_notes": [h[:600] for h in (history or [])[-4:]],
    }


def _is_option(value, options: list[str]) -> bool:
    vals = value if isinstance(value, list) else [value]
    return all(rules.best_option(str(v or ""), options) is not None for v in vals)


def propose(planner, snap, step: str, history: list[str], page_errors: list[str], filled: list[dict],
            pending: dict, attempt: int) -> tuple[list, dict]:
    """One LLM call -> (planned actions after enforce + fallback restrictions, record for res.stuck_fallback)."""
    from .answer_planner import PlannedAction, build_messages, enforce
    blocking = blocking_fields(snap, step, filled, page_errors)
    snap_view = snapshot(snap, step, blocking, page_errors, history, filled)
    record = {"step": step, "attempt": attempt + 1, "blocking": list(blocking.values())[:20], "diagnosis": "",
              "proposed": [], "applied": [], "dropped": [], "snapshot": snap_view}
    if not blocking and not page_errors:
        record["diagnosis"] = "nothing blocking found in the snapshot; no LLM call"
        return [], record
    # 1) commit failures: re-enter the already-decided value with real key events (no LLM, no new answer)
    last = last_attempts(filled, step)
    retype: dict[str, PlannedAction] = {}
    for f in snap.fields:
        if f.key in blocking and commit_failure(f, last.get(f.label)):
            pk = f"{step}:{f.label}:{f.entry_index}"
            if pk in pending:
                continue
            la = last.get(f.label) or {}
            val = la.get("value") if la.get("value") not in (None, "") else f.value
            act = "fill" if f.type in ("text", "textarea") else "select"
            retype[f.key] = PlannedAction(f.key, act, val, "fallback: value shown but not committed; re-typed",
                                          mode="retype")
            record["applied"].append({"label": f.label[:80], "action": act + " (retype)",
                                      "value": val if not rules.is_ssn_question(f.label) else None, "enforced": ""})
    if retype and set(retype) >= set(blocking):
        record["diagnosis"] = "value shown but not committed by the page; re-entering it with key events (no LLM call)"
        return [retype.get(f.key) or PlannedAction(f.key, "skip", None, "fallback: field is not blocking")
                for f in snap.fields], record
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
    raw_by_key = {a.get("key"): a for a in raw}
    tried = set(last)
    out = []
    for pa in planned:
        f = snap.field(pa.key)
        if f is None:
            continue
        pk = f"{step}:{f.label}:{f.entry_index}"
        if f.key in retype:
            out.append(retype[f.key])
            continue
        if f.key not in blocking:
            out.append(PlannedAction(f.key, "skip", None, "fallback: field is not blocking"))
            continue
        if pk in pending:  # a decision left for the applicant stays his
            out.append(PlannedAction(f.key, "pending", None, pending[pk].get("reason") or "pending for the applicant"))
            record["dropped"].append(f"{f.label[:60]}: pending for the applicant")
            continue
        if pa.enforced in FORMAT_RULES and pa.action == "select" and f.type in CHOICE_TYPES and f.options \
                and not _is_option(pa.value, f.options):
            # the rule matched the wrong question: its value cannot even be selected here
            m, rule = raw_by_key.get(f.key) or {}, pa.enforced
            idx = rules.best_option(str(m.get("value") or ""), f.options) \
                if str(m.get("action", "")).lower() in ("select", "fill") and not isinstance(m.get("value"), list) else None
            if idx is not None and f.label in tried and not f.forced_pending:
                pa = PlannedAction(f.key, "select", f.options[idx],
                                   f"fallback: rule '{rule}' value {str(pa.value)[:40]!r} is not an option; "
                                   f"model's answer used")
                record["dropped"].append(f"{f.label[:60]}: rule {rule} value not an option, model's option used")
            else:
                out.append(PlannedAction(f.key, "pending" if f.required else "skip", None,
                                         "fallback: rule value is not an option and no valid model answer"))
                record["dropped"].append(f"{f.label[:60]}: rule value not an option")
                continue
        if pa.action in ("fill", "select", "check", "uncheck") and not pa.enforced and f.label not in tried:
            # an answer nobody (rules / planner) gave before: not the fallback's call
            why = "fallback: question not answered by the planner or a standing rule; left for the applicant"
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
