"""Hybrid Bashar 2.5D: everything the Remotion templates need from a background picture, with numpy + Pillow only
(no torch / rembg on CI - the hero cut-outs are ready in video/public/bashar/character/).

- geometry(template, picture): where things go in this particular AI picture
    roots_growth -> groundY (the soil / sky line), pillars_drop -> floorY (the terrace line),
    room_time_lapse -> the green window panes keyed out (a transparent PNG + the window box; the live sky goes
    behind it), every template -> a calm default when nothing is found.
- scenes_from_beats(...): the per-phrase output beats of build_props grouped into the reel's 5-6 scenes.
- breath(...): a 1.5-2 s caption-free pause after a recited Arabic quote (or the strongest metaphor).
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image

W, H = 1080, 1920
DEFAULT_GROUND = 0.48  # roots_growth: ground line share of the height
DEFAULT_FLOOR = 0.60  # pillars_drop: terrace line
BREATH_MS = 1700


def _rows(img: Image.Image) -> np.ndarray:
    g = np.asarray(img.convert("L").resize((W // 4, H // 4)), dtype=np.float32)
    return g.mean(axis=1)  # mean luminance per (quarter-size) row


def horizon_line(picture: Path, lo: float, hi: float, default: float, darker_below: bool = True) -> int:
    """The strongest horizontal edge between lo..hi of the height (a ground or terrace line): the row where the
    mean brightness changes most over a few rows (the part below darker by default). Pixel y in 1080x1920."""
    try:
        rows = _rows(Image.open(picture))
    except Exception:  # noqa: BLE001 - a missing picture: the template's default
        return round(default * H)
    n = len(rows)
    a, z = int(lo * n), int(hi * n)
    k = 4
    best, best_y = 0.0, None
    for y in range(max(a, k), min(z, n - k)):
        d = rows[y - k:y].mean() - rows[y:y + k].mean()
        score = d if darker_below else abs(d)
        if score > best:
            best, best_y = score, y
    if best_y is None or best < 6:  # no clear line: calm default
        return round(default * H)
    return int(best_y * 4)


def key_window(picture: Path, out: Path) -> list[int] | None:
    """Green (#00FF00-ish) window panes -> transparent; despilled frame edges. Returns [x, y, w, h] of the panes
    or None (no green found: the room is used as it is and the sky layer is skipped)."""
    img = Image.open(picture).convert("RGB").resize((W, H))
    rgb = np.asarray(img).astype(np.float32)
    g = rgb[..., 1] - np.maximum(rgb[..., 0], rgb[..., 2])
    mask = (g > 60) & (rgb[..., 1] > 120)
    if mask.mean() < 0.01:
        return None
    alpha = 1 - np.clip((g - 40) / 60, 0, 1)
    rgb[..., 1] = np.minimum(rgb[..., 1], np.maximum(rgb[..., 0], rgb[..., 2]) + 10)
    Image.fromarray(np.dstack([rgb, alpha * 255]).astype(np.uint8), "RGBA").save(out)
    ys, xs = np.where(mask)
    x0, x1 = np.percentile(xs, [0.5, 99.5])
    y0, y1 = np.percentile(ys, [0.5, 99.5])
    return [int(x0), int(y0), int(x1 - x0), int(y1 - y0)]


def geometry(template: str, picture: Path, public: Path) -> dict:
    """Extra props for one scene's template; the picture path is under `public` (video/public)."""
    if template == "roots_growth":
        return {"groundY": horizon_line(picture, 0.30, 0.65, DEFAULT_GROUND)}
    if template == "pillars_drop":
        return {"floorY": horizon_line(picture, 0.45, 0.72, DEFAULT_FLOOR, darker_below=False)}
    if template == "room_time_lapse":
        out = picture.with_suffix(".room.png")
        try:
            box = key_window(picture, out)
        except Exception as e:  # noqa: BLE001
            print("hybrid: window key failed:", e, flush=True)
            box = None
        if box:
            return {"window": box, "bg": str(out.relative_to(public))}
    return {}


def scenes_from_beats(out_beats: list[dict], plan_by_i: dict[int, dict], public: Path,
                      poses: dict[str, str], lead_src: dict | None = None) -> list[dict]:
    """Consecutive output beats of the same planned scene -> one scene (its picture = the scene's lead picture)."""
    scenes: list[dict] = []
    for b in out_beats:
        p = plan_by_i.get(b["_i"], {})
        key = p.get("scene", b["_i"])
        if scenes and scenes[-1]["_scene"] == key:
            scenes[-1]["endMs"] = b["endMs"]
            continue
        template = p.get("template", "parallax_contemplation")
        pose = p.get("pose", "none")
        src = (lead_src or {}).get(key) or b["src"]
        if "placeholder" in src and scenes:  # its picture failed: hold the previous scene's picture
            src = scenes[-1]["bg"]
        sc = {"_scene": key, "startMs": b["startMs"], "endMs": b["endMs"], "template": template, "bg": src,
              "pose": f"bashar/character/{poses[pose]}" if pose in poses else None,
              "sfx": p.get("sfx", "none"), "peak": bool(p.get("peak")),
              "highlight": [h for h in p.get("highlight", []) if isinstance(h, str)][:3]}
        pic = public / src
        if src.endswith(".jpg") and pic.exists():
            sc.update(geometry(template, pic, public))
        scenes.append(sc)
    for k, sc in enumerate(scenes):
        sc["seed"] = k
        sc.pop("_scene")
    return scenes


def breath(words: list[dict], scenes: list[dict], dur_ms: int = BREATH_MS) -> dict | None:
    """Where the reel takes its 1.5-2 s visual breath: right after the first recited Arabic run, else at the end
    of the strongest (peak) scene; never in the last 3 s. None = no breath."""
    import re

    arab = re.compile(r"[؀-ۿݐ-ݿࢠ-ࣿﭐ-﷿ﹰ-﻿]")
    at = None
    for k, w in enumerate(words):
        if arab.search(w["text"]) and (k + 1 == len(words) or not arab.search(words[k + 1]["text"])):
            at = w["endMs"] + 120
            break
    if at is None:
        peak = next((s for s in scenes if s.get("peak")), None)
        if peak is not None and peak is not scenes[-1]:
            at = peak["endMs"]
    total = scenes[-1]["endMs"] if scenes else 0
    if at is None or at > total - 3000:
        return None
    return {"atMs": int(at), "durMs": dur_ms}


def apply_breath(props: dict, br: dict) -> dict:
    """Shift everything after the breath point by its length (the voice pauses, the picture keeps moving)."""
    at, d = br["atMs"], br["durMs"]
    for w in props["words"]:
        if w["startMs"] >= at:
            w["startMs"] += d
            w["endMs"] += d
    for s in props["scenes"]:  # scenes keep tiling the timeline: the one running at the breath holds through it
        if s["startMs"] >= at:
            s["startMs"] += d
            s["endMs"] += d
        elif s["endMs"] >= at:
            s["endMs"] += d
    props["durationMs"] += d
    props["breath"] = br
    return props
