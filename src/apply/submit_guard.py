"""The single protected Submit path.

Only SubmitGuard.click_submit() may click a final Submit button anywhere in apply-v2 (generic runner and Workday).
A click is allowed only when ALL of these hold:
  1. the final gate approved this submission moments ago (approve() -> single use, expires after APPROVAL_TTL_S);
  2. the per-job lock file <run_dir>/submit.attempted does not exist yet;
  3. the Submit locator matches exactly one element.
The lock is written BEFORE the click, so a crash mid-click still counts as "clicked". A clicked Submit whose outcome is
not confirmed is UNCONFIRMED (未提交, resubmit_safe=False) and is never retried automatically.

The only second click is the employer's email-code continuation (enter code -> press Submit again), which is the same
submission; it needs continuation=True, the lock written by this same guard, and is allowed once.
"""
from __future__ import annotations

import json
import logging
import time
from pathlib import Path
from typing import Optional

log = logging.getLogger("apply.submit_guard")

LOCK_NAME = "submit.attempted"
APPROVAL_TTL_S = 120.0


class SubmitBlocked(RuntimeError):
    """Raised instead of clicking when a Submit precondition fails."""


class SubmitGuard:
    def __init__(self, run_dir: Path, ttl_s: float = APPROVAL_TTL_S):
        self.run_dir = Path(run_dir)
        self.lock = self.run_dir / LOCK_NAME
        self.ttl_s = ttl_s
        self._approved_at: Optional[float] = None
        self._clicked = False
        self._continued = False
        self.log: list[dict] = []

    # -- state
    @property
    def locked(self) -> bool:
        return self.lock.exists()

    @property
    def clicked(self) -> bool:
        return self._clicked

    def approve(self, why: str = "final gate passed") -> None:
        self._approved_at = time.monotonic()
        self._note("approve", why)

    def revoke(self, why: str = "") -> None:
        self._approved_at = None
        self._note("revoke", why)

    def approved(self) -> bool:
        return self._approved_at is not None and time.monotonic() - self._approved_at <= self.ttl_s

    # -- the only Submit click
    def click_submit(self, locator, *, continuation: bool = False, timeout: int = 10000) -> None:
        if continuation:
            if not (self._clicked and self.locked) or self._continued:
                self._refuse("continuation click without this run's first Submit, or already used")
            self._continued = True
        else:
            if self.locked:
                self._refuse(f"{LOCK_NAME} lock already exists: Submit was clicked before for this job; never resubmit")
            if not self.approved():
                self._refuse("no fresh final-gate approval")
        try:
            n = locator.count()
        except Exception as e:  # noqa: BLE001
            self._refuse(f"cannot count Submit locator: {e!r}"[:200])
        if n != 1:
            self._refuse(f"Submit selector matched {n} elements (need exactly 1)")
        if not continuation:
            self.run_dir.mkdir(parents=True, exist_ok=True)
            self.lock.write_text(time.strftime("%Y-%m-%d %H:%M:%S %z"), encoding="utf-8")
            self._approved_at = None  # single use
            self._clicked = True
        self._note("click", "continuation" if continuation else "submit")
        locator.click(timeout=timeout)

    def _refuse(self, why: str) -> None:
        self._note("refused", why)
        log.warning("SUBMIT REFUSED: %s", why)
        raise SubmitBlocked(why)

    def _note(self, event: str, why: str) -> None:
        self.log.append({"at": time.strftime("%H:%M:%S"), "event": event, "why": why})
        try:
            self.run_dir.mkdir(parents=True, exist_ok=True)
            (self.run_dir / "submit_guard_log.json").write_text(json.dumps(self.log, indent=2), encoding="utf-8")
        except Exception:  # noqa: BLE001
            pass
