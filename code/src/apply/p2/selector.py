"""Direction + resume-template selection and the needs_tailoring decision (no tailoring here: that is P3).

Templates are defined in ``$JOBAPPLY_HOME/me/templates.toml``. Direction patterns are in
``me/filters.toml``. Tailored resumes are whatever folders exist under ``resumes/tailored/``.
"""
from __future__ import annotations

import re
from pathlib import Path

from .. import templates as _tpl


def _triple(t) -> tuple[str, str, str]:
    return str(t.pdf), str(t.docx or ""), str(t.tailored_dir)


def _load_maps() -> tuple[dict, dict]:
    manifest = _tpl.manifest()
    templates = {d: _triple(_tpl.for_direction(d)) for d in (manifest.get("default_for_direction") or {})}
    swe = {}
    for year, _key in (manifest.get("swe_by_grad_year") or {}).items():
        swe[int(year)] = _triple(_tpl.for_direction("SWE", int(year)))
    return templates, swe


TEMPLATES, SWE_TEMPLATES = _load_maps()


def tailored_companies(direc: str) -> list[str]:
    d = Path(TEMPLATES[direc][2]) if direc in TEMPLATES else None
    if d and d.is_dir():
        return sorted(p.name for p in d.iterdir() if p.is_dir())
    return []


TAILORED = {d: tailored_companies(d) for d in TEMPLATES}


def direction(title: str, jd: str = "") -> tuple[str, str]:
    """Classify a posting using filters [p2.directions].rules, in order, then JD hit counts."""
    from .. import policy
    t = title or ""
    rules = policy.direction_rules()
    for rule in rules:
        pat = rule.get("title") or ""
        if not pat or not re.search(pat, t, re.I):
            continue
        unless = rule.get("title_unless") or ""
        if unless and re.search(unless, t, re.I):
            continue
        return str(rule["direction"]), str(rule.get("reason") or rule["direction"])
    head = (jd or "")[:4000]
    counts = []
    for rule in rules:
        if not rule.get("jd"):
            continue
        n = len(re.findall(rule.get("title") or "", head, re.I))
        counts.append((n, str(rule["direction"])))
    if counts and max(c[0] for c in counts) >= policy.jd_min_hits():
        _n, name = max(counts)
        return name, f"JD mentions ({name}) most often"
    return policy.default_direction()


def _default_grad_year() -> int:
    from ..applicant import load
    return load().grad_year


def resume_grad_year(direc: str, title: str, jd: str = "") -> tuple[int, str]:
    """Which graduation year the uploaded template should show.

    Non-SWE directions use the profile's graduation year. SWE uses a later template from
    ``swe_by_grad_year`` when the JD matches a boosted year or a sophomore program.
    """
    default = _default_grad_year()
    if direc != "SWE" or not SWE_TEMPLATES:
        return default, f"{direc} uses the default template"
    from . import eligibility
    from .. import policy
    st, _, why = eligibility.grad_year_fit(title, jd)
    boost_years = sorted(int(y) for y in (policy.grad_policy().get("boost_years") or []))
    if st == eligibility.ELIGIBLE and boost_years and (
        any(why.startswith(str(y)) for y in boost_years) or "sophomore" in why.lower()
    ):
        year = boost_years[-1]
        if year in SWE_TEMPLATES:
            return year, f"JD allows sophomores / {year} graduates"
    if default in SWE_TEMPLATES:
        if st == eligibility.ELIGIBLE and (
            why.startswith("accepts") or re.search(r"\bjunior", f"{title or ''} {jd or ''}", re.I)
        ):
            return default, f"JD asks for juniors or the class of {default}"
        return default, f"class year unspecified; default {default} SWE template"
    return default, f"default {default}"


def grad_year_from_pdf(path: str) -> int:
    """Graduation year of a mother template, from me/templates.toml. Unknown files use the profile year."""
    default = _default_grad_year()
    if not path:
        return default
    t = _tpl.for_pdf(path)
    if t is not None:
        return t.grad_year
    return default


def choose_template(direc: str, title: str, jd: str = "") -> tuple[str, str, int, str, str]:
    """Return (pdf, docx, grad_year_on_resume, reason, text_key). text_key indexes --resume-text JSON."""
    year, why = resume_grad_year(direc, title, jd)
    if direc == "SWE":
        pdf, docx, _ = SWE_TEMPLATES[year]
        key = f"SWE_{year}"
    else:
        pdf, docx, _ = TEMPLATES[direc]
        key = direc
    return pdf, docx, year, why, key


def tailored_version_for(company: str, direc: str) -> str:
    c = re.sub(r"[^a-z0-9]", "", (company or "").lower())
    for name in TAILORED.get(direc, []):
        if c and re.sub(r"[^a-z0-9]", "", name.lower()) == c:
            return str(Path(TEMPLATES[direc][2]) / name)
    return ""


def needs_tailoring(fit: dict, company: str, direc: str, threshold: float = 0.6) -> tuple[bool, str]:
    """True only when tailoring could truthfully raise the match: JD hard skills that ALL_INFO has evidence for
    but the template text does not show, or a low score with such gaps."""
    prior = tailored_version_for(company, direc)
    gaps = fit.get("evidence_gaps", [])
    if prior:
        return False, f"company-tailored version already exists: {prior} (reuse after checking it fits this role)"
    if len(gaps) >= 3 or (gaps and fit.get("score", 1) < threshold):
        return True, f"template misses JD skills the profile has evidence for: {', '.join(gaps[:8])}"
    if fit.get("score", 1) < threshold * 0.6:
        return False, "low fit but no truthful gaps to add; tailoring would not help (consider skipping)"
    return False, "template already covers the JD's core skills (small pivot only)"
