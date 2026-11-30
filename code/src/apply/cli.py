"""Single entry point for every pipeline operation (any agent, any machine, or the applicant in a terminal).

    python -m apply <command> [args...]        # or: bin/apply <command> ...
    python -m apply help                        # this list
    python -m apply <command> --help            # that command's own options

Each command forwards its arguments unchanged to the module shown; the module is still runnable on its own.
"""
from __future__ import annotations

import importlib
import json
import sys

# name -> (module, fixed leading argv, one-line description)
COMMANDS: dict[str, tuple[str, list[str], str]] = {
    "run": ("apply.orchestrate", ["run"], "P4 end to end: scrape -> P2 -> select/dedupe -> P1 -> archive -> stage rows. "
                                           "Dry run by default; --fill-only / --submit"),
    "runs": ("apply.orchestrate", ["list"], "list P4 runs (.data/runs/p4/index.jsonl)"),
    "excel-done": ("apply.orchestrate", ["excel-done"], "record that a staged P4 run was written to Excel"),
    "job": ("apply.job_runner", [], "P1 for one posting (standard runner, one Submit max with --submit)"),
    "fill": ("apply.runner", [], "P1 low-level form runner for one URL"),
    "p2": ("apply.p2.run", [], "P2 only: feeds -> JD fetch -> eligibility -> template -> rank (no LLM)"),
    "mail-sync": ("apply.mail_sync.daily", [], "daily mail status sync -> outbox + JSON summary to relay "
                                                "(read-only on mail; --since-state, --dry-run, --input)"),
    "mail-sync-raw": ("apply.mail_sync.pipeline", [], "low-level mail_sync engine for one account (old changeset flow)"),
    "tracker": ("apply.tracker.cli", [], "tracker pull | status | apply-outbox (Excel <-> .data/state/applications.jsonl)"),
    "snapshot": ("apply.mail_sync.snapshot", [], "refresh .data/runs/mail_sync/tracker_rows.json from the tracker xlsx"),
    "excel-write": ("apply.p4_excel", [], "write a staged P4 run into the live Excel in place (machine that owns it)"),
    "metrics": ("apply.metrics_summary", [], "aggregate per-job metrics.json under a runs root"),
    "wd-peek": ("apply.wd_peek", [], "read-only look at a Workday posting"),
    "config": ("", [], "print resolved config (paths, secret file locations; never secret values)"),
}


def usage() -> str:
    w = max(map(len, COMMANDS))
    lines = ["usage: python -m apply <command> [args]   (code/bin/apply works too)", "", "commands:"]
    lines += [f"  {k.ljust(w)}  {d}" for k, (_, _, d) in COMMANDS.items()]
    lines += ["", "config: code/config/settings.toml < code/config/local.toml < env (see src/apply/config.py)"]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv or argv[0] in {"help", "-h", "--help"}:
        print(usage())
        return 0
    name, rest = argv[0], argv[1:]
    if name not in COMMANDS:
        print(f"unknown command: {name}\n\n{usage()}", file=sys.stderr)
        return 2
    if name == "config":
        from . import config
        print(json.dumps(config.summary(), ensure_ascii=False, indent=1))
        return 0
    mod, lead, _ = COMMANDS[name]
    rc = importlib.import_module(mod).main(lead + rest)
    return int(rc or 0)


if __name__ == "__main__":
    sys.exit(main())
