---
tags: [state]
updated: 2026-12-04
---
# STATE — hozirgi holat

Bog'liq: [[DECISIONS]], [[STYLE_DNA]], [[INDEX]].

## Repo
- `~/siroat-flow/animation-video` (GitHub `yil-2002/animation-video`, **PUBLIC**), branch `main`.
- Lokal commit'lar **push qilinmagan** (`cf5be74` dan "fully automatic" commit'igacha, 6 ta); `origin/main` da bitta `stock` commit'i bor.
- Commit'ga qo'shilmaydi: `hybrid_25d/make_source.py`, `hybrid_25d/prepare_demo.py`, `memory/.obsidian/`.
- Lokal (push qilinmaydi, ma'ruza matni bor): `feat/blueprint-engine`, `backup/blueprint-engine-presquash`, `work/storyboard/nis.private.storyboard.json`.
- Tekshiruv: `pytest tests` 195, `npm test` 16, `tsc`, `vault.sh check` toza. `mac/` testlari alohida: 7 tasi yiqiladi (`KeyError: acc2` va assert; bu sessiyada tegilmagan).

## Arxitektura: Individual Blueprint Motion Studio
- `/make-reel <audio_yoki_id>` **to'xtashsiz**: transcribe → cut (matn avtomatik tasdiq) → `scene-coder` → `qa_grid` + `visual-qa` → `post.json` + `Cover.tsx` → render → Telegram (video, `cover.png`, izoh). Qo'lda tasdiq faqat `--review`.
- `studio.py render`: `video/out/<slug>.mp4`, `video/out/<slug>/{cover.png,caption.txt}`; `--no-send` = yubormaslik; yuborish xatosi faqat ogohlantiradi.
- Muqova: `studio/CoverFrame.tsx` (sarlavha, `@siroat_eshigi`, markaziy 1080×1080) + reel'ning `Cover.tsx` ramzi.
- SDK `video/src/blueprint/`, studiya `video/src/studio/`, reel papkalari `video/src/reels/` (git'da faqat `demo`).
- Skills: `bashar-director`, `svg-craft`, `foley-audio`. Hook: `.claude/hooks/check_reel.py`.
- Lokal Whisper uchun `--with av<16`. Avtomatik shablonli konveyer saqlangan, ishlatilmaydi.
- Reel'lar: `reel-20261203-1` (yuborilmagan), `reel-20261204-1` (2026-12-04 Telegram'ga to'liq paket yuborildi). Foydalanuvchi bahosi hali yo'q.

## Tasbeh (zikr) generatori (2026-12-05, commit 5d814aa, push qilinmagan)
- `cd video && node scripts/tasbeh.mjs --zikr ... --count 33 --tempo 0.95 --theme rainy_night` → `out/tasbeh/*.mp4` (1080x1920, 60fps, -14 LUFS, musiqasiz). Kod: `video/src/tasbeh/`, `scripts/tasbeh*.mjs`, `tests/tasbeh.test.mts`.
- Sinov: astagfirulloh 33, rainy_night, 34 s, 27 s da render. Foydalanuvchi bahosi kutilmoqda.

## Hikoyaviy reel viral standarti (2026-12-05, commit qilingan, push yo'q)
- 0-soniya hook: `cut_voice(hook=True)` + `trim_lead` (1-so'z 60 ms da); blueprint rejasiga `ZERO_HOOK_RULE`; shablonlarda `opening()`.
- Kamera: silliq push/pan, har <=3.5 s yangi nishon (`rhythm.ts`, `Camera.tsx`). SFX: `accents` (>=1 s, `whoosh` yo'q).
- Ko'rinish: to'q zumrad-tun; 2 qatorli aktiv-so'z subtitr (Y~1440), imzo `@siroat_eshigi` (`BrandFrame.tsx`).
- Qoidalar: yuzsiz personajlar, 0-kadrda vaziyat, 2-3 sahna bitta olamda. Och "tong" varianti rad etildi (`work/backup/dawn/`).

## Production TO'XTATILGAN
- `reel.yml`: `disabled_manually`. Mac `com.siroat.flowworker`: disabled. `acc1` Flow krediti: 1020. `stock.yml` ishlaydi.

## Ochiq muammolar
- Matnni endi hech kim renderdan oldin o'qimaydi; lokal `faster-whisper` o'zbekchani ko'p buzadi. `GROQ_API_KEY` lokalda yo'q.
- Telegram lokalda ishlaydi; GitHub secret `TELEGRAM_CHAT_ID` ga tegilmagan. `tg_send.py` ning stdin-token o'zgarishi CI'da sinalmagan.
- Yangi ma'ruza uchun `python pipeline/stock.py pull N` (N = allaqachon olinganlar + 1).
- `vtracer` binari yo'q (kerak bo'lsa `uv run --with vtracer`).

## Kalitlar (faqat nom)
- `GEMINI_API_KEYS`, `GROQ_API_KEY`, Kaggle, `VAULT_KEY`, Telegram token: GitHub secret `<set>`; lokalda Gemini/Groq `<missing>`, Telegram token va chat_id `.env` da `<set>`.

## Keyingi 3 ta aniq vazifa
1. Foydalanuvchi `reel-20261204-1` paketini Telegram'da tekshiradi (matn, muqova, izoh).
2. `GROQ_API_KEY` ni lokal `.env` ga qo'shish (transkripsiya sifati avtomatik rejim uchun muhim).
3. Buyruq bilan: lokal commit'larni `origin/main` ustiga bitta qilib siqish (zaxira branch; tarixda ma'ruza ID va so'zlari tekshiriladi), push.
