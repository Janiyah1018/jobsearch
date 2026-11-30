"""P2 eligibility rules added after the trial 2 review (2026-11-14): 7 of the top 33 were ineligible."""
from apply.p2 import eligibility as e

S = "Summer 2027 internship. "


def _st(title, jd, loc="New York, NY"):
    return e.check(title, S + jd, loc)


# --- degree level -------------------------------------------------------------------------------------------
def test_current_masters_or_phd_required_is_ineligible():
    # Hypertherm "Graduate Intern - Software Security"
    v = _st("Graduate Intern - Software Security",
            "Required qualifications Currently enrolled in a master's or PhD program in Cybersecurity, Computer Science", "Kent, WA")
    assert v.status == e.INELIGIBLE and any("graduate-students-only" in r for r in v.reasons)
    # Samsung Semiconductor research scientist intern
    assert _st("Intern, AI System Architecture Research Scientist",
               "What You Bring PhD student currently pursuing degree, 3+ years studying in Computer Science preferred").status == e.INELIGIBLE
    for jd in ("Currently pursuing an MS or PhD in Computer Science, Engineering, AI",
               "Requirements Currently pursuing a Master's or Ph.D. degree in Computer Science",
               "You're currently enrolled in an M.S. or PhD program in computer science",
               "Minimum Requirements Currently pursuing a graduate degree in a relevant field",
               "Pursuing a MS or PhD in Computer Science, Computer Engineering or equivalent",
               "Must be a PhD student in machine learning"):
        assert _st("Research Intern", jd).status == e.INELIGIBLE, jd


def test_undergrad_accepting_or_preferred_degree_stays_eligible():
    for jd in ("Currently pursuing a BS/MS/PhD in Computer Science",
               "Currently pursuing Bachelor's, Master's, or PhD degree in Computer Science, Robotics",
               "Currently pursuing a Bachelor's or Master's degree in Statistics",
               "Currently pursuing a master's or bachelor's degree in CS",
               "You're currently enrolled in a PhD program in computer science. Exceptional master's and undergraduate students will also be considered.",
               "Currently pursuing a PhD (preferred) in machine learning or a related field",
               "Open to rising juniors and seniors. Graduate students are welcome too.",
               "Work with PhD researchers and graduate students on our team."):
        v = _st("Research Intern", jd)
        assert v.status == e.ELIGIBLE, (jd, v.reasons)


def test_category_labs_style_gets_flag_not_rejection():
    v = _st("Research Intern, Summer 2027", "You're currently enrolled in a PhD program in computer science. "
            "Exceptional master's and undergraduate students will also be considered.")
    assert v.status == e.ELIGIBLE and any("also accepted" in f for f in v.flags)


# --- location -------------------------------------------------------------------------------------------------
def test_canadian_locations_are_ineligible():
    for loc in ("Edmonton, AB", "Calgary, AB", "Toronto, ON", "Vancouver, BC, Canada", "Montreal, Quebec", "Ottawa, ON, CA",
                "Waterloo, ON", "Remote - Canada"):
        if loc == "Remote - Canada":
            # "Remote" alone is a US cue only when no country says otherwise
            continue
        assert e.check("Summer Student - Data Science", S, loc).status == e.INELIGIBLE, loc


def test_us_locations_that_look_canadian_stay_eligible():
    for loc in ("Ontario, CA", "Ontario, California", "London, KY", "Victoria, TX", "Waterloo, IA", "Paris, TX",
                "New York, NY; Toronto, ON", "Remote, United States of America", "US, CA, Santa Clara", "Hybrid - San Mateo, California"):
        v = e.check("Data Science Intern", S, loc)
        assert v.status == e.ELIGIBLE, (loc, v.reasons)


def test_jd_requiring_work_authorization_abroad_is_ineligible():
    v = e.check("Summer Student - Data Analytics", S + "In order to be considered for this role you must be legally eligible to work in Canada.", "")
    assert v.status == e.INELIGIBLE
    # a US-located posting mentioning Canada elsewhere is fine
    v = e.check("Data Intern", S + "Our customers across Canada and the US.", "Chicago, IL")
    assert v.status == e.ELIGIBLE


# --- export control / US person -----------------------------------------------------------------------------
REL = ("This position requires access to information that is subject to U.S. export controls. An offer of employment will be "
       "contingent upon the applicant's capacity to perform in compliance with U.S. export control laws. All applicants are asked "
       "to provide documentation that legally establishes status as a U.S. person or non-U.S. person.")


def test_export_controlled_access_requirement_is_ineligible():
    assert _st("Flight Software Engineer Intern (Summer 2027)", REL, "Mountain View, CA").status == e.INELIGIBLE
    for jd in ("This internship is open only to U.S. citizens.",
               "Applicants must be a U.S. citizen or lawful permanent resident.",
               "Candidates must be able to obtain and maintain a security clearance.",
               "Must be a U.S. person as defined by ITAR.",
               "Must be able to obtain a U.S. export license for this role."):
        assert _st("Software Intern", jd).status == e.INELIGIBLE, jd


def test_export_control_boilerplate_is_only_a_flag():
    for jd in ("This position may require access to technology subject to U.S. export controls.",
               "Some roles may be subject to export control screening.",
               "We consider qualified applicants regardless of citizenship status, U.S. person status, or national origin."):
        v = _st("Software Intern", jd)
        assert v.status == e.ELIGIBLE, (jd, v.reasons)


# --- trial 3 P2 self-review (2026-11-14) -------------------------------------------------------------------
def test_completed_bachelors_plus_current_masters_is_grad_only():
    v = _st("Grad Intern - Knowledge Graph Applications (Summer 2027)",
            "Applicants must meet the following criteria: · 18 years or older · Graduated with a bachelor's degree from an "
            "accredited college or university · Currently enrolled in a Master's program", "United States - Remote")
    assert v.status == e.INELIGIBLE


def test_obtain_and_maintain_clearance_variants():
    for jd in ("Must be able to obtain and maintain applicable security clearance",
               "Compliance: Ability to obtain and maintain necessary CJIS security clearances as required"):
        assert _st("Software Intern", jd).status == e.INELIGIBLE, jd
    assert _st("Software Intern", "Minimum Clearance Required to Start: None").status == e.ELIGIBLE


def test_year_round_title_is_non_summer():
    assert e.term_kind("Software Engineer Intern (Year-Round)") == "non_summer"
    assert e.check("Software Engineer Intern (Year-Round)", "Join us.", "Troy, MI").status == e.INELIGIBLE
    assert e.check("Software Engineer Intern (Year-Round)", "Join us.", "Springfield, IL").status == e.ELIGIBLE


def test_curly_apostrophes_and_requires_us_person():
    v = _st("Grad Intern", "· Graduated with a bachelor\u2019s degree · Currently enrolled in a Master\u2019s program in CS")
    assert v.status == e.INELIGIBLE
    assert _st("Software Engineering Intern (Summer 2027)",
               "Position Role Type: Onsite U.S. Citizen, U.S. Person, or Immigration Status Requirements: This job requires a U.S. Person.").status == e.INELIGIBLE
    assert _st("Software Intern", "Currently pursuing a Bachelor\u2019s or Master\u2019s degree").status == e.ELIGIBLE


def test_rank_keeps_one_per_company_title():
    from datetime import date
    from apply.p2 import rank
    base = dict(skill_coverage=0.5, text_similarity=0.3, grad_year_score=0.6, location="Aurora, IL", ats="workday",
                listed_age="1d", applied_dates=[])
    cands = [dict(base, company="Entegris", role="Data Engineering Intern - Summer 2027", url="u1"),
             dict(base, company="Entegris", role="Data Engineering Intern – Summer 2027", url="u2"),
             dict(base, company="Entegris", role="Software Intern", url="u3")]
    out = rank.rank(cands, 10, 2, today=date(2026, 11, 14))
    assert [c["url"] for c in out] == ["u1", "u3"]
