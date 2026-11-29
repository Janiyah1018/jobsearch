"""A non-US role can hide in the title when the location is an office code (DEPT: 'DTNL, DTUK' / '- UK & NL')."""
from apply.p2.eligibility import check, non_us_location_reason


def test_dept_uk_nl_is_ineligible():
    v = check("DTNL / DTUK - AI Engineer Traineeship - UK & NL", "Summer 2027 traineeship.", "DTNL, DTUK")
    assert v.status == "ineligible" and "non-US" in v.reasons[0]
    assert non_us_location_reason("", "", "DTNL / DTUK - AI Engineer Traineeship - UK & NL")
    assert non_us_location_reason("Remote", "", "Data Science Intern - EMEA")
    assert non_us_location_reason("", "", "Software Engineer Intern (London)")


def test_us_titles_stay_eligible():
    for title, loc in [("Machine Learning Intern, NLP", "New York, NY"), ("Software Engineering Intern - US", "Remote"),
                       ("SWE Intern, New England Region", "Boston, MA"), ("Software Engineer Intern", "Remote"),
                       ("Data Intern - EMEA desk", "Chicago, IL"), ("Quant Intern, Europe & US", "")]:
        assert non_us_location_reason(loc, "", title) == "", title
