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


def test_postgraduate_intent_answers_no():
    q = "Do you intend to enroll in a postgraduate degree following completion of this internship term?"
    assert rules.is_postgraduate_intent_question(q)
    assert not rules.is_postgraduate_intent_question("Please input your anticipated graduation date")
    assert not rules.is_postgraduate_intent_question("Expected graduation date (undergraduate)")
    from test_github_transcript import F, ctx, enforce
    f = F("q", "select", q, True)
    f.options = ["Select One", "Yes", "No", "Maybe/TBD"]
    act = enforce([f], [{"key": "q", "action": "pending", "value": None}], ctx())[0]
    assert act.action == "select" and act.value == "No"


def test_preferred_location_slots_are_distinct():
    opts = [
        "Select One",
        "San Francisco/Palo Alto, California",
        "Seattle, Washington",
        "New York, New York",
        "Indianapolis, Indiana",
        "Atlanta, Georgia",
        "Chicago, Illinois",
    ]
    # posted SF/Palo Alto first, then Chicago, then NY, then remaining
    job = "Location: California - Palo Alto\nSummer 2027 Intern"
    assert rules.preferred_location_slot("Preferred Location 1:") == 1
    assert rules.preferred_location_slot(
        "Our Futureforce roles are offered in the locations listed below. Preferred Location 1:"
    ) == 1
    assert rules.preferred_location_slot("Preferred Location 2:") == 2
    assert rules.preferred_location_slot("Preferred Location 3:") == 3
    assert rules.preferred_location_slot("What is your preferred geographic location?") is None
    a = rules.pick_preferred_location(opts, job, 1)
    b = rules.pick_preferred_location(opts, job, 2)
    c = rules.pick_preferred_location(opts, job, 3)
    assert a == "San Francisco/Palo Alto, California"
    assert b == "Chicago, Illinois"
    assert c == "New York, New York"
    assert len({a, b, c}) == 3
    # only one real option: slot 2/3 have nothing distinct
    only = ["Select One", "San Francisco/Palo Alto, California"]
    assert rules.pick_preferred_location(only, job, 1) == "San Francisco/Palo Alto, California"
    assert rules.pick_preferred_location(only, job, 2) is None
    from test_github_transcript import F, ctx, enforce
    fields, planned = [], []
    for i, lab in enumerate(["Preferred Location 1:", "Preferred Location 2:", "Preferred Location 3:"], 1):
        f = F(f"wd{i}", "select", lab, i == 1)
        f.options = list(opts)
        fields.append(f)
        planned.append({"key": f.key, "action": "select", "value": "San Francisco/Palo Alto, California"})
    c = ctx(); c.job_context = job
    out = enforce(fields, planned, c)
    assert [a.value for a in out] == [
        "San Francisco/Palo Alto, California",
        "Chicago, Illinois",
        "New York, New York",
    ]


def test_existing_weak_major_is_repicked():
    # f934469: a saved-draft CS/Math major is re-picked so the filler can upgrade it
    from test_github_transcript import F, ctx, enforce
    f = F("wd22", "combobox", "Field of Study", True)
    f.value = "Computer Science, Computer Science"
    act = enforce([f], [{"key": "wd22", "action": "select", "value": "Statistics & Machine Learning"}], ctx())[0]
    assert act.action == "select"


def test_select_shown_skips_placeholder():
    from apply.workday import _select_shown, _best
    class _C:
        def locator(self, _sel):
            raise RuntimeError("no button")
    class _F:
        value = "No"
    assert _select_shown(_C(), _F()) == "No"
    class _F2:
        value = "Select One"
    assert _select_shown(_C(), _F2()) == ""
    assert _best(["No", "Yes"], "No") == 0


def test_already_has_value():
    from types import SimpleNamespace
    from apply.form_reader import Field
    from apply.workday import already_has_value, _date_my
    assert _date_my("01/2026") == (1, 2026)
    assert _date_my("07/01/2026") == (7, 2026)
    f = Field(key="d", frame_index=0, apply_id="d", type="date", label="From", required=True, value="01/2026", options=[], errors=[])
    a = SimpleNamespace(action="fill", value="01/2026")
    assert already_has_value(f, a) == "01/2026"
    f2 = Field(key="s", frame_index=0, apply_id="s", type="combobox", label="Type to Add Skills", required=False,
               value="JavaScript, Next.js, PostgreSQL, Python (Programming Language), RAG Pipeline, React (Software)",
               options=[], errors=[])
    a2 = SimpleNamespace(action="select", value=["Python (Programming Language)", "JavaScript", "Next.js"])
    assert already_has_value(f2, a2)
    # a different intended date is not "already has"
    a3 = SimpleNamespace(action="fill", value="05/2027")
    assert already_has_value(f, a3) is None
