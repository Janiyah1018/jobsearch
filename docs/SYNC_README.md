# Sync and Excel writes

Never touch `E:\自动投递工作流` (the old project is read-only).

## Code and docs

The live source for P1/P2 code is `/workspace/apply-v2` on the box. After a code change, copy the changed source files to `E:\自动投递工作流v2` on Ryan's PC and hash-verify. Do not use a staged `.new.xlsx` or a box-side rewrite to update Excel as part of a code sync.

Source-file `.bak-YYYYMMDD-HHMM` copies next to `.py` / `.md` files (from earlier code syncs) are unrelated to Excel and may be left in place.

## Excel (live files only, no backups)

Ryan's rule (2026-11-10): updates to these two workbooks must edit the live file directly on the PC:

- `E:\自动投递工作流v2\tracking\tech投递2027.xlsx` (`apply.tracker_write`, `apply.excel_paths.LIVE_TRACKER`)
- `E:\自动投递工作流v2\tracking\公司账号.xlsx` (`apply.accounts.append_account`, `apply.excel_paths.LIVE_ACCOUNTS`)

How to write:

1. Run the writer on the PC (machine-targeted shell / a PC-side Python script) against the live path above.
2. Do **not** copy the workbook to the box, edit it, and copy it back.
3. Do **not** replace the live file with a staged `*.new.xlsx` or `*.updated.xlsx`.
4. Do **not** create any backup: no `.bak`, no `*.backup-*.xlsx`, no `tracking\backups` folder, no retention copies.
5. Verify by reading the live file back (company / role / status / links for the tracker; company / email / password-match for accounts). Never print the password column (`PW`) from `公司账号.xlsx`.

Older notes that say "back up the PC file, then replace it with a box-built workbook" are obsolete, including the Excel steps in `/workspace/realtest/morning_sync/SYNC_README.md`.
