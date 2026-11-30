"""Unattended runs end cleanly on bot walls / captcha puzzles / anti-bot submit rejections (never retried)."""
from pathlib import Path

import pytest

pytestmark = pytest.mark.browser

from apply import rules
from apply.answer_planner import AnswerPlanner, Context
from apply.form_reader import read_page
from apply.runner import run_application

from fake_llm import FakeClient

MOCK = Path(__file__).parent / "mock_forms"


def _ctx():
    return Context(all_info="", form_answers="", resume_text="", role_category="SWE",
                   salary=rules.choose_salary("SWE"), job_context="Mock", resume_path="/tmp/x.pdf")


@pytest.fixture(scope="module")
def browser():
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True)
        yield b
        b.close()


@pytest.fixture
def page(browser):
    ctx = browser.new_context()
    ctx.route("**/*", lambda r: r.abort() if r.request.url.startswith("http") else r.continue_())  # offline
    pg = ctx.new_page()
    yield pg
    ctx.close()


def _run(page, url, tmp_path, submit):
    return run_application(page, url, _ctx(), AnswerPlanner(_ctx(), client=FakeClient()), submit=submit, run_dir=tmp_path)


def test_rules_bot_block_reason():
    assert "DataDome" in rules.bot_block_reason("", ["https://geo.captcha-delivery.com/captcha/?x=1"])
    assert "Cloudflare" in rules.bot_block_reason("Just a moment... Verifying you are human")
    assert "access denied" in rules.bot_block_reason("Access Denied - You don't have permission")
    assert rules.bot_block_reason("Software Engineer Intern. Apply now", ["https://js.datadome.co/tags.js",
                                  "https://challenges.cloudflare.com/cdn-cgi/challenge-platform/turnstile"]) is None
    assert rules.submit_rejection("There was an error verifying your application. Please try again.")
    assert rules.submit_rejection("There was an error processing your application")
    assert rules.map_status(rules.BLOCKED) == "未提交"


@pytest.mark.parametrize("mock,needle", [("datadome.html", "DataDome"), ("cloudflare.html", "Cloudflare")])
def test_wall_before_form_is_blocked(page, tmp_path, mock, needle):
    res = _run(page, (MOCK / mock).as_uri(), tmp_path, submit=True)
    assert res.status == rules.BLOCKED and res.applicant_status == "未提交"
    assert needle in res.reason and not res.submit_clicked and res.resubmit_safe
    assert Path(res.screenshot).name == "debug-blocked.png" and Path(res.screenshot).exists()


def test_reader_flags_hcaptcha_challenge_only_when_puzzle_shown(page):
    page.goto((MOCK / "submit_outcomes.html").as_uri() + "?mode=hcaptcha")
    assert read_page(page).challenge == ""
    page.evaluate("outcome()")
    assert read_page(page).challenge == "hCaptcha challenge"


@pytest.mark.parametrize("mode,status,shot", [("verify-error", rules.BLOCKED, "debug-blocked.png"),
                                               ("hcaptcha", rules.CAPTCHA, "debug-captcha.png")])
def test_after_submit_ends_without_retry(page, tmp_path, mode, status, shot):
    res = _run(page, (MOCK / "submit_outcomes.html").as_uri() + f"?mode={mode}", tmp_path, submit=True)
    assert res.status == status and res.applicant_status == "未提交", (res.errors, res.reason)
    assert res.submit_clicked and not res.submitted and not res.resubmit_safe
    assert page.evaluate("window.__clicks") == 1  # submit clicked exactly once
    assert "not retried" in res.reason
    assert Path(res.screenshot).name == shot and Path(res.screenshot).exists()
    assert not (tmp_path / "submission-confirmation.png").exists()


def test_mock_confirmation_still_detected(page, tmp_path):
    res = _run(page, (MOCK / "submit_outcomes.html").as_uri(), tmp_path, submit=True)
    assert res.status == rules.SUBMITTED and res.applicant_status == "已提交"
    assert Path(res.screenshot).name == "submission-confirmation.png"
