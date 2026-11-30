"""End-to-end mail status sync: list, filter, classify, match, propose, optionally write Excel."""
from __future__ import annotations

import argparse
import json
import os
import time
from datetime import date, datetime
from pathlib import Path
from typing import Optional
from zoneinfo import ZoneInfo

from apply import config

from apply.answer_planner import OpenAIJSONClient
from apply.mail_sync import accounts, classify, gmail, match, propose, snapshot, state
from apply.mail_sync.accounts import primary

ET = ZoneInfo("America/New_York")
DEFAULT_SINCE = date(2026, 10, 27)
DEFAULT_STATE = config.path("mail_state")
DEFAULT_REPORT_DIR = config.path("mail_sync_dir")


def mentions_any_company(rec: dict, companies: list[str]) -> bool:
    return any(match.mentions_company(match.text_of(rec), c) for c in companies)


def strong_any_company(rec: dict, companies: list[str]) -> bool:
    job = classify.has_job_context(rec)
    return any(match.strong_company_mention(rec, c, job_context=job) for c in companies)


def is_clear_noise(rec: dict, companies: list[str]) -> bool:
    if classify.is_verification_code(rec):
        return True
    # Campus / list mail is noise unless a tracker company is named strongly
    # (From/Subject, or body + job context). "Snow Strippers" is not Strip.
    if classify.is_campus_or_bulk_sender(rec) and not strong_any_company(rec, companies):
        return True
    hit = strong_any_company(rec, companies)
    if classify.is_newsletter_without_company(rec, hit):
        return True
    return False


def is_candidate(rec: dict, companies: list[str]) -> bool:
    if is_clear_noise(rec, companies):
        return False
    return mentions_any_company(rec, companies) or classify.has_hiring_words(rec)


def cost_summary(client) -> dict:
    stats = getattr(client, "stats", None)
    reqs = list(getattr(stats, "requests", []) or [])
    tokens = {
        "input": sum(int(r.get("prompt_tokens") or 0) for r in reqs),
        "cached_input": sum(int(r.get("cached_tokens") or 0) for r in reqs),
        "output": sum(int(r.get("completion_tokens") or 0) for r in reqs),
    }
    tokens["total"] = tokens["input"] + tokens["output"]
    costs = [r.get("cost_usd") for r in reqs]
    cost = round(sum(c or 0 for c in costs), 6) if reqs else 0.0
    if reqs and any(c is None for c in costs):
        cost = None
    return {
        "model": getattr(client, "model", "") or "",
        "llm_requests": len(reqs),
        "tokens": tokens,
        "est_cost_usd": cost,
        "pricing_source": "https://api-docs.deepseek.com/quick_start/pricing (read 2026-11-14 01:30 ET)",
        "per_request": reqs,
    }


def process_messages(messages: list[dict], rows: list[dict], client, companies: list[str]) -> dict:
    """Classify + match already-fetched candidate messages (full body preferred)."""
    writes, reviews, skips = [], [], []
    classified = 0
    for rec in messages:
        rule = classify.rule_classify(rec)
        try:
            llm = classify.classify_with_llm(client, rec, companies)
        except Exception as e:
            llm = {"category": "other", "confidence": "low", "company": "", "job_title": "", "req_id": "", "evidence": str(e)[:160]}
        decided = classify.reconcile(rule, llm)
        classified += 1
        rec["classification"] = decided
        m = match.match_row(rec, rows, decided)
        rec["match"] = m
        decision = propose.propose_for_email(rec, decided, m)
        rec["decision"] = decision
        if decision["action"] == "write":
            writes.append(decision["update"])
        elif decision["action"] == "review":
            reviews.append(decision["review"])
        else:
            skips.append({"id": rec.get("id"), "subject": rec.get("subject"), "reason": decision.get("reason")})
    return {"writes": writes, "reviews": reviews, "skips": skips, "classified": classified}


PILOT_HINTS = (
    # Known messages used to vet classification before a full write.
    ("coinbase", "update on your coinbase", "rejection"),
    ("sigma computing", "important information about your application to sigma", "rejection"),
    ("genius ai", "update on your application to", "rejection"),
    ("amazon", "thank you for applying to amazon", "confirmation"),
    ("salesforce", "summer 2027 intern - applied ai strategy", "confirmation"),
    ("salesforce", "summer 2027 intern - ai research incubator", "confirmation"),
)


def is_pilot_target(rec: dict) -> bool:
    blob = f"{rec.get('from') or ''} {rec.get('subject') or ''}".lower()
    return any(h[0] in blob and h[1] in blob for h in PILOT_HINTS) or any(
        h[1] in (rec.get("subject") or "").lower() for h in PILOT_HINTS
    )


def expected_pilot_category(rec: dict) -> Optional[str]:
    subj = (rec.get("subject") or "").lower()
    for company, needle, cat in PILOT_HINTS:
        if needle in subj or (company in subj and needle.split()[0] in subj):
            # Salesforce confirmations share "great news! we’ve received your application"
            if company == "salesforce" and "received your application" in subj and needle.split("-")[-1].strip()[:10] in subj:
                return cat
            if needle in subj:
                return cat
    subj_from = f"{rec.get('from') or ''} {subj}".lower()
    if "coinbase" in subj_from and "update on your" in subj:
        return "rejection"
    if "sigma" in subj_from and "important information" in subj:
        return "rejection"
    if "genius" in subj_from and "update on your application" in subj:
        return "rejection"
    if "amazon" in subj_from and "thank you for applying" in subj:
        return "confirmation"
    if "salesforce" in subj_from and "received your application" in subj:
        return "confirmation"
    return None


def run_sync(
    account: str = "",
    since: date = DEFAULT_SINCE,
    tracker_path: Optional[Path] = None,
    state_path: Path = DEFAULT_STATE,
    dry_run: bool = True,
    pilot: bool = False,
    write_excel: bool = False,
    client=None,
    prefetched: Optional[list[dict]] = None,
    skip_processed: bool = True,
    include_normalize: bool = True,
    report_dir: Path = DEFAULT_REPORT_DIR,
    query: Optional[str] = None,
    rows_override: Optional[list[dict]] = None,
    save_dry_state: bool = True,
) -> dict:
    """rows_override: matcher rows (match.hydrate_rows output), e.g. the tracker mirror + pending outbox; when given,
    tracker_path is ignored and nothing is refreshed from Excel (the overlay already reflects queued changes)."""
    if not account:
        account = primary()
    started = time.time()
    st = state.load(state_path)
    rows = []
    snapshot_refreshed = False
    if rows_override is not None:
        rows = rows_override
        snapshot_refreshed = True
    elif tracker_path:
        tracker_path = Path(tracker_path)
        if tracker_path.suffix.lower() == ".json":
            snapshot_refreshed = snapshot.try_refresh(tracker_path)
            rows = match.hydrate_rows(json.loads(tracker_path.read_text(encoding="utf-8")))
        else:
            rows = match.load_open_rows(tracker_path)
            snapshot_refreshed = True
    companies = []
    seen = set()
    for r in rows:
        k = r["company"]
        if k and k.lower() not in seen:
            companies.append(k)
            seen.add(k.lower())

    scanned = fetched = 0
    noise_dropped = 0
    processed_skip = 0
    envelopes: list[dict] = []
    candidates: list[dict] = []
    used_client = client
    own_client = False

    if prefetched is not None:
        envelopes = list(prefetched)
        scanned = len(envelopes)
        for rec in envelopes:
            rec.setdefault("account", account)
            if skip_processed and state.is_processed(st, rec.get("id") or "", account):
                processed_skip += 1
                continue
            if is_clear_noise(rec, companies):
                noise_dropped += 1
                state.mark(st, [rec["id"]], account)
                continue
            if is_candidate(rec, companies) or rec.get("body"):
                if not rec.get("body"):
                    # prefetched metadata-only: still a candidate if caller left body empty
                    candidates.append(rec)
                else:
                    candidates.append(rec)
        fetched = sum(1 for c in candidates if c.get("body"))
    else:
        tok = gmail.access_token(account)
        prof = gmail.profile(account, tok)
        if prof.get("emailAddress") and prof["emailAddress"].lower() != account.lower():
            raise RuntimeError(f"token account {prof.get('emailAddress')} does not match requested {account}")
        list_q = query
        if list_q is None and pilot:
            list_q = (
                "after:{after} -in:sent -in:drafts -in:trash "
                "(subject:Coinbase OR subject:Sigma OR subject:Genius OR "
                "subject:Amazon OR subject:Salesforce OR from:coinbase.com "
                "OR from:mail.amazon.jobs OR from:myworkday.com OR from:ashbyhq.com)"
            )
            from datetime import timedelta
            list_q = list_q.format(after=(since - timedelta(days=1)).strftime("%Y/%m/%d"))
        ids = gmail.list_message_ids(tok, since=since, query=list_q)
        scanned = len(ids)
        print(f"listed {scanned} message ids for {account}", flush=True)
        if skip_processed:
            new_ids = [i for i in ids if not state.is_processed(st, i, account)]
            processed_skip = scanned - len(new_ids)
        else:
            new_ids = ids
        def _p(done, n, label="metadata"):
            if done == n or done % 100 == 0:
                print(f"{label} {done}/{n}", flush=True)
        envelopes = gmail.fetch_metadata_many(tok, new_ids, progress=lambda d,n: _p(d,n,"metadata"))
        maybe = []
        for rec in envelopes:
            rec["account"] = account
            if is_clear_noise(rec, companies):
                noise_dropped += 1
                state.mark(st, [rec["id"]], account)
                continue
            if is_candidate(rec, companies):
                maybe.append(rec)
        print(f"candidates after metadata filter: {len(maybe)} (noise_dropped={noise_dropped})", flush=True)
        candidates = gmail.fetch_bodies(tok, maybe, progress=lambda d,n: _p(d,n,"bodies"))
        fetched = len(candidates)

    if pilot:
        candidates = [c for c in candidates if is_pilot_target(c) or expected_pilot_category(c)]

    if used_client is None:
        used_client = OpenAIJSONClient()
        own_client = True  # noqa: F841 — documents that we constructed it

    print(f"classifying {len(candidates)} candidates", flush=True)
    result = process_messages(candidates, rows, used_client, companies)
    print(f"classified {result['classified']} writes={len(result['writes'])} reviews={len(result['reviews'])}", flush=True)
    writes = result["writes"]
    reviews = result["reviews"]

    normalize = propose.legacy_normalize_updates(rows) if include_normalize and not pilot else []
    # Don't let a later email write get overwritten by a bare normalize; merge per row.
    merged = propose.merge_row_updates(normalize + writes)
    stale_dropped: list[dict] = []
    if not snapshot_refreshed:
        merged, stale_dropped = snapshot.drop_already_applied(
            merged, rows, report_dir=report_dir, state_path=state_path,
        )

    # Offer flags
    offers = [u for u in merged if u.get("new_status") == "Offer" or u.get("kind") == "offer"]

    # Message IDs to mark: every candidate we classified, plus dropped noise already marked.
    classified_ids = [c.get("id") for c in candidates if c.get("id")]

    cost = cost_summary(used_client)
    ended = time.time()
    report = {
        "account": account,
        "since": since.isoformat(),
        "started_at": datetime.fromtimestamp(started, ET).isoformat(timespec="seconds"),
        "ended_at": datetime.fromtimestamp(ended, ET).isoformat(timespec="seconds"),
        "duration_s": round(ended - started, 1),
        "pilot": pilot,
        "dry_run": dry_run,
        "emails_scanned": scanned,
        "emails_skipped_processed": processed_skip,
        "emails_noise_dropped": noise_dropped,
        "emails_fetched": fetched,
        "emails_classified": result["classified"],
        "writes": merged,
        "writes_from_email": writes,
        "normalize": normalize,
        "reviews": reviews,
        "skips": result["skips"],
        "offers": offers,
        "pilot_checks": [],
        "cost": cost,
        "excel_written": False,
        "excel_pending": False,
        "snapshot_refreshed": snapshot_refreshed,
        "stale_dropped": stale_dropped,
    }

    if pilot:
        checks = []
        ok = True
        for rec in candidates:
            expect = expected_pilot_category(rec)
            got = (rec.get("classification") or {}).get("final")
            writeable = (rec.get("classification") or {}).get("writeable")
            item = {
                "id": rec.get("id"),
                "subject": rec.get("subject"),
                "folder": rec.get("folder"),
                "expected": expect,
                "got": got,
                "writeable": writeable,
                "rule": (rec.get("classification") or {}).get("rule"),
                "match": (rec.get("match") or {}).get("kind"),
                "match_row": ((rec.get("match") or {}).get("row") or {}).get("row") if (rec.get("match") or {}).get("row") else None,
                "ok": bool(expect and got == expect and writeable),
            }
            if expect and not item["ok"]:
                ok = False
            checks.append(item)
        report["pilot_checks"] = checks
        report["pilot_ok"] = ok and len(checks) >= 1

    report_dir = Path(report_dir)
    report_dir.mkdir(parents=True, exist_ok=True)
    tag = "pilot" if pilot else "full"
    out_path = report_dir / f"{tag}-{account.split('@')[0]}-{datetime.now(ET).strftime('%Y%m%d-%H%M%S')}.json"
    # Don't persist the huge per_request list twice; keep it in cost.
    out_path.write_text(json.dumps(report, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    report["report_path"] = str(out_path)

    # Persist processed IDs even on dry_run for noise, but NOT for classified candidates
    # on a failed pilot (so we can rerun). On a successful full dry_run we still wait
    # until a write (or explicit mark) so a rerun can still produce the same proposals.
    # Noise IDs were already marked in-memory; save them so we don't refetch codes.
    if not dry_run:
        state.mark(st, classified_ids, account)
        state.save(st, state_path)
        report["state_path"] = str(state_path)
    elif save_dry_state:
        # Keep noise marks if we already stamped them; save a dry-run copy next to the report.
        dry_state = report_dir / f"state-dry-{tag}-{account.split('@')[0]}.json"
        state.save(st, dry_state, last_sync=False)
        report["state_path_dry"] = str(dry_state)

    if write_excel and not dry_run and merged:
        report["excel_pending"] = True  # caller writes on the PC and sets excel_written
        report["changeset_path"] = str(report_dir / f"changeset-{datetime.now(ET).strftime('%Y%m%d-%H%M%S')}.json")
        Path(report["changeset_path"]).write_text(
            json.dumps({"changes": merged, "account": account}, indent=2, ensure_ascii=False, default=str),
            encoding="utf-8",
        )
    return report


def main(argv: Optional[list[str]] = None) -> int:
    p = argparse.ArgumentParser(description="Sync application status from Gmail into the tracker (read-only on mail).")
    p.add_argument("--account", default="")
    p.add_argument("--since", default=DEFAULT_SINCE.isoformat())
    p.add_argument("--tracker", default=str(config.path("tracker_snapshot")))
    p.add_argument("--refresh-from-excel", default="", help="Refresh the JSON snapshot from this xlsx first (default: live PC path if present).")
    p.add_argument("--query", default="")
    p.add_argument("--pilot", action="store_true")
    p.add_argument("--write", action="store_true", help="Mark IDs processed and emit a changeset (Excel write is separate).")
    p.add_argument("--dry-run", action="store_true", default=None)
    args = p.parse_args(argv)
    since = date.fromisoformat(args.since)
    dry = True if args.dry_run or not args.write else False
    if args.write:
        dry = False
    tracker = Path(args.tracker) if args.tracker else None
    if args.refresh_from_excel:
        os.environ["APPLY_LIVE_TRACKER"] = args.refresh_from_excel
    report = run_sync(
        account=args.account,
        since=since,
        tracker_path=tracker,
        dry_run=dry,
        pilot=args.pilot,
        write_excel=args.write and not dry,
        query=(args.query or None),
    )
    summary = {k: report[k] for k in report if k not in ("writes", "reviews", "skips", "normalize", "cost", "writes_from_email", "pilot_checks", "stale_dropped")}
    summary["write_count"] = len(report.get("writes") or [])
    summary["review_count"] = len(report.get("reviews") or [])
    summary["stale_dropped_count"] = len(report.get("stale_dropped") or [])
    summary["cost_usd"] = (report.get("cost") or {}).get("est_cost_usd")
    summary["llm_requests"] = (report.get("cost") or {}).get("llm_requests")
    print(json.dumps(summary, indent=2, ensure_ascii=False, default=str))
    if report.get("pilot") and not report.get("pilot_ok"):
        return 2
    return 0
