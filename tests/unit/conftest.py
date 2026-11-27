"""Unit tests never see this machine's local.toml or Ryan's real tracker (data dirs may exist next to the code)."""
import pytest

from apply import config


@pytest.fixture(autouse=True)
def _isolate_machine_config(monkeypatch, tmp_path_factory):
    d = tmp_path_factory.mktemp("cfg")
    monkeypatch.setenv("APPLY_CONFIG", str(d / "no-local.toml"))
    monkeypatch.setenv("APPLY_TRACKER", str(d / "no-tracker.xlsx"))
    monkeypatch.delenv("APPLY_LIVE_TRACKER", raising=False)
    config.reload()
    yield
    config.reload()
