import pytest
pytestmark = pytest.mark.browser
"""Checkboxes with distinct names inside one fieldset are one checkbox_group (Ashby style), not N required boxes."""
from pathlib import Path

from apply.answer_planner import PlannedAction
from apply.form_filler import FormFiller
from apply.form_reader import read_page

MOCK = Path(__file__).parent / "mock_forms" / "checkbox_group.html"


def test_fieldset_checkboxes_become_one_group():
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True)
        page = b.new_page()
        page.goto(MOCK.as_uri())
        snap = read_page(page)
        groups = [f for f in snap.fields if f.type == "checkbox_group"]
        assert len(groups) == 1 and groups[0].options == ["Product", "Infra", "Security"]
        assert "engineering role" in groups[0].label
        assert [f.type for f in snap.fields if "privacy" in f.label] == ["checkbox"]  # lone consent box unchanged
        r = FormFiller(page, "/tmp/x.pdf").apply(snap, [PlannedAction(groups[0].key, "select", ["Infra", "Security"])])
        assert r[0].ok and page.evaluate("[c1.checked, c2.checked, c0.checked]") == [True, True, False]
        b.close()
