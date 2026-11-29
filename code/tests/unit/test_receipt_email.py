"""Atrium Hospitality 2026-11-14: Workday redirected to the job search page after Submit (UNCONFIRMED), but the
receipt email for the same title arrived 5 s later. receipt_matches decides whether such a mail confirms this job."""
from apply.email_codes import receipt_matches

T = "AI & Automation Intern"


def test_receipt_from_tenant_with_title_matches():
    assert receipt_matches("atriumhospitality@myworkday.com",
                           "Thank you for your interest in the AI & Automation Intern position with Atrium Hospitality.",
                           "We've received your application and will notify you", "atriumhospitality", T)


def test_other_sender_other_title_or_no_receipt_phrase_do_not_match():
    assert not receipt_matches("hpe@myworkday.com", "Thank you for applying to AI & Automation Intern", "", "atriumhospitality", T)
    assert not receipt_matches("atriumhospitality@myworkday.com", "Thank you for your interest in the Data Intern position", "", "atriumhospitality", T)
    assert not receipt_matches("atriumhospitality@myworkday.com", "Verify your account", "Click to verify AI & Automation Intern", "atriumhospitality", T)


def test_gm_is_in_receipt():  # GM 2026-11-15 trial 4: UNCONFIRMED page, receipt mail 00:45 ET not recognized
    from apply.email_codes import receipt_matches
    t = "2027 Summer Intern – Machine Learning Engineer, AV/AI Platform"
    assert receipt_matches("generalmotors@myworkday.com", f"Your application to {t} is in!",
                           "Dear LinFeng , Thanks for applying to GM", "generalmotors", t)
