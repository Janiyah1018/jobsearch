"""Point every test at the fake applicant under tests/fixtures/home before apply is imported."""
from __future__ import annotations

import os
from pathlib import Path

_HOME = Path(__file__).resolve().parent / "fixtures" / "home"
os.environ.setdefault("JOBAPPLY_HOME", str(_HOME))
os.environ.setdefault("JOBAPPLY_SECRETS", str(_HOME / "secrets"))
