---
tags: [state]
updated: 2026-12-03
---
# STATE — hozirgi holat (yakunlangan)

Bog'liq: [[DECISIONS]], [[STYLE_DNA]], [[INDEX]].

## Repo
- `~/siroat-flow/animation-video` (GitHub `yil-2002/animation-video`, **PUBLIC**), branch `main`.
- Oxirgi kod commit'i: `34b510b` (Vector 2.5D default + `blueprint_2d`, planner retry, subtitr qo'riqchisi).
- Commit'ga qo'shilmaydi: `hybrid_25d/make_source.py`, `hybrid_25d/prepare_demo.py`, `memory/.obsidian/`.
- Lokal (push qilinmaydi, ma'ruza matni bor): `feat/blueprint-engine`, `backup/blueprint-engine-presquash`, `work/storyboard/nis.private.storyboard.json`.
- Tekshiruv: `pytest` 160, `npm test` 13, `tsc`, `actionlint`, `vault.sh check` toza.

## Pipeline
- **Default `hybrid` = Vector 2.5D** (STYLE_V 11, `HybridBasharReel`): odamsiz rasmlar + bitta siluet, Veo o'chiq.
- **`--engine blueprint` (Blueprint v1)**: faqat maxsus, qo'lda nazorat qilinadigan reellar uchun. Katalog kichik (nis mavzusi), turli mavzularda buyumlar takrorlanadi.

## Production TO'XTATILGAN
- `reel.yml`: `disabled_manually`. `acc1` Flow krediti: **1020**. Mac `com.siroat.flowworker`: disabled (oxirgi sessiyada tekshirilmagan).
- Yoqish faqat foydalanuvchi buyrug'i bilan: `gh workflow enable reel.yml`; `launchctl enable` + `bootstrap`.
- `stock.yml` jadval bo'yicha ishlayveradi.

## Ochiq muammolar
- Hybrid dry-run 47141435439 (2026-12-03): video chiqdi, 0 kredit; subtitrda ayrim xatolar qoldi (asosiy Gemini 503). Bitta kadr rasmi QA `style` bilan 2 marta rad etilgan.
- `flow-jobs` da sinov ishi `<id>_1` qoldi: keyingi production run uni qayta ishlatadi.
- ~~`flow_agent` "Never" xatosi~~ tuzatildi (`cf5be74`, lokal): Flow'da "Flow Agent" tugmasi sukut bo'yicha o'chiq edi.
- `gemini-3.5-flash` tez-tez 503; zaxira bitta: `gemini-3.5-flash-lite`, so'ng Groq.
- `hybrid_25d/bashar_demo.py` sahnalari yangi sxemaga o'tkazilmagan; CLAUDE.md jadvali eskirgan (Veo/STYLE_V 9).

## Kalitlar (faqat nom)
- `GEMINI_API_KEYS`, `GROQ_API_KEY`, Kaggle, `VAULT_KEY`, Telegram token: GitHub secret `<set>`; lokalda Gemini/Groq `<missing>`.

## Keyingi 3 ta aniq vazifa
1. Foydalanuvchi dry-run videosini ko'rib tasdiqlasa: `main` ni push qilish (`cf5be74` + shu qayd) va ishni yopish.
2. Tasdiqdan keyin (alohida buyruq bilan): `reel.yml` va Mac worker'ni yoqish.
3. Subtitrdagi qolgan xatolar: Whisper tokenlari va yakuniy matnni logga yozib, qaysi bosqich o'tkazib yuborganini aniqlash.
