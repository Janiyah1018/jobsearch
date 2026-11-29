from apply import rules
from apply.answer_planner import enforce, Context
from apply.form_reader import Field

def ctx():
    return Context(all_info="", form_answers="", resume_text="", role_category="SWE", salary=rules.choose_salary("SWE"))

def F(key, typ, label, req):
    return Field(key=key, frame_index=0, apply_id=key, type=typ, label=label, required=req, value="", options=[], errors=[])

def test_transcript_required_pending():
    a = enforce([F("t", "file", "Unofficial Transcript", True)], [{"key": "t", "action": "upload_resume"}], ctx())[0]
    assert a.action == "pending" and a.reason == "transcript required"

def test_transcript_optional_skip():
    a = enforce([F("t", "file", "Transcript", False)], [{"key": "t", "action": "upload_resume"}], ctx())[0]
    assert a.action == "skip"

def test_resume_field_untouched():
    a = enforce([F("r", "file", "Resume/CV", True)], [{"key": "r", "action": "upload_resume"}], ctx())[0]
    assert a.action == "upload_resume"

def test_github_filled():
    a = enforce([F("g", "text", "GitHub URL", True)], [{"key": "g", "action": "pending"}], ctx())[0]
    assert a.action == "fill" and a.value == "https://github.com/RyanZhou123232"

def test_picker_date():
    assert rules.picker_date("05/2028") == "05/01/2028"
    assert rules.picker_date("May 2028") == "05/01/2028"
    assert rules.picker_date("2028-05-15") == "05/15/2028"
    assert rules.picker_date("5/15/2028") == "05/15/2028"
    assert rules.picker_date("2028-05") == "05/01/2028"

def test_github_question_detection():
    assert rules.is_github_question("GitHub URL")
    assert rules.is_github_question("Github Link")
    assert rules.is_github_question("If available, please provide a link to your GitHub, GitLab, personal page")
    assert not rules.is_github_question("Take this builder's quiz: https://awu-ramp.github.io/ramp-builder-quiz/")
    assert not rules.is_github_question("Are you comfortable using Git/GitHub for version control and collaboration?")

def test_clip_label_keeps_question():
    from apply.form_reader import _clip_label
    s = "preamble " * 60 + "Are you a U.S. person?"
    assert _clip_label(s).endswith("Are you a U.S. person?") and len(_clip_label(s)) <= 300

def test_source_overrides_specific_board():
    f = F("s", "combobox", "How did you learn about this job?", True); f.options = ["LinkedIn", "Glassdoor", "Other"]
    a = enforce([f], [{"key": "s", "action": "select", "value": "Glassdoor"}], ctx())[0]
    assert a.value == "Other"
    f.options = ["Job Board", "Glassdoor", "Other"]
    assert enforce([f], [{"key": "s", "action": "select", "value": "Glassdoor"}], ctx())[0].value == "Job Board"

def test_major_fallback():
    f = F("m", "combobox", "Discipline", True); f.options = ["Statistics & Decision Theory"]
    # no ML option: Statistics > CS > Math (Enova picked "Statistics & Decision Theory")
    assert enforce([f], [{"key": "m", "action": "select", "value": "Business"}], ctx())[0].value == "Statistics & Decision Theory"
    f.options = ["Computer Science", "Machine Learning"]
    assert enforce([f], [{"key": "m", "action": "select", "value": "Computer Science"}], ctx())[0].value == "Machine Learning"
    f.options = ["Statistics & Machine Learning"]
    assert enforce([f], [{"key": "m", "action": "select", "value": "Statistics & Machine Learning"}], ctx())[0].value == "Statistics & Machine Learning"
    t = F("t", "text", "Field of Study", True)
    assert enforce([t], [{"key": "t", "action": "fill", "value": "Statistics & Machine Learning"}], ctx())[0].action == "fill"


def test_veteran_exact_option_overrides_model():
    f = F("v", "select", "Please select the veteran status which applies to you", True)
    f.options = ["I IDENTIFY AS A VETERAN, JUST NOT A PROTECTED VETERAN", "I AM NOT A VETERAN", "I DO NOT WISH TO SELF-IDENTIFY"]
    a = enforce([f], [{"key": "v", "action": "select", "value": "I IDENTIFY AS A VETERAN, JUST NOT A PROTECTED VETERAN"}], ctx())[0]
    assert a.value == "I AM NOT A VETERAN" and a.enforced == "veteran"
    f.options = ["I IDENTIFY AS A VETERAN, JUST NOT A PROTECTED VETERAN", "I DO NOT WISH TO SELF-IDENTIFY"]
    a = enforce([f], [{"key": "v", "action": "select", "value": "I IDENTIFY AS A VETERAN, JUST NOT A PROTECTED VETERAN"}], ctx())[0]
    assert a.action == "pending"
