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
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from run import CFG, ROOT, STATE, WORK, YtdlpError, ytdlp_run  # noqa: E402

STOCK = WORK / "stock.json"  # ordered list of lecture ids (best topic first, then newest)
# 2026-12: GitHub's IPs hit YouTube's bot wall, so the Mac (home IP, no cookies) downloads the lectures, seals
# them with VAULT_KEY (scripts/vault.sh seal) into the public GitHub release RELEASE, and lists them here – in
# the vault, so lecture ids / titles stay private. CI pulls the next ones from the release (stock.py pull).
MAC_STOCK = ROOT / "state" / "stock.json"  # [{"id", "asset", "title", "topic", "meta", "added"}], best first
RELEASE = "lecture-stock"
VAULT_SH = ROOT / "scripts" / "vault.sh"
FAIL: list[str] = []  # the exact yt-dlp reason of a failed fill (Telegram alert)

_CYR = dict(zip("абвгдеёжзийклмнопрстуфхцчшщъыьэюяўқғҳ",
                ["a", "b", "v", "g", "d", "e", "yo", "j", "z", "i", "y", "k", "l", "m", "n", "o", "p", "r", "s", "t",
                 "u", "f", "x", "ts", "ch", "sh", "sh", "'", "i", "", "e", "yu", "ya", "o'", "q", "g'", "h"]))


def _latin(t: str) -> str:
    """The channel writes its titles in Uzbek Cyrillic capitals (ШУКР МАНЗИЛАТИ): match them as Latin."""
    return "".join(_CYR.get(c, c) for c in t.lower())


# the 4 viral pillars (DM-shared reels: "Og'ir odamlar bilan muloqot" 26.7k, the dark 2D reel 35.2k):
# the channel's titles are Cyrillic series names, so the description (fetched per lecture) counts too
_A = "[ʻ'`‘’]?"
PILLARS = {
    1: rf"muomala|munosabat|og{_A}ir odam|yomon odam|odamlar|zaharli|hasad|g{_A}iybat|tuhmat|adovat|dushman|zulm|"
       rf"ozor|haqorat|xafa|kechir|g{_A}azab|jahl|qo{_A}shni|do{_A}st|sherik|xiyonat|munofiq",
    2: rf"sinov|sabr|musibat|balo|qiyinchilik|hikmat|qazo|qadar|taqdir|imtihon|kasal|bemor|yo{_A}qot|g{_A}am|"
       rf"qayg{_A}u|tashvish|umid|tavakkul|mashaqqat",
    3: rf"xotirjam|tinch|qalb|ko{_A}ngil|shukr|nafs|poklash|ixlos|rizo|qanoat|zikr|muroqaba|sakina|halovat|"
       rf"ruhiy|vijdon|tavba|iyso?r|saxovat",
    4: rf"oila|er[- ]?xotin|ota[- ]?ona|farzand|qarindosh|silai rahm|mas{_A}uliyat|omonat|haqq?i|qarz|qimor|"
       rf"oqibat|hisob|qiyomat|umr|yoshlik|halol|harom|ichkilik|giyohvand|ajrim|nikoh",
}
# lexical / theoretical lessons rank last ("Ихтикор нима?", the names-of-Allah lesson series)
THEORY = r"\bnima\s*\?|ta{_A}rif|lug{_A}aviy|ma{_A}nosi|asma[- ]?ul|husn[ao]|al-jabbar|as-salaam|\bdars\b".replace("{_A}", _A)


def topic_pillars(meta: dict) -> dict[int, int]:
    """Hits per viral pillar in the title (x2) and the description."""
    title = _latin(meta.get("title") or "")
    desc = _latin(" ".join([meta.get("description") or "", " ".join(meta.get("tags") or [])]))[:1500]
    return {k: 2 * len(re.findall(rx, title)) + min(3, len(re.findall(rx, desc))) for k, rx in PILLARS.items()}


def topic_score(meta: dict) -> int:
    """Viral-pillar score of a lecture: its best pillar plus a little for the others; theory lessons -3."""
    hits = topic_pillars(meta)
    best = max(hits.values()) if hits else 0
    sc = best + min(2, sum(hits.values()) - best)
    if re.search(THEORY, _latin(meta.get("title") or "")):
        sc -= 3
    return sc


def topic_pillar(meta: dict) -> int:
    hits = topic_pillars(meta)
    k = max(hits, key=hits.get) if hits else 0
    return k if hits.get(k) else 0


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


# ------------------------------------------------------------------ Mac stock (sealed release assets)
def full_meta(vid: str) -> dict:
    """Title, description and tags of one lecture (yt-dlp metadata, no download; cached in work/_meta)."""
    cache = WORK / "_meta" / f"{vid}.json"
    if cache.exists():
        return json.loads(cache.read_text())
    try:
        d = json.loads(ytdlp_run("-J", "--skip-download", "--no-playlist", f"https://www.youtube.com/watch?v={vid}"))
    except (YtdlpError, ValueError) as e:
        print(f"stock(mac): {vid} metadata olinmadi: {str(e)[:120]}", flush=True)
        return {}
    meta = {"title": d.get("title") or "", "description": (d.get("description") or "")[:2000],
            "tags": (d.get("tags") or [])[:30]}
    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_text(json.dumps(meta, ensure_ascii=False))
    return meta


def mac_list() -> list[dict]:
    return json.loads(MAC_STOCK.read_text()) if MAC_STOCK.exists() else []


def mac_save(entries: list[dict]) -> None:
    MAC_STOCK.parent.mkdir(parents=True, exist_ok=True)
    MAC_STOCK.write_text(json.dumps(entries, ensure_ascii=False, indent=1))


def mac_ready() -> list[dict]:
    """Stocked lectures not turned into a reel yet (in topic order)."""
    done = processed()
    return [e for e in mac_list() if e["id"] not in done]


def _gh(*args: str, check: bool = True) -> subprocess.CompletedProcess:
    r = subprocess.run(["gh", *args], capture_output=True, text=True)
    if check and r.returncode:
        raise RuntimeError(f"gh {args[0]} {args[1] if len(args) > 1 else ''}: {r.stderr.strip()[-200:]}")
    return r


def _ensure_release() -> None:
    if _gh("release", "view", RELEASE, check=False).returncode:
        _gh("release", "create", RELEASE, "--prerelease", "--title", "Lecture stock (sealed)",
            "--notes", "Encrypted lecture audio for the reel pipeline (VAULT_KEY). Written by the Mac stock worker.")


def mac_fill(target: int | None = None) -> int:
    """Mac: top the sealed stock up to `target` unprocessed lectures, best topic first (cookie-less download,
    PO token server must be up). Saves state/stock.json after every lecture (the caller locks + pushes the vault).
    Processed lectures' assets are deleted from the release."""
    import uuid

    import policy

    target = target or CFG.get("stock_target", 30)
    entries, done = mac_list(), processed()
    _ensure_release()
    for e in [e for e in entries if e["id"] in done]:  # turned into a reel: its audio is no longer needed
        _gh("release", "delete-asset", RELEASE, e["asset"], "-y", check=False)
    entries = [e for e in entries if e["id"] not in done]
    for e in entries:  # lectures stocked before the description was used: score them again
        if not (e.get("meta") or {}).get("description"):
            e["meta"] = {**(e.get("meta") or {}), **full_meta(e["id"])}
        e["topic"], e["pillar"] = topic_score(e["meta"]), topic_pillar(e["meta"])
    entries.sort(key=lambda e: -e.get("topic", 0))
    mac_save(entries)
    print(f"stock(mac): {len(entries)} ta ma'ruza bor, maqsad {target}", flush=True)
    if len(entries) >= target:
        return len(entries)
    try:
        pl = json.loads(ytdlp_run("--flat-playlist", "-J", "--playlist-end", str(CFG.get("stock_lookback", 120)),
                                  CFG["source_url"]))
    except YtdlpError as e:
        FAIL.append(f"kanal ro'yxati: {e.reason}")
        return len(entries)
    have = {e["id"] for e in entries}
    cands, metas = [], {}
    for e in pl.get("entries", []):
        vid = e["id"]
        if vid in have or vid in done or policy.is_blocked(vid) or (e.get("duration") or 9999) <= 5 * 60:
            continue
        meta = policy.listing_meta(pl, e)
        if (why := policy.check_source(meta)):
            policy.block(vid, why, meta)
            continue
        cands.append(vid)
        metas[vid] = meta
    for vid in cands[: max(40, 2 * (target - len(entries)))]:  # titles are series names: read the descriptions
        metas[vid] = {**metas[vid], **full_meta(vid)}
    pos = {v: i for i, v in enumerate(cands)}
    cands.sort(key=lambda v: (-topic_score(metas[v]), pos[v]))
    print("stock(mac): mavzu tartibi:", ", ".join(f"{v}({topic_score(metas[v])})" for v in cands[:10]), flush=True)
    tmp = WORK / "_mac_stock"
    tmp.mkdir(parents=True, exist_ok=True)
    for vid in cands:
        if len(entries) >= target:
            break
        for f in tmp.glob("*"):
            f.unlink()
        try:
            ytdlp_run("-f", "bestaudio[ext=m4a]/bestaudio", "-o", str(tmp / "audio.%(ext)s"),
                      f"https://www.youtube.com/watch?v={vid}")
        except YtdlpError as e:
            print(f"stock(mac): {vid} yuklanmadi: {e.reason}", flush=True)
            FAIL.append(f"{vid}: {e.reason}")
            if any(k in e.reason.lower() for k in ("confirm you", "rate", "429")):
                break  # YouTube blocks this IP now: stop, keep what we have
            continue
        audio = next(tmp.glob("audio.*"))
        asset = f"s-{uuid.uuid4().hex[:16]}.bin"  # opaque name: the public release shows no lecture id
        subprocess.run(["bash", str(VAULT_SH), "seal", str(audio), str(tmp / asset)], check=True)
        _gh("release", "upload", RELEASE, str(tmp / asset), "--clobber")
        entries.append({"id": vid, "asset": asset, "title": metas[vid].get("title", ""), "ext": audio.suffix,
                        "topic": topic_score(metas[vid]), "pillar": topic_pillar(metas[vid]), "meta": metas[vid],
                        "added": time.strftime("%F")})
        entries.sort(key=lambda e: -e.get("topic", 0))  # best topic first: reels take them in this order
        mac_save(entries)
        print(f"stock(mac): +{vid} [{topic_score(metas[vid])}] {metas[vid].get('title', '')[:70]} "
              f"({len(entries)}/{target})", flush=True)
        time.sleep(3)
    shutil.rmtree(tmp, ignore_errors=True)
    return len(entries)


def pull(n: int = 2) -> int:
    """CI: the next `n` sealed lectures (topic order) -> work/<id>/audio.mp3 + meta.json, and work/stock.json
    (the order pick_video takes them in). Needs VAULT_KEY and gh (GH_TOKEN)."""
    WORK.mkdir(parents=True, exist_ok=True)
    ready, got = mac_ready(), 0
    cleanup()
    for e in ready:
        d = WORK / e["id"]
        if (d / "audio.mp3").exists():
            got += 1
        elif got < n:
            d.mkdir(parents=True, exist_ok=True)
            try:
                _gh("release", "download", RELEASE, "-p", e["asset"], "-D", str(d), "--clobber")
                plain = d / f"audio{e.get('ext', '.m4a')}"
                subprocess.run(["bash", str(VAULT_SH), "open", str(d / e["asset"]), str(plain)], check=True)
                subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(plain), "-ac", "1", "-q:a", "5",
                                str(d / "audio.mp3")], check=True)
                (d / e["asset"]).unlink(missing_ok=True)
                plain.replace(d / f"source{plain.suffix}")  # keep.py cuts the lossless copy from the original
                (d / "meta.json").write_text(json.dumps(e.get("meta") or {"id": e["id"], "title": e["title"]},
                                                        ensure_ascii=False))
                got += 1
                print(f"stock(pull): {e['id']} {e['title'][:60]}", flush=True)
            except Exception as ex:  # noqa: BLE001 – one broken asset must not stop the reel
                print(f"::warning::stock(pull): {e['id']} olinmadi: {str(ex)[:160]}", flush=True)
                shutil.rmtree(d, ignore_errors=True)
    ids = [e["id"] for e in ready if (WORK / e["id"] / "audio.mp3").exists()]
    ids += [v for v in stocked() if v not in ids]  # lectures the old CI stock still holds come after
    STOCK.write_text(json.dumps(ids, indent=1))
    return len(ready)


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "count"
    if cmd == "mac-fill":
        n = mac_fill(int(sys.argv[2]) if len(sys.argv) > 2 else None)
    elif cmd == "pull":
        n = pull(int(sys.argv[2]) if len(sys.argv) > 2 else 2)
    elif cmd == "fill":  # old CI path (YouTube from GitHub's IPs: usually the bot wall)
        n = fill()
    else:  # count: the Mac stock in the vault (CI has no other stock any more)
        n = len(mac_ready())
    print(f"stock: {n}")
    out = Path(os.environ.get("GITHUB_OUTPUT", "/dev/null"))
    with out.open("a") as f:
        f.write(f"count={n}\n")
        if FAIL:  # one line, no secrets: yt-dlp's own ERROR text
            f.write("reason=" + " | ".join(FAIL)[:500].replace("\n", " ") + "\n")
    if FAIL:
        Path(os.environ.get("STOCK_FAIL_FILE", "/dev/null")).write_text(" | ".join(FAIL)[:500])
