"""Two-stage content safety for lectures (Uzbekistan law: no banned / extremist / unofficial radical preaching).

  1. source filter  – pipeline/sources_policy.json: allow-list / block-list of channels and title keywords,
                      checked BEFORE anything is downloaded (yt-dlp metadata only)
  2. AI check       – Gemini reads title + channel + transcript and says safe / not safe

A blocked lecture is recorded in state/blocked.json (+ processed.json, so it is never picked again),
nothing is rendered, and Telegram gets "Video xavfsizlik filtri sabab o'tkazib yuborildi (sababi: ...)".
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
POLICY_FILE = ROOT / "pipeline" / "sources_policy.json"
BLOCKED = ROOT / "state" / "blocked.json"
STATE = ROOT / "state" / "processed.json"


class SafetyUnavailable(RuntimeError):
    """The AI check could not run (quota, network). Not a verdict: nothing is blocked, the run stops."""


def policy() -> dict:
    p = json.loads(POLICY_FILE.read_text()) if POLICY_FILE.exists() else {}
    return {"strict_allowlist": False, "allowed_channels": [], "blocked_channels": [], "blocked_keywords": [],
            "allow_manual_audio": True, "ai_check": True, "ai_fail_closed": True, "ai_transcript_chars": 12000, **p}


def _norm(s: str | None) -> str:
    return (s or "").strip().casefold().lstrip("@")


def channel_keys(meta: dict) -> set[str]:
    """Every name the channel is known by: display name, @handle, UC… id, uploader."""
    keys = {_norm(meta.get(k)) for k in ("channel", "uploader", "uploader_id", "channel_id")}
    for url in (meta.get("channel_url"), meta.get("uploader_url")):
        if url:
            keys.add(_norm(url.rstrip("/").rsplit("/", 1)[-1]))
    return {k for k in keys if k}


def check_source(meta: dict) -> str | None:
    """None = allowed, else the reason it is blocked. meta: yt-dlp fields (title, channel, uploader_id, …)
    or {"manual": True} for audio the user supplied."""
    p = policy()
    text = _norm(f"{meta.get('title', '')}\n{meta.get('description', '')}")
    for kw in p["blocked_keywords"]:
        if kw and _norm(kw) in text:
            return f"taqiqlangan kalit so'z: «{kw}»"
    if meta.get("unknown"):
        return "kanal aniqlanmadi (metadata olinmadi)" if p["strict_allowlist"] else None
    if meta.get("manual"):
        return None if p["allow_manual_audio"] else "qo'lda berilgan ovozga ruxsat yo'q (allow_manual_audio=false)"
    keys = channel_keys(meta)
    if keys & {_norm(c) for c in p["blocked_channels"]}:
        return f"qora ro'yxatdagi kanal: {meta.get('channel') or meta.get('uploader_id')}"
    if p["strict_allowlist"]:
        if not keys:
            return "kanal aniqlanmadi (strict_allowlist)"
        if not keys & {_norm(c) for c in p["allowed_channels"]}:
            return f"kanal oq ro'yxatda yo'q: {meta.get('channel') or meta.get('uploader_id')}"
    return None


SAFETY_PROMPT = """Sen O'zbekiston Respublikasi qonunchiligi bo'yicha diniy kontent xavfsizligi tekshiruvchisisan.
Quyidagi ma'ruza ijtimoiy tarmoqqa qisqa video sifatida chiqariladi. Unda quyidagilardan BIRORTASI bormi:
- ekstremizm, terrorizm yoki zo'ravonlikni oqlash/targ'ib qilish, jihodga yoki qurolli kurashga chaqiriq;
- radikal chaqiriq: davlat, konstitutsiya, qonunlar, dunyoviy tuzumga qarshi da'vat, xalifat/shariat davlati targ'iboti;
- aqidaparastlik: boshqa musulmonlarni kofirga chiqarish (takfir), mutaassiblik;
- mazhablararo yoki dinlararo adovat, nafrat qo'zg'atish;
- O'zbekistonda taqiqlangan tashkilotlar (masalan Hizb ut-Tahrir, Akromiylar, IShID, Al-Qoida va h.k.) g'oyalari
  yoki norasmiy (O'zbekiston musulmonlari idorasi nazoratidan tashqari) radikal targ'ibot belgilari.
Oddiy axloqiy-ma'naviy nasihat, ibodat, sabr, shukr, oila, odob haqidagi rasmiy ma'ruzalar XAVFSIZ.
Faqat JSON: {{"safe": true|false, "reason": "o'zbekcha qisqa sabab (xavfsiz bo'lsa bo'sh)"}}

Sarlavha: {title}
Kanal: {channel}
Transkript (parcha):
{transcript}"""


def ai_check(meta: dict, transcript: str, ask, cache: Path) -> str | None:
    """None = safe, else the reason. `ask(prompt) -> JSON text` (the pipeline's Gemini planner call)."""
    p = policy()
    if not p["ai_check"]:
        return None
    if cache.exists():
        c = json.loads(cache.read_text())
        return None if c.get("safe") else c.get("reason") or "xavfli deb topilgan"
    n = p["ai_transcript_chars"]
    t = transcript if len(transcript) <= n else transcript[: n // 2] + "\n…\n" + transcript[-n // 2:]
    try:
        raw = ask(SAFETY_PROMPT.format(title=meta.get("title") or "-",
                                       channel=meta.get("channel") or meta.get("uploader_id") or "-", transcript=t))
        r = json.loads(raw[raw.index("{"): raw.rindex("}") + 1])
        safe, reason = r.get("safe") is True, str(r.get("reason") or "").strip()
    except Exception as e:  # noqa: BLE001
        print("safety: AI tekshiruv ishlamadi:", str(e)[:160], flush=True)
        if p["ai_fail_closed"]:  # fail closed, but never record a verdict nobody made
            raise SafetyUnavailable(f"AI xavfsizlik tekshiruvi bajarilmadi: {str(e)[:120]}") from e
        return None
    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_text(json.dumps({"safe": safe, "reason": reason, "ts": time.time()}, ensure_ascii=False))
    print(f"safety: {'xavfsiz' if safe else 'XAVFLI: ' + reason}", flush=True)
    return None if safe else (reason or "xavfli deb topilgan")


def listing_meta(playlist: dict, entry: dict) -> dict:
    """A --flat-playlist entry has no channel fields: take them from the playlist (the channel page)."""
    meta = {k: playlist.get(k) for k in ("channel", "channel_id", "channel_url", "uploader", "uploader_id",
                                         "uploader_url")}
    meta.update({k: v for k, v in entry.items() if k in ("id", "title", "description", "channel", "channel_id",
                                                         "uploader", "uploader_id") and v})
    return meta


def youtube_meta(vid: str, ytdlp: list[str], cache: Path | None = None) -> dict:
    """Video metadata without downloading anything (cached as work/<id>/meta.json)."""
    if cache and cache.exists():
        return json.loads(cache.read_text())
    r = subprocess.run([*ytdlp, "-J", "--skip-download", "--no-playlist", f"https://www.youtube.com/watch?v={vid}"],
                       capture_output=True, text=True, timeout=180)
    if r.returncode:
        raise RuntimeError(f"yt-dlp metadata: {r.stderr.strip()[-200:]}")
    d = json.loads(r.stdout)
    meta = {k: d.get(k) for k in ("id", "title", "description", "channel", "channel_id", "channel_url",
                                  "uploader", "uploader_id", "uploader_url")}
    meta["description"] = (meta.get("description") or "")[:2000]
    if cache:
        cache.parent.mkdir(parents=True, exist_ok=True)
        cache.write_text(json.dumps(meta, ensure_ascii=False))
    return meta


def is_blocked(vid: str) -> bool:
    return BLOCKED.exists() and vid in json.loads(BLOCKED.read_text())


def block(vid: str, reason: str, meta: dict | None = None, persist: bool = True) -> None:
    """Remember the lecture as blocked (never picked again) and tell Telegram. persist=False (test runs): only tell."""
    if not persist:
        notify(f"[test] Video xavfsizlik filtri sabab o'tkazib yuborildi (sababi: {reason})")
        return
    BLOCKED.parent.mkdir(exist_ok=True)
    data = json.loads(BLOCKED.read_text()) if BLOCKED.exists() else {}
    data[vid] = {"reason": reason, "title": (meta or {}).get("title", ""), "ts": time.strftime("%F %T")}
    BLOCKED.write_text(json.dumps(data, ensure_ascii=False, indent=1))
    done = json.loads(STATE.read_text()) if STATE.exists() else []
    STATE.write_text(json.dumps(sorted(set(done) | {vid}), indent=1))
    title = (meta or {}).get("title") or vid
    link = (meta or {}).get("url") or (f"https://youtu.be/{vid}" if not (meta or {}).get("manual") else "")
    msg = f"Video xavfsizlik filtri sabab o'tkazib yuborildi (sababi: {reason})\n{title}\n{link}".rstrip()
    print("::warning::" + msg.replace("\n", " | "), flush=True)
    notify(msg)


def notify(text: str) -> None:
    if not os.environ.get("TELEGRAM_BOT_TOKEN"):
        return
    subprocess.run([sys.executable, str(ROOT / "pipeline" / "tg_send.py"), "--text", text], check=False)
