"""Veo 3.1 Lite: scene choice, cache, safe fallback (pipeline/veo.py) and the Mac's account rotation (mac/veo_worker.py)."""
import pytest
import json
import subprocess
from pathlib import Path

import run
import veo
import veo_worker



@pytest.fixture(autouse=True)
def _v8_template_mode(monkeypatch):
    """These tests cover the v8 one-template scenes (the fallback path); the v8.1 film is in test_film.py."""
    monkeypatch.setattr(run, "FILM_MODE", False)


def S(*templates, peak=None):
    return [{"start_i": 10 * k, "end_i": 10 * k + 9, "template": t, "peak": k == peak, "scene_tag": f"tag-{k}",
             "motion_prompt": "gentle rain falling" if k == 0 else ""} for k, t in enumerate(templates)]


def test_defaults_are_veo_31_lite_three_clips():
    assert veo.use_veo({}) is False and veo.use_veo({"use_veo": True}) and veo.VIDEO_GEN_MODEL == "veo-3.1-lite" and veo.VEO_CLIPS_PER_REEL == 3
    assert veo.GFLOW_MODEL[veo.VIDEO_GEN_MODEL] == "veo-lite" and veo_worker.VIDEO_MODEL == "veo-lite"


def test_hook_action_and_last_scene_only_never_the_room():
    sc = S("parallax_contemplation", "room_time_lapse", "journey_walk", "dua_light", "room_time_lapse",
           "parallax_contemplation")
    assert veo.pick_scenes(sc) == [0, 2, 5]
    assert veo.pick_scenes(sc, n=1) == [0]
    sc2 = S("room_time_lapse", "dua_light", "parallax_contemplation", "pillars_drop", peak=3)
    assert veo.pick_scenes(sc2) == [1, 2, 3]  # first animatable scene, a middle one, the last - never the room
    assert veo.motion_prompt(sc[0]).startswith("gentle rain falling") and "flat 2D vector" in veo.motion_prompt(sc[0])
    assert "locked static camera" in veo.motion_prompt(sc[1])  # default motion


def _clip(tmp: Path):
    pub = tmp / "public"
    (pub / "clips" / "x_1").mkdir(parents=True)
    scenes = S("parallax_contemplation", "dua_light", "journey_walk", "parallax_contemplation")
    assets = {}
    for sc in scenes:
        f = pub / "clips" / "x_1" / f"b{sc['start_i']:03d}.jpg"
        f.write_bytes(b"jpg")
        assets[sc["start_i"]] = f"clips/x_1/{f.name}"
    return {"scenes": scenes}, assets, pub


def test_mac_offline_falls_back_to_stills(tmp_path, monkeypatch):
    import flow_queue

    clip, assets, pub = _clip(tmp_path)
    monkeypatch.setattr(veo, "cache_get", lambda tag, work, frame: None)
    monkeypatch.setattr(flow_queue, "order_video", lambda *a, **k: False)
    assert veo.animate(clip, "x_1", assets, pub, tmp_path / "work") == {}
    monkeypatch.setattr(flow_queue, "order_video", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("Flow down")))
    assert veo.animate(clip, "x_1", assets, pub, tmp_path / "work") == {}  # no exception ever


def test_cache_hit_spends_no_credits_and_new_clips_are_cached(tmp_path, monkeypatch):
    monkeypatch.setenv("USE_VEO", "true")  # off by default since Vector 2.5D
    import flow_queue

    clip, assets, pub = _clip(tmp_path)
    cached = tmp_path / "c.mp4"
    cached.write_bytes(b"mp4")
    monkeypatch.setattr(veo, "cache_get", lambda tag, work, frame: cached if tag == "tag-0" else None)
    orders, stored = [], []
    made = tmp_path / "made.mp4"
    made.write_bytes(b"new")

    def order(clip_id, items, model, alive_min=25):
        orders.append([(it["i"], it["tag"]) for it in items])
        assert model == "veo-lite"
        return True

    monkeypatch.setattr(flow_queue, "order_video", order)
    monkeypatch.setattr(flow_queue, "wait_video", lambda cid, m: {"items": {"30": {"ok": True, "credits_used": 10},
                                                                           "20": {"ok": False, "error": "acc1: no credits"}}})
    monkeypatch.setattr(flow_queue, "video_results", lambda cid: {30: made})
    monkeypatch.setattr(veo, "cache_put", lambda tag, p, work, frame: stored.append(tag))
    out = veo.animate(clip, "x_1", assets, pub, tmp_path / "work")
    assert orders == [[(20, "tag-2"), (30, "tag-3")]]  # the cached hook is not ordered again
    assert out == {0: "clips/x_1/v000.mp4", 3: "clips/x_1/v030.mp4"}  # scene 2 keeps its still
    assert stored == ["tag-3"]


def _fake_run(codes, calls):
    def run(cmd, capture_output=True, text=True, timeout=None, env=None, check=False):
        calls.append(cmd)
        if cmd[1] == "credits":
            return subprocess.CompletedProcess(cmd, 0, json.dumps({"credits": 1000 - 10 * len([c for c in calls if c[1] == 'video'])}), "")
        if cmd[0] == "ffmpeg":
            Path(cmd[-1]).write_bytes(Path(cmd[cmd.index("-i") + 1]).read_bytes())
            assert "-an" in cmd  # the clip's own sound is removed
            return subprocess.CompletedProcess(cmd, 0, "", "")
        code = codes.pop(0)
        if code == 0:
            Path(cmd[cmd.index("--out-file") + 1]).write_bytes(b"x" * 20_000)
        return subprocess.CompletedProcess(cmd, code, "", "")
    return run


def test_mac_rotates_accounts_on_no_credits_and_strips_audio(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr(veo_worker.subprocess, "run", _fake_run([37, 4, 0], calls))
    monkeypatch.setattr(veo_worker, "_gflow", lambda: "gflow")
    img = tmp_path / "f.jpg"
    img.write_bytes(b"jpg")
    rep = veo_worker.make_clip(img, "rain", tmp_path / "v0001.mp4", ["acc1", "acc2", "acc3"], log=lambda m: None)
    assert rep["ok"] and rep["profile"] == "acc3" and [t["exit"] for t in rep["tries"]] == [37, 4, 0]
    assert rep["credits_used"] == 10 and (tmp_path / "v0001.mp4").exists()
    vid = [c for c in calls if c[1] == "video"][0]
    assert vid[vid.index("--model") + 1] == "veo-lite" and vid[vid.index("--aspect") + 1] == "9:16"


def test_mac_stops_on_a_refused_prompt_and_reports(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr(veo_worker.subprocess, "run", _fake_run([5], calls))
    monkeypatch.setattr(veo_worker, "_gflow", lambda: "gflow")
    img = tmp_path / "f.jpg"
    img.write_bytes(b"jpg")
    rep = veo_worker.make_clip(img, "rain", tmp_path / "v.mp4", ["acc1", "acc2"], log=lambda m: None)
    assert not rep["ok"] and len(rep["tries"]) == 1 and "content policy" in rep["error"]


def test_props_carry_the_clip_and_rain_fx(tmp_path, monkeypatch):
    import run

    clip = run._scenes_to_beats({"clips": [{"start_i": 0, "end_i": 8, "scenes": [
        {"start_i": 0, "end_i": 2, "template": "journey_walk", "scene_tag": "rainy-night-road"},
        {"start_i": 3, "end_i": 5, "template": "dua_light", "scene_tag": "mosque-night", "motion_prompt": "soft rain"},
        {"start_i": 6, "end_i": 8, "template": "parallax_contemplation", "scene_tag": "dawn-valley"}]}]},
        [{"i": i, "start": i * 3.0, "end": i * 3.0 + 2.8, "text": "a."} for i in range(20)])["clips"][0]
    assert clip["scenes"][0]["scene_tag"] == "rainy-night-road" and clip["scenes"][1]["motion_prompt"] == "soft rain"
    clip["_videos"] = {0: "clips/x_1/v000.mp4"}
    plan_by_i = {b["i"]: b for b in clip["beats"]}
    out_beats = [{"_i": i, "startMs": i * 3000, "endMs": (i + 1) * 3000, "src": "placeholder.jpg",
                  "words": [{"text": "a.", "startMs": i * 3000, "endMs": i * 3000 + 500, "highlight": False}]}
                 for i in range(9)]
    monkeypatch.setattr(run, "OUT", tmp_path)
    monkeypatch.setattr(run, "end_on_silence", lambda mp3, end, total: end + 0.12)
    props = json.loads(run._hybrid_props({"url": "u"}, clip, "x_1", out_beats, plan_by_i, 27.0, 0.0, 0, 27,
                                         True, {0: "clips/x_1/b000.jpg", 3: "clips/x_1/b003.jpg",
                                                6: "clips/x_1/b006.jpg"}).read_text())
    sc = props["scenes"]
    assert sc[0]["videoSrc"] == "clips/x_1/v000.mp4" and "fx" not in sc[0]
    assert sc[1].get("fx") == "rain" and "videoSrc" not in sc[1] and "fx" not in sc[2]
    assert all("scene_idx" not in s for s in sc)
