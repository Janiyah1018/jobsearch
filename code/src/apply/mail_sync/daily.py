"""Daily mail status sync (the routine command). Read-only on mail: never sends, labels, moves or deletes.

    bin/apply mail-sync --since-state                      # every account, incremental from .data/state/mail_state.json
    bin/apply mail-sync --since-state --dry-run            # classify + report only; nothing persisted
    bin/apply mail-sync --account old.example@example.com --input msgs.json   # messages an agent fetched itself

Per account: Gmail API via the token file in the secrets dir (config [secrets]); if there is no token file, the
account is reported under `needs_input` with the exact Gmail query, and an agent that can read that mailbox (e.g. a
Gmail connector) saves the messages as JSON and reruns with --input (input adapter, schema in docs/MAIL_SYNC.md).
Rows matched = .data/state/applications.jsonl + pending outbox changes. Proposals become outbox changes
(.data/state/changes/*.jsonl; L status, M note append) — never an Excel write; `bin/apply tracker apply-outbox` on the Mac
does that. Classification: keyword rules cross-checked with the configured LLM (deepseek-flash by default).

Output: one JSON summary on stdout (also .data/runs/mail_sync/summary-<ts>.json) for whichever agent or routine relays it:
counts, `next_round` (OA / Interview / Offer — the only things worth telling the applicant), `review` items, cost, and
`notify` + `message` (Chinese, ready to send; empty when there is nothing worth notifying). Rejections and
confirmations are recorded silently.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Optional
from zoneinfo import ZoneInfo

from apply import config
from apply.mail_sync import accounts, match, state
from apply.mail_sync.pipeline import run_sync
from apply.tracker import mirror, outbox

ET = ZoneInfo("America/New_York")
def default_accounts() -> tuple[str, ...]:
    return accounts.addresses()


ACCOUNTS = default_accounts
NEXT_ROUND = {"oa": "OA", "interview": "面试", "offer": "Offer"}
GMAIL_QUERY = "after:{after} -in:sent -in:drafts -in:trash"
INPUT_FIELDS = ("id", "thread_id", "from", "to", "subject", "date", "snippet", "folder", "body")


def _parse_ts(s: str) -> Optional[datetime]:
    if not s:
        return None
    s = s.strip()
    if len(s) >= 5 and s[-5] in "+-" and s[-3] != ":":   # 2026-11-27T08:55:57-0500
        s = s[:-2] + ":" + s[-2:]
    try:
        dt = datetime.fromisoformat(s)
    except ValueError:
        return None
    return dt if dt.tzinfo else dt.replace(tzinfo=ET)


def since_for(st: dict, account: str) -> tuple[date, str]:
    """Start date for an incremental run: the account's own last_sync, else the global one. Gmail's after: is a
    whole day, so the run re-lists that day; processed message ids keep it idempotent."""
    acct = (st.get("by_account") or {}).get(account) or {}
    ts = acct.get("last_sync") or st.get("last_sync") or ""
    dt = _parse_ts(ts)
    if dt is None:
        return date(2026, 10, 27), "default"
    return dt.astimezone(ET).date(), ts


def gmail_query_for(since: date) -> str:
    return GMAIL_QUERY.format(after=(since - timedelta(days=1)).strftime("%Y/%m/%d"))


def load_input(path: Path, account: str) -> list[dict]:
    """Input adapter: a JSON list of messages (or {"messages": [...]}) fetched by an agent. Untrusted data."""
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    msgs = data.get("messages", []) if isinstance(data, dict) else data
    out = []
    for m in msgs:
        if not isinstance(m, dict) or not m.get("id"):
            continue
        acct = (m.get("account") or account or "").lower()
        if account and acct != account.lower():
            continue
        rec = {k: (m.get(k) or "") for k in INPUT_FIELDS}
        rec["account"] = acct
        rec["folder"] = rec["folder"] or "inbox"
        rec["labels"] = m.get("labels") or []
        out.append(rec)
    return out


def need_bodies(path: Path, account: str) -> dict:
    """Input adapter phase 2: which envelopes (no body yet) are job-mail candidates whose body the agent must read.
    Already-processed ids and clear noise are left out, so an agent reads only a handful of messages."""
    from apply.mail_sync.pipeline import is_candidate, is_clear_noise
    st = state.load(config.path("mail_state"))
    companies = sorted({r["company"] for r in mirror.effective_rows() if r.get("company")})
    recs = load_input(path, account)
    out = {"account": account, "envelopes": len(recs), "processed": 0, "noise": 0, "need_body": [], "have_body": 0}
    for r in recs:
        if state.is_processed(st, r["id"], account):
            out["processed"] += 1
        elif is_clear_noise(r, companies) or not is_candidate(r, companies):
            out["noise"] += 1
        elif r.get("body"):
            out["have_body"] += 1
        else:
            out["need_body"].append({"id": r["id"], "from": r["from"], "subject": r["subject"]})
    return out


def _item(u: dict) -> dict:
    return {"row": u.get("row"), "company": u.get("company"), "title": u.get("title"), "kind": u.get("kind"),
            "old_status": u.get("old_status"), "new_status": u.get("new_status"), "email_date": u.get("email_date"),
            "subject": u.get("subject"), "message_id": u.get("message_id"), "account": u.get("account", "")}


def message_for(next_round: list[dict], next_round_review: list[dict]) -> str:
    if not next_round and not next_round_review:
        return ""
    lines = ["求职邮件同步：有进入下一轮的消息"]
    for i in next_round:
        lines.append(f"- {i['company']} — {i['title']}：{NEXT_ROUND.get(i['kind'], i['kind'])}"
                     f"（{(i.get('email_date') or '')[:10]}，「{(i.get('subject') or '')[:60]}」）")
    for r in next_round_review:
        lines.append(f"- 待确认：{r.get('llm_company') or '?'} 可能是{NEXT_ROUND.get(r.get('category'), r.get('category'))}"
                     f"（「{(r.get('subject') or '')[:60]}」，没对上追踪表的哪一行）")
    return "\n".join(lines)


def run(accounts_: list[str], since_state: bool = True, since: Optional[date] = None, dry_run: bool = False,
        inputs: Optional[dict[str, Path]] = None, client=None, report_dir: Optional[Path] = None) -> dict:
    report_dir = Path(report_dir or config.path("mail_sync_dir"))
    state_path = config.path("mail_state")
    st0 = state.load(state_path)
    eff = mirror.effective_rows()
    rows = match.hydrate_rows(mirror.to_snapshot_rows(eff))
    summary = {"schema": 1, "started_at": datetime.now(ET).isoformat(timespec="seconds"), "dry_run": dry_run,
               "mirror_rows": len(rows), "pending_outbox_before": len(outbox.pending()), "accounts": [],
               "needs_input": [], "next_round": [], "next_round_review": [], "silent": [], "review": [],
               "outbox_enqueued": 0, "cost_usd": 0.0, "llm_requests": 0}
    inputs = inputs or {}
    for acct in accounts_:
        s_date, s_from = (since, "--since") if since and not since_state else since_for(st0, acct)
        a = {"account": acct, "since": s_date.isoformat(), "since_from": s_from}
        prefetched = None
        if acct in inputs:
            prefetched = load_input(inputs[acct], acct)
            a["source"] = f"input:{inputs[acct]}"
        elif accounts.has_token(acct):
            a["source"] = "gmail_api"
        else:
            a["source"] = "none"
            summary["needs_input"].append({
                "account": acct, "reason": f"no token file ({accounts.token_path(acct)})",
                "gmail_query": gmail_query_for(s_date),
                "how": "read-only: search that mailbox with gmail_query, save the envelopes as a JSON list of "
                       "{id, thread_id, from, to, subject, date (ISO), snippet, folder, body:''}; "
                       f"`bin/apply mail-sync --account {acct} --input <file> --need-bodies` lists the few ids whose "
                       "body to read and fill in; then rerun without --need-bodies (docs/MAIL_SYNC.md)"})
            st1 = state.load(state_path)
            if not dry_run and not ((st1.get("by_account") or {}).get(acct) or {}).get("last_sync"):
                # keep this account's start point while other accounts advance the global last_sync
                st1.setdefault("by_account", {}).setdefault(acct, {"processed_message_ids": []})["last_sync"] = \
                    st0.get("last_sync")
                state.save(st1, state_path, last_sync=False)
            summary["accounts"].append(a)
            continue
        rep = run_sync(account=acct, since=s_date, state_path=state_path, dry_run=dry_run, client=client,
                       prefetched=prefetched, report_dir=report_dir, rows_override=rows, save_dry_state=False)
        writes = [dict(u, account=acct) for u in rep.get("writes") or []]
        a.update(scanned=rep["emails_scanned"], skipped_processed=rep["emails_skipped_processed"],
                 noise=rep["emails_noise_dropped"], classified=rep["emails_classified"], proposals=len(writes),
                 reviews=len(rep.get("reviews") or []), report=rep.get("report_path"))
        for u in writes:
            (summary["next_round"] if u.get("kind") in NEXT_ROUND else summary["silent"]).append(_item(u))
        for r in rep.get("reviews") or []:
            r = dict(r, account=acct)
            (summary["next_round_review"] if r.get("category") in NEXT_ROUND else summary["review"]).append(
                {k: r.get(k) for k in ("account", "message_id", "from", "subject", "date", "category", "confidence",
                                       "reason", "llm_company", "llm_title", "candidates")})
        cost = rep.get("cost") or {}
        summary["llm_requests"] += int(cost.get("llm_requests") or 0)
        summary["cost_usd"] = None if cost.get("est_cost_usd") is None or summary["cost_usd"] is None else \
            round(summary["cost_usd"] + float(cost["est_cost_usd"]), 6)
        changes = [c for u in writes for c in outbox.changes_from_update(u, f"mail_sync:{acct}:{u.get('message_id') or u.get('kind')}")]
        a["changes"] = len(changes)
        if not dry_run:
            summary["outbox_enqueued"] += len(outbox.enqueue(changes))
            st1 = state.load(state_path)
            st1.setdefault("by_account", {}).setdefault(acct, {"processed_message_ids": []})["last_sync"] = \
                datetime.now(ET).strftime("%Y-%m-%dT%H:%M:%S%z")
            state.save(st1, state_path, last_sync=False)
        else:
            a["would_enqueue"] = [{k: c[k] for k in ("key", "field", "old", "new", "kind")} for c in changes]
        rows = match.hydrate_rows(mirror.to_snapshot_rows(mirror.effective_rows(eff, [c for c in changes])))
        summary["accounts"].append(a)
    summary["notify"] = bool(summary["next_round"] or summary["next_round_review"])
    summary["message"] = message_for(summary["next_round"], summary["next_round_review"])
    summary["counts"] = {"next_round": len(summary["next_round"]), "next_round_review": len(summary["next_round_review"]),
                         "silent": len(summary["silent"]), "review": len(summary["review"]),
                         "needs_input": len(summary["needs_input"])}
    summary["ended_at"] = datetime.now(ET).isoformat(timespec="seconds")
    report_dir.mkdir(parents=True, exist_ok=True)
    out = report_dir / f"summary-{'dry-' if dry_run else ''}{datetime.now(ET).strftime('%Y%m%d-%H%M%S')}.json"
    out.write_text(json.dumps(summary, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    summary["summary_path"] = str(out)
    return summary


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="bin/apply mail-sync", description=__doc__.split("\n\n")[0])
    ap.add_argument("--since-state", action="store_true", help="incremental from .data/state/mail_state.json (default)")
    ap.add_argument("--since", default="", help="YYYY-MM-DD instead of the state (re-lists; processed ids still skipped)")
    ap.add_argument("--account", default="all", help="all (default) or one address from me/mail.toml")
    ap.add_argument("--input", default="", help="JSON messages fetched by an agent for --account (input adapter)")
    ap.add_argument("--dry-run", action="store_true", help="classify and report only; no outbox, no state change")
    ap.add_argument("--need-bodies", action="store_true", help="with --input: list candidate ids whose body to fetch")
    a = ap.parse_args(argv)
    accts = list(default_accounts()) if a.account == "all" else [a.account.lower()]
    if a.input and a.account == "all":
        ap.error("--input needs --account <address>")
    if a.need_bodies:
        if not a.input:
            ap.error("--need-bodies needs --input and --account")
        print(json.dumps(need_bodies(Path(a.input), accts[0]), ensure_ascii=False, indent=1))
        return 0
    since = date.fromisoformat(a.since) if a.since else None
    import contextlib
    with contextlib.redirect_stdout(sys.stderr):  # progress lines -> stderr; stdout is only the summary JSON
        res = run(accts, since_state=not since, since=since, dry_run=a.dry_run,
                  inputs={accts[0]: Path(a.input)} if a.input else None)
    print(json.dumps(res, ensure_ascii=False, indent=1, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())
