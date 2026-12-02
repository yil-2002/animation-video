"""Hybrid 2.5D layer split: one flat 2D illustration -> fg.png (transparent hero), bg.png (hero removed, hole
inpainted) and optionally prop.svg (a vectorised detail).

    python hybrid_25d/layer_split.py IN.png OUT_DIR [--model bria-rmbg] [--prop-box x,y,w,h]

- fg:  rembg (onnxruntime) with bria-rmbg / birefnet-general, u2net as the fallback model.
- bg:  simple-lama-inpainting (big-lama, torch) over the dilated hero mask; OpenCV cv2.inpaint (Telea) when LaMa
       is missing or fails.
- svg: vtracer colour tracing of the --prop-box crop (or of the cut-out hero when no box is given).
Writes OUT_DIR/split.json with the timings (seconds) and which engines ran.
"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter


def cut_foreground(img: Image.Image, model: str) -> tuple[Image.Image, str]:
    from rembg import new_session, remove

    for name in dict.fromkeys((model, "u2net")):
        try:
            fg = remove(img, session=new_session(name), post_process_mask=True)
            return fg, name
        except Exception as e:  # noqa: BLE001 - model download / runtime error: try the next model
            print(f"rembg {name} failed: {str(e)[:160]}", flush=True)
    raise RuntimeError("no rembg model worked")


def hero_mask(fg: Image.Image, grow: int = 14) -> Image.Image:
    """Binary mask of the hero (alpha > 24), grown so the inpainting also covers the soft edge / halo."""
    a = fg.getchannel("A").point(lambda v: 255 if v > 24 else 0)
    return a.filter(ImageFilter.MaxFilter(grow * 2 + 1))


def inpaint(img: Image.Image, mask: Image.Image) -> tuple[Image.Image, str]:
    try:
        import torch
        from simple_lama_inpainting import SimpleLama

        # big-lama.pt is a TorchScript archive saved on CUDA: load it onto the CPU (Mac / CPU-only CI)
        jit_load = torch.jit.load
        torch.jit.load = lambda f, *a, **k: jit_load(f, map_location="cpu")
        try:
            lama = SimpleLama(device=torch.device("cpu"))
        finally:
            torch.jit.load = jit_load
        out = lama(img.convert("RGB"), mask.convert("L"))
        return out.resize(img.size), "simple-lama"
    except Exception as e:  # noqa: BLE001 - torch missing / model download failed
        print(f"lama failed ({str(e)[:120]}) -> cv2.inpaint", flush=True)
    import cv2

    bgr = cv2.cvtColor(np.asarray(img.convert("RGB")), cv2.COLOR_RGB2BGR)
    out = cv2.inpaint(bgr, np.asarray(mask), 9, cv2.INPAINT_TELEA)
    return Image.fromarray(cv2.cvtColor(out, cv2.COLOR_BGR2RGB)), "cv2-telea"


def vectorise(src: Path, out: Path) -> None:
    import vtracer

    opts = dict(hierarchical="stacked", mode="spline", filter_speckle=6, color_precision=6, layer_difference=24,
                corner_threshold=60, length_threshold=4.0, splice_threshold=45, path_precision=3)
    if hasattr(vtracer, "Config"):  # vtracer >= 1.0
        vtracer.Config(clustering="color", **opts).convert_file(str(src), str(out))
    else:  # vtracer 0.6
        vtracer.convert_image_to_svg_py(str(src), str(out), colormode="color", **opts)


def split(src: Path, out_dir: Path, model: str = "bria-rmbg", prop_box: tuple[int, int, int, int] | None = None,
          with_svg: bool = True) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    img = Image.open(src).convert("RGB")
    report: dict = {"source": str(src), "size": img.size}
    t = time.perf_counter()
    fg, used = cut_foreground(img, model)
    fg.save(out_dir / "fg.png")
    report |= {"fg_model": used, "fg_s": round(time.perf_counter() - t, 2)}
    t = time.perf_counter()
    mask = hero_mask(fg)
    mask.save(out_dir / "mask.png")
    bg, engine = inpaint(img, mask)
    bg.save(out_dir / "bg.png")
    report |= {"bg_engine": engine, "bg_s": round(time.perf_counter() - t, 2)}
    if with_svg:
        t = time.perf_counter()
        crop = out_dir / "prop_src.png"
        if prop_box:
            x, y, w, h = prop_box
            img.crop((x, y, x + w, y + h)).save(crop)
        else:
            fg.crop(fg.getbbox()).save(crop)
        vectorise(crop, out_dir / "prop.svg")
        report |= {"svg_s": round(time.perf_counter() - t, 2), "prop_box": prop_box}
    report["total_s"] = round(sum(v for k, v in report.items() if k.endswith("_s") and k != "total_s"), 2)
    (out_dir / "split.json").write_text(json.dumps(report, indent=1))
    print(json.dumps(report), flush=True)
    return report


def _hex(c: str) -> np.ndarray:
    return np.array([int(c[i:i + 2], 16) for i in (1, 3, 5)], dtype=np.float32)


def cutout(src: Path, out: Path, model: str = "bria-rmbg", key: str | None = None) -> dict:
    """Hero library: the figure on a flat backdrop -> a clean transparent PNG cropped to the figure.
    Alpha = rembg matte, tightened by the distance to the backdrop colour (sampled from the corners, or `key`),
    1 px choke + 0.6 px feather; the backdrop's colour spill is removed from the semi-transparent edge
    (C = (C - (1 - a) * K) / a), so no grey / cyan fringe or box remains."""
    t = time.perf_counter()
    img = Image.open(src).convert("RGB")
    rgb = np.asarray(img).astype(np.float32)
    fg, used = cut_foreground(img, model)
    a_rm = np.asarray(fg.getchannel("A")).astype(np.float32) / 255
    if key:
        k = _hex(key)
    else:  # the backdrop: median of the four 24 px corners
        c = 24
        k = np.median(np.concatenate([rgb[:c, :c], rgb[:c, -c:], rgb[-c:, :c], rgb[-c:, -c:]]).reshape(-1, 3), axis=0)
    dist = np.linalg.norm(rgb - k, axis=2)
    a_key = np.clip((dist - 28) / 60, 0, 1)  # near the backdrop colour -> transparent
    alpha = np.minimum(a_rm, a_key)  # both must agree it is the figure
    am = Image.fromarray((alpha * 255).astype(np.uint8)).filter(ImageFilter.MinFilter(3)) \
        .filter(ImageFilter.GaussianBlur(0.6))
    alpha = np.asarray(am).astype(np.float32) / 255
    alpha[alpha < 0.03] = 0
    safe = np.maximum(alpha, 1e-3)[..., None]
    col = np.clip((rgb - (1 - alpha[..., None]) * k) / safe, 0, 255)
    col = np.where(alpha[..., None] > 0.97, rgb, col)
    rgba = np.dstack([col, alpha * 255]).astype(np.uint8)
    pic = Image.fromarray(rgba, "RGBA")
    box = pic.getbbox()
    pad = 8
    if box:
        box = (max(0, box[0] - pad), max(0, box[1] - pad), min(pic.width, box[2] + pad), min(pic.height, box[3] + pad))
        pic = pic.crop(box)
    pic.save(out)
    # edge check: semi-transparent pixels still close to the backdrop colour = a fringe / halo
    band = (alpha > 0.05) & (alpha < 0.95)
    fringe = float(((np.linalg.norm(col - k, axis=2) < 40) & band).sum() / max(1, band.sum()))
    corners = [int(x) for x in np.asarray(pic.getchannel("A"))[[0, 0, -1, -1], [0, -1, 0, -1]]]
    rep = {"src": src.name, "out": out.name, "model": used, "size": pic.size, "edge_px": int(band.sum()),
           "fringe_share": round(fringe, 4), "corner_alpha": corners, "seconds": round(time.perf_counter() - t, 2)}
    print(json.dumps(rep), flush=True)
    return rep


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("src", type=Path)
    ap.add_argument("out_dir", type=Path)
    ap.add_argument("--model", default="bria-rmbg", help="rembg model: bria-rmbg | birefnet-general | u2net")
    ap.add_argument("--prop-box", default="", help="x,y,w,h of a detail to vectorise into prop.svg")
    ap.add_argument("--no-svg", action="store_true")
    ap.add_argument("--cutout", action="store_true", help="hero library: src -> out_dir/<name>_fg.png only")
    a = ap.parse_args()
    if a.cutout:
        a.out_dir.mkdir(parents=True, exist_ok=True)
        cutout(a.src, a.out_dir / f"{a.src.stem}_fg.png", a.model)
        return
    box = tuple(int(v) for v in a.prop_box.split(",")) if a.prop_box else None
    split(a.src, a.out_dir, a.model, box, not a.no_svg)  # type: ignore[arg-type]


if __name__ == "__main__":
    main()
