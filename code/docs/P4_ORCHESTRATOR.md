<!-- HISTORY: previous-operator record, not live configuration. -->
# P4 orchestrator (`apply.orchestrate`)

For any coding agent (Grok Bot, Claude Code, Codex) and for the dashboard Claude will build on top. Read `code/AGENTS.md`,
`rules/FORM_ANSWERS.md`, `rules/WORKFLOW.md` and `code/docs/RUNBOOK_STUCK_JOB.md` first. Paths: data paths are relative to the
project root (`~/Documents/JobSearch`), code paths are under `code/`. Every rule there still holds. Times are ET.

## 1. Design (brief)

One CLI command chains the steps that trials 3/4 ran by hand (old box dirs `e2e-2026-11-15`, `-16`):

| # | Phase | What | Reuses |
|---|---|---|---|
| 1 | `scrape` | Ryan's scraper (`<scraper_root>/src/workflow.py` `fetch_source/parse_feed`, `config/sources.json`); Lever dropped; keep rows ≤ `--max-age-days` (7). `--feeds` reuses a file. | trial `scraper/discover_fresh.py` |
| 2 | `p2` | `apply.p2.run` in-process: prefilter, JD fetch (shared cache `.data/runs/p4/jd_cache`), eligibility, fit, rank, 2-per-company. **Zero LLM** (the API keys are removed from the environment for this phase). | `run_p2.sh` |
| 3 | `select` | Walk P2's ranked list until `--n` are picked. Skip (with a reason): platform not in `--platforms`; duplicate (ledger, below); same company+title already picked; company already at 2 applications in 90 days (tracker + snapshot + this run); blocking review flags `visa / season / seniority / PM / location` (regexes from `make_list.py`; `--allow-flags` relaxes; `onsite` and `p2:` flags are informational); missing resume template. | `make_list.py` review |
| 4 | `p1` | Per job, sequentially, a **subprocess** `python -m apply.job_runner` (DeepSeek `deepseek-flash`, `stuck_fallback` built in, `SubmitGuard` the only Submit path, refuses on `submit.attempted` or a tracker duplicate). `--submit` adds `--submit`; `--fill-only` stops before Submit; dry run skips this phase. Workday jobs are skipped during Sat 02:00–05:00 ET maintenance. Timeout 40 min/job. | `run_job.py`, `run_batch.sh` |
| 5 | archive | Submitted jobs: resume copy + confirmation screenshot (or `run/receipt-email.txt`) into `pc_stage/archive/applications/<YYYY>/<date>_<Company>_<id>/` with `jd.txt` (from `.data/runs/p4/jd_cache`, else fetched) and `meta.json`; outbox changes (`.data/state/changes/`): `ROW` (new tracker row with relative N/P links), `I` (jd link), `ACCOUNT` (new ATS account, no password value). Phase `excel` only queues them; the Mac applies them with `code/bin/apply tracker apply-outbox` after the staged folders are copied to `applications/`. | `collect_batch.py` |
| 6 | `excel` | Submit mode only. **Never writes the Excel.** Queues `ROW` / `ACCOUNT` changes in the outbox (`.data/state/changes/`) and stages application folders in `pc_stage/archive/applications/`. Where config `tracking.live_excel_write = true` (Ryan's Mac) and not `--stage-only`, the staged folders are also copied into `applications/`. The Excel itself is written only by `code/bin/apply tracker apply-outbox` on the Mac (snapshot to `.data/state/history/`, refuses on a `~$` lock, reads back). `run.json` `excel.status = "queued"` with a `next_step`. | `tracker.outbox`, `p4_excel.copy_archive` |
| 7 | summary | `run.json`, `jobs.json`, `summary.md`, one line appended to `.data/runs/p4/index.jsonl`. | `metrics_summary` |

**Never apply twice — the ledger** (`orchestrate.Ledger`): tracker xlsx (`--tracker`, config `paths.tracker` =
`tracking/tech投递2027.xlsx` when present) + the mail_sync snapshot `.data/runs/mail_sync/tracker_rows.json`, matched by url key /
job id / company+title; plus **`.data/state/attempts.jsonl`** (`--attempts`, config `paths.attempts`; every `exclude_list` /
`submit_attempted` record; a submit run appends one `submit_attempted` line per job that clicked Submit or ended
submitted/unconfirmed — UNCONFIRMED stays blocked forever); plus every earlier `job.json` under `.data/runs/p4/` that was a submit
run or has `run/submit.attempted`, and `exclude_urls.txt` / `job.json` under any `paths.legacy_ledger_roots` (empty by default;
the old box trial dirs were backfilled into attempts.jsonl on 2026-11-27). Fill/plan runs do not block a later submit. A job that ended pending/failed in a submit
run is blocked from future automatic runs too; after Ryan answers, rerun it by hand per the runbook (§5 there).

One run at a time: `.data/runs/p4/.lock` (one browser session). A stale lock from a killed run must be deleted by hand.

## 2. CLI

```bash
code/bin/apply run [options]          # = cd code && PYTHONPATH=src .venv/bin/python -m apply run  (= -m apply.orchestrate run; run from code/)
```

| Option | Default | Meaning |
|---|---|---|
| `--dry-run` / `--fill-only` / `--submit` | dry run | plan only (no browser, 0 LLM) / fill every page, no Submit (real sites: may create ATS accounts and drafts) / real submission |
| `--n` | 10 | jobs to select |
| `--platforms` | all (`greenhouse,ashby,workday`) | e.g. `workday` |
| `--max-age-days` | 7 | feed freshness window |
| `--p2-top` / `--max-fetch` | 40 / 450 | P2 ranked list size / JD fetch cap |
| `--feeds` | – | reuse a `feed_jobs.json` instead of scraping |
| `--allow-flags` | – | review-flag kinds not to skip on (e.g. `season`) |
| `--run-root` | config `paths.p4_runs` = `.data/runs/p4` (`APPLY_P4_RUN_ROOT`) | where run dirs and `index.jsonl` live |
| `--scraper-root` | config `paths.scraper_root` = `code/scraper/`; its cache in `paths.scraper_state` = `.data/scraper/` (`APPLY_SCRAPER_ROOT`) | |
| `--templates-dir` | – (legacy) | only for an old hand-made `templates.json` of texts; by default templates come from `code/config/templates.json` (PDFs in `resumes/templates/<key>/`) and P2's text is extracted from the PDFs into `.data/runs/cache/template_text/` |
| `--all-info` | config `paths.all_info` = `profile/all_info.txt` (`APPLY_ALL_INFO`) | |
| `--attempts` | config `paths.attempts` = `.data/state/attempts.jsonl` | dedupe ledger, read + append |
| `--tracker` / `--snapshot` | config `paths.tracker` / `paths.tracker_snapshot` | read only |
| `--ledger-root` (repeatable) | config `paths.legacy_ledger_roots` (empty) | extra old run dirs to scan |
| `--headless`, `--job-timeout`, `--ignore-maintenance`, `--stage-only` | | `--stage-only`: never copy staged folders into `applications/`, even on the Mac |

Other commands: `code/bin/apply runs` (prints `index.jsonl`); `code/bin/apply excel-done <run_id>
--tracker-rows 123-127 [--account-rows 42-43] [--snapshot-refreshed]` (legacy: records a staged write finished by the old PC flow).

Exit codes: 0 ok, 1 error (run.json `status=error`, `error`), 2 refused (lock held). Stdout ends with
`DONE <run_id> {...}` and the summary.md path. Env: `DEEPSEEK_API_KEY` (P1 only), `DISPLAY` (default `:2`), Workday
password via `WORKDAY_PASSWORD` / `APPLY_WORKDAY_PASSWORD_FILE` (read by job_runner; never printed).

A scheduled routine should call `--submit --n <N>` and then read `run.json` (`pending_for_ryan`, `counts`, `excel`).

## 3. Output layout (stable)

```
.data/runs/p4/
  index.jsonl                      append-only; one line per finished run (+ "event":"excel_written" lines)
  jd_cache/                        shared JD cache (P2)
  <run_id>/                        run_id = YYYYMMDD-HHMMSS-<mode>, ET, mode = plan|fill|submit
    run.json  jobs.json  summary.md
    feed_jobs.json  candidates.json  candidates.csv  p2.log
    jobs/<job_key>/                job_key = NN-company-slug (NN = seq); job_runner's job dir
      stdout.log  job.json  result.json  account.json  run/metrics.json  run/*.png  run/submit.attempted
    pc_stage/                      submit mode, when something must go into Excel
      tracker_rows.json  account_rows.json  archive/applications/...  excel_result.json (after the write)
```

`run.json` and `jobs.json` are rewritten atomically after every phase and every job, so a dashboard can poll a live
run (`run.status == "running"`; a job being processed has `status == "running"`).

### run.json (schema_version 1)

| Key | Type | Notes |
|---|---|---|
| `schema_version`, `run_id`, `mode` | int, str, `plan`/`fill`/`submit` | |
| `status` | `running`/`ok`/`error` | `error` → `error` string |
| `started_at`, `ended_at`, `duration_s` | ISO-8601 with ET offset, float | |
| `host`, `git_head`, `run_dir` | str | |
| `config` | object | every resolved option (n, platforms, max_age_days, p2_top, max_fetch, per_company, feeds, scraper_root, tracker, tracker_snapshot, templates_dir, all_info, ledger_roots, allow_flags, llm_backend, llm_model, headless, job_timeout_s) |
| `phases.<scrape|p2|select|p1|excel>` | object | `status` (`ok`/`error`/`skipped`/`running`), `started_at`, `duration_s`, phase details: scrape `rows`, `in_window`, `sources[]{source,parsed,error}`; p2 `stats` (P2 counters), `ranked`, `llm_calls` (=0); select `looked_at`, `selected`, `ledger{tracker_rows,attempted_urls}`; p1 `jobs`; excel `excel_status` |
| `counts` | object | `looked_at`, `selected`, `submitted`, `by_status{<enum>: n}`, `stuck_fallback_uses`, `stuck_fallback_advanced` |
| `cost` | object | `llm_requests`, `est_cost_usd`, `input_tokens`, `cached_input_tokens`, `output_tokens` (P1, final attempt per job) |
| `pending_for_ryan[]` | list | one entry per item: `kind` (`captcha`/`login`/`question`/`unconfirmed`/`failed`), `question`, `reason`, `page`, `required`, `screenshot`, `job_key`, `company`, `title`, `url` |
| `excel` | object | `status`: `skipped` (plan/fill), `nothing_to_write`, `staged` (`stage_dir`, `tracker_rows`, `account_rows`, `next_step`), `written` (`tracker_rows_by_key` or `tracker_rows_written`, `account_rows`, …) |
| `snapshot` | object | mail_sync snapshot: `unchanged` / `refreshed` / `pending_pc_write`, `path` |
| `outputs` | object | absolute paths of run.json, jobs.json, summary.md, index |

### jobs.json

`{"schema_version": 1, "run_id": "...", "jobs": [ ... ]}` — every candidate the selection looked at, in P2 rank order
(selected ones have `seq`).

| Key | Notes |
|---|---|
| `job_key`, `seq`, `rank`, `selected` | `seq` only on selected jobs; unselected keys look like `x07-company` |
| `company`, `title`, `url`, `platform` (`workday`/`greenhouse`/`ashby`), `location`, `pay`, `posted` | |
| `rank_score`, `fit_score`, `template`, `grad_year_on_resume`, `resume_pdf`, `role_category`, `review_flags[]` | |
| `status` | enum below |
| `reason` | why skipped / failed / pending (one line) |
| `runner_status` | raw job_runner status (`SUBMITTED`, `PENDING`, `CAPTCHA`, `UNCONFIRMED`, `FAILED`, `BLOCKED`, `READY_TO_SUBMIT`, …) |
| `pending[]` | same shape as `run.pending_for_ryan` (without the job fields) |
| `stuck_fallback` | `{uses, advanced}` |
| `llm` | `{requests, est_cost_usd, input_tokens, cached_input_tokens, output_tokens, model, attempts}` |
| `timings` | `{started_at, ended_at, duration_s}` |
| `submit_clicked_at`, `confirmation_text` | |
| `accounts_created[]` | `{company, email, password_source, password_file}` — a password **value** is never stored |
| `artifacts` | `job_dir`, `result_json`, `metrics_json`, `log`, `screenshots[]`, `confirmation`, `submit_lock`, `resume_archive`, `confirmation_archive`, `tracker_row` (row number once written) |
| `tracker_row` | (submitted only) the staged tracker entry: `company, url, role, status, note, resume_rel, shot_rel, submitted_at, job_key` |

**Status enum**

| status | meaning |
|---|---|
| `submitted_autonomous` | SUBMITTED, stuck_fallback not used |
| `submitted_after_fallback` | SUBMITTED, stuck_fallback used at least once |
| `pending_ryan` | PENDING (Ryan-only / unknown required question), CAPTCHA, LOGIN_REQUIRED — see `pending[]` |
| `unconfirmed` | Submit clicked once, no confirmation page or receipt email. Never retried; Ryan checks |
| `failed` | FAILED / BLOCKED / timeout / no result |
| `skipped` | not opened (dedupe, cap, flag, platform, maintenance, job_runner refusal) — see `reason` |
| `planned` | dry run: selected, nothing opened |
| `ready` | `--fill-only`: every page filled, Submit not clicked |

### index.jsonl

One JSON object per line: `{schema_version, run_id, mode, status, started_at, ended_at, duration_s, run_dir, counts,
cost_usd, pending_for_ryan (count), excel (status)}`; later `{"event": "excel_written", run_id, at, tracker_rows, account_rows}`.
Never rewritten; the latest state of a run is its `run.json`.

## 4. Secrets

Nothing written by P4 contains the Workday password, a generated account password, `DEEPSEEK_API_KEY`, or the PW column.
`account_rows.json` only says where a password lives (`shared` or a 0600 file under `~/.secrets/apply-v2/pending_accounts`).

## 5. Finishing the Excel write (Mac)

P4 only queues. To land a submit run in Ryan's Excel:

1. If P4 ran somewhere other than the Mac (e.g. a cloud VM): copy `<run>/pc_stage/archive/applications/*` into the Mac's
   `applications/` and bring the outbox files from that machine's `.data/state/changes/` into the Mac's `.data/state/changes/`
   (append-only; ids dedupe). Only screenshots / application folders go back to the Mac, never secrets.
2. Mac, Excel closed: `code/bin/apply tracker apply-outbox --dry-run`, then `code/bin/apply tracker apply-outbox`. It snapshots the
   workbook into `.data/state/history/` (keeps 30), appends `ROW`s, writes cells, reads back, marks the changes applied and
   pulls the mirror. A cell Ryan edited by hand wins (reported, not overwritten).
3. Non-shared ATS passwords stay in a 0600 file under the secrets dir; the outbox `ACCOUNT` row never carries a password.

The old Windows flow (`apply.p4_excel` run on `E:\自动投递工作流v2` + `excel-done`) is retired; `p4_excel` stays only for
`copy_archive` and old staged runs.

## 6. For the dashboard

Read `.data/runs/p4/index.jsonl` for the run list, then `<run_dir>/run.json` + `jobs.json`. Pending items for Ryan:
`run.pending_for_ryan`. Screenshots and logs are absolute paths on the machine that ran P4. Do not write into run dirs
except through `excel-done`. Do not trigger `--submit` from the UI without Ryan's explicit click.
