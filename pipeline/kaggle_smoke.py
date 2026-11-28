"""Quick end-to-end check of the Kaggle GPU path without YouTube: 3 prompts -> video/public/clips/smoke/."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from kaggle_gpu import available, generate_batch  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
STYLE = (ROOT / "pipeline" / "style.md").read_text()
CFG = json.loads((ROOT / "pipeline" / "config.json").read_text())
prompts = [
    "A small distant figure walking along a stone path between olive trees towards an arched gateway, seen from behind",
    "Close-up of a clay teapot and two small tea bowls on a low wooden table by a window, morning light",
    "Wide view of a quiet village mosque courtyard with poplar trees at sunset, two men walking away, seen from behind",
]
if not available():
    sys.exit("::error::Kaggle secrets missing")
out = ROOT / "video" / "public" / "clips" / "smoke"
out.mkdir(parents=True, exist_ok=True)
got, vids = generate_batch([{"i": i, "prompt": f"{p}. {STYLE}"} for i, p in enumerate(prompts)], out,
                           width=CFG["kaggle_width"], height=CFG["kaggle_height"], steps=CFG["kaggle_steps"],
                           animate=[{"i": 0, "motion": "the small figure walks slowly along the path towards the gate"}],
                           video=CFG["kaggle_video"])
print("smoke videos:", {i: p.stat().st_size for i, p in vids.items()})
for i, src in vids.items():
    (out / f"b{i:03d}.mp4").write_bytes(src.read_bytes())
for i, src in got.items():
    (out / f"b{i:03d}.jpg").write_bytes(src.read_bytes())
print("smoke images:", sorted(got))
if not got:
    sys.exit(1)
