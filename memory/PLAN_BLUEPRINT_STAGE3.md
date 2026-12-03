---
tags: [plan, blueprint]
updated: 2026-12-03
---
> **Yakunlangan** (2026-12-03). Joriy holat: [[STATE]].

# Blueprint Engine 3-bosqich: konveyerga ulash (A, B qisman, C, D-tayyorlov bajarildi 2026-12-03)

Asos: [[DECISIONS]], [[STATE]]. Default dvigatel `hybrid` bo'lib qoladi; `blueprint` faqat `--engine blueprint` bilan.

## A. `run.py` ga ulash
1. `build_props` ning ovoz qismini (pauza kesish, `voice.mp3`, so'z vaqtlari, `end_on_silence`) `cut_voice()` ga ajratish; hybrid natijasi o'zgarmasin (test).
2. `blueprint`: `generate()` va `veo` chaqirilmaydi (0 Flow krediti). Kirish: kesilgan so'zlar + `voice.mp3` → `storyboard.plan_storyboard`.
3. Chiqish `video/out/<clip>.json`: storyboard + `_meta` (`composition: BlueprintReel`, `tg_send.py` kutadigan maydonlar).
4. `PlanError` → run xato bilan to'xtaydi, ma'ruza `processed` bo'lmaydi.

## B. Ulashdan oldin yopiladigan bo'shliqlar
- ~~Arabcha RTL/Amiri~~ bajarildi (`captions.ts`, test).
- ~~Ovoz balandligi~~ bajarildi. Tuzatish: tasdiqlangan ovoz allaqachon -14.3 LUFS edi (-18 dB o'rtacha daraja, LUFS emas). Konveyer zanjirida effektlar 22.1 dB past.
- Muqova: `BlueprintCover` still (hozirgi `Cover` hybrid props kutadi).
- Hook sarlavhasi (0-3 s) v2 da yo'q: qo'shiladimi — foydalanuvchi qarori.

## C. `stock.py`: kesilgan audio klipni saqlash
1. `pull` asl `.m4a` ni o'chirmasin (hozir faqat qayta kodlangan `audio.mp3` qoladi).
2. Muvaffaqiyatli reeldan keyin: asl fayldan `t0..t1` → FLAC (mono) + kesish xaritasi (pieces) + so'z vaqtlari.
3. `vault.sh seal` bilan shifrlab alohida `lecture-clips` releasiga. Repo public: ochiq audio yuklanmaydi.
4. Manba YouTube'dan siqilgan keladi: FLAC faqat qo'shimcha yo'qotishning oldini oladi.

## D. Dry-run (push/merge oldidan, GitHub secret'lari bilan)
- `reel.yml` o'chiq qoladi (yoqilsa cron ham ishga tushadi). Alohida `.github/workflows/blueprint-dryrun.yml`: `push` → `dryrun/blueprint` (`workflow_dispatch` fayl `main` ga tushgandagina ishlaydi).
- Qadamlar: unlock → `stock.py pull 1` → `run.py --engine blueprint --dry-run` → render + preview → artifact. Telegram, `previews` push, `processed` yozuvi, vault commit YO'Q; `permissions: contents: read`.
- `--dry-run`: `processed`/policy/Flow navbatiga hech narsa yozmaydi.
- **Push = public.** `dryrun/blueprint` `main` dan bitta yangi commit bo'ladi, ma'ruza matnli fayllarsiz (`nis.storyboard.json`, eski `words.json` tarixi kirmaydi). Lokal branch siqilmaydi.
- Public repo'da log va artifact boshqalarga ham ko'rinadi (hozirgi production artifact'lari kabi).
- Push faqat foydalanuvchi tasdig'i bilan.

## Tartib
cut_voice + testlar → engine ulanishi → Arabcha/LUFS/muqova → audio saqlash → dry-run (tasdiq) → kadrlar ko'rigi → squash + merge (tasdiq).
