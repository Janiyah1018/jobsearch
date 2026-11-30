import json
from datetime import datetime, timezone
from types import SimpleNamespace

from apply import metrics, metrics_summary, rules
from apply.answer_planner import LLMStats


def _res(status, **kw):
    r = SimpleNamespace(url="https://x/job", status=status, applicant_status=rules.map_status(status), reason=kw.get("reason", ""),
                        pending_items=kw.get("pending", []), submit_clicked=status == rules.SUBMITTED,
                        pages=[{"page": 1, "heading": "Apply", "attempts": 1, "advanced": True}])
    return r


def _stats(n=2):
    s = LLMStats(backend="deepseek")
    for i in range(n):
        s.requests.append({"model": "deepseek-flash", "prompt_tokens": 1000, "cached_tokens": 400, "completion_tokens": 200,
                           "cost_usd": metrics.request_cost("deepseek-flash", 1000, 400, 200, 0)})
    return s


def test_peak_and_offpeak_pricing():
    sat = datetime(2026, 11, 14, 7, tzinfo=timezone.utc).timestamp()   # Saturday: off-peak all day
    mon = datetime(2026, 11, 16, 7, tzinfo=timezone.utc).timestamp()   # Monday 07:00 UTC: peak
    off = metrics.request_cost("deepseek-flash", 1_000_000, 0, 0, sat)
    peak = metrics.request_cost("deepseek-flash", 1_000_000, 0, 0, mon)
    assert off == 0.15 and peak == 0.30
    assert metrics.request_cost("unknown-model", 10, 0, 10) is None


def test_metrics_written_and_intervention_kept_across_rerun(tmp_path):
    m = metrics.build(_res(rules.PENDING, reason="AI-use question"), 100.0, 160.0, _stats(), "deepseek-flash", {"label": "Acme - SWE"})
    metrics.write(tmp_path, m)
    d = json.loads((tmp_path / "metrics.json").read_text())
    assert d["duration_s"] == 60.0 and d["llm_requests"] == 2 and d["tokens"]["input"] == 2000 and d["tokens"]["output"] == 400
    assert d["est_cost_usd"] is not None and d["intervention"]["kind"] == "none" and d["outcome"] == "PENDING"
    metrics.set_intervention(tmp_path, "rerun", "re-ran after VPS error")
    metrics.write(tmp_path, metrics.build(_res(rules.SUBMITTED), 200.0, 230.0, _stats(1), "deepseek-flash"))
    d = json.loads((tmp_path / "metrics.json").read_text())
    assert d["intervention"]["kind"] == "rerun" and len(d["previous_runs"]) == 1 and d["outcome"] == "SUBMITTED"


def test_summary_buckets(tmp_path):
    for name, st, iv in (("a", rules.SUBMITTED, None), ("b", rules.SUBMITTED, "manual_fix"), ("c", rules.PENDING, None),
                         ("d", rules.UNCONFIRMED, None)):
        metrics.write(tmp_path / name, metrics.build(_res(st), 0.0, 10.0, _stats(1), "deepseek-flash"))
        if iv:
            metrics.set_intervention(tmp_path / name, iv)
    assert metrics_summary.main([str(tmp_path)]) == 0
    s = json.loads((tmp_path / "summary.json").read_text())["summary"]
    assert s["buckets"] == {"self_submitted": 1, "submitted_with_help": 1, "pending_applicant": 1, "not_submitted": 1}
    assert s["total_llm_requests"] == 4 and (tmp_path / "summary.csv").exists()


def test_attempt_totals_treat_no_llm_runs_as_free():
    from apply.metrics_summary import _sum_cost
    assert _sum_cost([{"est_cost_usd": 0.002, "llm_requests": 1}, {"est_cost_usd": None, "llm_requests": 0}]) == 0.002
    assert _sum_cost([{"est_cost_usd": None, "llm_requests": 2}]) is None
