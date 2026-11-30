"""Unit tests never see this machine's local.toml, the applicant's real tracker, or the real .data/state/ (outbox, mirror, mail
state, history) — data dirs may sit next to the code."""
import pytest

from apply import config

ISOLATED = {
    "APPLY_PATHS_CHANGES_DIR": "changes",
    "APPLY_PATHS_HISTORY_DIR": "history",
    "APPLY_PATHS_APPLICATIONS_MIRROR": "applications.jsonl",
    "APPLY_PATHS_TRACKER_SNAPSHOT": "tracker_rows.json",
    "APPLY_PATHS_MAIL_SYNC_DIR": "mail_sync",
    "APPLY_PATHS_INBOX_DIR": "inbox_from_bot",
}


@pytest.fixture(autouse=True)
def _isolate_machine_config(monkeypatch, tmp_path_factory):
    d = tmp_path_factory.mktemp("cfg")
    monkeypatch.setenv("APPLY_CONFIG", str(d / "no-local.toml"))
    monkeypatch.setenv("APPLY_TRACKER", str(d / "no-tracker.xlsx"))
    monkeypatch.setenv("APPLY_MAIL_STATE", str(d / "mail_state.json"))
    for k, v in ISOLATED.items():
        monkeypatch.setenv(k, str(d / v))
    monkeypatch.delenv("APPLY_LIVE_TRACKER", raising=False)
    config.reload()
    yield
    config.reload()
