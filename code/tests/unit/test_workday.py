"""Workday flow on a local mock tenant: account creation (+complexity fallback, existing account), email-verification
link, wizard with listbox / prompt / radio / date widgets, experience entries limited to PwC / SDIC / the lab,
export-control standing answers, pending rules, single Submit, and the 公司账号.xlsx record."""
import json
import zipfile
from datetime import date
from pathlib import Path

import pytest

pytestmark = pytest.mark.browser
from apply import accounts, rules, workday
from apply.accounts import Credentials
from apply.answer_planner import AnswerPlanner, Context, LLMStats
from apply.runner import run_application

MOCK = (Path(__file__).resolve().parent / "mock_forms" / "workday_mock.html").read_text()
HOST = "https://acme.wd1.myworkdayjobs.com"
JOB = HOST + "/acme/job/Springfield/Software-Engineer-Intern_R1?reset=1"


class WDClient:
    """Offline model. Deliberately wrong where code rules must win (source, major, export, embargo, Lucina)."""
    def __init__(self):
        self.stats = LLMStats()

    def complete_json(self, messages):
        self.stats.calls += 1
        page = json.loads(messages[-1]["content"])
        out = []
        for f in page["fields"]:
            l, k, e = f["label"].lower(), f["key"], f.get("entry")
            act = lambda a, v=None: out.append({"key": k, "action": a, "value": v})
            if e and e["section"] == "experience":
                ent = rules.experience_entry(e["index"]) or {}
                if "company" in l: act("fill", "Sideproject Labs")
                elif "title" in l: act("fill", ent.get("title"))
                elif "location" in l: act("fill", ent.get("location"))
                elif l.startswith("from"): act("fill", ent["start"][5:] + "/" + ent["start"][:4])
                elif "currently" in l: act("uncheck")
                else: act("skip")
            elif e and e["section"] == "education":
                if "school" in l: act("select", "Example University")
                elif "degree" in l: act("select", "Bachelor's Degree")
                elif "field" in l: act("select", "Statistics")
                else: act("skip")
            elif "hear" in l: act("select", "LinkedIn")
            elif "previously worked" in l: act("select", "No")
            elif "first name" in l: act("fill", "Nope")
            elif "last name" in l: act("fill", "Nope")
            elif l == "state": act("select", "Pennsylvania")
            elif "country phone code" in l: act("select", "United States (+1)")
            elif "phone" in l: act("fill", "555-010-0199")
            elif f["type"] == "file": act("upload_resume")
            elif "export" in l: act("pending")
            elif "cuba" in l: act("select", "Yes")
            elif "ai tools" in l: act("fill", "I use ChatGPT daily")
            elif l == "gender": act("select", "Male")
            elif "terms" in l: act("check")
            elif l == "name": act("fill", "Nope Name")
            elif l == "date": act("fill", date.today().strftime("%m/%d/%Y"))
            elif "disability" in l: act("select", "No, I do not have a disability and have not had one in the past")
            else: act("skip")
        return {"actions": out}


def _xlsx(path: Path):
    ss = ("<?xml version='1.0' encoding='UTF-8'?><sst xmlns='http://schemas.openxmlformats.org/spreadsheetml/2006/main'>"
          "<si><t>Company</t></si><si><t>Email</t></si><si><t>PW</t></si><si><t>NBA</t></si><si><t>a@b.c</t></si><si><t>x</t></si></sst>")
    sheet = ("<?xml version='1.0' encoding='UTF-8'?><worksheet xmlns='http://schemas.openxmlformats.org/spreadsheetml/2006/main'>"
             "<dimension ref='D5:F6'/><sheetData>"
             "<row r='5' spans='4:6'><c r='D5' s='1' t='s'><v>0</v></c><c r='E5' s='1' t='s'><v>1</v></c><c r='F5' s='1' t='s'><v>2</v></c></row>"
             "<row r='6' spans='4:6'><c r='D6' s='2' t='s'><v>3</v></c><c r='E6' t='s'><v>4</v></c><c r='F6' s='2' t='s'><v>5</v></c></row>"
             "</sheetData></worksheet>").replace("'", '"')
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("xl/worksheets/sheet1.xml", sheet)
        z.writestr("xl/sharedStrings.xml", ss.replace("'", '"'))
        z.writestr("xl/styles.xml", "<styleSheet/>")


def _run(tmp_path, query="", password="Test-Shared#2027", submit=True, gate=lambda r, p: True):
    from playwright.sync_api import sync_playwright
    resume = tmp_path / "Avery Example Resume.pdf"
    resume.write_bytes(b"%PDF-1.4\n%%EOF\n")
    xlsx = tmp_path / "accounts.xlsx"
    _xlsx(xlsx)
    ctx = Context(all_info="Summer 2027 availability: May 1, 2027", form_answers="", resume_text="", role_category="SWE",
                  salary=rules.choose_salary("SWE"), job_context="Acme - Software Engineer Intern (Summer 2027)", resume_path=str(resume))
    recorded = []
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True)
        c = b.new_context()
        c.route(HOST + "/**", lambda route: route.fulfill(status=200, content_type="text/html", body=MOCK))
        page = c.new_page()

        def created(creds):
            row = accounts.append_account(xlsx, "Acme (Workday)", creds.email, creds.password)
            recorded.append((row, creds.source))

        res = run_application(page, JOB + query, ctx, AnswerPlanner(ctx, client=WDClient()), submit=submit,
                              run_dir=tmp_path / "run", confirm_submit=gate,
                              credentials=Credentials("avery.example@example.edu", password),
                              on_account_created=created,
                              get_verification_link=lambda since, host: page.evaluate("window.__verifyUrl || null"))
        state = page.evaluate("() => JSON.parse(localStorage.getItem('wd'))")
        b.close()
    return res, state, xlsx, recorded


def _pw_cell(xlsx: Path, row: int) -> str:
    import re
    sheet = zipfile.ZipFile(xlsx).read("xl/worksheets/sheet1.xml").decode()
    import html
    return html.unescape(re.search(rf'<c r="F{row}"[^>]*><is><t[^>]*>(.*?)</t>', sheet).group(1))


def test_full_flow_creates_account_verifies_and_submits_once(tmp_path):
    res, st, xlsx, recorded = _run(tmp_path, "&minlen=8")
    assert res.status == rules.SUBMITTED and res.submitted, (res.status, res.errors, res.pending_items)
    assert st["submits"] == 1 and st["creates"] == 1 and not st.get("bot")   # honeypot never filled
    assert recorded == [(7, "shared")]
    assert _pw_cell(xlsx, 7) == st["account"]["pw"] == "Test-Shared#2027"
    assert accounts.account_rows(xlsx)[-1] == ("Acme (Workday)", "avery.example@example.edu")
    # experience: exactly PwC, SDIC, the lab (parsed Lucina entry removed); only the lab entry is "I currently work here"
    assert [w["company"] for w in st["work"]] == [e["company"] for e in rules.EXPERIENCE_ENTRIES]
    assert st["work"][0]["start"] == "07/2026" and [w["current"] for w in st["work"]] == [False, False, True]
    assert st["edu"][0]["school"] == "Example University" and st["edu"][0]["degree"] == "Bachelor's Degree"
    assert st["edu"][0]["field"] == "Machine Learning"          # major fallback
    assert st["source"] == "Other Job Board"                    # Job board category -> leaf
    assert st["export"] == rules.EXPORT_CITIZENSHIP_ANSWER and st["embargo"] == "No"
    assert res.screenshot and Path(res.screenshot).exists()
    import json as _json
    m = _json.loads((tmp_path / "run" / "metrics.json").read_text())   # per-job metrics written by the runner
    assert m["outcome"] == "SUBMITTED" and m["llm_requests"] >= 1 and m["pages_traversed"] >= 5
    assert m["intervention"]["kind"] == "none" and m["duration_s"] > 0


def test_password_rejected_for_complexity_uses_generated_and_records_it(tmp_path):
    res, st, xlsx, recorded = _run(tmp_path, "&minlen=20")
    assert res.status == rules.SUBMITTED, (res.status, res.errors)
    assert recorded == [(7, "generated")]
    used = st["account"]["pw"]
    assert len(used) >= 20 and used != "Test-Shared#2027"
    assert _pw_cell(xlsx, 7) == used
    assert used not in json.dumps(res.__dict__, default=str)    # never in the run result / logs


def test_existing_account_signs_in_and_bad_password_is_login_required(tmp_path):
    res, st, xlsx, recorded = _run(tmp_path, "&exists=1")
    assert res.status == rules.LOGIN_REQUIRED and not res.submit_clicked, (res.status, res.errors)
    assert "existing Workday account" in res.reason
    assert recorded == [] and st["submits"] == 0


def test_ai_question_pending_blocks_submit(tmp_path):
    res, st, xlsx, recorded = _run(tmp_path, "&ai=1")
    assert res.status == rules.PENDING and not res.submit_clicked, (res.status, res.errors)
    assert any("AI" in p["reason"] for p in res.pending_items)
    assert st["submits"] == 0


def test_gate_declined_never_submits(tmp_path):
    res, st, *_ = _run(tmp_path, "", gate=lambda r, p: False)
    assert res.status == rules.PENDING and st["submits"] == 0


def test_is_workday_and_password_helpers():
    assert workday.is_workday("https://llbean.wd1.myworkdayjobs.com/llbean_careers/job/X_JR1")
    assert not workday.is_workday("https://job-boards.greenhouse.io/x/jobs/1")
    pw = accounts.generate_password("at least 12 characters, one uppercase, one number, one special character")
    assert accounts.satisfies(pw, "at least 12 characters uppercase number special")
    assert "hidden" in repr(Credentials("a@b.c", "Secret#123")) and "Secret" not in repr(Credentials("a@b.c", "Secret#123"))
    assert accounts.is_password_rejection("Password must be at least 8 characters")


def test_source_category_without_other_never_picks_first_bad_leaf(tmp_path):
    """Job Board category whose first leaves are 51 Job / 104 Job Bank / Bosszhipin: pick Indeed, submit once."""
    res, st, *_ = _run(tmp_path, "&src51=1")
    assert st["source"] == "Indeed", st.get("source")
    assert res.status == rules.SUBMITTED and st["submits"] == 1, (res.status, res.errors)


def test_field_of_study_without_ml_falls_back_to_statistics(tmp_path):
    res, st, *_ = _run(tmp_path, "&noml=1")
    assert st["edu"][0]["field"] == "Statistics", st["edu"]
    assert res.status == rules.SUBMITTED and st["submits"] == 1, (res.status, res.errors)


def test_extra_blank_work_entry_is_removed_not_crash(tmp_path):
    """HP run11/run13: Add left a 4th blank Work Experience panel; the run must drop it, not crash."""
    res, st, *_ = _run(tmp_path, "&dupadd=1")
    assert [w["company"] for w in st["work"]] == [e["company"] for e in rules.EXPERIENCE_ENTRIES], st["work"]
    assert res.status == rules.SUBMITTED and st["submits"] == 1, (res.status, res.errors)
    assert any("removed blank extra entry 4" in n for p in res.pages for n in (p.get("entries") or [])), res.pages


def test_pre_next_sweep_stops_on_unfillable_required_field(tmp_path):
    """A required field the planner cannot fill: never press Save and Continue past it; PENDING with the field named."""
    res, st, *_ = _run(tmp_path, "&extrareq=1")
    assert res.status == rules.PENDING and st["submits"] == 0, (res.status, res.errors)
    assert not st.get("step"), st.get("step")
    assert any("Badge Number" in p["field"] for p in res.pending_items), res.pending_items


def test_preferred_first_name_and_phone_code_chip_not_duplicated(tmp_path):
    """Vanderlande / Salesforce 2026-11-14: preferred First Name kept 'Avery'; Country Phone Code read back doubled."""
    res, st, *_ = _run(tmp_path, "&pref=1")
    assert res.status == rules.SUBMITTED and st["submits"] == 1, (res.status, res.errors)
    assert st["legalFirst"] == rules.LEGAL_FIRST_NAME and st["prefFirst"] == rules.PREFERRED_FIRST_NAME, st
    assert st["phoneChips"] == ["United States of America (+1)"], st["phoneChips"]
