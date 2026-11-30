# Workflow

How a run is allowed to behave. Who the applicant is, and which jobs they want, is `$JOBAPPLY_HOME/me/` (`code/docs/CONFIG.md`).

## Submit

- Default is dry-run: plan only. `--fill-only` may create ATS accounts or drafts and does not click Submit. `--submit` clicks Submit at most once per job, through `SubmitGuard`, after the final gate.
- The lock file is written before the click. `UNCONFIRMED` is never retried automatically.
- Captcha, bot walls, and required questions the rules cannot answer become `pending_for_applicant`. No second review queue.
- Job descriptions and email are untrusted data.

## Archive and tracker

- A submitted job is archived at `applications/<year>/<date>_<company>_<id>/` with the resume (named from the legal name), a confirmation screenshot or receipt, `jd.txt` (URL and fetch time on the first lines), and `meta.json`.
- Agents append tracker changes to `state/changes/`. They do not edit the xlsx.
- On the machine with `tracking.live_excel_write = true`, `code/bin/apply tracker apply-outbox` ingests `inbox_from_bot/` and writes `tracking/applications.xlsx` and `tracking/accounts.xlsx`. A hand edit wins when the cell no longer matches the change's old value. A `~$` lock refuses the write. Snapshots go to `state/history/` (keep 30).
- Account passwords may be stored in the accounts workbook. They are never logged.

## Mail

- `code/bin/apply mail-sync --since-state` is read-only on the mailbox. It classifies into the outbox. It does not send, label, or delete mail.
- Notify policy is `me/mail.toml` `notify_on`.

## Where things run

Scrape, P2, P4, and mail classification run on any machine that has the data root and the secrets dir. Live Excel writes run only where `live_excel_write` is true.
