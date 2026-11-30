"""Single protected Submit path (KNOWN_ISSUES #4): SubmitGuard unit rules + Workday retry-loop / unconfirmed cases."""
import time

import pytest

pytestmark = pytest.mark.browser
from apply import rules, workday
from apply.submit_guard import LOCK_NAME, SubmitBlocked, SubmitGuard


class FakeLoc:
    def __init__(self, n=1, fail=False):
        self.n, self.fail, self.clicks = n, fail, 0

    def count(self):
        return self.n

    def click(self, timeout=0):
        self.clicks += 1
        if self.fail:
            raise TimeoutError("click timed out")


def test_refuses_without_fresh_approval(tmp_path):
    g, loc = SubmitGuard(tmp_path), FakeLoc()
    with pytest.raises(SubmitBlocked, match="approval"):
        g.click_submit(loc)
    assert loc.clicks == 0 and not (tmp_path / LOCK_NAME).exists()


def test_approval_expires(tmp_path):
    g, loc = SubmitGuard(tmp_path, ttl_s=0.01), FakeLoc()
    g.approve()
    time.sleep(0.05)
    with pytest.raises(SubmitBlocked):
        g.click_submit(loc)
    assert loc.clicks == 0


@pytest.mark.parametrize("n", [0, 2])
def test_selector_must_match_exactly_one(tmp_path, n):
    g, loc = SubmitGuard(tmp_path), FakeLoc(n)
    g.approve()
    with pytest.raises(SubmitBlocked, match="exactly 1"):
        g.click_submit(loc)
    assert loc.clicks == 0 and not g.locked


def test_single_use_and_lock_written_before_click(tmp_path):
    g, loc = SubmitGuard(tmp_path), FakeLoc(fail=True)
    g.approve()
    with pytest.raises(TimeoutError):
        g.click_submit(loc)
    assert g.locked and g.clicked and loc.clicks == 1     # a crashed click still counts as clicked
    g.approve()
    with pytest.raises(SubmitBlocked, match="lock"):
        g.click_submit(FakeLoc())


def test_existing_lock_blocks_a_new_run(tmp_path):
    (tmp_path / LOCK_NAME).write_text("earlier")
    g = SubmitGuard(tmp_path)
    g.approve()
    with pytest.raises(SubmitBlocked, match="lock"):
        g.click_submit(FakeLoc())


def test_continuation_only_once_after_own_click(tmp_path):
    g = SubmitGuard(tmp_path)
    with pytest.raises(SubmitBlocked):
        g.click_submit(FakeLoc(), continuation=True)
    g.approve()
    g.click_submit(FakeLoc())
    g.click_submit(FakeLoc(), continuation=True)
    with pytest.raises(SubmitBlocked):
        g.click_submit(FakeLoc(), continuation=True)


def test_unconfirmed_maps_to_not_submitted():
    assert rules.map_status(rules.UNCONFIRMED) == rules.TRACK_NOT_SUBMITTED


# ---------------------------------------------------------------- Workday mock
from test_workday import _run  # noqa: E402


def test_stale_step_name_on_review_never_clicks_submit_without_gate(tmp_path):
    """Review keeps the 'Self Identify' header: the retry loop must hand over to the gate, not press the footer."""
    res, st, *_ = _run(tmp_path, "&stale=1", gate=lambda r, p: False)
    assert st["submits"] == 0 and res.status == rules.PENDING, (res.status, res.errors)
    assert not res.submit_clicked and not (tmp_path / "run" / LOCK_NAME).exists()


def test_stale_review_with_gate_submits_exactly_once(tmp_path):
    res, st, *_ = _run(tmp_path, "&stale=1")
    assert res.status == rules.SUBMITTED and st["submits"] == 1, (res.status, res.errors)


def test_clicked_but_unconfirmed_is_never_retried(tmp_path, monkeypatch):
    monkeypatch.setattr(workday, "CONFIRM_WAIT_S", 3)
    res, st, *_ = _run(tmp_path, "&noconfirm=1")
    assert res.status == rules.UNCONFIRMED and st["submits"] == 1, (res.status, res.errors)
    assert res.submit_clicked and not res.resubmit_safe and res.applicant_status == rules.TRACK_NOT_SUBMITTED
    assert (tmp_path / "run" / LOCK_NAME).exists()
    res2, st2, *_ = _run(tmp_path, "")          # same job dir again: the lock stops any second Submit
    assert st2["submits"] == 0 and res2.status == rules.FAILED and not res2.resubmit_safe, (res2.status, res2.errors)
