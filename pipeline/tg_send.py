"""Send every finished reel to Telegram for review: an album of its illustrations, then the video.

Env: TELEGRAM_BOT_TOKEN (required), TELEGRAM_CHAT_ID (optional – taken from the last /start
message to the bot when missing).  Usage: python pipeline/tg_send.py video/out
"""
import json
import os
import subprocess
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
API = f"https://api.telegram.org/bot{TOKEN}"
LIMIT = 48 * 1024 * 1024  # bot API upload limit is 50 MB


def call(method: str, *args: str) -> dict:
    # the URL carries the token: hand it to curl on stdin (-K -), never on the command line
    r = subprocess.run(["curl", "-sS", "-K", "-", *args], input=f'url = "{API}/{method}"\n', capture_output=True,
                       text=True)
    try:
        data = json.loads(r.stdout)
    except json.JSONDecodeError:
        data = {"ok": False, "description": r.stdout[:200] or r.stderr[:200]}
    if not data.get("ok"):
        print(f"telegram {method}: {data.get('description')}", flush=True)
    return data


def chat_id() -> str:
    cid = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
    if cid:
        return cid
    data = call("getUpdates")  # fails with "Conflict" when the bot has a webhook (used by another app)
    ups = data.get("result", [])
    for u in reversed(ups):
        msg = u.get("message") or u.get("my_chat_member") or {}
        if msg.get("chat", {}).get("id"):
            return str(msg["chat"]["id"])
    sys.exit("::warning::Telegram chat topilmadi: botga Telegram'da /start yuboring (yoki TELEGRAM_CHAT_ID secret qo'ying).")


def small_copy(video: Path) -> Path:
    if video.stat().st_size <= LIMIT:
        return video
    out = video.with_name(video.stem + "_tg.mp4")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(video), "-c:v", "libx264", "-crf", "28",
                    "-preset", "veryfast", "-vf", "scale=720:-2", "-c:a", "aac", "-b:a", "96k", str(out)], check=True)
    return out


def main() -> None:
    if not TOKEN:
        sys.exit(0)
    cid = chat_id()
    if len(sys.argv) > 2 and sys.argv[1] == "--text":
        call("sendMessage", "-F", f"chat_id={cid}", "-F", f"text={sys.argv[2]}")
        return
    if len(sys.argv) > 2 and sys.argv[1] == "--album":  # smoke-test output: pictures + clips of a folder
        d = Path(sys.argv[2])
        pics = sorted(d.glob("b*.jpg"))[:10]
        media = [{"type": "photo", "media": f"attach://p{k}"} for k in range(len(pics))]
        if media:
            media[0]["caption"] = sys.argv[3] if len(sys.argv) > 3 else "Kaggle sinovi"
            call("sendMediaGroup", "-F", f"chat_id={cid}", "-F", f"media={json.dumps(media)}",
                 *[x for k, p in enumerate(pics) for x in ("-F", f"p{k}=@{p}")])
        for v in sorted(d.rglob("*.mp4")):
            call("sendVideo", "-F", f"chat_id={cid}", "-F", f"video=@{small_copy(v)}", "-F", f"caption={v.name}")
        return
    if len(sys.argv) > 4 and sys.argv[1] == "--package":  # video, cover.png, caption.txt (+ a line for the video)
        video, cover, text = Path(sys.argv[2]), Path(sys.argv[3]), Path(sys.argv[4]).read_text().strip()
        label = sys.argv[5] if len(sys.argv) > 5 else video.stem
        sent = {
            "video": call("sendVideo", "-F", f"chat_id={cid}", "-F", f"video=@{small_copy(video)}",
                          "--form-string", f"caption={label}", "-F", "supports_streaming=true"),
            # as a document too: Telegram recompresses photos, Instagram wants the full-quality file
            "cover": call("sendPhoto", "-F", f"chat_id={cid}", "-F", f"photo=@{cover}"),
            "cover_file": call("sendDocument", "-F", f"chat_id={cid}", "-F", f"document=@{cover}"),
            "caption": call("sendMessage", "-F", f"chat_id={cid}", "--form-string", f"text={text}"),
        }
        print("telegram: " + " ".join(f"{k}={bool(r.get('ok'))}" for k, r in sent.items()), flush=True)
        if not all(r.get("ok") for r in sent.values()):
            sys.exit(1)
        return
    if len(sys.argv) > 2 and sys.argv[1] == "--video":
        v = Path(sys.argv[2])
        cap = sys.argv[3] if len(sys.argv) > 3 else "Sinov: oxirgi reel"
        r = call("sendVideo", "-F", f"chat_id={cid}", "-F", f"video=@{small_copy(v)}", "-F", f"caption={cap}",
                 "-F", "supports_streaming=true")
        ok = bool(r.get("ok"))
        print(f"telegram: {v.name} ({v.stat().st_size} B) -> ok={ok} message_id={(r.get('result') or {}).get('message_id')}",
              flush=True)
        if not ok:
            sys.exit(1)
        return
    out_dir = Path(sys.argv[1] if len(sys.argv) > 1 else ROOT / "video" / "out")
    for video in sorted(out_dir.glob("*.mp4")):
        if video.stem.endswith("_tg"):
            continue
        meta = json.loads(video.with_suffix(".json").read_text()).get("_meta", {})
        clip_dir = ROOT / "video" / "public" / "clips" / video.stem
        import re as _re
        stills = sorted(p for p in clip_dir.glob("b*.jpg") if _re.fullmatch(r"b\d{3}\.jpg", p.name))
        # albums of up to 10 illustrations
        for start in range(0, len(stills), 10):
            chunk = stills[start:start + 10]
            media, files = [], []
            for k, p in enumerate(chunk):
                media.append({"type": "photo", "media": f"attach://p{k}",
                              **({"caption": f"{video.stem}: rasmlar {start + 1}-{start + len(chunk)} / {len(stills)}"}
                                 if k == 0 else {})})
                files += ["-F", f"p{k}=@{p}"]
            call("sendMediaGroup", "-F", f"chat_id={cid}", "-F", f"media={json.dumps(media)}", *files)
        cover = video.with_name(video.stem + "_cover.jpg")
        if cover.exists():  # as a document too, so Instagram gets the full-quality file
            call("sendPhoto", "-F", f"chat_id={cid}", "-F", f"photo=@{cover}", "-F", "caption=Setka uchun muqova")
            call("sendDocument", "-F", f"chat_id={cid}", "-F", f"document=@{cover}")
        head = (f"{video.stem} · Blueprint" if meta.get("composition") == "BlueprintReel"
                else f"{video.stem} · Hybrid Bashar 2.5D (style v{meta.get('style_v', '?')})")
        if meta.get("shot_mix"):
            head += f"\nSahnalar: {meta['shot_mix']}"
        cap = (head + "\n\n" + meta.get("caption", "")
               + ("\n\nManba: " + meta["source"] if meta.get("source") else ""))[:1000]
        r = call("sendVideo", "-F", f"chat_id={cid}", "-F", f"video=@{small_copy(video)}", "-F", f"caption={cap}",
                 "-F", "supports_streaming=true")
        print(f"telegram: {video.name} + {len(stills)} ta rasm -> ok={bool(r.get('ok'))} "
              f"message_id={(r.get('result') or {}).get('message_id')}", flush=True)


if __name__ == "__main__":
    main()
