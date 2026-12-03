"""Spelling guard, -mi clitic, Arabic restoring (captions of every reel)."""
import json
from pathlib import Path

import pytest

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


def test_captions_stay_verbatim_no_synonyms():
    """2026-12-03: synonyms that only share a suffix slipped through the guard."""
    for heard, synonym in (("kitobingiz,", "asaringiz,"), ("foydali", "manfaatli"), ("hovlingiz,", "bogʻlaringiz,")):
        for restored in (frozenset(), {0}):
            assert run._guard([synonym], W(heard), restored)[0].lower() == heard, (heard, synonym, restored)
    assert run._guard(["kaldi"], W("kaldi"))[0] == "Holda"  # real mishearing repairs still pass
    assert run._guard(["Qushni"], W("kusli"))[0] == "Qushni" and run._guard(["xohlamaymiz"], W("xolamaymiz"))[0] == "Xohlamaymiz"
    assert "ALMASHTIRMA" in run.FIX_PROMPT.splitlines()[0] and "ALMASHTIRMA" in run.AUDIT_PROMPT.splitlines()[0]


def test_non_words_may_be_restored_real_words_may_not(tmp_path: Path):
    """Whisper's garbled non-words are corrected even when the fix sounds different; a real word still cannot be
    swapped. The judge is asked about Whisper's tokens only."""
    ws = W("Shuncha", "loradi,", "icabati", "cezasi", "xungi", "jazobirib", "hovlingiz.")
    fix = ["Shuncha", "koʻtarilaveradi,", "ijobati", "jazosi", "shunga", "jazo berib", "bogʻingiz."]
    asked = []

    def ask(prompt, **kw):
        asked.append(prompt)
        if "not_words" in prompt:
            return json.dumps({"not_words": ["loradi", "icabati", "cezasi", "xungi", "jazobirib"]})
        return json.dumps({"words": fix, "keys": [], "restored": [], "arabic": []})

    run._ask_planner = ask
    texts, _ = run.correct_words(ws, tmp_path / "g.json")
    assert texts == fix[:-1] + ["hovlingiz."]
    judge = next(p for p in asked if "not_words" in p)
    assert "cezasi" in judge and "jazosi" not in judge and "bogʻingiz" not in judge
    calls = len(asked)
    assert run.correct_words(ws, tmp_path / "g.json")[0] == texts and len(asked) == calls  # the verdict is cached


def test_without_a_verdict_the_strict_guard_stands():
    ws = W("cezasi", "shukr")
    run._ask_planner = lambda p, **kw: (_ for _ in ()).throw(RuntimeError("down"))
    assert run._garbled(["jazosi", "sabr"], ws, set(), set()) == set()
    assert run._guard(["sabr"], W("shukr"), garbled={0}) == ["Shukr"]  # protected key words stay


def test_a_latin_echo_of_the_recited_quote_stays_in_the_arabic_block():
    # the quote was placed one token early: its last word is left behind in Latin letters
    ws = W("va", "kanu", "Yattaqun,", "taqvo", "qilgan.")
    got = run._guard(["وَكَانُوا", "يَتَّقُونَ,", "Yattaqun,", "taqvo", "qilgan."], ws, arabic={0, 1})
    assert got[2] == "-" and got[3].lower() == "taqvo"
    joined = run._join_split([{"text": t, "start": w["start"], "end": w["end"]} for t, w in zip(got, ws)])
    arabic = [w for w in joined if run.is_arabic(w["text"])]
    assert arabic[-1]["end"] == ws[2]["end"]  # the Uzbek block starts only after the recitation


def test_a_word_repeated_after_the_quote_is_real_speech():
    ws = W("va", "yattakun,", "yattakun", "degani")
    got = run._absorb_echo(["وَكَانُوا", "يَتَّقُونَ,", "yattaqun", "degani"], ws)
    assert got[2] == "yattaqun"
    ws = W("iyman,", "iymon", "keltirgan")
    assert run._absorb_echo(["إِيمَان,", "iymon", "keltirgan"], ws)[1] == "iymon"


def test_both_transcribers_get_the_religious_vocabulary():
    for term in ("Alloh", "Paygʻambar", "Sunnat", "Qurʼon", "taqvo", "qalb", "ijobat", "jazo", "oxirat", "musulmon",
                 "oʻlchov", "tushuncha"):
        assert term in run.WHISPER_PROMPT, term
    assert len(run.WHISPER_PROMPT) <= 896  # Groq refuses a longer prompt
    src = Path(run.__file__).read_text()
    assert "prompt=WHISPER_PROMPT" in src and "initial_prompt=WHISPER_PROMPT" in src


# ---- regressions from dry run 47152117461
def timed(*items):
    return [{"text": t, "start": s, "end": e} for t, s, e in items]


def test_the_clip_never_opens_on_the_tail_of_the_previous_sentence():
    ws = timed(("ishni", 9.0, 9.6), ("tugatdi.", 9.6, 9.9), ("Bugun", 9.9, 10.6), ("havo", 10.6, 10.7))
    texts = [w["text"] for w in ws]
    assert run._skip_leftover(texts, ws, 1) == 2
    clean = timed(("tamom.", 5.0, 5.5), ("Qarang.", 7.0, 7.4), ("Bu", 7.5, 7.8), ("gap", 7.8, 8.0))
    assert run._skip_leftover([w["text"] for w in clean], clean, 1) == 1  # a real short sentence after a pause


@pytest.mark.parametrize("bad,good", [("ʻozini", "oʻzini"), ("'ozini", "oʻzini"), ("ʻylab", "oʻylab"),
                                      ("'ylab", "oʻylab"), ("‘Ylab,", "Oʻylab,"), ("ʻururlanmang", "gʻururlanmang"),
                                      ("bo‘lsa", "boʻlsa"), ("g'ayrat", "gʻayrat"), ("maʼruza", "maʼruza"),
                                      ("'sabr'", "'sabr'")])
def test_a_lost_letter_before_the_apostrophe_is_restored(bad, good):
    assert run._fix_token(bad) == good


def test_a_word_cannot_jump_across_the_clip():
    ws = timed(("katta", 2.7, 2.9), ("daraxtlar.", 3.0, 4.2), ("Bahor", 4.4, 4.9), ("kelib", 4.9, 5.2),
               ("gullar", 5.4, 5.9), ("ochildi,", 5.9, 7.2), ("qushlar", 17.0, 17.3), ("uchdi,", 17.3, 19.6),
               ("tamom.", 20.2, 20.5), ("Keyin", 20.5, 20.7), ("biz", 20.8, 21.4), ("qaytdik.", 21.8, 22.6))
    raw = [w["text"] for w in ws]
    raw[1], raw[8] = "bir", "daraxtlar."  # the model moved the word 17 s later and called everything restored
    got = run._guard(raw, ws, restored=set(range(12)))
    assert got[8].lower() == "tamom."
    assert "daraxtlar." not in got[2:]


def test_a_bulk_restored_claim_is_ignored():
    assert run._credible_restored(set(range(56)), 73) == set()
    assert run._credible_restored({3, 4}, 73) == {3, 4}


def test_one_word_returned_twice_on_the_same_audio_is_shown_once():
    beats = [{"words": [{"text": "daraxt", "startMs": 10520, "endMs": 11100}]},
             {"words": [{"text": "daraxt,", "startMs": 10514, "endMs": 11354},
                        {"text": "juda", "startMs": 11400, "endMs": 11600},
                        {"text": "juda", "startMs": 11620, "endMs": 11900}]}]
    assert run._drop_double_tokens(beats) == 1
    words = [w for b in beats for w in b["words"]]
    assert [w["text"] for w in words] == ["daraxt,", "juda", "juda"] and words[0]["endMs"] == 11354
