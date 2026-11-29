"""apply.job_runner refuses re-runs of a job whose Submit was clicked, and postings already in the tracker."""
from pathlib import Path

from apply import job_runner
from apply.submit_guard import LOCK_NAME


def test_refuses_when_submit_lock_exists(tmp_path):
    (tmp_path / "run").mkdir()
    assert job_runner.refuse_reason(tmp_path, "https://x.wd1.myworkdayjobs.com/a/job/X_R1") == ""
    (tmp_path / "run" / LOCK_NAME).write_text("clicked")
    assert "never run it again" in job_runner.refuse_reason(tmp_path, "https://x.wd1.myworkdayjobs.com/a/job/X_R1")
    assert job_runner.main(["--url", "u", "--resume", "r.pdf", "--role-category", "SWE", "--job-dir", str(tmp_path)]) \
        == job_runner.REFUSED


def test_refuses_posting_already_in_tracker(tmp_path, monkeypatch):
    import apply.p2.tracker_read as tr
    trk = tmp_path / "t.xlsx"
    trk.write_bytes(b"x")
    monkeypatch.setattr(tr, "find_dup", lambda path, c, t, u: [(88, "same url key", "Vanderlande", "Intern")])
    why = job_runner.refuse_reason(tmp_path, "https://v.wd3.myworkdayjobs.com/x/job/Y_JR1", "Vanderlande", "Intern", str(trk))
    assert "row 88" in why and "never apply twice" in why


def test_password_loaded_from_file_without_echo(tmp_path, monkeypatch, capsys):
    monkeypatch.delenv("WORKDAY_PASSWORD", raising=False)
    f = tmp_path / "pw.txt"
    f.write_text("S3cret#Value\n")
    monkeypatch.setenv("APPLY_WORKDAY_PASSWORD_FILE", str(f))
    assert job_runner.load_shared_password()
    import os
    assert os.environ["WORKDAY_PASSWORD"] == "S3cret#Value"
    assert "S3cret" not in capsys.readouterr().out
