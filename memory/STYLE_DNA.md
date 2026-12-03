---
tags: [style]
updated: 2026-12-03
---
# STYLE_DNA — bashar.uz vizual DNK (v11 Vector 2.5D, test video tasdiqi kutilmoqda)

> Manba haqiqati: `pipeline/style_dna.py` (STYLE_V 11), `video/src/hybrid/*`. Bu yerda faqat qisqa xulosa. Bog'liq: [[DECISIONS]], [[STATE]].

## Uslub
Toza tekis geometrik 2D vektor (After Effects motion-graphics). Kontur chizig'i, cho'tka izi, qog'oz teksturasi, mato burmasi, realizm va 3D yo'q. Yumshoq atmosfera gradientlari va mayin oltin glow.

## Palitra (qulflangan)
| Rang | Hex | Qayerda |
|---|---|---|
| Tungi zumrad-teal | `#071A1C` `#0D2B2E` `#143B3E` | Act 1–2 |
| Xira tuproq / tosh | `#3D3628` `#5A4A35` | Act 1–2 |
| Iliq oltin tong | `#E6B469` `#F4C97A` `#FFF0C2` | Act 3 |
| Siluet | `#0A1012` | sayohatchi |

## Sayohatchi (bitta Remotion qatlami)
Hech bir rasmga odam chizilmaydi (`NO_PEOPLE`). Yagona qahramon: `assets/traveler_silhouette.png` (nusxasi `video/public/bashar/`), `character_ref.png` dan ajratilgan toza tekis siluet. Har act: 1-shot keng sahna + siluet (`traveler: true`, `GROUND_DNA` yer chizig'i), 2-shot odamsiz makro (`run._stage_and_broll`).
`film.tsx` `Stage`: oyoq 0.668·H, bo'y 23/25/27%, kontakt soyasi, fon va figura parallaxi har xil. Rim light: act 1-2 faqat tepadan, xira; act 3 yorqin oltin. Atrofni aylanuvchi oqish kontur YO'Q. Ikki siluetli kadr orasida crossfade YO'Q (qo'sh sharpa).
Atmosfera: act 1 yomg'ir + chiroq miltillashi, act 2 past tuman, act 3 nafas oluvchi tong nuri. Bokeh/zarra yo'q.

## 3-Act (`ACTS`)
| Act | Nom | Ulush | Harakat (Veo) |
|---|---|---|---|
| 1 | trial | 35 % | yumshoq tuman (suv faqat kadrda bo'lsa) |
| 2 | road | 35 % | yumshoq tuman (suv faqat kadrda bo'lsa) |
| 3 | peace | 30 % | yumshoq tuman, iliq tong nuri |

Kamera rakurslari: `wide_establishing`, `low_angle_footsteps`, `macro_detail`, `over_shoulder_horizon`.
Kadr: bitta uzluksiz full-bleed sahna; sayohatchi balandligi: `wide_establishing` ~18–22%, `over_shoulder_horizon` ~25–30%; pastki 30% bo'sh silliq gradient `#071A1C`→`#040C0E` (subtitr); qatlamli yumshoq tepaliklar, tuman; osmon va tepaliklar silliq toza gradient (havoda zarra/nuqta yo'q).

## Veo (o'chirilgan)
Sukut bo'yicha yo'q (0 kredit). Faqat `USE_VEO=true` yoki config `use_veo` bilan; `VEO_STYLE_LOCK` kodda qoladi.

## Subtitrlar — Blur-to-Sharp (`Subtitles.tsx`)
- Hali aytilmagan so'z xira (opacity 0.42, blur 3.5 px) → aytilganda ~6 kadrda keskin; kalit so'z `#E6A57E` + glow.
- Gap kirishi/chiqishi 6 kadr. Arabcha: Amiri, RTL.

## Brend (`Brand.tsx`)
- Tepa: arka/eshik logosi, y ≈ 8.5 %; tepa 0-16 % tinch.
- Past: subtitrlar ostida `siroat_eshigi`.
