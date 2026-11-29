"""Tapestry/HUB 2026-11-15: Enter on a one-hit search auto-selects it; _pick_one must accept that chip (no Math fallback)."""
from types import SimpleNamespace
from apply import workday as wd


class Kb:
    def press(self, k): pass


class Opts:
    def __init__(self, t): self.t = t
    def all_inner_texts(self): return list(self.t)


def test_pick_one_accepts_chip_selected_by_enter(monkeypatch):
    chips = [[]]
    page = SimpleNamespace(keyboard=Kb())

    def search(page_, inp, w, before, loose=False):
        chips[0] = ["Statistics"]  # Workday auto-selected the single hit on Enter
        return Opts(["Statistics", "Statistics"]), ["Statistics", "Statistics"], 0

    monkeypatch.setattr(wd, "_open_prompt", lambda p, k: (None, Opts(["Accounting", "Advertising"])))
    monkeypatch.setattr(wd, "_search_prompt", search)
    filler = wd.WorkdayFiller.__new__(wd.WorkdayFiller)
    filler.page = page
    monkeypatch.setattr(wd.WorkdayFiller, "c", lambda self, f: None)
    monkeypatch.setattr(wd.WorkdayFiller, "_chips", staticmethod(lambda c: list(chips[0])))
    f = SimpleNamespace(key="wd23", label="Field of Study")
    assert filler._pick_one(f, "Statistics", loose=True) == "Statistics"
