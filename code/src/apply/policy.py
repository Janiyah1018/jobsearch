"""Selection policy loaded from ``me/filters.toml``.

Title include/exclude, role-family patterns, city weights, company caps, rank weights,
batch size, and eligibility *actions* live here. JD-language detectors that are not
applicant-specific stay next to the stage that uses them, but they ask this module
what to do with a hit (ineligible / flag / pending / ignore) instead of hardcoding a person.

Scraper prefilter, P2 prefilter, and the P2 eligibility title check all call ``title_keep``
so those three cannot drift.
"""
from __future__ import annotations

import re
from functools import lru_cache

from .applicant import load


def _filters() -> dict:
    return load().filters


@lru_cache(maxsize=1)
def _title_rx() -> tuple[re.Pattern, re.Pattern]:
    title = (_filters().get("p2") or {}).get("title") or {}
    return re.compile(title["include"], re.I), re.compile(title["exclude"], re.I)


def title_relevant(title: str) -> bool:
    inc, _exc = _title_rx()
    return bool(inc.search(title or ""))


def title_excluded(title: str) -> bool:
    _inc, exc = _title_rx()
    return bool(exc.search(title or ""))


def title_keep(title: str) -> bool:
    """True when the title is in a configured family and not on the exclude list."""
    return title_relevant(title) and not title_excluded(title)


def action(key: str) -> str:
    """Eligibility action for a detector: ineligible, flag, pending, or ignore."""
    actions = load().eligibility_actions
    value = str(actions.get(key) or "").strip().lower()
    if value not in {"ineligible", "flag", "pending", "ignore"}:
        from .applicant import ConfigError
        raise ConfigError(f"p2.eligibility.{key}", "G5", "filters.toml", f"must be ineligible|flag|pending|ignore, got {value!r}")
    return value


def non_summer_mode() -> str:
    return str(((_filters().get("p2") or {}).get("season") or {}).get("non_summer") or "ineligible")


def non_summer_cities() -> list[str]:
    season = ((_filters().get("p2") or {}).get("season") or {})
    return [str(c) for c in (season.get("non_summer_cities") or []) if str(c).strip()]


def season_target() -> str:
    return str(((_filters().get("p2") or {}).get("season") or {}).get("target") or "")


def grad_policy() -> dict:
    return dict(((_filters().get("p2") or {}).get("grad") or {}))


def location_rows() -> list[dict]:
    return list((((_filters().get("p2") or {}).get("location") or {}).get("cities") or []))


def location_order() -> list[tuple[str, str]]:
    return [(str(c["name"]), str(c["pattern"])) for c in location_rows()]


def location_scores() -> dict[str, float]:
    loc = ((_filters().get("p2") or {}).get("location") or {})
    scores = {str(c["name"]): float(c["weight"]) for c in location_rows()}
    scores["Remote"] = float(loc.get("remote_weight", 0.25))
    scores["other"] = float(loc.get("other_weight", 0.10))
    return scores


def remote_counts_as_us() -> bool:
    loc = ((_filters().get("p2") or {}).get("location") or {})
    return bool(loc.get("remote_counts_as_us", False))


def company_caps() -> dict[str, tuple[int, int]]:
    caps = ((_filters().get("p2") or {}).get("caps") or {})
    out = {}
    for row in caps.get("overrides") or []:
        out[str(row["company"]).lower()] = (int(row["max"]), int(row.get("window_days") or caps.get("window_days") or 90))
    return out


def default_cap() -> tuple[int, int]:
    caps = ((_filters().get("p2") or {}).get("caps") or {})
    return int(caps.get("per_company", 2)), int(caps.get("window_days", 90))


def blacklist() -> list[str]:
    caps = ((_filters().get("p2") or {}).get("caps") or {})
    return [str(x).lower() for x in (caps.get("blacklist") or [])]


def rank_weights() -> dict[str, float]:
    rank = ((_filters().get("p2") or {}).get("rank") or {})
    return {
        "keyword": float(rank.get("keyword", 0.50)),
        "tfidf": float(rank.get("tfidf", 0.20)),
        "grad_year": float(rank.get("grad_year", 0.10)),
        "location": float(rank.get("location", 0.10)),
        "platform": float(rank.get("platform", 0.05)),
        "freshness": float(rank.get("freshness", 0.05)),
    }


def freshness_horizon_days() -> int:
    rank = ((_filters().get("p2") or {}).get("rank") or {})
    return int(rank.get("freshness_horizon_days", 45))


def batch() -> dict:
    return dict(((_filters().get("p2") or {}).get("batch") or {}))


def direction_rules() -> list[dict]:
    d = ((_filters().get("p2") or {}).get("directions") or {})
    return list(d.get("rules") or [])


def default_direction() -> tuple[str, str]:
    d = ((_filters().get("p2") or {}).get("directions") or {})
    return str(d.get("default") or "SWE"), str(d.get("default_reason") or "default direction")


def jd_min_hits() -> int:
    d = ((_filters().get("p2") or {}).get("directions") or {})
    return int(d.get("jd_min_hits", 3))


def clear_caches() -> None:
    _title_rx.cache_clear()
