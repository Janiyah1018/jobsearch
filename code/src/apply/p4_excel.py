"""Write a P4 run's staged Excel rows into the LIVE workbooks, in place (run on the applicant's PC, or called by the
orchestrator when it runs there).  No copies, no backups; dedupe first; read back.  Never prints a password.

    python -m apply.p4_excel <stage_dir> [--project <data root>] [--secrets-json <tmp file>] [--dry-check]
    python -m apply.p4_excel make-secrets <stage_dir> <out_json>     # box side, see below

<stage_dir> is <run_dir>/pc_stage from apply.orchestrate: tracker_rows.json, account_rows.json, archive/applications/.
* archive/applications/ is copied into <project>/applications (existing files are left alone), so the tracker's
  relative links ../applications/<YYYY>/<date>_<Company>_<id>/{Avery%20Example%20Resume.pdf,jd.txt,...} resolve.
  The I (jd) link is not written here: it is an outbox change (bin/apply tracker apply-outbox).
* tracker rows: apply.tracker_write.append_applications (status Applied; G = submit date; N/P relative links).
  Rows already present (url key / job id / company+title) are skipped.
* account rows: apply.accounts.append_account. Password: "shared" -> WORKDAY_PASSWORD or the file in
  APPLY_WORKDAY_PASSWORD_FILE; anything else -> --secrets-json {job_key: password}. That file is deleted after use.
  make-secrets builds it on the box from the 0600 pending_accounts files (value never printed); copy it to the PC Temp
  stage with the rest and let this command delete it.
* prints read-back results and writes <stage_dir>/excel_result.json (row numbers, no passwords).
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
from datetime import datetime
from pathlib import Path


def _shared_password() -> str:
    pw = os.environ.get("WORKDAY_PASSWORD") or ""
    if not pw:
        f = os.environ.get("APPLY_WORKDAY_PASSWORD_FILE") or ""
        if f and Path(f).exists():
            pw = Path(f).read_text(encoding="utf-8").strip()
    return pw


def copy_archive(stage: Path, project: Path) -> list[str]:
    copied = []
    src = stage / "archive"
    if not src.exists():
        return copied
    for p in src.rglob("*"):
        if p.is_file():
            dst = project / p.relative_to(src)
            if not dst.exists():
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(p, dst)
                copied.append(str(dst))
    return copied


def write_stage(stage: Path, project: Path, secrets_json: str = "", dry_check: bool = False) -> dict:
    from . import accounts, tracker_write
    from .p2 import tracker_read
    stage, project = Path(stage), Path(project)
    tracker = project / "tracking" / "applications.xlsx"
    acct_xlsx = project / "tracking" / "accounts.xlsx"
    rows = json.loads((stage / "tracker_rows.json").read_text(encoding="utf-8")) if (stage / "tracker_rows.json").exists() else []
    accts = json.loads((stage / "account_rows.json").read_text(encoding="utf-8")) if (stage / "account_rows.json").exists() else []
    secrets = {}
    if secrets_json and Path(secrets_json).exists():
        secrets = json.loads(Path(secrets_json).read_text(encoding="utf-8"))
    res = {"tracker_rows_by_key": {}, "tracker_skipped": [], "account_rows": [], "account_skipped": [], "archive_copied": 0}
    try:
        todo = []
        for r in rows:
            hits = tracker_read.find_dup(tracker, r["company"], r["role"], r["url"])
            if hits:
                res["tracker_skipped"].append({"job_key": r.get("job_key"), "why": f"row {hits[0][0]} {hits[0][1]}"})
            else:
                todo.append(r)
        have = {(c or "").strip().lower() for c, _ in accounts.account_rows(acct_xlsx)}
        acc_todo = []
        for a in accts:
            if a["company"].strip().lower() in have:
                res["account_skipped"].append({"company": a["company"], "why": "company already in the accounts workbook"})
                continue
            pw = _shared_password() if a.get("password_source") == "shared" else secrets.get(a.get("job_key", ""), "")
            if not pw:
                res["account_skipped"].append({"company": a["company"], "why": "password not available on this machine"})
                continue
            acc_todo.append((a, pw))
            have.add(a["company"].strip().lower())
        if dry_check:
            res.update(would_write_tracker=len(todo), would_write_accounts=len(acc_todo))
            return res
        res["archive_copied"] = len(copy_archive(stage, project))
        if todo:
            entries = []
            for r in todo:
                e = {k: r[k] for k in ("company", "url", "role", "status", "note", "resume_rel", "shot_rel")}
                if r.get("submitted_at"):
                    try:
                        e["date"] = datetime.strptime(r["submitted_at"][:10], "%Y-%m-%d").date()
                    except ValueError:
                        pass
                entries.append(e)
            written = tracker_write.append_applications(tracker, entries)   # reads back; refreshes the mail_sync snapshot
            for r, rn in zip(todo, written):
                res["tracker_rows_by_key"][r.get("job_key", "")] = rn
        for a, pw in acc_todo:
            rn = accounts.append_account(acct_xlsx, a["company"], a["email"], pw)   # reads back (password match only)
            res["account_rows"].append({"company": a["company"], "row": rn})
        from .mail_sync.snapshot import snapshot_path_for_xlsx
        snap = snapshot_path_for_xlsx(tracker)
        res["snapshot"] = str(snap) if snap and snap.exists() else ""
    finally:
        if secrets_json and Path(secrets_json).exists():
            Path(secrets_json).unlink()
    (stage / "excel_result.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    return res


def make_secrets(stage: Path, out: Path) -> int:
    accts = json.loads((Path(stage) / "account_rows.json").read_text(encoding="utf-8"))
    sec = {}
    for a in accts:
        f = a.get("password_file") or ""
        if a.get("password_source") != "shared" and f and Path(f).exists():
            sec[a["job_key"]] = Path(f).read_text(encoding="utf-8").strip()
    out = Path(out)
    out.write_text(json.dumps(sec), encoding="utf-8")
    os.chmod(out, 0o600)
    print(f"wrote {len(sec)} non-shared account passwords to {out} (values not shown)")
    return 0


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv and argv[0] == "make-secrets":
        return make_secrets(Path(argv[1]), Path(argv[2]))
    from .config import data_root
    ap = argparse.ArgumentParser(prog="python -m apply.p4_excel")
    ap.add_argument("stage")
    ap.add_argument("--project", default=str(data_root()))
    ap.add_argument("--secrets-json", default="")
    ap.add_argument("--dry-check", action="store_true", help="dedupe only; write nothing")
    a = ap.parse_args(argv)
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:  # noqa: BLE001
        pass
    res = write_stage(Path(a.stage), Path(a.project), a.secrets_json, a.dry_check)
    print(json.dumps(res, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
