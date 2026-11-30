"""Move a bot run's archives and outbox lines through ``inbox_from_bot/``.

The machine that runs the pipeline writes a bundle:

    $JOBAPPLY_HOME/inbox_from_bot/<run-id>/changes.jsonl
    $JOBAPPLY_HOME/inbox_from_bot/<run-id>/applications/...

The machine that owns the Excel (``tracking.live_excel_write``) runs
``code/bin/apply tracker apply-outbox``, which copies new archives into
``applications/`` and new outbox lines into ``state/changes/`` before applying them.
Change ids that are already in the outbox are not copied again.
"""
from __future__ import annotations

import json
import shutil
from pathlib import Path

from . import config


def inbox_root() -> Path:
    return config.path("inbox_dir")


def stage(run_id: str, changes: list[dict] | None = None, archive_root: Path | None = None) -> Path:
    """Append this run's new outbox lines and copy its application folders into the inbox bundle."""
    bundle = inbox_root() / run_id
    bundle.mkdir(parents=True, exist_ok=True)
    if changes:
        with (bundle / "changes.jsonl").open("a", encoding="utf-8") as fh:
            for change in changes:
                if change.get("type") == "change" or change.get("id"):
                    fh.write(json.dumps(change, ensure_ascii=False) + "\n")
    if archive_root and archive_root.exists():
        src = archive_root / "applications" if (archive_root / "applications").exists() else archive_root
        if src.exists():
            dest = bundle / "applications"
            for path in src.rglob("*"):
                if not path.is_file():
                    continue
                rel = path.relative_to(src)
                target = dest / rel
                target.parent.mkdir(parents=True, exist_ok=True)
                if not target.exists():
                    shutil.copy2(path, target)
    return bundle


def ingest() -> dict:
    """Copy inbox bundles into applications/ and state/changes/. Safe to run when the inbox is empty."""
    root = inbox_root()
    copied_changes = 0
    copied_files = 0
    if not root.is_dir():
        return {"ingested_changes": 0, "ingested_files": 0}
    from .tracker import outbox
    have = {c.get("id") for c in outbox.all_changes()}
    changes_dir = outbox.changes_dir()
    changes_dir.mkdir(parents=True, exist_ok=True)
    apps = config.path("applications_dir")
    for src in sorted(root.rglob("*.jsonl")):
        fresh = []
        for line in src.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except ValueError:
                continue
            if row.get("type") not in (None, "change") or not row.get("id") or row["id"] in have:
                continue
            have.add(row["id"])
            row.setdefault("type", "change")
            fresh.append(row)
        if fresh:
            dest = changes_dir / f"inbox-{src.parent.name}.jsonl"
            with dest.open("a", encoding="utf-8") as fh:
                for row in fresh:
                    fh.write(json.dumps(row, ensure_ascii=False) + "\n")
                    copied_changes += 1
    for src in sorted(root.rglob("*")):
        if not src.is_file() or src.suffix == ".jsonl":
            continue
        parts = src.parts
        if "applications" not in parts:
            continue
        rel = Path(*src.parts[src.parts.index("applications") + 1:])
        target = apps / rel
        if target.exists():
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, target)
        copied_files += 1
    return {"ingested_changes": copied_changes, "ingested_files": copied_files}
