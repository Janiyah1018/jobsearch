"""In-place L (status) and M (note) updates on the live tracker. Never changes G or adds rows. No backups."""
from __future__ import annotations

import re
from pathlib import Path
from xml.sax.saxutils import escape
from zipfile import ZipFile

from apply.excel_paths import LIVE_TRACKER
from apply.p2 import tracker_read
from apply.tracker_write import _rewrite_zip

_CELL = re.compile(r'<c r="([A-Z]+)(\d+)"([^>]*?)(?:/>|>(.*?)</c>)', re.S)
_ROW = re.compile(r'(<row r="(\d+)"[^>]*>)(.*?)(</row>)', re.S)


def _inline(ref: str, text: str, style: str = "1") -> str:
    return f'<c r="{ref}" s="{style}" t="inlineStr"><is><t>{escape(text)}</t></is></c>'


# Match one cell. The self-closing alternative MUST come first: `[^>]*>` also
# matches the `>` of `<c r="L7" s="1"/>`, so a `>.*?</c>` form would swallow
# every later cell in the row through the next closing tag.
_ONE_CELL = re.compile(r'<c r="([A-Z]+)(\d+)"(?:[^>]*?/>|[^>]*?>.*?</c>)', re.S)
_COL_ORDER = list("DEFGHIJKLMNOPQ")


def _set_cells(row_inner: str, rn: int, values: dict[str, str]) -> str:
    """Replace or insert the given columns in a row's inner XML with inlineStr cells."""
    cells: dict[str, str] = {}
    for m in _ONE_CELL.finditer(row_inner):
        cells[m.group(1)] = m.group(0)
    for col, text in values.items():
        cells[col] = _inline(f"{col}{rn}", text, "1")
    extras = [c for c in cells if c not in _COL_ORDER]
    order = [c for c in _COL_ORDER if c in cells] + extras
    return "".join(cells[c] for c in order)


def update_rows(xlsx: Path, changes: list[dict], snapshot_path=None) -> list[dict]:
    """Apply status/note changes in place and read them back.

    Each change needs: row, company, title, old_status, new_status, old_note, new_note, g_serial.
    Only L and M are written. G, D, F and every other column must read back unchanged.
    """
    xlsx = Path(xlsx)
    if not changes:
        return []
    before = tracker_read.rows(xlsx)
    with ZipFile(xlsx) as zin:
        sheet = zin.read("xl/worksheets/sheet1.xml").decode("utf-8")

    wanted = {int(c["row"]): c for c in changes}
    found = set()

    def repl(m):
        open_tag, rn_s, inner, close = m.group(1), m.group(2), m.group(3), m.group(4)
        rn = int(rn_s)
        if rn not in wanted:
            return m.group(0)
        found.add(rn)
        c = wanted[rn]
        inner = _set_cells(inner, rn, {"L": c["new_status"], "M": c["new_note"]})
        return open_tag + inner + close

    new_sheet = _ROW.sub(repl, sheet)
    missing = [rn for rn in wanted if rn not in found]
    if missing:
        raise RuntimeError(f"tracker rows not found in sheet: {missing}")

    _rewrite_zip(xlsx, {"xl/worksheets/sheet1.xml": new_sheet.encode("utf-8")})

    after = tracker_read.rows(xlsx)
    verified = []
    for c in changes:
        rn = int(c["row"])
        prev, got = before.get(rn) or {}, after.get(rn) or {}
        # Identity columns and the application date must be untouched.
        if (got.get("D") != (c.get("company") or prev.get("D"))
                or (got.get("F") or "") != (c.get("title") or prev.get("F") or "")
                or str(got.get("G") or "") != str(c.get("g_serial") or prev.get("G") or "")):
            raise RuntimeError(
                f"read-back identity mismatch at row {rn}: "
                f"D {got.get('D')!r} F {got.get('F')!r} G {got.get('G')!r}"
            )
        if (got.get("L") or "") != c["new_status"] or (got.get("M") or "") != c["new_note"]:
            raise RuntimeError(
                f"read-back L/M mismatch at row {rn}: "
                f"L={got.get('L')!r} expected {c['new_status']!r}; "
                f"M={got.get('M')!r} expected {c['new_note']!r}"
            )
        # Neighboring columns that existed before must still exist with the same value.
        for col in ("E", "H", "J", "N", "O", "P", "Q"):
            if (prev.get(col) or "") != (got.get(col) or ""):
                raise RuntimeError(f"read-back {col} changed at row {rn}")
        verified.append({**c, "verified": True})
    from apply.mail_sync.snapshot import update_after_write
    update_after_write(xlsx, snapshot_path)
    return verified


__all__ = ["LIVE_TRACKER", "update_rows"]
