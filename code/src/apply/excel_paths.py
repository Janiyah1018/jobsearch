"""Workbook locations (compat shim over apply.config; prefer config.path("tracker")).

The record of truth is the Excel on the machine with tracking.live_excel_write. Writers edit it in place,
read it back, and never leave a .bak copy. Paths resolve on each access so tests can point JOBAPPLY_HOME
at a fixture.
"""
from pathlib import Path

from . import config


def __getattr__(name: str):
    if name in {"PROJECT", "PC_PROJECT"}:
        return config.data_root()
    if name == "PC_TRACKING":
        return config.path("tracking_dir")
    if name == "LIVE_TRACKER":
        return config.path("tracker")
    if name == "LIVE_ACCOUNTS":
        return config.path("accounts")
    raise AttributeError(name)
