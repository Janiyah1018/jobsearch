"""Standard single-job P1 runner (any ATS), the one RUNBOOK_STUCK_JOB.md tells every agent to use.

    python -m apply.job_runner --url URL --resume PDF --role-category SWE|AI|DATA --job-dir DIR \
        [--company C --title T --tracker tech投递2027.xlsx] [--submit]

* Dry run by default (submit=False: fills every step, stops at Review / the last page, never clicks Submit).
  --submit is only for a job Ryan approved for this run.
* Refuses (exit 2) when <job-dir>/run/submit.attempted exists (Submit was clicked before: never again, even if the
  result was UNCONFIRMED), or when --tracker already lists the same posting (url key / job id / company+title).
* Workday shared password: env WORKDAY_PASSWORD, else read from APPLY_WORKDAY_PASSWORD_FILE
  (default /home/box/.secrets/apply-v2/workday-password.txt). The value is never printed or logged.
* Writes <job-dir>/run/metrics.json (runner), <job-dir>/result.json, <job-dir>/job.json, and <job-dir>/account.json
  when a new ATS account is created (password value is never written there).
"""
from __future__ import annotations

import argparse
import json
import logging
import os
import sys
import time
from pathlib import Path

from .submit_guard import LOCK_NAME

DEFAULT_PASSWORD_FILE = "/home/box/.secrets/apply-v2/workday-password.txt"
REFUSED = 2


def refuse_reason(job_dir: Path, url: str, company: str = "", title: str = "", tracker: str = "") -> str:
    """Why this job must not be run again ('' when it may run)."""
    if (Path(job_dir) / "run" / LOCK_NAME).exists():
        return f"{LOCK_NAME} exists in {job_dir}/run: Submit was clicked before for this job; never run it again"
    if tracker and Path(tracker).exists():
        from .p2.tracker_read import find_dup
        hits = find_dup(tracker, company, title, url)
        if hits:
            rn, why, c, t = hits[0]
            return f"already in the tracker (row {rn}, {why}: {c} / {t}); never apply twice"
    return ""


def load_shared_password() -> bool:
    """Put the shared ATS password into WORKDAY_PASSWORD (from the secrets file) without printing it."""
    if os.environ.get("WORKDAY_PASSWORD"):
        return True
    p = Path(os.environ.get("APPLY_WORKDAY_PASSWORD_FILE", DEFAULT_PASSWORD_FILE))
    if p.exists():
        os.environ["WORKDAY_PASSWORD"] = p.read_text(encoding="utf-8").strip()
        return True
    return False


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Run one job application (dry run unless --submit).")
    ap.add_argument("--url", required=True)
    ap.add_argument("--resume", required=True)
    ap.add_argument("--role-category", required=True, choices=["SWE", "AI", "DATA", "swe", "ai", "data"])
    ap.add_argument("--job-dir", required=True, help="per-job folder; run/ inside holds metrics, screenshots, the Submit lock")
    ap.add_argument("--company", default="")
    ap.add_argument("--title", default="")
    ap.add_argument("--tracker", default=os.environ.get("APPLY_TRACKER", ""), help="tracker xlsx to check for duplicates (read only)")
    ap.add_argument("--submit", action="store_true", help="click Submit once after the final gate (Ryan-approved jobs only)")
    ap.add_argument("--grad-year-on-resume", type=int, choices=[2028, 2029])
    ap.add_argument("--all-info", default=os.environ.get("APPLY_ALL_INFO") or None,
                    help="default: $APPLY_ALL_INFO, else <project>/reference doc/all info.txt (box: /workspace/apply-demo/all_info.txt)")
    ap.add_argument("--form-answers", default=str(Path(__file__).resolve().parents[2] / "memory" / "FORM_ANSWERS.md"))
    ap.add_argument("--headless", action="store_true")
    a = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    job_dir = Path(a.job_dir)
    why = refuse_reason(job_dir, a.url, a.company, a.title, a.tracker)
    if why:
        print("REFUSE:", why, flush=True)
        return REFUSED
    run_dir = job_dir / "run"
    run_dir.mkdir(parents=True, exist_ok=True)
    have_pw = load_shared_password()

    from . import accounts
    from .answer_planner import AnswerPlanner
    from .browser import first_page, open_context
    from .email_codes import wait_for_code, wait_for_link
    from .runner import build_context, run_application

    ctx = build_context(a.resume, a.role_category.upper(), all_info=a.all_info, form_answers=a.form_answers,
                        grad_year_on_resume=a.grad_year_on_resume)
    planner = AnswerPlanner(ctx)
    # Workday: when the page shows no confirmation after the one Submit, the employer's receipt email for this exact
    # job title still counts as confirmation (read-only Gmail; never a second click)
    from .email_codes import wait_for_receipt
    ctx.check_application_receipt = lambda since, host: wait_for_receipt(since, host, a.title)
    meta = {"company": a.company, "title": a.title, "url": a.url, "resume": a.resume, "submit": a.submit,
            "started": time.strftime("%Y-%m-%d %H:%M:%S %z")}
    (job_dir / "job.json").write_text(json.dumps(meta, indent=1, ensure_ascii=False), encoding="utf-8")
    accts: list[dict] = []

    def record_account(creds):
        rec = {"company": f"{a.company or a.url} (ATS)", "email": creds.email, "source": creds.source,
               "created_at": time.strftime("%Y-%m-%d %H:%M:%S %z")}
        if creds.source != "shared":  # site-suggested / generated password: only in a 0600 file next to the secrets
            d = Path(os.environ.get("APPLY_WORKDAY_PASSWORD_FILE", DEFAULT_PASSWORD_FILE)).parent / "pending_accounts"
            d.mkdir(mode=0o700, parents=True, exist_ok=True)
            p = d / f"{job_dir.name}.txt"
            p.write_text(creds.password, encoding="utf-8")
            os.chmod(p, 0o600)
            rec["password_file"] = str(p)
        else:
            rec["password_file"] = "shared password file"
        accts.append(rec)
        (job_dir / "account.json").write_text(json.dumps(accts, indent=1), encoding="utf-8")
        print("ACCOUNT CREATED", rec["company"], rec["source"], flush=True)

    from playwright.sync_api import sync_playwright
    with sync_playwright() as p, open_context(p, headed=not a.headless, persistent=True) as context:
        page = first_page(context)
        res = run_application(page, a.url, ctx, planner, submit=a.submit, run_dir=run_dir,
                              get_verification_code=lambda since, length: wait_for_code(since, length),
                              captcha_wait_s=0, credentials=accounts.shared_credentials() if have_pw else None,
                              on_account_created=record_account,
                              get_verification_link=lambda since, host: wait_for_link(since, host))
    out = dict(res.__dict__)
    out["job"] = meta
    (job_dir / "result.json").write_text(json.dumps(out, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    print("DONE", res.status, res.ryan_status, "|", (res.reason or "")[:300], "|", res.confirmation_text, flush=True)
    return 0 if res.status in ("SUBMITTED", "READY_TO_SUBMIT", "PENDING") else 1


if __name__ == "__main__":
    sys.exit(main())
