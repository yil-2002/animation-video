---
tags: [state]
updated: 2026-12-03
---
# STATE — hozirgi holat

Bog'liq: [[DECISIONS]], [[STYLE_DNA]], [[INDEX]].

## Repo
- `~/siroat-flow/animation-video` (GitHub `yil-2002/animation-video`, **PUBLIC**), branch `main`.
- Lokal `main` `origin/main` (`2e2dd54`) dan oldinda, **push qilinmagan**: `cf5be74`, `7e6a527` va "blueprint default" commit'i.
- Commit'ga qo'shilmaydi: `hybrid_25d/make_source.py`, `hybrid_25d/prepare_demo.py`, `memory/.obsidian/`.
- Lokal (push qilinmaydi, ma'ruza matni bor): `feat/blueprint-engine`, `backup/blueprint-engine-presquash`, `work/storyboard/nis.private.storyboard.json`.
- Tekshiruv: `pytest` 167, `npm test` 13, `tsc`, `actionlint`, `vault.sh check` toza.

## Pipeline
- **Yagona dvigatel `blueprint`** (`run.py` va `reel.yml` standarti): kod chizadi, 0 Flow krediti, Mac worker'siz.
- `hybrid` arxivda: faqat `--engine hybrid` / `reel.yml` `engine=hybrid`.
- Katalog: 15 universal obyekt + eskilari; `weigh`/`pour` faqat mavzusi mos bo'lsa. Kontakt-varaq: `cd video && npx remotion still src/blueprint/index.tsx CatalogSheet out/catalog.png`.
- Subtitr: Whisper prompti (Groq + lokal) boyitildi; arabcha aks-sado tokeni arabcha blokda qoladi.

## Production TO'XTATILGAN
- `reel.yml`: `disabled_manually`. Mac `com.siroat.flowworker`: disabled (endi kerak emas). `acc1` Flow krediti: 1020.
- `stock.yml` jadval bo'yicha ishlayveradi (push'dan oldin `git fetch`).
- `flow-jobs` dagi sinov ishi o'chirildi.

## Ochiq muammolar
- Yangi katalog va Whisper prompti hali real Gemini/Groq run'ida sinalmagan (kesh bo'lsa eski transkript ishlatiladi).
- `blueprint` da muqova (cover) va hook sarlavhasi yo'q.
- `reveal-hide` / `part-reveal` / `pile-block` dagi yashik (crate) har mavzuda bir xil.
- Project CLAUDE.md jadvali eskirgan (`HybridBasharReel`, Veo).

## Kalitlar (faqat nom)
- `GEMINI_API_KEYS`, `GROQ_API_KEY`, Kaggle, `VAULT_KEY`, Telegram token: GitHub secret `<set>`; lokalda Gemini/Groq `<missing>`.

## Keyingi 3 ta aniq vazifa
1. Foydalanuvchi katalogni tasdiqlasa: bitta toza `blueprint` dry-run (`dryrun/blueprint`), so'ng artifact va branch'ni o'chirish.
2. Dry-run videosi tasdiqlansa: `main` ni push qilish.
3. Alohida buyruq bilan: `gh workflow enable reel.yml`.
