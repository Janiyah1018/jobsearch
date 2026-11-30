"""Per-job P1 metrics (no behaviour change): metrics.json in each job's run dir, plus cost estimates.

DeepSeek `deepseek-flash` pricing, USD per 1M tokens, from the official page
https://api-docs.deepseek.com/quick_start/pricing (read 2026-11-14 01:30 ET):
    input cache hit  0.003 off-peak / 0.006 peak
    input cache miss 0.15  off-peak / 0.30  peak
    output           0.60  off-peak / 1.20  peak
Peak = 01:00-04:00 and 06:00-10:00 UTC, Monday-Friday (excluding Chinese public holidays, not modelled here);
all other hours, and weekends, are off-peak. deepseek-flash runs in thinking mode by default, so output tokens include
reasoning tokens. Prices can change; update PRICING if the page does.
"""
from __future__ import annotations

import json
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

PRICING_SOURCE = "https://api-docs.deepseek.com/quick_start/pricing (read 2026-11-14 01:30 ET)"
PRICING = {  # model -> {"peak"|"offpeak": (cache_hit, cache_miss, output)} USD per 1M tokens
    "deepseek-flash": {"peak": (0.006, 0.30, 1.20), "offpeak": (0.003, 0.15, 0.60)},
}
INTERVENTION_NONE = {"kind": "none", "note": ""}  # orchestrator sets kind: rerun / manual_fix / custom_script / human


def is_peak(ts_utc: datetime) -> bool:
    if ts_utc.weekday() >= 5:
        return False
    h = ts_utc.hour
    return 1 <= h < 4 or 6 <= h < 10


def request_cost(model: str, prompt_tokens: int, cached_tokens: int, completion_tokens: int,
                 at_epoch: Optional[float] = None) -> Optional[float]:
    """USD for one request, or None when the model has no known price (tokens are still recorded)."""
    table = PRICING.get(model)
    if not table:
        return None
    ts = datetime.fromtimestamp(at_epoch if at_epoch is not None else time.time(), tz=timezone.utc)
    hit, miss, out = table["peak" if is_peak(ts) else "offpeak"]
    miss_tokens = max(0, (prompt_tokens or 0) - (cached_tokens or 0))
    return round(((cached_tokens or 0) * hit + miss_tokens * miss + (completion_tokens or 0) * out) / 1e6, 6)


def _iso(epoch: float) -> str:
    return datetime.fromtimestamp(epoch).astimezone().isoformat(timespec="seconds")


def build(res, started: float, ended: float, llm_stats=None, model: str = "", job: Optional[dict] = None) -> dict:
    """metrics dict for one job from a runner RunResult and the planner's LLMStats."""
    reqs = list(getattr(llm_stats, "requests", []) or [])
    tot = {k: sum(int(r.get(k) or 0) for r in reqs) for k in ("prompt_tokens", "cached_tokens", "completion_tokens")}
    if not reqs and llm_stats is not None:  # clients that do not log per request (tests / fakes)
        tot = {"prompt_tokens": getattr(llm_stats, "prompt_tokens", 0), "cached_tokens": getattr(llm_stats, "cached_tokens", 0),
               "completion_tokens": getattr(llm_stats, "completion_tokens", 0)}
    costs = [r.get("cost_usd") for r in reqs]
    if reqs:
        cost = round(sum(costs), 6) if all(c is not None for c in costs) else None
    else:  # no LLM call at all (e.g. stopped at sign-in): nothing was spent
        cost = 0.0 if not int(getattr(llm_stats, "calls", 0) or 0) else None
    pages = getattr(res, "pages", []) or []
    return {
        "job": job or {},
        "url": getattr(res, "url", ""),
        "started_at": _iso(started),
        "ended_at": _iso(ended),
        "duration_s": round(ended - started, 1),
        "model": model or (reqs[0].get("model") if reqs else ""),
        "llm_requests": len(reqs) if reqs else int(getattr(llm_stats, "calls", 0) or 0),
        "tokens": {"input": tot["prompt_tokens"], "cached_input": tot["cached_tokens"], "output": tot["completion_tokens"],
                   "total": tot["prompt_tokens"] + tot["completion_tokens"]},
        "est_cost_usd": cost,
        "pricing_source": PRICING_SOURCE if cost is not None else "no known price for this model; tokens only",
        "per_request": reqs,
        "outcome": getattr(res, "status", ""),
        "applicant_status": getattr(res, "applicant_status", ""),
        "reason": getattr(res, "reason", ""),
        "pending_items": [{"field": p.get("field"), "reason": p.get("reason"), "required": p.get("required")}
                          for p in (getattr(res, "pending_items", []) or [])],
        "submit_clicked": bool(getattr(res, "submit_clicked", False)),
        "pages_traversed": len(pages),
        "pages": [{"page": p.get("page"), "heading": p.get("heading"), "attempts": p.get("attempts"),
                   "advanced": p.get("advanced"), "final": p.get("final", False)} for p in pages],
        "gate_problems": list(getattr(res, "gate_problems", []) or [])[:20],
        "errors": [str(e)[:400] for e in (getattr(res, "errors", []) or [])][-10:],
        "stuck_fallback": {
            "uses": len(getattr(res, "stuck_fallback", []) or []),
            "advanced": sum(1 for x in (getattr(res, "stuck_fallback", []) or []) if x.get("outcome") == "advanced"),
            "records": list(getattr(res, "stuck_fallback", []) or []),
        },
        "late_advances": sum(1 for p in pages if p.get("late_advance")),
        "intervention": dict(INTERVENTION_NONE),
    }


def write(run_dir: Path, metrics: dict) -> Path:
    """Write <run_dir>/metrics.json. A rerun into the same dir keeps the orchestrator's `intervention` note and
    moves the earlier attempt's summary into `previous_runs`."""
    run_dir = Path(run_dir)
    run_dir.mkdir(parents=True, exist_ok=True)
    path = run_dir / "metrics.json"
    if path.exists():
        try:
            old = json.loads(path.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            old = {}
        if old.get("intervention") and old["intervention"] != INTERVENTION_NONE:
            metrics["intervention"] = old["intervention"]
        prev = old.pop("previous_runs", [])
        old.pop("per_request", None)
        metrics["previous_runs"] = prev + [{k: old.get(k) for k in ("started_at", "ended_at", "duration_s", "llm_requests",
                                                                     "tokens", "est_cost_usd", "outcome", "reason")}] if old else prev
    path.write_text(json.dumps(metrics, indent=2, ensure_ascii=False), encoding="utf-8")
    return path


def set_intervention(run_dir: Path, kind: str, note: str = "") -> None:
    """Orchestrator helper: mark that a person/agent had to step in for this job."""
    path = Path(run_dir) / "metrics.json"
    m = json.loads(path.read_text(encoding="utf-8"))
    m["intervention"] = {"kind": kind, "note": note, "at": datetime.now().astimezone().isoformat(timespec="seconds")}
    path.write_text(json.dumps(m, indent=2, ensure_ascii=False), encoding="utf-8")
