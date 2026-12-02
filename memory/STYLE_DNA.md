---
tags: [style]
updated: 2026-12-03
---
# STYLE_DNA — bashar.uz vizual DNK

> Manba haqiqati: `pipeline/style_dna.py` (STYLE_V 9), `video/src/hybrid/*`. Bu yerda faqat qisqa xulosa. Bog'liq: [[DECISIONS]], [[STATE]].

## Uslub
Refined 2D editorial flat-vector + soft gouache kitob illyustratsiyasi, matte qog'oz teksturasi, uzun yumshoq soyalar. Hozirgi Markaziy Osiyo: hovlilar, arkalar, tungi masjid, dalalar, yo'llar, tog'lar.

## Palitra (qulflangan)
| Rang | Hex | Qayerda |
|---|---|---|
| Tungi zumrad-teal fon | `#0D2B2A` → `#163834` | asosiy fon, Act 1 |
| Iliq oltin-amber nur | `#D49A42` / `#F2C97D` | ufq, rim light, Act 2-3 |
| Kedr / tuproq | `#5C3D28` / `#2A1F1A` | yog'och, yer |
| Subtitr kalit so'zi | `#E6A57E` (shaftoli-oltin) | aytilgan so'z |

## Subtitrlar — Blur-to-Sharp (`Subtitles.tsx`)
- Hali aytilmagan so'z: xira (opacity 0.42, blur 3.5 px) → aytilganda ~6 kadrda keskin bo'ladi; kalit so'zlar `#E6A57E` + yengil glow.
- Gap kirishi 6 kadr (fade + 8 px ko'tarilish), chiqishi 6 kadr (fade + blur + 6 px). 1.2 s+ jimlikda ekran bo'sh.
- Arabcha: Amiri, RTL. Matn pastki-o'rta uchdan birda, kadr u yerda tinch.

## Brend joylashuvi (`Brand.tsx`)
- **Tepa:** ingichka chiziqli sharqona arka/eshik logosi ("Siroat Eshigi" belgisi), y ≈ 8.5 %. Tepa 0-16 % tinch qorong'i osmon — logo quyosh/oy/gumbaz ustiga tushmaydi.
- **Past:** subtitrlar ostida `siroat_eshigi` kanal nomi.

## Sayohatchi (TRAVELER_DNA)
Bitta yolg'iz, kamtar yosh markaziy osiyolik yigit, to'q palto, oddiy ko'ylak, to'q do'ppi. Faqat orqadan yoki oltin rim-light'li yon siluet; kameraga qaramaydi; **yuzsiz** (ko'z, burun, og'iz yo'q). Makro kadrlarda odam yo'q.

## 3-Act Story Arc (`ACTS`)
| Act | Nom | Ulush | Kayfiyat | Fizika (Veo) |
|---|---|---|---|---|
| 1 | trial | 35 % | tungi teal, bitta fonar, yomg'ir, tuman | yomg'ir chiziqlari, ko'lmak halqalari |
| 2 | road | 35 % | teal soyalar vs ochilayotgan oltin nur | sekin qadamlar, bulut ochilishi, nur ustunlari |
| 3 | peace | 30 % | oltin tong, keng vodiy, zumrad tepaliklar | o't tebranishi, uzoq qushlar, oltin chang |

Kamera rakurslari: `wide_establishing`, `low_angle_footsteps`, `side_profile_rim`, `macro_detail`, `over_shoulder_horizon`.
Kadr: bitta uzluksiz full-bleed sahna (band, ramka, kollaj yo'q); tepa va pastki-o'rta qism tinch.

## Veo 3.1 Lite — Anti-3D qulfi (`VEO_STYLE_LOCK`)
Har motion prompt oxiriga qo'shiladi: aniq 2D qo'lda chizilgan gouache/flat-vector uslubini saqlash, matte qog'oz teksturasi, sokin tabiiy harakat, sekin barqaror kamera.
**Qat'iyan:** 3D CGI yo'q, fotorealizm yo'q, yaltiroq yuz yo'q, morphing yo'q, kamera titrashi yo'q, matn/subtitr yo'q.
