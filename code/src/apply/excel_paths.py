"""Where Ryan's live workbooks are (compat shim over apply.config; prefer config.path("tracker")).

The record of truth is the Excel on Ryan's Mac (repo tracking/). Writers edit it in place, read it back after the
write, and never leave a .bak / .backup-*.xlsx / tracking/backups copy (rules/WORKFLOW.md §6). Whether this
machine may write it live is config tracking.live_excel_write.
"""
from pathlib import Path

from . import config

PROJECT = config.data_root()
PC_PROJECT = PROJECT            # legacy name (was E:\自动投递工作流v2 on the old PC)
PC_TRACKING = config.path("tracking_dir")
LIVE_TRACKER: Path = config.path("tracker")
LIVE_ACCOUNTS: Path = config.path("accounts")
