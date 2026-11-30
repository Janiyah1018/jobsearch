"""Ask the LLM what to put in each field; then enforce hard rules in code.

Backend: DeepSeek `deepseek-flash` through its OpenAI-compatible API (base_url https://api.deepseek.com,
key in env DEEPSEEK_API_KEY). Set APPLY_LLM_BACKEND=openai to use the old OpenAI path (OPENAI_API_KEY / OPENAI_MODEL)."""
from __future__ import annotations

import json
import re
import logging
import os
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional

from . import rules
from . import config
from .form_reader import Field, Snapshot

log = logging.getLogger(__name__)

DEFAULT_KEY_FILE = str(config.secret_file("openai_key_file", "openai-key.txt"))
ACTIONS = {"fill", "select", "check", "uncheck", "upload_resume", "pending", "skip"}

def system_prompt() -> str:
    """Persona prompt generated from me/profile.md and me/form_answers.md."""
    from .applicant import load
    return load().system_prompt()


def __getattr__(name):
    if name == "SYSTEM_PROMPT":
        return system_prompt()
    raise AttributeError



def _read_key() -> str:
    if os.environ.get("OPENAI_API_KEY"):
        return os.environ["OPENAI_API_KEY"].strip()
    path = config.secret_file("openai_key_file", "openai-key.txt")   # env APPLY_OPENAI_KEY_FILE overrides
    if not path.exists():
        raise RuntimeError(f"OpenAI key not found (set OPENAI_API_KEY or APPLY_OPENAI_KEY_FILE); looked at {path}")
    return path.read_text(encoding="utf-8").strip()


@dataclass
class LLMStats:
    calls: int = 0
    prompt_tokens: int = 0
    cached_tokens: int = 0
    completion_tokens: int = 0
    seconds: float = 0.0

    backend: str = "openai"
    requests: list = field(default_factory=list)  # one dict per LLM request (tokens, seconds, est. cost)

    def as_dict(self) -> dict:
        d = self.__dict__.copy()
        d.pop("requests", None)
        if self.backend == "deepseek":
            # per-request cost with peak/off-peak pricing lives in metrics.py; this is the sum of those (None if unknown)
            costs = [r.get("cost_usd") for r in self.requests]
            d["est_cost_usd"] = round(sum(costs), 6) if costs and all(c is not None for c in costs) else None
            d["seconds"] = round(self.seconds, 1)
            return d
        # gpt-5.4 list price (USD per 1M tokens, Nov 2026): input 2.50, cached 0.25, output 15.00; override via env
        keys = (("OPENAI_PRICE_IN", 2.5), ("OPENAI_PRICE_CACHED", 0.25), ("OPENAI_PRICE_OUT", 15.0))
        prices = [os.environ.get(k, v) for k, v in keys]
        if any(x is None for x in prices):
            d["est_cost_usd"] = None
        else:
            pin, pc, pout = (float(x) for x in prices)
            d["est_cost_usd"] = round(((self.prompt_tokens - self.cached_tokens) * pin + self.cached_tokens * pc
                                       + self.completion_tokens * pout) / 1e6, 4)
        d["seconds"] = round(self.seconds, 1)
        return d


DEEPSEEK_BASE_URL = "https://api.deepseek.com"
DEEPSEEK_DEFAULT_MODEL = "deepseek-flash"


def llm_backend() -> str:
    """config llm.backend (env APPLY_LLM_BACKEND overrides): deepseek | openai."""
    return str(config.get("llm", "backend", "deepseek") or "deepseek").strip().lower()


def _deepseek_key() -> str:
    """DEEPSEEK_API_KEY, else the file at config [secrets] deepseek_key_file. Never logged."""
    key = (os.environ.get("DEEPSEEK_API_KEY") or "").strip()
    if key:
        return key
    try:
        p = config.secret_file("deepseek_key_file", "deepseek-key.txt")
    except KeyError:
        return ""
    return p.read_text(encoding="utf-8").strip() if p.is_file() else ""


class OpenAIJSONClient:
    """Thin wrapper over any OpenAI-compatible chat API (DeepSeek by default).
    Anything with `.complete_json(messages) -> dict` and `.stats` can replace it in tests. Keys are never logged."""

    def __init__(self, model: Optional[str] = None, backend: Optional[str] = None):
        from openai import OpenAI
        self.backend = (backend or llm_backend())
        if self.backend == "deepseek":
            key = _deepseek_key()
            if not key:
                raise RuntimeError("DeepSeek key not found: set DEEPSEEK_API_KEY or put it in config [secrets] "
                                   "deepseek_key_file (or APPLY_LLM_BACKEND=openai)")
            self.client = OpenAI(api_key=key, base_url=str(config.get("llm", "deepseek_base_url", DEEPSEEK_BASE_URL)),
                                 timeout=180, max_retries=2)
            self.model = model or str(config.get("llm", "deepseek_model", DEEPSEEK_DEFAULT_MODEL))
        else:
            self.client = OpenAI(api_key=_read_key(), timeout=180, max_retries=2)
            self.model = model or str(config.get("llm", "openai_model", "gpt-5.4"))
        self.stats = LLMStats(backend=self.backend)

    def complete_json(self, messages: list[dict]) -> dict:
        t0 = time.time()
        kwargs: dict[str, Any] = dict(model=self.model, messages=messages, response_format={"type": "json_object"})
        if self.backend == "deepseek":
            resp = self.client.chat.completions.create(**kwargs)
        else:
            effort = os.environ.get("OPENAI_REASONING_EFFORT", "low")
            try:
                resp = self.client.chat.completions.create(reasoning_effort=effort, **kwargs)
            except Exception as e:  # model without reasoning_effort support
                if "reasoning" not in str(e).lower():
                    raise
                resp = self.client.chat.completions.create(**kwargs)
        self.stats.calls += 1
        self.stats.seconds += time.time() - t0
        u = resp.usage
        if u:
            self.stats.prompt_tokens += u.prompt_tokens or 0
            self.stats.completion_tokens += u.completion_tokens or 0
            details = getattr(u, "prompt_tokens_details", None)
            cached = (getattr(details, "cached_tokens", 0) or 0) if details else 0
            cached = cached or (getattr(u, "prompt_cache_hit_tokens", 0) or 0)  # DeepSeek's field name
            self.stats.cached_tokens += cached
            from .metrics import request_cost
            self.stats.requests.append({
                "at": time.strftime("%Y-%m-%dT%H:%M:%S%z", time.localtime(t0)), "model": self.model,
                "prompt_tokens": u.prompt_tokens or 0, "cached_tokens": cached, "completion_tokens": u.completion_tokens or 0,
                "seconds": round(time.time() - t0, 2),
                "cost_usd": request_cost(self.model, u.prompt_tokens or 0, cached, u.completion_tokens or 0, t0)})
        content = resp.choices[0].message.content or "{}"
        try:
            return json.loads(content)
        except json.JSONDecodeError:
            import re as _re
            m = _re.search(r"\{.*\}", content, _re.S)
            if m:
                return json.loads(m.group(0))
            raise



def _norm_val(v) -> str:
    return re.sub(r"[^a-z0-9]+", " ", str(v or "").lower()).strip()


@dataclass
class PlannedAction:
    key: str
    action: str
    value: Any = None
    reason: str = ""
    enforced: str = ""  # set when code overrode the model
    mode: str = ""      # filler hint: "retype" = clear and type with real key events (stuck fallback, value not committed)

    def as_dict(self) -> dict:
        return {k: v for k, v in self.__dict__.items() if v not in (None, "")}


@dataclass
class Context:
    all_info: str
    form_answers: str
    resume_text: str
    role_category: str
    salary: rules.SalaryChoice
    job_context: str = ""
    resume_path: str = ""
    grad_year_on_resume: Optional[int] = None  # 2028 or 2029; None -> infer from resume_path, else 2028


def build_messages(ctx: Context, snap: Snapshot, attempt: int, history: list[str]) -> list[dict]:
    static = (f"ALL_INFO:\n{ctx.all_info}\n\nFORM_ANSWERS:\n{ctx.form_answers}\n\nRESUME TEXT:\n{ctx.resume_text}")
    gy = rules.effective_grad_year(ctx.grad_year_on_resume, ctx.resume_path)
    gm, gy = rules.grad_month_year(gy)
    page = {
        "job_context": ctx.job_context[:5000],
        "role_category": ctx.role_category,
        "SALARY": {"amount": ctx.salary.amount, "unit": ctx.salary.unit, "source": ctx.salary.source},
        "GRADUATION": {
            "year": gy,
            "month": rules.MONTH_NAMES[gm],
            "month_year": f"{rules.MONTH_NAMES[gm]} {gy}",
            "class_standing": rules.class_standing_for_year(gy),
            "class_of": gy,
        },
        "page": {"url": snap.url, "heading": snap.heading, "page_errors": snap.page_errors},
        "attempt": attempt,
        "previous_attempt_notes": history[-6:],
        "fields": [f.for_llm() for f in snap.fields],
    }
    if any(f.entry_kind == "experience" for f in snap.fields):
        page["EXPERIENCE_ENTRIES"] = [dict(e, index=i) for i, e in enumerate(rules.EXPERIENCE_ENTRIES)]
    if attempt > 0:
        page["notice"] = ("THIS PAGE FAILED TO ADVANCE after the previous attempt. Usually a required field was missed "
                          "or a value is invalid. Check errors and empty required fields.")
    return [{"role": "system", "content": system_prompt()},
            {"role": "user", "content": static},
            {"role": "user", "content": json.dumps(page, ensure_ascii=False)}]


def enforce(fields: list[Field], raw_actions: list[dict], ctx: Context) -> list[PlannedAction]:
    """Validate model output and apply code-level rules (AI-use, SSN, salary)."""
    by_key = {}
    for a in raw_actions or []:
        if isinstance(a, dict) and a.get("key"):
            by_key[a["key"]] = a
    out: list[PlannedAction] = []
    for f in fields:
        a = by_key.get(f.key, {})
        act = str(a.get("action", "")).lower()
        pa = PlannedAction(f.key, act if act in ACTIONS else "skip", a.get("value"), str(a.get("reason", ""))[:200])
        if not act:
            pa.reason = "model returned no action"
        forced = f.forced_pending
        if forced:
            pa = PlannedAction(f.key, "pending", None, forced, enforced="forced_pending")
        elif rules.is_salary_question(f.label + " " + f.placeholder) and f.type in ("text", "textarea") \
                and pa.action in ("fill", "skip", "pending") and not (pa.action == "skip" and f.value):
            value, unit = rules.salary_for_field(ctx.salary, f.label + " " + f.placeholder)
            if f.type == "textarea":
                value = f"${value} per {unit} (USD)"
            pa = PlannedAction(f.key, "fill", value, f"salary rule: {ctx.salary.source}, unit={unit}", enforced="salary")
        if rules.is_source_question(f.label) and not f.forced_pending \
                and (pa.action in ("pending", "skip", "select") or (pa.action == "fill" and f.type not in ("text", "textarea"))):
            ans = rules.source_answer(f.options, f.type)
            if ans and (f.required or pa.action != "skip") and not (f.value and rules.values_match(ans, f.value)):
                pa = PlannedAction(f.key, "fill" if f.type in ("text", "textarea") else "select", ans,
                                   "FORM_ANSWERS: Job board, else Other", enforced="source")
        # a saved draft holding a weak fallback (CS / Mathematics) is re-picked so the filler can upgrade it
        # (BMS 2026-11-14 kept Mathematics from the earlier run because the planner skipped the prefilled field)
        weak_draft = bool(f.value) and rules.major_value_ok(f.value) and (rules._major_family(f.value) or 0) >= 2 \
            and f.type == "combobox" and not f.options
        if weak_draft and rules.is_major_question(f.label):
            pa = PlannedAction(f.key, "select", rules.MAJOR_EXACT, f"saved draft major {f.value!r}: try ML > Statistics first",
                               enforced="major")
        elif rules.is_major_question(f.label) and f.type in ("combobox", "select", "radio") and pa.action in ("fill", "select", "skip", "pending") \
                and not (pa.action == "skip" and (f.value or not f.required)):
            why = "FORM_ANSWERS: major = exact, else ML > Statistics > Computer Science > Mathematics"
            if f.value and rules.major_value_ok(f.value):
                pa = PlannedAction(f.key, "skip", None, f"already a chain major: {f.value}", enforced="major")
            else:
                pick = rules.major_choice(f.options) if f.options else None
                if pick:
                    if _norm_val(pick) != _norm_val(pa.value) or pa.action != "select":
                        pa = PlannedAction(f.key, "select", pick, why, enforced="major")
                elif not f.options:
                    if pa.action == "pending" or not rules.major_value_ok(str(pa.value or "")):
                        pa = PlannedAction(f.key, "select", rules.MAJOR_FALLBACK, why, enforced="major")  # filler walks the chain
                elif pa.action in ("fill", "select") and not rules.major_value_ok(str(pa.value or "")):
                    pa = PlannedAction(f.key, "pending", None, "no major option in ML > Statistics > CS > Math", enforced="major")
        if f.type in ("select", "radio", "combobox", "button_group") and rules.is_veteran_selfid_question(f.label, f.options):
            opt = rules.not_veteran_option(f.options)
            if opt:
                pa = PlannedAction(f.key, "select", opt, "FORM_ANSWERS: veteran = exactly 'I AM NOT A VETERAN'", enforced="veteran")
            elif pa.action in ("fill", "select") and re.search(r"identify as a (protected )?veteran|\bi am a (protected )?veteran", str(pa.value or ""), re.I):
                pa = PlannedAction(f.key, "pending" if f.required else "skip", None,
                                   "veteran: no exact 'I am not a veteran' option; never 'identify as a veteran'", enforced="veteran")
        if f.entry_kind == "experience":
            pa = _enforce_experience_entry(f, pa)
        elif rules.is_current_company_question(f.label):
            if pa.action in ("fill", "select"):
                repl = rules.sanitize_employer_value(str(pa.value or ""), current=True)
                if repl:
                    pa = PlannedAction(f.key, "fill", repl,
                                       f"current company = {rules.CURRENT_COMPANY}",
                                       enforced="current_company")
            elif pa.action in ("skip", "pending") and (f.required or not f.value):
                if f.required:
                    pa = PlannedAction(f.key, "fill", rules.current_company_value(),
                                       f"current company = {rules.CURRENT_COMPANY}", enforced="current_company")
        elif rules.is_current_title_question(f.label) and f.type in ("text", "textarea") \
                and (pa.action in ("fill", "select") or f.required):
            pa = PlannedAction(f.key, "fill", rules.current_title_value(),
                               f"current title = {rules.current_title_value()}", enforced="current_title")
        elif rules.is_employer_question(f.label) and pa.action in ("fill", "select")                 and rules.is_forbidden_employer(str(pa.value or "")):
            pa = PlannedAction(f.key, "fill", rules.current_company_value(),
                               "replaced a forbidden personal-project name with the current employer", enforced="employer")
        if f.type == "location_autocomplete" and pa.action in ("fill", "select") and pa.value:
            # keep value; filler selects from suggestions. Normalize bare skips on required location.
            pass
        if not f.forced_pending:
            pa = _standing_answers(f, pa, ctx)
        if f.type == "file" and rules.is_transcript_question(f.label) and not rules.is_resume_label(f.label):
            # Never upload a transcript; required -> pending for the applicant.
            pa = (PlannedAction(f.key, "pending", None, rules.TRANSCRIPT_PENDING, enforced="transcript") if f.required
                  else PlannedAction(f.key, "skip", None, "optional transcript upload left empty", enforced="transcript"))
        elif rules.is_github_question(f.label + " " + f.placeholder) and f.type in ("text", "textarea") \
                and not rules.is_ai_use_question(f.label):
            pa = PlannedAction(f.key, "fill", rules.GITHUB_URL, "FORM_ANSWERS: GitHub link", enforced="github")
        if pa.action == "upload_resume" and f.type != "file":
            pa = PlannedAction(f.key, "skip", None, "upload_resume on non-file field ignored", enforced="invalid")
        if pa.action in ("fill", "select") and (pa.value is None or pa.value == "" or pa.value == []):
            pa = PlannedAction(f.key, "pending" if f.required else "skip", None, "model gave no value", enforced="invalid")
        out.append(pa)
    return out


def _is_multi(f: Field) -> bool:
    return f.type in ("checkbox_group", "multiselect") or (f.type == "combobox" and bool(f.extra.get("multi")))


def _standing_answers(f: Field, pa: PlannedAction, ctx: Context) -> PlannedAction:
    """Standing answers that must not depend on the model. Values come from me/form_answers.md."""
    label = f.label or ""
    multi = _is_multi(f)
    if f.entry_kind is None and f.type in ("text", "textarea"):
        kind = rules.name_field_kind(label, " ".join(x for x in (f.name, f.extra.get("group", ""), f.section) if x))
        if kind:
            want = rules.name_value(kind)
            why = f"{kind.replace('_', ' ')} name = {want} (legal {rules.LEGAL_FULL_NAME}, preferred {rules.PREFERRED_FIRST_NAME})"
            if f.value and f.value.strip() == want:
                return PlannedAction(f.key, "skip", None, why + " (already shown)", enforced="name")
            if pa.action in ("fill", "select", "pending") or f.required or f.value:
                return PlannedAction(f.key, "fill", want, why, enforced="name")
    if f.entry_kind is None and rules.is_preferred_name_toggle(label):
        why = f"preferred-name checkbox = {rules.USE_PREFERRED_NAME}"
        if not rules.USE_PREFERRED_NAME:
            if f.type == "checkbox":
                return PlannedAction(f.key, "uncheck", None, why, enforced="name")
            if f.type in ("radio", "select", "button_group") and f.options:
                opt = rules.negative_option(f.options)
                if opt:
                    return PlannedAction(f.key, "select", opt, why, enforced="name")
        elif f.type == "checkbox":
            return PlannedAction(f.key, "check", None, why, enforced="name")
        if f.type in ("radio", "select", "button_group") and f.options:
            opt = rules.affirmative_option(f.options) or rules.positive_option(f.options)
            if opt:
                return PlannedAction(f.key, "select", opt, why, enforced="name")
    # export control: citizenship from the profile; embargoed-country questions = No unless the list names the applicant
    if f.entry_kind is None and rules.is_adult_question(label) and f.type in ("radio", "select", "button_group", "combobox", "checkbox"):
        decision = rules._yn(rules.ADULT_ANSWER)
        why = f"form answer: 18 or older = {decision}"
        if decision == "pending":
            return PlannedAction(f.key, "pending" if f.required else "skip", None, why, enforced="adult")
        yes = decision != "No"
        if f.type == "checkbox":
            return PlannedAction(f.key, "check" if yes else "uncheck", None, why, enforced="adult")
        opt = (rules.positive_option(f.options) if yes else rules.negative_option(f.options)) if f.options else (
            ("Yes" if yes else "No") if f.type == "combobox" else None)
        if opt:
            return PlannedAction(f.key, "select", opt, why, enforced="adult")
    if f.entry_kind is None and rules.is_standalone_hispanic_question(label, f.options) and f.type in (
            "radio", "select", "button_group", "combobox"):
        why = f"form answer: Hispanic or Latino = {rules.HISPANIC_ANSWER}"
        opt = rules.hispanic_no_option(f.options) if f.options else "No"
        if opt:
            return PlannedAction(f.key, "select", opt, why, enforced="hispanic")
        return PlannedAction(f.key, "pending" if f.required else "skip", None, "Hispanic question without a No option",
                             enforced="hispanic")
    if f.entry_kind is None and (rules.is_personal_record_question(label) or rules.is_drug_test_willingness_question(label)):
        ans = rules.personal_record_answer(label)
        why = ("FORM_ANSWERS: willing to take a drug test = Yes" if ans == "Yes"
               else "FORM_ANSWERS: criminal / inquiry / administrative-action / sensitive background questions = No")
        if ans is None:
            return PlannedAction(f.key, "pending" if f.required else "skip", None, rules.PERSONAL_RECORD_NEGATED_PENDING,
                                 enforced="personal_record")
        if f.type in ("radio", "select", "button_group", "combobox"):
            opt = (rules.positive_option(f.options) if ans == "Yes" else rules.negative_option(f.options)) if f.options else ans
            if opt:
                return PlannedAction(f.key, "select", [opt] if multi else opt, why, enforced="personal_record")
        elif f.type in ("text", "textarea"):
            return PlannedAction(f.key, "fill", ans, why, enforced="personal_record")
        elif f.type == "checkbox" and ans == "Yes" and rules.is_drug_test_willingness_question(label):
            return PlannedAction(f.key, "check", None, why, enforced="personal_record")
    if f.entry_kind is None and rules.is_listed_own_country_question(label):
        why = "form answer: export question lists one of the applicant's countries = Yes"
        if f.type in ("radio", "select", "button_group", "combobox"):
            opt = rules.positive_option(f.options) if f.options else ("Yes" if f.type == "combobox" else None)
            if opt:
                return PlannedAction(f.key, "select", opt, why, enforced="export_own_country")
            return PlannedAction(f.key, "pending", None, "country-list export question names the applicant but has no Yes option",
                                 enforced="export_own_country")
        if f.type in ("text", "textarea"):
            return PlannedAction(f.key, "fill", "Yes. " + rules.EXPORT_CITIZENSHIP_ANSWER, why, enforced="export_own_country")
        if f.type == "checkbox":
            return PlannedAction(f.key, "check", None, why, enforced="export_own_country")
    if f.entry_kind is None and rules.is_embargoed_country_question(label):
        why = "FORM_ANSWERS: embargoed-country (Cuba/Iran/North Korea/Syria) question = No"
        if f.type in ("radio", "select", "button_group", "combobox"):
            opt = rules.negative_option(f.options) if f.options else ("No" if f.type == "combobox" else None)
            if opt:
                return PlannedAction(f.key, "select", opt, why, enforced="export_embargo")
        elif f.type in ("text", "textarea"):
            return PlannedAction(f.key, "fill", "No", why, enforced="export_embargo")
        elif f.type == "checkbox":
            return PlannedAction(f.key, "uncheck", None, why, enforced="export_embargo")
    elif f.entry_kind is None and rules.is_export_citizenship_question(label):
        why = f"form answer: export control = {rules.EXPORT_CITIZENSHIP_ANSWER}"
        if f.type in ("text", "textarea"):
            return PlannedAction(f.key, "fill", rules.EXPORT_CITIZENSHIP_ANSWER, why, enforced="export_citizenship")
        if f.type in ("select", "combobox", "multiselect", "checkbox_group", "radio"):
            wants = rules.export_country_targets(label)
            opts = [o for o in (rules.country_option(f.options, w) for w in wants) if o] if f.options \
                else (wants if f.type == "combobox" else [])
            if opts:
                return PlannedAction(f.key, "select", opts if multi else opts[0], why, enforced="export_citizenship")
    # AI notetaker / interview-recording / AI-processing consent: consent / opt in
    if f.entry_kind is None and rules.is_ai_consent_question(label) \
            and f.type in ("radio", "select", "button_group", "combobox", "checkbox", "checkbox_group", "multiselect"):
        why = "FORM_ANSWERS: AI notetaker / recording / processing consent = consent / opt in"
        if f.type == "checkbox":
            if re.search(r"\bopt[\s-]?out\b", label, re.I) and not re.search(r"\b(consent|agree|authorize|opt[\s-]?in)\b", label, re.I):
                return PlannedAction(f.key, "uncheck", None, why, enforced="ai_consent")
            return PlannedAction(f.key, "check", None, why, enforced="ai_consent")
        opt = rules.allow_ai_matching_option(f.options, label)
        if not opt and f.type == "combobox" and not f.options:
            opt = "No" if re.search(r"\bopt[\s-]?out\b", label, re.I) and not re.search(
                r"\b(consent|agree|authorize|opt[\s-]?in)\b", label, re.I) else "Yes"
        if opt:
            return PlannedAction(f.key, "select", [opt] if multi else opt, why, enforced="ai_consent")
    # employer AI candidate-matching opt-out: do not opt out (allow AI matching)
    if f.entry_kind is None and rules.is_ai_matching_opt_out_question(label) \
            and f.type in ("radio", "select", "button_group", "combobox", "checkbox", "checkbox_group", "multiselect"):
        why = "FORM_ANSWERS: employer AI-matching opt-out = do not opt out (allow AI matching)"
        if f.type == "checkbox":
            # a lone checkbox that opts you OUT should be left unchecked; one that consents should be checked
            if re.search(r"\bopt[\s-]?out\b", label, re.I) and not re.search(r"\b(consent|agree|authorize|opt[\s-]?in)\b", label, re.I):
                return PlannedAction(f.key, "uncheck", None, why, enforced="ai_matching")
            return PlannedAction(f.key, "check", None, why, enforced="ai_matching")
        opt = rules.allow_ai_matching_option(f.options, label)
        if not opt and f.type == "combobox" and not f.options:
            # searchable box whose options have not been harvested yet; filler will type a likely answer
            opt = "No" if re.search(r"\bopt[\s-]?out\b", label, re.I) and not re.search(
                r"\b(consent|agree|authorize|opt[\s-]?in)\b", label, re.I) else "Yes"
        if opt:
            return PlannedAction(f.key, "select", [opt] if multi else opt, why, enforced="ai_matching")
    if f.entry_kind is None and rules.is_work_authorization_question(label) \
            and f.type in ("radio", "select", "button_group", "combobox"):
        decision = rules.work_auth_decision(label)
        why = f"form answer: US work authorization = {decision}"
        if decision == "pending":
            return PlannedAction(f.key, "pending", None, why, enforced="work_auth")
        if decision == "No":
            opt = rules.negative_option(f.options) if f.options else ("No" if f.type == "combobox" else None)
        else:
            opt = rules.work_authorized_option(f.options) if f.options else ("Yes" if f.type == "combobox" else None)
        if opt:
            return PlannedAction(f.key, "select", [opt] if multi else opt, why, enforced="work_auth")
    # 24-month STEM OPT extension eligibility = Yes
    if f.entry_kind is None and rules.is_stem_opt_extension_question(label) \
            and f.type in ("radio", "select", "button_group", "combobox", "checkbox"):
        why = "FORM_ANSWERS: 24-month STEM OPT extension eligibility = Yes"
        if f.type == "checkbox":
            return PlannedAction(f.key, "check", None, why, enforced="stem_opt")
        opt = rules.positive_option(f.options) if f.options else ("Yes" if f.type == "combobox" else None)
        if opt:
            return PlannedAction(f.key, "select", opt, why, enforced="stem_opt")
    # WOTC / tax-credit eligibility screening = No; SSN/DOB on those forms stay pending
    wotc_ctx = f"{label} {ctx.job_context or ''}"
    if f.entry_kind is None and rules.is_dob_question(label) and rules.is_wotc_context(wotc_ctx):
        return PlannedAction(f.key, "pending", None, rules.WOTC_DOB_PENDING, enforced="wotc_dob")
    if f.entry_kind is None and rules.is_wotc_eligibility_question(label, wotc_ctx, f.options) \
            and f.type in ("radio", "select", "button_group", "combobox", "checkbox", "checkbox_group"):
        why = "FORM_ANSWERS: WOTC/tax-credit eligibility questions = No"
        if f.type == "checkbox":
            return PlannedAction(f.key, "uncheck", None, why, enforced="wotc")
        opt = rules.negative_option(f.options) if f.options else ("No" if f.type == "combobox" else None)
        if opt:
            return PlannedAction(f.key, "select", [opt] if multi else opt, why, enforced="wotc")
    # restrictive covenants (non-compete / NDA / confidentiality agreement binding him): No
    if f.entry_kind is None and rules.is_restrictive_covenant_question(label):
        why = "FORM_ANSWERS: non-compete / NDA / confidentiality agreement = No"
        if f.type == "checkbox":
            return PlannedAction(f.key, "uncheck", None, why, enforced="covenant")
        if f.type in ("radio", "select", "button_group", "combobox"):
            opt = rules.negative_option(f.options) if f.options else ("No" if f.type == "combobox" else None)
            if opt:
                return PlannedAction(f.key, "select", opt, why, enforced="covenant")
        elif f.type in ("text", "textarea") and pa.action in ("fill", "pending", "skip") and f.required:
            return PlannedAction(f.key, "fill", "No", why, enforced="covenant")
    # postgraduate enrollment after this internship (form_answers)
    if f.entry_kind is None and rules.is_postgraduate_intent_question(label):
        why = "FORM_ANSWERS: postgraduate enrollment after this internship = No"
        if f.type in ("radio", "select", "button_group", "combobox"):
            opt = rules.negative_option(f.options) if f.options else ("No" if f.type == "combobox" else None)
            if opt:
                return PlannedAction(f.key, "select", opt, why, enforced="postgrad_intent")
        elif f.type in ("text", "textarea") and f.required:
            return PlannedAction(f.key, "fill", "No", why, enforced="postgrad_intent")
    if f.entry_kind is None and rules.is_commute_question(label):
        decision = rules.commute_decision(label)
        why = f"form answer: commute / local / relocate = {decision}"
        if decision == "pending":
            return PlannedAction(f.key, "pending" if f.required else "skip", None, why, enforced="commute")
        yes = decision != "No"
        if f.type == "checkbox":
            return PlannedAction(f.key, "check" if yes else "uncheck", None, why, enforced="commute")
        if f.type in ("radio", "select", "button_group", "combobox"):
            opt = ((rules.affirmative_option(f.options) or rules.positive_option(f.options)) if yes
                   else rules.negative_option(f.options)) if f.options else (
                ("Yes" if yes else "No") if f.type == "combobox" else None)
            if opt:
                return PlannedAction(f.key, "select", opt, why, enforced="commute")
        elif f.type == "text" and f.required and pa.action in ("pending", "skip") \
                and re.match(r"\s*(are|do|can|will|would|is|if)\b", label, re.I):
            return PlannedAction(f.key, "fill", "Yes" if yes else "No", why, enforced="commute")
    # SMS / WhatsApp / text consent, and "consider me for other roles": Yes
    if f.entry_kind is None and (rules.is_text_consent_question(label) or rules.is_other_roles_question(label)):
        why = "FORM_ANSWERS: text/SMS/WhatsApp consent = Yes" if rules.is_text_consent_question(label) \
            else "FORM_ANSWERS: consider for other roles = Yes"
        if f.type == "checkbox":
            return PlannedAction(f.key, "check", None, why, enforced="standing_yes")
        if f.type in ("radio", "select", "button_group", "combobox", "checkbox_group", "multiselect"):
            opt = rules.affirmative_option(f.options) if f.options else ("Yes" if f.type == "combobox" else None)
            if opt:
                return PlannedAction(f.key, "select", [opt] if multi else opt, why, enforced="standing_yes")
    # graduation date / year / class standing / full-time start tied to the resume template
    g = _enforce_graduation(f, pa, ctx)
    if g is not None:
        return g
    # "enter today's date to acknowledge": today's date (America/New_York)
    if rules.is_todays_date_question(label) and f.entry_kind is None and f.type in ("text", "date"):
        val = rules.format_date_for_field(rules.todays_date_text(), f.placeholder, f.input_type, bool(f.extra.get("date_picker")))
        return PlannedAction(f.key, "fill", val, "FACT: today's date (acknowledgement)", enforced="today_date")
    # earliest start date on a summer internship: Summer availability from ALL_INFO
    if rules.is_start_date_question(label) and f.entry_kind is None and f.type in ("text", "textarea", "date") \
            and not rules.is_fulltime_grad_availability_question(label) \
            and rules.use_summer_start(ctx.job_context):
        start = rules.summer_availability_start(ctx.all_info)
        if start:
            val = rules.format_date_for_field(start, f.placeholder, f.input_type, bool(f.extra.get("date_picker")))
            return PlannedAction(f.key, "fill", val, "ALL_INFO: Summer 2027 availability start", enforced="start_date")
    # office / location preference
    if f.options and (rules.is_location_preference_question(label) or rules.preferred_location_slot(label)):
        if multi:
            allopts = rules.all_location_options(f.options)
            if allopts:
                return PlannedAction(f.key, "select", allopts, "FORM_ANSWERS: open to all locations", enforced="locations_all")
        elif f.type in ("radio", "select", "button_group", "combobox"):
            slot = rules.preferred_location_slot(label)
            if slot:
                pick = rules.pick_preferred_location(f.options, ctx.job_context, slot)
                if pick:
                    return PlannedAction(
                        f.key, "select", pick,
                        f"FORM_ANSWERS: preferred location {slot} = distinct ranked city",
                        enforced="location_rank")
                # optional later slots: leave empty rather than repeating location 1
                return PlannedAction(
                    f.key, "skip", None,
                    f"no distinct option left for preferred location {slot}",
                    enforced="location_rank")
            best = rules.rank_location_option(f.options, ctx.job_context)
            if best:
                return PlannedAction(f.key, "select", best,
                                     "form answer: posted location, else the configured city ranking",
                                     enforced="location_rank")
    return pa



def _enforce_graduation(f: Field, pa: PlannedAction, ctx: Context) -> Optional[PlannedAction]:
    """Override graduation-related fields to match the uploaded resume template. None = leave pa."""
    if f.entry_kind == "experience":
        return None
    year = rules.effective_grad_year(ctx.grad_year_on_resume, ctx.resume_path)
    month, year = rules.grad_month_year(year)
    label = f.label or ""
    planned = f"{pa.value or ''} {pa.reason or ''}"
    why = f"FORM_ANSWERS: graduation matches resume template ({rules.MONTH_NAMES[month]} {year})"
    types_choice = ("radio", "select", "button_group", "combobox")
    types_text = ("text", "textarea", "date")

    yn = rules.standing_yes_no(label, year)
    if yn is not None and f.type in types_choice + ("checkbox",):
        if f.type == "checkbox":
            return PlannedAction(f.key, "check" if yn else "uncheck", None, why, enforced="graduation")
        opt = (rules.positive_option(f.options) if yn else rules.negative_option(f.options)) if f.options else (
            ("Yes" if yn else "No") if f.type == "combobox" else None)
        if opt:
            return PlannedAction(f.key, "select", opt, why, enforced="graduation")

    if rules.is_class_standing_question(label, f.options) and f.type in types_choice + types_text:
        standing = rules.class_standing_for_year(year)
        if f.type in types_text:
            return PlannedAction(f.key, "fill", standing, why, enforced="graduation")
        opt = rules.pick_standing_option(f.options, standing)
        if not opt and f.type == "combobox" and not f.options:
            opt = standing
        if opt:
            return PlannedAction(f.key, "select", opt, why, enforced="graduation")

    if f.type in types_choice and rules.missing_grad_year(label, f.options, planned, year=year, entry_kind=f.entry_kind):
        return PlannedAction(f.key, "pending", None, rules.no_grad_year_pending(year), enforced="grad_year")

    grad_q = rules.is_grad_question(label, f.entry_kind, f.options, planned)
    ft_q = rules.is_fulltime_grad_availability_question(label)
    if not grad_q and not ft_q:
        return None

    if f.type in types_choice and rules.is_grad_month_field(label, f.options, f.entry_kind, planned):
        opt = rules.pick_month_option(f.options, month)
        if not opt and f.type == "combobox" and not f.options:
            opt = rules.MONTH_NAMES[month]
        if opt:
            return PlannedAction(f.key, "select", opt, why, enforced="graduation")
        return PlannedAction(f.key, "pending" if f.required else "skip", None,
                             f"no {rules.MONTH_NAMES[month]} option in graduation month dropdown",
                             enforced="graduation")

    if f.type in types_choice and rules.is_grad_year_field(label, f.options, f.entry_kind, planned):
        opt = rules.pick_year_option(f.options, year)
        if not opt and f.type == "combobox" and not f.options:
            opt = str(year)
        if opt:
            return PlannedAction(f.key, "select", opt, why, enforced="graduation")
        return PlannedAction(f.key, "pending" if f.required else "skip", None,
                             rules.no_grad_year_pending(year), enforced="grad_year")

    if f.type in types_text:
        val = rules.format_grad_for_field(
            month, year, f.placeholder, f.input_type or ("date" if f.type == "date" else ""),
            bool(f.extra.get("date_picker") or f.type == "date"), f.options)
        if f.type == "textarea" or (f.type == "text" and rules.DEGREE_TYPE_DATE_Q.search(label)):
            if rules.DEGREE_TYPE_DATE_Q.search(label):  # 'identify the degree type and expected completion date'
                val = f"Bachelor of Science (BS), expected {rules.MONTH_NAMES[month]} {year}"
        return PlannedAction(f.key, "fill", val, why, enforced="graduation")

    if f.type in types_choice:
        val = rules.format_grad_for_field(
            month, year, f.placeholder, f.input_type, bool(f.extra.get("date_picker")), f.options)
        opts = [o for o in (f.options or []) if o and o.strip()]
        if opts and val not in opts:
            # Tapestry 2026-11-15: options 'May/June 2028' (free text 'May 2028' is not an option) and a Yes/No
            # full-time-availability select that got 'May 2028'. Pick the option naming the month and year;
            # a Yes/No select is not a date field, so keep the planner's answer.
            mname = rules.MONTH_NAMES[month]
            hit = [o for o in opts if str(year) in o and re.search(rf"\b{mname[:3]}", o, re.I)]
            if len(hit) == 1:
                return PlannedAction(f.key, "select", hit[0], why, enforced="graduation")
            if all(re.fullmatch(r"\s*(yes|no|select one|please select|--)\b.*", o, re.I) for o in opts):
                if pa.action == "select" and pa.value in opts:
                    return None
                return PlannedAction(f.key, "pending" if f.required else "skip", None,
                                     "Yes/No question has no valid planned option", enforced="graduation")
            return PlannedAction(f.key, "pending" if f.required else "skip", None,
                                 f"no {mname} {year} option in graduation dropdown", enforced="grad_year")
        action = "select"
        return PlannedAction(f.key, action, val, why, enforced="graduation")
    return None


def _enforce_experience_entry(f: Field, pa: PlannedAction) -> PlannedAction:
    """Experience entry i may only describe EXPERIENCE_ENTRIES[i]; company fields are set in code."""
    entry = rules.experience_entry(f.entry_index if f.entry_index is not None else -1)
    if entry is None:
        if pa.action in ("fill", "select") and f.type in ("text", "textarea"):
            return PlannedAction(f.key, "skip", None, "no experience entry for this index", enforced="experience")
        return pa
    if rules.is_company_label(f.label) and f.type in ("text", "textarea", "combobox"):
        want = entry["company"]
        if f.extra.get("maxlength") and len(want) > f.extra["maxlength"]:
            want = entry["short"]
        if pa.action == "skip" and f.value and not rules.is_forbidden_employer(f.value):
            return pa
        return PlannedAction(f.key, "fill" if f.type != "combobox" else "select", want,
                             f"experience entry {f.entry_index}: {entry['short']}", enforced="experience")
    if f.type == "checkbox" and rules.is_currently_work_label(f.label):
        want = "check" if entry.get("current") else "uncheck"
        return PlannedAction(f.key, want, None, f"experience entry {f.entry_index}: current={bool(entry.get('current'))}",
                             enforced="experience")
    if entry.get("current") and rules.is_end_date_label(f.label) and pa.action in ("fill", "select"):
        return PlannedAction(f.key, "skip", None, f"experience entry {f.entry_index} is current: no end date", enforced="experience")
    if pa.action in ("fill", "select") and rules.is_forbidden_employer(str(pa.value or "")):
        return PlannedAction(f.key, "pending" if f.required else "skip", None,
                             "model used a personal project in an experience entry", enforced="experience")
    return pa


class AnswerPlanner:
    def __init__(self, ctx: Context, client=None):
        self.ctx = ctx
        self.client = client or OpenAIJSONClient()

    @property
    def stats(self):
        return self.client.stats

    def plan(self, snap: Snapshot, attempt: int = 0, history: Optional[list[str]] = None) -> list[PlannedAction]:
        todo = [f for f in snap.fields]
        if not todo:
            return []
        data = self.client.complete_json(build_messages(self.ctx, snap, attempt, history or []))
        return enforce(todo, data.get("actions", []), self.ctx)


def extract_resume_text(pdf_path: str) -> str:
    try:
        from pypdf import PdfReader
        return "\n".join((p.extract_text() or "") for p in PdfReader(pdf_path).pages)[:12000]
    except Exception as e:
        log.warning("could not extract resume text: %s", e)
        return ""
