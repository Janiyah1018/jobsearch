<!-- HISTORY: previous-operator record, not live configuration. -->
# P2 — job discovery → eligibility → direction / template → fit → ranked candidates

Status: approved metric (2026-11-10). P2 never opens an application form and never submits.
The output is handed to the apply agent (P1) as `apply URL + chosen resume PDF`. Tailoring is P3.

There is no single "ATS score." Greenhouse filtering (the ATS we have documentation for) is recruiter
keyword search with required / preferred terms; auto-reject works on application answers, not on a
resume score. The weights below are heuristics, inspired by Jobscan's hard-skill-first match rate and
open-source scorers such as DrushtiV/Resume-ATS-Scorer (keyword coverage + TF-IDF). They rank a
pool; they do not simulate a recruiter's real score.

## Pipeline
1. **Scrape** — Ryan's existing scraper (`src/workflow.py`: `refresh()` / `parse_feed()` over the 8 feed
   repos in `config/sources.json`). Lever URLs (`jobs.lever.co`, `*.lever.co`, `lever.co`) are dropped at
   ingestion: they are never stored, fetched, or passed downstream, and `url_key()` has no Lever branch.
   (The box cannot pass Lever's bot check, even with a human click.) P2 also drops any leftover Lever
   rows in `prefilter()`. The old project `E:\自动投递工作流` is read-only.
2. **Pre-filter (rows)** — `apply/p2/run.py: prefilter()`: open rows, SWE/AI/ML/Data titles, no
   PhD/MBA/hardware/sales, no Lever URLs, de-duplicated, not already in `tech投递2027.xlsx` (same job
   id, or same company + role).
3. **JD fetch (read-only)** — `apply/p2/jd_fetch.py`: public board APIs for Greenhouse, Ashby, Workday
   (no login, no form). Lever has no fetcher. Other ATS are skipped for now. `--jd-cache` reuses
   previously fetched JD JSON.
4. **Eligibility (text only)** — `apply/p2/eligibility.py`, on the JD text:
   - ineligible: required U.S. person / ITAR, U.S. citizenship, security clearance, green card /
     permanent residency, graduate-students-only (Master's / PhD), F-1 / CPT / OPT explicitly excluded,
     closed posting, non-US location, **graduation window that only accepts 2026/2027 graduates**
     (Ryan graduates May 2028; this is a hard filter, not a score term);
     **non-summer roles** (co-op, off-cycle, winter, spring, fall, or a January start) that are not
     remote and not located in Springfield (onsite or hybrid). A posting that is clearly a summer
     internship — including "Summer 2027 Internship/Co-op" — is unchanged and is not subject to
     this location filter. Multi-location postings that include Remote or Springfield pass.
     An unspecified term (neither summer nor off-cycle keywords) stays eligible and is only flagged.
   - pending: transcript required (Ryan uploads transcripts himself);
   - flags only (not blockers): "no visa sponsorship" wording, no Summer 2027 mention,
     a non-summer term that *is* remote or in Springfield,
     already applied to a *different* role at the same company (the same posting is excluded, not flagged).
   - EEO boilerplate ("without regard to … citizenship status") is stripped first (this caused false
     rejections in batch 3).
   - Limit: Ashby / Workday application questions are not in their public APIs, so a transcript upload
     that only appears in the form (e.g. Armadin) is caught later by the runner (still PENDING, never
     uploaded).
5. **Direction + template** — `apply/p2/selector.py`: title first (Data Engineer > General Data > AI >
   SWE), else the JD's dominant vocabulary. Scoring compares the JD to the **chosen mother template**
   (customization is P3, after this score). AI, Data Engineer, and General Data each have one 2028
   template. SWE has two mother templates (`resumes/templates/SWE-2029/`, `resumes/templates/SWE-2028/`; manifest `config/templates.json`):
   - `Avery Example Resume.pdf` — Expected Jun 2029. Use when the JD allows sophomores / class of 2029
     (including postings that mention both 2028 and 2029 / sophomore).
   - `Avery Example Resume 28.pdf` — Expected Jun 2028. Use when the JD asks for juniors or 2027/2028
     graduates, and as the default when the class year is unspecified.
   Each candidate records `grad_year_on_resume` (2028 or 2029) so P1 can keep the form's graduation
   answer consistent with the uploaded PDF: May 2028 for 2028 templates, June 2029 for the 2029 SWE
   template. There is no separate 2028 `.docx`; both SWE PDFs share
   `Ryan Zhou swe.docx` as the editable source (the 2029 docx). A company-tailored folder for the
   same company is reported for reuse.
6. **needs_tailoring** — per `rules/WORKFLOW.md` (template + small pivot by default) and
   `rules/RESUME.md` (only real, evidenced skills): `True` only when the JD asks for skills
   that ALL_INFO has evidence for but the template text does not show (≥ 3 such gaps, or any gap with a
   low text-fit score). Never adds unevidenced skills.
7. **Text fit** — `apply/p2/fit.py` (deterministic, offline): JD-frequency-weighted hard-skill coverage
   and TF-IDF cosine (cosine is scaled so typical resume/JD values can reach 1.0). The old 20%
   "direction match" term was dropped: direction is chosen from the title, then the template is chosen
   from the direction, so the term was effectively constant. An optional GPT rescoring of the top 20
   was considered and dropped: at ~50 applications per run, the top 20 will be applied to anyway, so
   a second score would not change who gets submitted.
8. **Final score and ranking** — `apply/p2/rank.py`:

   ```
   final = 0.50 * keyword coverage
         + 0.20 * TF-IDF cosine
         + 0.10 * grad-year fit
         + 0.10 * location
         + 0.05 * platform feasibility
         + 0.05 * freshness
   ```

   - **Grad-year fit:** 0.6 if the JD accepts 2028 graduates or does not specify a graduation year;
     1.0 if it is a 2029 / sophomore program (Ryan prefers these). "Summer 2027" as the internship
     term is not a graduation constraint. 2027-only JDs never reach this term (they are ineligible).
   - **Location:** posted location mapped onto Bay Area 1.00 > Chicago 0.85 > New York 0.70 >
     Springfield 0.55 > Los Angeles 0.40 > Remote 0.25 > other 0.10.
   - **Platform:** Greenhouse 1.0, Ashby 0.9, Workday 0.6, iCIMS / Oracle 0.3, SmartRecruiters 0.1
     (Workable 0.4 and other 0.3 are fallbacks for ATS not in the approved list; Lever is not scored).
   - **Freshness:** `max(0, 1 - days/45)` from the feed's `listed_age` (`0d`, `2w`, `1mo`, `Nov 09`).
     Unknown age scores 0.5 so missing data is neutral rather than punitive.
   - Same posting already in `tech投递2027.xlsx` (same URL key, or same company + same title /
     requisition) is dropped outright in `prefilter()` and again after the official JD/URL is
     fetched — it never enters the ranked top 50. A *different* role at a company already in the
     tracker is allowed.
   - Then per-company caps: default **at most 2 applications per company in a 90-day window**,
     counting both tracker rows (column G; a missing date still counts as today) and jobs taken in
     this run. `COMPANY_CAPS` can raise that ceiling for a named company (e.g. Rivian 5 per 90
     days). Then **top 50** per run.

Run: `PYTHONPATH=src python -m apply.p2.run --feeds feed_jobs.json --tracker tracking/tech投递2027.xlsx
--resume-text <JSON {direction or SWE_2028/SWE_2029: text file}, or one text file>
--all-info profile/all_info.txt --out candidates.json --top 50 --per-company 2 --jd-cache jd_cache`
→ `candidates.json` (ranked + pending_transcript + rejected with reasons) and `candidates.csv`.

P1's runner also refuses Lever URLs up front (no browser session is opened).

## Resume tree (2026-11-27: moved into the repo)
Templates are defined only in `config/templates.json` (`apply.templates`); files in `resumes/templates/<key>/`
(AI, SWE-2028, SWE-2029, DataEngineer, GeneralData), company-tailored versions in `resumes/tailored/<family>/<company>/`.
Template of record was the old PC `E:\求职\简历\Tech\` (copied 2026-11-27). The table below is the pre-migration layout
(history).

| Category | Top-level template | Grad year on resume | Company-tailored folders |
|---|---|---|---|
| AI | `AI\Avery Example Resume.pdf` (and `Ryan Zhou AI.docx`) | 2028 (only version) | Adobe, Arango, Brain Co, Hex, nba intern, Sandisk, Schonfeld, Sephora, Shure, Tractian, … |
| SWE (default / juniors / 2027–2028) | `SWE\Avery Example Resume 28.pdf` | 2028 | Lyft, NBA, Netic, NVIDIA, Pinterest, Quest Ventures, Realm, Tessera Labs, Vercel, visa, … |
| SWE (sophomore / 2029 allowed) | `SWE\Avery Example Resume.pdf` (and `Ryan Zhou swe.docx`) | 2029 | same folders as above |
| Data Engineer | `Data\Data Engineer\Avery Example Resume.pdf` (and the matching docx) | 2028 (only version) | Greystar, … |
| General Data | `Data\General Data\Avery Example Resume.pdf` (and the matching docx) | 2028 (only version) | Citadel, Duolingo, HRT, strip, … |

The Data folder's top-level `Ryan Zhou Data.docx` has no companion PDF and is not used as a template.
P2's template text is extracted from each PDF by `apply.templates.p2_resume_text_json` (cached in
`.data/runs/cache/template_text/` by PDF hash), so each SWE job is scored against the chosen mother template.

## Resume–JD fit research (summary)
- **Jobscan-style match rate** — ranks hard skills first, then education (only when an advanced degree
  is required), job title, soft skills, other keywords; keyword frequency matters; word count and
  metrics do not; they suggest ≥ 75%. Sources: Jobscan support "What exactly is being checked?"
  (jobscansupport.frontkb.com/en/articles/11537409), "How can I increase my match rate?" (…/11538497),
  jobscan.co/video-resume-match-report.
- **Real ATS behaviour** (already in rules/RESUME.md): Greenhouse Talent Filtering = exact keyword
  search with AND (required) / OR (preferred); Auto-reject works on application answers; Talent
  Matching is AI-assisted but does not auto-advance or reject. So exact standard skill names matter;
  a single "ATS score" does not exist.
- **Open-source matchers** — srbhr/Resume-Matcher (Apache-2.0, ~27k stars; FastAPI + Next.js + LiteLLM,
  LLM tailoring and a match score; heavy app, better fit for P3), scaso01/resumatch (MIT; KeyBERT
  keywords + sentence-transformers, ~2 GB models), gaurav-oberoi/resume-jd-matcher (TF-IDF + skill
  dictionary, offline, tiny, 0 stars), DrushtiV/Resume-ATS-Scorer (TF-IDF + keyword coverage +
  structure; 0.40 cosine + 0.45 keywords + 0.15 structure), mugunthank7/MatchMyJD (LLM extraction +
  exact / fuzzy / semantic layers).
- **Embeddings / LLM rubric** — LLM screening scores drift with context and differ from human experts
  (arXiv 2507.08019); embedding retrieval showed name-based bias (AIES 2024,
  dl.acm.org/doi/10.5555/3716662.3716799); LLM matching bias by education background persists
  (NAACL 2025 industry, aclanthology.org/2025.naacl-industry.55). A component rubric with cited
  evidence is more stable than a bare 1–10 score.

The optional LLM rubric over the top ~20 was dropped (see step 7). Reuse Resume-Matcher in P3
(tailoring) rather than for ranking.

## Known gaps / next steps
- Add JD fetchers for iCIMS / Oracle / SmartRecruiters / Workable; feed jobright-ai rows resolve to
  jobright URLs first.
- Hand-off to P1: write the top N into a jobs.json like batch 2/3 with `resume_pdf` = chosen template
  and `grad_year_on_resume`; P1 keeps its own duplicate check, locks and pending rules, and fills
  graduation / class-year answers from `grad_year_on_resume` (May 2028 or June 2029).
