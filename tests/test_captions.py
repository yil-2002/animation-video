"""Spelling guard, -mi clitic, Arabic restoring (captions of every reel)."""
import json
from pathlib import Path

import run


def W(*ts):
    return [{"text": t, "start": k * 0.4, "end": k * 0.4 + 0.35} for k, t in enumerate(ts)]


def test_shown_text_never_shows_tilde():
    assert run.shown_text("~.") == "" and run.shown_text(" ~Umr~ ") == "Umr"


def test_mi_clitic_glued_across_beats_and_inside_a_beat():
    ws = W("axir", "shokir", "banda", "boʻlmay", "mi?")
    assert run._guard([w["text"] for w in ws], ws)[3:] == ["boʻlmaymi?", "-"]
    j = run._join_split([dict(w, text=t) for w, t in zip(ws, ["Axir", "shokir", "banda", "boʻlmay", "mi?"])])
    assert j[-1]["text"] == "boʻlmaymi?" and j[-1]["end"] == ws[-1]["end"]


def test_guard_lets_real_repairs_through_but_keeps_key_words():
    ws = W("naxotki", "oʻz", "oʻzingizni", "sis.")
    assert run._guard(["Namuncha", "-", "oʻzingizni", "qiynaysiz?"], ws, {0})[-1] == "qiynaysiz?"
    assert run._guard(["nankor"], W("nankor"))[0] == "Nonkoʻr"
    assert run._guard(["million marta", "tilida"], W("million-martabali", "da"), {0, 1}) == ["Million marta", "tilida"]
    assert run._guard(["sabr"], W("shukr"))[0] == "Shukr"


def test_known_arabic_quote_restored_with_colon_before_it():
    ws = W("Paygʻambarimiz", "aytdilar,", "yo", "Oisha,", "afala", "akuna", "abdan", "shakura.")
    g = run._guard([w["text"] for w in ws], ws)
    assert " ".join(t for t in g[4:] if t != "-") == "أَفَلَا أَكُونُ عَبْدًا شَكُورًا"
    assert g[3] == "Oisha:"
    ws2 = W("Paygʻambarimiz", "sallallohu", "alayhi", "vasallam")
    assert not any(run.is_arabic(t) for t in run._guard([w["text"] for w in ws2], ws2))


def test_arabic_pass_and_cache(tmp_path: Path):
    ws = W("Rasululloh", "aytdilar:", "Man", "la", "yashkurun", "nasa", "la", "yashkurullah.", "Shukr", "qilinglar.")
    answers = iter([json.dumps({"words": [w["text"] for w in ws], "keys": [], "restored": [], "arabic": []}),
                    json.dumps({"spans": [{"start": 2, "end": 7, "arabic": "مَنْ لَا يَشْكُرُ النَّاسَ لَا يَشْكُرُ اللَّهَ"},
                                          {"start": 8, "end": 9, "arabic": "اشْكُرُوا"}]})])
    calls = []
    run._ask_planner = lambda p, **kw: (calls.append(kw), next(answers))[1]
    texts, _ = run.correct_words(ws, tmp_path / "s.json")
    assert all(c.get("strong") for c in calls)
    assert all(run.is_arabic(t) or t == "-" for t in texts[2:8]) and texts[8:] == ["Shukr", "qilinglar."]
    assert run.correct_words(ws, tmp_path / "s.json")[0] == texts


def test_spelling_falls_back_without_crashing(tmp_path: Path):
    ws = W("Banda", "to", "tort")
    run._ask_planner = lambda p, **kw: '{"words":["Banda","toʻrtta","-"],"keys":[],"restored":[1,2],"arabic":[]}'
    assert run.correct_words(ws, tmp_path / "a.json")[0][:2] == ["Banda", "toʻrtta"]

    def boom(p, **kw):
        raise RuntimeError("all providers down")

    run._ask_planner = boom
    assert run.correct_words(ws, tmp_path / "b.json") is None
