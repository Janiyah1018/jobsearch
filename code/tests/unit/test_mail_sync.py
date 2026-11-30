"""Unit tests for mail status sync: noise, rules, match, propose, excel write-back."""
from __future__ import annotations

import json
import zipfile
from datetime import date, datetime, timezone
from pathlib import Path

from apply.mail_sync import classify, match, propose, state
from apply.mail_sync.excel_update import update_rows
from apply.mail_sync.pipeline import is_candidate, is_clear_noise, process_messages
from apply.p2 import tracker_read


def _rec(**kw):
    if 'sender' in kw:
        kw['from'] = kw.pop('sender')
    base = {
        "id": "m1",
        "from": "hr@example.com",
        "to": "avery.example@example.edu",
        "subject": "",
        "snippet": "",
        "body": "",
        "date": "2026-11-13T20:00:26+00:00",
        "date_dt": datetime(2026, 11, 13, 20, 0, 26, tzinfo=timezone.utc),
        "folder": "inbox",
        "account": "avery.example@example.edu",
    }
    base.update(kw)
    return base


def test_verification_code_is_clear_noise():
    rec = _rec(subject="Security code for your application to Affirm",
               snippet="Copy and paste this code into the security code field")
    assert classify.is_verification_code(rec)
    assert is_clear_noise(rec, ["Affirm"])
    assert not is_candidate(rec, ["Affirm"])


def test_newsletter_without_company_dropped_but_company_mention_kept():
    news = _rec(sender="alerts@zhaopin.com", subject="Job alert: new roles",
                snippet="You are receiving this email because you subscribed. Unsubscribe.")
    assert is_clear_noise(news, ["Coinbase"])
    kept = _rec(sender="newsletter@example.com", subject="Weekly digest from Coinbase recruiting",
                snippet="Unsubscribe. Update on your Coinbase application.")
    assert not is_clear_noise(kept, ["Coinbase"])
    assert is_candidate(kept, ["Coinbase"])


def test_rule_rejection_beats_thank_you_and_offer_wording():
    rec = _rec(
        subject="An update on your Coinbase application",
        body="Thank you for your interest. At this time, we have identified a candidate for the role. "
             "Unfortunately we will not be moving forward.",
    )
    assert classify.rule_classify(rec) == "rejection"
    offerish = _rec(body="We are unable to offer you a position at this time. Unfortunately we will not be moving forward.")
    assert classify.rule_classify(offerish) == "rejection"
    real_offer = _rec(body="We are pleased to offer you the Software Engineer Intern role. Your offer letter is attached.")
    assert classify.rule_classify(real_offer) == "offer"


def test_rule_confirmation_interview_oa():
    assert classify.rule_classify(_rec(subject="Thank you for applying to Amazon!",
                                       body="We've received your application for the SDE Intern (ID: 10593521).")) == "confirmation"
    assert classify.rule_classify(_rec(subject="You've Been Selected to Interview",
                                       body="Please schedule a call with us.")) == "interview"
    assert classify.rule_classify(_rec(subject="Please complete your assessment",
                                       body="Your HackerRank coding challenge is ready.")) == "oa"
    assert classify.rule_classify(_rec(subject="Interview Resume Workshop TODAY!!",
                                       body="The Statistics department is hosting a workshop.")) == "noise"


def test_reconcile_disagreement_and_low_confidence_not_writeable():
    llm = {"category": "rejection", "confidence": "high", "company": "X", "job_title": "", "req_id": "", "evidence": "unfortunately"}
    r = classify.reconcile("confirmation", llm)
    assert r["writeable"] is False and r["reason"] == "rule_llm_disagree"
    r = classify.reconcile(None, {**llm, "confidence": "low"})
    assert r["writeable"] is False and r["reason"] == "llm_low_confidence"
    r = classify.reconcile("rejection", llm)
    assert r["writeable"] is True and r["final"] == "rejection"
    r = classify.reconcile(None, llm)
    assert r["writeable"] is True and r["reason"] == "llm_only"


def _rows():
    return [
        {"row": 10, "company": "Coinbase", "title": "Data Engineer Intern", "status": "waiting first round",
         "note": "no portal", "email": "avery.example@example.edu", "url": "https://job-boards.greenhouse.io/embed/job_app?for=coinbase&token=8175459",
         "app_date": date(2026, 10, 27), "g_serial": "46322", "ids": match.row_ids({"F": "Data Engineer Intern", "Q": "https://job-boards.greenhouse.io/embed/job_app?for=coinbase&token=8175459"})},
        {"row": 30, "company": "Genius AI", "title": "Software Engineer Intern Winter 2026-2027", "status": "",
         "note": "", "email": "avery.example@example.edu", "url": "https://jobs.ashbyhq.com/genius/winter",
         "app_date": date(2026, 10, 29), "g_serial": "46324", "ids": set()},
        {"row": 79, "company": "Genius AI", "title": "Engineering Intern (Summer 2027)", "status": "Applied",
         "note": "", "email": "avery.example@example.edu", "url": "https://jobs.ashbyhq.com/genius/summer",
         "app_date": date(2026, 11, 12), "g_serial": "46338", "ids": set()},
        {"row": 96, "company": "Salesforce", "title": "Summer 2027 Intern - AI Research Incubator", "status": "Applied",
         "note": "", "email": "avery.example@example.edu",
         "url": "https://salesforce.wd12.myworkdayjobs.com/job/AI-Research-Incubator",
         "app_date": date(2026, 11, 14), "g_serial": "46340", "ids": set()},
        {"row": 99, "company": "Salesforce", "title": "Summer 2027 Intern - Applied AI Strategy & Research", "status": "Applied",
         "note": "", "email": "avery.example@example.edu",
         "url": "https://salesforce.wd12.myworkdayjobs.com/job/Applied-AI-Strategy",
         "app_date": date(2026, 11, 14), "g_serial": "46340", "ids": set()},
        {"row": 32, "company": "Amazon", "title": "Software Development Engineer Intern, Machine Learning/Automated Reasoning- Summer 2027",
         "status": "", "note": "", "email": "avery.example@example.edu",
         "url": "https://account.amazon.jobs/en-US/applicant/jobs/10593521/summary?result=success",
         "app_date": date(2026, 10, 30), "g_serial": "46325",
         "ids": match.row_ids({"F": "SDE Intern (ID: 10593521)", "Q": "https://account.amazon.jobs/en-US/applicant/jobs/10593521/summary?result=success"})},
        {"row": 41, "company": "Amazon", "title": "Data Engineer Internship - 2027 (US) (ID: 10553907)",
         "status": "", "note": "", "email": "avery.example@example.edu",
         "url": "https://www.amazon.jobs/en-US/applicant/jobs/10553907/summary?result=success",
         "app_date": date(2026, 10, 31), "g_serial": "46326",
         "ids": match.row_ids({"F": "Data Engineer Internship (ID: 10553907)", "Q": "https://www.amazon.jobs/en-US/applicant/jobs/10553907/summary?result=success"})},
        {"row": 31, "company": "Affirm", "title": "Software Engineer Intern (Summer 2027)", "status": "rej",
         "note": "", "email": "avery.example@example.edu", "url": "https://job-boards.greenhouse.io/affirm/jobs/8011590003",
         "app_date": date(2026, 10, 30), "g_serial": "46325", "ids": set()},
        {"row": 81, "company": "Affirm", "title": "IT Engineer Intern (Early Careers Summer 2027)", "status": "Applied",
         "note": "", "email": "avery.example@example.edu", "url": "https://job-boards.greenhouse.io/affirm/jobs/8011375003",
         "app_date": date(2026, 11, 12), "g_serial": "46338", "ids": set()},
    ]


def test_single_company_row_matches_by_company():
    rec = _rec(subject="An update on your Coinbase application", body="Data Engineer Intern")
    got = match.match_row(rec, _rows(), {"company": "Coinbase", "job_title": "", "req_id": ""})
    assert got["kind"] == "matched" and got["row"]["row"] == 10


def test_amazon_disambiguated_by_req_id():
    rec = _rec(subject="Thank you for Applying to Amazon!",
               body="We've received your application for the Software Development Engineer Intern (ID: 10593521).")
    got = match.match_row(rec, _rows(), {"company": "Amazon", "job_title": "", "req_id": "10593521"})
    assert got["kind"] == "matched" and got["row"]["row"] == 32


def test_genius_disambiguated_by_title():
    rec = _rec(sender="Genius AI Hiring Team <no-reply@ashbyhq.com>",
               subject="Update on Your Application toGenius AI",
               body="Thank you for your interest in the Software Engineer Intern Winter 2026-2027 role at Genius AI. We will not be moving forward.")
    got = match.match_row(rec, _rows(), {"company": "Genius AI", "job_title": "Software Engineer Intern Winter 2026-2027", "req_id": ""})
    assert got["kind"] == "matched" and got["row"]["row"] == 30


def test_salesforce_two_roles_and_company_level_rejection_go_to_review():
    rec = _rec(subject="Great News! We've Received Your Application for the Summer 2027 Intern - AI Research Incubator Position",
               body="You have officially applied for the Summer 2027 Intern - AI Research Incubator opening at Salesforce")
    got = match.match_row(rec, _rows(), {"company": "Salesforce", "job_title": "Summer 2027 Intern - AI Research Incubator", "req_id": ""})
    assert got["kind"] == "matched" and got["row"]["row"] == 96
    rej = _rec(subject="An update from Salesforce", body="Unfortunately we will not be moving forward.")
    got = match.match_row(rej, _rows(), {"company": "Salesforce", "job_title": "", "req_id": ""})
    assert got["kind"] == "ambiguous" and got["reason"] == "multi_row_company"


def test_short_company_name_does_not_match_inside_another_word():
    rows = _rows() + [{"row": 86, "company": "HP Inc.", "title": "Software Engineering Intern", "status": "Applied",
                       "note": "", "email": "", "url": "", "app_date": date(2026, 11, 12), "g_serial": "46338", "ids": set()}]
    rec = _rec(subject="PHP workshop", body="Learn PHP this summer. No recruiting content about printers.")
    # "HP" must not match via the letters in PHP; hiring words may still make it a candidate,
    # but company_hits should not include HP Inc.
    hits = match.company_hits(rec, rows, "")
    assert all(not r["company"].startswith("HP") for r in hits)



CARNIVAL_BODY = (
    "Hey everyone! Unfortunately, due to unforeseen changes, we are no longer able to book the "
    "top two choices from our recent survey, Tinashe and Gigi Perez, for Spring Carnival 2027. "
    "However, we've worked with our agent to bring you a few new contenders and have removed the "
    "two lowest-ranked artists from our original survey, Rachel Chinouriri and Snow Strippers, "
    "to make room for new names.\n\n"
    "The current exec. firmly believes that events for the students should be decided by the students. "
    "Submit your vote by 11:59 PM on Monday, November 30th.\n\n"
    "Cheers,\nActivities Board\nCampusBoard\n"
    "Email sent by Activities Board <ab@example.edu> to student@example.edu\nUnsubscribe"
)


def test_carnival_email_is_not_a_strip_rejection():
    """Campus bulk mail is noise: Activities Board concert poll. Two bugs stacked:
    bare 'Unfortunately' fired the rejection rule, and compact company match found
    'strip' inside 'Snow Strippers' and attached tracker row 17."""
    rec = _rec(
        sender="Activities Board <campusboard@example.edu>",
        subject="Activities Board Spring Carnival Concert Artist Update & New Ranking",
        snippet="Hey everyone! Unfortunately, due to unforeseen changes, we are no longer able to book the top two choices",
        body=CARNIVAL_BODY,
    )
    assert "unfortunately" in (rec["body"] + rec["snippet"]).lower()
    assert classify.rule_classify(rec) == "noise"
    assert not classify.has_job_context(rec)
    assert not match.mentions_company(match.text_of(rec), "strip")
    assert not match.mentions_company(match.text_of(rec), "Stripe")
    # glued multi-word names must still match (regression for Genius AI)
    assert match.mentions_company("Update on Your Application toGenius AI", "Genius AI")
    rows = [{"row": 17, "company": "strip", "title": "Data Analyst, Intern", "status": "Applied",
             "note": "", "email": "avery.example@example.edu", "url": "",
             "app_date": date(2026, 10, 28), "g_serial": "46322", "ids": set()}]
    got = match.match_row(rec, rows, {"company": "", "job_title": "", "req_id": ""})
    assert got["kind"] == "unmatched" and got["candidates"] == []
    assert is_clear_noise(rec, ["strip", "Coinbase"])
    assert not is_candidate(rec, ["strip", "Coinbase"])
    # A real rejection for that tracker name must still match and classify.
    real = _rec(sender="Strip Recruiting <jobs@strip.com>",
                subject="An update on your application to Strip",
                body="Unfortunately we will not be moving forward with your Data Analyst Intern application.")
    assert classify.rule_classify(real) == "rejection"
    assert match.mentions_company(match.text_of(real), "strip")
    got = match.match_row(real, rows, {"company": "Strip", "job_title": "Data Analyst, Intern", "req_id": ""})
    assert got["kind"] == "matched" and got["row"]["row"] == 17


def test_propose_confirmation_fills_empty_and_notes_existing_applied():
    rec = _rec(subject="Thank you for Applying to Amazon!", folder="spam")
    cls = {"final": "confirmation", "writeable": True, "confidence": "high", "reason": "agree", "rule": "confirmation", "evidence": "received"}
    empty = {"kind": "matched", "row": _rows()[5], "candidates": [_rows()[5]], "reason": "req_id"}
    d = propose.propose_for_email(rec, cls, empty)
    assert d["action"] == "write"
    assert d["update"]["new_status"] == "Applied"
    assert "11-13 收到确认" in d["update"]["new_note"]

    applied_row = dict(_rows()[3])  # Salesforce already Applied
    d = propose.propose_for_email(rec, cls, {"kind": "matched", "row": applied_row, "candidates": [applied_row], "reason": "title"})
    assert d["action"] == "write"
    assert d["update"]["new_status"] == "Applied"
    assert "11-13 收到确认" in d["update"]["new_note"]


def test_propose_rejection_and_conflict():
    rec = _rec(subject="An update on your Coinbase application")
    cls = {"final": "rejection", "writeable": True, "confidence": "high", "reason": "agree", "rule": "rejection"}
    waiting = {"kind": "matched", "row": _rows()[0], "candidates": [_rows()[0]], "reason": "single_company_row"}
    d = propose.propose_for_email(rec, cls, waiting)
    assert d["action"] == "write" and d["update"]["new_status"] == "Rejected"

    offer_row = dict(_rows()[0], status="Offer")
    d = propose.propose_for_email(rec, cls, {"kind": "matched", "row": offer_row, "candidates": [offer_row], "reason": "x"})
    assert d["action"] == "review" and d["review"]["reason"] == "status_conflict"

    ambiguous = {"kind": "ambiguous", "row": None, "candidates": _rows()[1:3], "reason": "multi_row_company"}
    d = propose.propose_for_email(rec, cls, ambiguous)
    assert d["action"] == "review"


def test_legacy_normalize():
    ups = propose.legacy_normalize_updates(_rows())
    by = {u["row"]: u["new_status"] for u in ups}
    assert by[10] == "Applied"          # waiting first round
    assert by[31] == "Rejected"         # rej
    assert 81 not in by and 96 not in by  # already Applied


def test_confirmation_note_format_et():
    rec = _rec(date="2026-11-14T18:18:20+00:00",
               date_dt=datetime(2026, 11, 14, 18, 18, 20, tzinfo=timezone.utc))
    # 18:18 UTC = 13:18 ET
    assert propose.confirmation_note(rec) == "11-14 收到确认"


def test_state_idempotency(tmp_path):
    path = tmp_path / "mail_state.json"
    st = state.load(path)
    assert not state.is_processed(st, "abc", "avery.example@example.edu")
    state.mark(st, ["abc", "abc", "def"], "avery.example@example.edu")
    state.save(st, path)
    st2 = state.load(path)
    assert state.is_processed(st2, "abc", "avery.example@example.edu")
    assert st2["processed_message_ids"].count("abc") == 1


def _mini_xlsx(path: Path) -> None:
    ns = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
    sheet = (
        f'<worksheet xmlns="{ns}">'
        "<dimension ref=\"D5:Q7\"/><sheetData>"
        "<row r=\"5\"><c r=\"D5\" t=\"inlineStr\"><is><t>Company</t></is></c>"
        "<c r=\"L5\" t=\"inlineStr\"><is><t>status</t></is></c></row>"
        "<row r=\"6\">"
        "<c r=\"D6\" t=\"inlineStr\"><is><t>Coinbase</t></is></c>"
        "<c r=\"F6\" t=\"inlineStr\"><is><t>Data Engineer Intern</t></is></c>"
        "<c r=\"G6\" s=\"24\"><v>46322</v></c>"
        "<c r=\"J6\" t=\"inlineStr\"><is><t>avery.example@example.edu</t></is></c>"
        "<c r=\"L6\" t=\"inlineStr\"><is><t>waiting first round</t></is></c>"
        "<c r=\"M6\" t=\"inlineStr\"><is><t>no portal</t></is></c>"
        "<c r=\"Q6\" t=\"inlineStr\"><is><t>https://example.com/c</t></is></c>"
        "</row>"
        "<row r=\"7\">"
        "<c r=\"D7\" t=\"inlineStr\"><is><t>Amazon</t></is></c>"
        "<c r=\"F7\" t=\"inlineStr\"><is><t>SDE Intern</t></is></c>"
        "<c r=\"G7\" s=\"24\"><v>46325</v></c>"
        "</row>"
        "</sheetData></worksheet>"
    )
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("xl/worksheets/sheet1.xml", sheet)
        z.writestr("[Content_Types].xml", "<Types/>")


def test_excel_update_in_place_no_backup_preserves_g(tmp_path):
    tracking = tmp_path / "tracking"
    tracking.mkdir()
    xlsx = tracking / "tech投递2027.xlsx"
    _mini_xlsx(xlsx)
    before = set(tmp_path.rglob("*"))
    changes = [
        {"row": 6, "company": "Coinbase", "title": "Data Engineer Intern",
         "old_status": "waiting first round", "new_status": "Rejected",
         "old_note": "no portal", "new_note": "no portal; 11-13 拒信: An update on your Coinbase application",
         "g_serial": "46322"},
        {"row": 7, "company": "Amazon", "title": "SDE Intern",
         "old_status": "", "new_status": "Applied",
         "old_note": "", "new_note": "11-14 收到确认",
         "g_serial": "46325"},
    ]
    update_rows(xlsx, changes)
    after = set(tmp_path.rglob("*"))
    assert {p.relative_to(tmp_path).as_posix() for p in after - before} == set()
    assert not list(tmp_path.rglob("*.bak*"))
    assert not list(tmp_path.rglob("*.tmp.xlsx"))
    rows = tracker_read.rows(xlsx)
    assert rows[6]["L"] == "Rejected"
    assert "11-13 拒信" in rows[6]["M"]
    assert rows[6]["G"] == "46322"
    assert rows[6]["D"] == "Coinbase"
    assert rows[6]["J"] == "avery.example@example.edu"
    assert rows[7]["L"] == "Applied"
    assert rows[7]["G"] == "46325"
    assert rows[7]["M"] == "11-14 收到确认"


class _FakeClient:
    def __init__(self, answers):
        self.answers = list(answers)
        self.model = "deepseek-flash"
        self.stats = type("S", (), {"requests": [], "calls": 0, "prompt_tokens": 0, "cached_tokens": 0, "completion_tokens": 0, "seconds": 0})()

    def complete_json(self, messages):
        self.stats.calls += 1
        return dict(self.answers.pop(0))


def test_process_messages_writes_rejection_and_reviews_ambiguity():
    client = _FakeClient([
        {"category": "rejection", "confidence": "high", "company": "Coinbase", "job_title": "Data Engineer Intern", "req_id": "", "evidence": "identified a candidate"},
        {"category": "rejection", "confidence": "high", "company": "Salesforce", "job_title": "", "req_id": "", "evidence": "unfortunately"},
    ])
    recs = [
        _rec(id="c1", subject="An update on your Coinbase application",
             body="Unfortunately we have identified a candidate and will not be moving forward."),
        _rec(id="s1", subject="An update from Salesforce",
             body="Unfortunately we will not be moving forward with your application."),
    ]
    out = process_messages(recs, _rows(), client, ["Coinbase", "Salesforce"])
    assert out["classified"] == 2
    assert len(out["writes"]) == 1 and out["writes"][0]["row"] == 10 and out["writes"][0]["new_status"] == "Rejected"
    assert len(out["reviews"]) == 1 and out["reviews"][0]["reason"] == "multi_row_company"


def test_futu_does_not_match_future_in_other_company_emails():
    rec = _rec(subject="Great News! We have Received Your Application for the Summer 2027 Intern - AI Research Incubator Position",
               body="You have officially applied at Salesforce. We wish you the best in the future.")
    got = match.match_row(rec, _rows(), {"company": "Salesforce", "job_title": "Summer 2027 Intern - AI Research Incubator", "req_id": ""})
    assert got["kind"] == "matched" and got["row"]["row"] == 96
    companies = {c["company"] for c in (got.get("candidates") or [])}
    assert "FUTU" not in companies


def test_genius_winter_vs_summer_are_not_the_same_title():
    rec = _rec(sender="Genius AI Hiring Team <no-reply@ashbyhq.com>",
               subject="Thank You for Applying to Genius AI",
               body="Thank you for submitting your application for the Software Engineer Intern Summer 2027 role at Genius AI.")
    got = match.match_row(rec, _rows(), {"company": "Genius AI", "job_title": "Software Engineer Intern Summer 2027", "req_id": ""})
    # _rows has winter at 30 and summer-ish at 79 "Engineering Intern (Summer 2027)"
    assert got["kind"] == "matched" and got["row"]["row"] == 79, got


def test_google_meet_calendar_invite_is_not_a_google_job_match():
    rec = _rec(sender="Nidhi Kirani <nidhi.kirani@gmail.com>",
               subject="Invitation: Avery Example and Nidhi Kirani @ Wed Nov 18",
               body="Location: Google Meet (instructions in description). Event Name: CBC Marketing and Communications Interview. https://meet.google.com/abc")
    rows = _rows() + [{"row": 55, "company": "Google", "title": "Software Engineer II, Early Career - United States", "status": "",
                       "note": "", "email": "", "url": "https://www.google.com/about/careers", "app_date": date(2026, 11, 7),
                       "g_serial": "46333", "ids": set()}]
    got = match.match_row(rec, rows, {"company": "", "job_title": "CBC Marketing and Communications Interview", "req_id": ""})
    assert got["kind"] == "unmatched" or (got.get("row") and got["row"]["company"] != "Google"), got


def test_self_closing_status_does_not_eat_q(tmp_path):
    """Empty self-closing L/M cells must not swallow N/O/Q when status is written."""
    from apply.mail_sync import excel_update
    from apply.p2 import tracker_read
    from zipfile import ZipFile, ZIP_DEFLATED

    sheet = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">
<sheetData>
<row r="5"><c r="D5" t="inlineStr"><is><t>Company</t></is></c><c r="F5" t="inlineStr"><is><t>Title</t></is></c><c r="L5" t="inlineStr"><is><t>Status</t></is></c></row>
<row r="6"><c r="D6" t="inlineStr"><is><t>Acme</t></is></c><c r="F6" t="inlineStr"><is><t>Intern</t></is></c><c r="G6"><v>46324</v></c><c r="L6" s="1"/><c r="M6" s="1"/><c r="N6" s="3"/><c r="O6" s="3"/><c r="Q6" s="15" t="inlineStr"><is><t>https://example.com/job</t></is></c></row>
</sheetData>
</worksheet>
"""
    xlsx = tmp_path / "tracking" / "t.xlsx"
    xlsx.parent.mkdir()
    with ZipFile(xlsx, "w", ZIP_DEFLATED) as z:
        z.writestr("xl/worksheets/sheet1.xml", sheet)
        z.writestr("xl/sharedStrings.xml", "<sst xmlns=\"http://schemas.openxmlformats.org/spreadsheetml/2006/main\"></sst>")
        z.writestr("[Content_Types].xml", "<Types></Types>")
    excel_update.update_rows(xlsx, [{
        "row": 6, "company": "Acme", "title": "Intern",
        "old_status": "", "new_status": "Rejected",
        "old_note": "", "new_note": "11-05 拒信: Update",
        "g_serial": "46324",
    }])
    rows = tracker_read.rows(xlsx)
    assert rows[6]["L"] == "Rejected"
    assert "拒信" in rows[6]["M"]
    assert rows[6]["Q"] == "https://example.com/job"
    assert rows[6]["D"] == "Acme"
    xml = ZipFile(xlsx).read("xl/worksheets/sheet1.xml").decode()
    assert 'r="Q6"' in xml
    assert 'r="N6"' in xml
    assert 'r="O6"' in xml


def test_scam_unfortunately_is_confirmation_not_rejection():
    rec = _rec(
        sender="no-reply@duolingo.com",
        subject="Thank you for applying to Duolingo!",
        body=(
            "Hi Avery,\n\nThank you for applying to Duolingo! This email is to confirm your "
            "application has been received for Data Scientist, Intern. We will review it as soon "
            "as we can and reach out if you seem to be a good fit for the position.\n\n"
            "Unfortunately, there is a rise in scammers pretending to be real Duolingo employees. "
            "Duolingo and our employees will never ask for your Social Security number, bank details, "
            "or passport info.\n\nWarmly,\nDuolingo"
        ),
    )
    assert classify.rule_classify(rec) == "confirmation"
    # A real soft-reject that also says thank you must still be a rejection.
    real = _rec(
        subject="An update on your Coinbase application",
        body="Thank you for your interest. Unfortunately, we will not be moving forward with your application.",
    )
    assert classify.rule_classify(real) == "rejection"


def test_catl_and_futu_aliases_match():
    rows = [
        {"row": 51, "company": "宁德时代", "title": "没有具体岗位", "status": "", "note": "",
         "email": "", "url": "", "app_date": date(2026, 10, 31), "g_serial": "46326", "ids": set()},
        {"row": 8, "company": "FUTU", "title": "数据分析实习生", "status": "Applied", "note": "",
         "email": "", "url": "", "app_date": date(2026, 10, 28), "g_serial": "46323", "ids": set()},
    ]
    assert match.same_employer("CATL", "宁德时代")
    assert match.same_employer("富途", "FUTU")
    assert match.mentions_company("【宁德时代】2027届校招简历投递成功通知", "宁德时代")
    assert match.mentions_company("感谢你投递富途公司的数据分析实习生职位", "FUTU")
    catl = match.match_row(
        _rec(subject="【宁德时代】2027届校招简历投递成功通知", body="感谢你投递宁德时代。", sender="CATL-Recruiter@catl.com"),
        rows,
        {"company": "CATL", "job_title": "", "req_id": ""},
    )
    assert catl["kind"] == "matched" and catl["row"]["row"] == 51
    futu = match.match_row(
        _rec(subject="感谢你投递富途公司的数据分析实习生职位", body="Avery Example，thanks for applying the 数据分析实习生 from 富途",
             sender="富途 <futu5-no-reply@mail.mokahr.com>"),
        rows,
        {"company": "富途", "job_title": "数据分析实习生", "req_id": ""},
    )
    assert futu["kind"] == "matched" and futu["row"]["row"] == 8
    # Aliases must not loosen the FUTU/future word-boundary guard.
    future = match.company_hits(
        _rec(subject="An update on your Coinbase application", body="we will not be moving forward in the future"),
        rows + _rows(),
        "",
    )
    assert all(r["company"] != "FUTU" for r in future)


def test_excel_write_refreshes_snapshot_from_readback(tmp_path):
    from apply.mail_sync import snapshot
    tracking = tmp_path / "tracking"
    tracking.mkdir()
    xlsx = tracking / "tech投递2027.xlsx"
    _mini_xlsx(xlsx)
    snap = tmp_path / "tracker_rows.json"
    update_rows(
        xlsx,
        [{
            "row": 6, "company": "Coinbase", "title": "Data Engineer Intern",
            "old_status": "waiting first round", "new_status": "Rejected",
            "old_note": "no portal", "new_note": "no portal; 11-13 拒信",
            "g_serial": "46322",
        }],
        snapshot_path=snap,
    )
    rows = json.loads(snap.read_text(encoding="utf-8"))
    by = {r["row"]: r for r in rows}
    assert by[6]["status"] == "Rejected"
    assert "11-13 拒信" in by[6]["note"]
    assert by[6]["g_serial"] == "46322"  # column G must stay untouched
    assert by[6]["company"] == "Coinbase"
    # A write against a temp workbook must not create a sidecar unless asked.
    assert not (tracking / "tracker_rows.json").exists()


def test_offline_sync_drops_stale_and_already_applied_writes(tmp_path):
    from apply.mail_sync import snapshot
    from apply.mail_sync.pipeline import run_sync

    snap_rows = [
        {"row": 6, "company": "NBA", "title": "AI Intern", "status": "Applied",
         "note": "already written", "email": "", "url": "", "app_date": "2026-10-28",
         "g_serial": "46323", "E": "", "Q": "", "Q_link": "", "E_link": ""},
        {"row": 7, "company": "FUTU", "title": "数据分析实习生", "status": "waiting first round",
         "note": "", "email": "", "url": "", "app_date": "2026-10-28",
         "g_serial": "46323", "E": "", "Q": "", "Q_link": "", "E_link": ""},
        {"row": 8, "company": "Netic", "title": "SWE Intern", "status": "Applied",
         "note": "", "email": "", "url": "", "app_date": "2026-10-28",
         "g_serial": "46323", "E": "", "Q": "", "Q_link": "", "E_link": ""},
    ]
    tracker = tmp_path / "tracker_rows.json"
    tracker.write_text(json.dumps(snap_rows), encoding="utf-8")
    changeset = tmp_path / "changeset-primary-20261114.json"
    changeset.write_text(json.dumps({
        "account": "avery.example@example.edu",
        "excel_written": True,
        "changes": [{"row": 7, "new_status": "Applied", "message_id": None}],
    }), encoding="utf-8")

    # Direct filter: target status already in the snapshot.
    kept, dropped = snapshot.drop_already_applied(
        [{"row": 6, "new_status": "Applied", "kind": "confirmation", "new_note": "11-15 收到确认"}],
        snap_rows,
        report_dir=tmp_path,
    )
    assert kept == []
    assert dropped[0]["drop_reason"] == "status_already_in_snapshot"

    # A genuine new OA is kept.
    kept, dropped = snapshot.drop_already_applied(
        [{"row": 8, "new_status": "OA", "kind": "oa", "new_note": "11-15 OA"}],
        snap_rows,
        report_dir=tmp_path,
    )
    assert [w["row"] for w in kept] == [8] and dropped == []

    report = run_sync(
        account="avery.example@example.edu",
        tracker_path=tracker,
        state_path=tmp_path / "mail_state.json",
        report_dir=tmp_path,
        dry_run=True,
        write_excel=False,
        prefetched=[],
        include_normalize=True,
        client=_FakeClient([]),
    )
    assert report["snapshot_refreshed"] is False
    assert report["writes"] == []
    assert any(d["row"] == 7 and d["drop_reason"] == "already_in_applied_changeset"
               for d in report["stale_dropped"])
    # Unapplied changeset next to the report must not hide a real new status.
    pending = tmp_path / "changeset-20261115-090207.json"
    pending.write_text(json.dumps({
        "account": "avery.example@example.edu",
        "changes": [{"row": 8, "new_status": "OA"}],
    }), encoding="utf-8")
    kept, dropped = snapshot.drop_already_applied(
        [{"row": 8, "new_status": "OA", "kind": "oa"}],
        snap_rows,
        report_dir=tmp_path,
    )
    assert [w["row"] for w in kept] == [8]

