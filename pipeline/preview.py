"""Quick visual preview of any reel (rendered output or a reference video).

python pipeline/preview.py video.mp4 [--every 3] [--out previews/]

Writes next to --out:
  <name>_sheet.jpg   contact sheet: one frame every N seconds, timestamp burned in
  <name>_cuts.jpg    one frame per detected scene cut (shows how often the picture changes)
  <name>.gif         small 8 fps GIF of the first 6 s (motion check)
  <name>_report.json duration, size, fps, scene-cut times, avg seconds per scene, loudness
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
from pathlib import Path


def run(*a: str) -> str:
    return subprocess.run(a, check=True, capture_output=True, text=True).stdout


def run_err(*a: str) -> str:
    return subprocess.run(a, capture_output=True, text=True).stderr


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("video")
    ap.add_argument("--every", type=float, default=3.0)
    ap.add_argument("--out", default="previews")
    a = ap.parse_args()
    v, out = Path(a.video), Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    name = v.stem

    info = json.loads(run("ffprobe", "-v", "error", "-print_format", "json", "-show_format", "-show_streams", str(v)))
    vs = next(s for s in info["streams"] if s["codec_type"] == "video")
    dur = float(info["format"]["duration"])
    n, d = map(int, vs["r_frame_rate"].split("/"))

    cols = 6
    count = max(1, int(dur // a.every))
    rows = (count + cols - 1) // cols
    run("ffmpeg", "-y", "-loglevel", "error", "-i", str(v), "-vf",
        f"fps=1/{a.every},scale=240:-1,drawtext=text='%{{pts\\:hms}}':x=6:y=6:fontsize=18:fontcolor=white:box=1:boxcolor=black@0.5,"
        f"tile={cols}x{rows}", "-frames:v", "1", str(out / f"{name}_sheet.jpg"))

    log = run_err("ffmpeg", "-i", str(v), "-vf", "select='gt(scene,0.3)',showinfo", "-an", "-f", "null", "-")
    cuts = [float(x) for x in re.findall(r"pts_time:([0-9.]+)", log)]
    if cuts:
        rows_c = (len(cuts) + 1 + cols - 1) // cols
        run("ffmpeg", "-y", "-loglevel", "error", "-i", str(v), "-vf",
            f"select='eq(n,0)+gt(scene,0.3)',scale=200:-1,tile={cols}x{rows_c}", "-vsync", "vfr",
            "-frames:v", "1", str(out / f"{name}_cuts.jpg"))

    run("ffmpeg", "-y", "-loglevel", "error", "-t", "6", "-i", str(v), "-vf",
        "fps=8,scale=270:-1:flags=lanczos,split[a][b];[a]palettegen[p];[b][p]paletteuse", str(out / f"{name}.gif"))

    # the integrated loudness is the LAST "I:" line (ebur128 summary)
    louds = re.findall(r"I:\s+(-?[0-9.]+) LUFS", run_err("ffmpeg", "-i", str(v), "-af", "ebur128", "-f", "null", "-"))
    report = {
        "file": v.name, "duration_s": round(dur, 2), "size": f"{vs['width']}x{vs['height']}",
        "fps": round(n / d, 2), "scene_cuts_s": [round(c, 2) for c in cuts],
        "avg_scene_s": round(dur / (len(cuts) + 1), 2), "loudness_lufs": float(louds[-1]) if louds else None,
    }
    (out / f"{name}_report.json").write_text(json.dumps(report, indent=1))
    print(json.dumps(report, indent=1))


if __name__ == "__main__":
    main()
