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
