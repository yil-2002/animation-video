"""Motion Engine v2 as a pipeline engine (run.py --engine blueprint): the cut voice and its words become a
storyboard video/out/<clip>.json for the BlueprintReel composition. No pictures, no Veo, no Flow credits.

    npx remotion render src/blueprint/index.tsx BlueprintReel out/<clip>.mp4 --props=out/<clip>.json
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Callable

import storyboard

TAIL_MS = 1600  # calm after the last word (as in the hybrid engine)


def source_of(cut: Any, handle: str) -> dict:
    """The planner's input: the words of the cut voice, in playing order."""
    words = [{"text": w["text"], "startMs": w["startMs"], "endMs": w["endMs"]}
             for b in cut.out_beats for w in b["words"]]
    total = max(round((cut.dur + cut.outro) * 1000), words[-1]["endMs"] + TAIL_MS)
    return {"id": cut.clip_id, "channel": handle.lstrip("@"), "voice": f"clips/{cut.clip_id}/voice.mp3",
            "durationS": total / 1000, "words": words}


def make(v: dict, cut: Any, clip: dict, ask: Callable[[str], str], end_on_silence: Callable, *,
         out: Path, public: Path, handle: str, lufs: Callable[[Path], float | None]) -> Path:
    source = source_of(cut, handle)
    voice = public / source["voice"]
    end_on_silence(voice, source["words"][-1]["endMs"] / 1000, source["durationS"])
    props = storyboard.plan_storyboard(source, ask=ask)  # wrong choices are replaced, never fatal
    if (loudness := lufs(voice)) is not None:
        props["voiceLufs"] = loudness  # the effects follow the voice (BlueprintReel)
    props["_meta"] = {"composition": "BlueprintReel", "source": v["url"], "t0": cut.t0, "t1": cut.t1,
                      "title": clip.get("hook_title") or clip.get("title", ""), "caption": clip.get("caption", "")}
    out.mkdir(parents=True, exist_ok=True)
    path = out / f"{cut.clip_id}.json"
    path.write_text(json.dumps(props, ensure_ascii=False, indent=1))
    print(f"props -> {path} (blueprint: {' '.join(s['template'] for s in props['scenes'])})", flush=True)
    return path
