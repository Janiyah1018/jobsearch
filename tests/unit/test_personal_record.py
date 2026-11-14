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
