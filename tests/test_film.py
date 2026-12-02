"""v8.1 Bashar film: 3 acts, 5 shot types, Veo for hook / act-2 action / last shot, 2.2-3.8 s cuts, act fades."""
import json

import pytest

import hybrid_scene as hs
import run
import style_dna
import veo

BEATS = [{"i": i, "start": i * 3.0, "end": i * 3.0 + 2.8, "text": "so'z so'z" + ("." if i % 3 == 2 else "")}
         for i in range(60)]


@pytest.fixture(autouse=True)
def _film(monkeypatch):
    monkeypatch.setattr(run, "FILM_MODE", True)


def plan_answer():
    return {"clips": [{"start_i": 10, "end_i": 22, "title": "t", "caption": "c", "acts": [
        {"act": 1, "start_i": 10, "end_i": 14, "highlight_words": ["sinov"], "shots": [
            {"shot_type": "macro_detail", "kind": "veo", "frame_prompt": "lantern in rain", "scene_tag": "lantern-rain"},
            {"shot_type": "wide_establishing", "kind": "veo", "frame_prompt": "rainy tunnel", "scene_tag": "rainy-tunnel",
             "motion_prompt": "he walks to the light"}]},
        {"act": 2, "start_i": 15, "end_i": 18, "shots": [
            {"shot_type": "wide_establishing", "kind": "still", "frame_prompt": "wet road"},
            {"shot_type": "low_angle_footsteps", "kind": "veo", "frame_prompt": "puddle step", "scene_tag": "puddle"},
            {"shot_type": "low_angle_footsteps", "kind": "veo", "frame_prompt": "again"}]},
        {"act": 3, "start_i": 19, "end_i": 22, "shots": [
            {"shot_type": "macro_detail", "kind": "still", "frame_prompt": "dew"},
            {"shot_type": "over_shoulder_horizon", "kind": "veo", "frame_prompt": "dawn hill", "scene_tag": "dawn-hill"}]}]}]}


def test_three_acts_valid_shots_and_three_veo_clips():
    c = run._scenes_to_beats(plan_answer(), BEATS)["clips"][0]
    acts = c["scenes"]
    assert [a["act"] for a in acts] == [1, 2, 3]
    assert acts[0]["start_i"] == 10 and acts[-1]["end_i"] == 22
    assert all(x["end_i"] + 1 == y["start_i"] for x, y in zip(acts, acts[1:]))
    shots = [sh for a in acts for sh in a["shots"]]
    types = [sh["shot_type"] for sh in shots]
    assert all(t in style_dna.SHOT_TYPES for t in types)
    assert all(x != y for x, y in zip(types, types[1:]))  # never the same camera twice in a row
    veos = [sh for sh in shots if sh["kind"] == "veo"]
    assert len(veos) == veo.VEO_CLIPS_PER_REEL == 3
    assert all(sh["shot_type"] != "macro_detail" for sh in veos)  # Veo moves the traveler, not a macro detail
    assert veos[0] is shots[0]  # the hook clip opens the reel (and is the cover)
    assert veos[-1] is [sh for sh in shots if sh["shot_type"] in style_dna.HERO_SHOTS][-1]  # the last shot
    assert [sh["id"] for sh in shots] == list(range(len(shots))) and shots[0]["pic"] == 10000
    assert [b["i"] for b in c["beats"]] == list(range(10, 23))


def test_a_planner_without_acts_still_gets_the_journey():
    c = run._scenes_to_beats({"clips": [{"start_i": 0, "end_i": 14}]}, BEATS)["clips"][0]
    assert [a["act"] for a in c["scenes"]] == [1, 2, 3]
    assert all(len(a["shots"]) >= 2 for a in c["scenes"])
    assert "rainy" in c["scenes"][0]["shots"][0]["scene_tag"]


def test_shot_prompts_and_the_veo_style_lock():
    c = run._scenes_to_beats(plan_answer(), BEATS)["clips"][0]
    pics = run.shot_beats(c)
    hero = [b for b in pics if b["hero"]]
    macro = [b for b in pics if not b["hero"]]
    assert hero and macro
    assert all("THE TRAVELER" in b["prompt"] and "#0D2B2A" in b["prompt"] for b in hero)
    assert all("No people in this picture" in b["prompt"] for b in macro)
    assert "ACT 1 MOOD" in pics[0]["prompt"] and pics[0]["hook_frame"]
    m = style_dna.build_motion_prompt("he walks to the light", 1)
    assert m.endswith(style_dna.VEO_STYLE_LOCK) and "puddle ripples" in m
    assert "swaying in the wind" in style_dna.build_motion_prompt("", 3)
    assert "NO 3D CGI" in style_dna.VEO_STYLE_LOCK and "NO camera shake" in style_dna.VEO_STYLE_LOCK
    assert run.beat_prompt({}, pics[0]).startswith(pics[0]["prompt"])


def _film_timeline(videos):
    c = run._scenes_to_beats(plan_answer(), BEATS)["clips"][0]
    acts = c["scenes"]
    pictures = {sh["id"]: f"clips/x/b{sh['pic']}.jpg" for a in acts for sh in a["shots"]}
    spans = [(0, 14000), (14000, 27000), (27000, 40000)]
    return acts, hs.build_film(acts, spans, videos, pictures)


def test_cuts_are_22_to_38s_hard_cut_inside_an_act_fade_between_acts():
    acts, cuts = _film_timeline({0: "clips/x/v0.mp4", 4: "clips/x/v4.mp4", 6: "clips/x/v6.mp4"})
    assert cuts[0]["startMs"] == 0 and cuts[-1]["endMs"] == 40000
    assert all(a["endMs"] == b["startMs"] for a, b in zip(cuts, cuts[1:]))
    assert all(2.2 <= (c["endMs"] - c["startMs"]) / 1000 <= 3.8 for c in cuts)
    assert 10 <= len(cuts) <= 16  # ~40 s reel: 10-14 quick beats
    assert [c["transition"] for c in cuts].count("fade") == 2  # only where act 2 and act 3 begin
    assert all(c["transition"] == "fade" for c in cuts if c["act"] > 1 and c is next(x for x in cuts if x["act"] == c["act"]))
    v = [c for c in cuts if c.get("videoSrc") == "clips/x/v0.mp4"]
    assert len(v) >= 2 and v[0]["zoom"] == 1.0 and v[1]["zoom"] == 1.12 and v[1]["videoTrim"] > v[0]["videoTrim"]
    assert all(c["videoTrim"] + (c["endMs"] - c["startMs"]) / 1000 <= 8.0 for c in cuts if c.get("videoSrc"))
    assert {c["fx"] for c in cuts if c["act"] == 1} == {"rain"} and {c["fx"] for c in cuts if c["act"] > 1} == {"dust"}
    stills = [(c["bg"], c.get("videoSrc")) for c in cuts]
    assert all(not (x == y and x[1] is None) for x, y in zip(stills, stills[1:]))  # a still never twice in a row


def test_without_veo_every_act_still_fills_with_stills():
    _, cuts = _film_timeline({})
    assert not any(c.get("videoSrc") for c in cuts) and all(c["bg"] for c in cuts)
    assert all(2.2 <= (c["endMs"] - c["startMs"]) / 1000 <= 3.8 for c in cuts)


def test_act_spans_follow_the_phrases():
    acts = [{"start_i": 0, "end_i": 3}, {"start_i": 4, "end_i": 6}, {"start_i": 7, "end_i": 9}]
    out_beats = [{"_i": i, "startMs": i * 1000} for i in range(10)]
    assert hs.act_spans(acts, out_beats, 10500) == [(0, 4000), (4000, 7000), (7000, 10500)]


def test_veo_shots_fall_back_and_use_the_cache(tmp_path, monkeypatch):
    import flow_queue

    c = run._scenes_to_beats(plan_answer(), BEATS)["clips"][0]
    pub = tmp_path / "public"
    (pub / "clips" / "x_1").mkdir(parents=True)
    assets = {}
    for b in run.shot_beats(c):
        f = pub / "clips" / "x_1" / f"b{b['i']}.jpg"
        f.write_bytes(b"jpg")
        assets[b["i"]] = f"clips/x_1/{f.name}"
    hook = next(sh for a in c["scenes"] for sh in a["shots"] if sh["kind"] == "veo")
    hit = tmp_path / "hit.mp4"
    hit.write_bytes(b"mp4")
    monkeypatch.setattr(veo, "cache_get", lambda tag, work, seed: hit if tag == hook["scene_tag"] else None)
    orders = []
    monkeypatch.setattr(flow_queue, "order_video", lambda cid, items, model, alive_min=25: orders.append(items) or False)
    out = veo.animate_shots(c, "x_1", assets, pub, tmp_path / "w")
    assert out == {hook["id"]: f"clips/x_1/v{hook['pic']}.mp4"}  # the cached hook; the Mac being offline is no error
    assert len(orders[0]) == 2 and all(style_dna.VEO_STYLE_LOCK in it["prompt"] for it in orders[0])


def test_film_props(tmp_path, monkeypatch):
    c = run._scenes_to_beats(plan_answer(), BEATS)["clips"][0]
    plan_by_i = {b["i"]: b for b in c["beats"]}
    out_beats = [{"_i": i, "startMs": (i - 10) * 3000, "endMs": (i - 9) * 3000, "src": "placeholder.jpg",
                  "words": [{"text": "so'z", "startMs": (i - 10) * 3000 + 100, "endMs": (i - 10) * 3000 + 600,
                             "highlight": False}]} for i in range(10, 23)]
    assets = {b["i"]: f"clips/x_1/b{b['i']}.jpg" for b in run.shot_beats(c)}
    hook = next(sh for a in c["scenes"] for sh in a["shots"] if sh["kind"] == "veo")
    c["_videos"] = {hook["id"]: "clips/x_1/v.mp4"}
    monkeypatch.setattr(run, "OUT", tmp_path)
    monkeypatch.setattr(run, "end_on_silence", lambda mp3, end, total: end + 0.12)
    props = json.loads(run._hybrid_props({"url": "u"}, c, "x_1", out_beats, plan_by_i, 39.0, 0.0, 0, 39, True,
                                         assets).read_text())
    cuts = props["scenes"]
    assert all(x.get("act") in (1, 2, 3) for x in cuts) and cuts[0]["videoSrc"] == "clips/x_1/v.mp4"
    assert cuts[0]["startMs"] == 0 and cuts[-1]["endMs"] == props["durationMs"]
    assert "template" not in cuts[0]
