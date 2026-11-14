from apply import rules
from apply.runner import adopt_jd_pay
from apply.answer_planner import Context


def test_pay_from_text_range_uses_minimum_and_units():
    assert rules.pay_from_text("Compensation $20 – $25 per hour")["amount"] == 20
    p = rules.pay_from_text("The base pay range is $90K - $110K/year plus equity")
    assert p["amount"] == 90000 and p["unit"] == "year"
    assert rules.pay_from_text("Pay: $45/hr")["amount"] == 45
    assert rules.pay_from_text("$7,500 per month stipend")["unit"] == "month"
    assert rules.pay_from_text("We raised $50 million last year") is None
    assert rules.pay_from_text("no pay here") is None


def test_adopt_jd_pay_only_replaces_the_default():
    ctx = Context(all_info="", form_answers="", resume_text="", role_category="AI",
                  salary=rules.choose_salary("AI"), job_context="", resume_path="x.pdf")
    adopt_jd_pay(ctx, "Compensation $20 - $25 per hour")
    assert ctx.salary.amount == 20 and ctx.salary.unit == "hour" and ctx.salary.source.startswith("JD")
    hint = Context(all_info="", form_answers="", resume_text="", role_category="AI",
                   salary=rules.choose_salary("AI", {"amount": 21, "unit": "hour", "source": "Levels.fyi"}), job_context="", resume_path="x.pdf")
    adopt_jd_pay(hint, "$20 - $25 per hour")
    assert hint.salary.amount == 21


def test_disability_question_is_not_a_major_question():
    q = ("Do you have a disability or chronic condition (physical, visual, auditory, cognitive, mental, emotional, or other) "
         "that substantially limits one or more of your major life activities, including mobility?")
    assert not rules.is_major_question(q)
    assert rules.is_major_question("What is your major?") and rules.is_major_question("Field of Study")


def test_computer_and_information_science_is_the_cs_fallback():
    assert rules.major_value_ok("Computer and Information Science")
    assert rules.major_choice(["Computer and Information Science", "Statistics", "History"]) == "Statistics"
    assert rules.major_choice(["Computer and Information Science", "History"]) == "Computer and Information Science"
    assert not rules.major_value_ok("Information Technology")


def test_postgraduate_intent_is_not_a_graduation_date_question():
    q = "Do you intend to enroll in a postgraduate degree following completion of this internship term?"
    assert not rules.is_grad_question(q, None, ["Select One", "Yes", "No", "Maybe/TBD"])
    assert rules.is_grad_question("Please input your anticipated graduation date")
    assert rules.is_grad_question("Expected graduation date (undergraduate)")
