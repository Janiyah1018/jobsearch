from apply import rules
from apply.answer_planner import Context, enforce
from apply.form_reader import Field


def _field(key, label, type_="text", required=True, options=None, value=""):
    return Field(key=key, frame_index=0, apply_id=key, type=type_, label=label, required=required,
                 value=value, options=options or [], errors=[],
                 option_ids=[f"{key}-{i}" for i in range(len(options or []))])


CTX = Context(all_info="", form_answers="", resume_text="", role_category="SWE",
              salary=rules.choose_salary("SWE"))


def test_forbidden_employer_detects_lucina():
    assert rules.is_forbidden_employer("Lucina - Personal AI Agent")
    assert rules.is_forbidden_employer("Lucina — Personal AI Agent")
    assert rules.is_forbidden_employer("lucina personal ai agent")
    assert not rules.is_forbidden_employer("PricewaterhouseCoopers (PwC)")
    assert not rules.is_forbidden_employer("SDIC Securities")


def test_current_company_value_is_the_lab():  # Ryan 2026-11-14: lab name, not CMU, not PwC
    assert rules.current_company_value() == "Augmented Design Capability Studio"
    assert rules.CURRENT_COMPANY == "Augmented Design Capability Studio"
    assert rules.current_title_value() == "Research Assistant"
    assert "PricewaterhouseCoopers (PwC)" in rules.ALLOWED_EMPLOYERS
    assert "SDIC Securities" in rules.ALLOWED_EMPLOYERS


def test_enforce_replaces_lucina_on_current_company():
    fields = [_field("c", "Current company", required=False)]
    out = enforce(fields, [{"key": "c", "action": "fill", "value": "Lucina - Personal AI Agent"}], CTX)
    assert out[0].action == "fill"
    assert out[0].value == "Augmented Design Capability Studio"
    assert out[0].enforced == "current_company"


def test_enforce_replaces_past_internship_on_current_company():
    fields = [_field("c", "Current company", required=False)]
    out = enforce(fields, [{"key": "c", "action": "fill", "value": "PwC"}], CTX)
    assert out[0].value == "Augmented Design Capability Studio" and out[0].enforced == "current_company"


def test_enforce_keeps_lab_name_variants():
    fields = [_field("c", "Current employer", required=False)]
    v = "CMU HCII - Augmented Design Capability Studio"
    out = enforce(fields, [{"key": "c", "action": "fill", "value": v}], CTX)
    assert out[0].value == v


def test_current_title_is_research_assistant():
    fields = [_field("t", "Current Job Title")]
    out = enforce(fields, [{"key": "t", "action": "fill", "value": "IT Consulting Intern"}], CTX)
    assert out[0].value == "Research Assistant" and out[0].enforced == "current_title"
    assert not rules.is_current_title_question("Job Title")  # experience-entry title is not "current title"


def test_enforce_replaces_lucina_on_employer_field():
    fields = [_field("e", "Most recent employer")]
    out = enforce(fields, [{"key": "e", "action": "fill", "value": "Lucina Personal AI Agent"}], CTX)
    assert out[0].value == "Augmented Design Capability Studio"
    assert out[0].enforced == "employer"


def test_is_current_company_question():
    assert rules.is_current_company_question("Current company")
    assert rules.is_current_company_question("Current employer")
    assert not rules.is_current_company_question("Email")
