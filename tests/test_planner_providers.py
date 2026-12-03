"""A 503 on the fallback Gemini or a Groq 400 never ends the run: wait, ask again, take whoever answers."""
import pytest

import run
from conftest import ORIG_ASK_PLANNER
from keypool import MODEL_FALLBACKS


@pytest.fixture
def providers(monkeypatch):
    calls, slept = [], []
    monkeypatch.setitem(run.CFG, "planner", "gemini")
    monkeypatch.setenv("GROQ_API_KEY", "test")
    monkeypatch.setattr(run.time, "sleep", slept.append)

    def setup(gemini: list, groq: list):
        def take(name: str, answers: list):
            def fn(*a, **k):
                calls.append(name)
                x = answers.pop(0)
                if isinstance(x, Exception):
                    raise x
                return x
            return fn
        monkeypatch.setattr(run, "_ask_gemini_models", take("gemini", gemini))
        monkeypatch.setattr(run, "_ask_groq_text", take("groq", groq))
        return calls, slept

    return setup


def test_groq_400_goes_back_to_gemini_after_a_pause(providers):
    calls, slept = providers([RuntimeError("503"), "ok"], [ValueError("400 json_validate_failed")])
    assert ORIG_ASK_PLANNER("p") == "ok"
    assert calls == ["gemini", "groq", "gemini"] and slept == [20]


def test_only_when_every_pass_fails_does_the_planner_give_up(providers):
    calls, slept = providers([RuntimeError("503")] * 3, [ValueError("400")] * 3)
    with pytest.raises(ValueError):
        ORIG_ASK_PLANNER("p")
    assert len(calls) == 6 and slept == [20, 45]


def test_no_retired_model_aliases():
    assert MODEL_FALLBACKS == ["gemini-3.5-flash-lite"]
    assert run.FALLBACK_BUSY_TRIES >= 3
