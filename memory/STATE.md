---
tags: [state]
updated: 2026-12-03
---
# STATE — hozirgi holat

Bog'liq: [[DECISIONS]], [[STYLE_DNA]], [[INDEX]].

## Repo
- `~/siroat-flow/animation-video` (GitHub `yil-2002/animation-video`, **PUBLIC**), branch `main`.
- Lokal commit'lar **push qilinmagan** (`cf5be74` dan "motion studio" commit'igacha); `origin/main` da yangi `stock` commit'i bor.
- Commit'ga qo'shilmaydi: `hybrid_25d/make_source.py`, `hybrid_25d/prepare_demo.py`, `memory/.obsidian/`.
- Lokal (push qilinmaydi, ma'ruza matni bor): `feat/blueprint-engine`, `backup/blueprint-engine-presquash`, `work/storyboard/nis.private.storyboard.json`.
- Tekshiruv: `pytest` 185, `npm test` 16, `tsc`, `vault.sh check` toza.

## Arxitektura: Individual Blueprint Motion Studio
- `/make-reel <audio_yoki_id>`: `pipeline/studio.py` → majburiy matn tasdig'i → `scene-coder` (parallel) → `qa_grid` + `visual-qa` → render.
- SDK `video/src/blueprint/`, studiya `video/src/studio/`, reel papkalari `video/src/reels/` (git'da faqat `demo`).
- Skills: `bashar-director`, `svg-craft`, `foley-audio`. Hook: `.claude/hooks/check_reel.py` (yangi sessiyada ishlaydi).
- Avtomatik shablonli konveyer saqlangan, ishlatilmaydi.

## Production TO'XTATILGAN
- `reel.yml`: `disabled_manually`. Mac `com.siroat.flowworker`: disabled. `acc1` Flow krediti: 1020. `stock.yml` ishlaydi.

## Ochiq muammolar
- `/make-reel` hali real ma'ruzada sinalmagan (faqat sun'iy ovozda: kesish, tasdiq, render).
- Lokalda `GROQ_API_KEY` `<missing>`: transkripsiya faster-whisper `large-v3` (birinchi marta ~3 GB, sekin).
- Lokalda ma'ruza audiosi yo'q: id bilan ishlatishdan oldin `python pipeline/stock.py pull 1`.
- `vtracer` binari yo'q (kerak bo'lsa `uv run --with vtracer`).

## Kalitlar (faqat nom)
- `GEMINI_API_KEYS`, `GROQ_API_KEY`, Kaggle, `VAULT_KEY`, Telegram token: GitHub secret `<set>`; lokalda Gemini/Groq `<missing>`.

## Keyingi 3 ta aniq vazifa
1. Yangi sessiyada `/make-reel` ni bitta real ma'ruzada sinash va videoni foydalanuvchi baholashi.
2. Tasdiqlansa: lokal commit'larni `origin/main` ustiga bitta qilib siqish (zaxira branch; tarixda ma'ruza ID va so'zlari tekshiriladi), push.
3. Alohida buyruq bilan: `reel.yml` taqdiri (o'chiq qoladi yoki qayta yoqiladi).
