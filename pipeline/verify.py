"""Audio proof-reading of a studio reel: Gemini hears the cut voice and corrects the transcript's spelling.

The answer is never trusted on its own: it must keep one entry per token, a changed token must still sound like the
one it replaces, and only then does a confidence of MIN_CONFIDENCE or more approve the text without a person.
"""
from __future__ import annotations

import json
import re
from difflib import SequenceMatcher
from pathlib import Path
from typing import Callable

MIN_CONFIDENCE = 90
MIN_SIMILARITY = 0.5  # spelling, never another word

PROMPT = """Sen o'zbek tilidagi diniy ma'ruza subtitrining korrektorisan. Audioni diqqat bilan ESHIT va quyidagi
avtomatik transkriptni tekshir. Har bir qatorda: raqam, so'z.

{tokens}

Qoidalar:
- Faqat audioda aytilgan so'zlar. So'z qo'shma, olib tashlama, sinonim bilan almashtirma, gapni qayta yozma.
- Imlo: o'zbek lotin (oʻ gʻ ʼ), tinish belgilari, toza va o'qishli yozuv (juft so'zlar chiziqcha bilan: "asta-sekin"). Adabiy
  yoki og'zaki uslubni butun matnda bir xil saqla: og'zaki so'z shaklini almashtirma, faqat to'g'ri yoz.
- Allohning ismlari, oyat, hadis va diniy atamalarni audio bo'yicha aniq yoz.
- Aniq {n} ta yozuv qaytar, tartibi o'zgarmasin. Ikki so'zni birlashtirsang, birinchisiga to'liq shaklni yoz,
  ikkinchisiga "-" qo'y.
- confidence (0-100): matn audioga to'liq mos ekaniga ishonching. Biror so'zni aniq eshitmagan bo'lsang, 90 dan past
  ber va o'sha raqamlarni doubts ga yoz.

Faqat JSON: {{"words": ["..."], "confidence": 0, "doubts": [raqamlar]}}"""


def _sound(t: str) -> str:
    return re.sub(r"[^a-z؀-ۿ]", "", t.lower())


def _similar(old: str, new: str) -> bool:
    a, b = _sound(old), _sound(new)
    if any("؀" <= c <= "ۿ" for c in new):  # recited Arabic restored in its script: a person checks it
        return any("؀" <= c <= "ۿ" for c in old)
    return bool(b) and SequenceMatcher(None, a, b, autojunk=False).ratio() >= MIN_SIMILARITY


def verify_transcript(audio: Path, words: list[str], ask: Callable[[str, bytes], str],
                      min_confidence: int = MIN_CONFIDENCE) -> dict:
    """{"verified_text", "words" (one per token, "-" = joined to the one before), "fixes" {index: text},
    "confidence", "doubts", "rejected" {index: refused text}, "auto"}. Raises ValueError on an unusable answer."""
    prompt = PROMPT.format(n=len(words), tokens="\n".join(f"{i}: {w}" for i, w in enumerate(words)))
    reply = json.loads(re.sub(r"^```(?:json)?|```$", "", ask(prompt, audio.read_bytes()).strip()).strip())
    heard = [str(w).strip() for w in reply.get("words", [])]
    if len(heard) != len(words) or not all(heard):
        raise ValueError(f"verify: {len(heard)} entries for {len(words)} tokens")
    confidence = max(0, min(100, int(reply.get("confidence", 0))))
    doubts = sorted({int(i) for i in reply.get("doubts", []) if 0 <= int(i) < len(words)})
    out, fixes, rejected = list(words), {}, {}
    for i, (old, new) in enumerate(zip(words, heard)):
        if new == old:
            continue
        if new == "-":  # a join: the word before must now carry this one
            ok = i > 0 and out[i - 1] != "-" and _sound(old) != "" and _sound(old)[-3:] in _sound(out[i - 1])
        else:  # a joined word is compared with both tokens it replaces
            joined = i + 1 < len(words) and heard[i + 1] == "-"
            ok = _similar(old + words[i + 1] if joined else old, new)
        if ok:
            out[i] = fixes[str(i)] = new
        else:
            rejected[str(i)] = new
    return {"verified_text": " ".join(w for w in out if w != "-"), "words": out, "fixes": fixes,
            "confidence": confidence, "doubts": doubts, "rejected": rejected,
            "auto": confidence >= min_confidence and not rejected and not doubts}


def gemini_asker(pool, models: list[str], timeout_s: int = 120) -> Callable[[str, bytes], str]:
    """The pipeline's key rotation (keypool), with the audio sent inline next to the prompt."""
    from google import genai
    from google.genai import types

    from keypool import NoHealthyKey

    def ask(prompt: str, audio: bytes) -> str:
        last: Exception = NoHealthyKey("no gemini model")
        for model in dict.fromkeys(models):
            def call(key: str, model: str = model) -> str:
                client = genai.Client(api_key=key, http_options=types.HttpOptions(timeout=timeout_s * 1000))
                r = client.models.generate_content(
                    model=model, contents=[types.Part.from_bytes(data=audio, mime_type="audio/mpeg"), prompt],
                    config=types.GenerateContentConfig(response_mime_type="application/json", temperature=0.0))
                if not r.text:
                    raise RuntimeError("empty response 503")
                return r.text

            try:
                text = pool.call(call, model=model, what=f"verify {model}", busy_limit=2)
                print(f"verify: {model} listened", flush=True)
                return text
            except NoHealthyKey as e:
                last = e
        raise last

    return ask
