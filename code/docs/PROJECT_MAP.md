# Project map

This repo is an internship-application engine. The applicant is not compiled into the source. Facts and policy are `$JOBAPPLY_HOME/me/`. Key-by-key reference: `CONFIG.md`.

## Pipeline

```
scrape (GitHub feeds in me/sources.toml)
  → P2: title prefilter, JD fetch, eligibility, template, fit, rank   # no LLM
  → P4 select (dedupe, platform, review flags, company cap, take N)
  → P1 per job (Playwright; rules first, model for the rest; final gate)
  → archive + outbox
  → Mac: tracker apply-outbox ingests inbox_from_bot/ and writes Excel
  → mail_sync (separate command) updates status
```

P3 (per-JD resume tailoring) is not built. `--dry-run` is the default. `--fill-only` can create ATS accounts. `--submit` clicks once.

The stage order above is still fixed. Changing it (a review queue, Handshake, no auto-submit) is an orchestrator change, described in `HANDOFF.md`. The fillers, the submit gate, and the outbox should stay.

## Set up a new applicant

1. `export JOBAPPLY_HOME=~/Documents/jobapply` (and the same variable on the Linux box).
2. Copy `examples/me/` to `$JOBAPPLY_HOME/me/` and replace every value. The copy will not run until `placeholder = true` is removed and `REPLACE_ME` fields are real.
3. Put resume PDFs at the paths in `me/templates.toml`.
4. Create empty `tracking/applications.xlsx` and `tracking/accounts.xlsx` when you are ready to record applications. Column letters are in `me/tracker.toml`.
5. Secrets in `~/.jobapply-secrets` (or `JOBAPPLY_SECRETS`): DeepSeek key, optional OpenAI key, shared ATS password, read-only Gmail token. Never commit them.
6. On the Mac that owns the workbook, `code/config/local.toml` sets `tracking.live_excel_write = true`. Everywhere else it stays false.
7. `code/bin/apply config` prints paths and whether secret files exist. It does not print secret values.

`code/bin/apply run --dry-run` plans. It does not open an employer site.

## What is generic

Form reading and filling, Greenhouse / Ashby / Workday mechanics, the submit guard, JD fetch for public ATS APIs, the outbox and conflict rule, mail classification mechanics, and the config resolver (`settings.toml` < `local.toml` < env).

## What moved out of the source

Names, email, phone, school, major, graduation, visa answers, employers, cities, mailboxes, title filters, company caps, template paths, tracker filenames, and the system prompt. They are the `me/` files in `CONFIG.md`.

Historical write-ups of an earlier operator are under `code/docs/history/`, `TRIAL_LOG.md`, and `KNOWN_ISSUES.md`, and are marked as history. They are not configuration.

## Tests

`cd code && python -m pytest` is the fast offline set (no Playwright). `python -m pytest -m "not integration"` is the full offline set, including browser mocks, and does not call a live model or a real ATS. Integration tests that would call a live model stay skipped unless `RUN_INTEGRATION=1`, which you should not set here.

The tests load `code/tests/fixtures/home/`, a fake applicant. Do not point them at a real `me/`.
