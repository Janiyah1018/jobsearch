"""Scan Gmail for employer application-status mail and update the tracker."""

from apply.mail_sync.pipeline import run_sync

__all__ = ["run_sync"]
