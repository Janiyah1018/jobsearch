"""bin/apply tracker <pull | status | apply-outbox> — see apply.tracker."""
from __future__ import annotations

import argparse
import json
import sys

from . import excel_apply, mirror, outbox


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="bin/apply tracker")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("pull", help="Excel -> .data/state/applications.jsonl (+ .data/runs/mail_sync/tracker_rows.json); the applicant's edits win")
    p.add_argument("--xlsx", default="")
    sub.add_parser("status", help="outbox counts and pending changes")
    a = sub.add_parser("apply-outbox", help="write pending changes into the Excel in place, read back, pull")
    a.add_argument("--xlsx", default="")
    a.add_argument("--dry-run", action="store_true", help="plan only: what would be written / conflicts / waiting")
    a.add_argument("--force", action="store_true", help="write even if tracking.live_excel_write is false (tests only)")
    args = ap.parse_args(argv)
    try:
        if args.cmd == "pull":
            res = mirror.pull(args.xlsx or None)
            pend = outbox.pending()
            if pend:
                plan = excel_apply.plan(excel_apply.Path(args.xlsx) if args.xlsx else excel_apply.config.path("tracker"), pend)
                res["pending_changes"] = len(pend)
                res["pending_now_conflicting"] = plan["conflicts"]
        elif args.cmd == "status":
            res = outbox.status()
        else:
            res = excel_apply.apply_outbox(args.xlsx or None, dry_run=args.dry_run, force=args.force)
    except (excel_apply.RefuseWrite, FileNotFoundError) as e:
        print(json.dumps({"error": str(e)}, ensure_ascii=False))
        return 2
    print(json.dumps(res, ensure_ascii=False, indent=1, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())
