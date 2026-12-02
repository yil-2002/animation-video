"""Draw one production background per template with the real pipeline prompt (run.beat_prompt) on Google Flow:
an end-to-end check of the v8 prompts (empty scene, Bashar DNA) and the sample pictures of the composition.
    <gflow python> hybrid_25d/flow_templates.py OUT_DIR [--profile acc1]"""
from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "pipeline"), str(HERE.parent / "mac")]
import flow_draw  # noqa: E402,F401 - applies the Image-defaults fix to flow_agent
import flow_agent as fa  # noqa: E402
import run  # noqa: E402

SCENES = {
    "parallax_contemplation": "a wide calm valley at dusk with a far mountain ridge and a glowing horizon",
    "pillars_drop": "a quiet night courtyard of old Central Asian architecture with a long empty stone terrace",
    "roots_growth": "a cross-section of farmland earth under a calm field at golden dusk",
    "room_time_lapse": "a quiet simple study room at the end of the day",
    "journey_walk": "a long quiet country road crossing a calm valley at dusk with poplar trees",
    "dua_light": "a calm mosque courtyard at night with a tall carved arch and soft lanterns",
}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("out", type=Path)
    ap.add_argument("--profile", default="acc1")
    a = ap.parse_args()
    names = list(SCENES)
    beats = [{"i": k + 1, "prompt": run.beat_prompt({}, {"prompt": SCENES[n], "template": n, "hook_frame": k == 0})}
             for k, n in enumerate(names)]
    raw = a.out / "raw"
    raw.mkdir(parents=True, exist_ok=True)
    (a.out / "job.json").write_text(json.dumps({"id": "bashar_2", "beats": beats}, indent=1))
    code = asyncio.run(fa.run(a.out / "job.json", raw, a.profile))
    for k, n in enumerate(names):
        for f in raw.glob(f"b{k + 1:04d}.*"):
            (a.out / f"{n}{f.suffix}").write_bytes(f.read_bytes())
    print(json.dumps({"exit": code, "got": sorted(p.name for p in a.out.glob("*.*") if p.parent == a.out)}))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
