from apply import answer_planner as ap


def test_default_backend_is_deepseek_flash(monkeypatch):
    monkeypatch.delenv("APPLY_LLM_BACKEND", raising=False)
    monkeypatch.delenv("DEEPSEEK_MODEL", raising=False)
    monkeypatch.delenv("DEEPSEEK_BASE_URL", raising=False)
    monkeypatch.setenv("DEEPSEEK_API_KEY", "test-not-a-real-key")
    c = ap.OpenAIJSONClient()
    assert c.backend == "deepseek" and c.model == "deepseek-flash"
    assert str(c.client.base_url).rstrip("/") == "https://api.deepseek.com"
    assert c.stats.as_dict()["est_cost_usd"] is None  # no hard-coded DeepSeek price


def test_missing_deepseek_key_is_a_clear_error(monkeypatch):
    monkeypatch.delenv("APPLY_LLM_BACKEND", raising=False)
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)
    try:
        ap.OpenAIJSONClient()
    except RuntimeError as e:
        assert "DEEPSEEK_API_KEY" in str(e)
    else:
        raise AssertionError("expected RuntimeError")


def test_openai_backend_still_selectable(monkeypatch):
    monkeypatch.setenv("APPLY_LLM_BACKEND", "openai")
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test")
    c = ap.OpenAIJSONClient()
    assert c.backend == "openai" and c.model
