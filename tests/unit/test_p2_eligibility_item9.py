from apply.p2 import eligibility as e


def test_f1_opt_named_in_no_sponsorship_is_ineligible():
    v = e.check("Data Engineering Intern", "We are hiring candidates without requiring current or future visa sponsorship (e.g. H-1B, F-1/OPT).", "New York, NY")
    assert v.status == e.INELIGIBLE and "F-1" in v.reasons[0]
    v = e.check("Innovation & Technology Internship - Undergrad",
                "Please note that sponsorship not available for this role. This includes participation in CPT, OPT, and F-1 Visa programs.", "Hartford, CT")
    assert v.status == e.INELIGIBLE


def test_generic_no_sponsorship_is_only_a_flag():
    v = e.check("Software Engineer Intern, Summer 2027", "We do not provide visa sponsorship for this role.", "New York, NY")
    assert v.status == e.ELIGIBLE and any("sponsorship" in f for f in v.flags)


def test_non_summer_onsite_only_is_not_remote():
    v = e.check("Software Engineering Internship - Spring 2027",
                "This position is 100% onsite in Torrance, CA (remote or hybrid work will not be considered).", "Torrance, CA")
    assert v.status == e.INELIGIBLE
    v = e.check("Software Engineering Intern - Fall 2027", "This role is fully remote.", "United States")
    assert v.status == e.ELIGIBLE


def test_product_manager_title_excluded():
    assert e.check("AI CAP Product Manager Intern - Summer 2027", "Summer 2027 internship.", "New York, NY").status == e.INELIGIBLE
    assert e.check("Software Engineer Intern - Summer 2027", "Work with product managers. Summer 2027.", "New York, NY").status == e.ELIGIBLE
