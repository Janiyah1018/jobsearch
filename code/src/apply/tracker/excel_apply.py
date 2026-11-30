"""Apply pending outbox changes to the live tracker in place (the machine that owns the Excel, i.e. the applicant's Mac).

Per change: find the row (row number + identity, else url, else company+title); the cell must still equal the change's
`old`, otherwise the applicant edited it by hand -> outcome `conflict`, cell untouched, reported. Writes L / M / D as text and I as
a hyperlink. Before writing, one snapshot of the workbook goes to paths.history_dir (kept: tracking.history_keep).
After writing, every touched cell and the row identity (D, F, G) are read back; then outcomes are recorded and the
mirror (.data/state/applications.jsonl) is pulled again from the Excel. A change whose row is not in the Excel yet (e.g. an
I link for a row P4 has staged but not appended) stays pending.
"""
from __future__ import annotations

import re
import shutil
from datetime import datetime
from pathlib import Path
from typing import Optional
from xml.sax.saxutils import escape
from zipfile import ZipFile
from zoneinfo import ZoneInfo

from apply import config
from apply.mail_sync.excel_update import _ROW, _set_cells
from apply.p2 import tracker_read
from apply.tracker_write import _hyperlink_target, _rewrite_zip

from . import mirror, outbox

ET = ZoneInfo("America/New_York")
HYPERLINK_T = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink"
LINK_TEXT = {"I": "jd.txt"}


class RefuseWrite(RuntimeError):
    pass


def lock_file(xlsx: Path) -> Optional[Path]:
    """Excel's owner file (~$name, or ~$ + name minus 2 chars for long names) means the workbook is open."""
    for n in (f"~${xlsx.name}", f"~${xlsx.name[2:]}"):
        p = xlsx.parent / n
        if p.exists():
            return p
    return None


def _cell_value(row: dict, field: str) -> str:
    if field == "I":
        return row.get("I_link") or row.get("I") or ""
    return (row.get(field) or "").strip()


def _rows_view(raw: dict[int, dict]) -> list[dict]:
    """tracker_read rows -> matcher dicts for mirror.find_row."""
    out = []
    for rn, d in raw.items():
        if rn < mirror.DATA_MIN_ROW:
            continue
        out.append({"row": rn, "company": (d.get("D") or "").strip(), "title": (d.get("F") or "").strip(),
                    "g_serial": str(d.get("G") or ""), "url": d.get("Q_link") or d.get("Q") or d.get("E_link") or d.get("E") or "",
                    "Q": d.get("Q") or "", "E": d.get("E") or "", "Q_link": d.get("Q_link") or "", "E_link": d.get("E_link") or ""})
    return out


def plan(xlsx: Path, changes: list[dict]) -> dict:
    raw = tracker_read.rows(xlsx)
    view = _rows_view(raw)
    current: dict[tuple[int, str], str] = {}
    writes, conflicts, waiting = [], [], []
    for c in changes:
        r = mirror.find_row(view, c.get("key") or {})
        if r is None:
            waiting.append({"id": c["id"], "reason": "row not in the Excel yet (or moved/renamed)", "key": c.get("key")})
            continue
        rn, f = r["row"], c["field"]
        cur = current.get((rn, f), _cell_value(raw.get(rn, {}), f))
        if (cur or "") != (c.get("old") or ""):
            conflicts.append({"id": c["id"], "row": rn, "field": f, "expected_old": c.get("old", ""), "excel_now": cur,
                              "wanted_new": c.get("new", ""), "source": c.get("source", "")})
            continue
        current[(rn, f)] = c.get("new", "")
        writes.append(dict(c, _row=rn))
    final = {k: v for k, v in current.items()}
    return {"writes": writes, "conflicts": conflicts, "waiting": waiting, "final": final, "before": raw}


def _write(xlsx: Path, final: dict[tuple[int, str], str]) -> None:
    rels_name = "xl/worksheets/_rels/sheet1.xml.rels"
    with ZipFile(xlsx) as z:
        sheet = z.read("xl/worksheets/sheet1.xml").decode("utf-8")
        has_rels = rels_name in z.namelist()
        rels = z.read(rels_name).decode("utf-8") if has_rels else (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"></Relationships>')
    by_row: dict[int, dict[str, str]] = {}
    links: dict[str, str] = {}
    for (rn, f), v in final.items():
        if f in LINK_TEXT:
            by_row.setdefault(rn, {})[f] = LINK_TEXT[f] if v else ""
            links[f"{f}{rn}"] = v
        else:
            by_row.setdefault(rn, {})[f] = v
    found = set()

    def repl(m):
        rn = int(m.group(2))
        if rn not in by_row:
            return m.group(0)
        found.add(rn)
        return m.group(1) + _set_cells(m.group(3), rn, by_row[rn]) + m.group(4)

    sheet = _ROW.sub(repl, sheet)
    missing = sorted(set(by_row) - found)
    if missing:
        raise RefuseWrite(f"rows not found in sheet XML: {missing}")
    if links:
        nums = [int(x) for x in re.findall(r'Id="rId(\d+)"', rels)]
        nxt = (max(nums) + 1) if nums else 1
        new_links, new_rels = [], []
        for ref, target in links.items():
            sheet = re.sub(rf'<hyperlink ref="{ref}"[^>]*/>', "", sheet)
            if not target:
                continue
            rid = f"rId{nxt}"
            nxt += 1
            new_rels.append(f'<Relationship Id="{rid}" Type="{HYPERLINK_T}" '
                            f'Target="{escape(_hyperlink_target(target), {chr(34): "&quot;"})}" TargetMode="External"/>')
            new_links.append(f'<hyperlink ref="{ref}" r:id="{rid}"/>')
        if new_links:
            if "</hyperlinks>" in sheet:
                sheet = sheet.replace("</hyperlinks>", "".join(new_links) + "</hyperlinks>", 1)
            elif "<hyperlinks/>" in sheet:
                sheet = sheet.replace("<hyperlinks/>", "<hyperlinks>" + "".join(new_links) + "</hyperlinks>", 1)
            else:
                sheet = sheet.replace("</worksheet>", "<hyperlinks>" + "".join(new_links) + "</hyperlinks></worksheet>", 1)
            if 'xmlns:r=' not in sheet[:2000]:
                sheet = sheet.replace("<worksheet ", '<worksheet xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" ', 1)
            if "</Relationships>" not in rels:
                rels = rels.rstrip() + "</Relationships>"
            rels = rels.replace("</Relationships>", "".join(new_rels) + "</Relationships>", 1)
    updates = {"xl/worksheets/sheet1.xml": sheet.encode("utf-8")}
    if links or has_rels:
        updates[rels_name] = rels.encode("utf-8")
    _rewrite_zip(xlsx, updates)


def _verify(xlsx: Path, before: dict, final: dict[tuple[int, str], str]) -> list[str]:
    after = tracker_read.rows(xlsx)
    errs = []
    for (rn, f), v in final.items():
        a, b = after.get(rn, {}), before.get(rn, {})
        got = _cell_value(a, f)
        want = v if f not in LINK_TEXT else (_hyperlink_target(v) if v else "")
        if f in LINK_TEXT:
            if v and got not in (want, v):
                errs.append(f"{f}{rn}: link {got!r} != {want!r}")
        elif got != (v or "").strip():
            errs.append(f"{f}{rn}: {got!r} != {v!r}")
        for col in ("D", "F", "G"):
            if (rn, col) in final:
                continue  # identity col being corrected (e.g. D strip -> Stripe)
            if (a.get(col) or "") != (b.get(col) or ""):
                errs.append(f"{col}{rn} changed")
    rows_touched = {rn for rn, _ in final}
    for rn in set(before) | set(after):
        if rn in rows_touched:
            continue
        if before.get(rn) != after.get(rn):
            errs.append(f"row {rn} changed but was not in the plan")
    return errs


def snapshot_history(xlsx: Path) -> Path:
    d = config.path("history_dir")
    d.mkdir(parents=True, exist_ok=True)
    dst = d / f"{xlsx.stem}-{datetime.now(ET).strftime('%Y%m%d-%H%M%S')}{xlsx.suffix}"
    shutil.copy2(xlsx, dst)
    keep = int(config.get("tracking", "history_keep", 30) or 30)
    snaps = sorted(d.glob(f"{xlsx.stem}-*{xlsx.suffix}"))
    for old in snaps[:-keep]:
        old.unlink()
    return dst


def _password(entry: dict) -> str:
    """Password for an ACCOUNT change from this machine's secrets (never printed, never stored in the outbox)."""
    import os
    if entry.get("password_source") == "shared":
        pw = os.environ.get("WORKDAY_PASSWORD") or ""
        if not pw:
            f = config.secret_file("workday_password_file", "workday-password.txt")
            pw = f.read_text(encoding="utf-8").strip() if f.exists() else ""
        return pw
    name = Path(entry.get("password_file") or "").name
    f = config.secrets_dir() / "pending_accounts" / name
    return f.read_text(encoding="utf-8").strip() if name and f.exists() else ""


def _plan_appends(xlsx: Path, rows_ch: list[dict]) -> tuple[list[dict], list[dict]]:
    """ROW changes -> (todo, duplicates). A posting already in the tracker (url key / job id / company+role) is dropped."""
    import json
    todo, dups, seen = [], [], set()
    for c in rows_ch:
        e = json.loads(c["new"])
        hits = tracker_read.find_dup(xlsx, e["company"], e["role"], e["url"])
        k = tracker_read.apply_url_key(e["url"]) or (e["company"].lower(), e["role"].lower())
        if hits or k in seen:
            dups.append({"id": c["id"], "company": e["company"], "role": e["role"],
                         "why": f"row {hits[0][0]} {hits[0][1]}" if hits else "duplicate in this outbox"})
            continue
        seen.add(k)
        todo.append(dict(c, _entry=e))
    return todo, dups


def _plan_accounts(acct_xlsx: Path, acct_ch: list[dict]) -> tuple[list[dict], list[dict], list[dict]]:
    import json
    from apply import accounts
    have = {(c or "").strip().lower() for c, _ in accounts.account_rows(acct_xlsx)} if acct_xlsx.exists() else set()
    todo, dups, waiting = [], [], []
    for c in acct_ch:
        e = json.loads(c["new"])
        k = e["company"].strip().lower()
        if k in have:
            dups.append({"id": c["id"], "company": e["company"], "why": "company already in 公司账号"})
            continue
        if not _password(e):
            waiting.append({"id": c["id"], "reason": f"password ({e['password_source']}) not on this machine",
                            "key": {"company": e["company"]}})
            continue
        have.add(k)
        todo.append(dict(c, _entry=e))
    return todo, dups, waiting


def apply_outbox(xlsx: Optional[Path] = None, dry_run: bool = False, force: bool = False) -> dict:
    """Order: new rows (ROW) and accounts (ACCOUNT) first, then cell changes (L/M/I/D), so an I link queued with a
    submission finds the row appended in the same run."""
    from apply.inbox import ingest
    ingested = ingest()
    xlsx = Path(xlsx or config.path("tracker"))
    acct_xlsx = Path(config.path("accounts"))
    pend = outbox.pending()
    res = {"tracker": str(xlsx), "dry_run": dry_run, "inbox": ingested, "pending_before": len(pend), "appended": [], "accounts": [],
           "dropped": [], "applied": [], "conflicts": [], "waiting": [], "history_snapshot": "", "mirror_pulled": False}
    if not pend:
        return res
    if not xlsx.exists():
        raise RefuseWrite(f"tracker not on this machine: {xlsx}")
    if not dry_run and not force and not config.flag("tracking", "live_excel_write"):
        raise RefuseWrite("this machine does not own the Excel (config tracking.live_excel_write = false); "
                          "set it in config/local.toml on the applicant's Mac, or use --dry-run")
    rows_ch = [c for c in pend if c.get("field") == "ROW"]
    acct_ch = [c for c in pend if c.get("field") == "ACCOUNT"]
    cell_ch = [c for c in pend if c.get("field") not in ("ROW", "ACCOUNT")]
    for f in [xlsx] + ([acct_xlsx] if acct_ch else []):
        lk = lock_file(f)
        if lk and not dry_run:
            raise RefuseWrite(f"Excel has {f.name} open ({lk.name}); close it and rerun")
    app_todo, app_dups = _plan_appends(xlsx, rows_ch)
    acc_todo, acc_dups, acc_wait = _plan_accounts(acct_xlsx, acct_ch)
    res["dropped"] = app_dups + acc_dups
    res["waiting"] += acc_wait
    if dry_run:
        res["would_append"] = [{"id": c["id"], "company": c["_entry"]["company"], "role": c["_entry"]["role"]} for c in app_todo]
        res["would_add_accounts"] = [{"id": c["id"], "company": c["_entry"]["company"]} for c in acc_todo]
        p = plan(xlsx, cell_ch)
        res["conflicts"] = p["conflicts"]
        new_keys = [{"url": c["_entry"]["url"]} for c in app_todo]
        for w in p["waiting"]:   # an I link for a row that this run would append is not really waiting
            if any((w.get("key") or {}).get("url") == k["url"] for k in new_keys):
                w["reason"] = "row is appended by this run first"
        res["waiting"] += p["waiting"]
        res["would_apply"] = [{k: w.get(k) for k in ("id", "field", "old", "new", "kind", "source")} | {"row": w["_row"]}
                              for w in p["writes"]]
        return res
    touched = False
    if app_todo or cell_ch:
        res["history_snapshot"] = str(snapshot_history(xlsx))
    for d in app_dups + acc_dups:
        outbox.record_outcome(d["id"], "dropped", d["why"])
    if app_todo:
        from apply import tracker_write
        from datetime import date as _date
        entries = []
        for c in app_todo:
            e = {k: c["_entry"].get(k, "") for k in ("company", "url", "role", "status", "note", "resume_rel", "shot_rel")}
            if c["_entry"].get("date"):
                e["date"] = _date.fromisoformat(c["_entry"]["date"])
            entries.append(e)
        written = tracker_write.append_applications(xlsx, entries)   # reads back every appended row
        for c, rn in zip(app_todo, written):
            outbox.record_outcome(c["id"], "applied", f"appended row {rn}", row=rn)
            res["appended"].append({"id": c["id"], "row": rn, "company": c["_entry"]["company"], "role": c["_entry"]["role"]})
        touched = True
    if acc_todo:
        from apply import accounts
        for c in acc_todo:
            e = c["_entry"]
            rn = accounts.append_account(acct_xlsx, e["company"], e["email"], _password(e))   # reads back
            outbox.record_outcome(c["id"], "applied", f"公司账号 row {rn}", row=rn)
            res["accounts"].append({"id": c["id"], "row": rn, "company": e["company"]})
    p = plan(xlsx, cell_ch)
    res["conflicts"] = p["conflicts"]
    res["waiting"] += p["waiting"]
    res["would_apply"] = [{k: w.get(k) for k in ("id", "field", "old", "new", "kind", "source")} | {"row": w["_row"]}
                          for w in p["writes"]]
    if p["writes"]:
        _write(xlsx, p["final"])
        errs = _verify(xlsx, p["before"], p["final"])
        if errs:
            res["verify_errors"] = errs
            raise RefuseWrite(f"read-back failed ({len(errs)}): {errs[:5]}; workbook before the write: "
                              f"{res['history_snapshot']}")
        for w in p["writes"]:
            outbox.record_outcome(w["id"], "applied", f"row {w['_row']} {w['field']}", row=w["_row"])
            res["applied"].append({"id": w["id"], "row": w["_row"], "field": w["field"], "new": w.get("new", "")})
        touched = True
    for c in p["conflicts"]:
        outbox.record_outcome(c["id"], "conflict", "Excel cell differs from the change's old value (the applicant's edit wins)",
                              row=c["row"], excel_now=c["excel_now"])
    if touched or p["conflicts"]:
        res.update(mirror.pull(xlsx) | {"mirror_pulled": True})
    return res
