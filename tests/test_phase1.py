"""Run 46947125338 fixes: non-fatal previews push, the planner locked to the Completeness Gate, no back-referring
starts, a special template once per reel, the 20 s main spelling model with a lite + Groq audit fallback."""
import contextlib
import io
import json
import sys
import types
from pathlib import Path

import pytest

import run
from conftest import ORIG_SPELL_ANSWER

BEATS = [{"i": i, "start": i * 3.0, "end": i * 3.0 + 2.8, "text": "so'z so'z" + ("." if i % 3 == 2 else "")}
         for i in range(60)]


def W(*texts):
    return [{"text": t, "start": k * 0.5, "end": k * 0.5 + 0.4} for k, t in enumerate(texts)]


def test_previews_push_is_non_fatal_with_one_retry():
    y = (run.ROOT / ".github" / "workflows" / "reel.yml").read_text()
    step = y.split("Publish previews to the 'previews' branch")[1].split("- name:")[0]
    assert "continue-on-error: true" in step and "one retry" in step and step.count("git push -q origin HEAD:previews") == 2


@pytest.mark.parametrize("text", ["Bizda yo'qmi shunaqasi?", "Shuning uchun biz", "Mana buni yaxshi bilib oling",
                                  "Shunday qilib, u", "Chunki odam", "Oʻsha kuni", "Demak, sabr"])
def test_back_referring_starts(text):
    assert run._refers_back(text)


@pytest.mark.parametrize("text", ["Sabr qilgan odam", "Bugun ertalab", "Mana hozir qarang", "Unutmang, birodar",
                                  "Odamlar bilan muomala", "Siz hech o'ylab ko'rganmisiz?", "Shuningdek, sabr", "Mana bugun"])
def test_own_context_starts(text):
    assert not run._refers_back(text)


def test_pick_blocks_a_back_referring_start(tmp_path: Path):
    beats = [dict(b) for b in BEATS]
    beats[3]["text"] = "Bizda yo'qmi shunaqasi?"
    run._ask_planner = lambda p, **kw: json.dumps({"candidates": [
        {"start_i": 3, "end_i": 17, "topic": 9, "hook": 9, "clear": 9, "emotion": 9, "send": 9,
         "complete_start": 1, "complete_end": 1},
        {"start_i": 30, "end_i": 44, "topic": 6, "hook": 6, "clear": 6, "emotion": 6, "send": 6,
         "complete_start": 1, "complete_end": 1}]})
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        win = run.pick_window(beats, tmp_path)
    assert win[0] >= 28 and "referring back" in buf.getvalue()


def test_lock_to_window_allows_small_moves_only():
    fine = [{"i": i, "start": float(i), "end": i + 0.9, "text": "soʻz"} for i in range(80)]
    ok = {"clips": [{"start_i": 11, "end_i": 41, "beats": []}]}
    assert run._lock_to_window(ok, fine, (10, 40))["clips"][0]["start_i"] == 11  # 1.0 s: a sentence-edge tweak
    far = {"clips": [{"start_i": 22, "end_i": 52, "beats": [{"i": 30}, {"i": 51}]}]}
    with contextlib.redirect_stdout(io.StringIO()):
        c = run._lock_to_window(far, fine, (10, 40))["clips"][0]
    assert (c["start_i"], c["end_i"]) == (10, 40) and [b["i"] for b in c["beats"]] == [30]
    fine[11]["text"] = "Shuning uchun"
    with contextlib.redirect_stdout(io.StringIO()):
        c = run._lock_to_window({"clips": [{"start_i": 11, "end_i": 40}]}, fine, (10, 40))["clips"][0]
    assert c["start_i"] == 10


@pytest.mark.parametrize("film", [False, True])
def test_planner_cannot_leave_the_gate_span(tmp_path: Path, monkeypatch, film):
    monkeypatch.setattr(run, "FILM_MODE", film)
    run.CFG.update(min_clip_s=40, max_clip_s=65, clips_per_lecture=1, planner="gemini", max_animated_beats=0)
    run._KEYS.keys[:] = ["k"]; run._KEYS.dead.clear(); run._KEYS.cool.clear()
    scenes = [{"start_i": 25 + 3 * k, "end_i": 27 + 3 * k, "template": t, "bg_prompt": f"place {k}"}
              for k, t in enumerate(["parallax_contemplation", "journey_walk", "dua_light", "parallax_contemplation"])]
    answers = iter([
        '{"candidates":[{"start_i":21,"end_i":35,"topic":9,"pillar":1,"hook":8,"clear":8,"emotion":8,"send":8,'
        '"accuse":0,"complete_start":1,"complete_end":1}]}',
        json.dumps({"clips": [{"start_i": 25, "end_i": 38, "title": "t", "caption": "c", "scenes": scenes}]}),
    ])
    run._ask_planner = lambda p, **kw: next(answers, "{}")
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        c = run.plan(BEATS, tmp_path)["clips"][0]
    assert (c["start_i"], c["end_i"]) == (21, 35) and "locked to the completeness gate" in buf.getvalue()
    assert [b["i"] for b in c["beats"]] == list(range(21, 36))


def test_a_special_template_only_once_per_reel(monkeypatch):
    monkeypatch.setattr(run, "FILM_MODE", False)
    seq = ["parallax_contemplation", "room_time_lapse", "journey_walk", "dua_light", "room_time_lapse",
           "parallax_contemplation"]
    data = {"clips": [{"start_i": 0, "end_i": 17, "scenes": [
        {"start_i": 3 * k, "end_i": 3 * k + 2, "template": t, "bg_prompt": f"p{k}"} for k, t in enumerate(seq)]}]}
    with contextlib.redirect_stdout(io.StringIO()):
        sc = run._scenes_to_beats(data, BEATS)["clips"][0]["scenes"]
    ts = [s["template"] for s in sc]
    for t in set(ts) - set(run.REPEATABLE):
        assert ts.count(t) == 1, ts
    assert all(a != b for a, b in zip(ts, ts[1:]))
    room = [s for s in sc if s["template"] == "room_time_lapse"]
    assert all(s["character_pose"] in run.POSE_OK[s["template"]] for s in sc) and len(room) == 1


# ----------------------------------------------------------------- spelling
@pytest.fixture
def spelling(monkeypatch):
    monkeypatch.setattr(run, "_spell_answer", ORIG_SPELL_ANSWER)
    monkeypatch.setitem(run.CFG, "planner", "gemini")
    monkeypatch.setitem(run.CFG, "gemini_text_model", "gemini-3.5-flash")
    monkeypatch.setattr(run._KEYS, "keys", ["k"])
    monkeypatch.setenv("GROQ_API_KEY", "x")
    calls = {"main": 0, "lite": [], "groq": []}

    class FakeGroq:
        answer = None

        def __init__(self, *a, **kw):
            self.chat = types.SimpleNamespace(completions=types.SimpleNamespace(create=self.create))

        def create(self, model, messages, **kw):
            calls["groq"].append((model, messages[0]["content"]))
            msg = types.SimpleNamespace(content=FakeGroq.answer)
            return types.SimpleNamespace(choices=[types.SimpleNamespace(message=msg)])

    monkeypatch.setitem(sys.modules, "groq", types.SimpleNamespace(Groq=FakeGroq))
    return calls, FakeGroq


WS = ("Ular", "uni", "qadrlashmadi.", "dunyu-oxiratda", "baxt", "bor.")
LITE = {"words": ["Ular", "uni", "esdan chiqarishadi.", "dunyu-oxiratda", "baxt", "bor."], "keys": [4],
        "restored": [2], "arabic": []}


def test_spelling_main_model_answers_in_20_s(spelling, monkeypatch, tmp_path):
    calls, _ = spelling
    assert run.SPELL_V >= 8 and run.SPELL_MAIN_TIMEOUT_S == 20 and run.SPELL_AUDIT_MODEL == "llama-3.3-70b-versatile"
    good = dict(LITE, words=["Ular", "uni", "qadrlashmadi.", "dunyo-yu oxiratda", "baxt", "bor."], restored=[3])
    monkeypatch.setattr(run, "_ask_spell_main", lambda p: json.dumps(good))
    with contextlib.redirect_stdout(io.StringIO()):
        texts, _ = run.correct_words(W(*WS), tmp_path / "s.json")
    assert texts[2] == "qadrlashmadi." and texts[3].lower().startswith("dunyo") and not calls["groq"]


def test_spelling_lite_answer_is_audited_by_groq(spelling, monkeypatch, tmp_path):
    calls, groq = spelling

    def busy(p):
        raise TimeoutError("timed out")

    monkeypatch.setattr(run, "_ask_spell_main", busy)
    monkeypatch.setattr(run, "_ask_gemini_models", lambda models, p, t: (calls["lite"].append(models), json.dumps(LITE))[1])
    groq.answer = json.dumps({"words": ["Ular", "uni", "qadrlashmadi.", "dunyo-yu oxiratda", "baxt", "bor."],
                              "restored": [3]})
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        texts, keys = run.correct_words(W(*WS), tmp_path / "s.json")
    assert calls["lite"] and "gemini-3.5-flash" not in calls["lite"][0]
    assert calls["groq"][0][0] == "llama-3.3-70b-versatile" and "qadrlashmadi. => esdan chiqarishadi." in calls["groq"][0][1]
    assert texts[2] == "qadrlashmadi." and texts[3].lower().startswith("dunyo") and keys == {4}
    assert "groq audit" in buf.getvalue()


def test_spelling_audit_unusable_keeps_the_guarded_lite_answer(spelling, monkeypatch, tmp_path):
    calls, groq = spelling
    monkeypatch.setattr(run, "_ask_spell_main", lambda p: (_ for _ in ()).throw(RuntimeError("503 UNAVAILABLE")))
    monkeypatch.setattr(run, "_ask_gemini_models", lambda models, p, t: json.dumps(dict(LITE, restored=[])))
    groq.answer = json.dumps({"words": ["only", "two"]})
    with contextlib.redirect_stdout(io.StringIO()):
        texts, _ = run.correct_words(W(*WS), tmp_path / "s.json")
    # the lite synonym swap was not declared a restoration: the guard gives the speaker's word back
    assert texts[2].lower().startswith("qadrlashmadi")


def test_spelling_groq_when_every_gemini_model_is_down(spelling, monkeypatch, tmp_path):
    calls, _ = spelling
    monkeypatch.setattr(run, "_ask_spell_main", lambda p: (_ for _ in ()).throw(TimeoutError()))

    def down(models, p, t):
        raise RuntimeError("503")

    monkeypatch.setattr(run, "_ask_gemini_models", down)
    monkeypatch.setattr(run, "_ask_groq_text", lambda p, temperature=0.6: json.dumps(dict(LITE, words=list(WS))))
    with contextlib.redirect_stdout(io.StringIO()):
        texts, _ = run.correct_words(W(*WS), tmp_path / "s.json")
    assert texts[2] == "qadrlashmadi."


def test_lock_survives_odd_planner_answers():
    fine = [{"i": i, "start": float(i), "end": i + 0.9, "text": "soʻz"} for i in range(80)]
    with contextlib.redirect_stdout(io.StringIO()):
        c = run._lock_to_window({"clips": [{"start_i": None, "end_i": "41.0", "beats": [{"i": None}, {"i": 20}]}]},
                                fine, (10, 40))["clips"][0]
    assert (c["start_i"], c["end_i"]) == (10, 40) and c["beats"] == [{"i": 20}]
    assert run._lock_to_window("garbage", fine, (10, 40)) == "garbage"
    with contextlib.redirect_stdout(io.StringIO()):  # an end cut 20 s short goes back to the gate's end
        c = run._lock_to_window({"clips": [{"start_i": 11, "end_i": 20}]}, fine, (10, 40))["clips"][0]
    assert (c["start_i"], c["end_i"]) == (11, 40)


def test_spelling_main_answer_without_words_goes_to_lite(spelling, monkeypatch, tmp_path):
    calls, groq = spelling
    monkeypatch.setattr(run, "_ask_spell_main", lambda p: "[1, 2]")
    monkeypatch.setattr(run, "_ask_gemini_models", lambda models, p, t: (calls["lite"].append(models), json.dumps(LITE))[1])
    groq.answer = json.dumps({"words": ["Ular", "uni", "qadrlashmadi.", "dunyo-yu oxiratda", "baxt", "bor."]})
    with contextlib.redirect_stdout(io.StringIO()):
        texts, _ = run.correct_words(W(*WS), tmp_path / "s.json")
    assert calls["lite"] and texts[2] == "qadrlashmadi."
