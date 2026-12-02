---
tags: [decisions]
updated: 2026-12-03
---
# DECISIONS — qarorlar va darslar

> Yangi qaror qo'shilsa shu yerga sana bilan yozing. Eskisini o'chirmang — "bekor qilindi" deb belgilang. Bog'liq: [[STATE]], [[STYLE_DNA]].

## Qaytarilmasligi shart (lessons)

### v7 (dark graphic novel) bekor qilingan
- `STYLE_V` tarixi: v5 photoreal → v6 painterly → v7 graphic novel → v8 Hybrid Bashar 2.5D → **v9 3-Act Bashar film** (joriy).
- v5/v6/v7 eskirgan; eski plan'lar qayta yaratiladi (`run.py`: v7 rejasi o'chiriladi, v8+ sahnalarni noldan rejalaydi).
- v7 dan faqat 2 overlay qolgan (0-3 s hook sarlavha, oxiridagi send/save nudge — `video/src/overlays.tsx`). v7 uslubiga qaytilmaydi.

### `ENABLE_BG_AUDIO = False` (2026-12-02)
- `pipeline/run.py`: musiqa, ambient, SFX yo'q — faqat ma'ruzachining toza ovozi. `HybridBasharReel` da bitta `<Audio>`.
- Sound asset'lar o'chirilgan; test `tests/test_hybrid_plan.py` `ENABLE_BG_AUDIO is False` ni tekshiradi. Qayta yoqmang.

### -91 dB jimlik yakuni
- Ovoz oxirgi so'z + 0.12 s da 120 ms fade bilan kesiladi, keyin `apad` bilan toza raqamli jimlik.
- O'lchov: video dumi `volumedetect max_volume = -91.0 dB`. Sabab: yakundagi tinch kadr ma'ruzaning keyingi gapini olib kelmasin.
- Tekshirish: `ffmpeg -sseof -1.2 -i out.mp4 -af volumedetect -f null -` → ≈ -91 dB bo'lishi kerak.

### `02_side_walking_fg.png` CHAPGA qaragan
- Yuz, soqol va oldingi oyoq chapga — u **o'ngdan chapga** yuradi (`9f02acc`). Avvalgi "o'ngga qaragan" taxmini xato edi.
- Manba: `video/src/hybrid/motion.ts` sharhi, `journey_walk`. Hech qachon ko'zgu qilinmaydi; yo'nalish shu faktdan olinadi.

### Gemini fallback zanjiri
- Asosiy matn modeli `gemini-3.5-flash`; 10 s probe (`PROBE_TIMEOUT_S`) bilan sog'ligi tekshiriladi.
- Band bo'lsa (503/504/timeout, `ModelBusy`) kalitlar yoqilmaydi, darhol keyingi modelga: `gemini-3.5-flash-lite` → `gemini-flash-lite-latest` → `gemini-flash-latest` → Groq.
- `gemini-2.5-flash(-lite)` bu kalitlar uchun 404 (eskirgan) — ishlatilmaydi.
- Imlo (`SPELL_V 8`): 3.5-flash 20 s ichida 1 marta; aks holda 3.5-flash-lite javobini Groq `llama-3.3-70b-versatile` tekshiradi.

### `previews` push non-fatal
- `reel.yml` dagi "Publish previews to the 'previews' branch" qadami: `continue-on-error: true` + 1 qayta urinish (`3baeafb`).
- Sabab: run 46947125338 da video chiqdi, lekin previews push yiqilib, run `failure` va yolg'on "reel chiqmadi" xabari ketdi. `--prepare` va `last_reel_date` ishlashi shart.

## Boshqa qarorlar
- Planner Completeness Gate tanlagan oraliqdan 1.5 s dan ortiq siljimaydi; oldingi gapga ishora qiluvchi boshlanishlar rad etiladi (`3baeafb`).
- Veo faqat 3 sahnada (hook, act-2 action, oxirgi) — kredit tejash; qolgani Nano Banana Pro + Remotion 2.5D.
- Repo PUBLIC: maxfiy promptlar/config faqat `vault.enc` da (`scripts/vault.sh lock|unlock|check`). Yangi maxfiy fayl → `vault.sh` PATHS + `.gitignore` birga.
- `memory/` public: faqat public kodda bor faktlar; vault ichidagi prompt matnlari ko'chirilmaydi.
