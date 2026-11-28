# flow-image-factory — HANDOFF

Holat sanasi: 2026-11-17. Har bir fakt buyruq yoki kodni o'qish bilan tekshirilgan; tekshirilmaganlari shunday belgilangan.

## 1. Muhit (tekshirilgan buyruqlar)

| Narsa | Qiymat | Qanday tekshirildi |
|---|---|---|
| macOS | 26.7.1 (25G241), Apple Silicon (aarch64) | `sw_vers`, `uv --version` |
| Python | 3.12.15, `~/.local/bin/python3` | `python3 --version`, `which python3` |
| Node | v24.21.0 | `node --version` (factory ishlatmaydi) |
| uv | 0.13.0 | `uv --version` |
| gflow | 0.101.0, `~/.local/bin/gflow` (uv tool) | `which gflow`, `gflow --version`; `gflow update` → "up to date" |
| Playwright Chromium | gflow-cli tool muhitidagi playwright bilan o'rnatilgan, `~/Library/Caches/ms-playwright/` | `playwright install chromium` chiqishi |
| Python paketlari | factory faqat standart kutubxonadan foydalanadi; `pip list` da tashqi paket kerak emas | `factory.py` importlari: argparse, datetime, json, os, pathlib, re, subprocess, sys, time |

## 2. Fayllar

- `factory.py` — navbat: `run`, `status`, `calibrate`, `reset`.
- `config.json` — model `nano-pro`, aspect `9:16`, `upscale: "2k"`, `default_daily_limit: 20`, 3 ta profil.
- `tests/test_factory.py`, `tests/fake_gflow.py` — soxta gflow bilan 8 ta test, tarmoqsiz. Oxirgi natija: `Ran 8 tests ... OK`.
- `prompts.txt` — 3 ta sinov prompti.
- Ish vaqtida yaratiladi (ZIP'da yo'q, `.gitignore` da): `out/`, `state.json`, `results.jsonl`, `_upscale_tmp/`.

## 3. Qanday ishlaydi (kod bo'yicha)

1. `run` boshida hamma profillarning `needs_login` belgisi `False` qilinadi (`observed` tegilmaydi).
2. Har prompt uchun eng kam ishlatilgan, limiti to'lmagan, `exhausted`/`needs_login` bo'lmagan profil tanlanadi.
3. `gflow image t2i ... -o json` chaqiriladi; profil `GFLOW_CLI_PROFILE` env orqali beriladi (haqiqiy run'da `acc2` uchun "No session for profile 'acc2'" chiqqani bu ishlashini tasdiqlaydi).
4. `upscale` yoqilgan bo'lsa `gflow image upscale MEDIA --scale 2k`, xatoda 3 marta qayta urinadi; 1K asl nusxa `out/_1k/` ga ko'chiriladi.
5. Xato turlari: `rc==3` yoki "No session / run gflow auth login" matni → `needs_login`; `rc==11` → profil band (gflow kodida `ProfileLockedError` = `ConfigurationError` = 11); matnda quota/limit/429/credits → `exhausted`; boshqasi → `retries` marta qayta urinish.
6. Allaqachon bor fayllar o'tkazib yuboriladi — to'xtab qolsa qayta `run` davom ettiradi.

## 4. Bugungi o'zgarishlar

- Xato tuzatildi: gflow 0.101.0 sessiyasi yo'q profil uchun `rc=2` qaytaradi (gflow'ning exit-code xaritasidan o'tmaydi), factory faqat `rc=3` ni kutardi → bitta login qilinmagan profil butun run'ni to'xtatardi. Endi `LOGIN_RE` matn bo'yicha ham aniqlaydi. Test: `test_no_session_rc2_falls_over`.
- `run` boshida `needs_login` tozalanadi. Test: `test_run_clears_needs_login_keeps_observed`.

## 5. Tekshirilgan haqiqiy natijalar

- Model nomi `nano-pro` → Flow'da "Nano Banana Pro" (`GEM_PIX_2`) — `gflow models list`.
- 9:16 da t2i 768×1376 beradi, 2K upscale 1536×2752 — `sips` bilan o'lchangan (3 ta fayl). 1:1 da 1024 → 2048×2048.
- gflow `--out-file x.png` berilsa ham `.jpg` (JPEG) yozadi.
- Project ID `t2i -o json` javobidagi `project_id` maydonidan olinadi.
- Kredit: bugungi 5 ta t2i va 4 ta upscale'dan oldin ham, keyin ham `gflow credits user` → 1050. Ya'ni Nano Banana Pro rasm va 2K upscale shu akkauntda kredit olmadi (boshqa akkauntlar yoki boshqa model uchun tekshirilmagan).
- `gflow image upscale` bir marta `UiSelectorDriftError` (exit 23) bilan yiqildi, xuddi shu buyruq keyin ishladi — vaqtinchalik xato deb hisoblanadi; factory 3 marta qayta urinadi.
- Profillar: 3 ta profil login qilingan va `gflow auth status` bilan tasdiqlangan (har biri boshqa Google hisobi). Hisob nomlari bu faylga yozilmagan.

## 6. Tezlik (`results.jsonl` va fayl vaqtlaridan, yangi rasm yaratilmagan)

| Rasm | Boshlanish | 1K fayl yozildi | Tayyor (jurnal `ok`) | t2i | upscale+ko'chirish | Jami |
|---|---|---|---|---|---|---|
| 0002 blue car | ~20:52:25 (run boshi) | 20:52:54 | 20:53:58 | ~29 s | ~64 s | ~93 s |
| 0003 green tree | ~20:54:00 (ok + 2 s delay) | 20:54:27 | 20:55:33 | ~27 s | ~66 s | ~93 s |
| 0001 red apple | o'lchanmagan (1-run boshlanish vaqti jurnalda yo'q) | 20:50:25 | 20:51:27 | — | ~62 s | o'lchanmagan |

- 2K bilan bitta rasm ≈ 1.5 daqiqa, ya'ni bitta jarayonda soatiga ≈ 38 rasm (2 ta o'lchovdan; ishonchliligi past).
- 2K'siz (faqat t2i) ≈ 30 s/rasm — t2i qismidan hisoblangan, upscale'siz to'liq run o'lchanmagan.
- Kunlik haqiqiy limit: **o'lchanmagan** (`calibrate` ishga tushirilmagan). `default_daily_limit: 20` — config'dagi taxmin, haqiqiy emas.
- Bir nechta profil parallel ishlashi: yo'q, factory ketma-ket ishlaydi; parallel tezlik o'lchanmagan.

## 7. Daemon / avtomatik ishga tushish

Yo'q, qo'lda ishga tushiriladi, Mac uxlasa jarayon to'xtaydi. Tekshirildi: `crontab -l` → yo'q; `~/Library/LaunchAgents` va `launchctl list` da gflow/factory bilan bog'liq agent yo'q; kodda daemon/caffeinate yo'q. (Mac'da boshqa, bu loyihaga aloqasi bo'lmagan "keepawake" LaunchAgent bor — uning ta'siri tekshirilmagan.)

## 8. Ochiq masalalar / tekshirilmagan

- Kvota tugaganda gflow qaytaradigan aniq matn va kod tekshirilmagan (`QUOTA_RE` taxminiy regex). `GFLOW_CLI_EXIT_CODES=2` rejimida `RateLimitError` → 40, `InsufficientCreditsError` → 37 (gflow kodidan), lekin factory ularni kod bo'yicha emas, matn bo'yicha tutadi.
- `calibrate` hech qachon haqiqiy gflow bilan ishlatilmagan.
- `acc2`/`acc3` da haqiqiy rasm yaratilmagan; ularning kredit/limit holati tekshirilmagan.
- Sessiyalar qancha vaqt yashashi va `gflow auth renew` kerakligi tekshirilmagan.
- `config.json` dagi `acc2`/`acc3` `project` bo'sh — har rasm uchun yangi vaqtinchalik Flow loyihasi ochiladi.

## 9. Xavfsizlik

- `~/Library/Application Support/gflow-cli/profile_*` — Google sessiyalari (parol kabi). Nusxalamang, yuklamang.
- `~/Library/Application Support/gflow-cli/incidents/` — skrinshot va imzolangan havolalar bo'lishi mumkin; ulashmang.
- `gflow ... -o json` javobidagi `fife_url` imzolangan (`Signature=`, `Expires=`) havola — loglarga yozmang.
