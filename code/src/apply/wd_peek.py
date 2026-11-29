"""Read-only Workday draft peek: open a URL in the persistent profile (signed in), read the CURRENT step's fields and
values, save a full-page screenshot. Clicks nothing (no Next, no Submit, no Apply).

    python -m apply.wd_peek URL OUT.png [--json OUT.json]

Use it to see what a PENDING / FAILED Workday draft holds before deciding on a fix (RUNBOOK_STUCK_JOB.md, step 3).
Open the Candidate Home / draft URL from the run's metrics (final_url) or the job URL."""
from __future__ import annotations

import argparse
import json
import sys


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("url")
    ap.add_argument("out_png")
    ap.add_argument("--json")
    ap.add_argument("--wait-ms", type=int, default=8000)
    a = ap.parse_args(argv)
    from playwright.sync_api import sync_playwright
    from . import workday
    from .browser import first_page, open_context
    with sync_playwright() as p, open_context(p, headed=True, persistent=True) as ctx:
        page = first_page(ctx)
        page.goto(a.url, wait_until="domcontentloaded")
        page.wait_for_timeout(a.wait_ms)
        snap, step = workday.read_step(page)
        rows = [{"key": f.key, "type": f.type, "label": f.label[:120], "required": f.required, "value": f.value[:200],
                 "group": f.extra.get("group", ""), "section": f.section, "errors": f.errors} for f in snap.fields]
        print("URL", page.url)
        print("STEP", step, "| page errors:", snap.page_errors[:5])
        for r in rows:
            print("FIELD", r["key"], r["type"], repr(r["label"][:70]), "value", repr(r["value"][:60]), "req", r["required"])
        page.screenshot(path=a.out_png, full_page=True)
        if a.json:
            with open(a.json, "w", encoding="utf-8") as fh:
                json.dump({"url": page.url, "step": step, "page_errors": snap.page_errors, "fields": rows}, fh,
                          ensure_ascii=False, indent=1)
    return 0


if __name__ == "__main__":
    sys.exit(main())
