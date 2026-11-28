# bashar.uz reellari tahlili (5 ta namuna, 43–92 s)

## Format
- 720×1280, 24 fps, ovoz: faqat ma'ruzachi ovozi (musiqasiz).
- Yuz ko'rsatilmaydi, ma'ruzachi kadrda yo'q – butun video illyustratsiyadan iborat.

## Gap ↔ animatsiya qoidasi
- **Har 2–4 soniyalik ibora = yangi rasm.** 70 s video ≈ 20–25 ta sahna (ffmpeg kesim tahlili: o'rtacha 3 s).
- Rasm aytilgan gapni **so'zma-so'z** yoki **aniq metafora** bilan ko'rsatadi:
  - "Masalan, siz bir ustasiz" → duradgorlik ustaxonasida usta
  - "qanaqa funksiyalari" → tishli g'ildiraklar yaqindan
  - "qaysi mamlakatda yasalgan" → zavod konveyeri
  - "xulqingiz" → yer ostidagi daraxt ildizlari
  - "o'n milliard" → pul pachkalaridan bulutlar ustidagi zinapoya
  - "tinchligimiz" → g'isht devor oldida turgan odam; "80-problemalar" → devordagi yoriq g'ishtlar
  - "Qo'lida dunyoning pulini" → yaxta, pul to'la chamadon
- Bir hikoya ichida qahramon va joy saqlanadi (usta + ustaxona bir necha sahna davom etadi), kadr turi almashadi: umumiy → o'rta → yaqin detal → tepadan.

## Vizual uslub
- Qo'lda chizilgan 2D, akvarel bo'yoq, qog'oz donadorligi, ingichka to'q kulrang kontur.
- Palitra: qum-bej, krem, oxra, shalfey/firuza yashil, terrakota, xira ko'k osmon; "oltin soat" yorug'ligi.
- Qahramonlar **yuzsiz**, erkaklar do'ppi/oddiy kiyimda, ayollar hijob/niqobda.

## Harakat
- Kamera sekin zoom/pan; havoda suzuvchi chang zarralari, ba'zan to'kilayotgan barglar.
- Ayrim sahnalarda qahramon harakatlanadi (qo'l mashinani yoqadi, qayiq suzadi) – image-to-video uslubi.
- O'tishlar: asosan keskin kesim, ba'zan qisqa eritish.

## Subtitr
- Pastki 3-chorakda, keng krem rangli "yorug'lik" fon (chetlari yumshoq).
- Ibora so'zma-so'z yig'iladi; yangi so'z och rangdan to'q yashilga o'tadi.
- Shrift: qalin grotesk (Inter ExtraBold'ga yaqin), rang to'q yashil `#173a2c`; kalit so'z oxra `#b48a52`.
- Ostida kichik yashil brend yozuvi.

## Tizimdagi aksi
| Namuna | Kod |
|---|---|
| ibora = sahna | `make_beats()` 2–4 s / ≤6 so'z |
| so'zma-so'z/metafora rasm | Claude rejasi → `prompt` (PLAN_PROMPT) |
| akvarel, yuzsiz | `pipeline/style.md` → fal.ai FLUX |
| qahramon harakati | `animate` → Kling image-to-video (har videoda ≤4) |
| zoom/pan, chang, barg, qog'oz | `video/src/scenes.tsx` |
| subtitr | `video/src/Captions.tsx` |
