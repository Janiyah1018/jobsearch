"""apply.config / apply.templates: relative defaults, local overrides, env aliases, template manifest."""
import json
from pathlib import Path

import pytest

from apply import config, templates


@pytest.fixture(autouse=True)
def _fresh(monkeypatch, tmp_path):
    monkeypatch.setenv("APPLY_CONFIG", str(tmp_path / "none.toml"))   # ignore this machine's local.toml
    from conftest import ISOLATED
    for k in list(config.ENV_ALIASES) + list(ISOLATED):  # conftest isolates these; test the real defaults here
        monkeypatch.delenv(k, raising=False)
    config.reload()
    yield
    config.reload()


def test_defaults_follow_jobapply_home():
    import os
    code = config.code_root()
    home = Path(os.environ["JOBAPPLY_HOME"]).resolve()
    assert config.repo_root() == code and (code / "src" / "apply" / "config.py").is_file()
    assert config.data_root() == home == config.project_root()
    assert config.path("tracker") == home / "tracking" / "applications.xlsx"
    assert config.path("accounts") == home / "tracking" / "accounts.xlsx"
    assert config.path("all_info") == home / "me" / "profile.md"
    assert config.path("form_answers") == home / "me" / "form_answers.md"
    assert config.path("attempts") == home / "state" / "attempts.jsonl"
    assert config.path("mail_state") == home / "state" / "mail_state.json"
    assert config.path("p4_runs") == home / "state" / "runs" / "p4"
    assert config.path("scraper_state") == home / "state" / "scraper"
    assert config.path("inbox_dir") == home / "inbox_from_bot"
    assert config.path("scraper_root") == code / "scraper"
    assert config.path("templates_manifest") == home / "me" / "templates.toml"
    assert config.get("llm", "backend") == "deepseek"
    assert config.flag("tracking", "live_excel_write") is False


def test_unset_home_defaults_to_documents_jobapply(monkeypatch):
    monkeypatch.delenv("JOBAPPLY_HOME", raising=False)
    monkeypatch.delenv("APPLY_DATA_ROOT", raising=False)
    config.reload()
    assert config.data_root() == Path("~/Documents/jobapply").expanduser().resolve()


def test_local_toml_and_data_root(monkeypatch, tmp_path):
    loc = tmp_path / "local.toml"
    loc.write_text(f'[paths]\ndata_root = "{tmp_path / "data"}"\n[secrets]\ndir = "{tmp_path / "sec"}"\n'
                   '[llm]\nbackend = "openai"\n', encoding="utf-8")
    monkeypatch.setenv("APPLY_CONFIG", str(loc))
    monkeypatch.delenv("JOBAPPLY_HOME", raising=False)
    monkeypatch.delenv("JOBAPPLY_SECRETS", raising=False)
    monkeypatch.delenv("APPLY_DATA_ROOT", raising=False)
    config.reload()
    assert config.path("tracker") == tmp_path / "data" / "tracking" / "applications.xlsx"
    assert config.path("scraper_root") == config.code_root() / "scraper"      # code stays code-anchored
    assert config.path("attempts") == tmp_path / "data" / "state" / "attempts.jsonl"
    assert config.secret_file("workday_password_file") == tmp_path / "sec" / "workday-password.txt"
    assert config.get("llm", "backend") == "openai"


def test_env_aliases_win(monkeypatch, tmp_path):
    monkeypatch.setenv("APPLY_ALL_INFO", str(tmp_path / "x.txt"))
    monkeypatch.setenv("APPLY_LLM_BACKEND", "openai")
    monkeypatch.setenv("APPLY_PATHS_RUNS_DIR", "elsewhere")
    monkeypatch.setenv("APPLY_TRACKING_LIVE_EXCEL_WRITE", "true")
    assert config.path("all_info") == tmp_path / "x.txt"
    assert config.get("llm", "backend") == "openai"
    assert config.path("runs_dir") == config.data_root() / "elsewhere"
    assert config.flag("tracking", "live_excel_write") is True


def test_summary_has_no_secret_values():
    s = json.dumps(config.summary(), ensure_ascii=False)
    assert "secrets" in s and ("present" in s or "missing" in s)


def test_template_manifest_is_single_source():
    ts = templates.all_templates()
    assert {t.p2_key for t in ts.values()} == {"AI", "SWE_2028", "SWE_2029", "Data Engineer", "General Data"}
    for t in ts.values():
        assert t.pdf.is_relative_to(config.data_root() / "resumes" / "templates")
    assert templates.for_direction("SWE").key == "SWE-2028"
    assert templates.for_direction("SWE", 2029).key == "SWE-2029"
    assert templates.for_direction("Data Engineer").role_category == "DATA"


def test_grad_year_from_new_template_paths():
    from apply.p2 import selector
    from apply import rules
    t29, t28, ai = (templates.all_templates()[k].pdf for k in ("SWE-2029", "SWE-2028", "AI"))
    assert selector.grad_year_from_pdf(str(t29)) == 2029
    assert selector.grad_year_from_pdf(str(t28)) == 2028
    assert selector.grad_year_from_pdf(str(ai)) == 2028
    assert selector.grad_year_from_pdf("resumes/templates/SWE-2029/Example Resume.pdf") == 2029
    assert rules.effective_grad_year(None, str(t29)) == 2029


@pytest.mark.skipif(not (config.project_root() / "resumes" / "templates" / "AI" / "Example Resume.pdf").exists(),
                    reason="resume templates not on this machine")
def test_p2_resume_text_json(tmp_path):
    out = templates.p2_resume_text_json(tmp_path / "t.json", cache_dir=tmp_path / "cache")
    m = json.loads(out.read_text())
    assert {"AI", "SWE_2028", "SWE_2029", "Data Engineer", "General Data", "SWE"} <= set(m)
    assert "Example" in Path(m["AI"]).read_text() or len(Path(m["AI"]).read_text()) > 200


def test_ledger_reads_attempts_jsonl(tmp_path):
    from apply import orchestrate
    led = tmp_path / "attempts.jsonl"
    orchestrate.append_attempt(led, {"kind": "submit_attempted", "url": "https://x.wd1.myworkdayjobs.com/a/job/B_R123",
                                     "company": "Acme", "title": "SWE Intern"})
    led.open("a").write('{"schema": 1, "kind": "exclude_list", "url": "https://boards.greenhouse.io/foo/jobs/999"}\n')
    L = orchestrate.Ledger(attempts=led)
    assert "attempted before" in L.duplicate("Other", "Other", "https://boards.greenhouse.io/foo/jobs/999")
    assert "same company+title" in L.duplicate("Acme", "SWE Intern", "https://acme.com/other")
    assert L.duplicate("Nobody", "Data Intern", "https://nobody.com/1") == ""
