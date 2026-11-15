"""Box-side copy of the live tracker used by mail_sync when the PC Excel is offline.

The live workbook stays on the PC. This JSON is only a status/note snapshot for
matching and proposal. It is never a substitute for an in-place Excel write.
Never includes account passwords. Never writes column G.
"""
from __future__ import annotations

import json
import os
from datetime import date, timedelta
from pathlib import Path
from typing import Optional

from apply.excel_paths import LIVE_TRACKER, PC_PROJECT
from apply.p2 import tracker_read

DEFAULT_PATH = Path("/workspace/apply-v2/runs/mail_sync/tracker_rows.json")
DEFAULT_REPORT_DIR = Path("/workspace/apply-v2/runs/mail_sync")
_EXCEL_EPOCH = date(1899, 12, 30)
_DATA_MIN_ROW = 6


def serialize_from_raw(raw: dict[int, dict]) -> list[dict]:
    """Build the snapshot list from tracker_read.rows() output (no PW columns)."""
    out = []
    for rn, d in sorted(raw.items()):
        if rn < _DATA_MIN_ROW:
            continue
        name = (d.get("D") or "").strip()
        title = (d.get("F") or "").strip()
        if not name and not title:
            continue
        if name.lower() in {"company", "none"} and not title:
            continue
        g = d.get("G")
        app_date = None
        try:
            app_date = (_EXCEL_EPOCH + timedelta(days=int(float(g)))).isoformat()
        except (TypeError, ValueError):
            app_date = None
        out.append({
            "row": int(rn),
            "company": name,
            "title": title,
            "status": (d.get("L") or "").strip(),
            "note": (d.get("M") or "").strip(),
            "email": (d.get("J") or "").strip(),
            "url": (d.get("Q_link") or d.get("Q") or d.get("E_link") or d.get("E") or "").strip(),
            "app_date": app_date,
            "g_serial": str(g or ""),
            "E": d.get("E") or "",
            "Q": d.get("Q") or "",
            "Q_link": d.get("Q_link") or "",
            "E_link": d.get("E_link") or "",
        })
    return out


def serialize_from_xlsx(xlsx: Path) -> list[dict]:
    return serialize_from_raw(tracker_read.rows(Path(xlsx)))


def save(rows: list[dict], path: Path = DEFAULT_PATH) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    try:
        tmp.write_text(json.dumps(rows, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        os.replace(tmp, path)
    finally:
        if tmp.exists():
            tmp.unlink()
    return path


def save_from_xlsx(xlsx: Path, path: Path = DEFAULT_PATH) -> Path:
    return save(serialize_from_xlsx(xlsx), path)


def live_xlsx() -> Path:
    env = os.environ.get("APPLY_LIVE_TRACKER")
    return Path(env) if env else Path(LIVE_TRACKER)


def try_refresh(snapshot_path: Path = DEFAULT_PATH, xlsx: Optional[Path] = None) -> bool:
    """If the live tracker is readable on this machine, rewrite the snapshot. Return True on success."""
    src = Path(xlsx) if xlsx is not None else live_xlsx()
    if not src.exists():
        return False
    try:
        save_from_xlsx(src, snapshot_path)
    except OSError:
        return False
    return True


def _same_path(a: Path, b: Path) -> bool:
    try:
        return os.path.normcase(os.path.normpath(str(a.resolve()))) == os.path.normcase(
            os.path.normpath(str(b.resolve()))
        )
    except OSError:
        return os.path.normcase(os.path.normpath(str(a))) == os.path.normcase(os.path.normpath(str(b)))


def snapshot_path_for_xlsx(xlsx: Path, snapshot_path: Optional[Path] = None) -> Optional[Path]:
    """Where to write the box/PC snapshot after a successful live Excel write.

    An explicit path or APPLY_TRACKER_SNAPSHOT always wins. Otherwise only the
    live workbook (apply.excel_paths.LIVE_TRACKER) auto-updates a snapshot, so
    unit tests that write a temp xlsx do not touch the real copy or create sidecars.
    """
    if snapshot_path is not None:
        return Path(snapshot_path)
    env = os.environ.get("APPLY_TRACKER_SNAPSHOT")
    if env:
        return Path(env)
    if not _same_path(Path(xlsx), Path(LIVE_TRACKER)):
        return None
    if DEFAULT_PATH.parent.exists():
        return DEFAULT_PATH
    return Path(PC_PROJECT) / "runs" / "mail_sync" / "tracker_rows.json"


def update_after_write(xlsx: Path, snapshot_path: Optional[Path] = None) -> Optional[Path]:
    """Refresh the snapshot from the just-written workbook. No-op if no target path."""
    target = snapshot_path_for_xlsx(xlsx, snapshot_path)
    if target is None:
        return None
    return save_from_xlsx(xlsx, target)


def _resolve_changeset(cs: str, report_dir: Path) -> Optional[Path]:
    p = Path(cs)
    if p.exists():
        return p
    if not p.is_absolute():
        for base in (report_dir, report_dir.parent.parent, Path("/workspace/apply-v2")):
            cand = base / cs
            if cand.exists():
                return cand
    return None


def load_applied_changes(
    report_dir: Optional[Path] = None,
    state_path: Optional[Path] = None,
) -> dict:
    """Changes from changesets that were actually written to Excel.

    A changeset counts as applied when it has excel_written/applied set, or when
    mail_state.json runs records excel_written and points at it. Pending
    re-proposals (changeset without that flag) are ignored.
    """
    report_dir = Path(report_dir or DEFAULT_REPORT_DIR)
    paths: set[Path] = set()
    if state_path and Path(state_path).exists():
        try:
            st = json.loads(Path(state_path).read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            st = {}
        for run in (st.get("runs") or {}).values():
            if not (run.get("excel_written") or run.get("applied")):
                continue
            cs = run.get("changeset")
            if not cs:
                continue
            resolved = _resolve_changeset(str(cs), report_dir)
            if resolved:
                paths.add(resolved)
    if report_dir.exists():
        for p in report_dir.glob("changeset*.json"):
            try:
                data = json.loads(p.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                continue
            if data.get("excel_written") or data.get("applied"):
                paths.add(p)
    status: set[tuple] = set()
    messages: set[tuple] = set()
    for p in paths:
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        for c in data.get("changes") or []:
            try:
                rn = int(c["row"])
            except (KeyError, TypeError, ValueError):
                continue
            status.add((rn, c.get("new_status") or ""))
            if c.get("message_id"):
                messages.add((rn, c["message_id"]))
    return {"status": status, "messages": messages}


def mark_changeset_applied(changeset_path: Path) -> Path:
    path = Path(changeset_path)
    data = json.loads(path.read_text(encoding="utf-8"))
    data["excel_written"] = True
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2, default=str) + "\n", encoding="utf-8")
    return path


def drop_already_applied(
    writes: list[dict],
    rows: list[dict],
    report_dir: Optional[Path] = None,
    state_path: Optional[Path] = None,
) -> tuple[list[dict], list[dict]]:
    """Drop proposals that are already reflected in the snapshot or an applied changeset."""
    by_row = {int(r["row"]): r for r in rows if r.get("row") is not None}
    applied = load_applied_changes(report_dir, state_path)
    kept, dropped = [], []
    for w in writes:
        try:
            rn = int(w["row"])
        except (KeyError, TypeError, ValueError):
            kept.append(w)
            continue
        new = w.get("new_status") or ""
        snap_status = (by_row.get(rn) or {}).get("status") or ""
        reason = None
        if new and new == snap_status:
            reason = "status_already_in_snapshot"
        elif (rn, new) in applied["status"]:
            reason = "already_in_applied_changeset"
        elif w.get("message_id") and (rn, w["message_id"]) in applied["messages"]:
            reason = "already_in_applied_changeset"
        if reason:
            dropped.append({**w, "drop_reason": reason})
        else:
            kept.append(w)
    return kept, dropped


def main(argv: Optional[list[str]] = None) -> int:
    import argparse
    p = argparse.ArgumentParser(description="Dump or refresh the mail_sync tracker snapshot (no Excel writes).")
    p.add_argument("--from-excel", default="", help="Path to the live tracker xlsx.")
    p.add_argument("--out", default=str(DEFAULT_PATH), help="Snapshot JSON path.")
    p.add_argument("--mark-applied", default="", help="Set excel_written on a changeset JSON.")
    args = p.parse_args(argv)
    if args.mark_applied:
        mark_changeset_applied(Path(args.mark_applied))
        return 0
    src = Path(args.from_excel) if args.from_excel else live_xlsx()
    if not src.exists():
        raise SystemExit(f"tracker not found: {src}")
    out = save_from_xlsx(src, Path(args.out))
    rows = json.loads(out.read_text(encoding="utf-8"))
    print(json.dumps({"path": str(out), "rows": len(rows), "max_row": max((r["row"] for r in rows), default=0)}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
