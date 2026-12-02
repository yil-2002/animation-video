"""scripts/check_keys.py: status words and no secret in its output."""
import importlib.util
import sys

from conftest import ROOT

spec = importlib.util.spec_from_file_location("check_keys", ROOT / "scripts" / "check_keys.py")
ck = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ck)


def test_verdicts():
    assert ck.verdict(200, "") == "OK"
    assert ck.verdict(429, "RESOURCE_EXHAUSTED") == "QUOTA 429"
    assert ck.verdict(403, "PERMISSION_DENIED") == "DEAD 403" and ck.verdict(401, "") == "DEAD 401"
    assert ck.verdict(400, "API key not valid. API_KEY_INVALID") == "DEAD 400"
    assert ck.verdict(503, "") == "BUSY 503" and ck.verdict(0, "URLError") == "ERR URLError"


def test_output_never_contains_a_secret(monkeypatch, capsys):
    secret = "AIzaSyD_super_secret_value_1234WXYZ"
    for k in list(ck.os.environ):
        if k.startswith(("GEMINI", "GROQ", "TELEGRAM", "CF_", "HF_", "KAGGLE", "ANTHROPIC", "FAL")):
            monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv("GEMINI_API_KEY_2", secret)
    monkeypatch.setenv("GROQ_API_KEY", "gsk_another_secret_token_5678")
    monkeypatch.setattr(ck, "gemini", lambda key, model: "QUOTA 429")
    monkeypatch.setattr(ck, "bearer", lambda url, token, extra=None: "DEAD 401")
    monkeypatch.setattr(sys, "argv", ["check_keys.py"])
    assert ck.main() == 0
    out = capsys.readouterr().out
    assert "****WXYZ" in out and "QUOTA 429" in out and "DEAD 401" in out and "MISSING" in out
    assert secret not in out and "gsk_another_secret_token_5678" not in out


def _fake_http(answers):
    calls = []

    def http(url, headers=None, body=None, timeout=8):
        model = "list" if "models?pageSize=1" in url else url.split("/models/")[1].split(":")[0]
        calls.append((model, timeout))
        return answers[model]
    return http, calls


def test_gemini_two_step_with_fallback_model(monkeypatch):
    http, calls = _fake_http({"list": (200, "{}"), "gemini-3.5-flash": (0, "TimeoutError"),
                              "gemini-3.5-flash-lite": (200, "{}")})
    monkeypatch.setattr(ck, "http", http)
    assert ck.gemini("k", "gemini-3.5-flash") == "OK (3.5-flash-lite; 3.5-flash TIMEOUT)"
    assert calls[0] == ("list", 10) and calls[1] == ("gemini-3.5-flash", 20)
    http, _ = _fake_http({"list": (200, "{}"), "gemini-3.5-flash": (503, "UNAVAILABLE"),
                          "gemini-3.5-flash-lite": (200, "{}")})
    monkeypatch.setattr(ck, "http", http)
    assert ck.gemini("k", "gemini-3.5-flash") == "OK (3.5-flash-lite; 3.5-flash BUSY)"
    http, _ = _fake_http({"list": (200, "{}"), "gemini-3.5-flash": (429, "RESOURCE_EXHAUSTED"),
                          "gemini-3.5-flash-lite": (429, ""), "gemini-flash-lite-latest": (429, ""), "gemini-flash-latest": (429, "")})
    monkeypatch.setattr(ck, "http", http)
    assert ck.gemini("k", "gemini-3.5-flash").startswith("QUOTA 429")
    http, _ = _fake_http({"list": (200, "{}"), "gemini-3.5-flash": (200, "{}")})
    monkeypatch.setattr(ck, "http", http)
    assert ck.gemini("k", "gemini-3.5-flash") == "OK (3.5-flash)"


def test_gemini_dead_keys(monkeypatch):
    for code in (400, 403):
        http, calls = _fake_http({"list": (code, "API_KEY_INVALID")})
        monkeypatch.setattr(ck, "http", http)
        assert ck.gemini("k", "gemini-3.5-flash") == f"DEAD {code}" and len(calls) == 1  # no quota probe


def test_optional_keys_are_not_errors(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("FAL_KEY", raising=False)
    st = {n: s for n, _, s in ck.checks()}
    assert st["ANTHROPIC_API_KEY"] == st["FAL_KEY"] == "OPTIONAL (not set)"
