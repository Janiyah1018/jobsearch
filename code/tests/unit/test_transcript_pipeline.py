"""Pipeline-level: a required transcript upload is never filled and the job ends PENDING (待决定) without clicking Submit."""
from pathlib import Path
import pytest

pytestmark = pytest.mark.browser
from apply import rules
from apply.answer_planner import AnswerPlanner, Context, LLMStats
from apply.runner import run_application

MOCK = Path(__file__).resolve().parent / "mock_forms" / "transcript_required.html"


class UploadEverythingClient:
    """Adversarial model: tries to upload the resume into every file input."""
    def __init__(self):
        self.stats = LLMStats()

    def complete_json(self, messages):
        import json
        page = json.loads(messages[-1]["content"])
        out = []
        for f in page["fields"]:
            if f["type"] == "file":
                out.append({"key": f["key"], "action": "upload_resume"})
            else:
                out.append({"key": f["key"], "action": "fill", "value": "Avery"})
        return {"actions": out}


def test_required_transcript_is_pending_never_uploaded(tmp_path):
    from playwright.sync_api import sync_playwright
    resume = tmp_path / "Avery Example Resume.pdf"
    resume.write_bytes(b"%PDF-1.4\n%%EOF\n")
    ctx = Context(all_info="", form_answers="", resume_text="", role_category="SWE",
                  salary=rules.choose_salary("SWE"), job_context="Acme - SWE Intern (Summer 2027)", resume_path=str(resume))
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True)
        page = b.new_page()
        res = run_application(page, MOCK.as_uri(), ctx, AnswerPlanner(ctx, client=UploadEverythingClient()),
                              submit=True, run_dir=tmp_path / "run", confirm_submit=lambda r, pg: True)
        tr_files = page.evaluate("() => document.getElementById('tr') ? document.getElementById('tr').files.length : -1")
        cv_files = page.evaluate("() => document.getElementById('resume') ? document.getElementById('resume').files.length : -1")
        b.close()
    assert res.status == rules.PENDING and res.applicant_status == "待决定", (res.status, res.errors)
    assert not res.submit_clicked and not res.submitted
    assert tr_files == 0 and cv_files == 1
    assert any(p["reason"] == "transcript required" for p in res.pending_items)
