"""v8 planner: 5-6 metaphor scenes -> per-phrase beats, one picture per scene, empty-scene prompts."""
import pytest
import contextlib
import io
import json
from pathlib import Path

import run
import style_dna

BEATS = [{"i": i, "start": i * 3.0, "end": i * 3.0 + 2.8, "text": "so'z so'z" + ("." if i % 3 == 2 else "")}
         for i in range(60)]



@pytest.fixture(autouse=True)
def _v8_template_mode(monkeypatch):
    """These tests cover the v8 one-template scenes (the fallback path); the v8.1 film is in test_film.py."""
    monkeypatch.setattr(run, "FILM_MODE", False)


def test_style_v8_and_empty_scene_prompts():
    assert style_dna.STYLE_V >= 8 and run.STYLE_V == style_dna.STYLE_V
    p = run.beat_prompt({}, {"prompt": "a calm field at dusk", "template": "roots_growth", "hook_frame": True})
    assert "2D vector" in p and "EMPTY SCENE" in p and "no person" in p and "ground line" in p
    assert "graphic-novel" not in p and "ink linework" not in p
    assert set(run.TEMPLATES) == {"parallax_contemplation", "pillars_drop", "roots_growth", "room_time_lapse",
                                  "journey_walk", "dua_light"}
    for f in style_dna.POSES.values():
        assert (run.ROOT / "video" / "public" / "bashar" / "character" / f).exists()


def test_scenes_to_beats_repairs_weak_plans():
    data = {"clips": [{"start_i": 10, "end_i": 25, "scenes": [
        {"start_i": 12, "end_i": 14, "template": "roots_growth", "character_pose": "desk_writing", "bg_prompt": "soil",
         "highlight_words": ["ildiz"], "peak": True, "sfx": "shimmer"},
        {"start_i": 13, "end_i": 17, "template": "roots_growth", "bg_prompt": "again"},      # overlap + same template
        {"start_i": 18, "end_i": 18, "template": "nonsense", "bg_prompt": "short"},           # 3 s: merged
        {"start_i": 19, "end_i": 22, "template": "room_time_lapse", "character_pose": "side_walking"},
        {"start_i": 24, "end_i": 30, "template": "dua_light", "peak": True},                  # gap + past the end
    ]}]}
    c = run._scenes_to_beats(data, BEATS)["clips"][0]
    sc = c["scenes"]
    assert sc[0]["start_i"] == 10 and sc[-1]["end_i"] == 25
    assert all(a["end_i"] + 1 == b["start_i"] for a, b in zip(sc, sc[1:]))
    assert all(a["template"] != b["template"] for a, b in zip(sc, sc[1:]))
    assert sc[0]["character_pose"] == "none"  # roots_growth never takes the desk pose
    room = next(s for s in sc if s["template"] == "room_time_lapse")
    assert room["character_pose"] == "desk_writing"
    assert sum(s["peak"] for s in sc) == 1
    assert [b["i"] for b in c["beats"]] == list(range(10, 26))
    assert sum(b["lead"] for b in c["beats"]) == len(sc)


def test_plan_end_to_end_with_widening(tmp_path: Path):
    run.CFG.update(min_clip_s=40, max_clip_s=65, clips_per_lecture=1, planner="gemini", max_animated_beats=0)
    run._KEYS.keys[:] = ["k"]; run._KEYS.dead.clear(); run._KEYS.cool.clear()
    scenes = [{"start_i": 21 + k, "end_i": 21 + k, "template": t, "bg_prompt": f"place {k}", "highlight_words": ["so'z"]}
              for k, t in enumerate(["parallax_contemplation", "pillars_drop", "roots_growth", "room_time_lapse",
                                     "journey_walk"])]
    answers = iter([
        '{"candidates":[{"start_i":21,"end_i":25,"topic":9,"pillar":1,"hook":8,"clear":8,"emotion":8,"send":8,"accuse":0}]}',
        json.dumps({"clips": [{"start_i": 21, "end_i": 25, "title": "t", "caption": "c", "scenes": scenes}]}),
    ])
    run._ask_planner = lambda p, **kw: next(answers, "{}")
    d = tmp_path / "vid"
    d.mkdir()
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        p = run.plan(BEATS, d)
    c = p["clips"][0]
    span = BEATS[c["end_i"]]["end"] - BEATS[c["start_i"]]["start"]
    assert 35 <= span <= 50 and p["style_v"] == run.STYLE_V
    assert c["scenes"][0]["start_i"] == c["start_i"] and c["scenes"][-1]["end_i"] == c["end_i"]
    assert [b["i"] for b in c["beats"]] == list(range(c["start_i"], c["end_i"] + 1))
    assert 3 <= len(c["scenes"]) <= 7
    assert "widened" in buf.getvalue() and "pick: chosen" in buf.getvalue()
    # an old v7 cached plan is never reused
    (d / "plan.json").write_text(json.dumps({"style_v": 7, "clips": [{"start_i": 0, "end_i": 1, "beats": []}]}))
    run._ask_planner = lambda p, **kw: json.dumps({"clips": [{"start_i": 21, "end_i": 25, "scenes": scenes}]})
    with contextlib.redirect_stdout(io.StringIO()):
        assert run.plan(BEATS, d)["clips"][0].get("scenes")


def test_qa_rejects_people_and_wrong_look():
    assert {"has_person", "raw_photo", "clipart", "neon"} <= run.LOOK_REJECT <= run.HARD_REJECT
    assert "EMPTY PLACE" in run.QA_PROMPT and "graphic-novel" not in run.QA_PROMPT
    assert "NO person" in run.qa_hint(["has_person"])


def test_flow_agent_notes_are_v8():
    """mac/flow_agent.py runs inside gflow-cli's Python: its notes are checked as source text."""
    src = (run.ROOT / "mac" / "flow_agent.py").read_text()
    notes = src[src.index("MASTER_NOTE = ("):src.index("HOOK_NOTE = (")]
    assert "graphic-novel" not in notes and "streetlight" not in notes
    assert "EMPTY-PLACE RULE: no person" in notes  # Vector 2.5D: the traveler is a Remotion layer, never drawn
    assert "choosing the model RESETS aspect ratio" in src


def test_reflow_after_hook_tightens_the_clip_and_props(tmp_path: Path, monkeypatch):
    clip = run._scenes_to_beats({"clips": [{"start_i": 10, "end_i": 24, "title": "t", "scenes": [
        {"start_i": 10, "end_i": 12, "template": "pillars_drop", "bg_prompt": "a"},
        {"start_i": 13, "end_i": 17, "template": "dua_light", "bg_prompt": "b", "peak": True,
         "highlight_words": ["Duo"]},
        {"start_i": 18, "end_i": 24, "template": "room_time_lapse", "bg_prompt": "c"}]}]}, BEATS)["clips"][0]
    tight = dict(clip, start_i=12, end_i=24, beats=[b for b in clip["beats"] if b["i"] >= 12])
    c = run._scenes_to_beats({"clips": [tight]}, BEATS)["clips"][0]
    assert c["scenes"][0]["start_i"] == 12 and c["beats"][0]["lead"] and c["beats"][0]["hook_frame"]
    assert all(max(1, s["end_i"] - s["start_i"]) * 3 <= 12 or s["end_i"] == s["start_i"] for s in c["scenes"])
    # props: scenes tile the timeline, poses map to the cut-outs, the room keeps its template
    plan_by_i = {b["i"]: b for b in c["beats"]}
    out_beats = [{"_i": b["i"], "startMs": (b["i"] - 12) * 3000, "endMs": (b["i"] - 11) * 3000,
                  "src": "placeholder.jpg", "words": [{"text": "duo," if b["i"] == 14 else "so'z", "startMs": (b["i"] - 12) * 3000 + 100,
                                                       "endMs": (b["i"] - 12) * 3000 + 600, "highlight": True}]}
                 for b in c["beats"]]
    assets = {b["i"]: f"clips/x_1/b{b['i']:03d}.jpg" for b in c["beats"] if b["lead"]}
    monkeypatch.setattr(run, "OUT", tmp_path)
    cuts = []
    monkeypatch.setattr(run, "end_on_silence", lambda mp3, end, total: cuts.append((end, total)) or end + 0.12)
    pth = run._hybrid_props({"url": "u"}, c, "x_1", out_beats, plan_by_i, 39.0, 0.0, 0.0, 39.0, True, assets)
    props = json.loads(pth.read_text())
    sc = props["scenes"]
    assert sc[0]["startMs"] == 0 and sc[-1]["endMs"] == props["durationMs"]
    assert all(a["endMs"] == b["startMs"] for a, b in zip(sc, sc[1:]))
    assert {s["template"] for s in sc} >= {"dua_light", "room_time_lapse"}
    room = next(s for s in sc if s["template"] == "room_time_lapse")
    assert room["pose"] == "bashar/character/03_desk_writing_fg.png" and room["bg"].endswith(".jpg")
    assert props["_meta"]["style_v"] == run.STYLE_V and props["brand"] == "siroat_eshigi" and props["words"]
    assert "endCta" not in props
    assert [w["text"] for w in props["words"] if w["highlight"]] == ["duo,"]  # planner words only
    assert props["durationMs"] >= props["words"][-1]["endMs"] + 1600 and "breath" not in props
    assert "ambient" not in props and cuts == [(props["words"][-1]["endMs"] / 1000, props["durationMs"] / 1000)]


def test_planner_answer_without_scenes_still_makes_a_reel(tmp_path: Path):
    """Groq fallback sometimes answers in the old phrase-by-phrase shape: scenes are made from the phrases."""
    run.CFG.update(min_clip_s=40, max_clip_s=65, clips_per_lecture=1, planner="gemini", max_animated_beats=0)
    run._KEYS.keys[:] = ["k"]; run._KEYS.dead.clear(); run._KEYS.cool.clear()
    answers = iter([
        '{"candidates":[{"start_i":21,"end_i":25,"topic":9,"pillar":1,"hook":8,"clear":8,"emotion":8,"send":8,"accuse":0}]}',
        '{"clips":[{"start_i":21,"end_i":25,"title":"t","caption":"c","beats":[{"i":21,"prompt":"a calm field"}]}]}',
    ])
    run._ask_planner = lambda p, **kw: next(answers, "{}")
    d = tmp_path / "v"
    d.mkdir()
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        c = run.plan(BEATS, d)["clips"][0]
    assert "scenes made from the phrases" in buf.getvalue()
    assert 4 <= len(c["scenes"]) <= 6 and c["scenes"][0]["bg_prompt"] == "a calm field"
    assert all(BEATS[s["end_i"]]["end"] - BEATS[s["start_i"]]["start"] <= 11 for s in c["scenes"])


def test_clip_never_ends_on_a_new_example():
    beats = [{"i": i, "start": i * 3.0, "end": i * 3.0 + 2.8, "text": "gap davomi."} for i in range(30)]
    beats[11]["text"] = "Bilasizmi shuning neʼmatligini?"
    beats[12]["text"] = "Mana hozir har yoqdan keldinglar-a?"
    beats[13]["text"] = "Kim adirdan tushdi, kim boshqa joydan keldi?"
    a, z = run._widen(6, 11, beats)
    assert z == 11 and a < 6  # grows backwards, never into "Mana hozir..."
    assert run._NEW_TOPIC.match("Endi qarang, bir odam") and run._NEW_TOPIC.match("Masalan, uyga")
    assert not run._NEW_TOPIC.match("Shukr qiling.")


def test_pilot_mishearings_fixed():
    def W(*ts):
        return [{"text": t, "start": k * 0.4, "end": k * 0.4 + 0.35} for k, t in enumerate(ts)]

    ws = W("kuyovingiz", "yuz", "foiz", "xotirjam,", "ahli", "ayolini", "adirdan", "koʻchdi,", "bolachaqangiz")
    g = run._guard([w["text"] for w in ws], ws)
    assert g[0] == "Koʻnglingiz" and g[5] == "oilasini" and g[7] == "tushdi," and g[8] == "bola-chaqangiz", g
    assert run.SPELL_V >= 8
    assert "sinonim" in run.FIX_PROMPT and "koʻnglingiz" in run.FIX_PROMPT


def test_key_words_match_the_corrected_captions():
    assert run._is_highlight("ofiyatda", ["afiyatta"]) and run._is_highlight("gʻanimat?", ["qaniymat"])
    assert not run._is_highlight("uyga", ["afiyatta"])


def test_life_scenes_use_universal_templates():
    data = {"clips": [{"start_i": 0, "end_i": 14, "scenes": [
        {"start_i": 0, "end_i": 4, "template": "nonsense"}, {"start_i": 5, "end_i": 9, "template": "nonsense"},
        {"start_i": 10, "end_i": 14}]}]}
    c = run._scenes_to_beats(data, BEATS)["clips"][0]
    assert {s["template"] for s in c["scenes"]} <= set(run.UNIVERSAL)
    assert "STORY ARC" in run.PLAN_PROMPT and "kamida 4 xil" not in run.PLAN_PROMPT
    p = run.beat_prompt({}, {"prompt": "x", "template": "dua_light"})
    assert "upper part of the picture stays calm" in p and "no band" in p


def test_completeness_gate_cuts_a_new_example_at_the_end_and_a_quote_start():
    beats = [{"i": i, "start": i * 3.0, "end": i * 3.0 + 2.8, "text": "gap davomi."} for i in range(30)]
    beats[10]["text"] = "Payg'ambarimiz shunday der edilar:"
    beats[11]["text"] = "Parvardigor, Senga hamdu sano boʻlsin."
    beats[20]["text"] = "Bilasizmi shuning neʼmatligini?"
    beats[21]["text"] = "Mana hozir har yoqdan keldinglar-a?"
    beats[22]["text"] = "Kim adirdan tushdi,"
    a, z = run._complete_span(11, 22, beats)
    assert z == 20, "the clip must end on the finished conclusion, not the new example"
    assert a == 10, "a quoted prayer is not a start: the sentence that introduces it comes in"
    # an unfinished last phrase goes back to the last finished sentence
    beats[19]["text"] = "Uyingiz joyida turibdi."
    beats[20]["text"] = "va yana"
    assert run._complete_span(12, 20, beats)[1] == 19


def test_pick_rejects_incomplete_candidates(tmp_path):
    run._ask_planner = lambda p, **kw: json.dumps({"candidates": [
        {"start_i": 3, "end_i": 17, "topic": 9, "hook": 9, "clear": 9, "emotion": 9, "send": 9,
         "complete_start": 1, "complete_end": 0},
        {"start_i": 30, "end_i": 44, "topic": 6, "hook": 6, "clear": 6, "emotion": 6, "send": 6,
         "complete_start": 1, "complete_end": 1}]})
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        win = run.pick_window(BEATS, tmp_path)
    assert win[0] >= 28 and "completeness gate" in buf.getvalue()
    assert "complete_end" in run.PICK_PROMPT and "Parvardigor" in run.PICK_PROMPT


def test_voice_is_pure_silence_after_the_last_word(tmp_path):
    """A continuous tone stands in for the lecture that goes on after the clip: after last word + 0.12 s
    nothing of it may be audible - the final fade to black runs over silence."""
    import subprocess

    mp3 = tmp_path / "voice.mp3"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "sine=f=220:d=6", "-c:a",
                    "libmp3lame", str(mp3)], check=True)
    cut = run.end_on_silence(mp3, 3.0, 4.6)
    assert abs(cut - 3.12) < 1e-6

    def peak(a, d):
        r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-ss", str(a), "-t", str(d), "-i", str(mp3),
                            "-af", "volumedetect", "-f", "null", "-"], capture_output=True, text=True)
        import re
        return float(re.search(r"max_volume:\s*(-?[\d.]+|-inf)", r.stderr).group(1).replace("-inf", "-200"))

    assert peak(1.0, 1.5) > -25  # the voice is there before the last word
    assert peak(3.2, 1.3) < -60  # and nothing after it
    dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                                str(mp3)], capture_output=True, text=True).stdout)
    assert abs(dur - 4.6) < 0.08


def test_no_background_audio_anywhere():
    assert run.ENABLE_BG_AUDIO is False
    reel = (run.ROOT / "video" / "src" / "hybrid" / "HybridBasharReel.tsx").read_text()
    assert reel.count("<Audio") == 1 and "ambient" not in reel.split("import")[-1].split("export const")[0]
    assert not (run.ROOT / "video" / "public" / "bashar" / "sound").exists()


def test_invented_phrase_numbers_are_a_clean_rejection():
    beats = [{"i": i, "start": i, "end": i + 1, "text": "x."} for i in range(20)]
    with pytest.raises(ValueError, match="outside the transcript"):
        run._scenes_to_beats({"clips": [{"start_i": 619, "end_i": 647, "acts": []}]}, beats)
