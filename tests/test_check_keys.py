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
