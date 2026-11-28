"""Depth maps for 2.5D parallax (Depth-Anything-V2-Small, Apache-2.0, ONNX, CPU).

For every b###.jpg writes b###.depth.png next to it: 8-bit grayscale, white = near, black = far,
softly blurred so the parallax shader does not tear at hard edges.

python pipeline/depth.py video/public/clips/<clip_id>      # all images of a clip
"""
from __future__ import annotations

import sys
import urllib.request
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

MODEL_URL = ("https://github.com/fabio-sim/Depth-Anything-ONNX/releases/download/v2.0.0/"
             "depth_anything_v2_vits.onnx")
MODEL = Path.home() / ".cache" / "depth" / "depth_anything_v2_vits.onnx"
SIZE = 518
MEAN = np.array([0.485, 0.456, 0.406], dtype=np.float32)
STD = np.array([0.229, 0.224, 0.225], dtype=np.float32)
_session = None


def _sess():
    global _session
    if _session is None:
        import onnxruntime as ort

        if not MODEL.exists():
            MODEL.parent.mkdir(parents=True, exist_ok=True)
            print("downloading depth model…", flush=True)
            urllib.request.urlretrieve(MODEL_URL, MODEL)
        _session = ort.InferenceSession(str(MODEL), providers=["CPUExecutionProvider"])
    return _session


def depth_map(img_path: Path, out_path: Path | None = None) -> Path:
    out_path = out_path or img_path.with_suffix(".depth.png")
    img = Image.open(img_path).convert("RGB")
    x = np.asarray(img.resize((SIZE, SIZE), Image.BICUBIC), dtype=np.float32) / 255.0
    x = ((x - MEAN) / STD).transpose(2, 0, 1)[None].astype(np.float32)
    s = _sess()
    d = s.run(None, {s.get_inputs()[0].name: x})[0]
    d = np.squeeze(d).astype(np.float32)  # inverse depth: larger = nearer
    d = (d - d.min()) / max(1e-6, d.max() - d.min())
    out = Image.fromarray((d * 255).astype(np.uint8)).resize(img.size, Image.BICUBIC)
    # soften edges -> fewer stretching artefacts when pixels are displaced
    out = out.filter(ImageFilter.GaussianBlur(radius=max(2, img.size[0] // 160)))
    out.save(out_path)
    return out_path


def focus_point(depth_png: Path) -> list[float]:
    """Where the Ken Burns zoom is anchored: centre of the nearest ~12 % of pixels (the subject),
    pulled toward the middle so the push-in never reads as a sideways slide."""
    d = np.asarray(Image.open(depth_png).convert("L").resize((108, 192)), dtype=np.float32)
    ys, xs = np.nonzero(d >= np.percentile(d, 88))
    if not len(xs):
        return [0.5, 0.5]
    fx, fy = xs.mean() / 108, ys.mean() / 192
    return [round(float(0.5 + 0.4 * (fx - 0.5)), 3), round(float(0.5 + 0.4 * (fy - 0.5)), 3)]  # stays within 0.3..0.7


def depth_for_folder(folder: Path) -> int:
    n = 0
    for img in sorted(folder.glob("b*.jpg")):
        out = img.with_suffix(".depth.png")
        if not out.exists():
            try:
                depth_map(img, out)
                n += 1
            except Exception as e:  # noqa: BLE001 – a missing depth map just means flat camera motion
                print("depth failed", img.name, e, flush=True)
    return n


if __name__ == "__main__":
    for arg in sys.argv[1:]:
        p = Path(arg)
        print(p, depth_for_folder(p) if p.is_dir() else depth_map(p))
