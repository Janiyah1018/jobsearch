"""Outbox -> Excel in place (conflicts, read-back, history snapshot), pull, effective view; mail-sync daily wrapper."""
import json
import zipfile
from pathlib import Path

import pytest

from apply import config
from apply.mail_sync import daily, state
from apply.p2 import tracker_read
from apply.tracker import excel_apply, mirror, outbox
from test_tracker_write import _tracker


@pytest.fixture
def xlsx(tmp_path):
    (tmp_path / "tracking").mkdir()
    p = tmp_path / "tracking" / "tech投递2027.xlsx"
    _tracker(p)
    return p


def _key(rows):
    r = rows[0]
    return {"row": r["row"], "company": r["company"], "title": r["title"], "g_serial": r["g_serial"]}


def test_pull_builds_mirror_and_effective_view(xlsx):
    res = mirror.pull(xlsx)
    rows = mirror.load()
    assert res["rows"] == 1 and rows[0]["company"] == "Nex" and rows[0]["g_serial"] == "46335"
    assert rows[0]["status"] == "Applied" and rows[0]["applied_date"] == "2026-11-09"
    outbox.enqueue([outbox.make_change(_key(rows), "L", "Applied", "OA", "test", "oa")])
    assert mirror.effective_rows()[0]["status"] == "OA"
    assert mirror.load()[0]["status"] == "Applied"          # the mirror itself only changes on pull


def test_enqueue_dedupes_identical_pending(xlsx):
    mirror.pull(xlsx)
    k = _key(mirror.load())
    c = outbox.make_change(k, "L", "Applied", "Rejected", "a", "rejection")
    assert len(outbox.enqueue([c])) == 1
    assert outbox.enqueue([outbox.make_change(k, "L", "Applied", "Rejected", "b", "rejection")]) == []
    assert outbox.status()["pending"] == 1


def test_apply_outbox_writes_reads_back_and_reports_conflicts(xlsx):
    mirror.pull(xlsx)
    k = _key(mirror.load())
    outbox.enqueue([
        outbox.make_change(k, "L", "Applied", "Rejected", "mail", "rejection"),
        outbox.make_change(k, "M", "", "11-27 拒信: Update", "mail", "rejection", append="11-27 拒信: Update"),
        outbox.make_change({"url": "https://example.com/nex", "company": "Nex", "title": "SWE Intern"}, "I", "",
                           "../applications/2026/2026-11-27_Nex_1/jd.txt", "p4", "jd"),
        outbox.make_change(k, "L", "Interview", "Offer", "stale", "offer"),          # Ryan's cell no longer says Interview
        outbox.make_change({"url": "https://example.com/other"}, "I", "", "../x/jd.txt", "p4", "jd"),  # row not appended yet
    ])
    with pytest.raises(excel_apply.RefuseWrite):                 # this machine does not own the Excel
        excel_apply.apply_outbox(xlsx)
    dry = excel_apply.apply_outbox(xlsx, dry_run=True)
    assert len(dry["would_apply"]) == 3 and len(dry["conflicts"]) == 1 and len(dry["waiting"]) == 1
    before = set(xlsx.parent.iterdir())
    res = excel_apply.apply_outbox(xlsx, force=True)
    assert len(res["applied"]) == 3 and len(res["conflicts"]) == 1 and len(res["waiting"]) == 1
    assert set(xlsx.parent.iterdir()) == before                   # nothing next to the workbook
    assert Path(res["history_snapshot"]).exists() and Path(res["history_snapshot"]).parent == config.path("history_dir")
    d = tracker_read.rows(xlsx)[6]
    assert d["L"] == "Rejected" and d["M"] == "11-27 拒信: Update" and d["D"] == "Nex" and d["G"] == "46335"
    assert d["I"] == "jd.txt" and d["I_link"] == "../applications/2026/2026-11-27_Nex_1/jd.txt"
    assert d["Q_link"] == "https://example.com/nex"
    st = outbox.status()
    assert st["applied"] == 3 and st["conflict"] == 1 and st["pending"] == 1
    assert mirror.load()[0]["status"] == "Rejected" and mirror.load()[0]["jd"].endswith("jd.txt")
    again = excel_apply.apply_outbox(xlsx, force=True)
    assert again["applied"] == [] and len(again["waiting"]) == 1


def test_refuses_when_excel_is_open(xlsx, monkeypatch):
    mirror.pull(xlsx)
    outbox.enqueue([outbox.make_change(_key(mirror.load()), "L", "Applied", "OA", "t", "oa")])
    (xlsx.parent / f"~${xlsx.name}").write_text("lock")
    monkeypatch.setenv("APPLY_TRACKING_LIVE_EXCEL_WRITE", "true")
    with pytest.raises(excel_apply.RefuseWrite, match="open"):
        excel_apply.apply_outbox(xlsx)
    assert tracker_read.rows(xlsx)[6]["L"] == "Applied"


def test_changes_from_update_splits_status_and_note():
    u = {"row": 6, "company": "Nex", "title": "SWE Intern", "g_serial": "46335", "old_status": "Applied",
         "new_status": "OA", "old_note": "x", "new_note": "x; 11-27 OA: Assessment", "kind": "oa", "message_id": "m1"}
    ch = outbox.changes_from_update(u, "mail_sync:a:m1")
    assert [c["field"] for c in ch] == ["L", "M"] and ch[1]["append"] == "11-27 OA: Assessment"


class _Client:
    model = "deepseek-flash"

    def __init__(self, answers):
        self.answers = list(answers)
        self.stats = type("S", (), {"requests": []})()

    def complete_json(self, messages):
        return dict(self.answers.pop(0))


def _mirror_rows():
    mirror.save([{"schema": 1, "row": 10, "company": "Coinbase", "title": "Data Engineer Intern", "applied_date": "2026-10-27",
                  "g_serial": "46322", "status": "Applied", "note": "", "email": "", "url": "https://coinbase.com/j/1",
                  "E": "", "Q": "", "E_link": "", "Q_link": ""}])


def test_daily_mail_sync_input_adapter_next_round_and_state(tmp_path, monkeypatch):
    monkeypatch.setenv("APPLY_GMAIL_TOKEN_FILE_RYANZHOU", str(tmp_path / "none.json"))
    monkeypatch.setenv("APPLY_GMAIL_TOKEN_FILE_ZHOURYAN63", str(tmp_path / "none2.json"))
    _mirror_rows()
    state.save({"last_sync": "2026-11-27T08:55:57-0500", "processed_message_ids": [], "by_account": {}},
               config.path("mail_state"), last_sync=False)
    msgs = tmp_path / "msgs.json"
    msgs.write_text(json.dumps([{"id": "x1", "from": "Coinbase <no-reply@coinbase.com>", "subject":
                                 "Coinbase Data Engineer Intern: online assessment", "date": "2026-11-27T15:00:00+00:00",
                                 "body": "Please complete the HackerRank online assessment for Coinbase within 7 days."}]))
    oa = {"category": "oa", "confidence": "high", "company": "Coinbase", "job_title": "Data Engineer Intern",
          "req_id": "", "evidence": "HackerRank"}
    dry = daily.run([daily.accounts.ZHOURYAN], inputs={daily.accounts.ZHOURYAN: msgs}, client=_Client([oa]), dry_run=True)
    assert dry["counts"]["next_round"] == 1 and outbox.pending() == []
    assert dry["accounts"][0]["since"] == "2026-11-27" and dry["accounts"][0]["would_enqueue"][0]["new"] == "OA"
    res = daily.run([daily.accounts.ANDREW, daily.accounts.ZHOURYAN], inputs={daily.accounts.ZHOURYAN: msgs},
                    client=_Client([oa]))
    assert res["notify"] and "Coinbase" in res["message"] and "OA" in res["message"]
    assert res["needs_input"][0]["account"] == daily.accounts.ANDREW and "after:2026/11/26" in res["needs_input"][0]["gmail_query"]
    assert {(c["field"], c["new"]) for c in outbox.pending()} >= {("L", "OA")}
    st = state.load(config.path("mail_state"))
    assert "x1" in st["by_account"][daily.accounts.ZHOURYAN]["processed_message_ids"]
    assert st["by_account"][daily.accounts.ZHOURYAN]["last_sync"].startswith("2026") 
    assert st["by_account"][daily.accounts.ANDREW]["last_sync"] == "2026-11-27T08:55:57-0500"   # skipped account keeps its start
    again = daily.run([daily.accounts.ZHOURYAN], inputs={daily.accounts.ZHOURYAN: msgs}, client=_Client([]))
    assert again["counts"]["next_round"] == 0 and again["accounts"][0]["skipped_processed"] == 1 and not again["notify"]


def test_rejection_is_silent(tmp_path, monkeypatch):
    _mirror_rows()
    msgs = tmp_path / "m.json"
    msgs.write_text(json.dumps({"messages": [{"id": "r1", "from": "Coinbase", "subject": "An update on your Coinbase application",
                                             "date": "2026-11-27T15:00:00+00:00",
                                             "body": "Unfortunately we will not be moving forward with your Coinbase application."}]}))
    rej = {"category": "rejection", "confidence": "high", "company": "Coinbase", "job_title": "Data Engineer Intern",
           "req_id": "", "evidence": "unfortunately"}
    res = daily.run([daily.accounts.ZHOURYAN], inputs={daily.accounts.ZHOURYAN: msgs}, client=_Client([rej]))
    assert not res["notify"] and res["message"] == "" and res["counts"]["silent"] == 1
    assert any(c["new"] == "Rejected" for c in outbox.pending())


def test_need_bodies_lists_only_job_candidates(tmp_path):
    _mirror_rows()
    p = tmp_path / "env.json"
    p.write_text(json.dumps([
        {"id": "a", "from": "Coinbase Recruiting <r@coinbase.com>", "subject": "Your Coinbase application", "body": ""},
        {"id": "b", "from": "Promo <x@shop.com>", "subject": "50% off", "snippet": "unsubscribe", "body": ""},
    ]))
    out = daily.need_bodies(p, daily.accounts.ZHOURYAN)
    assert [m["id"] for m in out["need_body"]] == ["a"] and out["envelopes"] == 2


def test_apply_outbox_can_correct_company_name(xlsx):
    """Ryan confirmed row-17 'strip' should be 'Stripe'; D is a regular text cell."""
    mirror.pull(xlsx)
    k = _key(mirror.load())
    assert k["company"] == "Nex"
    outbox.enqueue([outbox.make_change(k, "D", "Nex", "Nex Corp", "manual", "spelling")])
    res = excel_apply.apply_outbox(xlsx, force=True)
    assert len(res["applied"]) == 1 and res["conflicts"] == []
    d = tracker_read.rows(xlsx)[6]
    assert d["D"] == "Nex Corp" and d["F"] == "SWE Intern" and d["G"] == "46335" and d["L"] == "Applied"
    assert mirror.load()[0]["company"] == "Nex Corp"
