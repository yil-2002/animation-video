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
- 2026-12-03: production uchun amalda; faqat yangi `blueprint_2d` modulida Foley SFX foydalanuvchi so'rovi bilan ruxsat etildi.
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
- (2026-12-03 BEKOR QILINDI, pastga qara) Veo faqat 3 sahnada (hook, act-2 action, oxirgi) — kredit tejash; qolgani Nano Banana Pro + Remotion 2.5D.
- Repo PUBLIC: maxfiy promptlar/config faqat `vault.enc` da (`scripts/vault.sh lock|unlock|check`). Yangi maxfiy fayl → `vault.sh` PATHS + `.gitignore` birga.
- `memory/` public: faqat public kodda bor faktlar; vault ichidagi prompt matnlari ko'chirilmaydi.

## 2026-12-03

### Veo'dan voz kechildi — Vector 2.5D (Remotion)
- Sukut bo'yicha `use_veo = False` (`USE_VEO` env ustun). Sabab: kredit sarfi va Veo klipida bosh burilishi, sharpa, zarralar.
- Rasmlarda odam yo'q; bitta qahramon = `traveler_silhouette.png` qatlami (har rasmga chizdirish "5 xil odam" berdi).
- Siluetli ikki kadr orasida crossfade yo'q (qo'sh sharpa). Rim light atrofni to'liq aylanmasin (halo).

### Subtitr — ma'ruzachining o'z so'zi
- Faqat imlo/tinish tuzatiladi, sinonim bilan almashtirish taqiqlanadi (prompt + `_same_stem` himoyasi), `SPELL_V 9`.
- Sabab: zaxira model so'zlarni almashtirgan; Groq `llama-3.3-70b-versatile` 404 → audit `openai/gpt-oss-120b`.

### Darslar
- Planner transkriptda yo'q ibora raqamini o'ylab topishi mumkin → diapazon tekshiruvi (run 47097656936 `IndexError`).
- Pauzadagi Mac worker eski cron run'ni to'xtatmaydi: eski kod "stills only" bilan aralash reel chiqardi → workflow'ni ham o'chiring.
- `scripts/vault.sh lock-state` holat tekshiruvi EMAS (vault.enc ni qayta yozadi) — lokal ishlatilmaydi.

### Motion Engine v2 vizual uslubi tasdiqlandi (2026-12-03)
- `blueprint_2d` (`NisReel`: 7 sahna, Blueprint -> Action -> Solid) asosiy shablon uslubi sifatida foydalanuvchi tomonidan tasdiqlandi.
- SFX spikerdan ~21-22 dB past; 600-1400 Hz tana, 3.5 kHz dan yuqori shovqin yo'q.
- Qayta ishlangan ma'ruzaning asl audiosi saqlanmaydi (`stock.py` relizdan o'chiradi): v2 uchun manbani saqlash kerak.

### v2 reel = storyboard.json (2026-12-03)
- Model/planner faqat shablon, obyekt va so'z raqamini tanlaydi; kadrlarni kod hisoblaydi. Safe-zone y 230..1370 majburiy (obyektlarning tinch holati).
- Audio manbasi: `processed` bo'lganda kesilgan siqilmagan klip saqlanadi (hali amalga oshirilmagan, 3-bosqich bilan).
- Dars: so'z vaqtiga bog'langan lahza 1 ms farqdan 1 kadr siljishi mumkin (`.5` chegarasi) - baseline bilan PSNR/audio solishtir.

### v2 planner (2026-12-03)
- Yagona manba `video/src/blueprint/manifest.json` (Python va TS o'qiydi). Slot: `accept` ro'yxati + `fit` xonasi (katta obyekt kichrayadi).
- Model faqat shablon, obyekt va so'z indekslarini beradi; vaqt/kadr/anchor kodda. Xato reja ko'pi bilan 2 marta qaytariladi, so'ng `PlanError` (zaxira reja yo'q).
- Testlar sintetik neytral matnda (`tests/fixtures/storyboard_*`).

### Slotlarda o'qilishi (2026-12-03)
- Hech bir ruxsat etilgan obyekt katalog o'lchamining 0.7 idan kichik chizilmaydi (test). Tarozi `reveal-hide`, `part-reveal` va tor javonlardan olindi.

### v2 konveyerda (2026-12-03)
- `run.py --engine blueprint` (default `hybrid`); `cut_voice()` ikkala dvigatel uchun bir xil. `--dry-run` hech narsa yozmaydi.
- Ishlatilgan audio: FLAC + kesish xaritasi, shifrlangan, `lecture-clips` releasida **tasodifiy nom** bilan (ID ochiqqa chiqmasin). `reel.yml` dagi alohida qadam (`pipeline/keep.py`).
- SFX balandligi o'lchangan `voiceLufs` ga ergashadi (`mix.ts`, ref -14.3).


### v2 planner: vaqt hisobi kodda (2026-12-03)
- Sahna chegaralarini `storyboard.segment()` bo'ladi; model faqat shablon, obyekt, kalit so'z tanlaydi. Sabab: model davomiylikni 3 dry-run'da uddalamadi.
- 1 marta repair, keyin xato tanlov kod bilan almashtiriladi (`::warning::`). `PlanError` run'ni to'xtatmaydi.
- Bo'linmaydigan uzun bo'lak: `hold` (animatsiya shablon maksimumida tugab, kadr turadi).

### Yakuniy yo'nalish (2026-12-03)
- Avtomatik pipeline: `hybrid` (Vector 2.5D). `blueprint_2d` v1 faqat maxsus reellar uchun; katalog kengaymaguncha default qilinmaydi.
- Subtitr qo'riqchisi: sinonim almashtirish bloklanadi; Whisper'ning mavjud bo'lmagan so'zlari tuzatiladi. Qaysi token so'z emasligini alohida so'rov aniqlaydi va u taklif qilingan almashtirishni ko'rmaydi. Javob bo'lmasa qattiq qoida qoladi.
- Dars: faqat fonetik o'xshashlik bilan qo'riqlash to'g'ri tuzatishlarni ham rad etadi (dry-run 47136035467).
- Ochiq repoga ma'ruza matni kirmaydi: branch siqib merge qilinadi, lokal zaxira push qilinmaydi.


### Yagona dvigatel: `blueprint` (2026-12-03) — "Yakuniy yo'nalish (2026-12-03)" bekor qilindi
- Foydalanuvchi qarori: loyiha 100% `blueprint` (Blueprint -> Action -> Solid + Foley SFX): 0 Flow krediti, Mac worker kerak emas. `hybrid` va Flow worker to'xtatildi; kod o'chirilmagan, faqat `--engine hybrid` bilan.
- `run.py` va `reel.yml` standarti `blueprint`; bu dvigatel Flow navbatini o'qimaydi. `veo`/`prepare`/`flow` faqat `engine=hybrid`.
- Katalogga 15 universal obyekt (`catalog/universal.ts`), har biriga `tags` — planner ma'noga qarab tanlaydi.
- `weigh`/`pour` faqat nutqda savdo/o'lchov yoki mehmondorchilik so'zlari bo'lsa taklif qilinadi (`manifest.onlyForWords`): kod filtrlaydi, modelga ishonilmaydi.
- Sinxron darsi: tiklangan arabcha iqtibos bir token erta tushsa, oxirgi so'zning lotincha aks-sadosi qolib, keyingi blokni oldinga suradi (`_absorb_echo`).

### Individual Blueprint Motion Studio (2026-12-03) — shablon + katalog asosiy yo'l emas
- Foydalanuvchi qarori: har ma'ruzaga noldan noyob sahnalar va obyektlar. Asosiy yo'l `/make-reel`; sahnalar `video/src/reels/<slug>/`.
- Avtomatik konveyer (`run.py`/`reel.yml`, shablonli `blueprint`) kodda qoldi, `reel.yml` o'chiq.
- Subtitr matni foydalanuvchi tasdiqlamaguncha render bo'lmaydi (`studio.py` matn hash'ini tekshiradi).
- Reel papkalari git'ga kirmaydi (ma'ruza matni; repo ochiq). Faqat sun'iy `demo`.
- QA: `qa_grid.mjs` (sahna boshiga 20/55/90 %, bitta varaq) + `check_svg_bounds.mjs`; bu `ffmpeg` da `drawtext` yo'q.
- Subtitr darslari (dry-run 47152117461): model clip'ning katta qismini "restored" desa, qo'riqchi amalda o'chadi — endi bunday da'vo e'tiborga olinmaydi; so'z 4 s dan uzoqqa ko'chirilmaydi; qayta tartiblash faqat qisqa bo'lakda; ustma-ust tushgan takror token bitta; kesish oldingi gap qoldig'idan boshlanmaydi; so'z boshidagi apostrof — yo'qolgan "oʻ/gʻ".
- Sababi to'liq isbotlanmagan (Whisper xom tokenlari saqlanmagan edi); endi spelling keshiga yoziladi.

### Reel Telegram'ga avtomatik (2026-12-03)
- Foydalanuvchi qarori: har `studio.py render` tayyor MP4 ni mavjud `tg_send.py` orqali yuboradi; `--no-send` ixtiyoriy; yuborish xatosi renderni yiqitmaydi.
- Bot token `curl` ga stdin (`-K -`) orqali beriladi, buyruq qatorida ko'rinmaydi.

### To'liq avtomatik /make-reel (2026-12-04)
- Foydalanuvchi qarori: matn tasdig'ida to'xtash yo'q, `--review` ixtiyoriy. Avvalgi "majburiy tasdiq" qarori shu bilan almashdi.
- Xavfsizlik o'rniga: oyat/hadis/hukm so'zlari noaniq bo'lsa boshqa parcha tanlanadi; ma'ruzachi aytmagan manba qo'shilmaydi; shubhali so'zlar hisobotda.
- Zanjir oxiri doim: muqova, Instagram izohi, Telegram'ga uchalasi.
- 2026-12-05: yuz chizgilarisiz (ko'z/burun/og'izsiz) bir nechta stilizatsiyalangan personaj ruxsat etildi (yon, orqa,
  yarim burilgan). "Bitta orqadan siluet" qoidasini bekor qiladi (studio/blueprint uchun).
- 2026-12-05: "zumrad-tong" och ko'rinishi va 1 qatorli subtitr sinaldi va rad etildi; to'q zumrad-tun + 2 qatorli aktiv-so'z qoladi.
