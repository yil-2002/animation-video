---
tags: [state]
updated: 2026-12-03
---
# STATE — hozirgi holat

Bog'liq: [[DECISIONS]], [[STYLE_DNA]], [[INDEX]].

## Repo
- `~/siroat-flow/animation-video` (GitHub `yil-2002/animation-video`, **PUBLIC**), branch `main`.
- Lokal commit'lar **push qilinmagan** (`cf5be74` dan "keyword + Telegram" commit'igacha, 5 ta); `origin/main` da yangi `stock` commit'i bor.
- Commit'ga qo'shilmaydi: `hybrid_25d/make_source.py`, `hybrid_25d/prepare_demo.py`, `memory/.obsidian/`.
- Lokal (push qilinmaydi, ma'ruza matni bor): `feat/blueprint-engine`, `backup/blueprint-engine-presquash`, `work/storyboard/nis.private.storyboard.json`.
- Tekshiruv: `pytest tests` 189, `npm test` 16, `tsc`, `vault.sh check` toza. `mac/` testlari alohida: 7 tasi yiqiladi (`KeyError: acc2` va assert; bu sessiyada tegilmagan).

## Arxitektura: Individual Blueprint Motion Studio
- `/make-reel <audio_yoki_id>`: `pipeline/studio.py` → majburiy matn tasdig'i → `scene-coder` (parallel) → `qa_grid` + `visual-qa` → render.
- SDK `video/src/blueprint/`, studiya `video/src/studio/`, reel papkalari `video/src/reels/` (git'da faqat `demo`).
- Skills: `bashar-director`, `svg-craft`, `foley-audio`. Hook: `.claude/hooks/check_reel.py` (yangi sessiyada ishlaydi).
- `studio.py render` tayyor MP4 ni `pipeline/tg_send.py` bilan Telegram'ga yuboradi (`--no-send` = yubormaslik; xato bo'lsa faqat ogohlantiradi).
- Birinchi real reel `reel-20261203-1` (40 s, 12 sahna, lokal `video/out/`, Telegram'ga yuborilmagan); foydalanuvchi bahosi hali yo'q.
- `cut --key` xatosi tuzatildi. Lokal Whisper uchun `--with av<16`.
- Avtomatik shablonli konveyer saqlangan, ishlatilmaydi.

## Production TO'XTATILGAN
- `reel.yml`: `disabled_manually`. Mac `com.siroat.flowworker`: disabled. `acc1` Flow krediti: 1020. `stock.yml` ishlaydi.

## Ochiq muammolar
- Lokal `TELEGRAM_CHAT_ID` yaroqsiz (`getChat` ok=false); token ishlaydi (`getMe` ok). Tuzatilmaguncha yuborish ishlamaydi.
- Lokal `faster-whisper` o'zbekcha matnni ko'p buzadi: qo'lda tuzatish ko'p, `GROQ_API_KEY` bo'lsa yaxshiroq.
- Lokalda `GROQ_API_KEY` `<missing>`: transkripsiya faster-whisper `large-v3` (birinchi marta ~3 GB, sekin).
- Yangi ma'ruza uchun avval `python pipeline/stock.py pull 1`.
- `vtracer` binari yo'q (kerak bo'lsa `uv run --with vtracer`).

## Kalitlar (faqat nom)
- `GEMINI_API_KEYS`, `GROQ_API_KEY`, Kaggle, `VAULT_KEY`, Telegram token: GitHub secret `<set>`; lokalda Gemini/Groq `<missing>`, Telegram token va chat_id `.env` da `<set>` (chat_id qiymati noto'g'ri).

## Keyingi 3 ta aniq vazifa
1. Telegram: botga `/start` (yoki kanalga admin qilib post), so'ng `TELEGRAM_CHAT_ID` ni to'g'rilash va `getChat` ok.
2. Foydalanuvchi `reel-20261203-1` ni baholaydi; tasdiqlansa lokal commit'larni `origin/main` ustiga bitta qilib siqish (zaxira branch; tarixda ma'ruza ID va so'zlari tekshiriladi), push.
3. Alohida buyruq bilan: `reel.yml` taqdiri (o'chiq qoladi yoki qayta yoqiladi).
