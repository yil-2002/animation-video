"""Live Bashar-film demo with the production code: 3 acts, 3 Veo 3.1 Lite clips + 3 macro stills, the clean voice
of the pilot lecture (nBBshnZq9TQ) with its Blur-to-Sharp captions.

    <gflow python> hybrid_25d/bashar_demo.py OUT_DIR frames   # Nano Banana Pro start frames (Flow, acc1)
    python3        hybrid_25d/bashar_demo.py OUT_DIR veo      # 3 Veo clips (gflow, acc1 -> acc2 -> acc3)
    python3        hybrid_25d/bashar_demo.py OUT_DIR props    # the film timeline -> props.json for Remotion
"""
from __future__ import annotations

import asyncio
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path[:0] = [str(HERE), str(ROOT / "pipeline"), str(ROOT / "mac")]

import os

# props.json of the pilot reel with the clean voice + corrected caption words (set BASHAR_DEMO_VOICE_PROPS)
CLEAN = Path(os.environ.get("BASHAR_DEMO_VOICE_PROPS", "work/nBBshnZq9TQ/rr4_props.json"))
FIRST, LAST = "Uyiga", "neʼmatligini?"  # "Uyiga kirasiz ... qanaqa gʻanimat? ... Bilasizmi shuning neʼmatligini?"
END_CALM_MS, FADE_MS = int(os.environ.get("BASHAR_DEMO_CALM_MS", 5000)), 800  # demo: a longer calm breath on the dawn shot, then the 0.8 s fade to black
CLIP = "bashar_demo"

ACTS = [
    {"act": 1, "shots": [
        {"shot_type": "wide_establishing", "kind": "veo", "scene_tag": "rainy-tunnel-walk",
         "frame_prompt": "a long dark rainy stone tunnel at night opening towards a faint warm light at its end, wet "
                         "floor reflecting one hanging lantern, the traveler walking away from the camera in the "
                         "middle distance",
         "motion_prompt": "the traveler walks slowly through the rainy tunnel towards the warm light, slow push-in"},
        {"shot_type": "macro_detail", "kind": "still", "scene_tag": "lantern-rain",
         "frame_prompt": "an old brass lantern glowing warmly in the rain at night, drops falling from its edge"}]},
    {"act": 2, "shots": [
        {"shot_type": "low_angle_footsteps", "kind": "veo", "scene_tag": "puddle-step-light",
         "frame_prompt": "the traveler's dark boots stepping into a shallow puddle on a wet country road just outside "
                         "the tunnel, golden light breaking through the clouds ahead and shining on the water",
         "motion_prompt": "a slow step into the puddle, ripples spreading, the golden light slowly opening ahead, "
                          "slow low tracking shot"},
        {"shot_type": "macro_detail", "kind": "still", "scene_tag": "clouds-breaking",
         "frame_prompt": "heavy dark clouds parting over the hills, warm golden rays of light falling through"}]},
    {"act": 3, "shots": [
        {"shot_type": "over_shoulder_horizon", "kind": "veo", "scene_tag": "dawn-hill-grass",
         "frame_prompt": "the traveler standing on a calm green hilltop at dawn, seen over his shoulder, looking at a "
                         "wide valley in soft morning mist, tall grass around him, warm sunrise on the horizon",
         "motion_prompt": "tall grass swaying gently in the wind, the sun rising slowly, a gentle push-in"},
        {"shot_type": "macro_detail", "kind": "still", "scene_tag": "dew-grass",
         "frame_prompt": "dew drops on long grass blades glowing golden in the morning sun"}]},
]


def clip_dict() -> dict:
    """The demo acts shaped by the production validator (types, Veo picks, hook first, ids)."""
    import run

    words = demo_words()
    beats = [{"i": k, "start": w["startMs"] / 1000, "end": w["endMs"] / 1000, "text": w["text"]}
             for k, w in enumerate(words)]
    # ~7-8 s per act: each Veo clip gets 2 cuts (wide + 1.12x crop) next to its macro still
    b2 = next(k for k, w in enumerate(words) if w["text"].startswith("koʻnglingiz"))
    b3 = next(k for k, w in enumerate(words) if w["text"] == "Bilasizmi" and k > b2)
    acts = [dict(a, start_i=s, end_i=e) for a, (s, e) in zip(ACTS, [(0, b2 - 1), (b2, b3 - 1), (b3, len(words) - 1)])]
    scenes = run._acts_to_scenes({"acts": acts}, 0, len(words) - 1, beats, 3)
    return {"scenes": scenes, "_words": words}


def demo_words() -> list[dict]:
    p = json.loads(CLEAN.read_text())
    ws = p["words"]
    a = next(k for k, w in enumerate(ws) if w["text"] == FIRST)
    z = next(k for k, w in enumerate(ws) if w["text"] == LAST)
    t0 = ws[a]["startMs"] - 150
    return [dict(w, startMs=w["startMs"] - t0, endMs=w["endMs"] - t0) for w in ws[a:z + 1]]


def frames(out: Path) -> None:
    import flow_draw  # noqa: F401 - applies the Flow Image-defaults fix to flow_agent
    import flow_agent as fa
    import run

    clip = clip_dict()
    pics = run.shot_beats(clip)
    job = {"id": "bashar_3", "beats": [{"i": k + 1, "prompt": run.beat_prompt({}, b)} for k, b in enumerate(pics)]}
    raw = out / "raw"
    raw.mkdir(parents=True, exist_ok=True)
    (out / "job.json").write_text(json.dumps(job, indent=1))
    t = time.time()
    code = asyncio.run(fa.run(out / "job.json", raw, "acc1"))
    for k, b in enumerate(pics):
        for f in raw.glob(f"b{k + 1:04d}.*"):
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(f), "-vf",
                            "scale=1080:1920:force_original_aspect_ratio=increase:flags=lanczos,crop=1080:1920",
                            "-q:v", "2", str(out / f"b{b['i']}.jpg")], check=True)
    print(json.dumps({"exit": code, "seconds": round(time.time() - t), "frames": sorted(p.name for p in out.glob("b1*.jpg"))}))


def veo(out: Path) -> None:
    import style_dna
    import veo_worker

    clip = clip_dict()
    report = {}
    profiles = veo_worker.profiles()
    for sc in clip["scenes"]:
        for sh in sc["shots"]:
            if sh["kind"] != "veo":
                continue
            img = out / f"b{sh['pic']}.jpg"
            prompt = style_dna.build_motion_prompt(sh["motion_prompt"], sc["act"])
            rep = veo_worker.make_clip(img, prompt, out / f"v{sh['pic']}.mp4", list(profiles))
            report[sh["scene_tag"]] = {k: rep.get(k) for k in ("ok", "profile", "seconds", "credits_before",
                                                               "credits_after", "credits_used", "error")}
            print(sh["scene_tag"], report[sh["scene_tag"]], flush=True)
    (out / "veo_report.json").write_text(json.dumps(report, indent=1))


def props(out: Path) -> None:
    import hybrid_scene

    clip = clip_dict()
    words = clip.pop("_words")
    pub = ROOT / "video" / "public"
    dest = pub / "clips" / CLIP
    dest.mkdir(parents=True, exist_ok=True)
    pictures, videos = {}, {}
    for sc in clip["scenes"]:
        for sh in sc["shots"]:
            if (out / f"b{sh['pic']}.jpg").exists():
                shutil.copy(out / f"b{sh['pic']}.jpg", dest / f"b{sh['pic']}.jpg")
                pictures[sh["id"]] = f"clips/{CLIP}/b{sh['pic']}.jpg"
            if (out / f"v{sh['pic']}.mp4").exists():
                shutil.copy(out / f"v{sh['pic']}.mp4", dest / f"v{sh['pic']}.mp4")
                videos[sh["id"]] = f"clips/{CLIP}/v{sh['pic']}.mp4"
    last = words[-1]["endMs"]
    total = last + END_CALM_MS + FADE_MS
    # the clean voice of the pilot, cut to this passage, silent after the last word (+0.12 s fade)
    p = json.loads(CLEAN.read_text())
    t0 = next(w for w in p["words"] if w["text"] == FIRST)["startMs"] - 150
    voice = pub / p["audioSrc"]
    cut = (t0 + last + 120) / 1000
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{t0 / 1000:.3f}", "-i", str(voice), "-af",
                    f"atrim=0:{cut - t0 / 1000:.3f},afade=t=out:st={max(0, cut - t0 / 1000 - 0.12):.3f}:d=0.12,"
                    f"apad=whole_dur={total / 1000:.3f}", "-c:a", "libmp3lame", "-q:a", "2",
                    str(dest / "voice.mp3")], check=True)
    starts = [0, words[clip["scenes"][1]["start_i"]]["startMs"] - 150, words[clip["scenes"][2]["start_i"]]["startMs"] - 150]
    spans = [(starts[0], starts[1]), (starts[1], starts[2]), (starts[2], total)]
    cuts = hybrid_scene.build_film(clip["scenes"], spans, videos, pictures)
    hl = {"gʻanimat?", "xotirjam", "Xotirjam", "neʼmatligini?"}
    pr = {"audioSrc": f"clips/{CLIP}/voice.mp3", "durationMs": total, "brand": "siroat_eshigi", "scenes": cuts,
          "words": [dict(w, highlight=w["text"] in hl) for w in words],
          "hook": {"text": "Siz har kuni his qilmaydigan ulkan ne'mat", "ms": 2600},
          "cover": {"title": "Siz har kuni his qilmaydigan ulkan ne'mat", "speaker": "Abdulloh domla"}}
    (out / "props.json").write_text(json.dumps(pr, ensure_ascii=False, indent=1))
    print("film: " + " | ".join(f"A{c['act']} {c['shotType'][:8]}{'*' if c.get('videoSrc') else ''} "
                                f"{(c['endMs'] - c['startMs']) / 1000:.1f}s{' (fade)' if c['transition'] == 'fade' else ''}"
                                for c in cuts))
    print("total", total / 1000, "s;", len(cuts), "cuts;", len(videos), "Veo clips")


if __name__ == "__main__":
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    {"frames": frames, "veo": veo, "props": props}[sys.argv[2]](out)
