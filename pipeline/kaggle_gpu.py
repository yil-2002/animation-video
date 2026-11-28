"""Batch image generation on a free Kaggle T4 (FLUX.1-schnell, nf4) driven from GitHub Actions.

push a private script kernel with the prompts baked in -> poll its status -> download the images.
Auth: KAGGLE_USERNAME + (KAGGLE_KEY or KAGGLE_API_TOKEN) in the environment (the kaggle CLI reads them).
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent


def available() -> bool:
    return bool(os.environ.get("KAGGLE_USERNAME") and (os.environ.get("KAGGLE_KEY") or os.environ.get("KAGGLE_API_TOKEN")))


def _kaggle(*args: str, check: bool = True) -> str:
    env = {k: (v.strip().strip('"').strip("'") if k.startswith("KAGGLE_") else v) for k, v in os.environ.items()}
    env = {k: v for k, v in env.items() if not (k.startswith("KAGGLE_") and not v)}  # drop empty secrets
    if env.get("KAGGLE_KEY", "").startswith("KGAT_"):  # new-style token saved as KAGGLE_KEY -> where the CLI looks
        env.setdefault("KAGGLE_API_TOKEN", env.pop("KAGGLE_KEY"))
    r = subprocess.run(["kaggle", *args], capture_output=True, text=True, env=env)
    if check and r.returncode:
        err = (r.stderr or r.stdout).strip()
        raise RuntimeError(f"kaggle {' '.join(args[:2])}: {err[:300]} … {err[-900:]}")
    return r.stdout + r.stderr


def check_hf(token: str, repo: str = "black-forest-labs/FLUX.1-schnell") -> None:
    """Fail fast (before spending GPU time) with a clear reason if the HF token can't read the gated model."""
    import urllib.error
    import urllib.request
    who = "?"
    try:
        req = urllib.request.Request("https://huggingface.co/api/whoami-v2", headers={"Authorization": f"Bearer {token}"})
        info = json.loads(urllib.request.urlopen(req, timeout=20).read())
        who = info.get("name", "?")
        perms = (info.get("auth", {}).get("accessToken", {}) or {})
        print(f"hf: token egasi {who}, turi {perms.get('role', '?')}", flush=True)
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"HF_TOKEN yaroqsiz (HTTP {e.code}) – yangi token yarating") from None
    try:
        req = urllib.request.Request(f"https://huggingface.co/{repo}/resolve/main/model_index.json",
                                     headers={"Authorization": f"Bearer {token}"}, method="HEAD")
        urllib.request.urlopen(req, timeout=20)
        print("hf: FLUX.1-schnell ruxsati bor", flush=True)
    except urllib.error.HTTPError as e:
        why = {401: "token rad etildi", 403: "ruxsat yo'q: modelda 'Agree and access' bosilmagan yoki fine-grained "
               "tokenda 'public gated repos' ruxsati yo'q"}.get(e.code, f"HTTP {e.code}")
        raise RuntimeError(f"HF ({who}): {why}") from None


def CFG_IMAGE_MODEL() -> str:  # noqa: N802
    cfg = json.loads((HERE / "config.json").read_text())
    return cfg.get("kaggle_image_model", "flux")


def describe_auth() -> str:
    """Which Kaggle secrets are set – lengths and token type only, never values."""
    out = []
    for k in ("KAGGLE_USERNAME", "KAGGLE_KEY", "KAGGLE_API_TOKEN"):
        v = (os.environ.get(k) or "").strip()
        if v:
            kind = "KGAT token" if v.startswith("KGAT_") else ("hex key" if re.fullmatch(r"[0-9a-f]{32}", v) else "other")
            out.append(f"{k}: {len(v)} chars" + ("" if k == "KAGGLE_USERNAME" else f", {kind}"))
        else:
            out.append(f"{k}: empty")
    return "; ".join(out)


def generate_batch(beats: list[dict], out_dir: Path, *, width: int, height: int, steps: int,
                   timeout_min: int = 75, animate: list[dict] | None = None,
                   video: dict | None = None) -> tuple[dict[int, Path], dict[int, Path]]:
    """Returns (images, videos) keyed by beat index. animate = [{"i", "motion"}] for Wan 2.2 clips."""
    """beats: [{"i": int, "prompt": str}] -> {i: path to downloaded jpg}. Raises on failure."""
    print("kaggle auth:", describe_auth(), flush=True)
    user = os.environ["KAGGLE_USERNAME"].strip().lstrip("@")
    slug = "siroat-eshigi-images"
    job = {"beats": beats, "width": width, "height": height, "steps": steps,
           "image_model": CFG_IMAGE_MODEL(),
           "animate": animate or [], "video": video or {}}
    timeout_min += 15 * len(animate or [])
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        src = (HERE / "kaggle_worker.py").read_text()
        hf = (os.environ.get("HF_TOKEN") or "").strip()
        if not hf:
            raise RuntimeError("HF_TOKEN yo'q: FLUX.1-schnell gated model, Hugging Face read-token kerak")
        check_hf(hf)
        # the kernel is private; the token only needs read access to public gated repos
        code = ("import os\nos.environ['HF_TOKEN'] = " + json.dumps(hf) + "\n"
                + "JOB = " + json.dumps(job, ensure_ascii=False) + "\n"
                + "WORKER_SRC = " + json.dumps(src) + "\n" + src)
        (tmp / "worker.py").write_text(code)
        (tmp / "kernel-metadata.json").write_text(json.dumps({
            "id": f"{user}/{slug}", "title": slug, "code_file": "worker.py", "language": "python",
            "kernel_type": "script", "is_private": "true", "enable_gpu": "true", "enable_tpu": "false",
            "enable_internet": "true", "dataset_sources": [], "competition_sources": [],
            "kernel_sources": [], "model_sources": [],
        }, indent=1))
        print(_kaggle("kernels", "push", "-p", str(tmp), "--accelerator", os.environ.get("KAGGLE_ACCELERATOR", "NvidiaTeslaT4")).strip()[-300:], flush=True)

    ref = f"{user}/{slug}"
    queue_limit = time.time() + int(os.environ.get("KAGGLE_QUEUE_MIN", "120")) * 60
    deadline = None  # run-time limit starts only once the GPU actually picks the job up
    time.sleep(30)
    status = ""
    while deadline is None or time.time() < deadline:
        out = _kaggle("kernels", "status", ref, check=False)
        # e.g. 'user/slug has status "KernelWorkerStatus.COMPLETE"'
        m = re.search(r"(complete|error|running|queued|cancel\w*)", out, re.I)
        status = (m.group(1) if m else out.strip()[-80:]).lower()
        print("kaggle:", status, flush=True)
        if "complete" in status:
            break
        if "error" in status or "cancel" in status:
            break
        if "running" in status and deadline is None:
            deadline = time.time() + timeout_min * 60
        if deadline is None and time.time() > queue_limit:
            raise RuntimeError("kaggle GPU navbati juda uzun (boshqa notebook GPU'ni band qilgan?) – zaxira provayderga o'tamiz")
        time.sleep(45)
    dl = out_dir / "_kaggle"
    shutil.rmtree(dl, ignore_errors=True)
    dl.mkdir(parents=True)
    _kaggle("kernels", "output", ref, "-p", str(dl), check=False)
    log = next(dl.glob("*.log"), None)
    if log:  # surface the worker's own messages in the Actions log
        txt = log.read_text(errors="replace")
        print("kaggle log tail:\n" + "\n".join(re.findall(r'"data":"([^"]*)"', txt)[-15:]), flush=True)
    if "complete" not in status:
        raise RuntimeError(f"kaggle kernel ended with status: {status}")
    res = json.loads((dl / "result.json").read_text())
    secs = [im.get("sec", 0) for im in res["images"]]
    print(f"kaggle: {len(res['images'])} images, model {res.get('model', '?')} ({res.get('dtype', '?')}), "
          f"{sum(secs) / max(len(secs), 1):.0f}s per image; clips {[v.get('sec') for v in res.get('videos', [])]}",
          flush=True)
    vids = {v["i"]: dl / v["file"] for v in res.get("videos", []) if v.get("ok") and (dl / v["file"]).exists()}
    if animate:
        print(f"kaggle: {len(vids)}/{len(animate)} video clips", flush=True)
    imgs = {im["i"]: dl / im["file"] for im in res["images"] if not im.get("blank") and (dl / im["file"]).exists()}
    return imgs, vids
