from apply import rules
from test_github_transcript import F, ctx, enforce

YN = ["Yes", "No"]


def _sel(label, options=YN, value=None, typ="select"):
    f = F("q", typ, label, True); f.options = list(options)
    return enforce([f], [{"key": "q", "action": "select" if value else "pending", "value": value}], ctx())[0]


def test_commute_yes_for_any_city():
    assert _sel("Do you currently live within commuting distance of Mountain View, CA?", value="No").value == "Yes"
    assert _sel("Will you be local to Chicago for the summer of 2027?", value="No").value == "Yes"
    assert _sel("Are you willing to relocate to New York?").value == "Yes"
    assert _sel("This role requires being in the office 5 days a week. Are you able to commute to this location?").value == "Yes"
    assert not rules.is_commute_question("Do you require relocation assistance?")
    assert not rules.is_commute_question("Which city do you currently live in?")


def test_restrictive_covenants_no():
    assert _sel("Are you bound by a non-compete or non-solicitation agreement?", value="Yes").value == "No"
    assert _sel("Are you subject to any NDA or confidentiality agreement with a current or former employer?", value="Yes").value == "No"
    assert not rules.is_restrictive_covenant_question("Are you willing to sign an NDA?")
