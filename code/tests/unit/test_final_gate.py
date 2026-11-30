from types import SimpleNamespace

from apply import final_gate


def _res(filled):
    return SimpleNamespace(filled=filled, errors=[], gate_problems=[])


def test_failure_on_step1_not_hidden_by_same_key_on_later_step():
    """NVIDIA JR2029119: step 1 'How Did You Hear' wd0 ok=False was overwritten by a later step's wd0."""
    filled = [
        {"page": 1, "step": "My Information", "attempt": 1, "key": "wd0", "label": "How Did You Hear About Us?", "ok": False, "note": "chips empty"},
        {"page": 3, "step": "Application Questions", "attempt": 1, "key": "wd0", "label": "Are you 18?", "ok": True},
    ]
    res = _res(filled)
    assert not final_gate.check(res, {})
    assert "How Did You Hear" in res.errors[0] and res.gate_problems


def test_later_attempt_on_same_step_fixes_earlier_failure():
    filled = [
        {"page": 1, "step": "My Information", "attempt": 1, "key": "wd0", "label": "Source", "ok": False},
        {"page": 1, "step": "My Information", "attempt": 2, "key": "wd0", "label": "Source", "ok": True},
    ]
    assert final_gate.check(_res(filled), {})


def test_required_pending_on_any_step_blocks():
    pending = {"My Information:x:": {"field": "AI use", "reason": "the applicant answers", "step": "My Information", "required": True}}
    res = _res([])
    assert not final_gate.check(res, pending)
    assert "AI use" in res.errors[0]


def test_optional_pending_does_not_block():
    pending = {"k": {"field": "Cover letter", "reason": "optional", "page": 2, "required": False}}
    assert final_gate.check(_res([]), pending)


def test_generic_pages_keyed_by_page_number():
    filled = [
        {"page": 1, "attempt": 1, "key": "f1", "label": "Phone", "ok": False},
        {"page": 2, "attempt": 1, "key": "f1", "label": "Phone", "ok": True},
    ]
    assert not final_gate.check(_res(filled), {})


def test_field_desc_names_the_entry_block():
    from apply.runner import _field_desc
    from apply.form_reader import Field
    f = Field(key="k", frame_index=0, apply_id="k", type="text", label="Job Title", required=True, value="", options=[], errors=[])
    f.section, f.entry_kind, f.entry_index = "Work Experience 2", "experience", 1
    assert _field_desc(f) == "Work Experience 2: Job Title"


def test_failure_on_a_remounted_field_is_cleared_by_a_later_ok_fill():
    from apply.final_gate import gate_problems
    filled = [{"page": 1, "attempt": 1, "label": "Name", "key": "a1", "ok": False, "note": "timeout"},
              {"page": 1, "attempt": 2, "label": "Name", "key": "b1", "ok": True}]
    assert gate_problems(filled, {}) == []
    # same attempt, other key: does NOT clear (two experience entries with the same label)
    same = [{"page": 1, "attempt": 1, "label": "Company", "key": "e0", "ok": False},
            {"page": 1, "attempt": 1, "label": "Company", "key": "e1", "ok": True}]
    assert len(gate_problems(same, {})) == 1
    # two failures, one later OK -> one still blocks
    two = [{"page": 1, "attempt": 1, "label": "Company", "key": "e0", "ok": False},
           {"page": 1, "attempt": 1, "label": "Company", "key": "e1", "ok": False},
           {"page": 1, "attempt": 2, "label": "Company", "key": "f0", "ok": True}]
    assert len(gate_problems(two, {})) == 1


def test_stale_empty_retry_does_not_block():
    """Salesforce: Field of Study was Computer Science (ok), then a retry failed to re-open the prompt (empty actual)."""
    filled = [
        {"page": 2, "step": "current step 2 of 6 My Experience", "attempt": 1, "key": "wd22",
         "label": "Field of Study", "ok": True, "actual": "Computer Science"},
        {"page": 2, "step": "current step 2 of 6 My Experience", "attempt": 2, "key": "wd22",
         "label": "Field of Study", "ok": False, "actual": "",
         "note": "no major option in chain ['Statistics & Machine Learning', 'Machine Learning', 'Statistics', 'Computer Science', 'Mathematics']"},
    ]
    assert final_gate.check(_res(filled), {})
    # a later failure that reports a real (wrong/empty-on-purpose) actual still blocks
    cleared = [filled[0], {**filled[1], "actual": "(cleared)"}]
    assert not final_gate.check(_res(cleared), {})
