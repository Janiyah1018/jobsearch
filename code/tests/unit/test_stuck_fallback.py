"""Item A3 (2026-11-14): the Workday stuck-page fallback (stuck_fallback.py) - restrictions (pure) and end-to-end on the mock."""
import json

import pytest

pytestmark = pytest.mark.browser
from apply import final_gate, rules, stuck_fallback, workday
from apply.answer_planner import AnswerPlanner, Context, LLMStats
from apply.form_reader import Field, Snapshot
from test_workday import WDClient, _run


def _snap(fields):
    return Snapshot(url="u", title="t", heading="Application Questions", doc="", fields=fields, buttons=[], page_errors=[],
                    captcha=False, text="")


def _fld(key, label, typ="text", req=True, value="", errors=None):
    return Field(key, 0, key, typ, label, req, value, [], list(errors or []))


class StuckClient(WDClient):
    """Normal answers like WDClient; in STUCK_PAGE_DIAGNOSIS mode it 'fixes' the blocking fields it is shown."""
    def __init__(self, fixes):
        super().__init__()
        self.fixes, self.stuck_calls = fixes, 0

    def complete_json(self, messages):
        page = json.loads(messages[-1]["content"])
        if page.get("mode") != "STUCK_PAGE_DIAGNOSIS":
            return super().complete_json(messages)
        self.stats.calls += 1
        self.stuck_calls += 1
        assert "stuck_snapshot" in page and page["stuck_snapshot"]["blocking"], page.get("stuck_snapshot")
        acts = []
        for f in page["fields"]:
            v = next((val for lab, val in self.fixes.items() if lab in f["label"].lower()), None)
            acts.append({"key": f["key"], "action": "fill" if v else "skip", "value": v})
        return {"diagnosis": "format / missing answer", "actions": acts}


def _run_with(tmp_path, query, client, **kw):
    import test_workday
    orig = test_workday.WDClient
    test_workday.WDClient = lambda: client
    try:
        return _run(tmp_path, query, **kw)
    finally:
        test_workday.WDClient = orig


class _FakeClient:
    def __init__(self, data):
        self.data, self.stats, self.calls = data, LLMStats(), 0

    def complete_json(self, messages):
        self.calls += 1
        return self.data


def _planner(data):
    ctx = Context(all_info="", form_answers="", resume_text="", role_category="SWE", salary=rules.choose_salary("SWE"))
    return AnswerPlanner(ctx, client=_FakeClient(data))


def test_fallback_only_refixes_tried_or_rule_fields_and_keeps_pending():
    step = "Application Questions"
    phone = _fld("wd0", "Phone Number", value="555-010-0199", errors=["Phone Number must contain digits only."])
    newq = _fld("wd1", "Which Acme product do you use most?")
    ai = _fld("wd2", "Did you use AI tools such as ChatGPT to help complete this application?", typ="textarea")
    fine = _fld("wd3", "City", value="Springfield")
    nda = _fld("wd4", "Are you bound by a non-compete agreement?", typ="text")
    filled = [{"step": step, "label": "Phone Number", "key": "wd0", "attempt": 1, "ok": True, "actual": "555-010-0199"}]
    pending = {f"{step}:{ai.label}:None": {"field": ai.label, "reason": "AI-use question: the applicant answers", "required": True}}
    pl = _planner({"diagnosis": "phone format", "actions": [
        {"key": "wd0", "action": "fill", "value": "5550100199"},
        {"key": "wd1", "action": "fill", "value": "Acme Widget"},
        {"key": "wd2", "action": "fill", "value": "No"},
        {"key": "wd3", "action": "fill", "value": "Boston"},
        {"key": "wd4", "action": "fill", "value": "Yes"}]})
    acts, rec = stuck_fallback.propose(pl, _snap([phone, newq, ai, fine, nda]), step, ["attempt 4: stayed"],
                                       ["Errors found"], filled, pending, 4)
    by = {a.key: a for a in acts}
    assert by["wd0"].action == "fill" and by["wd0"].value == "5550100199"      # re-fix of a field the planner tried
    assert by["wd1"].action == "pending"                                       # new question: the applicant's, not the fallback's
    assert by["wd2"].action == "pending"                                       # AI-use stays the applicant's
    assert by["wd3"].action == "skip"                                          # not blocking: untouched
    assert by["wd4"].action == "fill" and by["wd4"].value == "No"              # standing rule (covenant = No) wins
    assert rec["diagnosis"] == "phone format" and pl.client.calls == 1
    assert any("not covered" in d for d in rec["dropped"])


def test_fallback_without_blocking_fields_makes_no_call():
    pl = _planner({"actions": []})
    acts, rec = stuck_fallback.propose(pl, _snap([_fld("wd0", "City", value="Springfield")]), "S", [], [], [], {}, 4)
    assert acts == [] and pl.client.calls == 0


def test_fallback_can_be_disabled(monkeypatch):
    monkeypatch.setenv("APPLY_STUCK_FALLBACK", "0")
    assert not stuck_fallback.enabled()


def test_stuck_step_fallback_fixes_format_and_submits_once(tmp_path, monkeypatch):
    monkeypatch.setattr(workday, "MAX_RETRIES", 1)
    client = StuckClient({"phone number": "5550100199"})
    res, st, *_ = _run_with(tmp_path, "&badphone=1", client)
    assert client.stuck_calls == 1
    assert res.status == rules.SUBMITTED and st["submits"] == 1, (res.status, res.errors)
    assert st["phone"] == "5550100199" and st["phoneErrors"] >= 2
    assert res.stuck_fallback and res.stuck_fallback[0]["outcome"] == "advanced"
    m = json.loads((tmp_path / "run" / "metrics.json").read_text())
    assert m["stuck_fallback"]["uses"] == 1 and m["stuck_fallback"]["advanced"] == 1


def test_stuck_on_uncovered_required_question_goes_pending_never_submits(tmp_path, monkeypatch):
    monkeypatch.setattr(workday, "MAX_RETRIES", 1)
    client = StuckClient({"acme product": "Acme Widget"})
    res, st, *_ = _run_with(tmp_path, "&newq=1", client)
    assert res.status == rules.PENDING and st["submits"] == 0 and not res.submit_clicked, (res.status, res.errors)
    assert any("Acme product" in p["field"] for p in res.pending_items), res.pending_items
    assert client.stuck_calls == 1 and res.stuck_fallback[0]["dropped"]


def test_fallback_disabled_keeps_old_behaviour(tmp_path, monkeypatch):
    monkeypatch.setattr(workday, "MAX_RETRIES", 1)
    monkeypatch.setenv("APPLY_STUCK_FALLBACK", "0")
    client = StuckClient({"phone number": "5550100199"})
    res, st, *_ = _run_with(tmp_path, "&badphone=1", client)
    assert client.stuck_calls == 0 and res.status == rules.FAILED and st["submits"] == 0, (res.status, res.errors)


def test_commit_failure_is_retyped_without_llm_call():
    """HPE 2026-11-14: textarea shows the planner's text but Workday says 'required and must have a value'."""
    step = "Application Questions"
    lab = "For those locations or countries in which you are seeking employment, indicate all locations ... (N/A)."
    ta = _fld("wd6", lab, typ="textarea", value="United States",
              errors=[f"Error: The field {lab} is required and must have a value."])
    filled = [{"step": step, "label": lab, "key": "wd6", "attempt": 4, "ok": True, "value": "United States",
               "actual": "United States"}]
    pl = _planner({"actions": []})
    acts, rec = stuck_fallback.propose(pl, _snap([ta, _fld("wd7", "City", value="Springfield")]), step, [],
                                       ["Errors Found"], filled, {}, 4)
    by = {a.key: a for a in acts}
    assert by["wd6"].action == "fill" and by["wd6"].value == "United States" and by["wd6"].mode == "retype"
    assert by["wd7"].action == "skip" and pl.client.calls == 0
    # the filler must not skip a flagged field as 'already has value'
    assert workday.already_has_value(ta, by["wd6"]) is None


def test_format_error_still_goes_to_llm():
    phone = _fld("wd0", "Phone Number", value="555-010-0199", errors=["Phone Number must contain digits only."])
    assert not stuck_fallback.commit_failure(phone, {"value": "555-010-0199", "actual": "555-010-0199"})


def test_misfired_format_rule_on_choice_field_uses_models_option(monkeypatch):
    """T-Mobile 2026-11-14: the '40 hours/week' Yes/No select got the graduation rule's 'May 2028' (not an option);
    enforce overrode the fallback's correct 'Yes'. Simulate the old misfire."""
    monkeypatch.setattr(rules, "is_fulltime_grad_availability_question", lambda label: True)
    step = "Application Questions 2 of 2"
    lab = ("This internship requires availability for full-time hours (40 hours per week) during regular business hours "
           "(Monday–Friday). Are you available to work full-time (40 hours per week), Monday through Friday, during "
           "normal business hours throughout the internship period?")
    sel = Field("wd1", 0, "wd1", "select", lab, True, "", ["Yes", "No"], [])
    filled = [{"step": step, "label": lab, "key": "wd1", "attempt": 4, "ok": False, "value": "May 2028",
               "actual": "", "note": "option not found"}]
    pl = _planner({"diagnosis": "May 2028 is not an option", "actions": [{"key": "wd1", "action": "select", "value": "Yes"}]})
    acts, rec = stuck_fallback.propose(pl, _snap([sel]), step, [], [], filled, {}, 4)
    assert acts[0].action == "select" and acts[0].value == "Yes", acts
    snap_row = rec["snapshot"]["blocking"][0]
    assert snap_row["last_attempt"]["value"] == "May 2028" and snap_row["options"] == ["Yes", "No"]
    # no valid model answer -> pending, never the unselectable rule value
    pl2 = _planner({"actions": [{"key": "wd1", "action": "select", "value": "Maybe"}]})
    acts2, _ = stuck_fallback.propose(pl2, _snap([sel]), step, [], [], filled, {}, 4)
    assert acts2[0].action == "pending"
