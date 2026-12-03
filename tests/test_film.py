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


def test_three_acts_valid_shots_and_three_veo_clips(monkeypatch):
    monkeypatch.setenv("USE_VEO", "true")  # the optional Veo mode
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
    assert all(style_dna.NO_PEOPLE in b["prompt"] and "THE TRAVELER" not in b["prompt"] for b in pics)
    assert "ACT 1 MOOD" in pics[0]["prompt"] and pics[0]["hook_frame"] and "#0D2B2E" in pics[0]["prompt"]
    m = style_dna.build_motion_prompt("he walks to the light", 1)
    assert m.endswith(style_dna.VEO_STYLE_LOCK) and "rippling water" not in m
    assert "sunrise glow" in style_dna.build_motion_prompt("", 3)
    assert "Zero 3D camera rotation" in style_dna.VEO_STYLE_LOCK and "never turns his head" in style_dna.VEO_STYLE_LOCK
    assert run.beat_prompt({}, pics[0]).startswith(pics[0]["prompt"])


def test_there_is_no_side_view_and_old_plans_are_mapped():
    sd = style_dna
    assert "side_profile_rim" not in sd.SHOT_TYPES + list(sd.SHOT_DNA)
    old = {"scenes": [{"act": 1, "shots": [{"pic": 10000, "shot_type": "side_profile_rim", "frame_prompt": "road"}]}]}
    (b,) = run.shot_beats(old)
    assert b["shot"] == "wide_establishing" and sd.NO_PEOPLE in b["prompt"]


def test_veo_cache_follows_the_start_frame_not_the_tag(tmp_path, monkeypatch):
    monkeypatch.setattr(veo, "_gh", lambda *a: type("R", (), {"returncode": 1, "stdout": "", "stderr": ""})())
    a, b, clip = tmp_path / "a.jpg", tmp_path / "b.jpg", tmp_path / "c.mp4"
    a.write_bytes(b"man one")
    b.write_bytes(b"man two")
    clip.write_bytes(b"clip")
    veo.cache_put("dawn-hill", clip, tmp_path / "w", a)
    assert veo.cache_get("dawn-hill", tmp_path / "w", a).read_bytes() == b"clip"
    assert veo.cache_get("dawn-hill", tmp_path / "w", b) is None


def test_vector_25d_one_stage_and_one_empty_macro_per_act():
    """Default (no Veo): every act = an empty stage the one traveler layer stands on + an empty B-roll macro."""
    plan = plan_answer()
    plan["clips"][0]["acts"][2]["shots"] = [{"shot_type": "over_shoulder_horizon", "kind": "veo",
                                             "frame_prompt": "a man walking on a hill, dawn light over the valley"}]
    c = run._scenes_to_beats(plan, BEATS)["clips"][0]
    for act in c["scenes"]:
        stage, broll = act["shots"]
        assert stage["traveler"] and not broll["traveler"] and broll["shot_type"] == "macro_detail"
        assert stage["shot_type"] == run.STAGE_SHOT[act["act"]] and stage["kind"] == broll["kind"] == "still"
        assert not style_dna.PEOPLE.search(stage["frame_prompt"] + " " + broll["frame_prompt"])
    pics = run.shot_beats(c)
    assert len(pics) == 6 and [style_dna.GROUND_DNA in b["prompt"] for b in pics] == [True, False] * 3
    assert (run.ROOT / "assets" / "traveler_silhouette.png").is_file()
    assert (run.ROOT / "video" / "public" / "bashar" / "traveler_silhouette.png").is_file()


def test_the_traveler_stands_on_the_stage_cuts_only(tmp_path):
    c = run._scenes_to_beats(plan_answer(), BEATS)["clips"][0]
    pictures = {sh["id"]: f"b{sh['pic']}.jpg" for a in c["scenes"] for sh in a["shots"]}
    cuts = hs.build_film(c["scenes"], [(0, 14000), (14000, 28000), (28000, 40000)], {}, pictures, tmp_path)
    stage = {pictures[a["shots"][0]["id"]] for a in c["scenes"]}
    assert all(bool(x.get("traveler")) == (x["bg"] in stage) for x in cuts) and any(x.get("traveler") for x in cuts)
    assert {(x["act"], x["fx"]) for x in cuts} == {(1, "rain"), (2, "mist"), (3, "glow")}
    assert not any(x.get("videoSrc") for x in cuts)


def test_the_flat_style_has_no_people_and_keeps_the_caption_zone():
    sd = style_dna
    assert sd.STYLE_V == 11 and "flat" in sd.STYLE_DNA and "gouache" not in sd.STYLE_DNA + sd.VEO_STYLE_LOCK
    assert "#E6B469" in sd.ACTS[3]["palette"] and "#E6B469" not in sd.ACTS[1]["palette"]
    for shot in sd.SHOT_TYPES:
        p = sd.build_shot_prompt("a hill, a traveler stands there, golden dust motes, boots in a puddle", shot, 3)
        assert "#040C0E" in p and "SCENE: a hill." in p and not sd.AIR_DOTS.search(p.split("SCENE:")[1].split(".")[0])
    assert "gouache" not in run.QA_PROMPT and "silhouette is intended" not in run.QA_PROMPT
    assert "TRAVELER_MARK" not in (run.ROOT / "mac" / "flow_agent.py").read_text()


def test_veo_motion_never_invents_grass_sparks_or_water():
    sd = style_dna
    m = sd.build_motion_prompt("tall grass swaying, golden dust motes rising, a gentle push-in", 3, "over_shoulder_horizon",
                               "a distant hill at dawn")
    head = m[: m.index(sd.VEO_STYLE_LOCK)]
    assert head.startswith("distant mist") and not sd.VEO_BANNED.search(head) and "water" not in head and "push" not in head
    for act in (1, 2, 3):
        assert "water" not in sd.build_motion_prompt("push-in", act, None, "a dry stone road at night")
        assert "rippling water" in sd.build_motion_prompt("push-in", act, None, "boots stepping into a puddle")
        assert not sd.VEO_BANNED.search(sd.ACTS[act]["physics"])
    assert sd.VEO_STYLE_LOCK.endswith("Strictly no new objects appearing.") and not sd.VEO_BANNED.search(sd.VEO_STYLE_LOCK)
    for act in (1, 2, 3):  # the camera is locked, mist stays behind the silhouette
        m = sd.build_motion_prompt("slow zoom, camera pan, mist covering him, gentle push-in", act)
        assert m.split(". ")[0].startswith("distant mist drifting far behind") and "push" not in m and "zoom" not in m
        assert "Locked static camera" in m and "exactly the same size and position" in m
    for shot in sd.SHOT_TYPES:  # nothing in the air for Veo to multiply
        assert not sd.AIR_DOTS.search(sd.build_shot_prompt("a hill, golden dust motes in the air, starry sky", shot, 3))
    assert "mid-calf" in sd.build_shot_prompt("boots in a puddle", sd.STEP_SHOT, 2)
    for act in (1, 2):  # night acts: nothing in the prompt may pull a dawn into the frame
        night = sd.build_motion_prompt("", act, "wide_establishing", "a dark stone road at night")
        assert not any(w in night for w in ("sunrise", "dawn", "valley")) and "existing lighting breathes softly" in night
    assert "warm sunrise glow" in sd.build_motion_prompt("", 3)
    step = sd.build_motion_prompt("one slow step", 2, sd.STEP_SHOT, "a puddle")
    assert step.endswith(sd.STEP_LOCK) and "Only one slow footstep" in step and "same size and position" not in step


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
    for before, c in zip(cuts, cuts[1:]):  # a fade only where a new act begins, never between two traveler cuts
        both = before.get("traveler") and c.get("traveler")
        assert c["transition"] == ("fade" if c["act"] != before["act"] and not both else "cut")
    v = [c for c in cuts if c.get("videoSrc") == "clips/x/v0.mp4"]
    assert len(v) >= 2 and v[0]["zoom"] == 1.0 and v[1]["zoom"] == 1.12 and v[1]["videoTrim"] > v[0]["videoTrim"]
    assert all(c["videoTrim"] + (c["endMs"] - c["startMs"]) / 1000 <= 8.0 for c in cuts if c.get("videoSrc"))
    assert {(c["act"], c["fx"]) for c in cuts} == {(1, "rain"), (2, "mist"), (3, "glow")}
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
    monkeypatch.setenv("USE_VEO", "true")  # off by default since Vector 2.5D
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
    monkeypatch.setattr(veo, "cache_get", lambda tag, work, frame: hit if tag == hook["scene_tag"] else None)
    orders = []
    monkeypatch.setattr(flow_queue, "order_video", lambda cid, items, model, alive_min=25: orders.append(items) or False)
    out = veo.animate_shots(c, "x_1", assets, pub, tmp_path / "w")
    assert out == {hook["id"]: f"clips/x_1/v{hook['pic']}.mp4"}  # the cached hook; the Mac being offline is no error
    assert len(orders[0]) == 2 and all("never turns his head" in it["prompt"] for it in orders[0])
    assert orders[0][-1]["prompt"].endswith(style_dna.VEO_STYLE_LOCK)


def test_film_props(tmp_path, monkeypatch):
    monkeypatch.setenv("USE_VEO", "true")  # the optional Veo mode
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
