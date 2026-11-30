"""Repeatable sections (work experience / education): detect, add entries, fill each from EXPERIENCE_ENTRIES."""
from pathlib import Path

import pytest

pytestmark = pytest.mark.browser

from apply import rules
from apply.answer_planner import AnswerPlanner, Context, enforce
from apply.form_filler import FormFiller
from apply.form_reader import Field, read_page
from apply.runner import ensure_entries, run_application

from fake_llm import FakeClient

MOCK = Path(__file__).parent / "mock_forms"
COMPANIES = [e["company"] for e in rules.EXPERIENCE_ENTRIES]


@pytest.fixture(scope="module")
def browser():
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True)
        yield b
        b.close()


@pytest.fixture
def page(browser):
    pg = browser.new_page()
    yield pg
    pg.close()


def _ctx():
    return Context(all_info="School: Example University", form_answers="", resume_text="", role_category="SWE",
                   salary=rules.choose_salary("SWE"), job_context="Mock - SWE Intern", resume_path="/tmp/x.pdf")


# ----------------------------------------------------------------- pure rules
def test_assign_entries_by_repeated_first_label():
    items = [{"section": "Work Experience", "label": l} for l in ("Company", "Title", "Company", "Title", "Company")]
    items += [{"section": "Education", "label": "School"}, {"section": "Personal Info", "label": "Phone"}]
    assert rules.assign_entries(items) == [("experience", 0), ("experience", 0), ("experience", 1), ("experience", 1),
                                           ("experience", 2), ("education", 0), None]


def test_assign_entries_by_numbered_heading():
    items = [{"section": "Work Experience 1", "label": "Job Title"}, {"section": "Work Experience 1", "label": "From"},
             {"section": "Work Experience 2", "label": "Job Title"}, {"section": "Education 1", "label": "School"}]
    assert rules.assign_entries(items) == [("experience", 0), ("experience", 0), ("experience", 1), ("education", 0)]


def test_add_button_classification():
    for t in ("Add", "+ Add another", "Add Another", "Add Work Experience", "+ Add Education"):
        assert rules.is_add_entry_button(t), t
        assert rules.classify_button(t) is None, t  # never mistaken for Next/Submit
    for t in ("Add file", "Attach resume", "Add cover letter", "Additional information", "Submit"):
        assert not rules.is_add_entry_button(t), t


def test_experience_entries_never_lucina():
    assert [e["short"] for e in rules.EXPERIENCE_ENTRIES] == ["Northwind", "Contoso Securities", "Example Studio"]
    assert not any(rules.is_forbidden_employer(e["company"] + e["title"]) for e in rules.EXPERIENCE_ENTRIES)


def test_enforce_sets_company_per_entry_and_blocks_lucina():
    fields = [Field(f"0:c{i}", 0, f"c{i}", "text", "Company Name", True, "", [], [], entry_kind="experience", entry_index=i)
              for i in range(4)]
    fields.append(Field("0:d1", 0, "d1", "textarea", "Description", False, "", [], [], entry_kind="experience", entry_index=1))
    raw = [{"key": f.key, "action": "fill", "value": "Sideproject Labs"} for f in fields]
    acts = {a.key: a for a in enforce(fields, raw, _ctx())}
    assert [acts[f"0:c{i}"].value for i in range(3)] == COMPANIES  # not all forced to the current company
    assert acts["0:c3"].action == "skip"                           # no 4th entry exists
    assert acts["0:d1"].action == "skip"                           # Lucina in free text is dropped too


# --------------------------------------------------------------- browser: reader / filler / runner
def test_reader_detects_sections_and_add_buttons(page):
    page.goto((MOCK / "multi_entry.html").as_uri())
    snap = read_page(page)
    assert [b.kind for b in snap.add_buttons] == ["experience", "education"]
    assert snap.entry_count("experience") == 1 and snap.entry_count("education") == 1
    company = next(f for f in snap.fields if f.label == "Company")
    assert (company.entry_kind, company.entry_index) == ("experience", 0)
    assert next(f for f in snap.fields if f.label.startswith("First Name")).entry_kind is None
    assert not any(b.kind for b in snap.buttons if "add" in b.text.lower())


def test_ensure_entries_adds_up_to_targets(page):
    page.goto((MOCK / "multi_entry.html").as_uri())
    snap = ensure_entries(page, read_page(page), FormFiller(page, "/tmp/x.pdf"))
    assert snap.entry_count("experience") == 3
    assert snap.entry_count("education") == 1  # already had one, the school only
    idx = [f.entry_index for f in snap.fields if f.label == "Company"]
    assert idx == [0, 1, 2]
    # idempotent
    again = ensure_entries(page, snap, FormFiller(page, "/tmp/x.pdf"))
    assert again.entry_count("experience") == 3 and page.locator("#exp .entry").count() == 3


def test_workday_style_zero_entries_numbered_headings(page):
    page.goto((MOCK / "workday_entries.html").as_uri())
    snap = read_page(page)
    assert snap.entry_count("experience") == 0
    assert [b.kind for b in snap.add_buttons] == ["experience", "education", None]
    snap = ensure_entries(page, snap, FormFiller(page, "/tmp/x.pdf"))
    assert snap.entry_count("experience") == 3 and snap.entry_count("education") == 1
    assert page.evaluate("window.__websiteAdds") == 0  # unrelated repeatables are left alone
    city = next(f for f in snap.fields if f.label.startswith("City"))
    assert city.entry_kind is None


@pytest.mark.parametrize("mock,company_sel", [("multi_entry.html", "input[name='company[]']"),
                                              ("workday_entries.html", "#we input[id^=co]")])
def test_full_dry_run_fills_each_entry(page, mock, company_sel, tmp_path):
    client = FakeClient()
    res = run_application(page, (MOCK / mock).as_uri(), _ctx(), AnswerPlanner(_ctx(), client=client),
                          submit=False, run_dir=tmp_path)
    assert res.status == rules.READY_TO_SUBMIT, (res.errors, res.pending_items)
    assert page.evaluate("window.__submitted") is False and not res.submit_clicked
    companies = page.eval_on_selector_all(company_sel, "els => els.map(e => e.value)")
    assert companies == COMPANIES
    titles = page.eval_on_selector_all("input[name='title[]'], #we input[id^=jt]", "els => els.map(e => e.value)")
    assert titles == [e["title"] for e in rules.EXPERIENCE_ENTRIES]
    assert "Sideproject" not in page.content().split("<script")[0]
    assert any("EXPERIENCE_ENTRIES" in p for p in client.seen)
