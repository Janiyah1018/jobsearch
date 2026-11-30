"""Lever-style location typeahead: detect + type + wait past Loading + select suggestion."""
from pathlib import Path

import pytest

pytestmark = pytest.mark.browser

from apply.answer_planner import PlannedAction
from apply.form_filler import FormFiller
from apply.form_reader import read_page

MOCK = Path(__file__).resolve().parents[1] / "integration" / "mock_forms" / "lever_location.html"


@pytest.fixture(scope="module")
def page():
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        pg = browser.new_page()
        pg.goto(MOCK.as_uri(), wait_until="domcontentloaded")
        yield pg
        browser.close()


def test_reader_detects_lever_location_autocomplete(page):
    page.goto(MOCK.as_uri(), wait_until="domcontentloaded")
    snap = read_page(page)
    loc_fields = [f for f in snap.fields if f.type == "location_autocomplete"]
    assert len(loc_fields) == 1, [(f.label, f.type, f.name) for f in snap.fields]
    f = loc_fields[0]
    assert "location" in f.label.lower()
    assert f.name == "location"
    assert f.required
    assert f.extra.get("location_autocomplete") is True
    # plain company text field must NOT be misclassified
    org = next(x for x in snap.fields if x.name == "org")
    assert org.type == "text"


def test_filler_selects_suggestion_and_sets_selected_location(page):
    page.goto(MOCK.as_uri(), wait_until="domcontentloaded")
    snap = read_page(page)
    f = next(x for x in snap.fields if x.type == "location_autocomplete")
    filler = FormFiller(page, resume_path="/tmp/does-not-matter.pdf")
    results = filler.apply(snap, [PlannedAction(f.key, "fill", "Springfield", "test")])
    assert len(results) == 1
    assert results[0].ok, results[0].note or results[0].actual
    assert "Springfield, PA" in results[0].actual
    state = page.evaluate("""() => ({
      location: document.getElementById('location-input').value,
      selected: document.getElementById('selected-location').value,
    })""")
    assert state["location"] == "Springfield, PA, USA"
    assert "Springfield, PA, USA" in state["selected"]
    assert state["selected"].startswith("{")
