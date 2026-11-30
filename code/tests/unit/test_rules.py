import pytest
from apply import rules
from apply.answer_planner import Context, enforce
from apply.form_reader import Field


# ---------------- salary
def test_default_salary_by_category():
    assert rules.choose_salary("SWE").amount == 30 and rules.choose_salary("ai").amount == 30
    assert rules.choose_salary("DATA").amount == 25
    with pytest.raises(ValueError):
        rules.choose_salary("PM")


def test_salary_priority_jd_over_hint_over_default():
    hint = {"amount": 21, "unit": "hour", "source": "Levels.fyi"}
    assert rules.choose_salary("SWE", hint).amount == 21
    assert rules.choose_salary("SWE", hint, {"amount": 40, "unit": "hour"}).amount == 40
    assert rules.choose_salary("SWE", {"amount": None}).source == "default SWE"


@pytest.mark.parametrize("amount,fu,tu,expected", [
    (30, "hour", "year", 62400), (25, "hour", "month", 4332.5), (21, "hour", "hour", 21),
    (62400, "year", "hour", 30), (4333, "month", "hour", 4333 / 173.3),
])
def test_convert(amount, fu, tu, expected):
    assert rules.convert_salary(amount, fu, tu) == pytest.approx(expected)


def test_salary_for_field_units():
    c = rules.choose_salary("SWE", {"amount": 21, "unit": "hour"})
    assert rules.salary_for_field(c, "Desired salary (annual, USD)") == ("43680", "year")
    assert rules.salary_for_field(c, "Expected monthly compensation") == ("3639", "month")
    assert rules.salary_for_field(c, "Desired hourly rate") == ("21", "hour")
    assert rules.salary_for_field(c, "Salary expectations") == ("21", "hour")  # unknown unit -> hint unit
    assert rules.format_amount(22.5, "hour") == "22.5"


def test_detect_unit():
    assert rules.detect_unit("Base salary per year") == "year"
    assert rules.detect_unit("期望月薪") == "month"
    assert rules.detect_unit("Pay ($/hr)") == "hour"
    assert rules.detect_unit("Salary") is None


# ---------------- forced pending
@pytest.mark.parametrize("q", [
    "Did you use AI tools (e.g. ChatGPT) to help fill out this application?",
    "Was artificial intelligence used to generate or complete any part of this application?",
    "Have you used generative AI to write your resume or cover letter?",
    "Was this application completed with the assistance of an AI tool?",
    "是否使用 AI 填写本申请表",
])
def test_ai_use_questions_detected(q):
    assert rules.is_ai_use_question(q)


@pytest.mark.parametrize("q", [
    "Do you have experience with AI or machine learning?",
    "Describe a project where you used LLMs.",
    "Why are you interested in this role?",
    "Email",
])
def test_ai_false_positives(q):
    assert not rules.is_ai_use_question(q)


def test_ssn_detected():
    assert rules.is_ssn_question("Social Security Number")
    assert rules.is_ssn_question("SSN (last 4)")
    assert not rules.is_ssn_question("Session preference")


def _field(key, label, type_="text", required=True, options=None, value=""):
    return Field(key=key, frame_index=0, apply_id=key, type=type_, label=label, required=required, value=value,
                 options=options or [], errors=[], option_ids=[f"{key}-{i}" for i in range(len(options or []))])


CTX = Context(all_info="", form_answers="", resume_text="", role_category="SWE",
              salary=rules.choose_salary("SWE", {"amount": 21, "unit": "hour", "source": "Levels.fyi"}))


def test_enforce_overrides_model_on_ai_and_ssn():
    fields = [_field("a", "Did you use AI to complete this application?", "radio", options=["Yes", "No"]),
              _field("s", "Social Security Number"),
              _field("e", "Email")]
    model = [{"key": "a", "action": "select", "value": "No"}, {"key": "s", "action": "fill", "value": "123-45-6789"},
             {"key": "e", "action": "fill", "value": "avery.example@example.edu"}]
    out = {a.key: a for a in enforce(fields, model, CTX)}
    assert out["a"].action == "pending" and out["a"].value is None and out["a"].enforced == "forced_pending"
    assert out["s"].action == "pending" and out["s"].value is None
    assert out["e"].action == "fill"


def test_enforce_salary_override_and_missing_actions():
    fields = [_field("sal", "What are your salary expectations? (annual, USD)"),
              _field("x", "Favorite color", required=True),
              _field("y", "Nickname", required=False)]
    out = {a.key: a for a in enforce(fields, [{"key": "sal", "action": "fill", "value": "100000"},
                                              {"key": "x", "action": "fill", "value": ""}], CTX)}
    assert out["sal"].value == "43680" and out["sal"].enforced == "salary"
    assert out["x"].action == "pending"
    assert out["y"].action == "skip"


def test_upload_resume_only_on_file_fields():
    out = enforce([_field("t", "Portfolio notes")], [{"key": "t", "action": "upload_resume"}], CTX)  # "Name" is now a name rule
    assert out[0].action == "skip"


# ---------------- statuses
def test_status_mapping():
    assert rules.map_status(rules.READY_TO_SUBMIT) == "待决定"
    assert rules.map_status(rules.PENDING) == "待决定"
    assert rules.map_status(rules.SUBMITTED) == "已提交"
    for s in (rules.FAILED, rules.CAPTCHA, rules.LOGIN_REQUIRED):
        assert rules.map_status(s) == "未提交"
    with pytest.raises(ValueError):
        rules.map_status("WHATEVER")


# ---------------- advance detection
def test_advance_spa_step_change():
    assert rules.page_advanced(["d-1", "d-2", "d-3"], ["d-7", "d-8"], "u", "u", "d", "d")


def test_not_advanced_when_same_fields_plus_conditional():
    assert not rules.page_advanced(["d-1", "d-2"], ["d-1", "d-2", "d-9"], "u", "u", "d", "d")


def test_advance_full_navigation_new_document():
    assert rules.page_advanced(["d-1"], ["e-1"], "u1", "u2", "d", "e")


def test_not_advanced_same_page_errors():
    assert not rules.page_advanced(["d-1", "d-2"], ["d-1", "d-2"], "u", "u", "d", "d")


def test_advance_from_page_without_fields():
    assert rules.page_advanced([], ["d-1"], "u", "u")
    assert not rules.page_advanced([], [], "u", "u")


# ---------------- buttons / options
@pytest.mark.parametrize("text,kind", [
    ("Next", "next"), ("Save and Continue", "next"), ("Continue", "next"), ("Submit Application", "submit"),
    ("Submit application", "submit"), ("Back", None), ("Upload resume", None), ("Attach", None), ("Apply with LinkedIn", None),
])
def test_classify_button(text, kind):
    assert rules.classify_button(text) == kind


def test_best_option_and_values_match():
    opts = ["Select...", "Yes", "No", "Decline To Self Identify"]
    assert rules.best_option("yes", opts) == 1
    assert rules.best_option("Decline", opts) == 3
    assert rules.best_option("Maybe", opts) is None
    assert rules.values_match("+1 555-010-0199", "(555) 010-0199")
    assert not rules.values_match("abc", "abd")


def test_login_detection():
    assert rules.detect_login(["email", "password"])
    assert not rules.detect_login(["text", "email"])


def test_best_place_option_expands_state_and_country():
    from apply.rules import best_place_option
    opts = ['East Springfield, Pennsylvania, United States', 'Springfield, North Dakota, United States',
            'Springfield, Pennsylvania, United States']
    assert best_place_option("Springfield, PA, USA", opts) == 2
    assert best_place_option("Boston, MA", opts) is None


def test_removed_page_counts_as_closed():
    from apply.rules import is_closed_posting
    assert is_closed_posting("404 Oops. The page you're looking for has been removed, renamed, or is unavailable")


# ---- item 4: major fallback chain and exact veteran option
def test_major_choice_chain():
    assert rules.major_choice(["Computer Science", "Statistics & Machine Learning", "Machine Learning"]) == "Statistics & Machine Learning"
    assert rules.major_choice(["Computer Science", "Statistics", "Machine Learning"]) == "Machine Learning"
    assert rules.major_choice(["Statistics & Decision Theory", "Computer Science"]) == "Statistics & Decision Theory"  # Enova
    assert rules.major_choice(["Computer Science", "Mathematics", "Science"]) == "Computer Science"
    assert rules.major_choice(["Applied Mathematics", "Biology"]) == "Applied Mathematics"
    assert rules.major_choice(["Biology", "Science"]) is None
    assert rules.major_next("Machine Learning") == "Statistics" and rules.major_next("Statistics") == "Computer Science"
    assert rules.major_next("Mathematics") is None and rules.major_next("Statistics & Machine Learning") == "Machine Learning"


def test_not_veteran_exact_only():
    opts = ["I IDENTIFY AS A VETERAN, JUST NOT A PROTECTED VETERAN", "I IDENTIFY AS ONE OR MORE OF THE CLASSIFICATIONS OF PROTECTED VETERANS",
            "I AM NOT A VETERAN", "I DO NOT WISH TO SELF-IDENTIFY"]
    assert rules.not_veteran_option(opts) == "I AM NOT A VETERAN"
    assert rules.not_veteran_option(opts[:2] + opts[3:]) is None
    assert rules.is_veteran_selfid_question("Veteran Status", opts)
    assert not rules.is_veteran_selfid_question("Are you a veteran?", ["Yes", "No"])  # WOTC-style yes/no stays elsewhere
