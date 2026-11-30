"""Aggregate per-job metrics.json files into summary.json + summary.csv (P1 run dashboard input).

    python -m apply.metrics_summary <runs_root> [--out DIR]

Buckets (what the applicant asked to measure):
  self_submitted        SUBMITTED, intervention.kind == "none"
  submitted_with_help   SUBMITTED after the orchestrator stepped in (rerun / manual fix / custom script / the applicant)
  pending_applicant          PENDING / READY_TO_SUBMIT / CAPTCHA / LOGIN_REQUIRED (needs the applicant)
  not_submitted         FAILED / BLOCKED / UNCONFIRMED
"""
from __future__ import annotations

import argparse
import csv
import json
from typing import Optional
from pathlib import Path

PENDING_LIKE = {"PENDING", "READY_TO_SUBMIT", "CAPTCHA", "LOGIN_REQUIRED"}


def bucket(m: dict) -> str:
    out = m.get("outcome", "")
    helped = (m.get("intervention") or {}).get("kind", "none") not in ("none", "", None)
    if out == "SUBMITTED":
        return "submitted_with_help" if helped else "self_submitted"
    if out in PENDING_LIKE:
        return "pending_applicant"
    return "not_submitted"


def _sum_cost(runs: list) -> Optional[float]:
    """Cost over all attempts; a run with no LLM request costs 0 even if older metrics wrote None."""
    total = 0.0
    for r in runs:
        r = r or {}
        c = r.get("est_cost_usd")
        if c is None:
            if int(r.get("llm_requests") or 0) == 0:
                continue
            return None
        total += float(c)
    return round(total, 6)


def collect(root: Path) -> list[dict]:
    rows = []
    for p in sorted(Path(root).rglob("metrics.json")):
        try:
            m = json.loads(p.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            continue
        t = m.get("tokens") or {}
        prev = m.get("previous_runs") or []
        rows.append({
            "run_dir": str(p.parent), "job": (m.get("job") or {}).get("label", ""), "url": m.get("url", ""),
            "outcome": m.get("outcome", ""), "bucket": bucket(m), "reason": (m.get("reason") or "")[:300],
            "intervention": (m.get("intervention") or {}).get("kind", "none"),
            "intervention_note": (m.get("intervention") or {}).get("note", ""),
            "started_at": m.get("started_at", ""), "duration_s": m.get("duration_s", 0),
            "llm_requests": m.get("llm_requests", 0), "input_tokens": t.get("input", 0), "cached_tokens": t.get("cached_input", 0),
            "output_tokens": t.get("output", 0), "est_cost_usd": m.get("est_cost_usd"),
            "pages": m.get("pages_traversed", 0), "attempts": 1 + len(prev),
            "attempts_duration_s": round((m.get("duration_s") or 0) + sum((r or {}).get("duration_s") or 0 for r in prev), 1),
            "attempts_cost_usd": _sum_cost([m] + prev),
            "attempts_llm_requests": sum(int((r or {}).get("llm_requests") or 0) for r in [m] + prev),
            "attempts_input_tokens": sum(int(((r or {}).get("tokens") or {}).get("input") or 0) for r in [m] + prev),
            "attempts_cached_tokens": sum(int(((r or {}).get("tokens") or {}).get("cached_input") or 0) for r in [m] + prev),
            "attempts_output_tokens": sum(int(((r or {}).get("tokens") or {}).get("output") or 0) for r in [m] + prev),
            "pending": "; ".join(f"{x.get('field')}: {x.get('reason')}" for x in m.get("pending_items") or [])[:300],
        })
    return rows


def summarize(rows: list[dict]) -> dict:
    n = len(rows)
    buckets: dict[str, int] = {}
    for r in rows:
        buckets[r["bucket"]] = buckets.get(r["bucket"], 0) + 1
    costs = [r["attempts_cost_usd"] for r in rows]
    durs = sorted(r["attempts_duration_s"] for r in rows)
    return {
        "jobs": n,
        "buckets": buckets,
        "outcomes": {o: sum(1 for r in rows if r["outcome"] == o) for o in sorted({r["outcome"] for r in rows})},
        "total_duration_s": round(sum(durs), 1),
        "median_duration_s": durs[n // 2] if n else 0,
        "total_llm_requests": sum(r["attempts_llm_requests"] for r in rows),
        "total_input_tokens": sum(r["attempts_input_tokens"] for r in rows),
        "total_cached_tokens": sum(r["attempts_cached_tokens"] for r in rows),
        "total_output_tokens": sum(r["attempts_output_tokens"] for r in rows),
        "totals_note": "totals include every attempt (previous_runs); per-job llm_requests/tokens columns are the final run",
        "total_est_cost_usd": round(sum(costs), 4) if costs and all(c is not None for c in costs) else None,
        "jobs_with_intervention": sum(1 for r in rows if r["intervention"] not in ("none", "")),
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("root")
    ap.add_argument("--out", help="output dir (default: root)")
    a = ap.parse_args(argv)
    out = Path(a.out or a.root)
    out.mkdir(parents=True, exist_ok=True)
    rows = collect(Path(a.root))
    summary = summarize(rows)
    (out / "summary.json").write_text(json.dumps({"summary": summary, "jobs": rows}, indent=2, ensure_ascii=False), encoding="utf-8")
    with open(out / "summary.csv", "w", newline="", encoding="utf-8-sig") as fh:
        cols = list(rows[0].keys()) if rows else ["run_dir"]
        w = csv.DictWriter(fh, fieldnames=cols)
        w.writeheader()
        w.writerows(rows)
    print(json.dumps(summary, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
