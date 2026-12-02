"""Draw the Hybrid 2.5D pictures with Google Flow's Agent (mac/flow_agent.py) in the bashar.uz look.

flow_agent.py is used as a library and NOT changed: only its v7 notes are swapped at runtime for this track's
DNA (bashar_prompts.py), so the reel pipeline keeps its own look. Runs inside gflow-cli's Python:

    <gflow python> hybrid_25d/flow_draw.py OUT_DIR [--profile acc2] [--only s1_courtyard,01_back_standing]

Picture 1 (the first scene plate) is the style master; a character reference sheet of the hero is drawn first
so every pose shows the same man. Writes OUT_DIR/<name>.jpg|png plus flow_report.json.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "mac")]

import bashar_prompts as bp  # noqa: E402
import flow_agent as fa  # noqa: E402

ORDER = ["s1_courtyard", "01_back_standing", "03_desk_writing", "s2_soil", "s3_room",
         "02_side_walking", "04_field_contemplating", "05_dua_hands", "p_column", "p_sapling"]


def patch_notes() -> None:
    fa.STYLE_DNA = bp.STYLE_DNA
    fa.MASTER_NOTE = ("This is the 'Master style frame': every later picture of this project copies its "
                      "illustration style (gouache texture, paper grain, palette, light), not its content. ")
    fa.STYLE_REF_NOTE = ("STYLE LOCK: earlier in this project you made the 'Master style frame'. Use it as the style "
                         "reference image for every picture below: the same refined 2D editorial flat-vector and "
                         "soft gouache book-illustration look, the same paper grain, emerald-teal night palette and "
                         "warm golden-amber light, as if painted by the same artist. Take only its look. ")
    fa.ZERO_FACE_NOTE = ("FACELESS RULE: any person has a clean smooth face silhouette with no eyes, no nose and no "
                         "mouth; never photorealistic, never a photo or 3D render, no text in the picture. ")


async def _settings(page) -> None:
    """Flow's Agent "Image defaults" (UI of 2026-12): choosing the model resets aspect ratio and outputs, so the
    model is clicked first, then 9:16 and x1 (re-clicked until the summary shows them)."""
    import re

    await page.get_by_role("button", name="Settings").last.click()
    await page.get_by_text("Never", exact=True).click()
    summary = ""
    for attempt in range(3):
        await page.get_by_text("Image defaults", exact=True).first.click()
        await page.wait_for_timeout(1000)
        await page.locator("[role=radiogroup][aria-label=Model]").get_by_text(re.compile(fa.MODEL_RE)).first.click()
        await page.wait_for_timeout(1200)
        await page.locator("flow-toggles[aria-label='Aspect ratio']").get_by_role(
            "radio", name=re.compile(r"9:16")).first.click()
        await page.locator("flow-toggles[aria-label='Number of outputs']").get_by_role(
            "radio", name="x1", exact=True).first.click()
        await page.wait_for_timeout(800)
        await page.get_by_role("button", name="Back").last.click()
        await page.wait_for_timeout(1000)
        summary = " ".join((await page.get_by_text("Image defaults", exact=True).locator("xpath=..").inner_text()).split())
        fa.log(f"settings try {attempt + 1}: {summary}")
        if fa.MODEL_NAME in summary and "9:16" in summary and "1 output" in summary:
            break
    else:
        raise RuntimeError(f"agent image defaults not applied: {summary[:120]}")
    await page.get_by_role("button", name="Back").last.click()
    await page.locator("div[role=textbox][contenteditable=true]").last.wait_for(state="visible", timeout=15000)


fa.set_agent_settings = _settings


def job_for(names: list[str]) -> dict:
    prompts = {**bp.SCENES, **{k: bp.build_character_pose_prompt(v) for k, v in bp.POSES.items()},
               **{k: bp.build_prop_prompt(v) for k, v in bp.PROPS.items()}}
    look = (bp.CHARACTER_DNA.replace("THE HERO (identical in every picture): ", "")
            + " Seen from behind AND in side profile, full body.")
    return {"id": "bashar_1",
            "beats": [{"i": k + 1, "prompt": prompts[n]} for k, n in enumerate(names)],
            "plan": {"clips": [{"cast": [{"look": look}]}]}}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("out", type=Path)
    ap.add_argument("--profile", default="acc2")
    ap.add_argument("--only", default="")
    a = ap.parse_args()
    names = [n for n in ORDER if not a.only or n in a.only.split(",")]
    patch_notes()
    raw = a.out / "raw"
    raw.mkdir(parents=True, exist_ok=True)
    (a.out / "job.json").write_text(json.dumps(job_for(names), indent=1, ensure_ascii=False))
    t0 = time.time()
    code = asyncio.run(fa.run(a.out / "job.json", raw, a.profile))
    got = {}
    for k, n in enumerate(names):
        for f in raw.glob(f"b{k + 1:04d}.*"):
            dest = a.out / f"{n}{f.suffix}"
            dest.write_bytes(f.read_bytes())
            got[n] = dest.name
    rep = {"exit": code, "seconds": round(time.time() - t0), "pictures": got,
           "missing": [n for n in names if n not in got]}
    (a.out / "flow_report.json").write_text(json.dumps(rep, indent=1))
    print(json.dumps(rep), flush=True)
    return 0 if not rep["missing"] else 3


if __name__ == "__main__":
    raise SystemExit(main())
