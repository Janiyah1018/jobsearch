"""Trial 3 (2026-11-14, Apache Industrial): criminal-history / drug-test questions have no standing answer -> pending."""
from apply import rules


def test_criminal_and_drug_questions_forced_pending():
    for q in ("Have you ever been convicted of a crime?",
              "Have you been convicted of a misdemeanor in the last 7 years?",
              "If hired, are you willing to submit to a controlled substance test?",
              "Are you willing to take a pre-employment drug screen?",
              "Do you have any pending criminal charges?"):
        assert rules.forced_pending_reason(q) == rules.PERSONAL_RECORD_PENDING, q


def test_unrelated_and_wotc_questions_not_forced():
    for q in ("Do you have reliable transportation?", "Are you willing to travel?", "Who is your current employer?",
              "Are you legally authorized to work in the US?"):
        assert rules.forced_pending_reason(q) is None, q
    # WOTC felony screening keeps its own rule (answered No by the WOTC questionnaire logic)
    q = "Have you ever been convicted of a felony?"  # WOTC wording (existing No rule)
    assert rules.is_wotc_eligibility_question(q)
    assert rules.forced_pending_reason(q) is None


def test_fulltime_hours_during_internship_is_not_graduation_question():
    q = ("Application Questions 2 of 2: This internship requires availability for full-time hours (40 hours per week) during "
         "regular business hours (Monday–Friday). Are you available to work full-time (40 hours per week), Monday through "
         "Friday, during normal business hours throughout the internship period?")
    assert not rules.is_fulltime_grad_availability_question(q)
    assert rules.is_fulltime_grad_availability_question("When are you available to start full-time employment after graduation?")
    assert rules.is_fulltime_grad_availability_question("Earliest full-time start date")


def test_hispanic_question_declines_or_pending():
    from apply.answer_planner import enforce, Context
    from apply.form_reader import Field
    c = Context("", "", "", "SWE", rules.choose_salary("SWE"), "x")
    f = Field("h", 0, "h", "select", "Are you Hispanic or Latino?", True, "", ["Yes", "No"], [])
    a = enforce([f], [{"key": "h", "action": "select", "value": "No"}], c)[0]
    assert a.action == "pending" and a.enforced == "hispanic"
    f2 = Field("h", 0, "h", "select", "Are you Hispanic or Latino?", True, "", ["Yes", "No", "I do not wish to answer"], [])
    a2 = enforce([f2], [{"key": "h", "action": "select", "value": "No"}], c)[0]
    assert a2.value == "I do not wish to answer"
    assert not rules.is_standalone_hispanic_question("Please select your race:", ["Asian (Not Hispanic or Latino)"])
