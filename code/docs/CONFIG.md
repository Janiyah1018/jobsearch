# Applicant config reference

Everything that is specific to one person lives under `$JOBAPPLY_HOME` (default `~/Documents/jobapply` on a Mac; set the same variable on the Linux box). The git checkout can sit at `$JOBAPPLY_HOME/jobsearch` or anywhere else. Secrets stay outside that tree because the Documents folder may be synced.

```
$JOBAPPLY_HOME/
  jobsearch/                 # this repo (code + generic rules only)
  me/                        # the only files the applicant edits
    profile.md
    form_answers.md
    filters.toml
    sources.toml
    templates.toml
    mail.toml
    tracker.toml
  resumes/templates/<family>/
  resumes/tailored/<family>/<company>/
  cover_letters/
  tracking/applications.xlsx
  tracking/accounts.xlsx
  applications/<year>/<date>_<company>_<id>/
  inbox_from_bot/            # bot bundles for the Mac to ingest
  logs/
  state/                     # program state (was .data/)
    attempts.jsonl
    applications.jsonl
    mail_state.json
    changes/                 # tracker outbox
    history/                 # workbook snapshots
    runs/p4/
    runs/mail_sync/
    runs/cache/
    scraper/
~/.jobapply-secrets/         # API keys, Gmail token, ATS password (JOBAPPLY_SECRETS)
```

Copy `examples/me/` to `$JOBAPPLY_HOME/me/` and replace every value. The example is marked `placeholder = true` and will not run. A missing or placeholder key raises `ConfigError` naming the key and the intake question below. There is no fallback to a previous applicant.

Intake ids (A1, B3, …) are the questions in the one-shot questionnaire. Machine settings that are not a person (LLM backend, headless, live Excel) stay in `code/config/settings.toml` and `code/config/local.toml`.

## profile.md

TOML between `+++` lines, then a free-text narrative. The narrative is the fact sheet the model may quote. Do not put SSN or date of birth here.

| Key | Intake | Controls |
|---|---|---|
| `identity.legal_first` / `legal_middle` / `legal_last` / `legal_full_name` | A1 | Legal name fields and the archive PDF name |
| `identity.preferred_first` / `preferred_last` / `use_preferred_name` | A2 | Preferred-name fields and the checkbox |
| `contact.apply_email` | A3, J1 | Email used to create every ATS account |
| `contact.phone_display` | A4 | Phone typed into forms and named in the system prompt |
| `contact.city` / `region` / `country` / `city_typeahead` | A5 | Where the applicant lives (not a target office) |
| `contact.linkedin` / `github` / `pronouns` | A6, A7, A9 | Optional links and pronouns. Empty GitHub is skipped |
| `education.school` / `degree` / `in_progress` | B1, B2 | School combobox and degree |
| `education.major_exact` | B3 | Exact major |
| `education.major_fallbacks` | B3 | Order of acceptable dropdown substitutes |
| `education.major_fallback_patterns` | B3 | Regex per fallback; omit to match the label literally |
| `education.grad_year` / `grad_month` / `class_standing` | B6 | Default graduation and class standing |
| `education.extra_years[]` (`year`, `month`, `standing`) | B7 | Additional resume years (for example a sophomore PDF) |
| `education.entries` | B8 | How many education rows to open |
| `education.level` | G6 | Phrase used when a JD is graduate-only (`undergraduate`, …) |
| `work_auth.citizenship_countries` / `citizenship_answer` | C1 | Export-control citizenship |
| `work_auth.residency_countries` / `residency_answer` | C2 | Permanent-residency countries, if any |
| `work_auth.own_country_patterns` | C1, C2 | Regexes that mark “this list names me” |
| `work_auth.work_authorized` | C3 | Ordinary “authorized to work in the US?” |
| `work_auth.work_authorized_unrestricted` | C3 | Stricter “any employer / unlimited duration” wording |
| `work_auth.sponsorship` / `cpt_for_internship` / `cpt_already_approved` | C4 | Recorded for the prompt; sponsorship questions stay truthful |
| `work_auth.visa_status` | C5 | Current status (F-1, citizen, …) |
| `work_auth.stem_opt_extension` | C5 | 24-month STEM OPT question: `yes` / `no` / `skip` |
| `work_auth.embargoed_country` | C6 | Embargoed-country citizen/resident |
| `work_auth.us_citizen` | C7 | When a form asks citizenship directly |
| `work_auth.age_18_or_older` | C8 | Age question. Do not store a birth date |
| `work_auth.never_fill_ssn_dob` | C8 | Must stay true |
| `experience.current_company` / `current_title` | D1 | Current employer fields |
| `experience.forbidden_patterns` | D3 | Regex fragments that must never be typed as an employer |
| `experience.entries[]` | D2 | `company`, `short`, `title`, `location`, `start`, `end`, `current` |

## form_answers.md

Same `+++` TOML shape, plus prose the model sees. Enforcers read the TOML. The generated system prompt is built from this file and `profile.md` together.

| Key | Intake | Controls |
|---|---|---|
| `availability_sentence` / `earliest_start` / `internship_end` / `target_season` | E1 | Start date. The sentence must match `Summer YYYY availability: Month D, YYYY` |
| `salary_policy` / `default_hourly` / `hours_per_year` / `hours_per_month` | E2 | Pay. JD number wins; otherwise these hourly defaults by role category |
| `how_heard_prefer` / `how_heard_leaf` / `how_heard_never` | E3 | Regexes for “how did you hear”, best first, plus sites to never select |
| `sms_consent` | E4 | SMS / WhatsApp |
| `consider_other_roles` | E5 | “Consider me for other roles” |
| `location_multiselect` / `location_any_option` | E6 | `all` checks every listed city. `prefer_any` picks Either/Any when present |
| `relocate_scope` | E7 | `any_city`, `listed_cities`, `no`, or `pending` |
| `relocate_yes_cities` / `relocate_no_action` | E7 | Used when scope is `listed_cities` |
| `relocation_assistance` | E7 | Assistance / stipend questions (usually `pending`) |
| `postgrad_after_internship` | E8 | Plans to enroll in graduate school after this internship |
| `drivers_license` / `smoker` / `conflicts` | E9–E11 | Standing yes/no |
| `noncompete_bound` / `willing_to_sign_nda` | E12 | Already bound, versus willing to sign |
| `veteran` | E13 | `not_a_veteran` keeps the exact “I am not a veteran” option |
| `hispanic_latino` / `hispanic_allow_decline` | E14 | Hispanic or Latino question |
| `race` / `disability` / `gender` | E14–E16 | Voluntary self-id. Empty gender is left alone |
| `drug_test` | E17 | Willingness to take a drug test |
| `background_default` | E18 | Criminal / debarment questions. Negated wording stays pending |
| `wotc` | E19 | Tax-credit questionnaire. SSN and date of birth stay pending |
| `ai_disclosure` | E20 | “Did you use AI to fill this?” Keep `pending` unless you change the policy |
| `ai_notetaker` | E21 | `opt_in`, `opt_out`, or `pending`. Prompt and enforcer both read this |
| `ai_matching` | E21 | `allow` does not opt out of employer AI matching |
| `transcript` | E22 | `pending_if_required` never uploads a file |
| `cover_letter` | E23 | Same idea for cover letters. P3 tailoring is not built |
| `dropdown_no_match` / `worked_here_default` / `grad_year_missing` | E24–E26 | No truthful option, “worked here before”, missing grad year |
| `consent_checkboxes` | E27 | Required privacy / terms checkboxes |

## filters.toml

One policy object. The scraper title gate, the P2 prefilter, and the P2 title exclusion all call `apply.policy.title_keep`, so they cannot drift. Eligibility *actions* are `ineligible`, `flag`, `pending`, or `ignore`. The English detectors (what “US citizen required” looks like in a JD) live in `p2/eligibility.py`; what to do about a hit is this file.

| Key | Intake | Controls |
|---|---|---|
| `p2.title.include` / `exclude` | G2, G3 | Shared title regexes |
| `p2.eligibility.*` | G5 | Action per detector (`us_person`, `us_citizenship`, `security_clearance`, `green_card`, `graduate_only`, `f1_cpt_opt_excluded`, `no_sponsorship`, `export_hard`, `export_soft`, `non_us_location`, `closed`, `transcript_required`) |
| `p2.eligibility.eeo_boilerplate_ignored` | G5 | Keep true so “without regard to citizenship” is not a rejection |
| `p2.grad.accept_years` / `reject_years` | G6 | Which JD graduation windows are eligible |
| `p2.grad.base_score` / `boost_score` / `boost_years` / `boost_if_sophomore` | G6 | Rank component for grad year |
| `p2.season.target` | G4 | Label used when a posting names no term (`no Summer 2027 mention`) |
| `p2.season.non_summer` | G4 | `remote_or_cities`, `ineligible`, `flag`, or `allow` |
| `p2.season.non_summer_cities` | G4 | Cities that keep a non-summer role eligible |
| `p2.location.cities[]` | G7 | `name`, `weight`, `pattern`. Also the form’s single-choice city order |
| `p2.location.remote_weight` / `other_weight` | G7 | Remote and unlisted US cities |
| `p2.location.remote_counts_as_us` | G7 | Whether a bare “Remote” location satisfies the US check. Default false |
| `p2.location.remote_policy` / `unlisted_us` | G7 | Documented for the applicant; ranking uses the weights above |
| `p2.caps.per_company` / `window_days` | G8 | Default cap |
| `p2.caps.overrides[]` | G8 | `company`, `max`, `window_days` |
| `p2.caps.blacklist` | G8 | Company name fragments that get a cap of 0 |
| `p2.batch.ranked_pool` / `p4_top` / `p4_n` / `max_age_days` | G9 | P2 list size, how far P4 walks, jobs per run, feed age |
| `p2.batch.jd_fetch_cap` / `p4_jd_fetch_cap` | G9 | JD fetch caps |
| `p2.rank.*` | G10 | Weights (must sum to 1) and `freshness_horizon_days` |
| `p2.fit.use_builtin_tech_skills` / `extra_skills` | G10 | Keyword dictionary. The built-in list is a generic tech lexicon, not a person |
| `p2.directions.rules[]` | G1 | Ordered title regexes: `direction`, `title`, optional `title_unless`, `reason`, `jd` |
| `p2.directions.default` / `default_reason` / `jd_min_hits` | F2, G1 | Fallback direction and the JD-count threshold |

Platform feasibility weights (Greenhouse 1.0, Ashby 0.9, Workday 0.6, …) stay in `p2/rank.py`. They describe which ATS the bot can submit, not the applicant. Lever URLs are still dropped.

## sources.toml, templates.toml, mail.toml, tracker.toml

| Key | Intake | Controls |
|---|---|---|
| `sources.feeds[]` | H1 | `repository`, `branch`, `paths`, `url`, `purpose` |
| `sources.schedule.discovery` / `discovery_time` / `mail_sync` / `mail_sync_enabled` | H3, K5 | Cadence notes. The scheduler itself is not built |
| `templates.templates.<key>` | F1 | `p2_key`, `direction`, `role_category`, `tailored_family`, `pdf`, `docx`, `graduation`, `archive_category` |
| `templates.default_for_direction` | F2 | Template when the direction is known but the year is not |
| `templates.swe_by_grad_year` | B7, F1 | Which SWE template a graduation year uses |
| `mail.accounts[]` | K3, J4 | `address`, `token_file` (basename inside the secrets dir), `primary` |
| `mail.notify_on` / `language` | K4 | Which classes produce a notification, and the summary language |
| `mail.campus_noise` | — | Extra From: regexes treated as campus bulk. `@lists.` and “activities board” stay generic |
| `mail.aliases[]` | — | `names`: employer strings that are the same company in mail |
| `tracker.applications_filename` / `accounts_filename` | K1 | Workbook names under `tracking/` |
| `tracker.header_row` / `first_data_row` | K2 | Excel layout. Data starts at row 6 today |
| `tracker.status_values` | K2 | `Applied`, `OA`, `Interview`, `Rejected`, `Offer` |
| `tracker.columns` / `accounts_columns` | K2 | Column letters the xlsx writer uses |

## Machine settings (not in `me/`)

| Key | Where | Controls |
|---|---|---|
| `JOBAPPLY_HOME` | env | Data root. Overrides `local.toml` `paths.data_root` |
| `JOBAPPLY_SECRETS` / `APPLY_SECRETS_DIR` | env | Secrets directory. `APPLY_SECRETS_DIR` wins when both are set |
| `tracking.live_excel_write` | `local.toml` | This machine may write the xlsx. Off everywhere else |
| `browser.profile_dir` / `display` / `headless` | settings / local | Dedicated browser profile, not the daily browser |
| `llm.backend` / models | settings | `deepseek` or `openai`. Keys are files in the secrets dir or env vars |
| `run.user_agent` | settings | HTTP User-Agent for feed and JD fetch. Default `jobapply/1.0` |
| `run.job_timeout_s` | settings | Per-job timeout |

`code/bin/apply tracker apply-outbox` on the Mac ingests `$JOBAPPLY_HOME/inbox_from_bot/` (new archives into `applications/`, new outbox lines into `state/changes/`) and then writes the workbook if `live_excel_write` is true. The bot stages each run’s outbox lines and `pc_stage/archive` into `inbox_from_bot/<run-id>/`.

## What is still rigid

The stage order is still scrape → P2 (no LLM) → P4 select → P1 fill → archive + outbox → (Mac) Excel → a separate daily mail sync. P3 tailoring is only a flag (`needs_tailoring`). Cover letters are not generated. There is no human review queue; only `pending_for_applicant` (captcha, unanswered required fields, transcripts, “did you use AI?”, UNCONFIRMED). `--submit` is explicit; the default is dry-run. Workday is skipped Saturday 02:00–05:00 ET unless `--ignore-maintenance`. Those are orchestrator choices, not form-filler choices, and they wait on the intake section I answers.
