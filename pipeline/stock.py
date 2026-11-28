"""Lecture audio stock: download many lectures in one go while cookies are fresh,
so daily reels don't need YouTube at all.

  python pipeline/stock.py fill     # top the stock up to CFG['stock_target'] lectures
  python pipeline/stock.py count    # print how many unprocessed lectures are stocked
"""
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from run import CFG, STATE, WORK, sh, ytdlp  # noqa: E402

STOCK = WORK / "stock.json"  # ordered list of lecture ids (newest first)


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

    pl = json.loads(sh(*ytdlp(), "--flat-playlist", "-J", "--playlist-end", str(CFG.get("stock_lookback", 120)),
                       CFG["source_url"]))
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
    for vid in order:
        if len(have) >= target:
            break
        if vid in have:
            continue
        d = WORK / vid
        d.mkdir(exist_ok=True)
        (d / "meta.json").write_text(json.dumps(metas[vid], ensure_ascii=False))
        try:
            sh(*ytdlp(), "-f", "bestaudio/best", "-x", "--audio-format", "mp3", "--audio-quality", "7",
               "-o", str(d / "audio.%(ext)s"), f"https://www.youtube.com/watch?v={vid}")
        except subprocess.CalledProcessError:
            shutil.rmtree(d, ignore_errors=True)
            print(f"stock: {vid} yuklanmadi, to'xtatildi", flush=True)
            break  # most likely the bot wall – keep what we already have
        have.append(vid)
        print(f"stock: +{vid} ({len(have)}/{target})", flush=True)
        time.sleep(5)
    # keep channel order (newest first) for the ones we hold
    rank = {v: i for i, v in enumerate(order)}
    have.sort(key=lambda v: rank.get(v, 10**6))
    STOCK.write_text(json.dumps(have, indent=1))
    return len(have)


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "count"
    n = fill() if cmd == "fill" else len(stocked())
    print(f"stock: {n}")
    out = Path(__import__("os").environ.get("GITHUB_OUTPUT", "/dev/null"))
    with out.open("a") as f:
        f.write(f"count={n}\n")
