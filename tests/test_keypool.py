"""Gemini key rotation: 429 -> next key, 400/403 -> dead for the run, 503 -> short wait, all gone -> Groq;
no full key ever in a log line."""
import types

import pytest

import keypool
import run

K1, K2, K3 = "AIzaSyA_fake_key_one_1111abcd", "AIzaSyB_fake_key_two_2222wxyz", "AIzaSyC_fake_key_three_3339x2Q"


def pool(logs, keys=(K1, K2, K3)):
    return keypool.GeminiKeyPool(list(keys), log=logs.append, sleep=lambda s: None)


def test_collect_keys_from_all_secrets_without_duplicates():
    env = {"GEMINI_API_KEYS": f"{K1}, {K2}\n{K1}", "GEMINI_API_KEY": K2, "GEMINI_API_KEY_1": K3,
           "GEMINI_API_KEY_3": ""}
    assert keypool.collect_keys(env) == [K1, K2, K3]
    assert keypool.mask(K3) == "****9x2Q"


def test_429_rotates_to_the_next_key_and_cools_down():
    logs, used = [], []
    p = pool(logs)

    def fn(key):
        used.append(key)
        if key == K1:
            raise RuntimeError("429 RESOURCE_EXHAUSTED. quota exceeded")
        return "ok"

    assert p.call(fn, model="m") == "ok" and used == [K1, K2]
    assert p.healthy("m") == [1, 2] and p.healthy("other-model") == [0, 1, 2]  # cooldown is per model
    assert "gemini[1] (****abcd): QUOTA 429" in logs[0]


def test_403_and_invalid_key_are_dead_for_the_rest_of_the_run():
    logs = []
    p = pool(logs)

    def fn(key):
        if key == K1:
            raise RuntimeError("403 PERMISSION_DENIED. Your API key was reported as leaked.")
        if key == K2:
            raise RuntimeError("400 INVALID_ARGUMENT. API key not valid. Please pass a valid API key. API_KEY_INVALID")
        return key[-4:]

    assert p.call(fn) == "9x2Q"
    assert p.dead == {0, 1}
    calls = []
    assert p.call(lambda k: calls.append(k) or "again") == "again" and calls == [K3]  # dead keys never tried again
    assert any("gemini[1] (****abcd): DEAD 403" in m for m in logs)
    assert any("gemini[2] (****wxyz): DEAD 400" in m for m in logs)


def test_503_waits_and_tries_the_next_key():
    waits = []
    p = keypool.GeminiKeyPool([K1, K2], log=lambda m: None, sleep=waits.append)
    assert p.call(lambda k: (_ for _ in ()).throw(RuntimeError("503 UNAVAILABLE overloaded")) if k == K1 else "ok") == "ok"
    assert waits and 0 not in p.dead


def test_round_robin_spreads_calls():
    p = pool([])
    got = [p.call(lambda k: k) for _ in range(4)]
    assert got == [K1, K2, K3, K1]


def test_no_full_key_in_logs_or_errors():
    logs = []
    p = pool(logs, keys=(K1, K2))

    def fn(key):
        raise RuntimeError(f"403 PERMISSION_DENIED for key={key} (also AIzaSyZZZZ_unknown_key_value_5555)")

    with pytest.raises(keypool.NoHealthyKey) as e:
        p.call(fn)
    text = " ".join(logs) + str(e.value)
    for k in (K1, K2, "AIzaSyZZZZ_unknown_key_value_5555"):
        assert k not in text
    assert "****abcd" in text and "****wxyz" in text
    # a non-key error (safety block) is raised to the caller, also masked
    p2 = pool([])
    with pytest.raises(Exception) as e2:
        p2.call(lambda k: (_ for _ in ()).throw(ValueError(f"blocked by safety, key {k}")))
    assert K1 not in str(e2.value)


def test_planner_falls_back_to_groq_only_when_every_key_is_gone(monkeypatch):
    logs = []
    monkeypatch.setattr(run, "_KEYS", pool(logs))
    monkeypatch.setitem(run.CFG, "planner", "gemini")
    tried = []

    class Models:
        def __init__(self, key):
            self.key = key

        def generate_content(self, model, contents, config):
            tried.append((model, self.key))
            raise RuntimeError("429 RESOURCE_EXHAUSTED" if self.key != K3 else "403 API key expired")

    monkeypatch.setattr(run, "_client", lambda key: types.SimpleNamespace(models=Models(key)))
    monkeypatch.setenv("GROQ_API_KEY", "gsk_test")
    monkeypatch.setattr(run, "_ask_groq_text", lambda p, temperature=0.6: '{"from": "groq"}')
    from conftest import ORIG_ASK_PLANNER

    assert ORIG_ASK_PLANNER("prompt") == '{"from": "groq"}'
    models = {m for m, _ in tried}
    assert len(models) >= 1 and {k for _, k in tried} == {K1, K2, K3}
    assert not any(k in " ".join(logs) for k in (K1, K2, K3))


def test_busy_model_raises_model_busy_after_two_keys():
    logs, tried = [], []
    p = pool(logs)

    def fn(key):
        tried.append(key)
        raise TimeoutError()  # an httpx / socket timeout: empty message

    with pytest.raises(keypool.ModelBusy):
        p.call(fn, model="gemini-3.5-flash", busy_limit=2)
    assert tried == [K1, K2] and not p.dead  # the third key is not burnt on the stuck model


def test_planner_switches_to_the_stable_model_not_to_groq(monkeypatch):
    logs = []
    monkeypatch.setattr(run, "_KEYS", pool(logs))
    monkeypatch.setitem(run.CFG, "planner", "gemini")
    monkeypatch.setitem(run.CFG, "gemini_text_model", "gemini-3.5-flash")
    tried = []

    class Models:
        def __init__(self, key):
            self.key = key

        def generate_content(self, model, contents, config):
            tried.append((model, self.key))
            if self.key == K3:
                raise RuntimeError("403 PERMISSION_DENIED")
            if model == "gemini-3.5-flash":
                raise RuntimeError("503 UNAVAILABLE. The model is overloaded.")
            return types.SimpleNamespace(text='{"from": "%s"}' % model, candidates=[])

    monkeypatch.setattr(run, "_client", lambda key: types.SimpleNamespace(models=Models(key)))
    monkeypatch.setattr(run, "_ask_groq_text", lambda p, temperature=0.6: '{"from": "groq"}')
    from conftest import ORIG_ASK_PLANNER

    assert ORIG_ASK_PLANNER("prompt") == '{"from": "%s"}' % keypool.MODEL_FALLBACKS[0]
    on_main = [k for m, k in tried if m == "gemini-3.5-flash"]
    assert len(on_main) == 1  # the first 503 on the main model hands over at once - no key is burnt on it
    # a 403 key is dead for the rest of the run
    run._KEYS.cursor = 2
    ORIG_ASK_PLANNER("again")
    assert 2 in run._KEYS.dead and any("DEAD 403" in m for m in logs)
    assert not any(k in " ".join(logs) for k in (K1, K2, K3))


def test_a_stuck_main_model_is_skipped_after_its_10s_probe(monkeypatch):
    monkeypatch.setattr(run, "_KEYS", pool([]))
    monkeypatch.setitem(run.CFG, "planner", "gemini")
    monkeypatch.setitem(run.CFG, "gemini_text_model", "gemini-3.5-flash")
    monkeypatch.setattr(run, "_model_alive", lambda model, ttl=600.0: model != "gemini-3.5-flash")
    tried = []

    class Models:
        def generate_content(self, model, contents, config):
            tried.append(model)
            return types.SimpleNamespace(text='{"ok": 1}', candidates=[])

    monkeypatch.setattr(run, "_client", lambda key: types.SimpleNamespace(models=Models()))
    from conftest import ORIG_ASK_PLANNER

    assert ORIG_ASK_PLANNER("p") == '{"ok": 1}'
    assert tried == [keypool.MODEL_FALLBACKS[0]]  # the main model was never asked


def test_model_probe_marks_a_timeout_as_busy(monkeypatch):
    from conftest import ORIG_MODEL_ALIVE

    monkeypatch.setattr(run, "_KEYS", pool([]))
    run._ALIVE.clear()

    class Boom:
        def __init__(self, *a, **k):
            self.models = self

        def generate_content(self, **k):
            raise TimeoutError()

    import google.genai as genai

    monkeypatch.setattr(genai, "Client", Boom)
    assert ORIG_MODEL_ALIVE("gemini-3.5-flash") is False
    assert run._ALIVE["gemini-3.5-flash"][1] is False
    assert keypool.PROBE_TIMEOUT_S == 10 and "gemini-2.5-flash" not in keypool.MODEL_FALLBACKS
