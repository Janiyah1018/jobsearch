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
