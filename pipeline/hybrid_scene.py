"""Hybrid Bashar 2.5D: everything the Remotion templates need from a background picture, with numpy + Pillow only
(no torch / rembg on CI - the hero cut-outs are ready in video/public/bashar/character/).

- geometry(template, picture): where things go in this particular AI picture
    roots_growth -> groundY (the soil / sky line), pillars_drop -> floorY (the terrace line),
    room_time_lapse -> the green window panes keyed out (a transparent PNG + the window box; the live sky goes
    behind it), every template -> a calm default when nothing is found.
- scenes_from_beats(...): the per-phrase output beats of build_props grouped into the reel's 5-6 scenes.
(No artificial pause in the voice: the captions rest only in the speaker's own 1.2 s+ silences - Subtitles.tsx.)
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image

W, H = 1080, 1920
DEFAULT_GROUND = 0.48  # roots_growth: ground line share of the height
DEFAULT_FLOOR = 0.60  # pillars_drop: terrace line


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
        sc = {"_scene": key, "scene_idx": key, "startMs": b["startMs"], "endMs": b["endMs"], "template": template,
              "bg": src,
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


# ---------------------------------------------------------------- v8.1: the 3-act film timeline
CUT_MIN, CUT_MAX, CUT_AIM = 2.2, 3.8, 2.8  # one cut on screen (s)
VEO_PARTS = 3  # an 8 s Veo clip gives up to 3 cuts: wide, a 1.12x crop / detail, the slow continuation
PART_ZOOM = [1.0, 1.12, 1.04]


def act_spans(acts: list[dict], out_beats: list[dict], total_ms: int) -> list[tuple[int, int]]:
    """[startMs, endMs) of each act on the reel's timeline, from the phrases it covers (in reel order)."""
    starts = []
    for a in acts:
        ms = [b["startMs"] for b in out_beats if a["start_i"] <= b["_i"] <= a["end_i"]]
        starts.append(min(ms) if ms else None)
    known = [s for s in starts if s is not None]
    for k, s in enumerate(starts):  # an act the hook cut away: shares its neighbour's start
        if s is None:
            starts[k] = next((x for x in starts[k + 1:] if x is not None), total_ms)
    starts[0] = 0
    spans = []
    for k, s in enumerate(starts):
        e = starts[k + 1] if k + 1 < len(starts) else total_ms
        spans.append((s, max(s, e)))
    return spans if known else [(0, total_ms)]


def _units(shots: list[dict], videos: dict, pictures: dict) -> list[dict]:
    out = []
    for sh in shots:
        sid = sh["id"]
        if sid in videos:
            out += [{"shot": sh, "part": p, "video": videos[sid]} for p in range(VEO_PARTS)]
        elif sid in pictures:
            out.append({"shot": sh, "part": 0})
    return out


def _fit(units: list[dict], n: int) -> list[dict]:
    """Exactly n cuts: drop 3rd, then 2nd Veo parts, then stills from the end; or add Veo parts / still re-takes."""
    units = list(units)
    for drop_part in (2, 1):
        while len(units) > n and any(u["part"] == drop_part and "video" in u for u in units):
            k = max(i for i, u in enumerate(units) if u["part"] == drop_part and "video" in u)
            units.pop(k)
    while len(units) > n and len(units) > 1:
        k = max((i for i, u in enumerate(units) if "video" not in u), default=len(units) - 1)
        units.pop(k)
    k = 0
    while units and len(units) < n:  # a shot shown again (another camera move) - never next to itself
        base = units[k % len(units)]
        sid = base["shot"]["id"]
        spots = [i for i in range(len(units), 0, -1)
                 if units[i - 1]["shot"]["id"] != sid and (i == len(units) or units[i]["shot"]["id"] != sid)]
        units.insert(spots[0] if spots else len(units), {**base, "part": base["part"] + 1, "retake": True})
        k += 1
    return units


ACT_FX = {1: "rain", 2: "mist", 3: "glow"}


def light_point(picture: Path) -> list[int] | None:
    """The warmest bright spot above the ground (lantern, break in the clouds, sunrise) in 1080x1920 pixels: the
    flicker / sunrise breathing is centred there."""
    if not picture.is_file():
        return None
    a = np.asarray(Image.open(picture).convert("RGB").resize((108, 192)), dtype=np.float32)[8:134]
    score = a[..., 0] + a[..., 1] - 1.4 * a[..., 2]
    ys, xs = np.nonzero(score >= np.percentile(score, 99))
    return [int(round(xs.mean() * 10)), int(round((ys.mean() + 8) * 10))]


def build_film(acts: list[dict], spans: list[tuple[int, int]], videos: dict, pictures: dict,
               public: Path | None = None) -> list[dict]:
    """The reel's cuts. Every act is filled with cuts of 2.2-3.8 s (aim 2.8 s): each Veo clip is split into up to 3
    cuts (wide, 1.12x crop, slow continuation - other moments of the clip), each still shot gives one cut (a re-take
    with another camera move when the act needs more). Hard cuts inside an act; a 0.35 s crossfade only where a new
    act begins. Act 1 gets rain, act 2 low mist, act 3 a breathing sunrise glow; the traveler layer stands on the
    stage shot of each act."""
    cuts: list[dict] = []
    seed = 0
    for a, (s, e) in zip(acts, spans):
        dur = (e - s) / 1000
        if dur <= 0:
            continue
        units = _units(a.get("shots", []), videos, pictures)
        if not units:
            continue
        n = max(1, min(round(dur / CUT_AIM), int(dur // CUT_MIN) or 1))
        while dur / n > CUT_MAX:
            n += 1
        units = _fit(units, n)
        n = len(units)
        lens = [dur / n + (0.25 if (k + a["act"]) % 2 else -0.25) * (n > 1) for k in range(n)]
        lens[-1] += dur - sum(lens)
        t = s
        for k, (u, ln) in enumerate(zip(units, lens)):
            sh = u["shot"]
            end = e if k == n - 1 else round(t + ln * 1000)
            cut = {"startMs": round(t), "endMs": end, "act": a["act"], "shotType": sh.get("shot_type", "wide_establishing"),
                   "bg": pictures.get(sh["id"], ""), "fx": ACT_FX.get(a["act"], "mist"),
                   "transition": "fade" if k == 0 and cuts else "cut", "seed": seed,
                   "zoom": PART_ZOOM[u["part"] % 3] if "video" in u else 1.0, "take": u["part"]}
            if sh.get("traveler"):
                cut["traveler"] = True
                if cuts and cuts[-1].get("traveler"):  # crossfading two stages would show him twice (ghost)
                    cut["transition"] = "cut"
            if public and cut["bg"] and (at := light_point(public / cut["bg"])):
                cut["light"] = at
            if "video" in u:
                cut["videoSrc"] = u["video"]
                cut["videoTrim"] = round(min(u["part"] * 2.6, max(0.0, 7.9 - ln - 0.05)), 2)
            cuts.append(cut)
            seed += 1
            t = end
    return cuts
