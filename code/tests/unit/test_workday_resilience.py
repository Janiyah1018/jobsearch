"""Item A2 (2026-11-14): Workday step-transition resilience on the local mock tenant, plus the gate's stale-fill rule."""
import pytest

pytestmark = pytest.mark.browser

from apply import final_gate, rules
from test_workday import _run


def test_gate_ignores_stale_late_advance_fills():
    filled = [
        {"step": "My Information", "label": "First Name", "key": "wd3", "attempt": 1, "ok": True, "actual": "Avery"},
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


def test_slow_prompt_search_results_are_awaited(tmp_path):
    """Panera/Highmark/the school 2026-11-14: search results came >1.2 s after Enter, so 'Statistics' looked missing and the
    major fell back to Mathematics. With a virtualized open list and 2.5 s search latency the chain must reach Statistics."""
    res, st, *_ = _run(tmp_path, "&noml=1&slowsearch=1")
    assert st["edu"][0]["field"] == "Statistics", st["edu"]
    assert res.status == rules.SUBMITTED and st["submits"] == 1, (res.status, res.errors)


class _FakeOpts:
    def __init__(self, page): self.page = page
    def all_inner_texts(self): return self.page.current()


class _FakePage:
    """Prompt whose search results replace the stale alphabetical list only after `delay_ms`."""
    def __init__(self, stale, results, delay_ms):
        self.t, self.stale, self.results, self.delay = 0, stale, results, delay_ms
    def current(self): return self.results if self.t >= self.delay else self.stale
    def wait_for_timeout(self, ms): self.t += ms
    def locator(self, _sel): return _FakeOpts(self)


class _FakeInp:
    def fill(self, _v): pass
    def press(self, _k): pass


def test_search_prompt_waits_for_late_results():
    from apply import workday
    stale = ["Accounting", "Advertising"]
    page = _FakePage(stale, ["Statistics", "Statistics"], 2500)
    _, texts, i = workday._search_prompt(page, _FakeInp(), "Statistics", stale)
    assert i is not None and texts[i] == "Statistics"
    page = _FakePage(stale, ["Computer and Information Science"], 1500)
    _, texts, i = workday._search_prompt(page, _FakeInp(), "Computer Science", stale)
    assert i is None and page.t < 6000            # settled results without a match stop early


def test_major_loose_match_workday_names():
    from apply import workday
    opts = ["Accounting", "Computer and Information Science", "Computer Engineering", "Mathematics"]
    assert opts[workday._best(opts, "Computer Science", loose=True)] == "Computer and Information Science"
    assert workday._best(opts, "Computer Science") is None            # strict matching unchanged elsewhere
    opts2 = ["Computer Science and Engineering", "Computer Science (CS)"]
    assert workday._best(opts2, "Computer Science", loose=True) is not None
    from apply import rules
    for o in ("Computer and Information Science", "Computer/Information Science", "Computer Science and Engineering"):
        assert rules.major_value_ok(o), o


class _LoadingPage(_FakePage):
    """Stale list -> empty (loading) for a while -> results."""
    def current(self):
        if self.t < 600:
            return self.stale
        return self.results if self.t >= self.delay else []


def test_search_prompt_empty_loading_state_is_not_no_match():
    from apply import workday
    stale = ["Accounting", "Advertising"]
    page = _LoadingPage(stale, ["Statistics"], 3000)
    _, texts, i = workday._search_prompt(page, _FakeInp(), "Statistics", stale)
    assert i is not None and texts[i] == "Statistics"


def test_saved_draft_mathematics_is_upgraded(tmp_path):
    """BMS 2026-11-14: the saved draft kept the old Mathematics fallback; a better family must replace it."""
    res, st, *_ = _run(tmp_path, "&mathdraft=1")
    assert st["edu"][0]["field"].strip() == "Machine Learning", st["edu"]
    assert res.status == rules.SUBMITTED and st["submits"] == 1, (res.status, res.errors)
