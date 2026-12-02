---
tags: [state]
updated: 2026-12-03
---
# STATE — hozirgi holat

> Har katta o'zgarish / commit'dan keyin shu faylni qisqa yangilang. Bog'liq: [[DECISIONS]], [[STYLE_DNA]], [[INDEX]].

## Repo
- Ish papkasi: `~/siroat-flow/animation-video` (GitHub `yil-2002/animation-video`, **PUBLIC**), branch `main`.
- `~/siroat-flow/stock-worker` — shu repo'ning eski klon nusxasi (stock ishchisi uchun), bu yerda kod yozilmaydi.
- Oxirgi kod commit'i: `81e6dea` (2026-12-03) — Bashar film kadrlari: bitta full-bleed sahna (tepa band yo'q), makroda bitta obyekt; 3-act Veo demo skripti.
- Undan oldin: `3baeafb` (previews push non-fatal, planner Completeness Gate'ga qulflangan, SPELL_V 8), `22b284f` (3-Act film, STYLE_V 9).
- Commit qilinmagan (tegilmagan): `hybrid_25d/make_source.py`, `hybrid_25d/prepare_demo.py`.
- Tekshiruv (oxirgi): `pytest` 82 o'tdi, `npm test` (video/) 5 o'tdi, `tsc` toza, `scripts/vault.sh check` ok.
  `mac/flow-image-factory` dagi 7 test oldindan qizil (config'dan acc2/acc3 olib tashlangan) — bu ishga aloqasiz.

## HybridBasharReel
- Production kompozitsiya: `video/src/hybrid/HybridBasharReel.tsx` (+ `film.tsx`, `Subtitles.tsx`, `Brand.tsx`).
- `STYLE_V = 9` (`pipeline/style_dna.py`): 3-Act film, 5 kamera rakursi, Veo klip 2-3 s kesimlarga bo'linadi, bitta film grade, act'lar orasida 0.35 s crossfade, grain 0.05.
- Ovoz: faqat ma'ruzachi (`ENABLE_BG_AUDIO = False`), oxirgi so'z + 0.12 s, keyin toza jimlik (-91 dB). Loudness ≈ -14 LUFS.

## Veo 3.1 Lite
- `pipeline/veo.py`: `ENABLE_VEO = True`, `VIDEO_GEN_MODEL = "veo-3.1-lite"`, `VEO_CLIPS_PER_REEL = 3` (hook, act-2 action, oxirgi kadr).
- Mac: `mac/veo_worker.py` → `gflow video i2v --model veo-lite --aspect 9:16`, ovoz `-an`; akkauntlar `acc1 → acc2 → acc3`.
- gflow-cli Mac'da **0.111** (0.101 Flow'ning yangi agent UI'sida ishlamadi). `flow_agent` ikkala versiyaga mos.
- Kesh: GitHub release `veo-cache` + `work/_veo_cache` (scene_tag bo'yicha) — qayta ishlatilsa kredit ketmaydi.
- Narx: 1 klip ≈ 10 Flow kredit, ~82 s. acc1 qoldig'i oxirgi ma'lum: 1010 (2026-12-03).
- Xato bo'lsa sahna Nano Banana Pro rasmi + Remotion 2.5D bo'lib qoladi — reel to'xtamaydi.

## Kalitlar holati (faqat nom, qiymat emas)
- `GEMINI_API_KEYS` (10 ta, `GeminiKeyPool` rotatsiyasi): oxirgi run'da `gemini-3.5-flash` 504 berdi → `gemini-3.5-flash-lite` ga o'tdi, 429 yo'q. Diagnostika: `smoke=keys` / `scripts/check_keys.py`.
- `GROQ_API_KEY`: ishlaydi (Whisper + imlo tekshiruvi `llama-3.3-70b-versatile`).
- Kaggle: yangi Bearer token ham, username+key ham qo'llanadi (`61d4e3c`).
- `VAULT_KEY`: GitHub secret + lokal `.env` (git-ignored).
- `TELEGRAM_BOT_TOKEN`: GitHub secret'da **bor**, lokal `.env` da **yo'q** → lokal demo botga yuborilmadi.

## Keyingi 3 ta aniq vazifa
1. 3-Act demo'ni Telegram'ga yuborish: lokal token yo'lini hal qilish (foydalanuvchi ruxsati) yoki `smoke=telegram` workflow.
2. STYLE_V 9 + Veo bilan to'liq production run (`reel.yml` workflow_dispatch) va natijani [[RUNS/README|RUNS]] ga yozish; previews push va Completeness Gate'ni tasdiqlash.
3. Act 3 Veo klipida sayohatchi boshini burib profil ko'rsatdi → motion promptida "faqat orqadan / yuz ko'rinmaydi" qulfini kuchaytirish va test qo'shish.
