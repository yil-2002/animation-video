#!/usr/bin/env python3
"""Draw a whole flow-jobs job with Google Flow's Agent in one go (runs inside gflow-cli's Python).

Why: the Agent takes many scenes in one chat message and renders them in parallel (Nano Banana Pro,
~seconds per batch), while gflow's own CLI submits one picture at a time (~1.5 min each).

    <gflow python> flow_agent.py <job.json> <out_dir> <profile>

  * opens the profile through gflow's FlowApiClient (its profile lease, cookies, off-screen headed Chrome),
  * creates a project, sets Agent settings: never confirm, 9:16, x1, the model from FLOW_AGENT_MODEL (default Nano Banana Pro),
  * sends the scenes in numbered batches (shared style/rules once, then the scenes),
  * reads the project's media list (batchexecute Zzl0ze: media id + the exact prompt used + url),
    matches every picture to its scene by prompt text (the Agent returns them in any order),
  * downloads the matched pictures at 1K (768x1376, enough for a 1080x1920 reel); FLOW_AGENT_2K=1 upscales
    them to 2K in a few tabs instead (gflow's SPrCad path, falls back to 1K),
  * writes <out_dir>/b0042.jpg|png per beat and <out_dir>/agent_report.json.
Exit code 0 when every beat has a picture, 3 when some are missing, 2 on a hard failure.
Never prints request headers: they carry the account cookies.
"""
import asyncio
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from gflow_cli.api.client import FlowApiClient
from gflow_cli.api.image_upscale import TargetResolution
from gflow_cli.api.transports.migrated_upscale import upscale_image_migrated

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))
from style_dna import STYLE_DNA  # noqa: E402 – one source with pipeline/run.py

BATCH = int(os.environ.get("FLOW_AGENT_BATCH", "10"))
# which image model the Agent draws with: pro | 2 | lite. Starts from FLOW_AGENT_MODEL; when Flow shows its
# "quota is short" panel the agent switches DOWN at once (see handle_quota_panel) and remembers it for the day.
NAMES = {"pro": "Nano Banana Pro", "2": "Nano Banana 2.1", "lite": "Nano Banana 2 Lite"}
PICK_RE = {"pro": r"Nano Banana Pro", "2": r"Nano Banana 2(?!.*Lite)", "lite": r"Nano Banana 2 Lite"}
ORDER = ["pro", "2", "lite"]
MODEL = os.environ.get("FLOW_AGENT_MODEL", "pro")
MODEL_NAME = NAMES[MODEL]
MODEL_RE = PICK_RE[MODEL]


def set_model(m: str) -> None:
    global MODEL, MODEL_NAME, MODEL_RE
    MODEL, MODEL_NAME, MODEL_RE = m, NAMES[m], PICK_RE[m]


UPSCALE_TABS = int(os.environ.get("FLOW_AGENT_UPSCALE_TABS", "3"))
# 1K (768x1376) is enough for a 1080x1920 Instagram reel; 2K upscale costs ~10-50 s per picture
UPSCALE_2K = os.environ.get("FLOW_AGENT_2K", "0") == "1"
BATCH_TIMEOUT_S = 420
GFLOW_HOME = Path(os.environ.get("GFLOW_CLI_HOME", Path.home() / "Library/Application Support/gflow-cli"))
TILE_IDS = "() => [...new Set([...document.querySelectorAll('img[data-media-id]')].map(i => i.dataset.mediaId))]"


def log(*a):
    print(time.strftime("%F %T"), "[agent]", *a, flush=True)


# ---------------------------------------------------------------- message building / matching
def _cut_prefix(prefix: str) -> str:
    return prefix[: prefix.rfind(". ") + 1] if ". " in prefix else ""


def split_prompts(prompts: list[str]) -> tuple[str, list[str], str]:
    """Shared style (common prefix), per-scene middles, shared rules (common suffix), cut at sentences."""
    if len(prompts) < 2:
        return "", prompts, ""
    head = _cut_prefix(os.path.commonprefix(prompts))
    rev = os.path.commonprefix([p[::-1] for p in prompts])[::-1]
    tail = rev[rev.find(". ") + 2:] if ". " in rev else ""
    mids = [p[len(head): len(p) - len(tail) if tail else None].strip() for p in prompts]
    if any(not m for m in mids):
        return "", prompts, ""
    return head.strip(), mids, tail.strip()


REF_NOTE = ("CHARACTER CONSISTENCY: earlier in this project you made the picture 'Character reference sheet'. Use it "
            "as the reference image for every person in these scenes: each person must look exactly like the matching "
            "character there – same hair, same clothes, same colours, same build. ")


def sheet_message(cast: list[dict], head: str) -> str:
    who = " ".join(f"({chr(65 + k)}) {c['look']}." for k, c in enumerate(cast))
    return (f"Make me 1 picture with {MODEL_NAME} in a 9:16 vertical aspect ratio, full-bleed with no border: a "
            f"'Character reference sheet'. The {len(cast)} recurring character(s) of this story stand side by side, "
            f"full body, seen from behind with their backs to the camera (faces never visible), on a plain warm cream paper "
            f"background, nothing else in the picture, no text. Characters: {who} "
            + (f"Style: {head} " if head else "") + "Do not ask follow-up questions, just generate it.")


# Style Lock (2026-12-01): frame 1 is drawn alone first, then every later batch uses it as the style reference
MASTER_NOTE = ("This is the 'Master style frame' of the reel: frame 1, the picture every later picture of this "
               "project copies its style from, and the Reels cover: inviting and luminous, with warm "
               "golden-amber light against deep emerald-teal shade. ")
STYLE_REF_NOTE = ("STYLE LOCK: earlier in this project you made the 'Master style frame' (frame 1 of this reel). Use "
                  "it as the style reference image for every picture below: exactly the same refined 2D editorial "
                  "flat 2D vector look - the same smooth shapes and soft gradients, "
                  "emerald-teal night palette and golden-amber light, as if painted by the same artist. Take only its "
                  "look, not its content or composition. ")
ZERO_FACE_NOTE = ("FACELESS RULE: any person has a clean smooth face silhouette with no eyes, no nose and no "
                  "mouth; never photorealistic, never a photo or 3D render, no text in the picture. ")
TRAVELER_MARK = "THE TRAVELER:"  # style_dna.TRAVELER_DNA opens with it
REF_ATTACHED_NOTE = ("The attached picture is the traveler's character reference: THE TRAVELER must be exactly that flat "
                     "silhouette - same head, shoulders, collar, back seam, coat shape and body proportions - seen only from behind. Take only "
                     "the man's design from it: NOT his size, position, background or layout; those follow this scene's "
                     "text. ")


def character_ref() -> Path:
    return Path(os.environ.get("CHARACTER_REF") or Path(__file__).resolve().parent.parent / "assets" / "character_ref.png")


def draw_with_ref(beats: dict[int, str], out: Path, profile: str) -> list[int]:
    """One Nano Banana Pro image-to-image request per traveler scene, the approved reference attached. Returns the
    scenes that got no picture (never drawn without the reference)."""
    exe = shutil.which("gflow") or str(Path(sys.executable).parent / "gflow")
    missing = []
    for i, prompt in sorted(beats.items()):
        with tempfile.TemporaryDirectory() as tmp:
            try:
                r = subprocess.run([exe, "image", "i2i", REF_ATTACHED_NOTE + prompt, "--ref", str(character_ref()),
                                    "--model", "nano-pro", "--aspect", "9:16", "--profile", profile, "--out", tmp],
                                   capture_output=True, text=True, timeout=600)
                code = r.returncode
            except subprocess.TimeoutExpired:
                code = "timeout"
            made = sorted(p for p in Path(tmp).iterdir() if p.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp"))
            if code == 0 and made:
                dest = out / f"b{i:04d}{ext_of(made[0].read_bytes())}"
                shutil.move(made[0], dest)
                trim_white_frame(dest)
                log(f"  b{i}: drawn with the character reference")
            else:
                missing.append(i)
                log(f"  b{i}: reference drawing failed (exit {code})")
    return missing


HOOK_NOTE = ("OPENING HOOK FRAME – this one scene does NOT use the shared palette and light; it must stop the scroll "
             "in a feed of pale pictures: one big subject or a close view, strong light-and-shadow contrast, more "
             "saturated colour, one single continuous scene (a dark cool setting with one warm golden light source; never a "
             "split screen or collage); still the same cinematic film look, people only from behind or as small "
             "distant silhouettes (never a face, never a dark smudge for a face, golden rim light); take only the "
             "characters' looks from the reference sheet, not its pale light. Its own style: ")


def build_message(head: str, scenes: list[str], tail: str, ref: bool = False,
                  hooks: dict[int, str] | None = None, master: bool = False, style_ref: bool = False) -> str:
    """hooks: position in `scenes` (0-based) -> that scene's own contrasting style (the opening hook frame)."""
    n = len(scenes)
    hooks = hooks or {}

    def scene(k: int, s: str) -> str:
        return f"({k + 1}) " + (f"[{HOOK_NOTE}{hooks[k]}] {s}" if k in hooks else s)

    return (f"Make me {n} separate pictures with {MODEL_NAME}, one picture for each numbered scene below, "
            f"each in a 9:16 vertical aspect ratio, full-bleed edge to edge with no border, no frame and no white "
            f"margin. Use each scene's text as written. Do not combine scenes and do not ask follow-up questions, "
            f"just generate all {n}. "
            + (MASTER_NOTE if master else "")
            + (STYLE_REF_NOTE if style_ref else "")
            + ZERO_FACE_NOTE
            + (REF_NOTE if ref else "")
            + (f"Shared style for every picture{' except the opening hook frame' if hooks else ''}: {head} "
               if head else "")
            + (f"Rules for every picture: {tail} " if tail else "")
            + "Scenes: " + " ".join(scene(k, s) for k, s in enumerate(scenes)))


def _grams(text: str, n: int = 4) -> set[tuple[str, ...]]:
    w = re.findall(r"[a-z0-9]+", text.lower())
    return {tuple(w[i:i + n]) for i in range(max(0, len(w) - n + 1))}


def match(media: list[dict], scenes: dict[int, str]) -> dict[int, dict]:
    """beat i -> media item, greedily by the share of the scene's 4-word phrases found in the media prompt."""
    sg = {i: _grams(s) for i, s in scenes.items()}
    pairs = []
    for m in media:
        mg = _grams(m.get("prompt") or "")
        for i, g in sg.items():
            if g:
                pairs.append((len(g & mg) / len(g), i, m["id"]))
    pairs.sort(reverse=True)
    out, used = {}, set()
    by_id = {m["id"]: m for m in media}
    for score, i, mid in pairs:
        if score < 0.5 or i in out or mid in used:
            continue
        out[i] = dict(by_id[mid], score=round(score, 2))
        used.add(mid)
    return out


def parse_media(body: str) -> list[dict]:
    """batchexecute Zzl0ze -> [{id, prompt, url}] (data[2]: one entry per generated picture)."""
    for line in body.splitlines():
        if '"Zzl0ze"' in line:
            data = json.loads(json.loads(line)[0][2])
            items = []
            for a in data[2] or []:
                try:
                    items.append({"id": a[0], "url": a[5][5], "prompt": a[5][6][2][0][0]})
                except (IndexError, TypeError):
                    continue
            return items
    return []


# ---------------------------------------------------------------- browser steps
async def open_project(page, pid: str) -> list[dict]:
    """(Re)load the project page; returns its media list from the page's own Zzl0ze call."""
    got = asyncio.get_running_loop().create_future()

    async def on_resp(r):
        if "rpcids=Zzl0ze" in r.url and not got.done():
            try:
                got.set_result(await r.text())
            except Exception as e:  # noqa: BLE001
                got.set_exception(e)

    handler = lambda r: asyncio.ensure_future(on_resp(r))  # noqa: E731
    page.on("response", handler)
    try:
        # hl=en: the locators below are English; some accounts (acc1) get Flow in Russian otherwise
        await page.goto(f"https://flow.google.com/project/{pid}?hl=en", wait_until="domcontentloaded")
        body = await asyncio.wait_for(got, 45)
    finally:
        page.remove_listener("response", handler)
    await page.locator("div[role=textbox][contenteditable=true]").last.wait_for(timeout=45000)
    return parse_media(body)


async def set_agent_settings(page) -> None:
    await page.get_by_role("button", name="Settings").last.click()
    await page.get_by_text("Never", exact=True).click()
    sub = page.get_by_text("Image defaults", exact=True)
    if await sub.count():
        # Flow UI since 2026-11: model / aspect / outputs live on an "Image defaults" sub-page, saved on click
        # Flow UI 2026-12: choosing the model RESETS aspect ratio and outputs -> model first, wait, then 9:16
        # and x1; re-done until the summary shows all three
        summary = ""
        for attempt in range(3):
            await sub.first.click()
            await page.wait_for_timeout(1000)
            panel = page.locator("[role=radiogroup][aria-label=Model]")
            await panel.get_by_text(re.compile(MODEL_RE)).first.click()
            await page.wait_for_timeout(1200)
            await page.locator("flow-toggles[aria-label='Aspect ratio']").get_by_role(
                "radio", name=re.compile(r"9:16")).first.click()
            await page.locator("flow-toggles[aria-label='Number of outputs']").get_by_role(
                "radio", name="x1", exact=True).first.click()
            await page.wait_for_timeout(800)
            await page.get_by_role("button", name="Back").last.click()
            await page.wait_for_timeout(1000)
            summary = " ".join((await page.get_by_text("Image defaults", exact=True).locator("xpath=..").inner_text()).split())
            if MODEL_NAME in summary and "9:16" in summary and "1 output" in summary:
                break
            log(f"settings try {attempt + 1}: {summary[:80]}")
        else:
            raise RuntimeError(f"agent image defaults not applied: {summary[:120]}")
        # leave "Agent settings" too: it covers the chat box until closed
        await page.get_by_role("button", name="Back").last.click()
        await page.locator("div[role=textbox][contenteditable=true]").last.wait_for(state="visible", timeout=15000)
        return
    await page.get_by_role("radio", name=re.compile(r"9:16")).first.click()
    await page.get_by_role("radio", name="x1", exact=True).first.click()
    await page.get_by_label("Image generation default model").click()
    await page.get_by_text(re.compile(MODEL_RE)).last.click()
    await page.get_by_role("button", name="Save").click()
    await page.wait_for_timeout(1500)


# Flow's own panel when the chosen model's daily quota is short, e.g.
#   "You requested 10 images using Nano Banana Pro, but you have 2 images left for this model today ..."
#   (o) Generate 2 images with Nano Banana Pro   (o) Switch to Nano Banana 2.1   (o) Switch to Nano Banana 2 Lite
#   (o) Upgrade plan   (o) Wait for quota to reset
# Policy (the user's order): be aggressive – always switch DOWN to the best cheaper model, never the
# partial "generate N", never upgrade, never wait.
async def handle_quota_panel(page) -> str | None:
    """Pick 'Switch to ...' if the panel is on screen. Returns the model key switched to, else None."""
    for key, label in (("2", r"Switch to Nano Banana 2\.1"), ("lite", r"Switch to Nano Banana 2 Lite")):
        opt = page.get_by_text(re.compile(label)).last
        if await opt.count() and await opt.is_visible():
            if ORDER.index(key) <= ORDER.index(MODEL):
                continue  # never "switch" up or sideways
            await opt.click()
            await page.wait_for_timeout(500)
            for btn in ("Continue", "Submit", "Send", "Confirm", "Done"):  # some panel versions need a confirm click
                b = page.get_by_role("button", name=re.compile(rf"^{btn}$", re.I))
                if await b.count() and await b.last.is_visible():
                    await b.last.click()
                    break
            set_model(key)
            remember_model(key)
            log(f"quota panel: switched to {NAMES[key]}")
            return key
    return None


def remember_model(key: str) -> None:
    """Keep the stepped-down model for the rest of the day, so later reels do not meet the panel again."""
    try:
        (GFLOW_HOME / f"agent_model_{PROFILE}.json").write_text(json.dumps({"date": time.strftime("%F"), "model": key}))
    except OSError:
        pass


def load_remembered(profile: str) -> None:
    global PROFILE
    PROFILE = profile
    try:
        d = json.loads((GFLOW_HOME / f"agent_model_{profile}.json").read_text())
        if d.get("date") == time.strftime("%F") and d.get("model") in ORDER and ORDER.index(d["model"]) > ORDER.index(MODEL):
            set_model(d["model"])
            log(f"{profile}: quota already used today -> starting with {NAMES[MODEL]}")
    except (OSError, ValueError):
        pass


PROFILE = ""


async def send_and_wait(page, message: str, expect: int) -> int:
    """Send one Agent message, wait until `expect` new tiles appear (or the batch stalls). Returns new tiles."""
    before = set(await page.evaluate(TILE_IDS))
    box = page.locator("div[role=textbox][contenteditable=true]").last
    await box.click()
    await page.keyboard.insert_text(message)
    await page.get_by_role("button", name="Start generation").click()
    t0, last_n, last_change = time.time(), 0, time.time()
    while time.time() - t0 < BATCH_TIMEOUT_S:
        await page.wait_for_timeout(3000)
        if await handle_quota_panel(page):
            t0 = time.time()  # the Agent restarts the batch on the new model: give it a fresh timeout
            last_change = time.time()
        n = len(set(await page.evaluate(TILE_IDS)) - before)
        if n != last_n:
            last_n, last_change = n, time.time()
            log(f"  {n}/{expect} pictures after {time.time() - t0:.0f}s")
        if n >= expect:
            await page.wait_for_timeout(3000)
            break
        if n and time.time() - last_change > 120:  # some arrived, then nothing for 2 min
            break
    return last_n


async def fetch_bytes(client, url: str) -> bytes | None:
    tok = url.split("/asb/", 1)[-1]
    try:
        r = await client._context.request.get(f"https://flow.google.com/asb/{tok}=s0", timeout=60000)
        return await r.body() if r.ok else None
    except Exception as e:  # noqa: BLE001
        log("download failed:", type(e).__name__)
        return None


def ext_of(data: bytes) -> str:
    return ".png" if data[:8] == b"\x89PNG\r\n\x1a\n" else ".jpg"


def trim_white_frame(path: Path) -> bool:
    """Cut a painted white passe-partout (thin light margin on ALL four sides), keep 9:16 and the size.
    A pale sky touching only one edge is left alone. Needs ffmpeg; silently skips without it."""
    import shutil
    import subprocess
    ff = shutil.which("ffmpeg")
    if not ff:
        return False
    r = subprocess.run([ff, "-hide_banner", "-i", str(path), "-vf",
                        "negate,cropdetect=limit=0.1:round=2:skip=0:reset=0", "-f", "null", "-"],
                       capture_output=True, text=True)
    m = re.findall(r"crop=(\d+):(\d+):(\d+):(\d+)", r.stderr)
    size = re.search(r", (\d{3,5})x(\d{3,5})", r.stderr)
    if not m or not size:
        return False
    w, h, x, y = map(int, m[-1])
    W, H = map(int, size.groups())
    margins = (x, W - w - x, y, H - h - y)  # left, right, top, bottom
    if min(margins) < 4 or max(margins[:2]) > W * 0.1 or max(margins[2:]) > H * 0.1:
        return False
    pad = 4  # also drop the soft edge of the painted frame
    cw, ch = w - 2 * pad, h - 2 * pad
    tw = min(cw, ch * W // H)
    th = tw * H // W  # back to the original aspect (9:16), centred
    cx, cy = x + pad + (cw - tw) // 2, y + pad + (ch - th) // 2
    tmp = path.with_name(path.stem + "_trim" + path.suffix)
    r = subprocess.run([ff, "-y", "-loglevel", "error", "-i", str(path), "-vf",
                        f"crop={tw}:{th}:{cx}:{cy},scale={W}:{H}:flags=lanczos", "-q:v", "2", str(tmp)])
    if r.returncode or not tmp.exists():
        return False
    tmp.replace(path)
    return True


async def finish(client, pid: str, picked: dict[int, dict], out: Path) -> dict[int, str]:
    """Upscale every picked picture to 2K (parallel tabs), fall back to the 1K original."""
    queue: asyncio.Queue = asyncio.Queue()
    for i, m in sorted(picked.items()):
        queue.put_nowait((i, m))
    quality: dict[int, str] = {}

    async def worker(page):
        while not queue.empty():
            i, m = queue.get_nowait()
            data, q = None, "2k"
            for _ in range(2 if UPSCALE_2K else 0):
                try:
                    data = await upscale_image_migrated(page, project_id=pid, media_id=m["id"],
                                                        target_resolution=TargetResolution.RES_2K)
                    break
                except Exception as e:  # noqa: BLE001
                    log(f"  b{i}: upscale failed ({type(e).__name__}), retrying")
            if data is None:
                data, q = await fetch_bytes(client, m["url"]), "1k"
            if data:
                for old in out.glob(f"b{i:04d}.*"):
                    old.unlink()
                dest = out / f"b{i:04d}{ext_of(data)}"
                dest.write_bytes(data)
                trimmed = trim_white_frame(dest)
                quality[i] = q + (" trimmed" if trimmed else "")
                log(f"  b{i}: {quality[i]} ok")

    tabs = UPSCALE_TABS if UPSCALE_2K else 1  # plain downloads need no extra tabs
    pages = [client._pages[0]] + [await client._context.new_page() for _ in range(max(0, tabs - 1))]
    await asyncio.gather(*(worker(p) for p in pages))
    return quality


def _headed() -> dict:
    """A visible (off-screen headed) Chrome: gflow-cli >= 0.105 takes visibility=HEADED, older ones headless=False."""
    try:
        from gflow_cli.api.submit_policy import BrowserVisibility

        return {"visibility": BrowserVisibility.HEADED}
    except ImportError:
        return {"headless": False}


# ---------------------------------------------------------------- main
async def run(job_file: Path, out: Path, profile: str) -> int:
    load_remembered(profile)
    job = json.loads(job_file.read_text())
    beats = {int(b["i"]): b["prompt"].replace("\n", " ").strip() for b in job["beats"]}
    todo = [i for i in sorted(beats) if not list(out.glob(f"b{i:04d}.*"))]
    if not todo:
        return 0
    out.mkdir(parents=True, exist_ok=True)
    ref_missing: list[int] = []
    if character_ref().exists():  # traveler scenes: before the agent's browser opens (one browser per profile)
        with_him = {i: beats[i] for i in todo if TRAVELER_MARK in beats[i]}
        ref_missing = draw_with_ref(with_him, out, profile)
        todo = [i for i in todo if i not in with_him]
        if not todo:
            return 3 if ref_missing else 0
    # the opening hook frame starts with its own contrasting style: keep it out of the shared split (else the
    # common prefix collapses and every scene repeats the whole style), send that style beside its scene only
    # Style Lock: one Style DNA for every frame – an old job's contrasting hook style is ignored
    hook_style: dict[int, str] = {}
    plain = [i for i in todo if i not in hook_style]
    # Style Lock: every prompt opens with the Style DNA (an older job without it gets it here)
    beats = {i: p if p.startswith(STYLE_DNA) else f"{STYLE_DNA} {p}" for i, p in beats.items()}
    head, mids, tail = split_prompts([beats[i] for i in plain])
    scene = dict(zip(plain, mids))
    for i in todo:
        if i in hook_style:
            s, st = beats[i], hook_style[i]
            s = s[len(st):].strip() if s.startswith(st) else s
            scene[i] = s[: -len(tail)].strip() if tail and s.endswith(tail) else s
    report = {"job": job["id"], "profile": profile, "beats": len(beats), "todo": len(todo)}
    t0 = time.time()
    pdir = GFLOW_HOME / f"profile_{profile}"
    async with FlowApiClient(profile_dir=pdir, **_headed()) as client:
        page = client._pages[0]
        pid = (await client.create_project(title=f"reel {job['id']}")).project_id
        report["project"] = pid
        log(f"{job['id']}: {len(todo)} pictures, project {pid}, profile {profile}")
        await open_project(page, pid)
        await set_agent_settings(page)
        # recurring characters: draw a reference sheet first, then every batch is told to follow it
        n_clip = int(str(job["id"]).rsplit("_", 1)[-1]) if "_" in str(job["id"]) else 1
        clips = (job.get("plan") or {}).get("clips") or [{}]
        cast = [c for c in clips[min(n_clip, len(clips)) - 1].get("cast", []) if c.get("look")][:3]
        skip_ids: set[str] = set()
        ref = False
        if cast and os.environ.get("FLOW_AGENT_REF", "1") == "1":
            try:
                log(f"character sheet for {len(cast)} character(s)")
                if await send_and_wait(page, sheet_message(cast, head), 1):
                    sheet = await open_project(page, pid)
                    skip_ids = {m["id"] for m in sheet}  # never mistake the sheet for a scene
                    ref = True
                    if sheet and (data := await fetch_bytes(client, sheet[-1]["url"])):
                        (out / "cast_ref.jpg").write_bytes(data)
            except Exception as e:  # noqa: BLE001 – the scenes still carry the text description
                log("character sheet failed:", type(e).__name__)
        report["cast_ref"] = ref
        picked: dict[int, dict] = {}
        # Style Lock: frame 1 alone first; every later batch is told to copy its style
        style_ref = False
        first = min(beats)
        if first in todo and len(todo) > 1 and os.environ.get("FLOW_AGENT_STYLE_LOCK", "1") == "1":
            try:
                log(f"master style frame: scene {first}")
                await send_and_wait(page, build_message(head, [scene[first]], tail, ref, master=True), 1)
                media = await open_project(page, pid)
                picked.update(match([m for m in media if m["id"] not in skip_ids], {first: scene[first]}))
                style_ref = first in picked
            except Exception as e:  # noqa: BLE001 – the Style DNA in the text still holds the style
                log("master style frame failed:", type(e).__name__)
        report["style_ref"] = style_ref
        for attempt in (1, 2):  # second pass only re-asks for scenes that did not come back
            missing = [i for i in todo if i not in picked]
            if not missing:
                break
            for k in range(0, len(missing), BATCH):
                part = missing[k:k + BATCH]
                log(f"pass {attempt}: sending scenes {part[0]}..{part[-1]} ({len(part)})")
                hooks = {k: hook_style[i] for k, i in enumerate(part) if i in hook_style}
                await send_and_wait(page, build_message(head, [scene[i] for i in part], tail, ref, hooks,
                                                        style_ref=style_ref), len(part))
            media = await open_project(page, pid)
            have = {m["id"] for m in picked.values()} | skip_ids
            picked.update(match([m for m in media if m["id"] not in have], {i: scene[i] for i in missing}))
            log(f"pass {attempt}: matched {len(picked)}/{len(todo)} (project has {len(media)} pictures)")
        report["generate_s"] = round(time.time() - t0)
        quality = await finish(client, pid, picked, out)
    report.update(total_s=round(time.time() - t0), matched=len(picked), written=len(quality),
                  quality=dict(sorted(quality.items())),
                  scores={i: m["score"] for i, m in sorted(picked.items())},
                  missing=[i for i in todo if i not in quality])
    (out / "agent_report.json").write_text(json.dumps(report, indent=1))
    log(f"{job['id']}: wrote {len(quality)}/{len(todo)} in {report['total_s']}s, missing {report['missing']}")
    return 0 if not (report["missing"] or ref_missing) else 3


def main() -> int:
    if len(sys.argv) != 4:
        print(__doc__)
        return 2
    try:
        return asyncio.run(run(Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]))
    except Exception as e:  # noqa: BLE001 - one line, no request dumps (cookies)
        log("failed:", type(e).__name__, str(e).splitlines()[0][:300] if str(e) else "")
        return 2


if __name__ == "__main__":
    sys.exit(main())
