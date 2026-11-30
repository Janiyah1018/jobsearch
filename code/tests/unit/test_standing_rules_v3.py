"""Standing answers added 2026-11-09 (batch 2 follow-up)."""
from pathlib import Path
import pytest

pytestmark = pytest.mark.browser
from apply import rules
from apply.answer_planner import enforce, Context, PlannedAction
from apply.form_reader import Field

ALL_INFO = "Remote availability: from November 2, 2026\nSummer 2027 availability: May 1, 2027 – September 1, 2027.\n"

def ctx(job="Acme - Software Engineer Intern (Summer 2027)\nLocation San Francisco, CA"):
    return Context(all_info=ALL_INFO, form_answers="", resume_text="", role_category="SWE",
                   salary=rules.choose_salary("SWE"), job_context=job)

def F(key, typ, label, req=True, options=None, **kw):
    f = Field(key=key, frame_index=0, apply_id=key, type=typ, label=label, required=req, value="", options=options or [], errors=[])
    for k, v in kw.items():
        setattr(f, k, v)
    return f

def one(f, action, value=None, reason="", c=None):
    return enforce([f], [{"key": f.key, "action": action, "value": value, "reason": reason}], c or ctx())[0]

# --- SMS / WhatsApp / other roles
def test_text_consent_radio_yes_even_if_model_said_no():
    f = F("s", "radio", "Check Yes or No to indicate your agreement to receive text message updates regarding your job application.",
          options=["Yes - I consent to receiving text messages", "No - I do not consent to receiving text messages"])
    a = one(f, "select", "No - I do not consent to receiving text messages")
    assert a.value == "Yes - I consent to receiving text messages" and a.enforced == "standing_yes"

def test_sms_whatsapp_checkboxes_checked():
    assert one(F("a", "checkbox", "SMS"), "pending").action == "check"
    assert one(F("b", "checkbox", "WhatsApp"), "pending").action == "check"

def test_other_roles_yes():
    f = F("o", "checkbox_group", "I authorize the RV Tech Talent Acquisition team to consider me for other job opportunities within RV Tech", options=["Yes", "No"])
    assert one(f, "pending").value == ["Yes"]
    g = F("g", "button_group", "Would you like to be considered for other positions at Acme?", options=["Yes", "No"])
    assert one(g, "pending").value == "Yes"

# --- graduation year without 2028
YEARS = ["Year..."] + [str(y) for y in range(2027, 1907, -1)]

def test_grad_year_missing_2028_pending():
    a = one(F("y", "select", "End Date", options=YEARS), "select", "2028")
    assert a.action == "pending" and a.reason == "no 2028 graduation year option"
    b = one(F("y2", "select", "Expected graduation year", options=YEARS), "pending", None, "2028 missing")
    assert b.reason == "no 2028 graduation year option"

def test_grad_year_present_or_start_or_experience_untouched():
    assert one(F("y", "select", "End Date", options=YEARS + ["2028"]), "select", "2028").action == "select"
    assert one(F("s", "select", "Start Date", options=YEARS), "select", "2025").action == "select"
    e = F("e", "select", "End Date", options=YEARS, entry_kind="experience", entry_index=0)
    assert one(e, "select", "2026").action == "select"

# --- earliest start date
def test_start_date_uses_summer_availability():
    f = F("d", "text", "What is your earliest potential start date?", placeholder="Pick date...", extra={"date_picker": True})
    assert one(f, "fill", "11/02/2026").value == "05/01/2027"
    t = F("t", "text", "What is your earliest preferred start date if hired?")
    assert one(t, "fill", "November 2, 2026").value == "May 1, 2027"

def test_start_date_not_overridden_for_fall_or_offcycle():
    f = F("d", "text", "Earliest start date", placeholder="MM/DD/YYYY")
    c = ctx("Acme - Software Engineer Co-op (Fall 2027)\nThis is a 6-month co-op starting in September")
    assert one(f, "fill", "09/01/2027", c=c).value == "09/01/2027"

# --- locations
def test_multi_location_select_all():
    f = F("l", "combobox", "Which of the following locations are you open to living and working in Summer 2027?",
          options=["Austin, TX", "New York City, NY", "San Francisco, CA"], extra={"multi": True})
    a = one(f, "pending")
    assert a.value == ["Austin, TX", "New York City, NY", "San Francisco, CA"]
    g = F("g", "checkbox_group", "Please indicate all of the locations that you would be interested in working",
          options=["New York, NY", "San Francisco, CA", "None of the above"])
    assert one(g, "select", ["New York, NY"]).value == ["New York, NY", "San Francisco, CA"]

def test_single_location_ranking():
    opts = ["Austin, TX", "New York City, NY", "Chicago, IL", "Springfield, PA"]
    f = F("r", "select", "Which office do you prefer?", options=opts)
    assert one(f, "select", "Austin, TX", c=ctx("Acme - SWE Intern\nLocation Remote")).value == "Chicago, IL"
    assert one(f, "select", "Austin, TX", c=ctx("Acme - SWE Intern\nLocation Springfield, PA")).value == "Springfield, PA"
    h = F("h", "radio", "From which US hub do you prefer to work?", options=["New York", "San Francisco", "Either"])
    assert one(h, "select", "New York").value == "Either"
    assert one(F("x", "select", "Which office do you prefer?", options=["Austin, TX", "Seattle, WA"]), "select", "Seattle, WA").value == "Seattle, WA"

def test_current_location_not_treated_as_preference():
    assert not rules.is_location_preference_question("Current Location")
    assert not rules.is_location_preference_question("Location (City)")

# --- browser: multi-select filler + confirmation banner
MOCK = Path(__file__).resolve().parent / "mock_forms" / "multi_select.html"

@pytest.fixture(scope="module")
def page():
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True)
        pg = b.new_page()
        yield pg
        b.close()

def test_reader_flags_multi_and_filler_selects_all(page):
    from apply.form_reader import read_page
    from apply.form_filler import FormFiller
    from apply.runner import harvest_combobox_options
    page.goto(MOCK.as_uri())
    snap = read_page(page)
    f = next(x for x in snap.fields if "locations" in x.label)
    assert f.type == "combobox" and f.extra.get("multi") and f.for_llm().get("multiple")
    harvest_combobox_options(page, snap)
    assert set(f.options) == {"Austin, TX", "New York City, NY", "San Francisco, CA"}
    a = enforce([f], [{"key": f.key, "action": "pending"}], ctx())[0]
    r = FormFiller(page, "/dev/null").apply(snap, [a])[0]
    assert r.ok, r.as_dict()
    chips = page.eval_on_selector_all(".select__multi-value__label", "els => els.map(e => e.innerText)")
    assert chips == ["Austin, TX", "New York City, NY", "San Francisco, CA"]

def test_confirmation_banner_and_sidecar(page, tmp_path):
    import json
    from apply.runner import _confirmation_shot, RunResult
    page.set_content("<h1>Thank you for applying.</h1><p>Your application has been received.</p>")
    res = RunResult(url="https://job-boards.greenhouse.io/figma/jobs/6178851004")
    res.confirmation_text = "Thank you for applying"
    path = _confirmation_shot(page, tmp_path, res, "Figma - Data Engineer Intern (2027)")
    assert Path(path).exists()
    banner = page.inner_text("#apply-v2-confirmation-banner")
    assert "Figma - Data Engineer Intern (2027)" in banner and "6178851004" in banner
    side = json.loads((tmp_path / "submission-confirmation.json").read_text())
    assert side["posting_url"].endswith("6178851004") and side["job"].startswith("Figma")
