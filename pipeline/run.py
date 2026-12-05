"""Autopilot: YouTube lecture -> 1-2 min clip -> illustrated beats -> Remotion props.

Style target (from the reference reels): every 2-4 s phrase gets its own hand-drawn
cinematic film still that literally shows what is being said, with a slow camera move,
floating dust/leaves, and a word-by-word caption on a cream glow.

Stages (each caches to work/<video_id>/ so a failed run resumes):
  1. pick        newest lecture not in state/processed.json
  2. fetch       audio only (yt-dlp)
  3. transcribe  word timestamps (Groq Whisper API or local faster-whisper)
  4. beats       words -> 2-4 s phrases
  5. plan        Claude: choose clips, write one illustration prompt per beat
  6. generate    fal.ai: image per beat (+ optional image-to-video for some beats)
  7. props       cut audio, write video/out/<clip>.json for `remotion render`

python pipeline/run.py [--url <youtube url>] [--plan-only]
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import functools
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CFG = json.loads((ROOT / "pipeline" / "config.json").read_text())
STYLE = (ROOT / "pipeline" / "style.md").read_text()
# Style Lock layer 1: a fixed DNA opens EVERY picture prompt for every generator (Flow, Gemini, Cloudflare, FAL,
# Kaggle); the main character's passport + anchor photo keep him identical in every reel. See style_dna.py
sys.path.insert(0, str(Path(__file__).resolve().parent))
from style_dna import (empty_frame, ACTS, COVER_DNA, DEFAULT_POSE, HERO_SHOTS, LEGACY_SHOTS, POSES, SHOT_DNA, SHOT_TYPES,  # noqa: E402
                       SHOTS as SHOT_SHARE, STYLE_DNA, STYLE_V, TEMPLATES, build_motion_prompt, build_scene_prompt,
                       build_shot_prompt)
RULES = (ROOT / "pipeline" / "rules.md").read_text().strip()
STATE = ROOT / "state" / "processed.json"
WORK = ROOT / "work"
PUBLIC = ROOT / "video" / "public"
OUT = ROOT / "video" / "out"
# Gemini keys (one per Google account): GEMINI_API_KEYS + GEMINI_API_KEY + GEMINI_API_KEY_1..4, deduplicated.
# keypool rotates them: 429 -> next key (cooldown), 400/401/403 -> dead for this run, 503 -> short wait + next key.
from keypool import MODEL_FALLBACKS, PROBE_TIMEOUT_S, POOL as _KEYS, NoHealthyKey  # noqa: E402


def sh(*args: str) -> str:
    print("$", " ".join(args)[:200], flush=True)
    r = subprocess.run(args, capture_output=True, text=True)
    if r.returncode:
        print(r.stderr[-3000:], file=sys.stderr, flush=True)
        raise subprocess.CalledProcessError(r.returncode, args[0], r.stdout, r.stderr)
    return r.stdout


# YouTube without cookies (2026-12): IPv4 only (GitHub's IPv6 ranges are blocked more often) and a PO token from
# the bgutil provider (plugin; its HTTP server on 127.0.0.1:4416). yt-dlp's default clients first (they serve m4a
# on a home IP), then the mweb / tv clients
YTDLP_BASE = ["yt-dlp", "--no-warnings", "-4"]
CLIENTS = [None, "mweb,tv"]
# a stale YT_COOKIES / a client without formats: try the next variant (cookies dropped, other clients)
_COOKIE_DEAD = ("confirm you", "cookies are no longer valid", "cookies are invalid", "no longer valid")
_RETRY = _COOKIE_DEAD + ("requested format is not available", "page needs to be reloaded", "po token")


def _cookies() -> str | None:
    c = os.environ.get("YT_COOKIES_FILE")
    return c if c and Path(c).exists() and Path(c).stat().st_size else None


def ytdlp(cookies: bool = True, clients: str | None = None) -> list[str]:
    c = _cookies() if cookies else None
    return (YTDLP_BASE + (["--extractor-args", f"youtube:player_client={clients}"] if clients else [])
            + (["--cookies", c] if c else []))


class YtdlpError(RuntimeError):
    """yt-dlp failed; .reason is its last ERROR line (shown in the log and the Telegram alert)."""

    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason


def ytdlp_reason(stderr: str) -> str:
    lines = [l.strip() for l in (stderr or "").splitlines() if l.strip()]
    err = [l for l in lines if l.startswith("ERROR")]
    return ((err or lines or ["yt-dlp failed"])[-1])[:300]


def ytdlp_run(*args: str) -> str:
    """yt-dlp with cookies when YT_COOKIES is set, else without. When YouTube rejects the cookies (bot wall /
    "no longer valid") or a client serves no formats, the same call runs again: without --cookies (PO token only),
    then with the mweb / tv clients. Raises YtdlpError with the exact reason of the last try."""
    tries = [(ck, cl) for cl in CLIENTS for ck in ((True, False) if _cookies() else (False,))]
    err = ""
    for k, (ck, cl) in enumerate(tries):
        try:
            return sh(*ytdlp(cookies=ck, clients=cl), *args)
        except subprocess.CalledProcessError as e:
            err = e.stderr or ""
            if not any(m in err.lower() for m in _RETRY) or k == len(tries) - 1:
                break
            nxt = tries[k + 1]
            print(f"::warning::yt-dlp: {ytdlp_reason(err)[:120]} – qayta: "
                  f"{'cookie bilan' if nxt[0] else 'cookiesiz (PO token)'}, klient {nxt[1] or 'standart'}", flush=True)
    reason = ytdlp_reason(err)
    print(f"::error::yt-dlp: {reason}", flush=True)
    raise YtdlpError(reason) from None


# ------------------------------------------------------------------ 1-2
def source_meta(vid: str, listed: bool = False) -> dict:
    """Channel/title of a lecture before downloading it: cached meta.json (written by stock.py), else yt-dlp
    metadata. If YouTube refuses: a lecture taken from our own source channel listing (stock / Flow queue,
    listed=True) keeps that channel; anything else (--url, cached test lecture) is "unknown" -> fail closed."""
    import policy

    try:
        try:
            return policy.youtube_meta(vid, ytdlp(), WORK / vid / "meta.json")
        except RuntimeError as e:  # stale cookies: the same request without them (PO token only)
            if not (_cookies() and any(k in str(e).lower() for k in _COOKIE_DEAD)):
                raise
            print("::warning::YT_COOKIES rad etildi – metadata cookiesiz olinmoqda", flush=True)
            return policy.youtube_meta(vid, ytdlp(cookies=False), WORK / vid / "meta.json")
    except Exception as e:  # noqa: BLE001
        print("metadata unavailable:", str(e)[:160], flush=True)
        handle = re.search(r"/(@[\w.-]+)", CFG["source_url"])
        if listed and handle:
            return {"id": vid, "uploader_id": handle.group(1), "_fallback": True}
        return {"id": vid, "unknown": True}


def pick_video(skip: set[str] = frozenset(), pictures: bool = True, persist: bool = True) -> dict:
    import policy

    done = (set(json.loads(STATE.read_text())) if STATE.exists() else set()) | set(skip)
    stock = WORK / "stock.json"
    try:
        import flow_queue

        if pictures and persist:
            flow_queue.purge_old_style()  # pictures drawn in an older look never reach a reel
        for vid in flow_queue.ready_lectures() if pictures else []:
            if vid not in done and not policy.is_blocked(vid) and (WORK / vid / "audio.mp3").exists():
                print("Mac/Flow rasmlari tayyor:", vid, flush=True)
                return {"id": vid, "url": f"https://www.youtube.com/watch?v={vid}"}
    except Exception as e:  # noqa: BLE001 – the queue is optional
        print("flow queue unavailable:", e, flush=True)
    for vid in (json.loads(stock.read_text()) if stock.exists() else []):
        if vid not in done and not policy.is_blocked(vid) and (WORK / vid / "audio.mp3").exists():
            print("zaxiradan:", vid, flush=True)  # no YouTube call needed
            return {"id": vid, "url": f"https://www.youtube.com/watch?v={vid}"}
    raw = json.loads(ytdlp_run("--flat-playlist", "-J", "--playlist-end", str(CFG["lookback_videos"]),
                        CFG["source_url"]))
    for e in raw.get("entries", []):
        if e["id"] not in done and not policy.is_blocked(e["id"]) and (e.get("duration") or 9999) > 5 * 60:
            meta = policy.listing_meta(raw, e)
            if (why := policy.check_source(meta)):  # stopped before yt-dlp downloads anything
                policy.block(e["id"], why, meta, persist)
                continue
            return {"id": e["id"], "url": f"https://www.youtube.com/watch?v={e['id']}"}
    sys.exit("Yangi ma'ruza topilmadi.")


def fetch_audio(v: dict, d: Path) -> Path:
    out = d / "audio.mp3"
    if not out.exists():
        ytdlp_run("-f", "bestaudio/best", "-x", "--audio-format", "mp3", "--audio-quality", "5",
           "-o", str(d / "audio.%(ext)s"), v["url"])
    return out


# ------------------------------------------------------------------ 3
def transcribe(audio: Path, d: Path) -> list[dict]:
    out = d / "words.json"
    if out.exists():
        return json.loads(out.read_text())
    words = transcribe_groq(audio, d) if CFG["transcriber"] == "groq" else transcribe_local(audio)
    out.write_text(json.dumps(words, ensure_ascii=False))
    return words


# Whisper follows the spelling and script of its prompt: Uzbek Latin with the speaker's usual words
WHISPER_PROMPT = ("Oʻzbek tilidagi diniy-maʼrifiy maʼruza. Eng yomon odam kim? Oranglardagi eng yomon odaminglar, "
                  "ichinglardagi, haligi odam. Odamlar uning yomonligidan xavotirda turadi. Xohlamaymiz, lekin "
                  "yaxshi muomala qilishga majburmiz. Asarlarda keltiriladi. Alloh taolo Qurʼonda aytadi: rizq, "
                  "tavakkul, sabr, shukr, neʼmat, iymon, duo. Rasululloh sollallohu alayhi vasallam aytdilar. "
                  "Alloh, Paygʻambar, Sunnat, Qurʼon, iymon, taqvo, qalb, duo, ijobat, gunoh, jazo, savob, "
                  "oxirat, dunyo, musulmon, oʻlchov, tushuncha.")


def transcribe_groq(audio: Path, d: Path) -> list[dict]:
    from groq import Groq

    client, chunk_s, words = Groq(), 600, []
    total = float(sh("ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(audio)))
    for i, start in enumerate(range(0, int(total) + 1, chunk_s)):
        part = d / f"chunk{i}.mp3"
        sh("ffmpeg", "-y", "-loglevel", "error", "-ss", str(start), "-t", str(chunk_s), "-i", str(audio),
           "-ac", "1", "-ar", "16000", "-b:a", "48k", str(part))
        r = client.audio.transcriptions.create(
            file=(part.name, part.read_bytes()), model=CFG["groq_model"], language=CFG["language"],
            prompt=WHISPER_PROMPT, response_format="verbose_json", timestamp_granularities=["word"])
        for w in getattr(r, "words", None) or []:
            w = w if isinstance(w, dict) else w.__dict__
            words.append({"text": w["word"].strip(), "start": w["start"] + start, "end": w["end"] + start})
    return words


def transcribe_local(audio: Path) -> list[dict]:
    from faster_whisper import WhisperModel

    m = WhisperModel(CFG["local_whisper_model"], device="cpu", compute_type="int8")
    segs, _ = m.transcribe(str(audio), language=CFG["language"], word_timestamps=True, vad_filter=True,
                           initial_prompt=WHISPER_PROMPT)
    return [{"text": w.word.strip(), "start": w.start, "end": w.end} for s in segs for w in s.words]


VERBATIM_RULE = ("QAT'IY SOʻZMA-SOʻZ QOIDA: faqat imlo va tinish belgilarini tuzat. Spiker aytgan birorta soʻzni "
                 "boshqa soʻzga yoki sinonimga ALMASHTIRMA (kitobingiz -> asaringiz, hovlingiz -> bogʻlaringiz, "
                 "foydali -> manfaatli TAQIQLANADI). Shubha boʻlsa, Whisper soʻzini qoldir.\n")
FIX_PROMPT = VERBATIM_RULE + """Quyida o'zbek tilidagi diniy ma'ruzaning Whisper transkripti, so'zma-so'z raqamlangan.
1) Har bir so'zni to'g'ri o'zbek lotin imlosida yoz: oʻ, gʻ (ʻ belgisi), tutuq belgisi ʼ (ma'ruza -> maʼruza),
   kirill/rus harflarini lotinga o'gir. Ma'ruzachi aytgan so'zni boshqa ma'nodagi so'zga (sinonimga) ALMASHTIRMA,
   gapni chiroyliroq qilib qayta yozma. Lekin Whisper o'zbekcha so'zni QULOQQA O'XSHASH buzib yozgan bo'lsa, gap
   mazmunidan aytilgan so'zni tikla: "xolat"->"holat", "kaldi"/"aldi"->"holda", "kusli"->"qushni",
   "kayaqa"->"qayoqqa", "Kadin"->"Qarang". Whisper ikki so'zni qo'shib yozgan bo'lsa, bitta token ichida bo'sh joy
   bilan ajrat: "Agarsizlar"->"Agar sizlar". Tinish belgilarini to'g'ri qo'y: gap oxirida nuqta/so'roq,
   yangi gap bosh harf bilan boshlansin, gap o'rtasida bosh harf bo'lmasin (Alloh, ismlar bundan mustasno).
   To'g'ri imlo: holat (xolat emas), hol, hamma, hech, neʼmat, neʼmatlar, alhamdulillah, inshaalloh, mashaalloh,
   subhanalloh, astagʻfirulloh, Alloh, Qurʼon, Rasululloh, Paygʻambar, namoz, roʻza, zakot, hadis, sunnat, iymon,
   jannat, doʻzax, savob, gunoh, duo, zikr, tavba, sabr, shukr, taqvo, ixlos, Ramazon, haj, masjid, oyat, sura, ummat.
   Whisper bitta so'zni ikki tokenga bo'lgan bo'lsa ("uygʻon-" + "dingizmi") – birinchisiga butun so'zni yoz
   ("uygʻondingizmi"), ikkinchisiga faqat "-" yoz (u ekranda ko'rinmaydi). Tire bilan so'z bo'lma.
   BUTUN PARAGRAF MAʼNOSIDAN foydalan (pastda to'liq matn bor): Whisper buzgan so'z va qo'shimchani tikla
   ("Ey yomon odam kim" -> "Eng yomon odam kim", "Uylaridagi in yomonlamaydi" -> "Oranglardagi eng yomon
   odaminglar", "Xolamaymiz" -> "Xohlamaymiz"), tushib qolgan fe'lni (masalan "yetib") qo'shni token ichiga qo'sh,
   ajralib qolgan bo'g'inlarni birlashtir ("hali" + "gi" -> "haligi" + "-"), gap oxiridagi uzilgan bo'lakni to'liq
   so'zga aylantir ("yonidan." -> "turadiganidir."). Bunday maʼno-kontekst tiklashlarning raqamlarini "restored"
   ga yoz. Lekin maʼruzachi aytmagan fikrni qo'shma, sinonimga almashtirma.
   ARABCHA: maʼruzachi arabcha oyat/hadis o'qigan joyda Whisper buzilgan lotincha fonetika yozadi ("An umrihi fima
   afnahu", "Va an shababihi fima ablahu", "Va an malihi min ayna iktasabahu", "Va an ilmihi maza amila fihi").
   Kontekst va mashhur hadis/oyat matniga tayanib uning ASL ARABCHA YOZUVINI harakatlari bilan tikla va o'sha
   tokenlarga tartib bilan yoz: masalan "An"->"عَنْ", "umrihi"->"عُمُرِهِ", "fima"->"فِيمَا", "afnahu"->"أَفْنَاهُ"
   (to'liq: عَنْ عُمُرِهِ فِيمَا أَفْنَاهُ، وَعَنْ شَبَابِهِ فِيمَا أَبْلَاهُ، وَعَنْ مَالِهِ مِنْ أَيْنَ اكْتَسَبَهُ وَفِيمَا أَنْفَقَهُ،
   وَعَنْ عِلْمِهِ مَاذَا عَمِلَ فِيهِ). Bitta tokenga bir nechta arabcha so'z yozish mumkin (bo'sh joy bilan); arabcha
   so'zlar tokenlardan kam bo'lsa ortiqcha tokenga "-" yoz. Faqat arab harflari – lotincha transliteratsiya,
   "~" yoki boshqa belgi YOZMA. Matnni aniq bilmasang ham eng yaqin mashhur asl matnni yoz. Mustaqil arabcha
   jumla (hadis/oyat/duo iqtibosi) HECH QACHON lotincha qolmasin: "afala akuna abdan shakura" ->
   "أَفَلَا أَكُونُ عَبْدًا شَكُورًا". Faqat o'zbek nutqiga singib ketgan duo-iboralar ("sallallohu alayhi vasallam",
   "roziyallohu anha", "inshaalloh") lotincha qoladi. Bu tokenlarning
   raqamlarini "arabic" ga yoz. Undan oldingi o'zbekcha gap ikki nuqta bilan tugasin ("Asarlarda keltiriladi:").
   "Alloh", "Rasululloh", "inshaalloh" kabi o'zbek nutqidagi so'zlar arabcha parcha emas.
   SO'Z TARTIBI: Whisper so'zlarni almashtirib yoki takrorlab yozgan bo'lsa ("Qimor insonni qiyomatda insanini
   ahvolga qiyin" -> "Qimor insonni qiyomatda qiyin ahvolga solib qoʻyadi"), gapni to'g'ri tartibda o'sha
   tokenlar ustiga qayta yoz (tushib qolgan so'zni qo'shni token ichiga bo'sh joy bilan qo'sh) va raqamlarini
   "restored" ga yoz. Sanoq: "to tort" -> "toʻrtta" + "-", "Ikintisi" -> "Ikkinchisi".
   Whisper qattiq buzgan joylarni gap maʼnosidan albatta tikla va "restored" ga yoz (bular sinonim emas, aytilgan
   so'zning o'zi): "million-martabali da" -> "million marta" + "tilida", "nankor" -> "nonkoʻr",
   "boʻladi qanchaga sarflayapti" -> "boʻladigan joyga sarflayapti", "oʻz oʻzingizni sis." -> "oʻzingizni"
   + "qiynaysiz?" ("Namuncha oʻzingizni qiynaysiz?"). Gap qismini tashlab ketgan qisqa bo'lak ("sis.", "da")
   ko'rsang, aytilgan to'liq so'zni yoz. So'roq yuklamasi -mi so'zga qo'shib yoziladi: "boʻlmay" + "mi?" ->
   "boʻlmaymi?" + "-".
   QAT'IY: ma'ruzachining so'zini HECH QACHON sinonim yoki qayta ifoda bilan almashtirma ("sogʻlom" ni "xasta
   boʻlmay" ga aylantirma, "tushdi" ni "koʻchdi" ga aylantirma). Lekin Whisper fonetik yaqin, ammo gap ma'nosiga
   zid so'z yozgan bo'lsa, kontekstdan asl so'zni albatta tikla va "restored" ga yoz: "kuyovingiz yuz foiz
   xotirjam" -> "koʻnglingiz yuz foiz xotirjam", "ahli ayolini" -> "ahli oilasini", "adirdan koʻchdi" (kelish
   haqida) -> "adirdan tushdi", "uyida turibdi" (eshitilgani "uyingiz joyida") -> "uyingiz joyida turibdi".
   Juft so'zlar chiziqcha bilan: "bolachaqangiz" -> "bola-chaqangiz", "ota ona" -> "ota-ona".
2) "words" ro'yxati AYNAN {n} ta element bo'lsin, tartib o'sha: tokenlarni birlashtirma, tashlab ketma
   (qo'shilib ketgan so'zni bitta token ichida bo'sh joy bilan ajratish mumkin).
   Tinish belgilarini so'zga yopishtirib qoldir.
3) "keys": ma'no jihatdan eng muhim so'zlarning raqamlari (har 5–8 so'zga ko'pi bilan 1 ta; olmosh, bog'lovchi emas).
Faqat JSON: {{"words": ["..."], "keys": [3, 17], "restored": [0, 12], "arabic": [20, 21]}}
{reference}
To'liq paragraf (Whisper): {paragraph}

{tokens}"""


_APOS = str.maketrans("", "", "ʻʼ'`‘’ʹ-.,!?;:…«»\"()")


# words Whisper writes correctly that must never be "corrected" into another one (shukr -> sabr)
_VOCAB = {w.translate(_APOS) for w in (
    "sabr shukr rizq tavakkul iymon jannat doʻzax savob gunoh duo zikr tavba taqvo ixlos namoz roʻza zakot "
    "haj hadis sunnat oyat sura ummat masjid alloh qurʼon dunyo oxirat yaxshi yomon ota ona farzand qalb "
    "rahmat baraka neʼmat halol harom oson qiyin katta kichik baxt xursand gʻam qaygʻu sevgi muhabbat "
    "farzand oila uy ish pul qarz hayot oʻlim yoʻl umid qoʻrquv").split()}


def _sound(w: str) -> tuple[str, str]:
    """Rough Uzbek sound skeleton of a word: (consonants, consonants+vowel slots). Whisper's typical confusions
    fall together: q/k/x/h, sh/s, ch/c, ng/n, oʻ/u, gʻ/g, any vowel, doubled letters."""
    w = w.lower()
    for a, b in (("oʻ", "u"), ("o'", "u"), ("o‘", "u"), ("o`", "u"), ("gʻ", "g"), ("g'", "g"), ("g‘", "g"),
                 ("g`", "g"), ("sh", "s"), ("ch", "c"), ("ng", "n"), ("z", "s")):
        w = w.replace(a, b)
    w = re.sub(r"[^a-z]", "", w.replace("q", "k").replace("x", "k").replace("h", "k"))
    w = re.sub(r"(.)\1+", r"\1", w)
    full = re.sub(r"[aeiou]+", "V", w)
    return full.replace("V", ""), full


def _faithful(new: str, old: str) -> str:
    """The corrected token if it is the same spoken word (a spelling fix, or a word Whisper misheard into a
    similar-sounding one: kaldi->holda, kusli->qushni), else Whisper's own token (a different word = synonym)."""
    import difflib

    if new == "-" or re.search(r"[а-яёўқғҳ]", old, re.I):  # merge marker / Cyrillic -> Latin: trust the pass
        return new
    a, b = new.lower().translate(_APOS), old.lower().translate(_APOS)
    if len(b) < 3 or a.replace(" ", "") == b:
        return new
    # Whisper kept only the tail of the spoken word ("sis." for "qiynaysiz."): same word, the fix restores it
    (ca, fa), (cb, fb) = _sound(new.split()[-1]), _sound(old)
    if len(b) <= 4 and cb and len(ca) > len(cb) and ca.endswith(cb) and b not in _VOCAB \
            and len(new.split()[-1].translate(_APOS)) >= 2 * len(b):
        return new
    # Whisper already wrote a real key word (or its suffixed form, farzand+ingiz): never swap it (shukr->sabr)
    if b in _VOCAB or any(len(v) >= 4 and b.startswith(v) for v in _VOCAB):
        return new if a.replace(" ", "").startswith(b[:4]) else old
    if difflib.SequenceMatcher(None, a.replace(" ", ""), b).ratio() >= 0.75:  # plain spelling fix
        return new
    (ca, fa), (cb, fb) = _sound(new), _sound(old)
    if not ca or not cb or not 0.5 <= len(fa) / len(fb) <= 2.2:
        return old
    r = lambda x, y: difflib.SequenceMatcher(None, x, y).ratio()  # noqa: E731
    # Whisper often writes a garbled non-word ("uspchik" for "uchib"): the pass restores it from the context.
    # Only a word that sounds clearly different (a synonym) is undone
    # a phonetic neighbour (q/k/x/h, sh/s, vowels) keeps most consonants: kaldi->holda, kusli->qushni, Kadin->Qarang.
    # A different word with only a similar vowel rhythm (qalam->kitob) is a meaning change: undone
    if r(ca, cb) >= 0.6 or (r(ca, cb) >= 0.5 and r(fa, fb) >= 0.6):
        return new if _same_stem(new, old) else old
    # Whisper's garbled non-word ("uspchik" for "uchib": a consonant cluster no Uzbek word has) is restored from
    # the context; a real word with a similar vowel rhythm (qalam->kitob) is not
    return new if re.search(r"[^V]{3,}", fb) and r(fa, fb) >= 0.5 else old


# Whisper's frequent Uzbek mishearings that are not words at all: fixed even when the Gemini pass missed them
_MISHEARD = {"kusli": "qushni", "kushni": "qushni", "kaldi": "holda", "kayaqa": "qayoqqa", "kayoqqa": "qayoqqa",
             "xolat": "holat", "xolda": "holda", "xamma": "hamma", "xech": "hech", "rizkini": "rizqini",
             "ikintisi": "ikkinchisi", "ikinchisi": "ikkinchisi", "ikkintisi": "ikkinchisi", "ikinchi": "ikkinchi",
             "insanini": "insonni", "insanni": "insonni", "nankor": "nonkoʻr", "nonkor": "nonkoʻr",
             "nankorlik": "nonkoʻrlik", "bolachaqangiz": "bola-chaqangiz", "bolachaqa": "bola-chaqa",
             "bolachaqasi": "bola-chaqasi"}
# two Whisper tokens that are one mis-heard word: ("to", "tort") -> ("toʻrtta", "-")
_BIGRAMS = {("to", "tort"): ("toʻrtta", "-"), ("to", "tortta"): ("toʻrtta", "-"),
            # phonetic neighbours that contradict the sentence (2026-12-02 pilot)
            ("kuyovingiz", "yuz"): ("koʻnglingiz", "yuz"), ("ahli", "ayolini"): ("ahli", "oilasini"),
            ("adirdan", "kochdi"): ("adirdan", "tushdi")}
# a question / emphasis particle Whisper writes as its own token: glued to its word ("boʻlmay" + "mi?" ->
# "boʻlmaymi?"), so a caption page never starts with a lone "mi?"
_CLITIC = re.compile(r"^-?(mi|mikan|chi)([?.!,…:;]*)$", re.I)
# famous recited Arabic quotes Whisper writes in Latin letters: restored even when the LLM pass missed them
_KNOWN_ARABIC = [
    (("afala akuna abdan shakura", "afala akunu abdan shakuran"), "أَفَلَا أَكُونُ عَبْدًا شَكُورًا"),
    (("lain shakartum la azidannakum", "lain shakartum laazidannakum"), "لَئِنْ شَكَرْتُمْ لَأَزِيدَنَّكُمْ"),
    (("innamal amalu binniyat", "innamal amolu binniyyat"), "إِنَّمَا الْأَعْمَالُ بِالنِّيَّاتِ"),
    (("fa inna maal usri yusra", "inna maal usri yusra"), "فَإِنَّ مَعَ الْعُسْرِ يُسْرًا"),
    (("innallaha maas sobirin", "innallaha maas sabirin"), "إِنَّ اللَّهَ مَعَ الصَّابِرِينَ"),
    (("ala bizikrillahi tatmainnul qulub", "ala bi zikrillahi tatmainnul qulub"),
     "أَلَا بِذِكْرِ اللَّهِ تَطْمَئِنُّ الْقُلُوبُ"),
    (("hasbunallohu va nimal vakil", "hasbunallahu wa nimal wakil"), "حَسْبُنَا اللَّهُ وَنِعْمَ الْوَكِيلُ"),
]
# Arabic script (a recited hadith / ayah restored by the spelling pass): shown right-to-left on its own line
_ARABIC = re.compile(r"[\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF\uFB50-\uFDFF\uFE70-\uFEFF]")


def is_arabic(t: str) -> bool:
    return bool(_ARABIC.search(t))


def shown_text(t: str) -> str:
    """Hard filter for every caption token: no "~" hide-marker ever reaches the screen ("~." included); a token
    left without a letter or digit is dropped ("")."""
    t = t.replace("~", "").strip()
    return t if re.search(r"\w", t) else ""
# a function word glued to a pronoun ("Agarsizlar" -> "Agar sizlar")
_GLUED = re.compile(r"^(agar|lekin|chunki|ammo|demak|hatto|balki|yoki|ham|endi)"
                    r"(sizlar|siz|bizlar|biz|men|sen|ular|u|bu|shu)(\W*)$", re.I)


_GH_STEMS = ("urur", "am", "azab", "aflat", "iybat", "ayrat", "oya", "alaba")  # gʻurur, gʻam, gʻazab ...


def _fix_apostrophe(t: str) -> str:
    """No Uzbek word starts with an apostrophe: "ʻozini" / "'ylab" lost (or swapped) the letter of oʻ / gʻ. The
    other look-alike marks after o and g become the proper ʻ ("bo‘lsa" -> "boʻlsa")."""
    m = re.match(r"^([(«\"]*)[ʻʼ'‘’`´]+([^\W\d_]{2,}.*)$", t, re.S)
    if m and not re.search(r"['‘’`]\W*$", m.group(2)):  # a word in single quotes stays as it is
        pre, rest = m.group(1), m.group(2)
        low = rest.lower()
        if low.startswith(_GH_STEMS):
            head, tail = "gʻ", rest
        else:
            head, tail = "oʻ", rest[1:] if low.startswith("o") else rest
        if rest[0].isupper():
            head, tail = head[0].upper() + head[1:], tail.lower()
        t = pre + head + tail
    return re.sub(r"(?<=[OoGg])['‘’`´](?=[^\W\d_])", "ʻ", t)


def _fix_token(t: str) -> str:
    """Deterministic last pass on one caption token: known mishearings, glued words, missing space after . ! ?"""
    if is_arabic(t):
        return t.replace("~", "").strip()
    t = _fix_apostrophe(t)
    core = re.match(r"^(\W*)(.*?)(\W*)$", t, re.S)
    pre, word, post = core.group(1), core.group(2), core.group(3)
    low = word.lower()
    if low in _MISHEARD:
        fix = _MISHEARD[low]
        word = fix[:1].upper() + fix[1:] if word[:1].isupper() else fix
    m = _GLUED.match(word + post)
    if m and not re.search(r"\s", word):
        a = word[: len(m.group(1))]
        word, post = f"{a} {word[len(a):]}", post
    t = pre + word + post
    # "qildi.Keyin" -> "qildi. Keyin" (never inside numbers like 2.5)
    t = re.sub(r"([.!?…])(?=[^\W\d_])", r"\1 ", t)
    return re.sub(r"([.!?…] )(\w)", lambda x: x.group(1) + x.group(2).upper(), t)


def _sentence_case(texts: list[str]) -> list[str]:
    """After . ! ? … (and after an Arabic passage) the next word starts with a capital letter; the clip's
    first shown word too. Markers ("-") and Arabic tokens are skipped."""
    out = list(texts)
    prev = None  # previous shown token
    after_arabic = False
    for k, t in enumerate(out):
        if is_arabic(t) or not shown_text(t):
            after_arabic = after_arabic or is_arabic(t) or "~" in t
            continue
        if t == "-":
            continue
        if (prev is None or after_arabic or _SENT_END.search(prev.strip())) and t[:1].islower():
            out[k] = t[0].upper() + t[1:]
        prev, after_arabic = out[k], False
    return out


def _join_split(ws: list[dict]) -> list[dict]:
    """Whisper sub-tokens shown as one word: "uygʻon-" + "dingizmi" -> "uygʻondingizmi"; a lone "-" token
    (the spelling pass already wrote the whole word into the previous token) disappears. Real compounds
    ("oyoq-qoʻlingiz") are one token and stay as they are."""
    out: list[dict] = []
    for w in ws:
        t = w["text"].strip()
        if "~" in t:  # old hide-marker ("~", "~."): never on screen
            t = t.replace("~", "").strip()
            if not re.search(r"\w", t):
                continue
        if out and (t in ("-", "–") or out[-1]["text"].endswith("-")):
            prev = out[-1]
            if t not in ("-", "–"):
                prev["text"] = prev["text"][:-1] + t.lstrip("-")
                prev["key"] = bool(prev.get("key")) or bool(w.get("key"))
            prev["end"] = w["end"]
            continue
        if t in ("-", "–"):
            continue
        if out and (m := _CLITIC.match(t)) and re.search(r"\w$", out[-1]["text"]) and not is_arabic(out[-1]["text"]):
            out[-1]["text"] += m.group(1).lower() + m.group(2)  # "boʻlmay" + "mi?" -> "boʻlmaymi?"
            out[-1]["key"] = bool(out[-1].get("key")) or bool(w.get("key"))
            out[-1]["end"] = w["end"]
            continue
        out.append(dict(w, text=t.lstrip("-") if len(t) > 1 else t))
    # the spelling pass split a merged word ("Agarsizlar" -> "Agar sizlar"): one caption word each, the token's
    # time shared by length
    split: list[dict] = []
    for w in out:
        parts = w["text"].split()
        if len(parts) < 2:
            split.append(w)
            continue
        total, acc = sum(len(x) for x in parts), 0
        for x in parts:
            st = w["start"] + (w["end"] - w["start"]) * acc / total
            acc += len(x)
            split.append(dict(w, text=x, start=st, end=w["start"] + (w["end"] - w["start"]) * acc / total))
    return split


def _align(fixed: list[str], ws: list[dict]) -> list[str] | None:
    """Gemini sometimes returns a token more or less than asked (it split or merged a word). Map its answer back
    onto Whisper's tokens: each Whisper token takes 1-3 consecutive answer tokens (joined with a space), or shares
    the previous one (then it shows "-", the merge marker). Minimises the spelling distance; None if poor."""
    import difflib

    n, m = len(ws), len(fixed)
    if abs(n - m) > max(3, n // 10):
        return None
    norm = lambda t: re.sub(r"[^\w]", "", t.lower().translate(_APOS))  # noqa: E731
    old = [norm(w["text"]) for w in ws]
    INF = float("inf")
    cost = [[INF] * (m + 1) for _ in range(n + 1)]
    back: list[list[tuple[int, int] | None]] = [[None] * (m + 1) for _ in range(n + 1)]
    cost[0][0] = 0.0
    for i in range(n):
        for j in range(m + 1):
            if cost[i][j] == INF:
                continue
            for k in (1, 2, 3):  # Whisper token i <- answer tokens j..j+k-1
                if j + k <= m:
                    seg = fixed[j:j + k]
                    if all(is_arabic(x) for x in seg):  # restored Arabic: any garbled Whisper phonetics map to it
                        c = 0.1
                    else:
                        c = 1 - difflib.SequenceMatcher(None, norm("".join(seg)), old[i]).ratio() + 0.15 * (k - 1)
                    if cost[i][j] + c < cost[i + 1][j + k]:
                        cost[i + 1][j + k], back[i + 1][j + k] = cost[i][j] + c, (j, k)
            if j > 0:  # Whisper token i was merged into the previous answer token
                c = 0.6
                if cost[i][j] + c < cost[i + 1][j]:
                    cost[i + 1][j], back[i + 1][j] = cost[i][j] + c, (j, 0)
    if cost[n][m] == INF or cost[n][m] / n > 0.6:
        return None
    out: list[str] = []
    i, j = n, m
    while i > 0:
        pj, k = back[i][j]
        parts = fixed[pj:pj + k]
        # Gemini cut one word in two ("yomon" + "ligidan") -> glue it; a real two-word fix ("Agar sizlar") keeps the space
        glued = "".join(parts)
        out.append("-" if not k else glued if k > 1 and norm(glued) == old[i - 1] else " ".join(parts))
        i, j = i - 1, pj
    return out[::-1]


SPELL_V = 9  # bump when the spelling PROMPT changes; the guard runs on load, so guard changes need no bump
SPELL_MAIN_TIMEOUT_S = 20  # the strong model gets ONE 20 s try; then lite + a Groq audit (run 46947125338)
SPELL_AUDIT_MODEL = "openai/gpt-oss-120b"  # the 2nd, strict audit pass (llama-3.3-70b-versatile is gone: 404)


def _same_stem(new: str, old: str) -> bool:
    """Verbatim captions: is the new word the same spoken word? The shared ending is cut off first, so two synonyms
    with one suffix (kitob-ingiz / asar-ingiz, foyda-li / manfaat-li) do not look alike because of it."""
    import difflib

    a, b = (re.sub(r"[^\w]", "", t.lower().translate(_APOS)) for t in (new, old))
    n = 0
    while n < min(len(a), len(b)) - 3 and a[-1 - n] == b[-1 - n]:
        n += 1
    if n >= 2:
        a, b = a[:-n], b[:-n]
    r = lambda x, y: difflib.SequenceMatcher(None, x, y).ratio()  # noqa: E731
    return r(a, b) >= 0.75 or r(_sound(a)[0], _sound(b)[0]) >= 0.6


def _restored_ok(new: str, old: str) -> bool:
    """A context restoration Gemini declared (Uylaridagi -> Oranglardagi): allowed unless it swaps a real key word
    Whisper heard correctly for another one (shukr -> sabr)."""
    b = old.lower().translate(_APOS)
    a = new.lower().translate(_APOS)
    if b in _VOCAB or any(len(v) >= 4 and b.startswith(v) for v in _VOCAB):
        return a.replace(" ", "").startswith(b[:4])
    # a short leftover ("da" -> "tilida") or a trimmed token may be restored; another word may not
    return len(b) <= 4 or a.replace(" ", "") in b.replace("-", "") or _same_stem(new, old)


def _reorder_ok(k: int, raw: list[str], ws: list[dict], restored: set[int]) -> bool:
    """A restored token inside a re-ordered run (qiyomatda insanini ahvolga qiyin -> qiyomatda qiyin ahvolga
    solib qoʻyadi): fine when every key word Whisper heard in the run is still somewhere in the new run."""
    a = b = k
    while a - 1 in restored:
        a -= 1
    while b + 1 in restored:
        b += 1
    norm = lambda t: t.lower().translate(_APOS)  # noqa: E731
    new = " ".join(norm(t) for t in raw[a:b + 1]).split()
    for w in ws[a:b + 1]:
        o = norm(w["text"])
        if (o in _VOCAB or any(len(v) >= 4 and o.startswith(v) for v in _VOCAB)) \
                and not any(x.startswith(o[:4]) for x in new):
            return False
    return 0 < b - a < 8  # a re-ordering is local: never a licence to move words across the clip


def _bigrams(texts: list[str], ws: list[dict]) -> list[str]:
    """Two Whisper tokens that are a known mishearing: merged into one word ("to" + "tort" -> "toʻrtta" + "-") or
    both replaced ("ahli ayolini" -> "ahli oilasini"); each token keeps its own punctuation."""
    out = list(texts)
    key = lambda t: t.lower().translate(_APOS)  # noqa: E731
    for k in range(len(ws) - 1):
        pair = (key(ws[k]["text"]), key(ws[k + 1]["text"]))
        if pair in _BIGRAMS and not is_arabic(out[k]):
            a, b = _BIGRAMS[pair]
            cap = lambda x, src: (x[:1].upper() + x[1:]) if src[:1].isupper() else x  # noqa: E731
            post = lambda t: re.search(r"[.,!?…:;]*$", t).group(0)  # noqa: E731
            if b == "-":
                out[k] = cap(a, ws[k]["text"]) + post(ws[k + 1]["text"])
                out[k + 1] = b
            else:
                out[k] = cap(a, ws[k]["text"]) + post(ws[k]["text"])
                out[k + 1] = b + post(ws[k + 1]["text"])
    return out


def _clitics(texts: list[str]) -> list[str]:
    """ "boʻlmay" + "mi?" -> "boʻlmaymi?" + "-" (the marker disappears in _join_split)."""
    out = list(texts)
    for k in range(1, len(out)):
        m = _CLITIC.match(out[k].strip())
        j = k - 1
        while j >= 0 and out[j] == "-":
            j -= 1
        if m and j >= 0 and not is_arabic(out[j]) and re.search(r"\w$", out[j]):
            out[j], out[k] = out[j] + m.group(1).lower() + m.group(2), "-"
    return out


def _put_arabic(out: list[str], k: int, m: int, arab: str) -> None:
    """Arabic words over tokens k..k+m-1 (several per token if needed, "-" for spare tokens); the Uzbek words
    before it end with a colon ("yo Oisha:")."""
    aw = arab.split()
    for i in range(m):
        part = aw[i * len(aw) // m: (i + 1) * len(aw) // m]
        out[k + i] = " ".join(part) if part else "-"
    j = k - 1
    while j >= 0 and out[j] == "-":
        j -= 1
    if j >= 0 and not is_arabic(out[j]):
        out[j] = re.sub(r"[,;]?$", ":", out[j], count=1) if not re.search(r"[.!?:…]$", out[j]) else out[j]


def _known_arabic(texts: list[str], ws: list[dict], quiet: bool = False) -> list[str]:
    import difflib

    out = list(texts)
    skel = lambda t: _sound(t)[1]  # noqa: E731
    for variants, arab in _KNOWN_ARABIC:
        while True:  # best-matching window of tokens (a quote can occur more than once)
            best = None
            for latin in variants:
                n, target = len(latin.split()), skel(latin)
                for k in range(len(ws)):
                    for m in (n, n - 1, n + 1):
                        if m < 2 or k + m > len(ws) or any(is_arabic(out[j]) for j in range(k, k + m)):
                            continue
                        r = difflib.SequenceMatcher(None, skel("".join(w["text"] for w in ws[k:k + m])), target).ratio()
                        if r >= 0.8 and (best is None or r > best[0] + 1e-9):
                            best = (r, k, m)
            if not best:
                break
            _, k, m = best
            _put_arabic(out, k, m, arab)
            if not quiet:
                print(f"spelling: known Arabic quote restored at {k}-{k + m - 1}", flush=True)
    return out


_AR_LATIN = dict(zip("ابتثجحخدذرزسشصضطظعغفقكلمنهويةىأإآؤئء",
                     ["a", "b", "t", "s", "j", "h", "x", "d", "z", "r", "z", "s", "sh", "s", "d", "t", "z", "", "g", "f",
                      "q", "k", "l", "m", "n", "h", "v", "y", "t", "a", "a", "i", "a", "u", "i", ""]))


def _arabic_sound(word: str) -> str:
    """Consonant skeleton of an Arabic word, comparable with _sound() of Whisper's Latin phonetics."""
    w = re.sub("\u064f\u0648(?![\u064b-\u0652])", "u", word)  # damma + waw: a long u, not a consonant
    w = re.sub("\u0650\u064a(?![\u064b-\u0652])", "i", w)  # kasra + ya: a long i
    return _sound("".join(_AR_LATIN.get(c, c if c in "ui" else "") for c in w))[0]


def _absorb_echo(texts: list[str], ws: list[dict]) -> list[str]:
    """A restored quote placed one token early leaves its last word behind in Latin letters ("... يَتَّقُونَ
    Yattaqun"): the next caption block would start while the recitation is still going. Such a token is hidden and
    its time stays with the Arabic word. A repeat said after the quote (the token under the Arabic already sounds
    like it) is real speech and stays."""
    import difflib

    out = list(texts)
    for k in range(1, len(out)):
        if not is_arabic(out[k - 1]) or is_arabic(out[k]) or out[k] == "-" or _protected(ws[k]["text"]):
            continue
        last = _arabic_sound(out[k - 1].split()[-1])
        sim = lambda w: difflib.SequenceMatcher(None, _sound(w)[0], last).ratio()  # noqa: E731
        if len(last) >= 3 and sim(ws[k]["text"]) >= 0.75 and sim(ws[k]["text"]) > sim(ws[k - 1]["text"]):
            out[k] = "-"
    return out


def _protected(old: str) -> bool:
    """A key word Whisper heard correctly (also suffixed): never open to replacement."""
    b = old.lower().translate(_APOS)
    return b in _VOCAB or any(len(v) >= 4 and b.startswith(v) for v in _VOCAB)


TELEPORT_S, TELEPORT_NEAR = 4.0, 2  # a word heard this far away may not be written here


def _teleported(new: str, k: int, ws: list[dict]) -> bool:
    """The "correction" is a word Whisper heard somewhere else in the clip (seconds away), not at this time: moving
    it here would show it long after (or before) it is spoken."""
    import difflib

    norm = lambda t: t.lower().translate(_APOS).replace(" ", "")  # noqa: E731
    sim = lambda x, y: difflib.SequenceMatcher(None, x, y).ratio()  # noqa: E731
    a = norm(new)
    near = range(max(0, k - TELEPORT_NEAR), min(len(ws), k + TELEPORT_NEAR + 1))
    if len(a) < 5 or "start" not in ws[k] or sim(a, norm(ws[k]["text"])) >= 0.5 \
            or any(sim(a, norm(ws[j]["text"])) >= 0.6 for j in near):
        return False
    return any(abs(w["start"] - ws[k]["start"]) > TELEPORT_S and sim(a, norm(w["text"])) >= 0.85
               for j, w in enumerate(ws) if j not in near)


def _credible_restored(restored: set[int], n: int) -> set[int]:
    """Restorations are exceptions. A model that calls a large part of the clip "restored" is only switching the
    guard off, so none of its claims are taken."""
    return set() if len(restored) > max(6, n // 3) else set(restored)


def _checked(raw: list[str], ws: list[dict], restored: set[int], arabic: set[int], garbled: set[int]) -> list[str]:
    """Each correction accepted, or Whisper's own token where it would swap one real word for another."""
    restored = _credible_restored(restored, len(ws))
    return [a if is_arabic(a) or a == "-"
            else w["text"] if _teleported(a, k, ws)
            else a if (k in garbled and not _protected(w["text"]))  # Whisper wrote a non-word: any restoration is fine
            or (k in restored and (_restored_ok(a, w["text"]) or _reorder_ok(k, raw, ws, restored)))
            else _faithful(a, w["text"])
            for k, (a, w) in enumerate(zip(raw, ws))]


WORD_JUDGE_PROMPT = """Quyidagi tokenlar o'zbekcha nutqni avtomatik yozib olishdan chiqqan. Har biri uchun BITTA savol:
bu o'zbek tilida mavjud so'z yoki so'z shaklimi (qo'shimchalari bilan)? Arabcha diniy atamalar, ismlar va tirik
sheva so'zlari ham MAVJUD hisoblanadi. Ikkilansang - mavjud deb hisobla.
Faqat JSON: {"not_words": ["..."]} - mavjud BO'LMAGAN (buzib yozilgan) tokenlarni aynan ko'chir.

"""


def _garbled(raw: list[str], ws: list[dict], restored: set[int], arabic: set[int]) -> set[int]:
    """Of the corrections the guard would undo, those whose Whisper token is not an Uzbek word at all. The judge
    sees only Whisper's tokens, never the proposed replacement, so it cannot argue for a synonym."""
    checked = _checked(raw, ws, restored, arabic, frozenset())
    undone = [k for k, (a, b, w) in enumerate(zip(raw, checked, ws))
              if a != w["text"] and b == w["text"] and not _protected(w["text"])]
    if not undone:
        return set()
    norm = lambda t: re.sub(r"[^\w]", "", t.lower().translate(_APOS))  # noqa: E731
    try:
        r = _loads_lenient(_ask_planner(WORD_JUDGE_PROMPT + "\n".join(ws[k]["text"] for k in undone), strong=True))
        bad = {norm(str(t)) for t in r.get("not_words", [])}
    except Exception as e:  # noqa: BLE001 - no verdict: the strict guard stands
        print("spelling: word check unavailable:", str(e)[:100], flush=True)
        return set()
    found = {k for k in undone if norm(ws[k]["text"]) in bad}
    print(f"spelling: {len(found)}/{len(undone)} rejected tokens are not Uzbek words - corrections allowed", flush=True)
    return found


def _guard(raw: list[str], ws: list[dict], restored: set[int] = frozenset(),
           arabic: set[int] = frozenset(), garbled: set[int] = frozenset()) -> list[str]:
    """Stay faithful to the voice: a "fix" that is a different word (not the same spoken word) is undone, unless
    Gemini declared it a context restoration from the whole paragraph (a re-ordered run is checked as a whole).
    Restored Arabic script (a recited hadith / ayah) always passes; the old "~" hide-marker never survives."""
    fixed = _checked(raw, ws, restored, arabic, garbled)
    for a, b in zip(raw, fixed):
        if a != b:
            print(f"spelling: kept '{b}' (not '{a}')", flush=True)
    fixed = _absorb_echo(_known_arabic(_clitics(_bigrams(fixed, ws)), ws), ws)
    return _sentence_case([t if t == "-" else _fix_token(t) for t in fixed])


def reference_text(vid: str) -> str:
    """Text the source itself gives about the lecture: a Telegram post the user sent with this video (inbox), else
    the YouTube title/description. Gemini leans on it for names, terms and the quoted hadith."""
    parts: list[str] = []
    inbox = ROOT / "inbox" / "messages.json"
    try:
        for m in json.loads(inbox.read_text()) if inbox.exists() else []:
            if vid in (m.get("text", "") + " ".join(m.get("links") or [])) and m.get("text"):
                parts.append(m["text"])
    except (ValueError, TypeError):
        pass
    meta = WORK / vid / "meta.json"
    try:
        if meta.exists():
            mj = json.loads(meta.read_text())
            parts += [mj.get("title") or "", mj.get("description") or ""]
    except ValueError:
        pass
    text = re.sub(r"https?://\S+", "", "\n".join(p for p in parts if p)).strip()
    return text[:1500]


ARABIC_PROMPT = """O'zbek tilidagi diniy ma'ruzaning Whisper transkripti, so'zma-so'z raqamlangan. Ma'ruzachi arabcha
oyat, hadis yoki duo IQTIBOS qilgan joyda Whisper uni lotin harflarida buzib yozadi (masalan "afala akuna abdan
shakura", "An umrihi fima afnahu"). Shunday mustaqil arabcha jumlalarni top va har biri uchun mashhur asl
matnni harakatlari bilan arab yozuvida yoz (masalan "أَفَلَا أَكُونُ عَبْدًا شَكُورًا"). O'zbek nutqiga singib
ketgan iboralar ("sallallohu alayhi vasallam", "roziyallohu anha", "Alloh taolo", "inshaalloh", "alhamdulillah")
arabcha iqtibos EMAS – ularni olma. O'zbekcha so'zlarni olma. Iqtibos bo'lmasa bo'sh ro'yxat qaytar.
Faqat JSON: {{"spans": [{{"start": 12, "end": 15, "arabic": "..."}}]}}  (start/end – token raqamlari, ikkalasi ham kiradi)

{tokens}"""
_UZ_FORM = re.compile(r"[ʻ‘'`]|(lar|ning|dagi|ganda|yapti|moqda|dilar|ingiz)\W*$", re.I)


def _arabic_pass(raw: list[str], ws: list[dict]) -> tuple[list[str], set[int]]:
    """Second, focused LLM look when the spelling pass left a recited quote in Latin letters."""
    out, got = list(raw), set()
    try:
        r = _loads_lenient(_ask_planner(ARABIC_PROMPT.format(
            tokens="\n".join(f"{k}: {t}" for k, t in enumerate(raw))), strong=True))
    except Exception as e:  # noqa: BLE001
        print("spelling: arabic pass failed:", str(e)[:120], flush=True)
        return out, got
    for sp in r.get("spans", []) if isinstance(r, dict) else []:
        try:
            a, z, arab = int(sp["start"]), int(sp["end"]), str(sp["arabic"]).strip()
        except (KeyError, TypeError, ValueError):
            continue
        if not (0 <= a <= z < len(out)) or z - a > 20 or not is_arabic(arab) or re.search(r"[A-Za-z~]", arab):
            continue
        if any(is_arabic(out[j]) or _UZ_FORM.search(ws[j]["text"]) for j in range(a, z + 1)):
            continue  # an Uzbek word inside: not a pure quote
        _put_arabic(out, a, z - a + 1, arab)
        got |= set(range(a, z + 1))
        print(f"spelling: arabic pass restored {a}-{z}", flush=True)
    return out, got


AUDIT_PROMPT = VERBATIM_RULE + """Sen o'zbek tilining qat'iy muharririsan: diniy ma'ruza subtitrlarining imlo va grammatika auditi.
Har qatorda: raqam: Whisper eshitgan token => birinchi (zaif) muharrir tuzatgani. Har token uchun YAKUNIY so'zni yoz.
- Birinchi muharrir o'tkazib yuborgan buzilgan fonetik so'zlarni gap ma'nosidan tikla (bular imlo xatosi, sinonim
  emas): "dunyu-oxiratda" -> "dunyo-yu oxiratda", "xolat" -> "holat", "Xolamaymiz" -> "Xohlamaymiz". Ma'nosiz,
  tilda yo'q bo'g'inlar ("hapk-haq", "shtap tashaver yapsami" kabi) qolmasin – ma'ruzachi aytgan haqiqiy o'zbekcha
  so'zni kontekstdan tikla va raqamini "restored" ga yoz.
- QAT'IY: ma'ruzachining so'zini HECH QACHON sinonim yoki boshqa ifoda bilan almashtirma. Birinchi muharrir
  Whisper to'g'ri eshitgan so'zni boshqa so'zga almashtirgan bo'lsa ("qadrlashmadi" -> "esdan chiqarishadi"),
  Whisper so'zini to'g'ri imlo bilan qaytar ("qadrlashmadi").
- O'zbek lotin imlosi: oʻ, gʻ (ʻ belgisi), tutuq belgisi ʼ (maʼruza, neʼmat); juft so'zlar chiziqcha bilan
  (ota-ona); gap boshida bosh harf, oxirida tinish belgisi; qo'shimcha va yuklamalar to'g'ri (-mi so'zga qo'shiladi).
- Arab yozuvidagi tokenlarga va "-" tokenlarga TEGMA (o'zini qaytar). Tokenlarni birlashtirma, tashlab ketma.
"words" AYNAN {n} ta element. Faqat JSON: {{"words": ["..."], "restored": [3, 7]}}

To'liq paragraf (Whisper): {paragraph}

{rows}"""


def _ask_spell_main(prompt: str) -> str:
    """The strong Gemini model, ONE try with a 20 s deadline (a 429 key still rotates); ModelBusy on 503 / timeout."""
    from google import genai
    from google.genai import types

    model = CFG["gemini_text_model"]

    def ask(key: str) -> str:
        c = genai.Client(api_key=key, http_options=types.HttpOptions(timeout=SPELL_MAIN_TIMEOUT_S * 1000))
        r = c.models.generate_content(model=model, contents=prompt, config=types.GenerateContentConfig(
            response_mime_type="application/json", max_output_tokens=60000))
        if not r.text:
            raise RuntimeError("empty response 503")
        return r.text

    return _KEYS.call(ask, model=model, what=f"spelling {model}", rounds=1, busy_limit=1)


def _spell_answer(prompt: str) -> tuple[dict, str]:
    """(answer, source): "main" = gemini-3.5-flash in 20 s; "lite" = the fallback Gemini model (its answer then
    goes through the Groq audit); "groq" = every Gemini model down; "planner" = a non-Gemini planner."""
    if CFG["planner"] != "gemini" or not _KEYS:
        return _loads_lenient(_ask_planner(prompt, strong=True)), "planner"
    try:
        r = _loads_lenient(_ask_spell_main(prompt))
        if not isinstance(r, dict) or not isinstance(r.get("words"), list):
            raise ValueError("answer without a words list")
        return r, "main"
    except Exception as e:  # noqa: BLE001 - timeout / 503 / odd answer: the lite model + audit
        print(f"spelling: {CFG['gemini_text_model']} gave no answer in {SPELL_MAIN_TIMEOUT_S}s "
              f"({_KEYS.sanitize(str(e))[:80]}) - lite model + Groq audit", flush=True)
    from google.genai import types

    lite = [m for m in dict.fromkeys([*MODEL_FALLBACKS, *CFG.get("gemini_planner_fallbacks", [])])
            if m != CFG["gemini_text_model"]]
    try:
        r = _loads_lenient(_ask_gemini_models(lite, prompt, types))
        if isinstance(r, dict):
            return r, "lite"
        print("spelling: lite answer is not an object", flush=True)
    except Exception as e:  # noqa: BLE001
        print("spelling: lite models failed too:", _KEYS.sanitize(str(e))[:80], flush=True)
    if not os.environ.get("GROQ_API_KEY"):
        raise RuntimeError("no spelling model answered")
    return _loads_lenient(_ask_groq_text(prompt, temperature=0.2)), "groq"


def _groq_audit(ws: list[dict], fixed: list[str]) -> tuple[list[str], set[int]] | None:
    """2nd pass over the lite model's answer with Groq's strongest model: repairs the garbled phonetic words it let
    through and gives the speaker's word back where it swapped in a synonym. None when the audit is unusable."""
    if not os.environ.get("GROQ_API_KEY"):
        return None
    try:
        from groq import Groq

        prompt = AUDIT_PROMPT.format(n=len(ws), paragraph=" ".join(w["text"] for w in ws),
                                     rows="\n".join(f"{k}: {w['text']} => {t}" for k, (w, t) in enumerate(zip(ws, fixed))))
        r = Groq(timeout=60, max_retries=1).chat.completions.create(model=SPELL_AUDIT_MODEL, response_format={"type": "json_object"},
                                           messages=[{"role": "user", "content": prompt}], temperature=0.1)
        out = _loads_lenient(r.choices[0].message.content)
        words = [str(t).strip() for t in out.get("words", [])]
    except Exception as e:  # noqa: BLE001
        print("spelling: groq audit failed:", str(e)[:120], flush=True)
        return None
    if len(words) != len(ws) or not all(words):
        print(f"spelling: groq audit gave {len(words)}/{len(ws)} tokens - lite answer kept", flush=True)
        return None
    # Arabic script and merge markers are the first pass's job: the audit never changes them
    words = [first if is_arabic(first) or first == "-" else audited for audited, first in zip(words, fixed)]
    restored = {int(k) for k in out.get("restored", []) if str(k).lstrip("-").isdigit() and 0 <= int(k) < len(ws)}
    print(f"spelling: groq audit ({SPELL_AUDIT_MODEL}) changed {sum(a != b for a, b in zip(words, fixed))} "
          f"tokens, {len(restored)} restored", flush=True)
    return words, restored


def correct_words(ws: list[dict], cache: Path, ref: str = "") -> tuple[list[str], set[int]] | None:
    """Gemini spelling pass over the clip's words, one corrected token per Whisper token – the timestamps
    stay exactly where Whisper put them. Returns (texts, key indices) or None (then the planner's fix is used)."""
    if cache.exists():  # valid only for the same clip span (a new plan can move the clip)
        c = json.loads(cache.read_text())
        if len(c.get("raw", [])) == len(ws) and c.get("first") == (ws[0]["start"] if ws else None) \
                and c.get("v") == SPELL_V:
            return _guard(c["raw"], ws, set(c.get("restored", [])), set(c.get("arabic", [])),
                          set(c.get("garbled", []))), set(c["keys"])
    if not ws:
        return None
    try:
        r, source = _spell_answer(FIX_PROMPT.format(
            n=len(ws), tokens="\n".join(f"{k}: {w['text']}" for k, w in enumerate(ws)),
            paragraph=" ".join(w["text"] for w in ws),
            reference=(f"\nManba matni (Telegram post / video tavsifi, tayanch sifatida): {ref}\n" if ref else "")))
        fixed = [str(t).strip() for t in r.get("words", [])]
        if fixed and len(fixed) != len(ws) and all(fixed):
            aligned = _align(fixed, ws)  # one token too many / too few: map it back instead of dropping it all
            if aligned is not None:
                print(f"spelling: {len(fixed)}/{len(ws)} tokens back – aligned", flush=True)
                fixed = aligned
        if len(fixed) != len(ws) or not all(fixed):
            print(f"spelling: {len(fixed)}/{len(ws)} tokens back – ignored", flush=True)
            return None
        keys = {int(k) for k in r.get("keys", []) if 0 <= int(k) < len(ws)}
        restored = {int(k) for k in r.get("restored", []) if 0 <= int(k) < len(ws)}
        arabic = {int(k) for k in r.get("arabic", []) if 0 <= int(k) < len(ws)}
        if source == "lite" and (audit := _groq_audit(ws, fixed)) is not None:
            fixed, restored = audit  # only what the strict audit itself restored passes the guard as a restoration
    except Exception as e:  # noqa: BLE001 – captions still work with the planner's fix
        print("spelling pass failed:", str(e)[:160], flush=True)
        return None
    if not any(is_arabic(t) for t in fixed) and not any(is_arabic(t) for t in _known_arabic(fixed, ws, quiet=True)):
        fixed, more = _arabic_pass(fixed, ws)
        arabic |= more
    garbled = _garbled(fixed, ws, restored, arabic)
    raw, fixed = fixed, _guard(fixed, ws, restored, arabic, garbled)
    undone = sum(a != w["text"] and b.lower() == w["text"].lower() for a, b, w in zip(raw, fixed, ws))
    changed = sum(a != w["text"] for a, w in zip(fixed, ws))
    print(f"spelling: {changed}/{len(ws)} words corrected, {undone} meaning changes undone, {len(keys)} keywords",
          flush=True)
    cache.parent.mkdir(parents=True, exist_ok=True)
    print(f"spelling: {sum(is_arabic(t) for t in fixed)} Arabic words restored", flush=True)
    cache.write_text(json.dumps({"whisper": [w["text"] for w in ws], "raw": raw, "keys": sorted(keys),
                                 "restored": sorted(restored),
                                 "arabic": sorted(arabic), "garbled": sorted(garbled),
                                 "first": ws[0]["start"], "v": SPELL_V},
                                ensure_ascii=False))
    return fixed, keys


# ------------------------------------------------------------------ 4
def make_beats(words: list[dict]) -> list[dict]:
    """Phrases of ~2-3 s / max 6 words (caption fits 2 lines): cut on punctuation, pauses or length.
    Top Shorts change the picture every 2-4 s; 3 s is our ceiling."""
    beats, cur = [], []
    for i, w in enumerate(words):
        cur.append(w)
        nxt = words[i + 1] if i + 1 < len(words) else None
        span = w["end"] - cur[0]["start"]
        pause = (nxt["start"] - w["end"]) if nxt else 9
        punct = re.search(r"[.!?…,;:]$", w["text"])
        if (span >= 1.8 and (punct or pause > 0.45)) or span >= 3.0 or len(cur) >= 6 or pause > 1.2 or nxt is None:
            beats.append({"i": len(beats), "start": round(cur[0]["start"], 2), "end": round(cur[-1]["end"], 2),
                          "w0": i - len(cur) + 1, "w1": i, "text": " ".join(x["text"] for x in cur)})
            cur = []
    return beats


# ------------------------------------------------------------------ 5
PLAN_PROMPT = """Sen o'zbek tilidagi islomiy Reels uchun kino-rejissyorsan. Uslub: bashar.uz kino-animatsiyasi – BITTA
uzluksiz 2D tekis vektor sayohat (yomg'irli qorong'u yo'l -> nur -> tonggi vodiy). RASMLARDA ODAM CHIZILMAYDI:
yagona sayohatchi alohida qatlam bo'lib, montajda har actning birinchi kadriga qo'yiladi. Sen faqat JOYNI tasvirlaysan.

Quyida {speaker} ma'ruzasining iboralari: [index] start-end matn.

1) {n} ta mustaqil parcha tanla ({min_s}-{max_s} s). BIRINCHI IBORA – HOOK: savol, kutilmagan da'vo,
   ogohlantirish, "siz"ga murojaat yoki aniq hayotiy holat bilan boshlanadigan gap. Oldingi gapning davomi
   ("...bo'ladi", "endi buning", "shunday qilib") bilan BOSHLANMASIN. Parcha kim aytgani noma'lum iqtibos/duo bilan
   ("Parvardigor, Senga...") BOSHLANMAYDI – uni kirituvchi gap ham parchaga kiradi. Parcha faqat TUGALLANGAN xulosa
   yoki ritorik savol bilan tugaydi; yangi misol/mavzu boshlaydigan gap ("Mana hozir...", "Endi qarang...",
   "Masalan...") parcha oxiriga kirmaydi. Siyosiy, bahsli yoki kontekstsiz noto'g'ri tushuniladigan joylarni olma.
2) STORY ARC – parchani aniq 3 ta ACT ga bo'l (ketma-ket iboralar, bo'shliqsiz: act 1 start_i = parcha start_i,
   act 3 end_i = parcha end_i):
   Act 1 (~35%): qorong'u sinov / savol – yomg'irli tunnel, nam tungi ko'cha, bulutli shom (zumrad-ko'k ustun).
   Act 2 (~35%): yo'l va o'zgarish – qadamlar, ko'lmakka qadam, yorug'likka chiqish, bulut yorilishi (teal + oltin).
   Act 3 (~30%): xotirjamlik va xulosa – keng tonggi vodiy, tepalik, shudringli maysa (iliq oltin nur).
   Joylar bir-biriga ULANSIN: bitta sayohatning ketma-ket bosqichlari (tunneldan chiqib -> yo'l -> tepalik).
   Parcha chegarasi (start_i/end_i) tanlangan oraliqdan chiqmaydi: kod uni 1.5 s dan ortiq siljitishga yo'l qo'ymaydi.
3) Har act uchun AYNAN 2 ta SHOT (kadr), ikkalasi ham ODAMSIZ:
   - 1-shot: keng manzara (act 1-2 "wide_establishing", act 3 "over_shoulder_horizon"). Oldingi planda ochiq tekis
     yer bo'lsin (yo'l o'rtasi yoki tepalik tepasi) – sayohatchi keyin shu yerga qo'yiladi.
   - 2-shot: "macro_detail" – bitta buyum yoki tabiat detali (fonus, yomg'ir tomchisi, ko'lmak, bulut, shudring).
   - "kind": "still".
   - "frame_prompt": INGLIZ tilida 1-2 jumla – faqat joy yoki detal va yorug'lik. Odam, sayohatchi, oyoq, qo'l,
     siluet YOZMA. Uslub va palitrani yozma – kod qo'shadi. Yozuv YO'Q. Zarra, uchqun, yulduz yozma.
   - "scene_tag": 2-4 so'zli inglizcha teg ("rainy-tunnel-walk", "puddle-step-light", "dawn-hill-grass").
   Har act: "highlight_words" – actdagi 1-3 eng muhim so'z (aynan iboralardagi to'g'ri imloda), subtitrda yonadi.
4) "title": qisqa sarlavha; "caption": Instagram izohi + 5 hashtag.

QAT'IY TAQIQLAR: Payg'ambarlar, sahobalar, farishtalar, Alloh tasvirlanmaydi. HECH QANDAY odam, olomon,
yuz, ko'z YO'Q. Yozuv, arab xati, matn YO'Q. Mexanizm, zavod, neon, 3D, fotorealizm YO'Q.

Faqat JSON qaytar:
{{"clips":[{{"start_i":0,"end_i":0,"title":"...","caption":"...",
  "acts":[{{"act":1,"start_i":0,"end_i":0,"highlight_words":["..."],
           "shots":[{{"shot_type":"wide_establishing","kind":"still","frame_prompt":"...",
                     "scene_tag":"rainy-tunnel-walk"}},
                    {{"shot_type":"macro_detail","kind":"still","frame_prompt":"...","scene_tag":"lantern-rain"}}]}}]}}]}}

IBORALAR:
{transcript}
"""


def _ask_groq_text(prompt: str, temperature: float = 0.6) -> str:
    from groq import Groq

    client = Groq()
    try:
        ids = [m.id for m in client.models.list().data]
    except Exception:  # noqa: BLE001
        ids = []
    prefs = CFG.get("groq_planner_models", ["openai/gpt-oss-120b", "llama-3.3-70b-versatile", "qwen/qwen3-32b"])
    model = next((m for m in prefs if m in ids), prefs[0])
    print("planner: groq", model, flush=True)
    head, sep, tail = prompt.partition("IBORALAR:\n")
    budget = CFG.get("groq_prompt_chars", 15000) - len(head)
    if sep and len(tail) > budget:  # free tier: ~8k tokens per minute – plan from a window of the lecture
        lines = tail.splitlines()
        start = max(0, (len(lines) - budget // 60) // 3)
        cut, used = [], 0
        for ln in lines[start:]:
            if used + len(ln) > budget:
                break
            cut.append(ln)
            used += len(ln) + 1
        prompt = head + sep + "\n".join(cut)
        print(f"planner: groq sees {len(cut)}/{len(lines)} phrases", flush=True)
    r = client.chat.completions.create(model=model, response_format={"type": "json_object"},
                                       messages=[{"role": "user", "content": prompt}], temperature=temperature)
    return r.choices[0].message.content


PLANNER_WAITS_S = (0, 20, 45)  # pauses before each pass over the providers
FALLBACK_BUSY_TRIES = 4  # a fallback model answering 503 is asked again (next key, short wait) this many times


def _ask_planner(prompt: str, strong: bool = False) -> str:
    """strong=True (word-exact spelling / Arabic restoring): the lite Gemini model writes poor Uzbek and no Arabic,
    so after the main model Groq answers first and the lite model is only the last resort."""
    if CFG["planner"] == "gemini":
        from google.genai import types

        last = None
        # the main model is used only while its 10 s health probe passes; a stuck / overloaded main model hands
        # over at once to the stable fallbacks (keypool.MODEL_FALLBACKS), Groq only after all of them
        main = [CFG["gemini_text_model"]]
        lite = [m for m in dict.fromkeys([*MODEL_FALLBACKS, *CFG.get("gemini_planner_fallbacks", [])])
                if m not in main]
        if not _model_alive(main[0]):
            main, lite = lite[:1], lite[1:]
        if strong and os.environ.get("GROQ_API_KEY"):
            try:
                return _ask_gemini_models(main, prompt, types)
            except Exception as e:  # noqa: BLE001
                last = e
            try:
                return _ask_groq_text(prompt, temperature=0.2)  # word-exact work: little creativity
            except Exception as e:  # noqa: BLE001
                print("planner: groq failed:", str(e)[:120], flush=True)
                last = e
            if not lite:
                raise last
            return _ask_gemini_models(lite, prompt, types)
        # Gemini, then Groq; when both fail (503 overload, Groq 400 on its JSON mode) wait a little and go round again
        for wait in PLANNER_WAITS_S:
            if wait:
                print(f"planner: no answer - retry in {wait} s", flush=True)
                time.sleep(wait)
            try:
                return _ask_gemini_models(main + lite, prompt, types)
            except Exception as e:  # noqa: BLE001
                last = e
            if os.environ.get("GROQ_API_KEY"):
                try:
                    return _ask_groq_text(prompt)
                except Exception as e:  # noqa: BLE001
                    print("planner: groq failed:", str(e)[:120], flush=True)
                    last = e
        raise last
    import anthropic

    with anthropic.Anthropic().messages.stream(model=CFG["claude_model"], max_tokens=32000,
                                               messages=[{"role": "user", "content": prompt}]) as st:
        return st.get_final_message().content[0].text


_ALIVE: dict[str, tuple[float, bool]] = {}


def _model_alive(model: str, ttl: float = 600.0) -> bool:
    """One 1-token request with a 10 s deadline (cached for 10 min): False when the model times out or answers
    503 / 5xx - the run then skips it instead of waiting minutes per call. A 429 or a dead key is not the model's
    fault (the pool rotates keys), so it counts as alive."""
    now = time.monotonic()
    if model in _ALIVE and now - _ALIVE[model][0] < ttl:
        return _ALIVE[model][1]
    if not _KEYS:
        return False
    from google import genai
    from google.genai import types

    def probe(key: str) -> bool:
        c = genai.Client(api_key=key, http_options=types.HttpOptions(timeout=PROBE_TIMEOUT_S * 1000))
        c.models.generate_content(model=model, contents="OK",
                                  config=types.GenerateContentConfig(max_output_tokens=8))
        return True

    try:
        ok = _KEYS.call(probe, model=model, what=f"probe {model}", busy_limit=1)
    except NoHealthyKey:  # ModelBusy (503 / timeout) or no usable key
        ok = False
    except Exception:  # noqa: BLE001 - an odd answer still means the model responds
        ok = True
    _ALIVE[model] = (now, ok)
    print(f"planner: {model} {'alive' if ok else 'busy (503 / >10 s) - using the fallback models'}", flush=True)
    return ok


def _ask_gemini_models(models: list[str], prompt: str, types) -> str:
    """Each model in turn, every model with the key pool (429 / dead / busy keys rotate); NoHealthyKey when no model
    answered with any key - the caller then falls back to Groq."""
    last: Exception = NoHealthyKey("no gemini model")
    for model in dict.fromkeys(models):
        def ask(key: str, model: str = model) -> str:
            r = _client(key).models.generate_content(
                model=model, contents=prompt,
                config=types.GenerateContentConfig(response_mime_type="application/json", max_output_tokens=60000))
            if not r.text:  # empty answer (cut by token limit / filtered): another key / model, not a crash
                why = getattr((r.candidates or [None])[0], "finish_reason", "?")
                raise RuntimeError(f"empty response ({why}) 503")
            return r.text

        try:
            # the main model hands over at the first 503; a fallback is the last Gemini there is, so it is retried
            tries = 1 if model == CFG["gemini_text_model"] else FALLBACK_BUSY_TRIES
            text = _KEYS.call(ask, model=model, what=f"planner {model}", busy_limit=tries)
            if model != CFG["gemini_text_model"]:
                print(f"planner: answered by fallback {model}", flush=True)
            return text
        except Exception as e:  # noqa: BLE001 - next model (a model's quota is separate)
            last = e
            print(f"planner: {model} failed: {_KEYS.sanitize(str(e))[:120]}", flush=True)
    raise last


def _loads_lenient(text: str):
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        starts = [i for i in (text.find("{"), text.find("[")) if i >= 0]
        a = min(starts)
        b = max(text.rfind("}"), text.rfind("]"))
        return json.loads(text[a: b + 1])


def _normalise_plan(data, n_beats: int | None = None) -> dict:
    """Accept the shapes LLMs actually return: {"clips":[...]}, [...], {"clip":{...}}, {"x":[...]}."""
    if isinstance(data, list):
        data = {"clips": data}
    if "clips" not in data:
        lists = [v for v in data.values() if isinstance(v, list) and v and isinstance(v[0], dict)]
        if "beats" in data:
            data = {"clips": [data]}
        elif lists and "beats" in lists[0][0]:
            data = {"clips": lists[0]}
        elif any(isinstance(v, dict) and "beats" in v for v in data.values()):
            data = {"clips": [v for v in data.values() if isinstance(v, dict) and "beats" in v]}
    clips = data.get("clips") or []
    if not clips or not all("beats" in c and "start_i" in c and "end_i" in c for c in clips):
        raise ValueError(f"unexpected plan shape: keys={list(data)[:6]}")
    if n_beats is not None:  # drop clips/beats that point outside the transcript
        good = []
        for c in clips:
            c["start_i"], c["end_i"] = int(c["start_i"]), int(c["end_i"])
            if not (0 <= c["start_i"] <= c["end_i"] < n_beats):
                print(f"plan: clip {c['start_i']}-{c['end_i']} outside 0-{n_beats - 1}, dropped", flush=True)
                continue
            c["beats"] = [b for b in c["beats"] if c["start_i"] <= int(b.get("i", -1)) <= c["end_i"]]
            if c["beats"]:
                good.append(c)
        if not good:
            raise ValueError("no clip with valid beat indices")
        data["clips"] = good
    return data


SFX_KINDS = {"none", "chime", "thud", "shimmer", "tick", "whoosh", "step", "swell"}
POSE_OK = {  # which hero cut-out fits which template (the first one is the default)
    "parallax_contemplation": ["back_standing", "field_contemplating"],
    "pillars_drop": ["back_standing", "field_contemplating", "none"],
    "roots_growth": ["none", "field_contemplating"],
    "room_time_lapse": ["desk_writing"],
    "journey_walk": ["side_walking"],
    "dua_light": ["dua_hands"],
}
SCENE_MIN_S, SCENE_MAX_S, SCENE_MAX_N = 4.5, 10.5, 7
FILM_MODE = True  # v8.1: 3 acts x 2-4 shots, Veo clips cut into 2-3 s shots (False: the v8 one-template scenes)
# life scenes (home, family, gratitude, calm) use these; pillars_drop / roots_growth only when the planner chose them
UNIVERSAL = ["parallax_contemplation", "room_time_lapse", "journey_walk", "dua_light"]
# special templates appear at most ONCE per reel (run 46947125338 had room_time_lapse twice); these two may repeat
REPEATABLE = ["parallax_contemplation", "journey_walk"]


DEFAULT_SHOTS = {  # a weak planner's act without shots: the Bashar journey still holds together
    1: [{"shot_type": "wide_establishing", "kind": "still", "scene_tag": "rainy-night-road",
         "frame_prompt": "a long wet stone road at night between dark quiet houses, one warm lantern far ahead"},
        {"shot_type": "macro_detail", "kind": "still", "scene_tag": "lantern-rain",
         "frame_prompt": "an old lantern glowing in the rain, drops falling from its edge"}],
    2: [{"shot_type": "wide_establishing", "kind": "still", "scene_tag": "road-to-light",
         "frame_prompt": "a quiet road climbing between dark hills, golden light breaking through the clouds ahead"},
        {"shot_type": "macro_detail", "kind": "still", "scene_tag": "puddle-light",
         "frame_prompt": "a shallow puddle on a wet road reflecting a break of golden light"}],
    3: [{"shot_type": "over_shoulder_horizon", "kind": "still", "scene_tag": "dawn-hill",
         "frame_prompt": "a soft hill crest at dawn facing a wide valley, layered rolling hills, warm sunrise"},
        {"shot_type": "macro_detail", "kind": "still", "scene_tag": "dew-grass",
         "frame_prompt": "dew drops on long grass blades glowing in the morning sun"}],
}
STAGE_SHOT = {1: "wide_establishing", 2: "wide_establishing", 3: "over_shoulder_horizon"}


def _stage_and_broll(act: int, shots: list[dict]) -> list[dict]:
    """Vector 2.5D act: its first shot is the empty stage the traveler layer stands on, its second an empty macro."""
    def pick(macro: bool) -> dict:
        for sh in shots:
            frame = empty_frame(str(sh.get("frame_prompt") or sh.get("prompt") or ""))
            if frame and (sh.get("shot_type") == "macro_detail") == macro:
                return {"frame_prompt": frame, "scene_tag": sh.get("scene_tag", "")}
        d = DEFAULT_SHOTS[act][1 if macro else 0]
        return {"frame_prompt": d["frame_prompt"], "scene_tag": d["scene_tag"]}

    return [dict(pick(False), shot_type=STAGE_SHOT[act], traveler=True, kind="still"),
            dict(pick(True), shot_type="macro_detail", traveler=False, kind="still")]


ACT_TEMPLATE = {1: "journey_walk", 2: "dua_light", 3: "parallax_contemplation"}  # only for old-style fallbacks


def _acts_to_scenes(c: dict, a: int, z: int, beats: list[dict], veo_n: int) -> list[dict]:
    """v8.1 film: exactly 3 acts over [a, z] (from "acts", or from any scene list a planner returned), each with
    2-4 valid shots; no shot_type twice in a row; veo only for the hook, the act-2 action and the last shot."""
    src = c.get("acts") or c.get("scenes") or []
    items = []
    for it in src:
        try:
            items.append(dict(it, start_i=int(it["start_i"]), end_i=int(it["end_i"])))
        except (KeyError, TypeError, ValueError):
            continue
    items.sort(key=lambda x: x["start_i"])
    t0, t1 = beats[a]["start"], beats[z]["end"]
    bounds = [a]
    for share in (ACTS[1]["share"], ACTS[1]["share"] + ACTS[2]["share"]):  # default act edges by time
        t = t0 + share * (t1 - t0)
        bounds.append(next((i for i in range(a, z + 1) if beats[i]["start"] >= t), z))
    if len(items) == 3 and all(it.get("act") in (1, 2, 3, None) for it in items):
        bounds = [a, max(a + 1, items[1]["start_i"]), max(a + 2, items[2]["start_i"])]
    bounds = sorted(set(min(max(b, a), z) for b in bounds))
    while len(bounds) < 3:
        bounds.append(min(z, bounds[-1] + 1))
    acts = []
    for k in range(3):
        sa = bounds[k] if k == 0 else max(bounds[k], acts[-1]["end_i"] + 1)
        sz = (bounds[k + 1] - 1) if k < 2 else z
        sz = max(min(sz, z), min(sa, z))
        mine = [it for it in items if (k == 0 or it["start_i"] >= bounds[k]) and (k == 2 or it["start_i"] < bounds[k + 1])]
        shots = [sh for it in mine for sh in (it.get("shots") or ([{"frame_prompt": it.get("bg_prompt", ""),
                                                                    "scene_tag": it.get("scene_tag", ""),
                                                                    "motion_prompt": it.get("motion_prompt", ""),
                                                                    "kind": "veo"}]
                                                                  if it.get("bg_prompt") else []))
                 if isinstance(sh, dict)]
        hl = [h for it in mine for h in (it.get("highlight_words") or []) if isinstance(h, str)][:3]
        acts.append({"act": k + 1, "start_i": min(sa, z), "end_i": sz, "highlight_words": hl,
                     "shots": shots[:4] or [dict(x) for x in DEFAULT_SHOTS[k + 1]]})
    import veo

    vector = not veo.use_veo(CFG)
    if vector:
        for act in acts:
            act["shots"] = _stage_and_broll(act["act"], act["shots"])
    # shots: valid types, never the same type twice in a row, 2+ per act, ids
    prev, n = None, 0
    for act in acts:
        if len(act["shots"]) < 2:
            have = {s.get("scene_tag") for s in act["shots"]}
            act["shots"] += [dict(x) for x in DEFAULT_SHOTS[act["act"]] if x["scene_tag"] not in have][:2 - len(act["shots"])]
        for sh in act["shots"]:
            t = sh.get("shot_type") if sh.get("shot_type") in SHOT_TYPES else None
            if t is None or t == prev:
                t = next(x for x in SHOT_TYPES[(n + 1) % len(SHOT_TYPES):] + SHOT_TYPES if x != prev and x != t)
            sh.update(shot_type=t, id=n, pic=10000 + n, kind="still",
                      frame_prompt=str(sh.get("frame_prompt") or sh.get("prompt") or
                                       DEFAULT_SHOTS[act["act"]][0]["frame_prompt"])[:400],
                      motion_prompt=str(sh.get("motion_prompt") or "")[:300],
                      scene_tag=str(sh.get("scene_tag") or f"act{act['act']}-{t}")[:60],
                      want_veo=sh.get("kind") == "veo")
            prev, n = t, n + 1
    # Veo: the hook (first shot), the act-2 action, the last shot - hero shots only, at most veo_n
    flat = [(act, sh) for act in acts for sh in act["shots"]]
    hero = lambda sh: sh["shot_type"] in HERO_SHOTS  # noqa: E731
    pick = []
    first = next((sh for _, sh in flat if hero(sh)), None)
    if first is not None:
        pick.append(first)
    a2 = [sh for act, sh in flat if act["act"] == 2 and hero(sh)]
    if a2:
        pick.append(next((sh for sh in a2 if sh["want_veo"]), a2[0]))
    last = next((sh for _, sh in reversed(flat) if hero(sh)), None)
    if last is not None:
        pick.append(last)
    for _, sh in [] if vector else flat:  # a 4th clip only when the planner asked for it
        if len({id(x) for x in pick}) < veo_n and sh["want_veo"] and hero(sh) and sh not in pick:
            pick.append(sh)
    chosen = []
    for sh in [] if vector else pick:
        if sh not in chosen and len(chosen) < veo_n:
            chosen.append(sh)
    for _, sh in flat:
        sh["kind"] = "veo" if any(sh is x for x in chosen) else "still"
        sh.pop("want_veo", None)
    # the hook clip opens the reel (and is its cover): first in act 1, the rest keeps its order
    if chosen and any(sh is chosen[0] for sh in acts[0]["shots"]):
        rest = [sh for sh in acts[0]["shots"] if sh is not chosen[0]]
        if rest and rest[0]["shot_type"] == chosen[0]["shot_type"] and len(rest) > 1:
            rest = rest[1:] + rest[:1]
        acts[0]["shots"] = [chosen[0]] + rest
    seq = [sh for act in acts for sh in act["shots"]]
    for k in range(1, len(seq)):  # the reorder may put one camera twice in a row: the still one changes
        if seq[k]["shot_type"] == seq[k - 1]["shot_type"]:
            x = seq[k] if seq[k]["kind"] == "still" else seq[k - 1]
            nxt = seq[k + 1]["shot_type"] if k + 1 < len(seq) else None
            x["shot_type"] = next(t for t in SHOT_TYPES if t not in (seq[k - 1]["shot_type"], nxt)
                                  and (x["kind"] == "still" or t in HERO_SHOTS))
    for n, sh in enumerate(seq):
        sh.update(id=n, pic=10000 + n)
    return [{"start_i": act["start_i"], "end_i": act["end_i"], "act": act["act"], "shots": act["shots"],
             "template": ACT_TEMPLATE[act["act"]], "character_pose": "none",
             "bg_prompt": act["shots"][0]["frame_prompt"], "highlight_words": act["highlight_words"],
             "scene_tag": act["shots"][0]["scene_tag"], "motion_prompt": "", "sfx": "none", "peak": act["act"] == 2}
            for act in acts]


def shot_beats(clip: dict) -> list[dict]:
    """The pictures a film clip needs: one Nano Banana Pro start frame per shot (pseudo beats 10000+)."""
    out = []
    for sc in clip.get("scenes", []):
        for sh in sc.get("shots", []):
            sh["shot_type"] = LEGACY_SHOTS.get(sh["shot_type"], sh["shot_type"])
            out.append({"i": sh["pic"], "lead": True, "raw_prompt": True,
                        "hook_frame": not out, "template": "film", "shot": sh["shot_type"],
                        "prompt": build_shot_prompt(sh["frame_prompt"], sh["shot_type"], sc["act"],
                                                    bool(sh.get("traveler")))})
    return out


def _scenes_to_beats(data, beats: list[dict]):
    """v8 plans: 5-6 metaphor scenes per clip -> one entry per phrase in clip["beats"] (so the clip / hook /
    spelling / audio code keeps working on phrases); scene k's first phrase is its lead (the one picture).
    Repairs what weak planners return: gaps / overlaps, unknown templates or poses, too-short scenes, a scene list
    that does not reach the clip edges (e.g. after _widen)."""
    if isinstance(data, list):
        data = {"clips": data}
    for c in data.get("clips", []) if isinstance(data, dict) else []:
        if not isinstance(c, dict) or "start_i" not in c or "end_i" not in c:
            continue
        a, z = int(c["start_i"]), int(c["end_i"])
        if not 0 <= a <= z < len(beats):  # a weak planner invents phrase numbers (run 47097656936: 619 of 356)
            raise ValueError(f"clip {a}-{z} is outside the transcript 0-{len(beats) - 1}")
        if FILM_MODE:  # v8.1: one 3-act journey with shots (any planner answer is shaped into it)
            import veo

            c["scenes"] = _acts_to_scenes(c, a, z, beats, int(CFG.get("veo_clips_per_reel", veo.VEO_CLIPS_PER_REEL)))
            c.pop("acts", None)
            c["beats"] = []
            for k, sc in enumerate(c["scenes"]):
                for i in range(sc["start_i"], sc["end_i"] + 1):
                    c["beats"].append({"i": i, "scene": k, "lead": i == sc["start_i"], "prompt": sc["bg_prompt"],
                                       "template": sc["template"], "pose": "none", "sfx": "none", "peak": sc["peak"],
                                       "highlight": sc["highlight_words"], "shot": "empty_scene", "hook_frame": i == a,
                                       "motion": "zoomIn", "particles": "none", "leak": False, "fix": ""})
            continue
        if not c.get("scenes"):  # a planner that ignored the scene format (old phrase-by-phrase answer)
            c["scenes"] = _auto_scenes(c, a, z, beats)
        raw = []
        for sc in c["scenes"]:
            try:
                raw.append(dict(sc, start_i=int(sc["start_i"]), end_i=int(sc["end_i"])))
            except (KeyError, TypeError, ValueError):
                continue
        raw.sort(key=lambda sc: sc["start_i"])
        out: list[dict] = []
        for sc in raw:  # contiguous, inside the clip
            sa = max(a, sc["start_i"], out[-1]["end_i"] + 1 if out else a)
            sz = min(z, sc["end_i"])
            if sa > sz:
                continue
            out.append(dict(sc, start_i=sa, end_i=sz))
        if not out:
            out = [{"start_i": a, "end_i": z, "template": "parallax_contemplation", "bg_prompt": ""}]
        out[0]["start_i"] = a
        for x, y in zip(out, out[1:]):
            x["end_i"] = y["start_i"] - 1
        out[-1]["end_i"] = z
        span = lambda sc: beats[sc["end_i"]]["end"] - beats[sc["start_i"]]["start"]  # noqa: E731
        merged = True
        while merged and len(out) > 1:  # a too-short scene (or too many scenes) joins its shorter neighbour
            merged = False
            k = min(range(len(out)), key=lambda j: span(out[j]))
            if span(out[k]) < SCENE_MIN_S or len(out) > SCENE_MAX_N:
                j = k - 1 if k == len(out) - 1 or (k > 0 and span(out[k - 1]) <= span(out[k + 1])) else k + 1
                lo, hi = sorted((j, k))
                keep = out[lo] if j == lo else out[hi]  # the neighbour keeps its picture
                out[lo:hi + 1] = [dict(keep, start_i=out[lo]["start_i"], end_i=out[hi]["end_i"],
                                       peak=bool(out[lo].get("peak") or out[hi].get("peak")))]
                merged = True
        tmpl_cycle = list(UNIVERSAL)
        # a too-long scene (a weak plan, or _widen grew the clip): split at the sentence end nearest its middle;
        # the new half gets the template the reel uses least (and its own calm default place)
        while len(out) < SCENE_MAX_N - 1:
            k = max(range(len(out)), key=lambda j: span(out[j]))
            sc = out[k]
            if span(sc) <= SCENE_MAX_S or sc["end_i"] == sc["start_i"]:
                break
            mid = (beats[sc["start_i"]]["start"] + beats[sc["end_i"]]["end"]) / 2
            cuts = range(sc["start_i"], sc["end_i"])
            cut = min(cuts, key=lambda i: abs(beats[i]["end"] - mid) - (1.5 if _SENT_END.search(beats[i]["text"].strip()) else 0))
            used = [o.get("template") for o in out]
            near = {sc.get("template"), out[k + 1].get("template") if k + 1 < len(out) else None}
            t = min((x for x in tmpl_cycle if x not in near), key=used.count)
            out[k:k + 1] = [dict(sc, end_i=cut), {"start_i": cut + 1, "end_i": sc["end_i"], "template": t,
                                                  "bg_prompt": _default_bg(t), "highlight_words": [], "peak": False}]
        c["scenes"], c["beats"] = [], []
        peak_seen = False
        for k, sc in enumerate(out):
            t = sc.get("template") if sc.get("template") in TEMPLATES else tmpl_cycle[k % len(tmpl_cycle)]
            if k and t == c["scenes"][-1]["template"]:  # never the same template twice in a row
                t = next(x for x in tmpl_cycle[k % 4:] + tmpl_cycle if x != t)
            used_t = {x["template"] for x in c["scenes"]}
            if t not in REPEATABLE and t in used_t:  # a special template once per reel
                prev_t = c["scenes"][-1]["template"] if k else None
                t2 = next((x for x in tmpl_cycle if x not in REPEATABLE and x not in used_t and x != prev_t),
                          next(x for x in REPEATABLE if x != prev_t))
                print(f"plan: scene {k} template {t} already used - {t2}", flush=True)
                sc = dict(sc, bg_prompt=_default_bg(t2), character_pose=None, pose=None)
                t = t2
            pose = sc.get("character_pose", sc.get("pose"))
            pose = pose if pose in POSE_OK[t] else POSE_OK[t][0]
            peak = bool(sc.get("peak") is True and not peak_seen)
            peak_seen |= peak
            hl = sc.get("highlight_words", sc.get("highlight", []))
            hl = [str(h) for h in hl if isinstance(h, str)][:3] if isinstance(hl, list) else []
            scene = {"start_i": sc["start_i"], "end_i": sc["end_i"], "template": t, "character_pose": pose,
                     "bg_prompt": str(sc.get("bg_prompt") or sc.get("prompt") or _default_bg(t)).strip(),
                     "sfx": sc.get("sfx") if sc.get("sfx") in SFX_KINDS else "none",
                     "highlight_words": hl, "peak": peak,
                     "scene_tag": str(sc.get("scene_tag") or t.replace("_", "-"))[:60],
                     "motion_prompt": str(sc.get("motion_prompt") or "")[:300]}
            c["scenes"].append(scene)
            for i in range(scene["start_i"], scene["end_i"] + 1):
                c["beats"].append({"i": i, "scene": k, "lead": i == scene["start_i"], "prompt": scene["bg_prompt"],
                                   "template": t, "pose": pose, "sfx": scene["sfx"], "peak": peak,
                                   "highlight": hl, "shot": "empty_scene", "hook_frame": i == a,
                                   "motion": "zoomIn", "particles": "none", "leak": False, "fix": ""})
    return data


AUTO_ORDER = ["parallax_contemplation", "journey_walk", "room_time_lapse", "dua_light"]


def _auto_scenes(c: dict, a: int, z: int, beats: list[dict]) -> list[dict]:
    """Scenes for a clip the planner returned without them: ~7.5 s chunks on phrase edges, a varied template order,
    the planner's own phrase prompt (if any) as the place."""
    a, z = max(0, a), min(len(beats) - 1, z)
    prompts = {int(b.get("i", -1)): str(b.get("prompt", "")) for b in c.get("beats", []) if isinstance(b, dict)}
    out, k = [], a
    while k <= z:
        e = k
        while e < z and beats[e]["end"] - beats[k]["start"] < 7.5:
            e += 1
        t = AUTO_ORDER[len(out) % len(AUTO_ORDER)]
        out.append({"start_i": k, "end_i": e, "template": t, "bg_prompt": prompts.get(k) or _default_bg(t),
                    "highlight_words": [h for b in c.get("beats", []) if isinstance(b, dict) and k <= int(b.get("i", -1)) <= e
                                        for h in (b.get("highlight") or []) if isinstance(h, str)][:2]})
        k = e + 1
    print(f"plan: no scenes in the answer – {len(out)} scenes made from the phrases", flush=True)
    return out


def _default_bg(template: str) -> str:
    return {"parallax_contemplation": "a calm open valley at dusk under a wide emerald sky with a glowing horizon",
            "pillars_drop": "a quiet night courtyard with a long empty stone terrace and a glowing horizon",
            "roots_growth": "a cross-section of quiet farmland earth at golden dusk",
            "room_time_lapse": "a quiet simple study room with a large wooden window at the end of the day",
            "journey_walk": "a long quiet country road crossing a calm valley at dusk",
            "dua_light": "a calm mosque courtyard at night with a tall arch and soft lanterns"}.get(template, "")


FILL_PROMPT = """Reels rejasida quyidagi iboralar uchun sahna yetishmayapti. Har biri uchun bitta beat yoz:
"prompt" – INGLIZ tilida BO'SH MUHIT (odamsiz) tavsifi, nafis 2D editorial flat-vektor / guash uslubida, zumrad
tun va oltin nur; "template" – parallax_contemplation|pillars_drop|roots_growth|room_time_lapse|journey_walk|dua_light.
Faqat JSON: {{"beats":[{{"i":0,"prompt":"...","template":"parallax_contemplation","highlight":[]}}]}}

IBORALAR:
{lines}
"""


def _fill_missing(data: dict, beats: list[dict]) -> dict:
    for c in data["clips"]:
        have = {int(b["i"]) for b in c["beats"]}
        miss = [i for i in range(c["start_i"], c["end_i"] + 1) if i not in have]
        for _ in range(2):
            if not miss:
                break
            print(f"plan: filling {len(miss)} missing beats", flush=True)
            lines = "\n".join(f"[{i}] {beats[i]['text']}" for i in miss)
            try:
                got = _loads_lenient(_ask_planner(FILL_PROMPT.format(lines=lines)))
                new = [b for b in (got.get("beats", []) if isinstance(got, dict) else got)
                       if isinstance(b, dict) and int(b.get("i", -1)) in miss]
            except Exception as e:  # noqa: BLE001
                print("plan fill failed:", str(e)[:120], flush=True)
                new = []
            c["beats"] = sorted(c["beats"] + new, key=lambda b: int(b["i"]))
            have = {int(b["i"]) for b in c["beats"]}
            miss = [i for i in miss if i not in have]
        if miss:  # the planner (Groq fallback) still skipped some: a safe default scene, never a failed reel
            print(f"plan: {len(miss)} beats got the default scene", flush=True)
            c["beats"] = sorted(c["beats"] + [_default_beat(i, k) for k, i in enumerate(miss)],
                                key=lambda b: int(b["i"]))
    return data


WIDEN_S = (35.0, 50.0)  # a too-short clip (Groq fallback: 11-25 s) is widened to this, on sentence edges
# a sentence that opens a new example or topic never joins the END of a clip (it would be cut off unfinished)
_NEW_TOPIC = re.compile(r"^\W*(mana|endi|masalan|misol|aytaylik|qarang|qarangki|bir kuni|hozir|keyin|keyingi|"
                        r"ikkinchi|uchinchi|yana bir|boshqa bir|kim\b)", re.I)


def _widen(a: int, z: int, beats: list[dict], lo: float = WIDEN_S[0], hi: float = WIDEN_S[1]) -> tuple[int, int]:
    """Grow beats[a..z] to lo-hi seconds without cutting a sentence: start on a sentence start, end on a sentence
    end, add whole sentences after it (then before it); only when the transcript has no punctuation to go by,
    phrase by phrase. A sentence that opens a new example / topic ("Mana hozir...", "Endi qarang...",
    "Masalan...") is never added after the clip: the clip stays on its finished thought and grows backwards."""
    n = len(beats)
    span = lambda x, y: beats[y]["end"] - beats[x]["start"]  # noqa: E731
    ends = lambda k: bool(_SENT_END.search(beats[k]["text"].strip()))  # noqa: E731
    starts_new = lambda k: bool(_NEW_TOPIC.match(beats[k]["text"]))  # noqa: E731
    k = a
    while k > 0 and not ends(k - 1) and span(k - 1, z) <= hi and a - k < 8:
        k -= 1
    if k == 0 or ends(k - 1):
        a = k
    k = z
    while k + 1 < n and not ends(k) and span(a, k + 1) <= hi and k - z < 8 and not starts_new(k + 1):
        k += 1
    if ends(k):
        z = k
    blocked = False
    while span(a, z) < lo and z + 1 < n:  # whole sentences after the clip (never a new example)
        if starts_new(z + 1):
            blocked = True
            break
        k = z + 1
        while k + 1 < n and not ends(k) and span(a, k + 1) <= hi:
            k += 1
        if span(a, k) > hi or not ends(k):
            break
        z = k
    while span(a, z) < lo and a > 0:  # ... then before it
        k = a - 1
        while k > 0 and not ends(k - 1) and span(k - 1, z) <= hi:
            k -= 1
        if span(k, z) > hi or (k > 0 and not ends(k - 1)):
            break
        a = k
    while not blocked and span(a, z) < lo and z + 1 < n and span(a, z + 1) <= hi and not starts_new(z + 1):
        z += 1  # no punctuation left: phrase by phrase
    return a, z


# a clip that opens with a recited / quoted prayer has no context ("Parvardigor, Senga..." - who says it?)
_QUOTE_START = re.compile(r"^\W*(parvardigor|parvardigoro|allohim|allohumma|yo rabb|yo alloh|ey alloh|ey parvardigor|"
                          r"rabbim|rabbana|rabbimiz)", re.I)


# a clip that opens by pointing back at what was said before it has no context: complete_start = 0, always
# ("Bizda yo'qmi shunaqasi?", "Shuning uchun...", "Mana buni...", "Shunday qilib...", "Chunki...")
_REFERS_BACK = re.compile(
    r"^\W*(bizda yoqmi shunaqa|shunaqa(si|lar|ni)?\b|shuning uchun|shu sababli|shu bois|shunday qilib|shundan keyin|"
    r"shunga\b|shuni\b|shular\b|mana bu(ni|nisi|lar)?\b|mana shu\b|ana bu\b|ana shu\b|ana u\b|osha\b|oshan\b|buni\b|bunisi|bunaqa|bular\b|"
    r"buning\b|bundan\b|unaqa|uni\b|ularni\b|ularning\b|demak|chunki|endi buning|yuqorida|aytganimdek|aytganimizdek)", re.I)
_DROP_APOS = str.maketrans("", "", "ʻʼ'`‘’")


def _refers_back(text: str) -> bool:
    """True when the phrase opens with a word that points to the previous sentence (no own context)."""
    return bool(_REFERS_BACK.match(text.lower().translate(_DROP_APOS)))


PLAN_LOCK_S = 1.5  # the planner may move a Completeness Gate edge by at most this much (sentence-edge tweaks)


def _lock_to_window(data: dict, beats: list[dict], win: "tuple[int, int] | None") -> dict:
    """The planner stays inside the span the Completeness Gate chose (pick_window): an edge moved by more than
    PLAN_LOCK_S seconds - or a start that refers back - is put back on the gate's edge (run 46947125338: pick
    368-387, planner 380-396)."""
    if not win or not isinstance(data, dict):
        return data
    wa, wz = win
    clips = data.get("clips") if isinstance(data.get("clips"), list) else []
    for c in clips[:1]:  # the gate picks ONE window: it binds the first clip (clips_per_lecture is 1)
        if not isinstance(c, dict):
            continue
        try:
            a, z = int(float(c["start_i"])), int(float(c["end_i"]))
        except (KeyError, TypeError, ValueError):
            a, z = wa, wz
        a0, z0 = a, z
        a = a if 0 <= a < len(beats) else wa
        z = z if 0 <= z < len(beats) else wz
        if abs(beats[a]["start"] - beats[wa]["start"]) > PLAN_LOCK_S or (a != wa and _refers_back(beats[a]["text"])):
            a = wa
        if abs(beats[z]["end"] - beats[wz]["end"]) > PLAN_LOCK_S:
            z = wz
        if z < a or beats[z]["end"] - beats[a]["start"] < beats[wz]["end"] - beats[wa]["start"] - 2 * PLAN_LOCK_S:
            a, z = wa, wz  # never shorter than the gate's span (a widened gate span stays widened)
        if (a, z) != (a0, z0) or c.get("start_i") != a or c.get("end_i") != z:
            print(f"plan: locked to the completeness gate {c.get('start_i')}-{c.get('end_i')} -> {a}-{z} "
                  f"(gate {wa}-{wz})", flush=True)
            c["start_i"], c["end_i"] = a, z
            c["beats"] = [b for b in c.get("beats", []) if isinstance(b, dict)
                          and isinstance(b.get("i"), (int, float)) and a <= int(b["i"]) <= z]
    return data


def _complete_span(a: int, z: int, beats: list[dict], hi: float = WIDEN_S[1]) -> tuple[int, int]:
    """Completeness gate: the clip starts on its own (no context-free quoted prayer as the first words - the
    sentence that introduces it is pulled in) and ends on a finished conclusion: the last phrase closes a sentence,
    and a sentence that opens a new example / topic in the second half is cut off together with everything after
    it (the end goes back to the finished sentence before it)."""
    ends = lambda k: bool(_SENT_END.search(beats[k]["text"].strip()))  # noqa: E731
    span = lambda x, y: beats[y]["end"] - beats[x]["start"]  # noqa: E731
    if _QUOTE_START.match(beats[a]["text"]) and a > 0:
        k = a - 1
        while k > 0 and not ends(k - 1) and span(k - 1, z) <= hi:
            k -= 1
        if (k == 0 or ends(k - 1)) and span(k, z) <= hi:
            a = k
    mid = beats[a]["start"] + span(a, z) * 0.4
    for k in range(a + 1, z + 1):  # a new example starting in the later part of the clip: cut it off
        if beats[k]["start"] >= mid and ends(k - 1) and _NEW_TOPIC.match(beats[k]["text"]):
            z = k - 1
            break
    if not ends(z):  # the last phrase does not close its sentence: back to the last finished sentence
        k = z
        while k > a and not ends(k):
            k -= 1
        if ends(k) and span(a, k) >= 0.6 * span(a, z):
            z = k
    return a, z


def _widen_clips(data: dict, beats: list[dict]) -> dict:
    """A clip shorter than WIDEN_S[0] (the Groq fallback likes 11-25 s) is widened instead of rejected."""
    for c in data["clips"]:
        a, z = int(c["start_i"]), int(c["end_i"])
        if beats[z]["end"] - beats[a]["start"] < WIDEN_S[0]:
            na, nz = _widen(a, z, beats)
            if (na, nz) != (a, z):
                print(f"plan: clip {a}-{z} ({beats[z]['end'] - beats[a]['start']:.0f}s) widened to {na}-{nz} "
                      f"({beats[nz]['end'] - beats[na]['start']:.0f}s)", flush=True)
                c["start_i"], c["end_i"] = na, nz
                c["beats"] = [b for b in c["beats"] if na <= int(b.get("i", -1)) <= nz]
        a, z = int(c["start_i"]), int(c["end_i"])
        na, nz = _complete_span(a, z, beats)
        if (na, nz) != (a, z):
            print(f"plan: completeness gate {a}-{z} -> {na}-{nz} ({beats[nz]['end'] - beats[na]['start']:.0f}s)",
                  flush=True)
            c["start_i"], c["end_i"] = na, nz
            c["beats"] = [b for b in c["beats"] if na <= int(b.get("i", -1)) <= nz]
    return data


def _default_beat(i: int, k: int) -> dict:
    """A phrase the planner could not cover: a calm empty scene in the reel's look."""
    t = ("parallax_contemplation", "journey_walk", "dua_light")[k % 3]
    return {"i": i, "prompt": _default_bg(t), "template": t, "pose": POSE_OK[t][0], "shot": "empty_scene",
            "hook_frame": False, "motion": "zoomIn", "particles": "none", "animate": False, "motion_prompt": "",
            "highlight": [], "leak": False, "fix": "", "lead": True, "scene": 1000 + i, "sfx": "none"}


def _check_plan(data: dict, beats: list[dict]) -> dict:
    """A weak/overloaded model sometimes returns a 15-second clip or skips most beats – reject that."""
    for c in data["clips"]:
        span = beats[c["end_i"]]["end"] - beats[c["start_i"]]["start"]
        want = c["end_i"] - c["start_i"] + 1
        if span < 0.75 * CFG["min_clip_s"]:
            raise ValueError(f"clip too short: {span:.0f}s")
        if len(c["beats"]) < 0.8 * want:
            raise ValueError(f"only {len(c['beats'])}/{want} beats planned")
    return data


# STYLE_V comes from style_dna.py (older cached plans are re-made – unless their pictures are already drawn)

MAX_HOOK_FRAMES = 1  # v8: the opening scene is the hook / cover


def _shape_plan(data: dict) -> dict:
    """The first phrase of every clip opens the reel (hook frame = its first scene); log the scene mix."""
    for c in data["clips"]:
        c["beats"].sort(key=lambda b: int(b["i"]))
        for k, b in enumerate(c["beats"]):
            b["hook_frame"] = k == 0
        print(f"plan: {len(c.get('scenes', []))} scenes – {shot_mix(c)}", flush=True)
    return data


def shot_mix(clip: dict) -> str:
    """'roots_growth:1,dua_light:1,...' – which scene templates a reel uses (analytics)."""
    n: dict[str, int] = {}
    for sc in clip.get("scenes", []):
        n[sc["template"]] = n.get(sc["template"], 0) + 1
    return ",".join(f"{k}:{v}" for k, v in sorted(n.items(), key=lambda kv: -kv[1]))


def hook_beat(clip: dict) -> dict | None:
    """The opening hook-frame beat of a clip (None for plans made before STYLE_V 3)."""
    return next((b for b in sorted(clip.get("beats", []), key=lambda b: int(b["i"])) if b.get("hook_frame")), None)


PICK_PROMPT = """Sen Instagram Reels muharririsan. Quyida {speaker} ma'ruzasining iboralari: [index] start-end matn.
Reels uchun {min_s}-{max_s} soniyalik 5 ta ENG YAXSHI nomzod parchani top (bir-biriga kirmasin). Har biri gap
boshidan boshlansin, nuqta bilan tugasin. YAKUN QOIDASI: parcha faqat TUGALLANGAN xulosa yoki ritorik savol bilan
tugasin ("Bilasizmi shuning ne'matligini?"); yangi misol yoki yangi mavzu boshlaydigan gap ("Mana hozir...",
"Endi qarang...", "Masalan...", "Kim ... keldi?") parcha OXIRIGA hech qachon kirmasin – parcha undan oldin tugaydi.
Siyosiy, bahsli yoki kontekstsiz noto'g'ri tushuniladigan joylarni olma.
Tomoshabin: 18-44 yoshli (asosan 25-34) o'zbek yoshlari – ish, qarz, oila, sinov va charchoq bilan yashayotgan
shahar odami. Eng yaxshi ishlagan reel: "Sen yomon deb o'ylagan narsang orqasida yaxshilik bor" – tasalli beruvchi,
"sen"ga to'g'ridan gapiruvchi, hamma o'zini topadigan fikr; odamlar uni og'ir damdagi yaqiniga yuborgan va saqlagan.
Eng ko'p ko'rilgan va ulashilgan reellar: "Og'ir odamlar bilan muloqot" (26.7k ko'rish, 1.8% ulashish) va
"Sinovlar ortidagi yaxshilik" (6.5k), qorong'u 2D uslubdagi 35.2k reel. MAVZU FILTRI – 4 ta VIRAL USTUN:
- 9-10 ball faqat shu 4 ustunga (odamlar bir-biriga DM'da yuboradi):
  (1) og'ir odamlar bilan muomala va zaharli muhit;
  (2) sinovlar va sabr ortidagi hikmat;
  (3) ichki xotirjamlik, qalb pokligi va shukr;
  (4) tanbehsiz hayotiy oqibat va oila / haq mas'uliyati (nasihat-ayblovsiz, aniq hayotiy natija bilan).
- Past ball (1-3): nazariy/atamaviy ta'riflar ("Tavfiq nima?", "Fitratning ta'rifi", lug'aviy ma'no) va
  tomoshabinni ayblovchi/so'roqqa tutuvchi savollar ("Umringizni nimaga sarflayapsiz?",
  "O'zingizga ortiqcha ishonib yubormadingizmi?", "Nega namoz o'qimaysiz?").
- USTUN: hayotiy muomala, sabr, tasalli yoki ANIQ XULOSA bilan boshlanadigan parcha ("Og'ir odam bilan gaplashganda
  avval o'zingizni asrang", "Sinov – Allohning sizni unutmaganining belgisi").
- Parcha BIRINCHI 3 SONIYADA hayotiy savol yoki kuchli fikr bilan boshlansin, kirish-muqaddimasiz.
Har birini 1-10 baholа:
- "topic": parcha 4 ta viral ustundan biriga qanchalik mos (aniq mos = 9-10; ta'rif yoki ayblov = 1-3)
- "pillar": 1|2|3|4 (mos ustun raqami) yoki 0
- "hook": birinchi 3 soniya qanchalik darhol ushlaydi (hayotiy savol, kuchli fikr, "siz"ga tasalli, aniq holat;
  ta'rif bilan yoki ayblovchi savol bilan boshlansa = 1-3)
- "clear": oldingi kontekstsiz to'liq tushunarlimi, bitta fikr oxirigacha yetkazilganmi
- "emotion": his-tuyg'u, hayotiylik, tomoshabin o'zini ko'radimi
- "accuse": 1 agar parcha (yoki uning birinchi gapi) tomoshabinni ayblovchi/so'roqqa tutuvchi savol bilan
  boshlansa, aks holda 0
- "send": odam buni qiyin damdagi yaqiniga YUBORARMIDI yoki keyin o'qish uchun SAQLARMIDI? (tasalli, umid, nazarni
  o'zgartiruvchi bir jumla; "sen/siz"ga murojaat; hamma o'zini topadigan holat). Uchinchi shaxsni (yoshlar, ayollar,
  boylar) tanqid qiluvchi, nasihat-ayblov ohangidagi parchalarga past ber.
- "arabic_s": parchada tomoshabin o'qib tushunmaydigan arabcha tilovat/transliteratsiya necha soniya (taxminan)
- COMPLETENESS GATE (qat'iy, 1 yoki 0):
  "complete_start": 1 faqat parcha O'Z-O'ZIDAN tushunarli boshlansa. 0 – agar kim aytayotgani noma'lum
    iqtibos/duo bilan ("Parvardigor, Senga hamdu sano..." – kim aytdi?), "u", "bu", "shuning uchun" kabi
    oldingi gapga bog'liq so'z bilan ("Bizda yo'qmi shunaqasi?", "Shuning uchun...", "Mana buni...",
    "Shunday qilib...", "Chunki...") yoki gapning o'rtasidan boshlansa. Bunday nomzodni kod baribir rad etadi.
  "complete_end": 1 faqat parcha BITTA yaxlit fikrni ochib, aniq xulosa yoki ritorik savol bilan TUGASA.
    0 – agar oxirida yangi misol/mavzu boshlansa ("Mana hozir...", "Endi qarang...", "Masalan...") yoki fikr
    tugamay qolsa. 0 bo'lgan nomzod rad etiladi: start_i/end_i ni shunday tanlaki, ikkalasi ham 1 bo'lsin.
Faqat JSON: {{"candidates":[{{"start_i":0,"end_i":0,"topic":0,"pillar":0,"hook":0,"clear":0,"emotion":0,"send":0,"accuse":0,"arabic_s":0,"complete_start":1,"complete_end":1,"why":"..."}}]}}

IBORALAR:
{transcript}
"""


def pick_window(beats: list[dict], d: Path) -> tuple[int, int] | None:
    """Score 5 candidate clips of the lecture, return the best one's beat range (cached in pick.json)."""
    out = d / "pick.json"
    if not out.exists():
        transcript = "\n".join(f"[{b['i']}] {b['start']:.1f}-{b['end']:.1f} {b['text']}" for b in beats)
        try:
            data = _loads_lenient(_ask_planner(PICK_PROMPT.format(
                speaker=CFG["speaker"], min_s=CFG["min_clip_s"], max_s=CFG["max_clip_s"], transcript=transcript)))
            cands = data.get("candidates", data) if isinstance(data, dict) else data
        except Exception as e:  # noqa: BLE001
            print("pick: failed, the planner chooses on its own:", str(e)[:120], flush=True)
            return None
        good = []
        raw = cands if isinstance(cands, list) else []
        if not raw:
            print(f"pick: no candidates in the answer ({str(data)[:120]!r})", flush=True)
        for c in raw:
            try:
                a, z = int(c["start_i"]), int(c["end_i"])
                parts = {k: float(c.get(k, 0)) for k in ("hook", "clear", "emotion", "send", "topic", "accuse")}
                arabic_s = float(c.get("arabic_s", 0))
            except (KeyError, TypeError, ValueError) as e:
                print(f"pick: candidate skipped (bad fields: {e}): {str(c)[:100]}", flush=True)
                continue
            if not 0 <= a <= z < len(beats):
                print(f"pick: candidate {a}-{z} skipped (outside 0-{len(beats) - 1})", flush=True)
                continue
            if str(c.get("complete_start", 1)) in ("0", "False", "false") \
                    or str(c.get("complete_end", 1)) in ("0", "False", "false"):
                print(f"pick: candidate {a}-{z} skipped (completeness gate: start "
                      f"{c.get('complete_start', 1)}, end {c.get('complete_end', 1)})", flush=True)
                continue
            if beats[z]["end"] - beats[a]["start"] < WIDEN_S[0]:  # Groq fallback: often 11-25 s
                na, nz = _widen(a, z, beats)
                print(f"pick: candidate {a}-{z} ({beats[z]['end'] - beats[a]['start']:.0f}s) widened to {na}-{nz} "
                      f"({beats[nz]['end'] - beats[na]['start']:.0f}s)", flush=True)
                a, z = na, nz
            ca, cz = _complete_span(a, z, beats)
            if (ca, cz) != (a, z):
                print(f"pick: candidate {a}-{z} -> {ca}-{cz} (completeness gate)", flush=True)
                a, z = ca, cz
            if _refers_back(beats[a]["text"]):
                print(f"pick: candidate {a}-{z} skipped (complete_start 0: starts by referring back - "
                      f"{beats[a]['text'][:40]!r})", flush=True)
                continue
            sc = (1.5 * parts["hook"] + parts["clear"] + parts["emotion"] + 1.5 * parts["send"]
                  + 2 * (parts["topic"] if "topic" in c else 5))
            sc -= 0.4 * max(0.0, arabic_s - 6)  # unreadable recitation = viewers leave
            sc -= 12 * min(1.0, parts["accuse"])  # an accusing opening loses the viewer at once
            # dense speech kept viewers moving in the best reel (2.3 words/s vs 1.4-1.8 in the older ones)
            words = sum(len(b["text"].split()) for b in beats[a:z + 1])
            rate = words / max(1.0, beats[z]["end"] - beats[a]["start"])
            sc += 2 * min(1.0, max(0.0, (rate - 1.6) / 0.7))
            if beats[z]["end"] - beats[a]["start"] < 0.75 * CFG["min_clip_s"]:
                print(f"pick: candidate {a}-{z} skipped (still {beats[z]['end'] - beats[a]['start']:.0f}s)", flush=True)
                continue
            good.append({**c, "start_i": a, "end_i": z, "score": round(sc, 1)})
        good.sort(key=lambda c: -c["score"])
        out.write_text(json.dumps(good, ensure_ascii=False, indent=1))
        for c in good:
            print(f"pick: {c['start_i']}-{c['end_i']} score {c['score']} (topic {c.get('topic', '-')}, hook "
                  f"{c.get('hook', '-')}, accuse {c.get('accuse', 0)}) – {str(c.get('why', ''))[:80]}", flush=True)
        if not good:
            print("pick: no valid candidate – the planner chooses on its own", flush=True)
    else:
        print(f"pick: cached ({out.name})", flush=True)
    good = json.loads(out.read_text())
    if good:
        print(f"pick: chosen {good[0]['start_i']}-{good[0]['end_i']} score {good[0]['score']}", flush=True)
    return (good[0]["start_i"], good[0]["end_i"]) if good else None


def plan(beats: list[dict], d: Path, queue: bool = True) -> dict:
    out = d / "plan.json"
    if out.exists() and ((old := json.loads(out.read_text())).get("style_v", 1) < STYLE_V
                         or not all(c.get("scenes") for c in old.get("clips", [{}]))):
        out.unlink()  # planned in an older look (v7 phrase-by-phrase pictures): v8 plans scenes from scratch
        print("plan: cached plan is in the old style – planning again", flush=True)
    if queue and not out.exists():
        try:
            import flow_queue

            if (queued := flow_queue.plan_for(d.name)) and all(c.get("scenes") for c in queued.get("clips", [{}])):
                out.write_text(json.dumps(queued, ensure_ascii=False, indent=1))
                print("plan: taken from the Flow queue (pictures already drawn for it)", flush=True)
        except Exception as e:  # noqa: BLE001
            print("flow queue unavailable:", e, flush=True)
    if out.exists():
        try:
            return _check_plan(json.loads(out.read_text()), beats)
        except Exception as e:  # noqa: BLE001 – a bad cached plan is re-made
            print("cached plan rejected:", e, flush=True)
    win = pick_window(beats, d)
    # plan only around the best candidate (a few phrases of slack on both sides for clean sentence edges)
    shown = beats[max(0, win[0] - 3): win[1] + 4] if win else beats
    transcript = "\n".join(f"[{b['i']}] {b['start']:.1f}-{b['end']:.1f} {b['text']}" for b in shown)
    import veo

    prompt = PLAN_PROMPT.format(speaker=CFG["speaker"], n=CFG["clips_per_lecture"], min_s=CFG["min_clip_s"],
                                max_s=CFG["max_clip_s"], max_anim=CFG["max_animated_beats"], transcript=transcript,
                                veo_n=CFG.get("veo_clips_per_reel", veo.VEO_CLIPS_PER_REEL))
    if CFG["planner"] == "gemini" or CFG["image_providers"][0] == "gemini":
        if not _KEYS:
            sys.exit("::error::Gemini kaliti yo'q: repo Settings → Secrets → Actions → 'Repository secrets' ga "
                     "GEMINI_API_KEYS nomi bilan qo'ying (Environment secrets emas).")
    data = None
    for attempt in range(3):
        text = None
        try:
            text = _ask_planner(prompt)
            raw = _loads_lenient(text)
            norm = _lock_to_window({"clips": raw} if isinstance(raw, list) else raw, beats, win)
            data = _scenes_to_beats(_lock_to_window(_widen_clips(_normalise_plan(_scenes_to_beats(norm, beats),
                                                                                 len(beats)), beats), beats, win),
                                    beats)
            if not all(c.get("scenes") for c in data["clips"]):
                raise ValueError("plan without scenes")
            if any(c["end_i"] - c["start_i"] + 1 > len(c["beats"]) for c in data["clips"]):
                data = _fill_missing(data, beats)
            data = _check_plan(data, beats)
            break
        except Exception as e:  # noqa: BLE001
            print(f"plan rejected (attempt {attempt + 1}): {e}; head: {(text or '')[:200]!r}", flush=True)
            data = None
    if not data:
        sys.exit("::error::Reja JSON'ini o'qib bo'lmadi")
    data = _shape_plan(data)
    data["style_v"] = STYLE_V
    out.write_text(json.dumps(data, ensure_ascii=False, indent=1))
    return data


# ------------------------------------------------------------------ 6
def download(url: str, dest: Path) -> None:
    with urllib.request.urlopen(url, timeout=120) as r:
        dest.write_bytes(r.read())


def gen_image(prompt: str, dest: Path, ref: "list[Path] | Path | None" = None) -> str | None:
    """Tries the providers in CFG["image_providers"] in order. Saves to dest.
    Returns a hosted URL when the provider gives one (needed for fal image-to-video)."""
    last = None
    for prov in [p for p in CFG["image_providers"] if p != "kaggle"]:
        try:
            if prov == "cloudflare":
                cloudflare_image(prompt, dest)
                return None
            if prov == "gemini":
                gemini_image(prompt, dest, ref)
                return None
            if prov == "fal":
                return fal_image(prompt, dest)
        except Exception as e:  # noqa: BLE001 – fall through to the next provider
            last = e
            print(f"{prov} failed: {str(e)[:200]}", flush=True)
    raise RuntimeError(f"all image providers failed: {last}")


QA_PROMPT = ("You are checking the BACKGROUND picture of an Islamic short video in the Hybrid Bashar 2.5D look. "
             "Answer ONLY JSON "
             '{"has_person": true|false, "has_visible_face": true|false, "raw_photo": true|false, '
             '"clipart": true|false, "neon": true|false, "text": true|false, "signature": true|false, '
             '"collage": true|false, "rotated": true|false, "garbled": true|false, "industrial": true|false}. '
             "The wanted look: clean flat 2D vector motion-graphics illustration: smooth geometric shapes, no ink "
             "outlines, no brushstrokes, soft atmospheric gradients and a gentle golden glow; deep night emerald-teal "
             "with warm golden light. The picture must be an "
             "EMPTY PLACE: a character is composited on top of it later. "
             "has_person = true (REJECT) if ANY person, human figure, silhouette, crowd, child, hand or body part "
             "is visible anywhere, even small, far away, in a window or as a statue-like shape. "
             "has_visible_face = true (REJECT) if any face, eye, nose or mouth is visible. "
             "raw_photo = true (REJECT) if it looks photorealistic: a camera photo, stock photo, photoreal film "
             "still or 3D CGI render. Answer true whenever in doubt. "
             "clipart = true (REJECT) for a PowerPoint, icon-set or infographic look with no atmosphere or light "
             "gradients (clean flat vector shapes with soft gradients are correct). "
             "neon = true (REJECT) for neon / fluorescent colours (hot pink, electric blue, acid green glow) - "
             "EXCEPT a plain flat green window pane, which is wanted in room pictures. "
             "HARD RULES (answer true whenever in doubt): rotated = the picture is turned sideways or upside down, "
             "gravity does not point to the bottom edge; garbled = any garbled text, fake letters or "
             "pseudo-writing. text = any letters, numbers, calligraphy, Arabic-looking script, signs, logos or "
             "written symbols inside the scene. signature = a small handwritten signature or initials near an edge "
             "(check the enlarged bottom edge). collage = split screen, collage, picture-in-picture or unrelated "
             "objects glued together. industrial = gears, machinery, robots, factory equipment.")


def qa_images_note(master: bool) -> tuple[str, int]:
    """Which attached image is which: [master frame] candidate, bottom strip."""
    parts = []
    m = 1 if master else 0
    if master:
        parts.append("Image 1 is the MASTER STYLE REFERENCE (the approved frame 1 of the same reel) - use it ONLY "
                     "for the style comparison.")
    c = m + 1
    parts.append(f"Image {c} is the candidate picture: judge every key on Image {c} only; Image {c + 1} is the "
                 f"bottom edge of Image {c}, enlarged.")
    if master:
        # Style Lock layer 2: from frame 2 on, the approved frame 1 travels with every candidate
        parts.append(f'Also answer "style": true|false. HARD RULE: Compare Image {c} (candidate) against Image {m} '
                     "(master style reference). Reject immediately if the art medium, brush/line texture, color "
                     "temperature, or background style looks like a different artist or different style. style = "
                     "true in that case (and whenever in doubt); different content, scene or camera angle is fine.")
    return " " + " ".join(parts), c

def _qa_scene(scene: str) -> str:
    if not scene:
        return ""
    return (' Also answer "offtopic": true|false. The picture was drawn for this scene: "' + scene[:400].replace('"', "'")
            + '". offtopic = true only when its MAIN subject is clearly missing or replaced by something unrelated '
            "(e.g. gears or a potted seedling instead of a flying bird); a different camera angle, extra calm "
            "details or a missing minor object are fine.")


def crop_signature(path: Path) -> None:
    tmp = path.with_suffix(".crop.jpg")
    sh("ffmpeg", "-y", "-loglevel", "error", "-i", str(path), "-vf",
       "crop=iw*0.84:ih*0.84:iw*0.08:0,scale=1080:1920:flags=lanczos", "-q:v", "3", str(tmp))
    tmp.replace(path)


_GROQ_VISION: list[str] = []


def groq_vision_model() -> str:
    """Pick a vision model that Groq actually serves today (their line-up changes)."""
    if not _GROQ_VISION:
        from groq import Groq

        want = CFG.get("groq_vision_model", "")
        try:
            ids = [m.id for m in Groq().models.list().data]
        except Exception:  # noqa: BLE001
            ids = []
        hints = ("vision", "scout", "maverick", "-vl", "vl-", "llava", "pixtral", "gemma-3")
        pick = want if want in ids else next((i for i in ids if any(h in i.lower() for h in hints)), want)
        print("qa: groq vision model ->", pick, flush=True)
        _GROQ_VISION.append(pick)
    return _GROQ_VISION[0]


def qa_groq(images: list[Path], prompt: str) -> dict | None:
    if not os.environ.get("GROQ_API_KEY"):
        return None
    import base64

    from groq import Groq

    def url(p: Path) -> str:
        return f"data:{_mime(p)};base64," + base64.b64encode(p.read_bytes()).decode()
    try:
        r = Groq().chat.completions.create(
            model=groq_vision_model(),
            response_format={"type": "json_object"},
            messages=[{"role": "user", "content": [
                *[{"type": "image_url", "image_url": {"url": url(p)}} for p in images],
                {"type": "text", "text": prompt}]}])
        return _loads_lenient(r.choices[0].message.content)
    except Exception as e:  # noqa: BLE001
        print("groq qa failed:", str(e)[:120], flush=True)
        return None


def qa_image(path: Path, scene: str = "", master: Path | None = None) -> list[str]:
    """Free Gemini Flash vision check. Returns the problems found ([] = ok, also when the check itself fails).
    scene = the beat's own scene description: the picture must show its main subject (offtopic otherwise).
    master = the reel's approved frame 1: sent first, the candidate is rejected ("style") when it looks like
    another artist or another style. Any visible face, phone / hands POV, raw photo look or missing shadow-vs-amber
    contrast is rejected ("has_visible_face", "phone_hands", "raw_photo", "low_contrast")."""
    if not CFG.get("qa_images") or not _KEYS:
        return []
    from google.genai import types

    try:
        strip = path.with_suffix(".strip.jpg")
        sh("ffmpeg", "-y", "-loglevel", "error", "-i", str(path), "-vf", "crop=iw:ih*0.16:0:ih*0.84,scale=1600:-2",
           str(strip))
        if master is not None and (not master.exists() or master.resolve() == path.resolve()):
            master = None
        images = ([master] if master else []) + [path, strip]
        prompt = QA_PROMPT + qa_images_note(bool(master))[0] + _qa_scene(scene)
        v = None
        models = [m for m in [CFG.get("gemini_qa_model")] + CFG.get("gemini_qa_fallbacks", []) + [CFG["gemini_text_model"]]
                  + MODEL_FALLBACKS if m]
        parts = [*(types.Part.from_bytes(data=p.read_bytes(), mime_type=_mime(p)) for p in images), prompt]
        last = None
        for model in dict.fromkeys(models):  # lite models have a much larger free daily quota
            def look(key: str, model: str = model):
                r = _client(key).models.generate_content(
                    model=model, contents=parts,
                    config=types.GenerateContentConfig(response_mime_type="application/json"))
                return _loads_lenient(r.text)

            try:
                v = _KEYS.call(look, model=model, what=f"qa {model}", busy_limit=2)
                break
            except Exception as e:  # noqa: BLE001 - the next model
                last = e
        if v is None:
            v = qa_groq(images, prompt)  # free Groq vision as the second opinion
        if v is None:
            raise last
        strip.unlink(missing_ok=True)
        if v.get("signature") and not v.get("text"):
            crop_signature(path)  # cheap fix: zoom in from the top, the edge with the scribble falls outside
            print(f"qa: {path.name} signature cropped away", flush=True)
        if v.get("garbled"):  # hard rule: garbled AI writing counts as text
            v["text"] = True
        if v.get("face"):  # a model answering with the old key name
            v["has_visible_face"] = True
        return [k for k in ("has_person", "has_visible_face", "raw_photo", "clipart", "neon", "text",
                            "collage", "rotated", "industrial", "offtopic", "style")
                if v.get(k) and (k != "offtopic" or scene) and (k != "style" or master)]
    except Exception as e:  # noqa: BLE001 – QA must never block the video
        print("qa skipped:", str(e)[:120], flush=True)
        return []


# sideways picture / garbled AI writing / another artist's style: deleted at once, never kept as a fallback
# v6 standard: a face, a phone / hands POV, a raw photo look, no shadow-vs-amber contrast, a flat medium: also
# deleted at once and redrawn
LOOK_REJECT = {"has_person", "has_visible_face", "raw_photo", "clipart", "neon"}  # v8: an empty Bashar place
HARD_REJECT = {"rotated", "text", "style"} | LOOK_REJECT
SEVERE = {"text", "collage", "rotated", "industrial", "offtopic", "style"} | LOOK_REJECT  # never shipped: the beat holds a neighbour's picture instead


def qa_hint(problems: list[str]) -> str:
    """Extra prompt text that fixes what QA found."""
    fixes = {
        "has_person": "absolutely NO person, figure, silhouette or crowd anywhere - an empty place only",
        "has_visible_face": "no face, eye, nose or mouth anywhere - no people at all",
        "raw_photo": "NOT photorealistic, not a photo, not 3D - a clean flat 2D vector illustration",
        "clipart": "not a PowerPoint or icon look: layered flat vector shapes with soft atmospheric gradients and glow",
        "neon": "no neon colours: only deep emerald-teal, warm golden light, earth and stone tones",
        "text": "absolutely no letters, symbols or writing anywhere",
        "collage": "one single continuous scene, no split screen, no collage",
        "rotated": "normal upright orientation, level horizon, ground at the bottom of the picture",
        "industrial": "no gears, machinery or mechanical objects; a natural, calm place",
        "offtopic": "the place described above must clearly be the main subject",
        "style": "exactly the same illustration style as the master frame: flat vector shapes, soft gradients, palette",
    }
    return "".join(f" IMPORTANT: {fixes[k]}." for k in problems if k in fixes)


def gen_checked(prompt: str, dest: Path, ref: "list[Path] | Path | None" = None, scene: str = "",
                master: Path | None = None) -> str | None:
    """Generate, QA, regenerate (at least 2 times) when a face, text or a foreign style shows up. A picture that
    still has a severe problem after the last try is deleted and raises (the beat then holds the previous picture).
    master = the reel's approved frame 1, compared against by the QA."""
    extra = ""
    url = None
    problems: list[str] = []
    for attempt in range(max(CFG.get("qa_retries", 2), 2) + 1):
        url = gen_image(prompt + extra, dest, ref)
        problems = qa_image(dest, scene, master)
        if not problems:
            return url
        print(f"qa: {dest.name} has {problems}, retry {attempt + 1}", flush=True)
        if attempt == 0 and HARD_REJECT & set(problems):
            dest.unlink(missing_ok=True)  # rejected at once: never kept as a fallback
        extra = qa_hint(problems)
    if set(problems) & SEVERE:
        dest.unlink(missing_ok=True)
        raise RuntimeError(f"QA rejected {dest.name} after all retries: {problems}")
    return url


def cloudflare_image(prompt: str, dest: Path) -> None:
    """Cloudflare Workers AI FLUX.1 [schnell] – free daily allowance (10k neurons ≈ 100 images at 8 steps).
    The model only returns square images, so the prompt asks for a centred subject and we crop to 9:16."""
    import base64
    import time

    acc = (os.environ.get("CF_ACCOUNT_ID") or "").strip()
    tok = (os.environ.get("CF_API_TOKEN") or "").strip()
    if not acc or not tok:
        raise RuntimeError("CF_ACCOUNT_ID / CF_API_TOKEN not set")
    if not re.fullmatch(r"[0-9a-f]{32}", acc):
        m = re.search(r"(?<![0-9a-fA-F])[0-9a-fA-F]{32}(?![0-9a-fA-F])", acc)
        if m:  # e.g. a dashboard URL or "Account ID: ..." was pasted
            acc = m.group(0).lower()
        else:
            kinds = {"hex": sum(c in "0123456789abcdef" for c in acc), "UPPER": sum(c.isupper() for c in acc),
                     "other_letters": sum(c.isalpha() and c.lower() not in "abcdef" for c in acc),
                     "symbols": "".join(sorted({c for c in acc if not c.isalnum()}))}
            raise RuntimeError(f"CF_ACCOUNT_ID formati noto'g'ri: {len(acc)} belgi, tarkibi {kinds} "
                               "(32 ta 0-9a-f bo'lishi kerak)")
    url = f"https://api.cloudflare.com/client/v4/accounts/{acc}/ai/run/{CFG['cloudflare_model']}"
    body = {"prompt": (prompt + " Main subject centred in a tall vertical composition.")[:2048],
            "steps": CFG["cloudflare_steps"]}
    for attempt in range(4):
        req = urllib.request.Request(url, data=json.dumps(body).encode(), method="POST",
                                     headers={"Authorization": f"Bearer {tok}", "Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                data = json.load(r)
            break
        except urllib.error.HTTPError as e:
            msg = e.read().decode(errors="replace")[:300]
            if e.code == 429 and attempt < 3:
                time.sleep(15 * (attempt + 1))
                continue
            if "NSFW" in msg and attempt < 3:
                # false positive on an innocent prompt: fall back to a calm, generic scene in the same style
                body["prompt"] = ("A calm landscape with a small distant figure walking on a path, seen from behind. "
                                  + STYLE)[:2048]
                print("cloudflare: NSFW false positive, using a generic scene", flush=True)
                continue
            raise RuntimeError(f"cloudflare {e.code}: {msg}") from None
    img = (data.get("result") or {}).get("image")
    if not img:
        raise RuntimeError(f"cloudflare: no image ({str(data)[:200]})")
    raw = dest.with_suffix(".square.jpg")
    raw.write_bytes(base64.b64decode(img))
    # centre crop to 9:16 and upscale to 1080x1920
    sh("ffmpeg", "-y", "-loglevel", "error", "-i", str(raw), "-vf",
       "crop=ih*9/16:ih,scale=1080:1920:flags=lanczos", "-q:v", "3", str(dest))
    raw.unlink()


def fal_image(prompt: str, dest: Path) -> str:
    import fal_client

    res = fal_client.subscribe(CFG["image_model"], arguments={
        "prompt": prompt, "image_size": {"width": 1080, "height": 1920}, "num_images": 1,
        "enable_safety_checker": True})
    url = res["images"][0]["url"]
    download(url, dest)
    return url


_CLIENTS: dict = {}


def _client(key: str):
    from google import genai

    if key not in _CLIENTS:
        from google.genai import types

        # a 503 "overloaded" call can hang for 20 min without a deadline (run 46287592138): 3 min max per call
        _CLIENTS[key] = genai.Client(api_key=key, http_options=types.HttpOptions(timeout=180_000))
    return _CLIENTS[key]


def _mime(p: Path) -> str:
    return "image/png" if p.suffix.lower() == ".png" else "image/jpeg"


def _refs(ref) -> list[Path]:
    return [r for r in ([ref] if isinstance(ref, Path) else (ref or [])) if r and r.exists()]


def gemini_image(prompt: str, dest: Path, ref: "list[Path] | Path | None") -> None:
    """Nano Banana 2. `ref` = the reel's master frame and/or the main character's anchor photo.
    Several keys (one per Google account) are tried in turn when one runs out of quota."""
    import time
    from google import genai
    from google.genai import types

    contents: list = []
    notes = []
    for k, r in enumerate(_refs(ref), 1):
        contents.append(types.Part.from_bytes(data=r.read_bytes(), mime_type=_mime(r)))
        notes.append(f"Attached image {k} is the MASTER STYLE FRAME of this reel: shoot the new picture with "
                         "exactly the same clean flat 2D vector look - smooth shapes, soft gradients, emerald-teal shade, "
                         "golden-amber light. Take only its look, not its content (and no people).")
    if notes:
        prompt = " ".join(notes) + " Create a NEW picture of this scene: " + prompt
    contents.append(prompt)
    def draw(key: str) -> bytes:
        r = _client(key).models.generate_content(
            model=CFG["gemini_image_model"], contents=contents,
            config=types.GenerateContentConfig(
                response_modalities=["IMAGE"], image_config=types.ImageConfig(aspect_ratio="9:16", image_size="2K")))
        for part in r.candidates[0].content.parts:
            if part.inline_data is not None:
                return part.inline_data.data
        raise RuntimeError("no image in response (safety block?)")

    last = None
    for attempt in range(3):
        try:
            dest.write_bytes(_KEYS.call(draw, model=CFG["gemini_image_model"], what="gemini image"))
            return
        except NoHealthyKey as e:  # every key dead or out of quota: no point in waiting
            raise RuntimeError(f"gemini image failed: {e}") from None
        except Exception as e:  # noqa: BLE001 - safety block / odd answer: try again
            last = e
            print("gemini image:", _KEYS.sanitize(str(e))[:160], flush=True)
        time.sleep(10 * (attempt + 1))
    raise RuntimeError(f"gemini image failed: {_KEYS.sanitize(str(last))[:200]}")


def gen_video(image: str | Path, motion_prompt: str, dest: Path) -> None:
    """fal.ai image-to-video (optional, needs FAL_KEY). CFG["i2v_model"] picks Kling / Hailuo / Veo;
    a local picture is uploaded first."""
    import fal_client

    url = image if isinstance(image, str) else fal_client.upload_file(str(image))
    model = CFG["i2v_model"]
    args = {"image_url": url, "prompt": motion_prompt + ". " + CFG["i2v_suffix"]}
    if "kling" in model:
        args |= {"duration": "5", "negative_prompt": "face, facial features, text, distortion, morphing, fast camera"}
    elif "veo" in model:
        args |= {"duration": "8s", "generate_audio": False}
    res = fal_client.subscribe(model, arguments=args)
    download(res["video"]["url"], dest)


def mark_key_beats(beats: list[dict], n: int) -> list[dict]:
    """Hook + ending get real motion: the first two and the last two beats (at most n). The planner's own
    choice no longer matters – these are the frames that decide whether people watch and remember."""
    if n <= 0 or not beats:
        return []
    head = beats[: (n + 1) // 2]
    tail = [b for b in beats[-(n // 2):] if b not in head] if n // 2 else []
    keys = (head + tail)[:n]
    for b in keys:
        b["animate"] = True
        b["motion_prompt"] = b.get("motion_prompt") or "subtle natural motion: cloth, light and leaves gently moving"
    return keys


SPARE = 1000  # beat index offset for spare Kaggle variants
REDO = 5000  # beat index offset for Flow pictures QA rejected and the Mac draws again (same style, same model)


def beat_durations(beats: list[dict]) -> dict[int, float]:
    out = {}
    for a, b in zip(beats, beats[1:]):
        out[a["i"]] = max(0.5, b.get("_t", 0) - a.get("_t", 0))
    if beats:
        out[beats[-1]["i"]] = 3.0
    return out


def fit_clip(src: Path, dest: Path, target_s: float) -> None:
    """Upscale a Wan clip to 1080x1920 and fit it to the beat: slow down up to 1.6x, then hold the last frame."""
    dur = float(sh("ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(src)).strip())
    slow = min(max(target_s / dur, 1.0), 1.6)
    hold = max(0.0, target_s - dur * slow) + 0.2
    sh("ffmpeg", "-y", "-loglevel", "error", "-i", str(src), "-an", "-vf",
       f"deshake=rx=32:ry=32:edge=mirror,setpts={slow:.3f}*PTS,scale=1080:1920:force_original_aspect_ratio=increase:flags=lanczos,crop=1080:1920,"
       f"tpad=stop_mode=clone:stop_duration={hold:.2f},fps=30",
       "-c:v", "libx264", "-crf", "18", "-preset", "veryfast", "-pix_fmt", "yuv420p", str(dest))


def flow_fix(src: Path, tmp: Path) -> Path | None:
    """Flow sometimes returns a landscape picture or paints a white passe-partout around it.
    Landscape -> None (redrawn elsewhere). A light margin on all four sides is cut off."""
    from PIL import Image, ImageOps

    im = Image.open(src).convert("RGB")
    w, h = im.size
    if w > h * 0.75:  # not a vertical picture
        return None
    # near-white pixels -> 0, everything else -> 255; the bounding box is the painting without its frame
    mask = ImageOps.grayscale(im).point(lambda v: 0 if v > 232 else 255)
    box = mask.getbbox()
    if not box:
        return src
    l, t, r, btm = box
    margins = (l, t, w - r, h - btm)
    if min(margins) < max(4, w // 200) or max(margins) > 0.18 * max(w, h):
        return src  # no frame on every side (a pale sky on one edge is fine), or the "frame" is the picture
    pad = max(4, w // 150)
    im.crop((l + pad, t + pad, r - pad, btm - pad)).save(tmp)
    print(f"flow: trimmed a white frame {margins} off {src.name}", flush=True)
    return tmp


# 2026-11-30: one style for the whole reel. The saturated hook variant mixed a hard blue/yellow comic look with
# the other frames; every generator (Flow, Gemini, Cloudflare, FAL, Kaggle) now gets style.md as is.
HOOK_STYLE = STYLE.strip()


def shot_of(b: dict) -> str:
    return "empty_scene"


def beat_prompt(clip: dict, b: dict) -> str:
    """v8: the background of one scene - an EMPTY place in the Bashar look (the hero is a Remotion layer).
    v8.1 film shots carry their full prompt already (build_shot_prompt: the traveler is drawn into the frame)."""
    if b.get("raw_prompt"):
        return f"{b['prompt']} One single continuous scene, no collage, no split screen. {RULES}"
    cover = f" {COVER_DNA}" if b.get("hook_frame") else ""
    return (f"{build_scene_prompt(b['prompt'], template=b.get('template', ''))}{cover} One single continuous scene, "
            f"no collage, no split screen. {STYLE.strip()} {RULES}")


def generate(clip: dict, clip_id: str, limit_s: float | None = None) -> dict[int, str]:
    folder = PUBLIC / "clips" / clip_id
    folder.mkdir(parents=True, exist_ok=True)

    # max_animated_beats 0 = stills only: no Wan/fal clips, and clips cached by older runs are not used either
    anim_on = CFG.get("max_animated_beats", 0) > 0

    def full_prompt(b: dict) -> str:
        return beat_prompt(clip, b)

    # Style Lock: frame 1 of the reel (or, when it was rejected, the first picture that passed QA) is the master;
    # every later picture is QA'd against it and image models that take a reference get it as the style anchor
    lock: list[Path] = []

    def master() -> Path | None:
        return lock[0] if lock and lock[0].exists() else None

    def approve(dest: Path) -> None:
        if master() is None and dest.exists():
            lock[:] = [dest]
            print(f"style lock: {dest.name} is the master frame", flush=True)

    def qa(dest: Path, b: dict) -> list[str]:
        problems = qa_image(dest, b.get("prompt", ""), master())
        if not problems:
            approve(dest)
        return problems

    def one(b: dict, anchor: Path | None = None) -> tuple[int, str]:
        img = folder / f"b{b['i']:03d}.jpg"
        vid = folder / f"b{b['i']:03d}.mp4"
        if anim_on and vid.exists():
            return b["i"], f"clips/{clip_id}/{vid.name}"
        prompt = full_prompt(b)
        url = None
        if not img.exists():
            try:
                # reference: the master frame (style only; Zero-Face - no character photo any more)
                refs = [anchor] if anchor else []
                url = gen_checked(prompt, img, refs, b.get("prompt", ""), master())
                approve(img)
            except Exception as e:  # noqa: BLE001 – one bad beat must not kill the video
                print("image failed", b["i"], e)
                return b["i"], "placeholder.jpg"
        return b["i"], f"clips/{clip_id}/{img.name}"

    # v8: one picture per scene - drawn for the scene's first phrase (the lead), held for the whole scene
    leads = [b for b in clip["beats"] if b.get("lead", True)]
    keys = mark_key_beats(leads, CFG["max_animated_beats"])
    beats = leads
    if limit_s:  # test mode: only the first N seconds of the clip get real images
        beats = [b for b in beats if b.get("_t", 0) < limit_s]
    if not beats:
        return {}
    # pictures cached by an earlier try of this reel: the earliest one is the master
    approve(next((p for b in beats if (p := folder / f"b{b['i']:03d}.jpg").exists()), folder / "-"))

    # 0) pictures the Mac already drew with Google Flow (Nano Banana Pro, 2K) – QA them like any other
    try:
        import flow_queue

        # Mac first: if it is online, order exactly the missing pictures of this clip and wait for them
        need = {b["i"]: full_prompt(b) for b in beats if not (folder / f"b{b['i']:03d}.jpg").exists()
                and not (anim_on and (folder / f"b{b['i']:03d}.mp4").exists())}
        have = flow_queue.results(clip_id)
        need = {i: pr for i, pr in need.items() if i not in have}
        if need and CFG.get("flow_first", True):
            # no contrasting hook style any more: one Style DNA for every frame (the Mac draws frame 1 first)
            flow_queue.order_now(clip_id, need, {}, alive_min=CFG.get("flow_alive_min", 25))
        if need:  # wait for the Mac to hold every picture this run still lacks
            flow_queue.wait_for(clip_id, len(have) + len(need), CFG.get("flow_wait_min", 0))
        flow = flow_queue.results(clip_id)
        rejected: dict[int, list[str]] = {}
        if flow:
            kept = 0
            for b in beats:
                dest = folder / f"b{b['i']:03d}.jpg"
                if dest.exists() or b["i"] not in flow:
                    continue
                src = flow_fix(flow[b["i"]], folder / f"_flow{b['i']:03d}.png")
                if src is None:
                    print(f"flow: b{b['i']:03d} is horizontal -> Kaggle redraws it", flush=True)
                    continue
                sh("ffmpeg", "-y", "-loglevel", "error", "-i", str(src), "-vf",
                   "scale=1080:1920:force_original_aspect_ratio=increase:flags=lanczos,crop=1080:1920",
                   "-q:v", "2", str(dest))
                problems = qa(dest, b)
                if problems:
                    print(f"qa: flow b{b['i']:03d} has {problems} -> the Mac redraws it", flush=True)
                    dest.unlink()
                    rejected[b["i"]] = problems
                else:
                    kept += 1
            print(f"flow: {kept}/{len(beats)} pictures from the Mac", flush=True)
        # QA rejects: the Mac draws them once more (same model and style as the rest of the reel) with the fix
        # in the prompt; a redraw that still fails QA falls through to Gemini/Cloudflare below
        if rejected and CFG.get("flow_redo", True):
            by_i = {b["i"]: b for b in beats}
            redo = {REDO + i: full_prompt(by_i[i]) + qa_hint(pr) for i, pr in rejected.items()}
            have = flow_queue.results(clip_id)
            missing = {k: v for k, v in redo.items() if k not in have}
            if missing and flow_queue.order_now(clip_id, missing, {}, alive_min=CFG.get("flow_alive_min", 25)):
                flow_queue.wait_for(clip_id, len(have) + len(missing), CFG.get("flow_redo_min", 10))
            have = flow_queue.results(clip_id)
            for i in rejected:
                src_p = have.get(REDO + i)
                if not src_p:
                    continue
                dest = folder / f"b{i:03d}.jpg"
                src = flow_fix(src_p, folder / f"_flow{REDO + i}.png")
                if src is None:
                    continue
                sh("ffmpeg", "-y", "-loglevel", "error", "-i", str(src), "-vf",
                   "scale=1080:1920:force_original_aspect_ratio=increase:flags=lanczos,crop=1080:1920",
                   "-q:v", "2", str(dest))
                problems = qa(dest, by_i[i])
                print(f"flow redo b{i:03d}: {problems or 'ok'}", flush=True)
                if problems:
                    dest.unlink()
    except Exception as e:  # noqa: BLE001 – the Mac is a bonus, never a dependency
        print("flow pictures unavailable:", e, flush=True)

    # 1) free Kaggle GPU: the whole clip in one batch, then QA every picture; rejects fall through to step 2.
    # Only when the Mac drew nothing: FLUX looks different from Flow's Nano Banana Pro, and one reel must keep one
    # style – Flow rejects are redrawn by Gemini (the same Nano Banana family) with a Flow picture as the anchor
    from_mac = any((folder / f"b{b['i']:03d}.jpg").exists() for b in beats)
    if from_mac and "kaggle" in CFG["image_providers"]:
        print("kaggle: skipped (Flow pictures set the style; rejects go to Gemini with a Flow anchor)", flush=True)
    if "kaggle" in CFG["image_providers"] and not from_mac:
        from kaggle_gpu import available, generate_batch

        todo = [b for b in beats if not (folder / f"b{b['i']:03d}.jpg").exists()]
        if todo and available():
            # Wan 2.2 clips for the beats the planner marked "animate" (free, same Kaggle session)
            anim = [{"i": b["i"], "motion": b.get("motion_prompt") or "subtle natural motion"}
                    for b in todo if b.get("animate")][:CFG["max_animated_beats"]] if CFG.get("kaggle_video") else []
            try:
                # spare variant (other seed) for scenes with people – they fail QA most often;
                # a spare avoids holding the previous picture when the daily fallback quotas are gone
                spares = [{"i": SPARE + b["i"], "prompt": full_prompt(b)} for b in todo if shot_of(b) != "symbolic_closeup"]
                got, vids = generate_batch([{"i": b["i"], "prompt": full_prompt(b)} for b in todo] + spares, folder,
                                           width=CFG["kaggle_width"], height=CFG["kaggle_height"],
                                           steps=CFG["kaggle_steps"], animate=anim, video=CFG.get("kaggle_video"))
                def place(src: Path, dest: Path, b: dict) -> list[str]:
                    sh("ffmpeg", "-y", "-loglevel", "error", "-i", str(src), "-vf",
                       "scale=1080:1920:force_original_aspect_ratio=increase:flags=lanczos,crop=1080:1920",
                       "-q:v", "3", str(dest))
                    return qa(dest, b)

                by_i = {b["i"]: b for b in todo}
                for i, src in sorted(got.items()):
                    if i >= SPARE or i not in by_i:
                        continue
                    dest = folder / f"b{i:03d}.jpg"
                    problems = place(src, dest, by_i[i])
                    if problems and SPARE + i in got:
                        print(f"qa: kaggle b{i:03d} has {problems} -> spare variant", flush=True)
                        problems = place(got[SPARE + i], dest, by_i[i])
                        vids.pop(i, None)  # the clip was made from the rejected picture
                    if problems:
                        print(f"qa: kaggle b{i:03d} has {problems} -> regenerate with fallback", flush=True)
                        dest.unlink()
                durs = beat_durations(beats)
                for i, src in vids.items():
                    if not (folder / f"b{i:03d}.jpg").exists():
                        continue  # its still was rejected by QA -> the clip is rejected too
                    try:
                        fit_clip(src, folder / f"b{i:03d}.mp4", durs.get(i, 3.0))
                    except Exception as e:  # noqa: BLE001 – the still stays usable
                        print(f"clip b{i:03d} skipped: {e}", flush=True)
                # second Kaggle round for whatever QA rejected – Kaggle has no daily quota, the fallbacks do
                missing = [b for b in todo if not (folder / f"b{b['i']:03d}.jpg").exists()]
                if missing and len(missing) <= CFG.get("kaggle_retry_max", 12):
                    print(f"kaggle: round 2 for {len(missing)} rejected pictures", flush=True)
                    R2 = 2 * SPARE
                    batch = [{"i": R2 + b["i"] + k * SPARE, "prompt": full_prompt(b)} for b in missing for k in (0, 1)]
                    try:
                        got2, _ = generate_batch(batch, folder, width=CFG["kaggle_width"],
                                                 height=CFG["kaggle_height"], steps=CFG["kaggle_steps"])
                        for b in missing:
                            dest = folder / f"b{b['i']:03d}.jpg"
                            for k in (0, 1):
                                src = got2.get(R2 + b["i"] + k * SPARE)
                                if src and not place(src, dest, b):
                                    break
                            else:
                                dest.unlink(missing_ok=True)
                    except Exception as e:  # noqa: BLE001
                        print("kaggle round 2 failed:", str(e)[:200], flush=True)
                kept = sum((folder / f"b{b['i']:03d}.jpg").exists() for b in todo)
                print(f"kaggle: kept {kept}/{len(todo)}", flush=True)
            except Exception as e:  # noqa: BLE001 – Kaggle down/quota: use the other providers
                print("kaggle batch failed:", str(e)[:400], flush=True)

    # 2) anything still missing: per-image providers (cloudflare / gemini / fal)
    # no master yet -> frame 1 is drawn alone first and QA'd; once approved it is the style reference (Gemini)
    # and the QA yardstick for all the others. The hook frame uses the same style, so it can be the master too
    out: dict[int, str] = {}
    first = None
    if master() is None:
        first = next((b for b in beats if not (folder / f"b{b['i']:03d}.jpg").exists()), None)
        if first is not None:
            out.update([one(first)])
    anchor = master() if CFG["use_style_anchor"] else None
    with cf.ThreadPoolExecutor(CFG["parallel"]) as ex:
        out.update(dict(ex.map(lambda b: one(b, anchor), [b for b in beats if b is not first])))

    # 3) key scenes Kaggle did not animate (e.g. Flow pictures, Kaggle down): fal.ai if FAL_KEY is set.
    # Every clip is cached as b###.mp4; anything that fails keeps its still (camera + parallax).
    keys = [b for b in keys if b in beats]
    durs = beat_durations(beats)
    for b in keys:
        img, vid = folder / f"b{b['i']:03d}.jpg", folder / f"b{b['i']:03d}.mp4"
        if not vid.exists() and img.exists() and os.environ.get("FAL_KEY"):
            raw = folder / f"b{b['i']:03d}.fal.mp4"
            try:
                if not raw.exists():
                    gen_video(img, b["motion_prompt"], raw)
                fit_clip(raw, vid, durs.get(b["i"], 3.0))
            except Exception as e:  # noqa: BLE001 – the still stays
                print(f"fal i2v b{b['i']:03d} failed -> still: {str(e)[:160]}", flush=True)
        if anim_on and vid.exists():
            out[b["i"]] = f"clips/{clip_id}/{vid.name}"
    print(f"animate: {sum(out.get(b['i'], '').endswith('.mp4') for b in keys)}/{len(keys)} key scenes move", flush=True)
    return out


# ------------------------------------------------------------------ 7
def _is_highlight(word: str, hl: list[str]) -> bool:
    """A caption word is one of the planner's key words: same word, close spelling, or the same sound skeleton
    (the planner writes them as Whisper heard them: "afiyatta" -> caption "ofiyatda")."""
    import difflib

    w = word.lower().strip(",.!?«»\"")
    if not w:
        return False
    # sound skeleton, looser than the spelling guard's: also g/q/k and a glide y fall together (gʻanimat ~ qaniymat)
    skel = lambda t: _sound(t)[1].replace("g", "k").replace("y", "")  # noqa: E731
    sw = skel(w)
    for h in hl:
        if w == h or (len(w) > 3 and difflib.SequenceMatcher(None, w, h).ratio() > 0.75):
            return True
        if len(w) >= 5 and difflib.SequenceMatcher(None, sw, skel(h)).ratio() >= 0.85:
            return True
    return False


def voice_envelope(audio: Path, t0: float, dur: float):
    """10 ms RMS envelope of the clip's voice."""
    import numpy as np

    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-ss", f"{t0:.3f}", "-t", f"{dur:.3f}", "-i", str(audio),
                          "-ac", "1", "-ar", "16000", "-f", "s16le", "-"], capture_output=True, check=True).stdout
    x = np.frombuffer(raw, dtype=np.int16).astype(np.float32)
    n = len(x) // 160
    return np.sqrt((x[: n * 160].reshape(n, 160) ** 2).mean(axis=1) + 1e-9)


# Real speech edges from the 10 ms energy envelope (Whisper's first start / last end can be hundreds of ms off).
EDGE_REL = 0.08  # a frame is voice above 8 % of the speaker's loud level (about -22 dB)
QUIET_FRAMES = 20  # 0.2 s of quiet ends the speech (a stop consonant closes for less)
LATE_S = 0.35  # a pause found later than this after Whisper's end means the speaker went on: not this word


def onset_frame(rms, thr: float) -> int | None:
    """First frame of the voice: a sustained sound (60 of 120 ms), then back over its soft opening consonants."""
    for i in range(len(rms)):
        if rms[i] >= thr and (rms[i: i + 12] >= thr).sum() >= 6:
            while i > 0 and (rms[max(0, i - 5): i] >= thr).any():
                lo = max(0, i - 5)
                i = lo + int((rms[lo: i] >= thr).argmax())
            return i
    return None


def end_frames(rms, thr: float, start: int) -> tuple[int | None, int | None]:
    """(frame the voice falls silent, from `start` on; frame the next sound begins) - None when not found."""
    quiet = rms < thr
    for i in range(max(0, start), len(rms) - QUIET_FRAMES + 1):
        if quiet[i: i + QUIET_FRAMES].all():
            nxt = next((k for k in range(i + QUIET_FRAMES, len(rms) - 2) if not quiet[k: k + 3].any()), None)
            return i, nxt
    return None, None


def speech_tail(audio: Path, t0: float, word_end: float) -> tuple[float, float | None] | None:
    """Source seconds (the last word's real end, the next sound after it); None = no pause found, trust Whisper."""
    import numpy as np

    try:
        a = max(0.0, min(t0, word_end - 20.0))
        rms = voice_envelope(audio, a, word_end + 1.6 - a)
        floor, loud = np.percentile(rms, 5), np.percentile(rms, 90)
        thr = float(max(floor * 1.6, loud * 0.05))
        end, nxt = end_frames(rms, thr, int((word_end - 0.1 - a) * 100))
    except Exception as e:  # noqa: BLE001 – Whisper's end still works
        print("tail detect skipped:", str(e)[:100], flush=True)
        return None
    if end is None or a + end / 100 > word_end + LATE_S:
        return None
    return max(word_end, a + end / 100), None if nxt is None else a + nxt / 100


def voice_onset(audio: Path) -> float | None:
    """Seconds at which the voice really starts in a cut reel voice."""
    import numpy as np

    try:
        rms = voice_envelope(audio, 0.0, 8.0)
        i = onset_frame(rms, float(np.percentile(rms, 90) * EDGE_REL))
    except Exception as e:  # noqa: BLE001 – Whisper's start still works
        print("onset detect skipped:", str(e)[:100], flush=True)
        return None
    return None if i is None else i / 100


def beat_emphasis(audio: Path, t0: float, dur: float, out_beats: list[dict], key: str = "startMs") -> None:
    """beat["emph"] 0..1 = how hard the speaker hits the start of the phrase: loudness of its first 0.5 s
    compared with the other phrases of the clip (1.6x the typical phrase = 1). The video uses it for the
    cut type, the camera punch and the zoom range."""
    import numpy as np

    rms = voice_envelope(audio, t0, dur)
    peaks = []
    for b in out_beats:
        win = rms[b[key] // 10: b[key] // 10 + 50]
        peaks.append(float(np.percentile(win, 90)) if len(win) else 0.0)
    typical = float(np.median(peaks)) or 1.0
    for b, pk in zip(out_beats, peaks):
        b["emph"] = round(min(1.0, max(0.0, (pk / typical - 1.0) / 0.6)), 2)
    print("rhythm: emphasis", [b["emph"] for b in out_beats], flush=True)


def snap_word_starts(audio: Path, t0: float, dur: float, out_beats: list[dict]) -> None:
    """Whisper word starts can be ~50-150 ms off. After a pause, move each word start to the real
    voice onset (10 ms energy envelope), so the letters appear exactly when the sound starts."""
    import numpy as np

    rms = voice_envelope(audio, t0, dur)
    n = len(rms)
    speech = np.median(rms[rms > np.percentile(rms, 50)])
    thr = 0.22 * speech
    words = [w for b in out_beats for w in b["words"]]
    moved = 0
    for k, w in enumerate(words):
        gap = w["startMs"] - (words[k - 1]["endMs"] if k else -1000)
        if gap < 120:
            continue  # inside continuous speech the energy can't separate words
        lo, hi = max(0, (w["startMs"] - 150) // 10), min(n - 3, (w["startMs"] + 150) // 10)
        for f in range(lo, hi):
            if rms[f] >= thr and rms[f + 1] >= thr and rms[f + 2] >= thr:
                new = max(f * 10 - 20, words[k - 1]["endMs"] if k else 0)
                if abs(new - w["startMs"]) > 15:
                    w["startMs"] = new
                    w["endMs"] = max(w["endMs"], new + 80)
                    moved += 1
                break
    print(f"captions: {moved} word starts snapped to voice onsets", flush=True)


AMBIENT = ("sine=f=110:d={d}[a];sine=f=164.81:d={d}[b];sine=f=220:d={d}[c];sine=f=329.63:d={d}[e];"
           "anoisesrc=c=pink:a=0.05:d={d}[n];[n]lowpass=f=500[w];"
           "[a][b][c][e][w]amix=inputs=5:normalize=0,volume=0.18,tremolo=f=0.15:d=0.35,lowpass=f=900,"
           "aecho=0.8:0.7:240|520:0.35|0.25")


def music_bed(d: float) -> Path | None:
    """Background bed. Religious content: no instrumental music by default.
    CFG["music"]: "none" (default) = only a track YOU put in video/public/music/ (e.g. a vocal-only nashid);
    "off" = never any bed; "ambient" = also allow the synthesized pad when the folder is empty."""
    mode = CFG.get("music", "none")
    if mode == "off":
        return None
    own = sorted((PUBLIC / "music").glob("*.mp3")) + sorted((PUBLIC / "music").glob("*.m4a"))
    if own:
        return own[round(d) % len(own)]
    if mode != "ambient":
        return None
    amb = WORK / f"ambient_{round(d)}.mp3"
    if not amb.exists():
        WORK.mkdir(exist_ok=True)
        sh("ffmpeg", "-y", "-loglevel", "error", "-filter_complex", AMBIENT.format(d=round(d) + 1),
           "-ac", "2", "-ar", "44100", "-b:a", "128k", str(amb))
    return amb


def _lufs(path: Path) -> float | None:
    err = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(path), "-af", "ebur128", "-f", "null", "-"],
                         capture_output=True, text=True).stderr
    m = re.findall(r"I:\s+(-?[\d.]+) LUFS", err)
    return float(m[-1]) if m else None


def loudnorm_2pass(src: Path, dest: Path, target: float = -14.0) -> None:
    """Exact gain to `target` LUFS under a -1.5 dBFS limiter; the limiter eats a little loudness, so measure the
    result once more and correct (one-pass loudnorm undershoots short clips and pumps the pauses)."""
    dest.unlink(missing_ok=True)
    gain = 0.0
    for _ in range(4):
        cur = _lufs(src) if gain == 0.0 else _lufs(dest)
        if cur is None:
            break
        if gain and abs(target - cur) < 0.15:
            break
        gain = max(-20.0, min(30.0, gain + target - cur))
        sh("ffmpeg", "-y", "-loglevel", "error", "-i", str(src), "-af",
           f"volume={gain:.2f}dB,alimiter=limit=0.84:attack=3:release=60:level=false",
           "-ar", "44100", "-ac", "2", "-b:a", "160k", str(dest))
    if not dest.exists():
        sh("ffmpeg", "-y", "-loglevel", "error", "-i", str(src), "-ar", "44100", "-ac", "2", "-b:a", "160k", str(dest))


ENABLE_BG_AUDIO = False  # 2026-12-02: no music bed, ambient or SFX anywhere - only the speaker's clean voice


def finish_audio(voice: Path, dur: float, outro: float, dest: Path) -> None:
    """The cleaned voice (already padded with `outro` s of silence) + optional music bed (only a track the user
    put in video/public/music; levelled to music_lufs, ducked under the voice by a sidechain, fades in/out and
    carries the brand card), then exactly -14 LUFS (measured gain + limiter)."""
    total = dur + outro
    bed = music_bed(total) if ENABLE_BG_AUDIO else None
    src = voice
    if bed:
        lufs = CFG.get("music_lufs", -34)
        src = dest.with_suffix(".mix.wav")
        graph = ("[0:a]aresample=44100,asplit=2[v][sc];"
                 f"[1:a]atrim=0:{total:.2f},loudnorm=I={lufs}:LRA=7,aresample=44100,afade=t=in:d=1.5,"
                 f"afade=t=out:st={max(0.0, total - 1.2):.2f}:d=1.2[m];"
                 "[m][sc]sidechaincompress=threshold=0.015:ratio=12:attack=15:release=450:makeup=1[md];"
                 "[v][md]amix=inputs=2:duration=first:normalize=0[out]")
        sh("ffmpeg", "-y", "-loglevel", "error", "-i", str(voice), "-stream_loop", "-1", "-i", str(bed),
           "-filter_complex", graph, "-map", "[out]", "-ac", "2", str(src))
    try:
        loudnorm_2pass(src, dest)
    finally:
        if src != voice:
            src.unlink(missing_ok=True)


# ------------------------------------------------------------------ 5b  retention: hook, length, dead air
HOOK_PROMPT = """Sen Instagram Reels montajchisisan. Quyida {speaker} ma'ruzasidan tanlangan parcha:
Tomoshabin: 18-44 yoshli (asosan 25-34) o'zbek yoshlari – ish, qarz, oila, sinov va charchoq bilan yashayotgan
shahar odami. Eng yaxshi ishlagan reel: "Sen yomon deb o'ylagan narsang orqasida yaxshilik bor" – tasalli beruvchi,
"sen"ga to'g'ridan gapiruvchi, hamma o'zini topadigan fikr; odamlar uni og'ir damdagi yaqiniga yuborgan va saqlagan.
[index] start-end ibora. Maqsad: odam birinchi 1-2 soniyada surib o'tib ketmasin va oxirigacha ko'rsin.

Qaytar (faqat JSON):
1) "start_i","end_i": parcha ICHIDA eng kuchli {min_s}-{max_s} soniyalik qism. Gap boshidan boshlansin, nuqta bilan
   tugasin. Kirish so'zlari, takrorlar, "endi buning..." kabi davomlar bilan boshlanmasin. Birinchi ibora
   tinglovchini darhol ushlasin. ENG YAXSHI hook: "sen/siz"ga to'g'ridan murojaat qilgan tasalli yoki fikrni
   o'zgartiruvchi da'vo ("Sen yomon deb o'ylagan narsang orqasida yaxshilik bor"). Keyin: savol, kutilmagan da'vo,
   aniq holat. Yoshlarni/odamlarni uchinchi shaxsda tanqid qilish yoki tomoshabinni ayblovchi savol bilan
   boshlama.
2) "cold_open": [i0,i1] – parchadagi ENG ta'sirli 1-2 ibora (jami 2-7 s, GAP BOSHIDAN boshlanadigan,
   o'zi alohida tushunarli to'liq gap),
   video boshida "teaser" sifatida takrorlanadi. Agar start_i ning o'zi juda kuchli bo'lsa – [].
3) "cover_title": profil setkasidagi muqova uchun mavzu nomi, 2-4 so'z, o'zbek lotinida, savolsiz
   ("Internetdagi soxta baxt", "Va'daga vafo"). Qisqa, chiroyli, esda qoladigan.
4) "hook_title": birinchi 2.5 s ekranning tepasida turadigan sarlavha, o'zbek lotinida, 3-7 so'z. Tomoshabinning
   O'Z hayotiga tegadigan savol ("Yomon deb o'ylagan narsangiz yaxshilik bo'lishi mumkinmi?"). Javobni bermaydi.
   Ayblovchi/so'roqqa tutuvchi savol EMAS ("Umringizni nimaga sarflayapsiz?" – yo'q): qiziqish yoki tasalli
   uyg'otsin ("Qiyomatda har kimdan so'raladigan 4 savol").
   Klikbeyt yolg'on emas – parchada javobi bo'lsin.
5) "caption": Instagram izohi: 1-qator kuchli savol/da'vo, 2-3 jumla mazmun, so'ng bitta CTA qatori: ULASHISH va
   SAQLASH ("Shu gapga muhtoj insonga yuboring. O'zingiz uchun saqlab qo'ying."), keyin 5 ta hashtag.
   Izohga savol bermang (izohga undovchi savollar ishlamadi: 3 ta izoh / 5000 ko'rish).

{{"start_i":0,"end_i":0,"cold_open":[],"cover_title":"...","hook_title":"...","caption":"..."}}

IBORALAR:
{lines}
"""


ZERO_HOOK_RULE = """
0-SONIYA QOIDASI (qat'iy): video aynan eng kuchli jumla, savol yoki faktning birinchi so'zidan boshlanadi. Salom,
muqaddima, "xo'sh", "endi", "bugun gaplashamiz" kabi kirish bilan boshlanadigan start_i tanlama. Eng kuchli jumla
parcha o'rtasida bo'lsa, uni "cold_open" qilib boshiga chiqar.
"""


_SENT_END = re.compile(r"[.!?…]+[»\"')]*$")
_NAME = re.compile(r"(Alloh|Rasul|Qurʼon|Qur'on|Muhammad|Paygʻambar|Payg'ambar|Iso|Muso|Ibrohim|Odam)", re.I)
# a reel never ends on a word that announces more ("... demak." is the start of the conclusion)
_CONJ = {"demak", "lekin", "ammo", "biroq", "chunki", "va", "uchun", "deb", "yaʼni", "yani", "shuning", "agar",
         "balki", "hamda", "yoki", "keyin"}
# "... hadisi Qudsiyda aytadi." announces a quote that the reel would cut off
_ANNOUNCE = {"aytadi", "aytdi", "aytganlar", "aytadilar", "deydi", "dedi", "dedilar", "deganlar", "buyuradi",
             "buyurdi", "buyurganlar", "marhamat", "qiladilar", "rivoyat", "qilinadi", "mana", "quyidagicha"}


def _full_stop(text: str) -> bool:
    """The phrase ends a sentence, and not on a conjunction."""
    t = text.strip()
    if not _SENT_END.search(t):
        return False
    if t.endswith(":"):
        return False
    last = re.sub(r"[^\wʻʼ']", "", t.split()[-1].lower()) if t.split() else ""
    return not ({last, last.replace("'", "ʼ")} & (_CONJ | _ANNOUNCE))


def _reel_span() -> tuple[float, float]:
    """Source-time bounds of a reel: the target is 35-50 s on screen, and ~20 % of the source is pauses we cut
    (measured: 39 s of source -> 31.7 s on screen)."""
    return CFG.get("reel_min_s", 35) * 1.22, CFG.get("reel_max_s", 50) * 1.22


def _fit_range(beats: list[dict], s: int, e: int, lo: float, hi: float, e_max: int) -> tuple[int, int]:
    """Clip [s, e] to at most `hi` seconds and end it on a sentence end (never mid-sentence), at least `lo` long
    when the text allows it. Searches backwards first, then forwards up to e_max."""
    span = lambda z: beats[z]["end"] - beats[s]["start"]  # noqa: E731
    ends = lambda z: _full_stop(beats[z]["text"])  # noqa: E731
    while e > s and span(e) > hi:
        e -= 1
    back = next((z for z in range(e, s, -1) if ends(z) and span(z) >= lo), None)
    fwd = next((z for z in range(e + 1, e_max + 1) if ends(z) and span(z) <= hi + 6), None)
    short = next((z for z in range(e, s, -1) if ends(z) and span(z) >= 0.6 * lo), None)  # text too short for lo
    # the end phrase closes a sentence but on a conjunction / an announced quote ("... demak.", "... aytadi."):
    # carry on to the end of the next sentence rather than dropping the thought
    t_e = beats[e]["text"].strip()
    dangling = bool(_SENT_END.search(t_e) or t_e.endswith(":")) and not _full_stop(t_e)
    if dangling and fwd is not None:
        new = fwd
    else:
        new = back if back is not None else fwd if fwd is not None else short if short is not None else e
    if new != e:
        print(f"clip: end moved {e} -> {new} ({span(new):.0f}s, sentence end)", flush=True)
    # and start on a sentence start: the phrase before s must close a sentence (or s opens the lecture)
    if s > 0 and not _SENT_END.search(beats[s - 1]["text"].strip()):
        z = next((z for z in range(s - 1, max(0, s - 3), -1) if _SENT_END.search(beats[z - 1]["text"].strip())
                  and span(new) + beats[s]["start"] - beats[z]["start"] <= hi + 6), None)  # a step back first
        if z is not None:
            print(f"clip: start moved {s} -> {z} (sentence start, earlier)", flush=True)
            s = z
    if s > 0 and not _SENT_END.search(beats[s - 1]["text"].strip()):
        z = next((z for z in range(s + 1, new) if _SENT_END.search(beats[z - 1]["text"].strip())
                  and beats[new]["end"] - beats[z]["start"] >= 0.6 * lo), None)
        if z is not None:
            print(f"clip: start moved {s} -> {z} (sentence start)", flush=True)
            s = z
    return s, new


def add_hook(clip: dict, beats: list[dict], d: Path, zero_hook: bool = False) -> dict:
    """Cheap second pass over an already planned clip (pictures may already be drawn): pick the strongest
    sub-range, a cold-open teaser and an on-screen hook title. Cached in the clip; failures keep the clip as is."""
    if "hook" not in clip:
        lines = "\n".join(f"[{b['i']}] {b['start']:.1f}-{b['end']:.1f} {b['text']}"
                          for b in beats[clip["start_i"]: clip["end_i"] + 1])
        try:
            h = _loads_lenient(_ask_planner(HOOK_PROMPT.format(
                speaker=CFG["speaker"], min_s=CFG.get("reel_min_s", 30), max_s=CFG.get("reel_max_s", 50), lines=lines)
                + (ZERO_HOOK_RULE if zero_hook else "")))
            clip["hook"] = h if isinstance(h, dict) else {}
        except Exception as e:  # noqa: BLE001
            print("hook pass failed, clip kept as planned:", str(e)[:120], flush=True)
            h = None
        pf = d / "plan.json"
        if h is not None and pf.exists():  # remember it, so a re-run does not ask again
            data = json.loads(pf.read_text())
            for c in data["clips"]:
                if c["start_i"] == clip["start_i"] and c["end_i"] == clip["end_i"]:
                    c["hook"] = clip["hook"]
            pf.write_text(json.dumps(data, ensure_ascii=False, indent=1))
    h = clip.get("hook") or {}
    s0, e0 = clip["start_i"], clip["end_i"]
    try:
        s, e = int(h.get("start_i", s0)), int(h.get("end_i", e0))
    except (TypeError, ValueError):
        s, e = s0, e0
    lo, hi = _reel_span()
    if not (s0 <= s < e <= e0) or beats[e]["end"] - beats[s]["start"] < lo:
        s, e = s0, e0
    s, e = _fit_range(beats, s, e, lo, hi, e0)
    if s != s0 and _refers_back(beats[s]["text"]):
        print(f"hook: start {s} refers back ({beats[s]['text'][:40]!r}) - kept {s0}", flush=True)
        s = s0
    if (s, e) != (s0, e0):
        print(f"hook: tightened clip {s0}-{e0} -> {s}-{e} ({beats[e]['end'] - beats[s]['start']:.0f}s)", flush=True)
    co = h.get("cold_open") or []
    try:
        co = [int(co[0]), int(co[-1])] if co else []
    except (TypeError, ValueError):
        co = []
    # the teaser must start at a sentence start ("videosida kulib..." is a fragment): pull earlier beats in
    while co and co[0] - 1 > s and not re.search(r"[.!?…]$", beats[co[0] - 1]["text"].strip()) \
            and beats[co[1]]["end"] - beats[co[0] - 1]["start"] <= 8:
        co = [co[0] - 1, co[1]]
    if co and not (s < co[0] <= co[1] <= e and 1.5 <= beats[co[1]]["end"] - beats[co[0]]["start"] <= 8):
        co = []
    if co and (not _SENT_END.search(beats[co[0] - 1]["text"].strip()) or not _full_stop(beats[co[1]]["text"])):
        print("hook: cold-open teaser dropped (it does not start and end on a sentence boundary)", flush=True)
        co = []
    kept = [b for b in clip["beats"] if s <= b["i"] <= e]
    hb = hook_beat(clip)
    if hb and hb not in kept:  # tightened past the hook frame: its picture still opens the reel (build_props)
        kept = [hb] + kept
    out = dict(clip, start_i=s, end_i=e, beats=kept,
               cold_open=co, hook_title=(h.get("hook_title") or "").strip(),
               cover_title=(h.get("cover_title") or "").strip())
    if h.get("caption"):
        out["caption"] = h["caption"]
    return out


# lecture-hall voice -> clean "radio" voice for phone speakers: rumble cut, adaptive denoise, a gentle
# expander that shortens the hall's reverb tail between words, less boom (280 Hz), more presence (3.2 kHz)
# and air, light compression
VOICE_CLEAN = ("highpass=f=85,afftdn=nr=14:nf=-32:tn=1,"
               "agate=threshold=0.015:ratio=1.8:range=0.3:attack=4:release=200,"
               "equalizer=f=280:t=q:w=1.2:g=-3,equalizer=f=3200:t=q:w=1.4:g=3,equalizer=f=9500:t=h:w=0.7:g=1.5,"
               "acompressor=threshold=-20dB:ratio=3:attack=8:release=120:makeup=2,lowpass=f=14500")

MAX_GAP, PAD = 0.28, 0.12  # silences longer than MAX_GAP are cut down to 2*PAD


def _pieces(ws: list[dict], t_a: float, t_b: float) -> list[list[float]]:
    """Spans of [t_a, t_b] to keep: everything except the long pauses between words."""
    out = [[t_a, t_b]]
    for w, nx in zip(ws, ws[1:]):
        if nx["start"] - w["end"] > MAX_GAP and t_a < w["end"] and nx["start"] < t_b:
            out[-1][1] = w["end"] + PAD
            out.append([nx["start"] - PAD, t_b])
    return out


def _beat_words(b: dict, p: dict, words: list[dict], spell: tuple | None = None) -> list[dict]:
    ws = words[b["w0"]: b["w1"] + 1]
    if spell:  # Gemini word-for-word spelling pass: same tokens, Whisper's timestamps untouched
        texts, keys, w_first = spell
        idx = [b["w0"] + k - w_first for k in range(len(ws))]
        if idx and 0 <= idx[0] and idx[-1] < len(texts):
            return _join_split([{"text": texts[j], "start": w["start"], "end": w["end"], "key": j in keys}
                                for j, w in zip(idx, ws)])
    fixed = (p.get("fix") or "").split()
    if fixed and len(fixed) != len(ws):
        # Whisper split/merged words differently: spread the corrected words over the spoken span
        t_a, t_b = ws[0]["start"], ws[-1]["end"]
        total = sum(len(f) + 1 for f in fixed)
        acc, timed = 0, []
        for f in fixed:
            st = t_a + (t_b - t_a) * acc / total
            acc += len(f) + 1
            timed.append({"text": f, "start": st, "end": t_a + (t_b - t_a) * acc / total})
        return timed
    return _join_split([{"text": (fixed[k] if fixed else w["text"]), "start": w["start"], "end": w["end"],
                         "key": bool(w.get("key"))} for k, w in enumerate(ws)])


SILENCE_S = 0.45  # longer silences (breaths, hesitations) are cut out even inside a Whisper word span


def _silences(audio: Path, a: float, z: float) -> list[tuple[float, float]]:
    """Silent stretches (> SILENCE_S) of the lecture audio in [a, z], source seconds. The threshold follows the
    clip's own loudness (hall noise differs per lecture). [] when ffmpeg fails."""
    base = ["ffmpeg", "-hide_banner", "-nostats", "-ss", f"{a:.3f}", "-t", f"{z - a:.3f}", "-i", str(audio)]
    try:
        r = subprocess.run(base + ["-af", "volumedetect", "-f", "null", "-"], capture_output=True, text=True)
        mean = float(re.search(r"mean_volume:\s*(-?[\d.]+) dB", r.stderr).group(1))
        noise = min(-25.0, max(-50.0, mean - 12))
        r = subprocess.run(base + ["-af", f"silencedetect=noise={noise:.1f}dB:d={SILENCE_S}", "-f", "null", "-"],
                           capture_output=True, text=True)
    except Exception as e:  # noqa: BLE001 – word-gap cutting still works
        print("silence detect skipped:", str(e)[:100], flush=True)
        return []
    st = [float(x) for x in re.findall(r"silence_start:\s*(-?[\d.]+)", r.stderr)]
    en = [float(x) for x in re.findall(r"silence_end:\s*(-?[\d.]+)", r.stderr)]
    return [(a + max(0.0, x), a + y) for x, y in zip(st, en)]


def _cut_silences(ps: list[list[float]], sil: list[tuple[float, float]]) -> list[list[float]]:
    """Remove each silence (minus PAD of breathing room on both sides) from the kept pieces."""
    for s0, s1 in sil:
        c0, c1 = s0 + PAD, s1 - PAD
        if c1 - c0 < SILENCE_S - 2 * PAD:
            continue
        out = []
        for pa, pb in ps:
            if pb <= c0 or pa >= c1:
                out.append([pa, pb])
                continue
            if pa < c0:
                out.append([pa, c0])
            if pb > c1:
                out.append([c1, pb])
        ps = [p for p in out if p[1] - p[0] > 0.05]
    return ps or [[0.0, 0.0]]


def _no_repeats(out_beats: list[dict]) -> list[dict]:
    """Never the same picture twice in a reel: a phrase whose picture equals the previous one joins that phrase
    (one longer hold instead of a cut to itself); a repeat further away is reported."""
    import hashlib

    def key(src: str) -> str:
        f = PUBLIC / src
        return hashlib.md5(f.read_bytes()).hexdigest() if f.is_file() else src

    out, seen = [], {}
    for b in out_beats:
        k = key(b["src"])
        if out and key(out[-1]["src"]) == k and "placeholder" not in b["src"]:
            out[-1]["words"] += b["words"]
            out[-1]["endMs"] = b["endMs"]
            continue
        if k in seen and "placeholder" not in b["src"]:
            print(f"warning: picture {b['src']} repeats (first at {seen[k]} ms)", flush=True)
        seen.setdefault(k, b["startMs"])
        out.append(b)
    return out


def _focus(dpath: Path) -> list[float] | None:
    try:
        from depth import focus_point

        return focus_point(dpath)
    except Exception as e:  # noqa: BLE001 – centred zoom then
        print("focus skipped:", e, flush=True)
        return None


@dataclass(frozen=True)
class VoiceCut:
    """The reel's voice (clips/<clip_id>/voice.mp3) and the timeline every engine draws on."""

    clip_id: str
    out_beats: list[dict]  # phrases with their words, times in ms of the cut voice
    plan_by_i: dict
    pieces: list[list[float]]  # kept spans of the lecture audio (source seconds), in playing order
    dur: float
    outro: float
    t0: float
    t1: float


def _skip_leftover(texts: list[str], ws: list[dict], i: int) -> int:
    """Index to start the clip at: when one of the first two words only ends the previous sentence ("... tugatdi.
    Bugun ..."), the word after it. texts / ws cover the whole lecture, i is the first word of the clip."""
    for k in range(i, min(i + 2, len(ws) - 1)):
        if not _SENT_END.search(texts[k].strip()):
            continue
        prev = i - 1
        runs_on = prev >= 0 and (not _SENT_END.search(texts[prev].strip()) or ws[i]["start"] - ws[prev]["end"] < 0.25)
        return k + 1 if runs_on or texts[i].lstrip("«\"(")[:1].islower() else i
    return i


def _drop_double_tokens(out_beats: list[dict]) -> int:
    """Whisper sometimes returns one spoken word twice with overlapping times ("daraxt daraxt,"): one caption word
    stays. A real repetition is spoken one after the other, so its times do not overlap."""
    norm = lambda t: re.sub(r"\W", "", t.lower().translate(_APOS))  # noqa: E731
    prev, dropped = None, 0
    for b in out_beats:
        kept = []
        for w in b["words"]:
            if prev is not None and norm(w["text"]) == norm(prev["text"]):
                overlap = min(prev["endMs"], w["endMs"]) - max(prev["startMs"], w["startMs"])
                if overlap > 0.5 * max(1, min(prev["endMs"] - prev["startMs"], w["endMs"] - w["startMs"])):
                    prev["text"], prev["endMs"] = w["text"], max(prev["endMs"], w["endMs"])  # keep its punctuation
                    dropped += 1
                    continue
            kept.append(w)
            prev = w
        b["words"] = kept
    return dropped


def cut_voice(v: dict, audio: Path, words: list[dict], beats: list[dict], clip: dict, n: int,
              assets: dict[int, str] | None = None, spelling: bool = True, hook: bool = False) -> VoiceCut:
    """Cut the clip out of the lecture (sentence edges, pauses removed, cleaned to -14 LUFS) and time its words."""
    b0, b1 = beats[clip["start_i"]], beats[clip["end_i"]]

    def tail(k: int) -> float:  # audio end after word k: a short breath, never the next word ("... demak")
        nxt = words[k + 1]["start"] - 0.04 if k + 1 < len(words) else words[k]["end"] + 0.5
        return max(words[k]["end"] + 0.05, min(words[k]["end"] + 0.5, nxt))

    t0 = max(0.0, b0["start"] - 0.1, words[b0["w0"] - 1]["end"] + 0.03 if b0["w0"] > 0 else 0.0)
    t1 = tail(b1["w1"])
    # never stop in the middle of a sentence: if the last words start a new sentence ("... tegadi. Demak,"),
    # end at the last full stop within the final 12 s instead
    clip_words = words[b0["w0"]: b1["w1"] + 1]
    if clip_words and not _full_stop(clip_words[-1]["text"]):
        for k in range(b1["w1"], b0["w0"] - 1, -1):
            w = words[k]
            if w["end"] < b1["end"] - 12:
                break
            if _full_stop(w["text"]):
                print(f"clip: cut after '{w['text']}' ({b1['end'] - w['end']:.1f}s earlier) – sentence end", flush=True)
                t1 = tail(k)
                break
    word_end = t1 - 0.02  # words starting after the audio end are not shown
    # story reels: keep TAIL_S of natural decay after the last word's real end, never the next sentence
    last_end = None
    if hook:
        k = max((i for i in range(b0["w0"], b1["w1"] + 1) if words[i]["start"] < word_end), default=b1["w1"])
        if got_tail := speech_tail(audio, t0, words[k]["end"]):
            last_end, nxt = got_tail
            t1 = last_end + TAIL_S if nxt is None else min(last_end + TAIL_S, nxt - 0.02)
        else:
            last_end = words[k]["end"]
    clip_id = f"{v['id']}_{n}"
    plan_by_i = {b["i"]: b for b in clip["beats"]}
    hl_of = lambda bi: [h.lower().strip(",.!?«»\"") for h in plan_by_i.get(bi, {}).get("highlight", [])]  # noqa: E731
    outro = CFG.get("outro_s", 0)  # 0: no brand card – the reel ends on the last picture + CTA and loops
    # word-for-word spelling fix of the whole clip (covers the cold-open too: it lies inside the clip)
    w_first = b0["w0"]
    got = (correct_words(words[w_first: b1["w1"] + 1], WORK / v["id"] / f"spelling_{n}.json", reference_text(v["id"]))
           if spelling else None)  # the studio's words are already proofread
    spell = (got[0], got[1], w_first) if got else None
    # start on a sentence start, word-exact: Whisper often leaves out the full stop between phrases, so the first
    # phrase can open with the tail of the previous sentence ("tavakkulihi. Agar sizlar..."). Within the first
    # 3.5 s, skip to the first word after a full stop or the first capitalised word (not a name like Alloh)
    word_start = 0.0
    if not clip.get("cold_open") and spell and b0["w0"] > 0:
        texts, _, w_first = spell
        txt = lambda k: texts[k - w_first] if 0 <= k - w_first < len(texts) else words[k]["text"]  # noqa: E731
        if not _SENT_END.search(txt(b0["w0"] - 1).strip()):
            for k in range(b0["w0"] + 1, b1["w1"] + 1):
                if words[k]["start"] - words[b0["w0"]]["start"] > 3.5:
                    break
                t = txt(k).strip()
                if _SENT_END.search(txt(k - 1).strip()) or (t[:1].isupper() and not _NAME.match(t)):
                    word_start = words[k]["start"] - 0.03
                    t0 = max(t0, words[k - 1]["end"] + 0.03)
                    print(f"clip: start moved to '{t}' (sentence start)", flush=True)
                    break

    # never open on the tail of the previous sentence
    if not clip.get("cold_open"):
        texts = [w["text"] for w in words]
        if spell:
            texts[spell[2]: spell[2] + len(spell[0])] = spell[0]
        first = next((k for k in range(b0["w0"], b1["w1"] + 1) if words[k]["start"] >= word_start), b0["w0"])
        if (k := _skip_leftover(texts, words, first)) > first:
            word_start = words[k]["start"] - 0.03
            t0 = max(t0, words[k - 1]["end"] + 0.03)
            print(f"clip: leftover of the previous sentence cut ({k - first} words)", flush=True)

    # blocks of the lecture played in order: [cold-open teaser] + the clip itself
    blocks = []
    if clip.get("cold_open"):
        i0, i1 = clip["cold_open"]
        blocks.append((i0, i1, beats[i0]["start"] - 0.08, beats[i1]["end"] + 0.15))
        # its phrases are not played a second time inside the clip: the clip jumps over them
        blocks.append((clip["start_i"], i0 - 1, t0, beats[i0]["start"] - 0.05))
        if i1 < clip["end_i"]:
            blocks.append((i1 + 1, clip["end_i"], beats[i1 + 1]["start"] - 0.08, t1))
    else:
        blocks.append((clip["start_i"], clip["end_i"], t0, t1))

    pieces, out_beats, off = [], [], 0.0
    for k, (i0, i1, a, z) in enumerate(blocks):
        bw = [w for w in words[beats[i0]["w0"]: beats[i1]["w1"] + 1] if word_start <= w["start"] < word_end]
        sil = _silences(audio, a, z)
        if last_end is not None:  # the pause after the last word is its natural tail: never cut it
            sil = [x for x in sil if x[0] < last_end - 0.2]
        ps = _cut_silences(_pieces(bw, a, z), sil)
        starts, acc = [], off
        for pa, pb in ps:
            starts.append(acc)
            acc += pb - pa

        def m(t: float, ps=ps, starts=starts) -> int:  # source time -> output ms
            for (pa, pb), st in zip(ps, starts):
                if t <= pb:
                    return round((st + max(0.0, t - pa)) * 1000)
            return round((starts[-1] + ps[-1][1] - ps[-1][0]) * 1000)

        for bi in range(i0, i1 + 1):
            b = beats[bi]
            ws = [w for w in _beat_words(b, plan_by_i.get(bi, {}), words, spell) if word_start <= w["start"] < word_end]
            if not ws and bi > i0:
                continue
            src = (assets or {}).get(bi, "placeholder.jpg")
            if src == "placeholder.jpg" and out_beats and out_beats[-1]["src"] != "placeholder.jpg":
                src = out_beats[-1]["src"]  # failed beat: hold the previous picture rather than an empty frame
            dpath = (PUBLIC / src).with_suffix(".depth.png")
            p = plan_by_i.get(bi, {})
            out_beats.append({
                "_i": bi, "startMs": m(max(a, b["start"] - 0.05)), "endMs": 0, "src": src,
                **({"depth": str(dpath.relative_to(PUBLIC))} if src.endswith(".jpg") and dpath.exists() else {}),
                **({"focus": fp} if src.endswith(".jpg") and dpath.exists() and (fp := _focus(dpath)) else {}),
                # the teaser -> clip cut gets the warm light leak, so the jump reads as intended
                "leak": bool(p.get("leak")) or (k > 0 and bi == i0),
                "motion": p.get("motion", "zoomIn"), "particles": p.get("particles", "dust"),
                # hard filter: no "~" ever on screen; Arabic words are never highlighted (no Arabic in Lora)
                "words": [{"text": t, "startMs": m(w["start"]), "endMs": m(w["end"]),
                           "highlight": not is_arabic(t) and (bool(w.get("key")) or _is_highlight(t, hl_of(bi)))}
                          for w in ws if (t := shown_text(w["text"]))],
            })
        pieces += ps
        off = acc
        if k == len(blocks) - 1 and last_end is not None:
            end_out = m(last_end) / 1000

    dur = off
    fade_st, pad = max(0.0, dur - 0.25), 0.0
    if last_end is not None:  # fade only after the word; add silence if the lecture gives less than TAIL_S
        fade_st = max(dur - 0.25, min(end_out + 0.05, dur - 0.03))
        pad = max(0.0, end_out + TAIL_S - dur)
    cut_s = sum(z - a for _, _, a, z in blocks) - dur
    print(f"audio: {len(pieces)} pieces, {cut_s:.1f}s of pauses cut, {dur:.1f}s total", flush=True)
    mp3 = PUBLIC / "clips" / clip_id / "voice.mp3"
    mp3.parent.mkdir(parents=True, exist_ok=True)
    f = d_f = 0.012  # tiny fades at every cut: no clicks
    graph = []
    for j, (pa, pb) in enumerate(pieces):
        ln = pb - pa
        graph.append(f"[0:a]atrim={pa:.3f}:{pb:.3f},asetpts=PTS-STARTPTS,afade=t=in:d={f},"
                     f"afade=t=out:st={max(0, ln - d_f):.3f}:d={d_f}[p{j}]")
    graph.append("".join(f"[p{j}]" for j in range(len(pieces))) + f"concat=n={len(pieces)}:v=0:a=1,"
                 + (VOICE_CLEAN + "," if CFG.get("voice_clean", True) else "")
                 + f"afade=t=in:d={0.012 if hook else 0.08},"
                 + f"afade=t=out:st={fade_st:.3f}:d={max(0.03, dur - fade_st):.3f}"
                 # apad with pad_dur=0 pads forever: only when there is something to add
                 + (f",apad=pad_dur={pad + outro:.3f}[out]" if pad + outro > 0.001 else "[out]"))
    voice = mp3.with_suffix(".voice.wav")
    # graph inline (-filter_complex_script is gone in ffmpeg 7+; a few KB is far below the argv limit)
    sh("ffmpeg", "-y", "-loglevel", "error", "-i", str(audio), "-filter_complex", ";".join(graph),
       "-map", "[out]", "-ar", "44100", str(voice))
    dur += pad
    finish_audio(voice, dur, outro, mp3)
    voice.unlink(missing_ok=True)

    out_beats = [b for b in out_beats if b["words"]]
    try:  # the output audio is now the timeline: snap word starts on it
        snap_word_starts(mp3, 0.0, dur, out_beats)
    except Exception as e:  # noqa: BLE001 – Whisper timings are still fine
        print("snap skipped:", e, flush=True)
    if dropped := _drop_double_tokens(out_beats):
        print(f"captions: {dropped} doubled tokens removed", flush=True)
    out_beats = [b for b in out_beats if b["words"]]
    if last_end is not None and out_beats:  # the caption and end_on_silence follow the real end of the word
        final = out_beats[-1]["words"][-1]
        final["endMs"] = max(final["endMs"], round(end_out * 1000))
    if hook and out_beats and (lead := trim_lead(mp3, out_beats)):
        dur -= lead
        pieces[0] = [pieces[0][0] + lead, pieces[0][1]]
    # what keep.py seals after a successful run: the lecture span this reel was cut from
    (mp3.parent / "cut.json").write_text(json.dumps(
        {"vid": v["id"], "clip_id": clip_id, "t0": t0, "t1": t1, "pieces": pieces,
         "words": [w for b in out_beats for w in b["words"]]}, ensure_ascii=False))
    return VoiceCut(clip_id, out_beats, plan_by_i, pieces, dur, outro, t0, t1)


HOOK_LEAD_MS = 50  # story reels: the first word is heard from the very first frame
TAIL_S = 0.35  # story reels: natural decay and a light fade after the last word


def trim_lead(mp3: Path, out_beats: list[dict]) -> float:
    """Cut everything before the voice (but HOOK_LEAD_MS) and move all times with it. The voice's real onset wins
    over Whisper's first start, unless it lies beyond the first word. A voice that starts too early gets that bit
    of silence, so no first letter is clipped. Returns the seconds cut (negative: added)."""
    first = out_beats[0]["words"][0]
    onset = voice_onset(mp3)
    heard = onset is not None and onset * 1000 < first["endMs"]
    lead = (round(onset * 1000) if heard else first["startMs"]) - HOOK_LEAD_MS
    if lead < 0 and (not heard or lead >= -10):
        lead = 0
    if lead:
        tmp = mp3.with_suffix(".lead.mp3")
        move = (f"atrim=start={lead / 1000:.3f},asetpts=PTS-STARTPTS,afade=t=in:d=0.012" if lead > 0
                else f"adelay={-lead}:all=1")
        sh("ffmpeg", "-y", "-loglevel", "error", "-i", str(mp3), "-af", move, "-c:a", "libmp3lame",
           "-q:a", "2", str(tmp))
        tmp.replace(mp3)
        for b in out_beats:
            for item in (b, *b["words"]):
                for key in ("startMs", "endMs"):
                    item[key] = max(0, item[key] - lead)
    if heard:  # the first caption word lights up with the sound
        first["startMs"] = min(HOOK_LEAD_MS, max(0, first["endMs"] - 80))
    return lead / 1000


def build_props(v: dict, audio: Path, words: list[dict], beats: list[dict], clip: dict, n: int,
                assets: dict[int, str] | None) -> Path:
    cut = cut_voice(v, audio, words, beats, clip, n, assets)
    clip_id, out_beats, plan_by_i = cut.clip_id, cut.out_beats, cut.plan_by_i
    dur, outro, t0, t1 = cut.dur, cut.outro, cut.t0, cut.t1
    try:
        # measured on the ORIGINAL lecture audio (the cleaned output is compressed flat): each phrase's source time
        lo = min(beats[b["_i"]]["start"] for b in out_beats)
        hi = max(beats[b["_i"]]["start"] for b in out_beats) + 1.0
        for b in out_beats:
            b["_src_ms"] = round((beats[b["_i"]]["start"] - lo) * 1000)
        beat_emphasis(audio, lo, hi - lo, out_beats, key="_src_ms")
    except Exception as e:  # noqa: BLE001 – no emphasis = calm default cuts
        print("emphasis skipped:", e, flush=True)
    # beats tile the whole clip without gaps
    out_beats[0]["startMs"] = 0
    for x, y in zip(out_beats, out_beats[1:]):
        x["endMs"] = max(x["startMs"] + 1, y["startMs"])
    out_beats[-1]["endMs"] = round(dur * 1000)
    # the hook title is on screen for hook_title_ms: keep the opening picture under it (the title leaves with
    # the first cut), so a 1.9 s first phrase takes the next phrase in rather than the title spilling over
    hook_ms = CFG.get("hook_title_ms", 2800) if clip.get("hook_title") else 0
    while (len(out_beats) > 1 and out_beats[0]["endMs"] < hook_ms - 400
           and out_beats[1]["endMs"] <= hook_ms + 1200):
        nxt = out_beats.pop(1)
        out_beats[0]["words"] += nxt["words"]
        out_beats[0]["endMs"] = nxt["endMs"]

    # the contrasting hook frame always opens the reel (and so becomes the cover), even when a cold-open
    # teaser or a tightened start puts another phrase first: only the opening slot takes the hook picture,
    # the hook phrase keeps its own picture where it is spoken (the teaser's phrases repeat anyway)
    hb = hook_beat(clip)
    hook_src = (assets or {}).get(hb["i"]) if hb else None
    hooked = bool(hook_src and "placeholder" not in hook_src)
    if hooked:
        first = out_beats[0]
        first_own = {k: first.get(k) for k in ("src", "depth", "focus")}
        if first["_i"] != hb["i"]:
            first["src"] = hook_src
            first.pop("depth", None)
            dpath = (PUBLIC / hook_src).with_suffix(".depth.png")
            first.pop("focus", None)
            if hook_src.endswith(".jpg") and dpath.exists():
                first["depth"] = str(dpath.relative_to(PUBLIC))
                if (fp := _focus(dpath)):
                    first["focus"] = fp
        first["hookFrame"] = True  # stronger parallax on the opening picture (scenes.tsx)
        # the hook phrase itself (spoken later) shows the opening phrase's own picture: no picture twice
        if first["_i"] != hb["i"] and (twin := next((x for x in out_beats[1:] if x["_i"] == hb["i"]), None)):
            for key in ("src", "depth", "focus"):
                first_val = first_own.get(key)
                if first_val is None:
                    twin.pop(key, None)
                else:
                    twin[key] = first_val
    if clip.get("scenes"):  # v8 Hybrid Bashar 2.5D: 5-6 animated scenes instead of a picture per phrase
        return _hybrid_props(v, clip, clip_id, out_beats, plan_by_i, dur, outro, t0, t1, hooked, assets or {})
    out_beats = _no_repeats(out_beats)
    for x in out_beats:
        x.pop("_i", None)
        x.pop("_src_ms", None)

    # durationMs includes the brand card after the last word (the audio carries it: silence or the nashid bed)
    props = {"audioSrc": f"clips/{clip_id}/voice.mp3", "durationMs": round((dur + outro) * 1000),
             "outroMs": round(outro * 1000), "sfx": CFG.get("sfx", True), "brand": CFG["brand"],
             "logo": CFG.get("logo", "none"), "beats": out_beats,
             **({"hook": {"text": clip["hook_title"], "ms": CFG.get("hook_title_ms", 2800)}} if clip.get("hook_title") else {}),
             # profile-grid cover: the strongest picture (the hook phrase) + the topic title
             "endCta": CFG.get("end_cta", "Kerakli insonga yuboring\nsaqlab qo'ying"),
             "cover": {"src": out_beats[0]["src"],
                       "title": clip.get("cover_title") or clip.get("hook_title") or clip.get("title", ""),
                       "speaker": CFG["speaker"]},
             "_meta": {"source": v["url"], "t0": t0, "t1": t1, "title": clip.get("hook_title") or clip.get("title", ""),
                       "caption": clip.get("caption", ""), "cold_open": clip.get("cold_open", []),
                       # analytics/reels.csv columns: did the contrasting opener ship, which shots, which cover
                       "hook_frame": hooked, "shot_mix": shot_mix(clip),
                       "cover_style": "hook_frame" if hooked else "beat0", "style_v": STYLE_V}}
    OUT.mkdir(parents=True, exist_ok=True)
    pth = OUT / f"{clip_id}.json"
    pth.write_text(json.dumps(props, ensure_ascii=False, indent=1))
    print("props ->", pth)
    return pth


END_FADE_S = 0.12  # the voice fades to silence in 120 ms right after the last word


def end_on_silence(mp3: Path, last_word_end: float, total: float, tail: float = END_FADE_S) -> float:
    """The voice ends just after the last shown word: it is cut at last_word_end + `tail` with a fade to zero over
    the last min(tail, 0.25) s (story reels pass TAIL_S, so the fade starts after the word), a hard
    cut there and pure silence (apad) to the end of the reel - the next sentence of the lecture can never leak
    into the final calm / fade to black. Returns the cut time (s)."""
    cut = last_word_end + tail
    fade = min(tail, 0.25)
    tmp = mp3.with_suffix(".end.mp3")
    sh("ffmpeg", "-y", "-loglevel", "error", "-i", str(mp3), "-af",
       f"atrim=0:{cut:.3f},afade=t=out:st={max(0.0, cut - fade):.3f}:d={fade},"
       f"apad=whole_dur={total:.3f}", "-c:a", "libmp3lame", "-q:a", "2", str(tmp))
    tmp.replace(mp3)
    return cut


def _hybrid_props(v: dict, clip: dict, clip_id: str, out_beats: list[dict], plan_by_i: dict, dur: float,
                  outro: float, t0: float, t1: float, hooked: bool, assets: dict) -> Path:
    """Props of the HybridBasharReel composition: scenes (template + background + hero pose + geometry), all
    caption words on one timeline, the optional visual breath, ambient bed and SFX."""
    import hybrid_scene

    film = FILM_MODE and any(sc.get("shots") for sc in clip.get("scenes", []))
    if film:  # v8.1: 3 acts of 2.2-3.8 s cuts (Veo parts + stills), hard cuts, 0.35 s fades between acts
        total0 = round((dur + outro) * 1000)
        spans = hybrid_scene.act_spans(clip["scenes"], out_beats, total0)
        pictures = {sh["id"]: assets[sh["pic"]] for sc in clip["scenes"] for sh in sc["shots"]
                    if assets.get(sh["pic"]) and "placeholder" not in assets[sh["pic"]]}
        scenes = hybrid_scene.build_film(clip["scenes"], spans, clip.get("_videos") or {}, pictures, PUBLIC)
        print("film: " + " | ".join(f"A{c['act']} {c['shotType'][:6]}{'*' if c.get('videoSrc') else ''} "
                                    f"{(c['endMs'] - c['startMs']) / 1000:.1f}s" for c in scenes), flush=True)
    lead_src = {p["scene"]: assets[i] for i, p in plan_by_i.items() if p.get("lead") and assets.get(i)}
    if not film:
        scenes = hybrid_scene.scenes_from_beats(out_beats, plan_by_i, PUBLIC, POSES, lead_src)
    videos = {} if film else (clip.get("_videos") or {})
    for sc in ([] if film else scenes):  # a Veo clip replaces the still of its scene; rain FX where rainy
        k = sc.pop("scene_idx", None)
        meta = clip["scenes"][k] if isinstance(k, int) and k < len(clip.get("scenes", [])) else {}
        if k in videos:
            sc["videoSrc"] = videos[k]
        elif re.search(r"rain|yomg", f"{meta.get('scene_tag', '')} {meta.get('motion_prompt', '')}", re.I):
            sc["fx"] = "rain"
    # key words: only the planner's highlight_words of each scene (1-2 per sentence on screen), never the
    # spelling pass' every-few-words keys
    words = []
    for b in out_beats:
        hl = [h.lower().strip(",.!?«»\"") for h in plan_by_i.get(b["_i"], {}).get("highlight", [])]
        words += [dict(w, highlight=bool(hl) and not is_arabic(w["text"]) and _is_highlight(w["text"], hl))
                  for w in b["words"]]
    # the end: ~0.8 s of calm after the last word, then 0.8 s to black (no CTA card)
    total = max(round((dur + outro) * 1000), (words[-1]["endMs"] if words else 0) + 1600)
    scenes[0]["startMs"] = 0
    scenes[-1]["endMs"] = total
    if words:  # nothing of the lecture after the last shown word
        cut = end_on_silence(PUBLIC / "clips" / clip_id / "voice.mp3", words[-1]["endMs"] / 1000, total / 1000)
        print(f"audio: voice ends at {cut:.2f}s (last word + {END_FADE_S}s), silence to {total / 1000:.2f}s", flush=True)
    props = {"audioSrc": f"clips/{clip_id}/voice.mp3", "durationMs": total,
             "brand": CFG.get("handle", "siroat_eshigi").lstrip("@"),
             "scenes": scenes, "words": words,
             **({"hook": {"text": clip["hook_title"], "ms": CFG.get("hook_title_ms", 2800)}} if clip.get("hook_title") else {}),
             "cover": {"title": clip.get("cover_title") or clip.get("hook_title") or clip.get("title", ""),
                       "speaker": CFG["speaker"]}}
    # no artificial pause in the voice (2026-12-02: it cut a word mid-sentence): the captions rest only in the
    # speaker's own silences of 1.2 s+ and after the last sentence (Subtitles.tsx)
    props["_meta"] = {"source": v["url"], "t0": t0, "t1": t1, "title": clip.get("hook_title") or clip.get("title", ""),
                      "caption": clip.get("caption", ""), "cold_open": clip.get("cold_open", []),
                      "hook_frame": hooked, "shot_mix": shot_mix(clip), "cover_style": "scene0",
                      "style_v": STYLE_V, "composition": "HybridBasharReel"}
    print("hybrid: " + " | ".join(f"{s.get('template') or 'A' + str(s.get('act'))}{'+' + s['pose'].rsplit('/', 1)[-1][:2] if s.get('pose') else ''}"
                                  f" {(s['endMs'] - s['startMs']) / 1000:.1f}s" for s in scenes), flush=True)
    OUT.mkdir(parents=True, exist_ok=True)
    pth = OUT / f"{clip_id}.json"
    pth.write_text(json.dumps(props, ensure_ascii=False, indent=1))
    print("props ->", pth)
    return pth


def prepare(n: int, force: bool = False) -> None:
    """Keep the Mac's picture queue `n` reels ahead: transcribe + plan stocked lectures now,
    so the Mac can draw them whenever it happens to be awake. force=True: the user's on-demand order
    (ignores flow_prepare and the per-run cap)."""
    import flow_queue

    if not force and not CFG.get("flow_prepare", True):
        print("prepare: Mac/Flow navbati muzlatilgan (config flow_prepare=false)", flush=True)
        return
    done = set(json.loads(STATE.read_text())) if STATE.exists() else set()
    flow_queue.purge_old_style()  # re-plan and re-queue lectures queued in an older look
    queued = {q.rsplit("_", 1)[0] for q in flow_queue.queued_ids()}
    stock = json.loads((WORK / "stock.json").read_text()) if (WORK / "stock.json").exists() else []
    todo = [v for v in stock if v not in done and v not in queued and (WORK / v / "audio.mp3").exists()]
    want = max(0, n - len(queued - done))
    if not force:
        want = min(want, CFG.get("prepare_per_run", 2))  # Groq: ~2 h of audio per hour
    print(f"prepare: {len(queued - done)} reels queued, adding {min(want, len(todo))}", flush=True)
    import policy

    todo = [v for v in todo if not policy.is_blocked(v)]
    for vid in todo[:want]:
        try:
            d = WORK / vid
            meta = source_meta(vid, listed=True)
            if (why := policy.check_source(meta)):
                policy.block(vid, why, meta)
                continue
            words = transcribe(d / "audio.mp3", d)
            try:
                why = policy.ai_check(meta, " ".join(w["text"] for w in words), _ask_planner, d / "safety.json")
            except policy.SafetyUnavailable as e:
                print(f"prepare: {e} – stopping, nothing blocked", flush=True)
                break
            if why:
                policy.block(vid, why, meta)  # never reaches the Mac's drawing queue
                continue
            beats = make_beats(words)
            (d / "beats.json").write_text(json.dumps(beats, ensure_ascii=False, indent=1))
            p = plan(beats, d)
            clip = p["clips"][0]
            leads = shot_beats(clip) if any(sc.get("shots") for sc in clip.get("scenes", [])) else \
                [b for b in clip["beats"] if b.get("lead", True)]  # v8.1: one picture per shot
            flow_queue.enqueue(f"{vid}_1", p, {b["i"]: beat_prompt(clip, b) for b in leads},
                               hooks={})  # Style Lock: no separate hook style
            print(f"prepare: queued {vid} ({len(leads)} pictures)", flush=True)
        except (Exception, SystemExit) as e:  # noqa: BLE001 – one lecture (e.g. planner quota) must not stop the rest
            print(f"prepare: {vid} skipped: {e}", flush=True)
            if "429" in str(e) or "Reja" in str(e):
                print("prepare: planner out of quota – stopping here, the queued ones are kept", flush=True)
                break
    age = flow_queue.mac_age_min()
    print(f"prepare: Mac heartbeat {'never' if age is None else f'{age:.0f} min ago'}", flush=True)


def safe_lecture(v: dict, d: Path, manual: bool = False, listed: bool = False,
                 persist: bool = True) -> tuple[Path, list[dict]] | None:
    """Source filter (before any download), then audio + transcript, then the Gemini safety check.
    None = blocked (recorded + Telegram), else (audio, words). AI check unavailable -> the run stops (no verdict)."""
    import policy

    meta = {"manual": True, "title": v["url"], "url": v["url"]} if manual else source_meta(v["id"], listed)
    if (why := policy.check_source(meta)):
        policy.block(v["id"], why, meta, persist)
        return None
    audio = fetch_audio(v, d)
    words = transcribe(audio, d)
    text = " ".join(w["text"] for w in words)
    try:
        why = policy.ai_check(meta, text, _ask_planner, d / "safety.json")
    except policy.SafetyUnavailable as e:
        sys.exit(f"::error::{e}. Ma'ruza bloklanmadi, keyingi ishga tushishda qayta tekshiriladi.")
    if why:
        policy.block(v["id"], why, meta, persist)
        return None
    return audio, words


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url")
    ap.add_argument("--audio-url", help="direct link to the lecture audio/video (mp3, m4a, mp4) instead of YouTube")
    ap.add_argument("--audio-file", help="lecture audio already in the repo, e.g. inputs/dars1.mp3")
    ap.add_argument("--plan-only", action="store_true", help="skip image generation (placeholder frames)")
    ap.add_argument("--test-seconds", type=float, default=0, help="only render the first N seconds (cheap style test)")
    ap.add_argument("--prepare", type=int, default=0,
                    help="plan the next N stocked lectures and queue their pictures for the Mac (Google Flow)")
    ap.add_argument("--flow", type=int, default=0,
                    help="on-demand Flow batch: queue N reels' pictures and order the Mac to draw them now")
    ap.add_argument("--engine", choices=["blueprint", "hybrid"], default="blueprint",
                    help="blueprint (default): code-drawn, no pictures / Flow / Mac worker / Veo; hybrid: archived")
    ap.add_argument("--dry-run", action="store_true",
                    help="blueprint only: build the reel but record nothing (processed, blocked, queue)")
    a = ap.parse_args()
    blueprint_engine = a.engine == "blueprint"
    if a.dry_run and not blueprint_engine:
        ap.error("--dry-run needs the blueprint engine (the hybrid engine queues and draws pictures)")
    if blueprint_engine and (a.flow or a.prepare):
        ap.error("--flow / --prepare draw pictures: they need --engine hybrid")
    record = not (a.test_seconds or a.dry_run)  # may this run write processed / blocked / queue state
    if a.flow:
        import flow_queue

        prepare(a.flow, force=True)
        flow_queue.go(a.flow)
        print(f"flow: GO sent, {flow_queue.pending_pictures()} pictures waiting for the Mac", flush=True)
        return None
    if a.prepare:
        return prepare(a.prepare)
    if a.audio_url or a.audio_file:
        import hashlib

        src = a.audio_url or a.audio_file
        vid = "a" + hashlib.sha1(src.encode()).hexdigest()[:10]
        v = {"id": vid, "url": a.audio_url or src}
        d = WORK / vid
        d.mkdir(parents=True, exist_ok=True)
        raw = d / "source"
        if not raw.exists():
            if a.audio_url:
                download(a.audio_url, raw)
            else:
                raw.write_bytes((ROOT / a.audio_file).read_bytes())
        if not (d / "audio.mp3").exists():
            sh("ffmpeg", "-y", "-loglevel", "error", "-i", str(raw), "-vn", "-ac", "1", "-b:a", "96k", str(d / "audio.mp3"))
    elif a.url:
        vid = re.search(r"(?:v=|youtu\.be/|shorts/|live/)([\w-]{11})", a.url).group(1)
        v = {"id": vid, "url": f"https://www.youtube.com/watch?v={vid}"}
    elif a.test_seconds and (cached := sorted(WORK.glob("*/words.json"), key=lambda f: f.stat().st_mtime)):
        # test run without a URL: reuse the last downloaded lecture instead of asking YouTube again
        vid = cached[-1].parent.name
        v = {"id": vid, "url": f"https://www.youtube.com/watch?v={vid}"}
        print("test: reusing cached lecture", vid)
    else:
        v = None
    auto = v is None
    # lectures already in our stock / processed list came from the source channel listing earlier
    # (a cached test run reuses them; YouTube often refuses metadata on CI) – the AI check still runs
    stocked = set(json.loads((WORK / "stock.json").read_text())) if (WORK / "stock.json").exists() else set()
    stocked |= set(json.loads(STATE.read_text())) if STATE.exists() else set()
    skipped: set[str] = set()
    for _ in range(4):  # a blocked lecture: take the next one (automatic mode only)
        if auto:
            v = (pick_video(skipped, pictures=not blueprint_engine, persist=record)
                 if blueprint_engine else pick_video(skipped))
        print("Lecture:", v)
        d = WORK / v["id"]
        d.mkdir(parents=True, exist_ok=True)
        if (got := safe_lecture(v, d, manual=bool(a.audio_url or a.audio_file), listed=auto or v["id"] in stocked,
                                persist=record)):
            audio, words = got
            break
        skipped.add(v["id"])
        if not auto:
            return None  # explicit lecture was blocked: nothing is rendered
    else:
        sys.exit("Xavfsiz ma'ruza topilmadi (ketma-ket bloklandi).")
    beats = make_beats(words)
    (d / "beats.json").write_text(json.dumps(beats, ensure_ascii=False, indent=1))
    if a.test_seconds and (d / "plan.json").exists():
        (d / "plan.json").unlink()
    p = plan(beats, d, queue=not blueprint_engine)
    for n, clip in enumerate(p["clips"], 1):
        clip = add_hook(clip, beats, d, zero_hook=blueprint_engine)  # test cuts too: the 0-3 s headline is what we test
        ca, cz = _complete_span(clip["start_i"], clip["end_i"], beats)  # the hook's cut passes the gate too
        if (ca, cz) != (clip["start_i"], clip["end_i"]):
            print(f"hook: completeness gate {clip['start_i']}-{clip['end_i']} -> {ca}-{cz}", flush=True)
            clip = dict(clip, start_i=ca, end_i=cz, beats=[b for b in clip["beats"] if ca <= b["i"] <= cz])
        if clip.get("scenes"):  # the hook may tighten the clip: scenes (and their lead phrases) follow its edges
            clip = _scenes_to_beats({"clips": [clip]}, beats)["clips"][0]
        t_start = beats[clip["start_i"]]["start"]
        for b in clip["beats"]:
            b["_t"] = beats[b["i"]]["start"] - t_start
        if a.test_seconds:
            last = max(b["i"] for b in clip["beats"] if b["_t"] < a.test_seconds)
            clip["end_i"] = last
            clip["beats"] = [b for b in clip["beats"] if b["i"] <= last]
        if blueprint_engine:  # drawn by code: no pictures, no Veo, no credits
            import blueprint

            blueprint.make(v, cut_voice(v, audio, words, beats, clip, n, hook=True), clip, _ask_planner,
                           functools.partial(end_on_silence, tail=TAIL_S),
                           out=OUT, public=PUBLIC, handle=CFG.get("handle", "siroat_eshigi"), lufs=_lufs)
            if a.test_seconds:
                break
            continue
        film = FILM_MODE and any(sc.get("shots") for sc in clip.get("scenes", []))
        pics = shot_beats(clip) if film else [b for b in clip["beats"] if b.get("lead", True)]
        assets = None if a.plan_only else generate(dict(clip, beats=pics) if film else clip, f"{v['id']}_{n}",
                                                   None if film else (a.test_seconds or None))
        if assets is not None:
            ok = sum(1 for src in assets.values() if src and "placeholder" not in src)
            n_pics = len(pics)
            need = CFG.get("min_image_share", 0.8) * n_pics
            if ok < need:
                # never publish a reel without pictures: fail loudly, a later schedule retries
                sys.exit(f"::error::Rasmlar yetarli emas ({ok}/{n_pics}) – Kaggle navbati yoki "
                         "kunlik limitlar. Reel chiqarilmadi, keyingi rejali ishga tushishda qayta uriniladi.")
        if assets and clip.get("scenes") and not a.plan_only:  # Veo 3.1 Lite: hook, act-2 action, last shot
            import veo

            vcfg = {**CFG, "video_gen_model": CFG.get("video_gen_model", veo.VIDEO_GEN_MODEL),
                    "veo_clips_per_reel": CFG.get("veo_clips_per_reel", veo.VEO_CLIPS_PER_REEL)}
            clip["_videos"] = (veo.animate_shots(clip, f"{v['id']}_{n}", assets, PUBLIC, WORK, vcfg) if film
                               else veo.animate(clip, f"{v['id']}_{n}", assets, PUBLIC, WORK, vcfg))
        build_props(v, audio, words, beats, clip, n, assets)
        if not a.test_seconds:
            try:
                import flow_queue

                flow_queue.mark_used(f"{v['id']}_{n}")
            except Exception as e:  # noqa: BLE001
                print("flow queue cleanup skipped:", e, flush=True)
        if a.test_seconds:
            break
    if not record:
        return  # a test / dry run does not mark the lecture as processed
    done = json.loads(STATE.read_text()) if STATE.exists() else []
    STATE.parent.mkdir(exist_ok=True)
    STATE.write_text(json.dumps(sorted(set(done) | {v["id"]}), indent=1))


if __name__ == "__main__":
    main()
