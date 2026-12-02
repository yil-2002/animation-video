"""Geometry from AI pictures (numpy + Pillow only), scene grouping and the visual breath."""
from pathlib import Path

import numpy as np
from PIL import Image

import hybrid_scene as hs


def _two_tone(path: Path, line: int) -> Path:
    a = np.zeros((1920, 1080, 3), np.uint8)
    a[:line] = (200, 170, 110)  # sky / field
    a[line:] = (40, 28, 20)  # soil
    Image.fromarray(a).save(path)
    return path


def test_ground_line_found_and_default(tmp_path: Path):
    assert abs(hs.horizon_line(_two_tone(tmp_path / "a.jpg", 900), 0.3, 0.65, 0.48) - 900) <= 12
    flat = tmp_path / "f.jpg"
    Image.new("RGB", (1080, 1920), (90, 90, 90)).save(flat)
    assert hs.horizon_line(flat, 0.3, 0.65, 0.48) == round(0.48 * 1920)


def test_green_window_keyed(tmp_path: Path):
    a = np.full((1920, 1080, 3), (20, 50, 45), np.uint8)
    a[400:1000, 300:780] = (0, 255, 0)
    p = tmp_path / "room.jpg"
    Image.fromarray(a).save(p, quality=95)
    geo = hs.geometry("room_time_lapse", p, tmp_path)
    x, y, w, h = geo["window"]
    assert abs(x - 300) < 8 and abs(y - 400) < 8 and abs(w - 480) < 12 and abs(h - 600) < 12
    rgba = np.asarray(Image.open(tmp_path / geo["bg"]))
    assert rgba[700, 540, 3] == 0 and rgba[100, 100, 3] == 255
    plain = tmp_path / "plain.jpg"
    Image.new("RGB", (1080, 1920), (20, 50, 45)).save(plain)
    assert hs.geometry("room_time_lapse", plain, tmp_path) == {}


def test_scenes_grouping_and_breath_tiles_the_timeline(tmp_path: Path):
    plan = {i: {"scene": i // 3, "template": ["roots_growth", "dua_light", "journey_walk"][i // 3],
                "pose": ["none", "dua_hands", "side_walking"][i // 3], "lead": i % 3 == 0, "peak": i // 3 == 1,
                "highlight": ["x"]} for i in range(9)}
    out_beats = [{"_i": i, "startMs": i * 3000, "endMs": (i + 1) * 3000, "src": "placeholder.jpg", "words": []}
                 for i in range(9)]
    scenes = hs.scenes_from_beats(out_beats, plan, tmp_path, {"dua_hands": "05.png", "side_walking": "02.png"},
                                  {0: "a.jpg", 1: "b.jpg", 2: "c.jpg"})
    assert [s["template"] for s in scenes] == ["roots_growth", "dua_light", "journey_walk"]
    assert [s["bg"] for s in scenes] == ["a.jpg", "b.jpg", "c.jpg"] and scenes[0]["pose"] is None
    words = [{"text": "so'z", "startMs": 500, "endMs": 900}, {"text": "شَكُورًا", "startMs": 4000, "endMs": 4600},
             {"text": "keyin", "startMs": 5000, "endMs": 5400}]
    br = hs.breath(words, scenes)
    assert br == {"atMs": 4720, "durMs": hs.BREATH_MS}
    props = hs.apply_breath({"words": words, "scenes": scenes, "durationMs": 27000}, br)
    assert props["durationMs"] == 27000 + hs.BREATH_MS and words[2]["startMs"] == 5000 + hs.BREATH_MS
    sc = props["scenes"]
    assert sc[0]["startMs"] == 0 and all(a["endMs"] == b["startMs"] for a, b in zip(sc, sc[1:]))
    # no Arabic: the breath follows the peak scene; never in the last 3 s
    assert hs.breath([{"text": "a", "startMs": 0, "endMs": 1}], scenes)["atMs"] == scenes[1]["endMs"]
