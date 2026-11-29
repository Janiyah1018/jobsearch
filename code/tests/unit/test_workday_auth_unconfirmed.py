"""Create Account that leaves an unclear page state is confirmed (and recorded) once the verification email arrives."""
from apply import workday
from apply.accounts import Credentials


class _Page:
    url = "https://acme.wd1.myworkdayjobs.com/x"

    def __init__(self):
        self.gone = []

    def goto(self, url, **kw):
        self.gone.append(url)

    def locator(self, sel):
        class L:
            def count(self): return 0
        return L()


def test_unclear_create_is_recorded_after_verification_link(monkeypatch):
    states = iter(["create", "unknown", "verify_sent", "wizard"])
    cur = {"s": None}

    def page_state(page):
        if cur["s"] is None or cur.get("advance"):
            cur["s"] = next(states); cur["advance"] = False
        return cur["s"]

    def advance(*a, **k):
        cur["advance"] = True
        return True

    for name, fn in {"_settle": lambda *a, **k: None, "_captcha": lambda p: "", "_body_text": lambda p: "",
                     "_fill_input": lambda *a, **k: None, "_errors": lambda p: [], "_click_any": advance,
                     "page_state": page_state}.items():
        monkeypatch.setattr(workday, name, fn)
    monkeypatch.setattr(workday, "_submit_auth", lambda *a, **k: advance())
    orig_goto = _Page.goto
    page = _Page()
    page.goto = lambda url, **kw: (orig_goto(page, url), advance())
    recorded = []
    out = workday.authenticate(page, Credentials("r@x.edu", "pw", "shared"), on_created=recorded.append,
                               get_link=lambda since, host: "https://acme/verify")
    assert out.ok and out.created
    assert len(recorded) == 1 and recorded[0].source == "shared"
    assert page.gone == ["https://acme/verify"]
