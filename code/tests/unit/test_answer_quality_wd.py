"""Item A1 (2026-11-14): Workday answer quality - preferred first name the applicant, no duplicate phone-code chip, distinct
preferred locations, salary from the posting, postgraduate intent No."""
from apply import rules, workday
from apply.answer_planner import SYSTEM_PROMPT
from apply.runner import adopt_jd_pay
from test_github_transcript import F, ctx, enforce


def _f(key, typ, label, req=True, value="", name="", group="", options=None):
    f = F(key, typ, label, req)
    f.value, f.name, f.options = value, name, list(options or [])
    if group:
        f.extra["group"] = group
    return f


def test_name_kinds():
    assert rules.name_field_kind("First Name") == "first"
    assert rules.name_field_kind("First Name", "preferredName--firstName") == "preferred_first"
    assert rules.name_field_kind("First Name *", "Preferred Name") == "preferred_first"
    assert rules.name_field_kind("Last Name", "Preferred Name") == "preferred_last"
    assert rules.name_field_kind("Legal First Name", "preferred") == "first"
    assert rules.name_field_kind("Preferred First Name") == "preferred_first"
    assert rules.name_field_kind("Preferred Name") == "preferred_first"
    for full in ("Name", "Full Name", "Legal Name", "Full legal name"):
        assert rules.name_field_kind(full) == "full", full
    for other in ("Company Name", "School Name", "Name of your referrer", "Hiring manager name", "Username"):
        assert rules.name_field_kind(other) is None, other
    assert rules.name_value("preferred_first") == rules.PREFERRED_FIRST_NAME
    assert rules.name_value("full") == rules.LEGAL_FULL_NAME
    assert rules.LEGAL_FIRST_NAME != rules.PREFERRED_FIRST_NAME
    assert rules.is_preferred_name_toggle("I have a preferred name")
    assert not rules.is_preferred_name_toggle("Preferred Name")


def test_workday_legal_and_preferred_first_name():
    """Both fields are labelled 'First Name'; the one under 'Preferred Name' must not keep the legal first name."""
    legal_first, pref_first, last = rules.LEGAL_FIRST_NAME, rules.PREFERRED_FIRST_NAME, rules.LAST_NAME
    legal = _f("wd3", "text", "First Name", name="legalName--firstName", group="My Information")
    toggle = _f("wd5", "checkbox", "I have a preferred name", req=False)
    pref = _f("wd6", "text", "First Name", value=legal_first, name="preferredName--firstName", group="Preferred Name")
    pref_last = _f("wd7", "text", "Last Name", value=last, group="Preferred Name")
    model = [{"key": "wd3", "action": "fill", "value": legal_first}, {"key": "wd5", "action": "skip"},
             {"key": "wd6", "action": "skip"}, {"key": "wd7", "action": "skip"}]
    out = {a.key: a for a in enforce([legal, toggle, pref, pref_last], model, ctx())}
    assert out["wd3"].action == "fill" and out["wd3"].value == legal_first
    assert out["wd5"].action == "check"
    assert out["wd6"].action == "fill" and out["wd6"].value == pref_first
    assert out["wd7"].action == "skip"           # already the last name


def test_preferred_first_name_without_group_heading_uses_label():
    out = enforce([_f("p", "text", "Preferred First Name", req=False)],
                  [{"key": "p", "action": "fill", "value": rules.LEGAL_FIRST_NAME}], ctx())[0]
    assert out.value == rules.PREFERRED_FIRST_NAME


def test_name_field_never_gets_display_form():
    """A full-name field must get the legal name, never 'Legal (Preferred) Last'."""
    mixed = f"{rules.LEGAL_FIRST_NAME} ({rules.PREFERRED_FIRST_NAME}) {rules.LAST_NAME}"
    for label in ("Name", "Full Name"):
        out = enforce([_f("n", "text", label)], [{"key": "n", "action": "fill", "value": mixed}], ctx())[0]
        assert out.action == "fill" and out.value == rules.LEGAL_FULL_NAME, label
    assert mixed not in SYSTEM_PROMPT.split("\n")[0]


def test_phone_code_chip_matches_long_country_name():
    assert rules.same_choice("United States (+1)", "United States of America (+1)")
    assert rules.same_choice("+1", "United States of America (+1)")
    assert rules.same_choice("USA", "United States of America")
    assert not rules.same_choice("Canada (+1)", "United States of America (+1)")
    assert not rules.same_choice("Indeed", "LinkedIn")
    assert rules.unique_chips(["United States of America (+1)", "United States of America (+1)"]) == ["United States of America (+1)"]

    class A:
        action, value = "select", "United States (+1)"
    f = _f("wd13", "combobox", "Country Phone Code", value="United States of America (+1)")
    assert workday.already_has_value(f, A()) == "United States of America (+1)"   # kept, no second chip


def test_preferred_location_slot_variants_stay_distinct():
    assert rules.preferred_location_slot("Location Preference #2") == 2
    assert rules.preferred_location_slot("Second choice location") == 2
    assert rules.preferred_location_slot("3rd choice office") == 3
    assert rules.preferred_location_slot("Preferred office 1") == 1
    assert rules.preferred_location_slot("What is your preferred geographic location?") is None
    opts = ["Select One", "Seattle, Washington", "Chicago, Illinois", "New York, New York", "San Francisco, California"]
    labels = ["First choice location", "Second choice location", "Third choice location"]
    fields = []
    for i, lab in enumerate(labels):
        f = _f(f"l{i}", "select", lab, options=opts)
        fields.append(f)
    model = [{"key": f.key, "action": "select", "value": "San Francisco, California"} for f in fields]
    vals = [a.value for a in enforce(fields, model, ctx())]
    assert vals == ["San Francisco, California", "Chicago, Illinois", "New York, New York"]


def test_salary_uses_posting_minimum_on_workday_text():
    c = ctx()
    adopt_jd_pay(c, "Summer 2027 Intern\nThe hourly pay range for this role is $54 - $70 per hour.\nApply")
    assert c.salary.amount == 54 and c.salary.unit == "hour"
    f = _f("s", "text", "What are your salary expectations?")
    out = enforce([f], [{"key": "s", "action": "fill", "value": "$30/hour"}], c)[0]
    assert out.enforced == "salary" and "54" in str(out.value)


def test_postgraduate_intent_no_with_tbd_options():
    f = _f("q", "radio", "Do you intend to enroll in a postgraduate degree following completion of this internship?",
           options=["Yes", "No", "Maybe", "TBD"])
    out = enforce([f], [{"key": "q", "action": "pending"}], ctx())[0]
    assert out.action == "select" and out.value == "No"
