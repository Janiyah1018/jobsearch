"""Item A2 (2026-11-14): Workday step-transition resilience on the local mock tenant, plus the gate's stale-fill rule."""
from apply import final_gate, rules
from test_workday import _run


def test_gate_ignores_stale_late_advance_fills():
    filled = [
        {"step": "My Information", "label": "First Name", "key": "wd3", "attempt": 1, "ok": True, "actual": "LinFeng"},
        {"step": "My Information", "label": "First Name", "key": "wd3", "attempt": 3, "ok": False, "stale": True, "actual": "LinF",
         "note": "error: Locator.click: Timeout 5000ms exceeded."},
    ]
    assert final_gate.gate_problems(filled, {}) == []
    filled[1].pop("stale")
    assert final_gate.gate_problems(filled, {})        # without the stale mark it still blocks


def test_create_account_click_that_does_nothing_is_retried(tmp_path):
    """Salesforce 2026-11-14 run 1: Create Account click had no effect and no error -> FAILED. Now: click again."""
    res, st, xlsx, recorded = _run(tmp_path, "&createnoop=1")
    assert res.status == rules.SUBMITTED and st["submits"] == 1, (res.status, res.errors)
    assert st["noopClicks"] == 1 and st["creates"] == 1 and len(recorded) == 1


def test_menu_left_open_over_the_form_is_dismissed(tmp_path):
    """Salesforce Field of Study: an open list's menu item intercepted the next click (5 s timeouts, gate block)."""
    res, st, *_ = _run(tmp_path, "&openlist=1")
    assert st.get("overlayShown"), st
    assert res.status == rules.SUBMITTED and st["submits"] == 1, (res.status, res.errors)
    step0_fail = [f for f in res.filled if f["page"] == 1 and not f["ok"]]
    assert not step0_fail, step0_fail



def test_job_page_still_loading_waits_for_apply(tmp_path):
    """Panera 2026-11-14: the job page was still the loading dots 2 s after domcontentloaded -> 'Apply button not found'."""
    res, st, *_ = _run(tmp_path, "&slowjob=1")
    assert st.get("slowShown") and res.status == rules.SUBMITTED and st["submits"] == 1, (res.status, res.errors)
