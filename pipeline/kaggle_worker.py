# Runs on a free Kaggle T4 GPU (pushed by pipeline/kaggle_gpu.py). Do not import from the pipeline here.
# JOB is injected above this line: {"beats": [{"i": 3, "prompt": "..."}], "width": 768, "height": 1344, "steps": 4}
import gc
import json
import os

os.environ.setdefault("PYTORCH_CUDA_ALLOC_CONF", "expandable_segments:True")
import subprocess
import sys
import time

t0 = time.time()
subprocess.run([sys.executable, "-m", "pip", "install", "-q", "-U", "git+https://github.com/huggingface/diffusers", "transformers>=4.48",
                "accelerate", "bitsandbytes>=0.45", "sentencepiece", "protobuf", "ftfy", "imageio", "imageio-ffmpeg"], check=True)

import numpy as np  # noqa: E402
import torch  # noqa: E402
from diffusers import BitsAndBytesConfig as DiffBnb  # noqa: E402
from diffusers import FluxPipeline, FluxTransformer2DModel  # noqa: E402
from transformers import BitsAndBytesConfig as TfBnb  # noqa: E402
from transformers import T5EncoderModel  # noqa: E402

OUT = "/kaggle/working"
FLAGS = "/kaggle/tmp/flags"
os.makedirs(FLAGS, exist_ok=True)
PART = globals().get("PART")  # None in the parent, 0/1 in a per-GPU child


def wait_for(*names, timeout=3600):
    end = time.time() + timeout
    while not all(os.path.exists(os.path.join(FLAGS, n)) for n in names) and time.time() < end:
        time.sleep(5)


def flag(name):
    open(os.path.join(FLAGS, name), "w").close()


# ---------------------------------------------------------------- two T4s -> two children, half the work each
if PART is None and torch.cuda.device_count() >= 2 and len(JOB["beats"]) >= 4:  # noqa: F821
    procs = []
    for k in (0, 1):
        sub = dict(JOB)  # noqa: F821
        sub["beats"] = JOB["beats"][k::2]  # noqa: F821
        mine = {b["i"] for b in sub["beats"]}
        sub["animate"] = [a for a in JOB.get("animate") or [] if a["i"] in mine]  # noqa: F821
        path = f"/kaggle/tmp/part{k}.py"
        with open(path, "w") as f:
            f.write(f"JOB = {json.dumps(sub)}\nPART = {k}\n" + WORKER_SRC)  # noqa: F821
        env = dict(os.environ, CUDA_VISIBLE_DEVICES=str(k), PYTHONUNBUFFERED="1")
        procs.append(subprocess.Popen([sys.executable, path], env=env))
    live = {0, 1}
    while live:  # a finished/crashed child must never leave its sibling waiting on a flag
        for k in list(live):
            if procs[k].poll() is not None:
                live.discard(k)
                for n in ("flux_ready", "images_done", "wan_ready"):
                    flag(f"{n}{k}")
        time.sleep(5)
    print("children exit codes:", [pr.returncode for pr in procs], flush=True)
    for k in (0, 1):
        if not os.path.exists(os.path.join(OUT, f"result_{k}.json")) and \
                os.path.exists(os.path.join(OUT, f"result_{1 - k}.json")):
            print(f"part {k} failed -> redo its pictures on GPU {1 - k}", flush=True)
            sub = dict(JOB)  # noqa: F821
            sub["beats"] = JOB["beats"][k::2]  # noqa: F821
            sub["animate"] = []
            path = f"/kaggle/tmp/redo{k}.py"
            with open(path, "w") as f:
                f.write(f"JOB = {json.dumps(sub)}\nPART = {k}\n" + WORKER_SRC)  # noqa: F821
            env = dict(os.environ, CUDA_VISIBLE_DEVICES=str(1 - k), PYTHONUNBUFFERED="1")
            subprocess.run([sys.executable, path], env=env)
    merged = {"images": [], "videos": [], "parts": []}
    for k in (0, 1):
        try:
            r = json.load(open(os.path.join(OUT, f"result_{k}.json")))
        except Exception as e:  # noqa: BLE001
            print(f"part {k} produced no result: {e}", flush=True)
            continue
        merged["images"] += r["images"]
        merged["videos"] += r["videos"]
        merged["parts"].append(r.get("total_sec"))
    json.dump(merged, open(os.path.join(OUT, "result.json"), "w"), indent=1)
    print("done (2 GPUs)", round(time.time() - t0), "s", flush=True)
    sys.exit(0)

RESULT = os.path.join(OUT, "result.json" if PART is None else f"result_{PART}.json")
if PART == 1:
    wait_for("flux_ready0")  # stagger loading: two parallel 4-bit conversions would not fit in RAM
MID = "black-forest-labs/FLUX.1-schnell"  # Apache-2.0, not gated


IMAGE_MODEL = JOB.get("image_model", "flux")  # noqa: F821
ZID = "Tongyi-MAI/Z-Image-Turbo"  # Apache-2.0, 6B, 8-step distilled


def load_zimage(dtype):
    from diffusers import PipelineQuantizationConfig, ZImagePipeline

    qc = PipelineQuantizationConfig(quant_backend="bitsandbytes_4bit",
                                    quant_kwargs={"load_in_4bit": True, "bnb_4bit_quant_type": "nf4",
                                                  "bnb_4bit_compute_dtype": dtype},
                                    components_to_quantize=["transformer", "text_encoder"])
    p = ZImagePipeline.from_pretrained(ZID, quantization_config=qc, torch_dtype=dtype)
    p.enable_model_cpu_offload()
    try:  # decoding a 768x1344 image in one go is the memory peak on a 15 GB T4
        p.vae.enable_tiling()
        p.vae.enable_slicing()
    except Exception:  # noqa: BLE001
        pass
    p.set_progress_bar_config(disable=True)
    return p


def load(dtype):
    global IMAGE_MODEL
    if IMAGE_MODEL == "zimage":
        try:
            return load_zimage(dtype)
        except Exception as e:  # noqa: BLE001
            print("Z-Image load failed, falling back to FLUX:", repr(e)[:300], flush=True)
            IMAGE_MODEL = "flux"
    q = dict(load_in_4bit=True, bnb_4bit_quant_type="nf4", bnb_4bit_compute_dtype=dtype)
    tr = FluxTransformer2DModel.from_pretrained(MID, subfolder="transformer",
                                                quantization_config=DiffBnb(**q), torch_dtype=dtype)
    te = T5EncoderModel.from_pretrained(MID, subfolder="text_encoder_2",
                                        quantization_config=TfBnb(**q), torch_dtype=dtype)
    p = FluxPipeline.from_pretrained(MID, transformer=tr, text_encoder_2=te, torch_dtype=dtype)
    try:  # ~10 GB in 4-bit: fits a T4 whole, keeps system RAM free for the second GPU's process
        p.to("cuda")
    except Exception as e:  # noqa: BLE001
        print("full-GPU placement failed, using cpu offload:", repr(e)[:150], flush=True)
        p.enable_model_cpu_offload()
    p.set_progress_bar_config(disable=True)
    return p


def bad(img) -> bool:
    a = np.asarray(img, dtype=np.float32)
    return (not np.isfinite(a).all()) or a.mean() < 4 or a.std() < 2  # black / NaN frame


def draw(prompt, g):
    global OFFLOADED
    try:
        return _draw(prompt, g)
    except torch.OutOfMemoryError:
        if OFFLOADED:
            raise
        print("OOM on full-GPU FLUX -> switching to cpu offload", flush=True)
        gc.collect()
        torch.cuda.empty_cache()
        pipe.to("cpu")
        pipe.enable_model_cpu_offload()
        OFFLOADED = True
        return _draw(prompt, g)


OFFLOADED = False


def _draw(prompt, g):
    if IMAGE_MODEL == "zimage":
        return pipe(prompt, width=JOB["width"], height=JOB["height"], num_inference_steps=9,  # noqa: F821
                    guidance_scale=0.0, generator=g).images[0]
    return pipe(prompt, width=JOB["width"], height=JOB["height"], num_inference_steps=JOB["steps"],  # noqa: F821
                guidance_scale=0.0, max_sequence_length=256, generator=g).images[0]


dtype = torch.float16
pipe = load(dtype)
flag(f"flux_ready{PART or 0}")
print(f"[gpu {PART}] model ready in {time.time() - t0:.0f}s", flush=True)

log = []
for k, b in enumerate(JOB["beats"]):  # noqa: F821 – injected
    t = time.time()
    g = torch.Generator("cpu").manual_seed(1000 + b["i"])
    img = draw(b["prompt"], g)
    if bad(img) and dtype == torch.float16:
        # FLUX can overflow in fp16 on T4 -> switch the compute dtype once and retry
        print("fp16 produced a blank frame, switching to bfloat16", flush=True)
        del pipe
        gc.collect()
        torch.cuda.empty_cache()
        dtype = torch.bfloat16
        pipe = load(dtype)
        img = draw(b["prompt"], g)
    name = f"b{b['i']:03d}.jpg"
    img.save(os.path.join(OUT, name), quality=93)
    log.append({"i": b["i"], "file": name, "sec": round(time.time() - t, 1), "blank": bool(bad(img))})
    print(f"[gpu {PART}] [{k + 1}/{len(JOB['beats'])}] {name} {time.time() - t:.1f}s", flush=True)  # noqa: F821

result = {"total_sec": round(time.time() - t0), "dtype": str(dtype), "model": IMAGE_MODEL, "images": log, "videos": []}
json.dump(result, open(RESULT, "w"), indent=1)  # images are safe even if video fails
flag(f"images_done{PART or 0}")
print("images done", round(time.time() - t0), "s", flush=True)

# ---------------------------------------------------------------- Wan 2.2 image-to-video (optional)
ANIM = [a for a in (JOB.get("animate") or []) if os.path.exists(os.path.join(OUT, f"b{a['i']:03d}.jpg"))]  # noqa: F821
if ANIM:
    import shutil

    del pipe
    gc.collect()
    torch.cuda.empty_cache()
    if PART is not None:
        wait_for("images_done0", "images_done1", timeout=2400)  # the other GPU may still be using FLUX
    if PART == 1:
        wait_for("wan_ready0")
    if not PART:
        for m in ("black-forest-labs--FLUX.1-schnell", "Tongyi-MAI--Z-Image-Turbo"):  # free disk for video
            shutil.rmtree(os.path.expanduser(f"~/.cache/huggingface/hub/models--{m}"), ignore_errors=True)
    V = JOB["video"]  # noqa: F821
    try:
        from diffusers import AutoencoderKLWan, WanImageToVideoPipeline, WanTransformer3DModel
        from diffusers.utils import export_to_video
        from PIL import Image
        from transformers import UMT5EncoderModel

        t1 = time.time()
        WID = V.get("model", "Wan-AI/Wan2.2-TI2V-5B-Diffusers")  # FastWan = 3-step DMD distill of it
        vd = torch.float16
        q = dict(load_in_4bit=True, bnb_4bit_quant_type="nf4", bnb_4bit_compute_dtype=vd)
        tr = WanTransformer3DModel.from_pretrained(WID, subfolder="transformer", quantization_config=DiffBnb(**q),
                                                   torch_dtype=vd)
        te = UMT5EncoderModel.from_pretrained(WID, subfolder="text_encoder", quantization_config=TfBnb(**q),
                                              torch_dtype=vd)
        vae = AutoencoderKLWan.from_pretrained(WID, subfolder="vae", torch_dtype=torch.float32)
        vp = WanImageToVideoPipeline.from_pretrained(WID, transformer=tr, text_encoder=te, vae=vae, torch_dtype=vd)
        if V.get("flow_shift"):
            from diffusers import UniPCMultistepScheduler

            vp.scheduler = UniPCMultistepScheduler.from_config(vp.scheduler.config, flow_shift=V["flow_shift"])
        vp.enable_model_cpu_offload()
        try:
            vp.vae.enable_tiling()  # decoding 73 frames at once does not fit a T4
        except Exception as e:  # noqa: BLE001
            print("vae tiling unavailable:", e, flush=True)
        vp.set_progress_bar_config(disable=True)
        flag(f"wan_ready{PART or 0}")
        print(f"[gpu {PART}] video model ready in {time.time() - t1:.0f}s", flush=True)
        neg = ("face, facial features, eyes, text, letters, watermark, morphing, distortion, extra limbs, "
               "deformed hands, camera movement, camera shake, handheld camera, shaky, bobbing camera, zoom, pan, "
               "tracking shot, flicker, blurry, low quality, static frame")
        for k, a in enumerate(ANIM):
            t = time.time()
            img = Image.open(os.path.join(OUT, f"b{a['i']:03d}.jpg")).convert("RGB").resize((V["width"], V["height"]))
            g = torch.Generator("cpu").manual_seed(2000 + a["i"])
            def run(w, h):
                return vp(image=img.resize((w, h)), prompt=a["motion"] + ". " + V["suffix"], negative_prompt=neg,
                          height=h, width=w, num_frames=V["frames"], num_inference_steps=V["steps"],
                          guidance_scale=V.get("guidance", 5.0), generator=g).frames[0]
            try:
                frames = run(V["width"], V["height"])
            except torch.OutOfMemoryError:
                gc.collect()
                torch.cuda.empty_cache()
                print("OOM -> retry at 480x832", flush=True)
                frames = run(480, 832)
            arr = np.asarray(frames, dtype=np.float32)
            ok = bool(np.isfinite(arr).all() and arr.std() > 0.01)
            name = f"b{a['i']:03d}.mp4"
            if ok:
                export_to_video(frames, os.path.join(OUT, name), fps=V["fps"])
            result["videos"].append({"i": a["i"], "file": name, "ok": ok, "sec": round(time.time() - t, 1)})
            json.dump(result, open(RESULT, "w"), indent=1)
            print(f"[gpu {PART}] [video {k + 1}/{len(ANIM)}] {name} ok={ok} {time.time() - t:.0f}s", flush=True)
    except Exception as e:  # noqa: BLE001 – stills are still usable
        import traceback

        traceback.print_exc()
        print("video failed:", repr(e)[:300], flush=True)
        flag(f"wan_ready{PART or 0}")  # never leave the other GPU waiting
print("done", round(time.time() - t0), "s", flush=True)
