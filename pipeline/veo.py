"""Veo clips for the Hybrid Bashar reel: Google Flow image-to-video, Veo 3.1 Lite by default (the cheapest Veo).

Credit-saving rule: only VEO_CLIPS_PER_REEL scenes move with Veo - the hook (scene 1), one key action scene in the
middle and the last scene; the other scenes stay Nano Banana Pro pictures animated by Remotion (2.5D parallax,
weather FX). Each clip is made on the Mac (mac/veo_worker.py, accounts acc1 -> acc2 -> acc3) from the scene's own
start frame, its sound stripped.

veo_cache: every clip is stored under its scene_tag (the planner's short visual tag, e.g. "rainy-night-road") in
the GitHub release `veo-cache` (and in work/_veo_cache, which the Actions cache keeps). A later reel whose scene
has the same tag takes the cached clip - no Flow credits - and Remotion shows it with its own cut / crop.

Safe fallback: Mac offline, every account out of credits, Flow down, a refused prompt - the scene simply keeps its
still picture (Nano Banana Pro + Remotion 2.5D). Nothing here can stop a reel.

    python pipeline/veo.py --smoke      # workflow smoke=veo: one rainy Bashar frame -> Veo 3.1 Lite -> Telegram
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

# 2026-12-03: Vector 2.5D - no Veo by default (0 credits); USE_VEO=true or config "use_veo": true turns it on
def use_veo(cfg: dict) -> bool:
    env = os.environ.get("USE_VEO", "").strip().lower()
    return env == "true" if env else bool(cfg.get("use_veo", False))


VIDEO_GEN_MODEL = "veo-3.1-lite"
VEO_CLIPS_PER_REEL = 3  # 3-4: hook, act-2 action(s), the last shot
GFLOW_MODEL = {"veo-3.1-lite": "veo-lite", "veo-3.1-fast": "veo-fast", "veo-3.1-quality": "veo-quality"}
CACHE_RELEASE = "veo-cache"
WAIT_MIN = 20  # the Mac makes ~1 clip per 1-3 min
DEFAULT_MOTION = ("gentle natural motion: soft drifting mist, flickering warm lantern light, locked static camera, "
                  "calm 2D flat vector animation")
KEEP_STYLE = (", keep the exact clean flat 2D vector art style and colour palette of the "
              "frame, static composition, nothing new appears, no people, no text")
ROOT = Path(__file__).resolve().parent.parent


def slug(tag: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", (tag or "").lower()).strip("-")
    return s[:40] or "scene"


def motion_prompt(scene: dict) -> str:
    m = (scene.get("motion_prompt") or "").strip().rstrip(".")
    return (m or DEFAULT_MOTION) + KEEP_STYLE


NO_VEO = {"room_time_lapse"}  # its frame has green window panes (keyed out for the live sky): never animated


def pick_scenes(scenes: list[dict], n: int = VEO_CLIPS_PER_REEL) -> list[int]:
    """Hook (first), one action scene in the middle (the peak, else journey / dua ...), the last scene - each the
    nearest scene whose template can be animated (a room keeps its live-sky Remotion animation)."""
    ok = [k for k, sc in enumerate(scenes) if sc.get("template") not in NO_VEO]
    if not ok or n <= 0:
        return []
    first, last = ok[0], ok[-1]
    mids = [k for k in ok if first < k < last]
    action = next((k for k in mids if scenes[k].get("peak")), None)
    if action is None:
        rank = {"journey_walk": 0, "dua_light": 1, "roots_growth": 2, "pillars_drop": 3, "parallax_contemplation": 4}
        action = min(mids, key=lambda k: (rank.get(scenes[k].get("template"), 9), abs(k - (len(scenes) - 1) / 2)),
                     default=None)
    out: list[int] = []
    for k in (first, action, last):
        if k is not None and k not in out:
            out.append(k)
    return out[:n]


def _gh(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["gh", *args], capture_output=True, text=True, cwd=ROOT)


def cache_name(tag: str, frame: Path) -> str:
    """Tag for people + hash of the start frame: a clip is only re-used for the very picture it was made from."""
    return f"veo-{slug(tag)}-{hashlib.sha256(frame.read_bytes()).hexdigest()[:16]}.mp4"


def cache_get(tag: str, work: Path, frame: Path) -> Path | None:
    """The clip made earlier from this exact start frame: work/_veo_cache first, then the veo-cache release."""
    local = work / "_veo_cache"
    name = cache_name(tag, frame)
    if (local / name).exists():
        return local / name
    r = _gh("release", "view", CACHE_RELEASE, "--json", "assets", "-q", ".assets[].name")
    if r.returncode or name not in r.stdout.split():
        return None
    local.mkdir(parents=True, exist_ok=True)
    if _gh("release", "download", CACHE_RELEASE, "-p", name, "-D", str(local), "--clobber").returncode:
        return None
    return local / name


def cache_put(tag: str, clip: Path, work: Path, frame: Path) -> None:
    local = work / "_veo_cache"
    local.mkdir(parents=True, exist_ok=True)
    name = cache_name(tag, frame)
    shutil.copy(clip, local / name)
    if _gh("release", "view", CACHE_RELEASE).returncode:
        _gh("release", "create", CACHE_RELEASE, "--title", "Veo clip cache", "--notes",
            "Veo 3.1 Lite clips by start frame (pipeline/veo.py). Re-used only for the same start frame.",
            "--prerelease")
    r = _gh("release", "upload", CACHE_RELEASE, str(local / name), "--clobber")
    print(f"veo: cached {name}" + ("" if r.returncode == 0 else f" (release upload failed: {r.stderr.strip()[:80]})"),
          flush=True)


def animate(clip: dict, clip_id: str, assets: dict, public: Path, work: Path, cfg: dict | None = None) -> dict[int, str]:
    """scene index -> public/ path of its Veo clip, for the chosen scenes that got one (cache or a new clip)."""
    cfg = cfg or {}
    if not (use_veo(cfg) and clip.get("scenes")):
        return {}
    model = GFLOW_MODEL.get(cfg.get("video_gen_model", VIDEO_GEN_MODEL), "veo-lite")
    scenes = clip["scenes"]
    out: dict[int, str] = {}
    folder = public / "clips" / clip_id
    need = []
    try:
        for k in pick_scenes(scenes, int(cfg.get("veo_clips_per_reel", VEO_CLIPS_PER_REEL))):
            sc = scenes[k]
            lead = sc["start_i"]
            src = assets.get(lead)
            if not src or "placeholder" in src or not (public / src).exists():
                continue
            tag = sc.get("scene_tag") or sc.get("template", "scene")
            dest = folder / f"v{lead:03d}.mp4"
            if (hit := cache_get(tag, work, public / src)):
                shutil.copy(hit, dest)
                out[k] = str(dest.relative_to(public))
                print(f"veo: scene {k + 1} '{slug(tag)}' from the cache (no credits)", flush=True)
                continue
            need.append({"i": lead, "image": str(public / src), "prompt": motion_prompt(sc), "tag": tag, "k": k})
        if not need:
            return out
        import flow_queue

        if not flow_queue.order_video(clip_id, need, model=model, alive_min=cfg.get("flow_alive_min", 25)):
            return out
        rep = flow_queue.wait_video(clip_id, cfg.get("veo_wait_min", WAIT_MIN)) or {}
        got = flow_queue.video_results(clip_id)
        used = 0
        for it in need:
            row = (rep.get("items") or {}).get(str(it["i"]), {})
            if it["i"] in got:
                dest = folder / f"v{it['i']:03d}.mp4"
                shutil.copy(got[it["i"]], dest)
                out[it["k"]] = str(dest.relative_to(public))
                used += row.get("credits_used") or 0
                cache_put(it["tag"], dest, work, Path(it["image"]))
            else:
                print(f"veo: scene {it['k'] + 1} keeps its still ({row.get('error', 'no clip')})", flush=True)
        made = sum(1 for it in need if it["k"] in out)
        print(f"veo: {made}/{len(need)} new clips ({model}), Flow credits used: {used}", flush=True)
    except Exception as e:  # noqa: BLE001 - Veo is a bonus: the stills always work
        print("veo: skipped -", str(e)[:160], flush=True)
    return out


def animate_shots(clip: dict, clip_id: str, assets: dict, public: Path, work: Path,
                  cfg: dict | None = None) -> dict[int, str]:
    """v8.1 film: shot id -> public/ path of its Veo clip, for the shots the planner marked "veo" (hook, act-2
    action, last shot). Motion = the shot's motion + the act's physics + VEO_STYLE_LOCK. Cache by start frame;
    every failure keeps the shot's still frame."""
    from style_dna import build_motion_prompt

    cfg = cfg or {}
    if not use_veo(cfg):
        return {}
    model = GFLOW_MODEL.get(cfg.get("video_gen_model", VIDEO_GEN_MODEL), "veo-lite")
    folder = public / "clips" / clip_id
    out: dict[int, str] = {}
    need = []
    try:
        for sc in clip.get("scenes", []):
            for sh in sc.get("shots", []):
                if sh.get("kind") != "veo":
                    continue
                src = assets.get(sh["pic"])
                if not src or "placeholder" in src or not (public / src).exists():
                    continue
                dest = folder / f"v{sh['pic']}.mp4"
                if (hit := cache_get(sh["scene_tag"], work, public / src)):
                    shutil.copy(hit, dest)
                    out[sh["id"]] = str(dest.relative_to(public))
                    print(f"veo: shot {sh['id'] + 1} '{slug(sh['scene_tag'])}' from the cache (no credits)", flush=True)
                    continue
                need.append({"i": sh["pic"], "image": str(public / src), "tag": sh["scene_tag"], "id": sh["id"],
                             "prompt": build_motion_prompt(sh.get("motion_prompt", ""), sc["act"],
                                                            sh.get("shot_type"),
                                                            sh.get("frame_prompt", ""))})
        if not need:
            return out
        import flow_queue

        if not flow_queue.order_video(clip_id, need, model=model, alive_min=cfg.get("flow_alive_min", 25)):
            return out
        rep = flow_queue.wait_video(clip_id, cfg.get("veo_wait_min", WAIT_MIN)) or {}
        got = flow_queue.video_results(clip_id)
        used = 0
        for it in need:
            row = (rep.get("items") or {}).get(str(it["i"]), {})
            if it["i"] in got:
                dest = folder / f"v{it['i']}.mp4"
                shutil.copy(got[it["i"]], dest)
                out[it["id"]] = str(dest.relative_to(public))
                used += row.get("credits_used") or 0
                cache_put(it["tag"], dest, work, Path(it["image"]))
            else:
                print(f"veo: shot {it['id'] + 1} keeps its still ({row.get('error', 'no clip')})", flush=True)
        print(f"veo: {sum(1 for it in need if it['id'] in out)}/{len(need)} new clips ({model}), "
              f"Flow credits used: {used}", flush=True)
    except Exception as e:  # noqa: BLE001 - Veo is a bonus: the stills always work
        print("veo: skipped -", str(e)[:160], flush=True)
    return out


def smoke() -> int:
    """workflow smoke=veo: ONE rainy Bashar frame -> Veo 3.1 Lite on the Mac -> the mp4 + credits + time to Telegram."""
    sys.path.insert(0, str(ROOT / "pipeline"))
    import flow_queue

    img = ROOT / "video" / "public" / "bashar" / "sample" / "journey_walk.jpg"
    clip_id = f"smoke-veo-{time.strftime('%Y%m%d-%H%M%S')}"
    prompt = ("gentle rain falling with puddle ripples on the road, lanterns glowing softly, locked static camera, "
              "calm 2D flat vector animation" + KEEP_STYLE)
    t0 = time.time()
    tg = lambda *a: subprocess.run([sys.executable, str(ROOT / "pipeline" / "tg_send.py"), *a], check=False)  # noqa: E731
    if not flow_queue.order_video(clip_id, [{"i": 1, "image": str(img), "prompt": prompt, "tag": "rainy-night-road"}],
                                  model=GFLOW_MODEL[VIDEO_GEN_MODEL]):
        tg("--text", "smoke=veo: Mac offline – Veo sinovi o'tkazilmadi.")
        return 1
    rep = flow_queue.wait_video(clip_id, 25) or {}
    got = flow_queue.video_results(clip_id)
    row = (rep.get("items") or {}).get("1", {})
    took = round(time.time() - t0)
    if 1 not in got:
        tg("--text", f"smoke=veo: klip chiqmadi ({row.get('error', 'Mac javob bermadi')}), {took}s.")
        print(json.dumps(rep, indent=1))
        return 1
    out = ROOT / "video" / "out" / f"{clip_id}.mp4"
    out.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy(got[1], out)
    probe = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,width,height:format=duration",
                            "-of", "json", str(out)], capture_output=True, text=True).stdout
    info = json.loads(probe or "{}")
    v = next((s for s in info.get("streams", []) if s.get("codec_type") == "video"), {})
    audio = any(s.get("codec_type") == "audio" for s in info.get("streams", []))
    cap = (f"smoke=veo: Veo 3.1 Lite (Flow, {row.get('profile', '?')}), 9:16 {v.get('width')}x{v.get('height')}, "
           f"{float(info.get('format', {}).get('duration', 0)):.1f} s, ovoz: {'bor' if audio else 'yoq (muted)'}\n"
           f"Flow krediti: {row.get('credits_before')} -> {row.get('credits_after')} "
           f"(sarflandi: {row.get('credits_used')})\n"
           f"Generatsiya: {row.get('seconds')} s (Mac), jami kutish: {took} s")
    print(cap, flush=True)
    tg("--video", str(out), cap)
    return 0


if __name__ == "__main__":
    if "--smoke" in sys.argv:
        raise SystemExit(smoke())
