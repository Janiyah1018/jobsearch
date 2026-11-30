# JobSearch · agent entry

The pipeline is not tied to one assistant. Rules, status, and paths live in this repo and in `$JOBAPPLY_HOME`. A bot skill may point here; it must not keep a second copy of answers.

English map: `code/docs/PROJECT_MAP.md`. Every config key: `code/docs/CONFIG.md`.

Read in this order:

1. This file (layout, which document is the source of truth).
2. `code/HANDOFF.md` (current state). Update it before you stop.
3. Applicant files under `$JOBAPPLY_HOME/me/` when filling forms or changing filters. Generic writing craft stays in `rules/`.
4. Stuck jobs: `code/docs/RUNBOOK_STUCK_JOB.md`.

## Document map

| Topic | Source | Who reads it |
|---|---|---|
| Setup for a new applicant | `code/docs/PROJECT_MAP.md` | new agent |
| Layout and this map | `code/AGENTS.md` | every agent |
| Current state | `code/HANDOFF.md` | every agent; update when you finish |
| Config keys and intake ids | `code/docs/CONFIG.md` | every agent changing `me/` |
| Identity, education, work auth, experience | `$JOBAPPLY_HOME/me/profile.md` | P1, P2, the system prompt |
| Standing form answers | `$JOBAPPLY_HOME/me/form_answers.md` | P1 enforcers and the system prompt |
| Selection policy | `$JOBAPPLY_HOME/me/filters.toml` | scraper, P2, P4 |
| Resume manifest | `$JOBAPPLY_HOME/me/templates.toml` | P2, P4, P1 |
| Feeds | `$JOBAPPLY_HOME/me/sources.toml` | scraper |
| Mailboxes | `$JOBAPPLY_HOME/me/mail.toml` | mail sync |
| Tracker filenames and columns | `$JOBAPPLY_HOME/me/tracker.toml` | tracker |
| Generic writing craft | `rules/RESUME.md`, `rules/WRITING.md` | when editing a resume or a letter |
| Process and safety | `rules/WORKFLOW.md` | P4, mail sync |
| Machine paths, model, secrets location | `code/config/settings.toml` < `local.toml` < env, via `apply.config` | all code |
| Designs | `code/docs/P2_DESIGN.md`, `P4_ORCHESTRATOR.md`, `MAIL_SYNC.md` | when changing code |
| History | `code/docs/history/`, `TRIAL_LOG.md`, `KNOWN_ISSUES.md` | background only; marked as history |

When two files disagree, `me/` wins for the person and `rules/WORKFLOW.md` wins for submit safety. Do not copy answers into a bot memory file.

## Layout

Paths below are under `$JOBAPPLY_HOME` unless noted. The git tree is the `code/` directory (and `rules/`, `examples/`).

| Path | Contents | In git |
|---|---|---|
| `me/` | The applicant's files. See CONFIG.md | example only (`examples/me/`, placeholder) |
| `tracking/applications.xlsx`, `tracking/accounts.xlsx` | Workbooks. The machine with `live_excel_write` is the source of truth | no |
| `applications/<year>/<date>_<company>_<id>/` | Submitted packet: resume, screenshot, `jd.txt`, `meta.json` | no |
| `resumes/` | `templates/<family>/`, `tailored/<family>/<company>/` | no |
| `inbox_from_bot/` | Daily bundle from the bot for the Mac to ingest | no |
| `state/` | `attempts.jsonl`, outbox `changes/`, `history/`, `runs/`, `scraper/` | no |
| `rules/` | Generic process and writing rules | yes |
| `code/` | CLI `bin/apply`, `src/apply/`, `scraper/`, `tests/`, `docs/` | yes |
| `~/.jobapply-secrets/` | Keys and the ATS password. `JOBAPPLY_SECRETS` overrides | no |

## Commands

From the repo root: `code/bin/apply <command>` (`help` lists them).

- `code/bin/apply config` prints resolved paths, never secret values.
- `code/bin/apply run --dry-run --n 3` plans a batch. No browser, no model.
- `code/bin/apply mail-sync --since-state` classifies mail into the outbox. It does not send mail.
- `code/bin/apply tracker apply-outbox` on the Excel machine ingests `inbox_from_bot/` and writes the workbook.

Fast tests skip Playwright (`pytest` in `code/`). Full offline suite: `pytest -m "not integration"`.

## Models and secrets

Default answer model is DeepSeek `deepseek-flash` (`[llm]` in settings). `APPLY_LLM_BACKEND=openai` switches to OpenAI. Keys are env vars or files in the secrets dir. They must not appear in chat, logs, or the repo.
