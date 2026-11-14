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
    pending = {"My Information:x:": {"field": "AI use", "reason": "Ryan answers", "step": "My Information", "required": True}}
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
