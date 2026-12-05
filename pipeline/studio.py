"""The deterministic half of /make-reel (Individual Blueprint Motion Studio). No model is called here: Claude
proofreads the words and writes the scenes; this script transcribes, cuts the voice, approves the text, renders and
delivers.

    studio.py transcribe <audio file | lecture id> --slug S [--model large-v3] [--start s --end s]
    studio.py cut S --from W --to W [--fixes fixes.json] [--key 3,17] [--review]
    studio.py text S --fixes fixes.json          correct words of reel.json
    studio.py approve S                          only needed after `cut --review`
    studio.py render S [--no-send]               video + cover.png + caption.txt, then all three to Telegram

The text is approved automatically; `cut --review` keeps it unapproved until `approve`. `render` needs
reels/<slug>/post.json {"title": 2-4 words, "caption": the Instagram text} and Cover.tsx.

fixes.json: {"12": "oʻzini", "13": "-"}  ("-" joins the token to the one before). `transcribe` / `cut` number the
tokens of the lecture, `text` the words of reel.json. Everything with lecture text stays in git-ignored folders.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import keypool
import policy
import run
import verify

REELS = run.ROOT / "video" / "src" / "reels"
ENV_FILE = run.ROOT / ".env"
TG_NAMES = ("TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID")
STUDIO = run.WORK / "studio"
SLUG = re.compile(r"^[a-z0-9][a-z0-9-]{1,40}$")


def check_slug(slug: str) -> str:
    if not SLUG.match(slug) or slug == "demo":
        sys.exit('slug: small letters, digits and "-" (not "demo")')
    return slug


def approval_hash(reel: dict) -> str:
    return hashlib.sha256(json.dumps([w["text"] for w in reel["words"]], ensure_ascii=False).encode()).hexdigest()


def is_approved(reel: dict) -> bool:
    return reel.get("approved") == approval_hash(reel)


def apply_fixes(words: list[dict], fixes: dict[str, str]) -> list[dict]:
    """Token texts replaced by number; timestamps stay where the transcription put them."""
    out = [dict(w) for w in words]
    for key, text in fixes.items():
        k = int(key)
        if not 0 <= k < len(out) or not str(text).strip():
            sys.exit(f"fixes: token {key} does not exist or its text is empty")
        out[k]["text"] = str(text).strip()
    for w in out:
        if w["text"] != "-":
            w["text"] = run._fix_apostrophe(w["text"])
    return out


def join_dashes(words: list[dict]) -> list[dict]:
    """A "-" token disappears; the word before it stays on screen for its time too."""
    out: list[dict] = []
    for w in words:
        if w["text"] != "-":
            out.append(w)
        elif out:
            out[-1]["endMs"] = w.get("endMs", out[-1].get("endMs"))
            out[-1]["highlight"] = bool(out[-1].get("highlight") or w.get("highlight"))
    return out


def clip_beats(words: list[dict], first: int, last: int) -> list[dict]:
    """Phrases of words[first..last] only, still pointing into the whole lecture."""
    beats = run.make_beats(words[first: last + 1])
    return [dict(b, w0=b["w0"] + first, w1=b["w1"] + first) for b in beats]


def stamp(reel: dict) -> dict:
    """Automatic mode approves the text itself; a reel cut with --review waits for `approve`."""
    reel.pop("approved", None)
    if not reel.get("review"):
        reel["approved"] = approval_hash(reel)
    return reel


def numbered(words: list[str], per_line: int = 8) -> str:
    return "\n".join("  ".join(f"{k}:{words[k]}" for k in range(i, min(i + per_line, len(words))))
                     for i in range(0, len(words), per_line))


def transcribe(a: argparse.Namespace) -> None:
    d = STUDIO / check_slug(a.slug)
    d.mkdir(parents=True, exist_ok=True)
    src = Path(a.source)
    if not src.is_file():
        if policy.is_blocked(a.source):
            sys.exit("this lecture is on the blocked list")
        src = run.WORK / a.source / "audio.mp3"
        if not src.is_file():
            sys.exit(f"no audio at {src} - fetch the stock first: python pipeline/stock.py pull 1")
    audio = d / "audio.mp3"
    span = (["-ss", str(a.start)] if a.start else []) + (["-to", str(a.end)] if a.end else [])
    run.sh("ffmpeg", "-y", "-loglevel", "error", *span, "-i", str(src), "-vn", "-ac", "1", "-b:a", "96k", str(audio))
    (d / "words.json").unlink(missing_ok=True)
    if os.environ.get("GROQ_API_KEY"):
        words = run.transcribe_groq(audio, d)
    else:
        run.CFG["local_whisper_model"] = a.model or run.CFG["local_whisper_model"]
        words = run.transcribe_local(audio)
    (d / "words.json").write_text(json.dumps(words, ensure_ascii=False))
    for b in run.make_beats(words):
        print(f"[{b['start']:7.2f}] " + "  ".join(f"{k}:{words[k]['text']}" for k in range(b["w0"], b["w1"] + 1)))
    print(f"studio: {len(words)} tokens -> {d / 'words.json'}")


def cut(a: argparse.Namespace) -> None:
    slug = check_slug(a.slug)
    d = STUDIO / slug
    words = json.loads((d / "words.json").read_text())
    words = apply_fixes(words, json.loads(Path(a.fixes).read_text()) if a.fixes else {})
    if not 0 <= a.first < a.last < len(words):
        sys.exit(f"--from / --to must lie in 0..{len(words) - 1}")
    for k in (int(x) for x in (a.key or "").split(",") if x):
        words[k]["key"] = True
    beats = clip_beats(words, a.first, a.last)
    clip = {"start_i": 0, "end_i": len(beats) - 1, "beats": [{"i": b["i"]} for b in beats]}
    run.WORK.joinpath(slug).mkdir(parents=True, exist_ok=True)
    voice_cut = run.cut_voice({"id": slug}, d / "audio.mp3", words, beats, clip, 1, spelling=False, hook=True)
    shown = [{k: w[k] for k in ("text", "startMs", "endMs", "highlight")}
             for b in voice_cut.out_beats for w in b["words"]]
    voice = f"clips/{voice_cut.clip_id}/voice.mp3"
    mp3 = run.PUBLIC / voice
    total = max(voice_cut.dur + voice_cut.outro, shown[-1]["endMs"] / 1000 + 1.6)
    run.end_on_silence(mp3, shown[-1]["endMs"] / 1000, total, tail=run.TAIL_S)
    reel = {"slug": slug, "durationS": round(total, 3), "channel": run.CFG.get("handle", "").lstrip("@"),
            "voice": voice, "voiceLufs": run._lufs(mp3), "words": shown, "scenes": [{"startWord": 0}]}
    if a.review:
        reel["review"] = True
    stamp(reel)
    out = REELS / slug
    out.mkdir(parents=True, exist_ok=True)
    (out / "reel.json").write_text(json.dumps(reel, ensure_ascii=False, indent=1))
    show(reel)


def show(reel: dict) -> None:
    print(f"\nSUBTITR ({reel['durationS']:.1f} s, {reel['voiceLufs']} LUFS):")
    print(" ".join(w["text"] for w in reel["words"]))
    print("\n" + numbered([w["text"] for w in reel["words"]]))


def load(slug: str) -> tuple[Path, dict]:
    path = REELS / check_slug(slug) / "reel.json"
    return path, json.loads(path.read_text())


def text(a: argparse.Namespace) -> None:
    path, reel = load(a.slug)
    reel["words"] = apply_fixes(reel["words"], json.loads(Path(a.fixes).read_text()))
    reel["words"] = join_dashes(reel["words"])
    stamp(reel)
    path.write_text(json.dumps(reel, ensure_ascii=False, indent=1))
    show(reel)


def approve(a: argparse.Namespace) -> None:
    path, reel = load(a.slug)
    reel["approved"] = approval_hash(reel)
    path.write_text(json.dumps(reel, ensure_ascii=False, indent=1))
    print("studio: subtitle text approved")


def telegram_env() -> dict[str, str]:
    """The two Telegram variables only, from the environment or else from .env. Never printed."""
    found = {}
    lines = ENV_FILE.read_text().splitlines() if ENV_FILE.is_file() else []
    for line in lines:
        name, sep, value = line.strip().removeprefix("export ").partition("=")
        if sep and name in TG_NAMES:
            found[name] = value.strip().strip("\"'")
    found.update({n: os.environ[n] for n in TG_NAMES if os.environ.get(n, "").strip()})
    return {n: v for n, v in found.items() if v}


def gemini_pool():
    """The Gemini keys for the audio check, from the environment or else from .env (only those names). Never printed."""
    found = {}
    for line in ENV_FILE.read_text().splitlines() if ENV_FILE.is_file() else []:
        name, sep, value = line.strip().removeprefix("export ").partition("=")
        if sep and name in keypool.ENV_NAMES:
            found[name] = value
    found.update({n: os.environ[n] for n in keypool.ENV_NAMES if os.environ.get(n, "").strip()})
    return keypool.GeminiKeyPool(keypool.collect_keys(found))


def check(a: argparse.Namespace) -> None:
    """Gemini hears the cut voice and corrects the spelling; a safe, confident answer approves the text."""
    path, reel = load(a.slug)
    pool = gemini_pool()
    if not pool:
        sys.exit("studio: verify: GEMINI_API_KEY <missing> (environment or .env) - the text stays unapproved")
    models = [run.CFG["gemini_text_model"], *keypool.MODEL_FALLBACKS]
    reel.pop("approved", None)
    got = verify.verify_transcript(run.PUBLIC / reel["voice"], [w["text"] for w in reel["words"]],
                                   verify.gemini_asker(pool, models))
    for word, text in zip(reel["words"], got["words"]):
        word["text"] = text if text == "-" else run._fix_apostrophe(text)
    reel["words"] = join_dashes(reel["words"])
    if got["auto"]:
        reel["approved"] = approval_hash(reel)
    path.write_text(json.dumps(reel, ensure_ascii=False, indent=1))
    report = STUDIO / a.slug / "verify.json"
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text(json.dumps(got, ensure_ascii=False, indent=1))
    show(reel)
    print(f"studio: verify: confidence {got['confidence']}, {len(got['fixes'])} fixes, "
          f"{len(got['rejected'])} refused, {len(got['doubts'])} doubts -> "
          f"{'APPROVED' if got['auto'] else 'NOT approved'} ({report})")
    if not got["auto"]:
        sys.exit(2)


def load_post(slug: str) -> dict:
    """The cover title and the Instagram caption, checked before any rendering starts."""
    d = REELS / slug
    if not (d / "post.json").is_file() or not (d / "Cover.tsx").is_file():
        sys.exit(f"studio: write {d / 'post.json'} and {d / 'Cover.tsx'} first")
    post = json.loads((d / "post.json").read_text())
    title, caption = str(post.get("title", "")).strip(), str(post.get("caption", "")).strip()
    if not 2 <= len(title.split()) <= 4:
        sys.exit("studio: post.json title must be 2-4 words")
    if not caption or len(caption) > 2200 or not 4 <= len(re.findall(r"#\w+", caption)) <= 5:
        sys.exit("studio: post.json caption: 1..2200 characters with 4-5 hashtags")
    return {"title": title, "caption": caption}


def send_telegram(video: Path, cover: Path, caption_file: Path, label: str) -> bool:
    """Best effort: the render is already done, so a missing key or a failed upload only warns."""
    env = telegram_env()
    if "TELEGRAM_BOT_TOKEN" not in env:
        print("studio: OGOHLANTIRISH - Telegram'ga yuborilmadi: TELEGRAM_BOT_TOKEN <missing> (muhit yoki .env)")
        return False
    try:
        r = subprocess.run([sys.executable, str(run.ROOT / "pipeline" / "tg_send.py"), "--package", str(video), str(cover),
                            str(caption_file), label],
                           env={**os.environ, **env}, timeout=600)
        ok = r.returncode == 0
    except (OSError, subprocess.SubprocessError) as e:
        print(f"studio: telegram: {type(e).__name__}")  # no message: it could quote the command's environment
        ok = False
    if not ok:
        print("studio: OGOHLANTIRISH - Telegram'ga to'liq yuborilmadi (TELEGRAM_CHAT_ID va botni tekshiring); "
              "fayllar tayyor")
    return ok


def render(a: argparse.Namespace) -> None:
    _, reel = load(a.slug)
    if not is_approved(reel):
        sys.exit("studio: the subtitle text is not approved (--review, or reel.json edited since): `approve` it first")
    if not (REELS / a.slug / "index.tsx").is_file():
        sys.exit(f"studio: write the scenes and {REELS / a.slug / 'index.tsx'} first")
    post = load_post(a.slug)
    video = run.ROOT / "video"
    subprocess.run(["node", "scripts/check_svg_bounds.mjs", f"src/reels/{a.slug}"], cwd=video, check=True)
    subprocess.run(["npx", "tsc", "--noEmit"], cwd=video, check=True)
    # x264 "veryfast" at CRF 18 and the Metal GL backend: quick on Apple Silicon (hardware encoding ignores CRF)
    subprocess.run(["npx", "remotion", "render", "src/studio/index.tsx", a.slug, f"out/{a.slug}.mp4", "--crf=18",
                    "--x264-preset=veryfast", "--gl=angle"], cwd=video, check=True)
    out = video / "out" / f"{a.slug}.mp4"
    extra = video / "out" / a.slug
    extra.mkdir(parents=True, exist_ok=True)
    cover, caption_file = extra / "cover.png", extra / "caption.txt"
    subprocess.run(["npx", "remotion", "still", "src/studio/index.tsx", f"cover-{a.slug}", str(cover), "--gl=angle"],
                   cwd=video, check=True)
    caption_file.write_text(post["caption"] + "\n")
    print(f"studio: {out}\nstudio: {cover}\nstudio: {caption_file}")
    if not a.no_send:
        send_telegram(out, cover, caption_file, f"{a.slug} · {reel['durationS']:.0f} s · ko'rib chiqing")


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="command", required=True)
    t = sub.add_parser("transcribe")
    t.add_argument("source")
    t.add_argument("--slug", required=True)
    t.add_argument("--model")
    t.add_argument("--start", type=float)
    t.add_argument("--end", type=float)
    c = sub.add_parser("cut")
    c.add_argument("slug")
    c.add_argument("--from", dest="first", type=int, required=True)
    c.add_argument("--to", dest="last", type=int, required=True)
    c.add_argument("--fixes")
    c.add_argument("--key")
    c.add_argument("--review", action="store_true", help="stop for a manual text check before `render`")
    x = sub.add_parser("text")
    x.add_argument("slug")
    x.add_argument("--fixes", required=True)
    sub.add_parser("approve").add_argument("slug")
    sub.add_parser("verify").add_argument("slug")
    r = sub.add_parser("render")
    r.add_argument("slug")
    r.add_argument("--no-send", action="store_true", help="do not send the finished video to Telegram")
    a = ap.parse_args(argv)
    {"transcribe": transcribe, "cut": cut, "text": text, "approve": approve, "verify": check, "render": render}[a.command](a)


if __name__ == "__main__":
    main()
