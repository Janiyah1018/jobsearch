# HANDOFF

Read `AGENTS.md`, then this file. Update “current state” before you stop. Times are America/New_York.

## Current state (2026-11-30)

The pipeline is applicant-agnostic. Personal facts, standing answers, and selection policy load from `$JOBAPPLY_HOME/me/` (`code/docs/CONFIG.md`). Missing or placeholder config raises `ConfigError` with the key and the intake question. The example tree is `examples/me/` (`placeholder = true`). Tests use `code/tests/fixtures/home/` (a fake applicant).

Program state moved from `.data/` to `$JOBAPPLY_HOME/state/`. Secrets default to `~/.jobapply-secrets`. Live Excel writes stay a per-machine flag (`tracking.live_excel_write`). `tracker apply-outbox` ingests `inbox_from_bot/` before it writes.

The LLM system prompt is generated from `profile.md` and `form_answers.md`. Title include/exclude is one pair in `filters.toml`, shared by the scraper and P2. Eligibility actions (ineligible / flag / pending / ignore) are in that same file.

No live ATS, live model, or mailbox was used for this refactor.

## Still rigid (intake section I, not built)

Stage order is still scrape → P2 (no model) → P4 select → P1 fill → archive + outbox → Mac Excel, with mail sync as a separate command. There is no review queue; humans only see `pending_for_applicant`. P3 tailoring is a flag, not an implementation. Workday maintenance window (Saturday 02:00–05:00 ET) is still hardcoded. The legacy scraper `assess()` path is unused by P4 and still knows about deleted rule files; do not revive it.

## TODO

- The applicant fills `me/` from the intake questionnaire. Until then the pipeline refuses to start.
- A daily trigger for mail sync is still not installed. The command is `code/bin/apply mail-sync --since-state`.
- Run-artifact retention (screenshots, `jd_cache`, processed mail ids) is still not implemented.
- `rules/FORM_ANSWERS.md` in git is only a pointer. Do not put a real person's answers back into the repo.
