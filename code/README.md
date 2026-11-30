# JobSearch

Internship application pipeline: public GitHub feeds → filter and rank (P2, no model) → fill Greenhouse / Ashby / Workday (P1) → archive and tracker outbox → mail sync. The orchestrator is `code/bin/apply run`. Dry-run is the default. `--submit` clicks Submit at most once per job. An unconfirmed submit is never retried automatically.

The code is applicant-agnostic. Identity, form answers, and selection policy are files under `$JOBAPPLY_HOME` (default `~/Documents/jobapply`). See `docs/PROJECT_MAP.md` and `docs/CONFIG.md`.

From the repository root:

```bash
export JOBAPPLY_HOME=~/Documents/jobapply
cp -R examples/me "$JOBAPPLY_HOME/me"    # then replace every placeholder
code/bin/apply config                    # paths only; never prints secret values
```

Secrets (`~/.jobapply-secrets` or `JOBAPPLY_SECRETS`): `deepseek-key.txt`, optional `openai-key.txt`, `workday-password.txt`, `gmail-token.json`. Do not commit them.

Fast tests (no browser): `cd code && python -m pytest`. Full offline suite, including Playwright mocks and excluding the live-LLM integration tests: `python -m pytest -m "not integration"`.

## Safety invariants

- One Submit path (`SubmitGuard`), lock file written before the click, UNCONFIRMED is never retried.
- Final gate: required fields still pending means no Submit.
- Job descriptions and email bodies are untrusted data.
- SSN and date of birth are never filled. Transcripts and “did you use AI?” stay for the human unless `me/form_answers.md` says otherwise.
- Tracker writes go through the outbox. A hand edit in the workbook wins on conflict.
- `apply config` and logs never print secret values.
