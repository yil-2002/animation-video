"""Collect what the user sent to the bot (texts, links, photos, files) into inbox/, without consuming updates.
Only messages from TELEGRAM_CHAT_ID are kept."""
import json
import os
import subprocess
import sys
from pathlib import Path

TOKEN = os.environ["TELEGRAM_BOT_TOKEN"].strip()
CHAT = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
API = f"https://api.telegram.org/bot{TOKEN}"
OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "inbox")
OUT.mkdir(parents=True, exist_ok=True)


def get(method: str, **params) -> dict:
    args = [x for k, v in params.items() for x in ("--data-urlencode", f"{k}={v}")]
    r = subprocess.run(["curl", "-sS", f"{API}/{method}", *args], capture_output=True, text=True)
    return json.loads(r.stdout or "{}")


def download(file_id: str, name: str) -> str | None:
    info = get("getFile", file_id=file_id)
    path = info.get("result", {}).get("file_path")
    if not path:
        return None
    dest = OUT / name
    subprocess.run(["curl", "-sS", "-o", str(dest), f"https://api.telegram.org/file/bot{TOKEN}/{path}"], check=False)
    return dest.name


data = get("getUpdates", limit=100, timeout=0)
if not data.get("ok"):
    print("getUpdates:", data.get("description"))  # e.g. a webhook is set for this bot
    sys.exit(1)
items = []
for u in data["result"]:
    m = u.get("message") or u.get("channel_post") or {}
    if not m or (CHAT and str(m.get("chat", {}).get("id")) != CHAT):
        continue
    it = {"id": m["message_id"], "date": m.get("date"),
          "text": m.get("text") or m.get("caption") or "",
          "links": [e.get("url") for e in (m.get("entities") or []) + (m.get("caption_entities") or []) if e.get("url")],
          "forward": (m.get("forward_origin") or {}).get("chat", {}).get("title", "")}
    if m.get("photo"):
        it["file"] = download(m["photo"][-1]["file_id"], f"{m['message_id']}.jpg")
    elif m.get("document"):
        it["file"] = download(m["document"]["file_id"], f"{m['message_id']}_{m['document'].get('file_name', 'doc')}")
    items.append(it)
(OUT / "messages.json").write_text(json.dumps(items, ensure_ascii=False, indent=1))
print(f"inbox: {len(items)} messages, {sum(1 for i in items if i.get('file'))} files")
