"""Lecture audio stock: download many lectures in one go (cookies optional: IPv4 + PO token),
so daily reels don't need YouTube at all. Lectures on dealing with people, patience, peace of mind and
everyday relationships are stocked (and so turned into reels) first.

  python pipeline/stock.py fill     # top the stock up to CFG['stock_target'] lectures
  python pipeline/stock.py count    # print how many unprocessed lectures are stocked
"""
import json
import os
import re
import shutil
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from run import CFG, STATE, WORK, YtdlpError, ytdlp_run  # noqa: E402

STOCK = WORK / "stock.json"  # ordered list of lecture ids (best topic first, then newest)
FAIL: list[str] = []  # the exact yt-dlp reason of a failed fill (Telegram alert)

# the topics viewers share in DMs (the best reels: "Og'ir odamlar bilan muloqot", "Sinovlar ortidagi yaxshilik")
TOPICS = (r"muomala|munosabat|odamlar|og[ʻ'`‘’]?ir odam|yomon odam|qo[ʻ'`‘’]?shni|do[ʻ'`‘’]?st|oila|er[- ]xotin|"
          r"ota[- ]ona|farzand|qarindosh|kechir|xafa|g[ʻ'`‘’]?azab|jahl|sabr|xotirjam|tinch|qalb|ko[ʻ'`‘’]?ngil|"
          r"sinov|musibat|qayg[ʻ'`‘’]?u|g[ʻ'`‘’]?am|tashvish|stress|umid|shukr|tavakkul|hasad|g[ʻ'`‘’]?iybat|"
          r"xulq|axloq|odob|mehr|yaxshilik")


_CYR = dict(zip("абвгдеёжзийклмнопрстуфхцчшщъыьэюяўқғҳ",
                ["a", "b", "v", "g", "d", "e", "yo", "j", "z", "i", "y", "k", "l", "m", "n", "o", "p", "r", "s", "t",
                 "u", "f", "x", "ts", "ch", "sh", "sh", "'", "i", "", "e", "yu", "ya", "o'", "q", "g'", "h"]))


def _latin(t: str) -> str:
    """The channel writes its titles in Uzbek Cyrillic capitals (ШУКР МАНЗИЛАТИ): match them as Latin."""
    return "".join(_CYR.get(c, c) for c in t.lower())


def topic_score(meta: dict) -> int:
    """How many of the DM-share topic words the lecture title / description mention (title counts double)."""
    title = _latin(meta.get("title") or "")
    desc = _latin(meta.get("description") or "")[:600]
    return 2 * len(re.findall(TOPICS, title)) + min(2, len(re.findall(TOPICS, desc)))


def processed() -> set[str]:
    return set(json.loads(STATE.read_text())) if STATE.exists() else set()


def stocked() -> list[str]:
    ids = json.loads(STOCK.read_text()) if STOCK.exists() else []
    done = processed()
    return [i for i in ids if i not in done and (WORK / i / "audio.mp3").exists()]


def cleanup() -> None:
    """Drop audio of lectures already turned into reels (keep the newest one for test runs)."""
    done = processed()
    old = sorted((p for p in WORK.iterdir() if p.is_dir() and p.name in done), key=lambda p: p.stat().st_mtime)
    for p in old[:-1]:
        shutil.rmtree(p, ignore_errors=True)


def fill() -> int:
    WORK.mkdir(parents=True, exist_ok=True)
    cleanup()
    have = stocked()
    target = CFG.get("stock_target", 30)
    print(f"stock: {len(have)} ta ma'ruza bor, maqsad {target}", flush=True)
    if len(have) >= target:
        return len(have)
    import policy

    try:
        pl = json.loads(ytdlp_run("--flat-playlist", "-J", "--playlist-end", str(CFG.get("stock_lookback", 120)),
                                  CFG["source_url"]))
    except YtdlpError as e:
        FAIL.append(f"kanal ro'yxati: {e.reason}")
        return len(have)
    entries = [e for e in pl.get("entries", []) if (e.get("duration") or 9999) > 5 * 60]
    done = processed()
    order, metas = [], {}
    for e in entries:
        if e["id"] in done or policy.is_blocked(e["id"]):
            continue
        meta = policy.listing_meta(pl, e)
        if (why := policy.check_source(meta)):  # source filter: never downloaded
            policy.block(e["id"], why, meta)
            continue
        order.append(e["id"])
        metas[e["id"]] = meta
    # interpersonal / patience / peace-of-mind lectures first, channel order (newest first) within a score
    pos = {v: i for i, v in enumerate(order)}
    order.sort(key=lambda v: (-topic_score(metas[v]), pos[v]))
    print("stock: mavzu tartibi:", ", ".join(f"{v}({topic_score(metas[v])})" for v in order[:10]), flush=True)
    for vid in order:
        if len(have) >= target:
            break
        if vid in have:
            continue
        d = WORK / vid
        d.mkdir(exist_ok=True)
        (d / "meta.json").write_text(json.dumps(metas[vid], ensure_ascii=False))
        try:
            ytdlp_run("-f", "bestaudio/best", "-x", "--audio-format", "mp3", "--audio-quality", "7",
                      "-o", str(d / "audio.%(ext)s"), f"https://www.youtube.com/watch?v={vid}")
        except YtdlpError as e:
            shutil.rmtree(d, ignore_errors=True)
            print(f"stock: {vid} yuklanmadi, to'xtatildi: {e.reason}", flush=True)
            FAIL.append(f"{vid}: {e.reason}")
            break  # most likely the bot wall – keep what we already have
        have.append(vid)
        print(f"stock: +{vid} ({len(have)}/{target})", flush=True)
        time.sleep(5)
    # keep the topic order for the ones we hold
    rank = {v: i for i, v in enumerate(order)}
    have.sort(key=lambda v: rank.get(v, 10**6))
    STOCK.write_text(json.dumps(have, indent=1))
    return len(have)


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "count"
    n = fill() if cmd == "fill" else len(stocked())
    print(f"stock: {n}")
    out = Path(os.environ.get("GITHUB_OUTPUT", "/dev/null"))
    with out.open("a") as f:
        f.write(f"count={n}\n")
        if FAIL:  # one line, no secrets: yt-dlp's own ERROR text
            f.write("reason=" + " | ".join(FAIL)[:500].replace("\n", " ") + "\n")
