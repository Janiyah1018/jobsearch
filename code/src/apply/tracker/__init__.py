"""Tracker sync: Ryan's Excel (record of truth, Mac) <-> .data/state/applications.jsonl (working copy) via an outbox.

    bin/apply tracker pull            # Excel -> .data/state/applications.jsonl (Ryan's edits win)
    bin/apply tracker status          # pending / applied / conflict changes in the outbox
    bin/apply tracker apply-outbox    # pending changes -> Excel in place (machine that owns the Excel)

Modules: mirror (Excel <-> JSONL rows, effective view), outbox (append-only change log), excel_apply (in-place write).
"""
