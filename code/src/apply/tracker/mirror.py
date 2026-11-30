""".data/state/applications.jsonl: the agents' working copy of tracking/tech投递2027.xlsx (one JSON object per data row).

The Excel on the applicant's Mac is the record. `pull` rebuilds this file from it; nothing else edits it. Changes the agents
want go to the outbox (apply.tracker.outbox); `effective_rows` = mirror + pending outbox changes, which is what
mail_sync and P4 should match against.
"""
from __future__ import annotations

import json
import os
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Optional
from zoneinfo import ZoneInfo

from apply import config
from apply.p2 import tracker_read

ET = ZoneInfo("America/New_York")
_EPOCH = date(1899, 12, 30)
DATA_MIN_ROW = 6
FIELD_OF = {"L": "status", "M": "note", "I": "jd", "D": "company"}   # tracker column -> mirror field


def _serial_to_iso(v) -> Optional[str]:
    try:
        return (_EPOCH + timedelta(days=int(float(v)))).isoformat()
    except (TypeError, ValueError):
        return None


def _folder_of(link: str) -> Optional[str]:
    """'../applications/2026/<dir>/<file>' -> 'applications/2026/<dir>'."""
    from urllib.parse import unquote
    s = unquote(link or "").replace("\\", "/")
    if "applications/" not in s:
        return None
    s = s[s.index("applications/"):]
    parts = s.split("/")
    return "/".join(parts[:3]) if len(parts) >= 3 else None


def rows_from_xlsx(xlsx: Path) -> list[dict]:
    raw = tracker_read.rows(Path(xlsx))
    out = []
    for rn, d in sorted(raw.items()):
        if rn < DATA_MIN_ROW:
            continue
        company, title = (d.get("D") or "").strip(), (d.get("F") or "").strip()
        if not company and not title:
            continue
        if company.lower() in {"company", "none"} and not title:
            continue
        links = {c: d.get(f"{c}_link") or "" for c in "EINPQ" if d.get(f"{c}_link")}
        out.append({
            "schema": 1, "row": int(rn), "company": company, "title": title,
            "applied_date": _serial_to_iso(d.get("G")), "g_serial": str(d.get("G") or ""),
            "due_date": _serial_to_iso(d.get("H")) if d.get("H") else None,
            "status": (d.get("L") or "").strip(), "note": (d.get("M") or "").strip(),
            "email": (d.get("J") or "").strip(),
            "url": (d.get("Q_link") or d.get("Q") or d.get("E_link") or d.get("E") or "").strip(),
            "jd": links.get("I") or (d.get("I") or "").strip(),
            "application_folder": _folder_of(links.get("N") or links.get("P") or links.get("I") or ""),
            "E": d.get("E") or "", "Q": d.get("Q") or "", "E_link": d.get("E_link") or "", "Q_link": d.get("Q_link") or "",
            "links": links,
        })
    return out


def load(path: Optional[Path] = None) -> list[dict]:
    p = Path(path or config.path("applications_mirror"))
    if not p.exists():
        return []
    return [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines() if x.strip()]


def save(rows: list[dict], path: Optional[Path] = None, source: str = "") -> Path:
    p = Path(path or config.path("applications_mirror"))
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(p.name + ".tmp")
    stamp = source or f"tracker pull {datetime.now(ET).isoformat(timespec='seconds')}"
    with open(tmp, "w", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(dict(r, source=stamp), ensure_ascii=False) + "\n")
    os.replace(tmp, p)
    return p


def pull(xlsx: Optional[Path] = None, path: Optional[Path] = None, snapshot: bool = True) -> dict:
    """Excel -> mirror (the applicant's edits win). Also refreshes the mail_sync snapshot (tracker_rows.json)."""
    xlsx = Path(xlsx or config.path("tracker"))
    if not xlsx.exists():
        raise FileNotFoundError(f"tracker not on this machine: {xlsx}")
    before = {r["row"]: r for r in load(path)}
    rows = rows_from_xlsx(xlsx)
    out = save(rows, path, source=f"tracker pull {datetime.now(ET).isoformat(timespec='seconds')} from {xlsx.name}")
    changed = [r["row"] for r in rows if before.get(r["row"], {}).get("status") != r["status"]
               or before.get(r["row"], {}).get("note") != r["note"]]
    res = {"mirror": str(out), "rows": len(rows), "rows_changed_vs_previous_mirror": changed[:50],
           "n_changed": len(changed)}
    if snapshot:
        from apply.mail_sync import snapshot as snap
        res["snapshot"] = str(snap.save_from_xlsx(xlsx, config.path("tracker_snapshot")))
    return res


def find_row(rows: list[dict], key: dict) -> Optional[dict]:
    """Locate a change's row: same row number with the same company/G, else by url, else company+title(+G)."""
    rn = key.get("row")
    if rn:
        r = next((x for x in rows if x["row"] == int(rn)), None)
        if r and _same_identity(r, key):
            return r
    url = tracker_read.apply_url_key(key.get("url") or "") if key.get("url") else ""
    if url:
        for x in rows:
            if any(tracker_read.apply_url_key(u) == url for u in (x.get("url"), x.get("Q_link"), x.get("E_link"),
                                                                    x.get("Q"), x.get("E")) if u):
                return x
    if key.get("company") and key.get("title"):
        hits = [x for x in rows if tracker_read.same_company(x["company"], key["company"])
                and tracker_read.titles_same(x["title"], key["title"])
                and (not key.get("g_serial") or x.get("g_serial") == key["g_serial"])]
        if len(hits) == 1:
            return hits[0]
    return None


def _same_identity(r: dict, key: dict) -> bool:
    if key.get("company") and (r.get("company") or "").strip() != key["company"].strip():
        return False
    if key.get("g_serial") and str(r.get("g_serial") or "") != str(key["g_serial"]):
        return False
    return True


def effective_rows(rows: Optional[list[dict]] = None, pending: Optional[list[dict]] = None) -> list[dict]:
    """Mirror rows with pending outbox changes overlaid (what the tracker will say once the outbox is applied)."""
    from . import outbox
    rows = [dict(r) for r in (load() if rows is None else rows)]
    for ch in (outbox.pending() if pending is None else pending):
        r = find_row(rows, ch.get("key") or {})
        fld = FIELD_OF.get(ch.get("field", ""))
        if r is not None and fld:
            r[fld] = ch.get("new", "")
    return rows


def to_snapshot_rows(rows: list[dict]) -> list[dict]:
    """Mirror rows in the mail_sync snapshot shape (apply.mail_sync.match.hydrate_rows input)."""
    return [{"row": r["row"], "company": r.get("company", ""), "title": r.get("title", ""), "status": r.get("status", ""),
             "note": r.get("note", ""), "email": r.get("email", ""), "url": r.get("url", ""),
             "app_date": r.get("applied_date"), "g_serial": r.get("g_serial", ""), "E": r.get("E", "") or r.get("url", ""),
             "Q": r.get("Q", "") or r.get("url", ""), "Q_link": r.get("Q_link", ""), "E_link": r.get("E_link", "")}
            for r in rows]
