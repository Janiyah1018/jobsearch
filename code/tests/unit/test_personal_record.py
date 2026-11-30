"""Trial 3 (2026-11-14): sensitive background questions = No, drug-test willingness = Yes (the applicant t138u); Hispanic = No."""
from apply import rules
from apply.answer_planner import enforce, Context
from apply.form_reader import Field


def _ctx():
    return Context("", "", "", "SWE", rules.choose_salary("SWE"), "x")


def _plan(label, typ="select", options=("Yes", "No"), planned="Yes"):
    f = Field("k", 0, "k", typ, label, True, "", list(options) if options is not None else None, [])
    return enforce([f], [{"key": "k", "action": "select" if typ != "textarea" else "fill", "value": planned}], _ctx())[0]


def test_criminal_inquiry_questions_are_no():
    for q in ("Have you ever been convicted of a crime?",
              "Have you been convicted of a misdemeanor in the last 7 years?",
              "Do you have any pending criminal charges?",
              "Have you ever been convicted of a felony?",
              "Are you currently the subject of any pending inquiry by any governmental entity or licensing association "
              "(whether or not any action has yet been imposed) or has administrative action been imposed upon you by any "
              "governmental entity or licensing association?",
              "Are debarment proceedings pending or to your knowledge threatened?"):
        a = _plan(q)
        assert a.action == "select" and a.value == "No", (q, a)
        assert rules.forced_pending_reason(q) is None


def test_drug_test_willingness_is_yes():
    for q in ("If hired, are you willing to submit to a controlled substance test?",
              "Are you willing to take a pre-employment drug screen?"):
        a = _plan(q, planned="No")
        assert a.action == "select" and a.value == "Yes", (q, a)
    assert _plan("Have you ever failed a drug test?").value == "No"


def test_negated_wording_stays_pending():
    assert _plan("Are you free of any criminal convictions?").action == "pending"


def test_criminal_text_field_is_no():
    a = _plan("Please describe any criminal convictions (write None if none)", typ="textarea", options=None, planned="")
    assert a.value == "No"


def test_unrelated_questions_not_forced():
    for q in ("Do you have reliable transportation?", "Are you willing to travel?", "Who is your current employer?",
              "Are you legally authorized to work in the US?"):
        assert rules.forced_pending_reason(q) is None, q
        assert not rules.is_personal_record_question(q) and not rules.is_drug_test_willingness_question(q)


def test_fulltime_hours_during_internship_is_not_graduation_question():
    q = ("Application Questions 2 of 2: This internship requires availability for full-time hours (40 hours per week) during "
         "regular business hours (Monday–Friday). Are you available to work full-time (40 hours per week), Monday through "
         "Friday, during normal business hours throughout the internship period?")
    assert not rules.is_fulltime_grad_availability_question(q)
    assert rules.is_fulltime_grad_availability_question("When are you available to start full-time employment after graduation?")
    assert rules.is_fulltime_grad_availability_question("Earliest full-time start date")


def test_hispanic_question_is_no_never_decline():
    assert _plan("Are you Hispanic or Latino?").value == "No"
    a = _plan("Are you Hispanic or Latino?", options=("Yes", "No", "I do not wish to answer"), planned="I do not wish to answer")
    assert a.value == "No"
    a = _plan("Hispanic or Latino:", options=("Yes, Hispanic or Latino", "No, not Hispanic or Latino", "Decline to self identify"))
    assert a.value == "No, not Hispanic or Latino"
    assert not rules.is_standalone_hispanic_question("Please select your race:", ["Asian (Not Hispanic or Latino)"])


def test_school_major_labels_are_not_graduation_dates():
    for lab in ("Please indicate undergraduate university.", "Please indicate your undergraduate major.",
                "Please indicate your graduate major/specialty (if applicable)"):
        assert not rules.is_grad_question(lab), lab
    assert rules.is_grad_question("What is your current or most recent university graduation date?")
    assert rules.is_grad_question("Expected graduation date")
    assert rules.is_grad_question("Graduation year")


def test_degree_type_and_completion_date_text():
    from apply.answer_planner import enforce, Context
    from apply.form_reader import Field
    c = Context("", "", "", "SWE", rules.choose_salary("SWE"), "x")
    lab = "If you are currently pursuing any diploma or degree, please identify the degree type and expected completion date."
    f = Field("d", 0, "d", "textarea", lab, True, "", None, [])
    a = enforce([f], [{"key": "d", "action": "fill", "value": "May 2028"}], c)[0]
    assert a.value == "Bachelor of Science (BS), expected May 2028"


def test_skills_label():
    assert rules.is_skills_label("Type to Add Skills")
    assert rules.is_skills_label("Skills")
    assert not rules.is_skills_label("Field of Study")


def test_saved_draft_mathematics_major_is_repicked():
    f = Field("m", 0, "m", "combobox", "Field of Study", False, "Mathematics", None, [])
    a = enforce([f], [{"key": "m", "action": "skip", "value": None}], _ctx())[0]
    assert a.action == "select" and a.enforced == "major" and a.value == rules.MAJOR_EXACT
    f2 = Field("m", 0, "m", "combobox", "Field of Study", False, "Machine Learning", None, [])
    assert enforce([f2], [{"key": "m", "action": "skip", "value": None}], _ctx())[0].action == "skip"
