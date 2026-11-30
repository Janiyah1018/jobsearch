"""Persistent profile: exclusive lock and no obvious automation flags."""
import pytest

pytestmark = pytest.mark.browser

from apply import browser as B


def test_profile_lock_is_exclusive(tmp_path):
    prof = tmp_path / "profile"
    with B.profile_lock(prof):
        with pytest.raises(B.ProfileBusy):
            with B.profile_lock(prof):
                pass
    with B.profile_lock(prof):  # released after use
        pass


def test_persistent_context_settings(tmp_path, monkeypatch):
    from playwright.sync_api import sync_playwright
    monkeypatch.setenv("APPLY_BROWSER_CHANNEL", "chromium")  # bundled build is enough for the settings check
    with sync_playwright() as p, B.open_context(p, headed=False, profile_dir=tmp_path / "prof") as ctx:
        pg = B.first_page(ctx)
        info = pg.evaluate("""() => ({wd: navigator.webdriver, lang: navigator.language,
            tz: Intl.DateTimeFormat().resolvedOptions().timeZone, w: innerWidth})""")
    assert info["wd"] is False
    assert info["lang"] == "en-US" and info["tz"] == "America/New_York" and info["w"] == B.VIEWPORT["width"]
    assert (tmp_path / "prof").exists()
