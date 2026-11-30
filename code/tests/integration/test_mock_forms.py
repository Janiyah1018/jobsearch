"""Integration: real runner + real OpenAI + headless Chromium against local mock forms.

Run with:  RUN_INTEGRATION=1 APPLY_ALL_INFO=... APPLY_RESUME=... pytest tests/integration -s
"""
import functools
import http.server
import json
import os
import threading
from pathlib import Path

import pytest

from apply import rules
from apply import config, templates
from apply.answer_planner import AnswerPlanner
from apply.runner import build_context, run_application

pytestmark = [pytest.mark.integration,
              pytest.mark.skipif(os.environ.get("RUN_INTEGRATION") != "1", reason="set RUN_INTEGRATION=1")]

HERE = Path(__file__).parent
ALL_INFO = str(config.path("all_info"))   # env APPLY_ALL_INFO overrides
RESUME = os.environ.get("APPLY_RESUME") or str(templates.for_direction("SWE").pdf)
OUT = Path(os.environ.get("APPLY_TEST_OUT") or config.path("runs_dir") / "integration")


@pytest.fixture(scope="module")
def server():
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(HERE / "mock_forms"))
    handler.log_message = lambda *a: None
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_port}"
    srv.shutdown()


@pytest.fixture(scope="module")
def browser():
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = p.chromium.launch(headless=os.environ.get("HEADED") != "1")
        yield b
        b.close()


def _run(browser, url, category, submit=False, salary_hint=None, name="x"):
    ctx = build_context(RESUME, category, all_info=ALL_INFO, salary_hint=salary_hint)
    planner = AnswerPlanner(ctx)
    page = browser.new_page(viewport={"width": 1280, "height": 900})
    res = run_application(page, url, ctx, planner, submit=submit, run_dir=OUT / name)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"{name}.json").write_text(json.dumps(res.__dict__, ensure_ascii=False, indent=2), encoding="utf-8")
    return page, res


def _filled(res, label_part):
    hits = [f for f in res.filled if label_part.lower() in f["label"].lower() and f["ok"]]
    return hits[-1]["actual"] if hits else None


def _is_pending(res, label_part):
    return any(label_part.lower() in p["field"].lower() for p in res.pending_items)


def test_greenhouse_single_page(server, browser):
    page, res = _run(browser, f"{server}/greenhouse.html", "SWE", name="greenhouse")
    assert res.final_page_reached, res.errors
    assert res.status == rules.PENDING and res.applicant_status == "待决定"
    assert _is_pending(res, "use AI tools")
    assert page.evaluate("window.__submitted") is False
    assert page.evaluate("document.querySelector('input[name=ai_use]:checked')") is None
    assert page.evaluate("document.getElementById('resume').files.length") == 1
    assert _filled(res, "First Name") == "Avery"
    assert _filled(res, "School") == "Example University"
    assert _filled(res, "driver") == "No"
    assert _filled(res, "hear about") == "Job board"
    page.close()


def test_lever_single_page(server, browser):
    page, res = _run(browser, f"{server}/lever.html", "DATA", name="lever")
    assert res.final_page_reached, res.errors
    assert res.status in (rules.READY_TO_SUBMIT, rules.PENDING)
    assert page.evaluate("window.__submitted") is False
    assert _filled(res, "hourly rate") == "25"           # DATA default, hourly field
    assert _filled(res, "graduation date") == "05/2028"
    assert _filled(res, "previously worked") == "No"
    page.close()


def test_smartrecruiters_multistep_recovers_blocked_page(server, browser):
    hint = {"amount": 21, "unit": "hour", "source": "Levels.fyi"}
    page, res = _run(browser, f"{server}/smartrecruiters.html", "AI", salary_hint=hint, name="smartrecruiters")
    assert res.final_page_reached, res.errors
    assert len(res.pages) >= 4
    assert res.status == rules.PENDING
    assert _is_pending(res, "artificial intelligence")
    assert page.evaluate("document.querySelector('input[name=aiq]:checked')") is None
    assert page.evaluate("window.__submitted") is False
    blocked = page.evaluate("window.__blocked")
    assert blocked.get("2", 0) >= 1, "mock should have blocked step 2 at least once"
    step2 = res.pages[1]
    assert step2["attempts"] >= 2 and step2["advanced"]
    assert _filled(res, "salary expectations") == "43680"   # 21/h x 2080, annual field
    assert "Springfield, PA" in (_filled(res, "City") or "")
    page.close()


def test_submit_path_detects_confirmation(server, browser):
    """submit=True is implemented but off by default; exercise it on the mock without an AI question."""
    page, res = _run(browser, f"{server}/lever.html", "DATA", submit=True, name="lever-submit")
    if res.pending_items:
        pytest.skip(f"pending items prevent submit: {res.pending_items}")
    assert res.status == rules.SUBMITTED and res.applicant_status == "已提交"
    assert res.submitted and Path(res.screenshot).exists()
    page.close()


def test_email_verification_code_flow(server, browser):
    """Submit -> code prompt -> code fetched (stubbed mailbox, only after submit time) -> resubmit -> confirmation."""
    ctx = build_context(RESUME, "SWE", all_info=ALL_INFO)
    page = browser.new_page(viewport={"width": 1280, "height": 900})
    calls = []

    def get_code(since, length):
        calls.append((since, length))
        return "Xk3fP9qL"
    res = run_application(page, f"{server}/greenhouse_code.html", ctx, AnswerPlanner(ctx), submit=True,
                          run_dir=OUT / "code", get_verification_code=get_code)
    assert calls and calls[0][1] == 8
    assert res.status == rules.SUBMITTED and res.submitted, res.errors
    assert page.evaluate("window.__submits") == 2
    page.close()
