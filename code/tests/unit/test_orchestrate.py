"""P4 orchestrator: selection/dedupe, status classification, archive + summary (no browser, no LLM)."""
import json
from datetime import date, datetime
from pathlib import Path

from apply import orchestrate as o


def _ledger(tmp_path, snap_rows=(), roots=()):
    snap = tmp_path / "snap.json"
    snap.write_text(json.dumps(list(snap_rows)))
    return o.Ledger("", str(snap), list(roots), today=date(2026, 11, 16))


def _c(rank, company, role, url, ats="workday", **kw):
    return dict(rank=rank, company=company, role=role, url=url, ats=ats, location="Chicago, IL", rank_score=0.8, score=0.7, **kw)


def test_select_dedupes_caps_and_flags(tmp_path):
    # earlier submit-mode attempt (UNCONFIRMED: lock present) must never be reopened
    jd = tmp_path / "old" / "07-rilla"
    (jd / "run").mkdir(parents=True)
    (jd / "job.json").write_text(json.dumps({"url": "https://jobs.ashbyhq.com/rilla/11111111-2222-3333-4444-555555555555", "submit": True}))
    (jd / "run" / "submit.attempted").write_text("x")
    snap = [{"row": 120, "company": "Cisco", "title": "SWE Intern", "url": "https://cisco.wd5.myworkdayjobs.com/x/job/A_R1001",
             "app_date": "2026-11-15"},
            {"row": 121, "company": "Acme", "title": "Data Intern", "url": "https://a.example/1", "app_date": "2026-11-01"},
            {"row": 122, "company": "Acme", "title": "ML Intern", "url": "https://a.example/2", "app_date": "2026-10-20"}]
    led = _ledger(tmp_path, snap, [tmp_path / "old"])
    ranked = [
        _c(1, "Cisco", "Other title", "https://cisco.wd5.myworkdayjobs.com/x/job/A_R1001"),          # same url key
        _c(2, "Rilla", "SWE Intern", "https://jobs.ashbyhq.com/rilla/11111111-2222-3333-4444-555555555555", "ashby"),
        _c(3, "Acme", "AI Intern", "https://a.example/3"),                                           # 2 in 90 days
        _c(4, "Beta", "Senior Software Engineer Intern", "https://b.example/1"),                     # seniority flag
        _c(5, "Gamma", "Software Engineer Intern", "https://g.example/1"),
        _c(6, "Gamma", "Software Engineer Intern", "https://g.example/2"),                           # same title in run
        _c(7, "Delta", "Data Intern", "https://boards.greenhouse.io/delta/jobs/123", "greenhouse"),
        _c(8, "Eps", "Data Intern", "https://e.example/1"),
        _c(9, "Zeta", "Data Intern", "https://z.example/1"),
    ]
    recs = o.select(ranked, led, 2, None, set(), lambda u: "Summer 2027 internship" if "e.example" not in u else
                    "Must be a U.S. citizen. Summer 2027")
    sel = [r for r in recs if r["selected"]]
    assert [r["company"] for r in sel] == ["Gamma", "Delta"] and [r["seq"] for r in sel] == [1, 2]
    why = {r["rank"]: r["reason"] for r in recs if not r["selected"]}
    assert "same url key" in why[1] and "attempted before" in why[2] and "company cap" in why[3]
    assert "seniority" in why[4] and "same company+title" in why[6]
    assert all(r["rank"] <= 7 for r in recs)                          # stops once n are selected
    # platform filter + visa flag
    recs = o.select(ranked[6:], led, 5, {"workday"}, set(), lambda u: "Must be a U.S. citizen" if "e.example" in u else "")
    st = {r["rank"]: (r["selected"], r["reason"]) for r in recs}
    assert st[7][0] is False and "platform" in st[7][1] and "visa" in st[8][1] and st[9][0] is True


def test_classify_and_pending():
    m_fb = {"stuck_fallback": {"uses": 1, "advanced": 1}}
    assert o.classify({"status": "SUBMITTED"}, {"stuck_fallback": {"uses": 0}}, 0)[0] == o.SUBMITTED_AUTONOMOUS
    assert o.classify({"status": "SUBMITTED"}, m_fb, 0)[0] == o.SUBMITTED_AFTER_FALLBACK
    assert o.classify({"status": "UNCONFIRMED", "reason": ""}, {}, 1)[0] == o.UNCONFIRMED
    assert o.classify({"status": "CAPTCHA", "reason": "hCaptcha"}, {}, 1) == (o.PENDING_APPLICANT, "hCaptcha")
    assert o.classify({"status": "PENDING"}, {}, 0)[0] == o.PENDING_APPLICANT
    assert o.classify({"status": "BLOCKED", "reason": "DataDome"}, {}, 1) == (o.FAILED, "DataDome")
    assert o.classify(None, None, 2)[0] == o.SKIPPED
    assert o.classify(None, None, None)[0] == o.FAILED
    items = o.pending_items({"status": "PENDING", "pending_items": [
        {"field": "Was AI used to fill this application?", "reason": "AI-use question", "page": 3, "required": True}]},
        o.PENDING_APPLICANT, Path("/nonexistent"))
    assert items[0]["kind"] == "question" and items[0]["question"].startswith("Was AI used")
    assert o.pending_items({"status": "CAPTCHA", "reason": "r"}, o.PENDING_APPLICANT, Path("/x"))[0]["kind"] == "captcha"
    assert o.pending_items({"status": "UNCONFIRMED"}, o.UNCONFIRMED, Path("/x"))[0]["kind"] == "unconfirmed"


def test_visa_flag_wording():
    v = o.REVIEW_CHECKS[0][1]
    assert v.search("who would not require visa support including H-1B, CPT/OPT/STEM, etc.")          # Cigna 2026-11-15
    assert v.search("Do not apply for this role if you will need Entegris immigration sponsorship (e.g., H1B, TN, STEM OPT, etc.)")
    assert not v.search("We do not offer visa sponsorship for this role.")                            # CPT internship: fine
    assert not v.search("You can opt out of emails anytime.")


def test_job_id_and_maintenance():
    assert o.job_id("https://hubinternational.wd1.myworkdayjobs.com/hub/job/Chicago-IL/AI-Engineering-Intern_R0039470", "workday") == "R0039470"
    assert o.job_id("https://boards.greenhouse.io/x/jobs/4567", "greenhouse") == "4567"
    assert o.in_workday_maintenance(datetime(2026, 11, 21, 3, 0, tzinfo=o.ET))
    assert not o.in_workday_maintenance(datetime(2026, 11, 21, 6, 0, tzinfo=o.ET))


def test_collect_archive_and_summary(tmp_path, monkeypatch):
    """A submitted job dir -> archive copy, tracker row with relative links, no password in outputs; run.json/jobs.json/index."""
    import argparse
    pdf = tmp_path / "Avery Example Resume.pdf"
    pdf.write_bytes(b"%PDF-1.4 x")
    a = argparse.Namespace(n=1, platforms="", max_age_days=7, p2_top=40, max_fetch=10, feeds="", scraper_root="s",
                           tracker="", snapshot="", templates_dir=str(tmp_path), all_info="a", ledger_root=[],
                           allow_flags="", headless=True, job_timeout=10, submit=True, fill_only=False,
                           run_root=str(tmp_path / "runs"), ignore_maintenance=False, stage_only=True, fetch_jd=False)
    run = o.Run(a)
    (run.root / "jd_cache").mkdir(parents=True)
    (run.root / "jd_cache" / "abc.json").write_text(json.dumps({
        "apply_url": "https://acme.wd1.myworkdayjobs.com/a/job/X/Data-Intern_R123", "title": "Data Intern",
        "jd": "Acme is hiring a Data Intern for Summer 2027."}))
    jd = run.dir / "jobs" / "01-acme"
    (jd / "run").mkdir(parents=True)
    shot = jd / "run" / "submission-confirmation.png"
    shot.write_bytes(b"png")
    (jd / "result.json").write_text(json.dumps({"status": "SUBMITTED", "screenshot": str(shot), "confirmation_text": "Thanks",
                                                "submit_clicked_at": "2026-11-16T10:00:00-0500", "pending_items": []}))
    (jd / "run" / "metrics.json").write_text(json.dumps({"llm_requests": 4, "est_cost_usd": 0.003, "tokens": {"input": 10},
                                                         "stuck_fallback": {"uses": 1, "advanced": 1}}))
    (jd / "account.json").write_text(json.dumps([{"company": "Acme (ATS)", "email": "e@x", "source": "shared",
                                                  "password_file": "shared password file"}]))
    j = {"seq": 1, "rank": 1, "company": "Acme", "title": "Data Intern", "url": "https://acme.wd1.myworkdayjobs.com/a/job/X/Data-Intern_R123",
         "platform": "workday", "job_key": "01-acme", "resume_pdf": str(pdf), "archive_dir": "Data", "selected": True,
         "status": o.PLANNED, "reason": "", "timings": {}, "llm": o.llm_usage(None), "stuck_fallback": {"uses": 0, "advanced": 0}}
    run.jobs = [j]
    run.collect(j, jd, 0)
    assert j["status"] == o.SUBMITTED_AFTER_FALLBACK and j["llm"]["requests"] == 4
    row = j["tracker_row"]
    folder = "applications/2026/2026-11-16_Acme_R123"
    assert row["resume_rel"] == f"../{folder}/Avery%20Example%20Resume.pdf"
    assert row["shot_rel"] == f"../{folder}/submission-confirmation.png"
    assert row["jd_rel"] == f"../{folder}/jd.txt" and j["artifacts"]["application_folder"] == folder
    staged = run.dir / "pc_stage" / "archive" / folder
    assert Path(j["artifacts"]["resume_archive"]).exists()
    txt = (staged / "jd.txt").read_text()
    assert txt.startswith("URL: https://acme.wd1.myworkdayjobs.com/a/job/X/Data-Intern_R123\nFetched: ") and "Summer 2027" in txt
    meta = json.loads((staged / "meta.json").read_text())
    assert meta["jd_saved"] and meta["job_id"] == "R123" and set(meta["files"]) == {
        "Avery Example Resume.pdf", "submission-confirmation.png", "jd.txt"} and len(meta["sha256"]) == 3
    from apply.tracker import outbox
    pend = outbox.pending()
    assert len(pend) == 1 and pend[0]["field"] == "I" and pend[0]["new"] == f"../{folder}/jd.txt"
    assert pend[0]["key"]["url"].endswith("Data-Intern_R123") and pend[0]["old"] == ""
    run.excel()
    assert run.run["excel"]["status"] == "queued" and run.run["excel"]["outbox_changes"] == 2
    pend = outbox.pending()
    rowc = [c for c in pend if c["field"] == "ROW"][0]
    e = json.loads(rowc["new"])
    assert e["company"] == "Acme" and e["role"] == "Data Intern" and e["status"] == "Applied" and e["date"] == "2026-11-16"
    assert e["resume_rel"] == f"../{folder}/Avery%20Example%20Resume.pdf" and rowc["job_key"] == "01-acme"
    accc = json.loads([c for c in pend if c["field"] == "ACCOUNT"][0]["new"])
    assert accc == {"company": "Acme", "email": "e@x", "password_source": "shared", "password_file": ""}
    assert "assword" not in json.dumps([c for c in pend if c["field"] == "ACCOUNT"]).replace("password_source", "").replace("password_file", "")
    run.finish()
    r = json.loads((run.dir / "run.json").read_text())
    assert r["status"] == "ok" and r["counts"]["submitted"] == 1 and r["cost"]["llm_requests"] == 4
    idx = (Path(a.run_root) / "index.jsonl").read_text().splitlines()
    assert json.loads(idx[-1])["run_id"] == run.run_id
    assert json.loads((run.dir / "jobs.json").read_text())["jobs"][0]["status"] == o.SUBMITTED_AFTER_FALLBACK


def test_select_directions_filter():
    class L:
        rows, attempted = [], set()
        from apply.p2 import tracker_read as tr
        def duplicate(self, *a): return ""
        def company_count_90d(self, c): return 0
    ranked = [{"rank": 1, "company": "A", "role": "Data Analyst Intern", "url": "u1", "ats": "greenhouse", "direction": "General Data"},
              {"rank": 2, "company": "B", "role": "Software Engineer Intern", "url": "u2", "ats": "greenhouse", "direction": "SWE"}]
    out = o.select(ranked, L(), 1, None, set(), lambda u: "", {"swe"})
    assert [r["company"] for r in out if r["selected"]] == ["B"] and "direction" in out[0]["reason"]


def test_off_cycle_title_is_season_flag():
    f = o.review_flags({"role": "Software Engineering Intern - Full-time Internship (Jan - June 2027)"})
    assert any(x.startswith("season:") for x in f)
    assert not any(x.startswith("season:") for x in o.review_flags({"role": "Software Engineer Intern - Summer 2027 (May to August)"}))
