from apply import rules
from apply.answer_planner import enforce, Context
from apply.form_reader import Field

def F(key, typ, label, req=True, options=None):
    return Field(key, 0, key, typ, label, req, "", options or [], [])

def ctx():
    return Context("", "", "", "SWE", rules.choose_salary("SWE"), "Zoox - SWE Intern Summer 2027")

ZOOX = ("Export Control & Compliance: for the sole purpose of determining export licensing requirements, please list any "
        "countries of which you are a citizen or legal permanent resident, and when you obtained such status.")

def test_detects_export_citizenship():
    assert rules.is_export_citizenship_question(ZOOX)
    assert rules.is_export_citizenship_question("Please list all countries of citizenship and permanent residency")
    assert not rules.is_export_citizenship_question("Are you a U.S. citizen?")
    assert not rules.is_export_citizenship_question("Are you legally authorized to work in the United States?")
    assert not rules.is_export_citizenship_question("Which country do you currently live in?")

def test_detects_embargo():
    q = "Are you a citizen, national or resident of Cuba, Iran, North Korea, Syria, or the Crimea region?"
    assert rules.is_embargoed_country_question(q) and not rules.is_export_citizenship_question(q)
    assert not rules.is_embargoed_country_question("Are you a U.S. citizen?")

def test_enforce_text_export_answer():
    a = enforce([F("x", "textarea", ZOOX)], [{"key": "x", "action": "pending"}], ctx())[0]
    assert a.action == "fill" and a.value == rules.EXPORT_CITIZENSHIP_ANSWER

def test_enforce_select_country():
    country = rules.EXPORT_CITIZENSHIP_COUNTRY
    f = F("x", "select", "For export control purposes, select all countries of citizenship", options=[country, "France", "Hong Kong SAR, China"])
    assert enforce([f], [{"key": "x", "action": "pending"}], ctx())[0].value == country

def test_enforce_embargo_no():
    f = F("e", "radio", "Are you a national of an embargoed country (Cuba, Iran, North Korea, Syria)?", options=["Yes", "No"])
    a = enforce([f], [{"key": "e", "action": "select", "value": "Yes"}], ctx())[0]
    assert a.action == "select" and a.value == "No"

def test_select_residency_and_both():
    cit, res = rules.EXPORT_CITIZENSHIP_COUNTRY, rules.EXPORT_RESIDENCY_COUNTRY
    f = F("r", "select", "Export control: country of permanent residence", options=[cit, res, "Guinea"])
    assert enforce([f], [{"key": "r", "action": "pending"}], ctx())[0].value == res
    m = F("m", "multiselect", "For export licensing, select all countries of citizenship or permanent residency",
          options=["Guinea", res, cit, "Hong Kong SAR, China"])
    assert enforce([m], [{"key": "m", "action": "pending"}], ctx())[0].value == [cit, res]


def test_adult_question_yes():
    from apply import rules
    for q in ["Are you 18 years of age or older?", "Are you at least 18 years old?", "Are you over the age of 18?"]:
        assert rules.is_adult_question(q), q
    assert not rules.is_adult_question("How many years of experience do you have?")
    assert rules.positive_option(["No", "Yes"]) == "Yes"


HPE = ("For any of the countries listed below: • Are you a citizen or have a passport, or • Have dual citizenship status, or "
       "• Have been granted a permanent resident status, or • Have been granted refugee or asylum status? Armenia, Azerbaijan, "
       "Belarus, Burma (Myanmar), Cambodia, Canada, Cuba, Georgia, Hong Kong, Iran, Iraq, North Korea(DPRK), Russia, Syria, "
       "Venezuela, Vietnam, or Yemen")


def test_country_list_that_names_own_country_is_yes_not_embargo_no():
    """A listed-countries export question that names the applicant's country is Yes, not the embargo No."""
    assert not rules.is_embargoed_country_question(HPE)
    assert rules.is_listed_own_country_question(HPE)
    f = F("h", "radio", HPE, options=["YES", "NO"])
    a = enforce([f], [{"key": "h", "action": "select", "value": "NO"}], ctx())[0]
    assert a.action == "select" and a.value == "YES" and a.enforced == "export_own_country"
    q = f"Are you a citizen or permanent resident of any of the following countries: Cuba, Iran, {rules.EXPORT_RESIDENCY_COUNTRY}, Syria?"
    assert rules.is_listed_own_country_question(q)


def test_taiwan_or_plain_embargo_list_still_no():
    q = "Are you a citizen of Cuba, Iran, North Korea, Syria, or Republic of China (Taiwan)?"
    assert rules.is_embargoed_country_question(q) and not rules.is_listed_own_country_question(q)
    q2 = "Are you a citizen, national or resident of Cuba, Iran, North Korea, Syria, Guinea, or the Crimea region?"
    assert rules.is_embargoed_country_question(q2) and not rules.is_listed_own_country_question(q2)


def test_government_employment_country_list_not_own_country():
    q = ("1. Within the past 5 years, have you been employed by the federal or any state or local government or public "
         "institution within Australia, Bangladesh, Brazil, Canada, China, Ireland, Korea, Mexico?")
    assert not rules.is_listed_own_country_question(q)
