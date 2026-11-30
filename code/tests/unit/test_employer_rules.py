from apply import rules
from apply.answer_planner import Context, enforce
from apply.form_reader import Field


def _field(key, label, type_="text", required=True, options=None, value=""):
    return Field(key=key, frame_index=0, apply_id=key, type=type_, label=label, required=required,
                 value=value, options=options or [], errors=[],
                 option_ids=[f"{key}-{i}" for i in range(len(options or []))])


CTX = Context(all_info="", form_answers="", resume_text="", role_category="SWE",
              salary=rules.choose_salary("SWE"))


def test_forbidden_employer_detects_personal_project():
    assert rules.is_forbidden_employer("Sideproject Labs")
    assert rules.is_forbidden_employer("sideproject — toy agent")
    assert rules.is_forbidden_employer("Toy Agent")
    assert not rules.is_forbidden_employer(rules.CURRENT_COMPANY)
    assert not rules.is_forbidden_employer(rules.ALLOWED_EMPLOYERS[0])


def test_current_company_value_comes_from_profile():
    assert rules.current_company_value() == rules.CURRENT_COMPANY
    assert rules.current_title_value() == "Research Assistant"
    assert rules.CURRENT_COMPANY in rules.ALLOWED_EMPLOYERS
    assert len(rules.ALLOWED_EMPLOYERS) == len(rules.EXPERIENCE_ENTRIES)


def test_enforce_replaces_lucina_on_current_company():
    fields = [_field("c", "Current company", required=False)]
    out = enforce(fields, [{"key": "c", "action": "fill", "value": "Sideproject Labs"}], CTX)
    assert out[0].action == "fill"
    assert out[0].value == rules.CURRENT_COMPANY
    assert out[0].enforced == "current_company"


def test_enforce_replaces_past_internship_on_current_company():
    fields = [_field("c", "Current company", required=False)]
    out = enforce(fields, [{"key": "c", "action": "fill", "value": "Some Past Internship"}], CTX)
    assert out[0].value == rules.CURRENT_COMPANY and out[0].enforced == "current_company"


def test_enforce_keeps_lab_name_variants():
    fields = [_field("c", "Current employer", required=False)]
    v = f"Lab - {rules.CURRENT_COMPANY}"
    out = enforce(fields, [{"key": "c", "action": "fill", "value": v}], CTX)
    assert out[0].value == v


def test_current_title_is_research_assistant():
    fields = [_field("t", "Current Job Title")]
    out = enforce(fields, [{"key": "t", "action": "fill", "value": "IT Consulting Intern"}], CTX)
    assert out[0].value == "Research Assistant" and out[0].enforced == "current_title"
    assert not rules.is_current_title_question("Job Title")  # experience-entry title is not "current title"


def test_enforce_replaces_lucina_on_employer_field():
    fields = [_field("e", "Most recent employer")]
    out = enforce(fields, [{"key": "e", "action": "fill", "value": "Sideproject Labs"}], CTX)
    assert out[0].value == rules.CURRENT_COMPANY
    assert out[0].enforced == "employer"


def test_is_current_company_question():
    assert rules.is_current_company_question("Current company")
    assert rules.is_current_company_question("Current employer")
    assert not rules.is_current_company_question("Email")


def test_lab_entry_is_current_with_no_end_date():
    from apply.answer_planner import PlannedAction, _enforce_experience_entry
    from apply.form_reader import Field
    from apply import rules
    assert [e["current"] for e in rules.EXPERIENCE_ENTRIES] == [False, False, True]
    assert rules.is_currently_work_label("I currently work here") and not rules.is_currently_work_label("Company")
    assert rules.is_end_date_label("To") and rules.is_end_date_label("End Date") and not rules.is_end_date_label("From")
    def fld(label, typ, idx):
        f = Field(key=f"k{idx}{label}", frame_index=0, apply_id="x", type=typ, label=label, required=False, value="", options=[], errors=[])
        f.entry_kind = "experience"
        f.entry_index = idx
        return f
    cur = fld("I currently work here", "checkbox", 2)
    assert _enforce_experience_entry(cur, PlannedAction(cur.key, "uncheck", None, "")).action == "check"
    past = fld("I currently work here", "checkbox", 0)
    assert _enforce_experience_entry(past, PlannedAction(past.key, "check", None, "")).action == "uncheck"
    end = fld("To", "text", 2)
    assert _enforce_experience_entry(end, PlannedAction(end.key, "fill", "06/2026", "")).action == "skip"
    end0 = fld("To", "text", 0)
    assert _enforce_experience_entry(end0, PlannedAction(end0.key, "fill", "09/2026", "")).action == "fill"
