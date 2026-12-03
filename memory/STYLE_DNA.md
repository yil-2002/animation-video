---
tags: [style]
updated: 2026-12-03
---
# STYLE_DNA — bashar.uz vizual DNK (v10, kadr tasdiqi kutilmoqda)

> Manba haqiqati: `pipeline/style_dna.py` (STYLE_V 10), `video/src/hybrid/*`. Bu yerda faqat qisqa xulosa. Bog'liq: [[DECISIONS]], [[STATE]].

## Uslub
Toza tekis geometrik 2D vektor (After Effects motion-graphics). Kontur chizig'i, cho'tka izi, qog'oz teksturasi, mato burmasi, realizm va 3D yo'q. Yumshoq atmosfera gradientlari va mayin oltin glow.

## Palitra (qulflangan)
| Rang | Hex | Qayerda |
|---|---|---|
| Tungi zumrad-teal | `#071A1C` `#0D2B2E` `#143B3E` | Act 1–2 |
| Xira tuproq / tosh | `#3D3628` `#5A4A35` | Act 1–2 |
| Iliq oltin tong | `#E6B469` `#F4C97A` `#FFF0C2` | Act 3 |
| Siluet | `#0A1012` | sayohatchi |

## Sayohatchi (TRAVELER_DNA)
Nafis tekis ko'mir-qora siluet, tabiiy inson nisbatlari: kichik tabiiy bosh, bo'shashgan yelka va qo'llar, uzun palto. Act 1 va 3 da tinch tik turadi, etak deyarli qimirlamaydi; Act 2 oyoq kadrida (`low_angle_footsteps`) ko'lmakka bitta sekin qadam (Veo qulfi faqat shu kadrda qadamga ruxsat beradi). Orqa belgilari: yoqaning orqa chizig'i, orqa o'rta chok va kesik, tovonlar kameraga. Yuz, ko'z, burun, soqol, tekstura yo'q. Yorug' chekkada yupqa oltin-oq rim-light. Faqat orqadan yoki uzoq siluet; yon rakurs yo'q. Makroda odam yo'q.
- Birlik: tasdiqlangan referens `assets/character_ref.png` har sayohatchili rasm so'roviga biriktiriladi (`mac/flow_agent.py`, `gflow image i2i --ref`).
- Eski krem kesmalar render'da o'chiq (`HERO_CUTOUTS = false`).

## 3-Act (`ACTS`)
| Act | Nom | Ulush | Harakat (Veo) |
|---|---|---|---|
| 1 | trial | 35 % | yumshoq tuman (suv faqat kadrda bo'lsa) |
| 2 | road | 35 % | yumshoq tuman (suv faqat kadrda bo'lsa) |
| 3 | peace | 30 % | yumshoq tuman, iliq tong nuri |

Kamera rakurslari: `wide_establishing`, `low_angle_footsteps`, `macro_detail`, `over_shoulder_horizon`.
Kadr: bitta uzluksiz full-bleed sahna; sayohatchi balandligi: `wide_establishing` ~18–22%, `over_shoulder_horizon` ~25–30%; pastki 30% bo'sh silliq gradient `#071A1C`→`#040C0E` (subtitr); qatlamli yumshoq tepaliklar, tuman; osmon va tepaliklar silliq toza gradient (havoda zarra/nuqta yo'q).

## Veo qulfi (`VEO_STYLE_LOCK`)
Strict 2D flat vector, boshlang'ich kadr aynan; yuz yo'q, sayohatchi orqadan, boshini burmaydi. **Locked static camera** (Veo push-in siluetni xira sharpaga aylantirgan): siluet solid, o'lcham va joyi o'zgarmaydi; faqat orqadagi tuman va kadrdagi mavjud yorug'lik (tong nuri faqat Act 3 fizikasida). Oyoq kadri (`STEP_LOCK`): bitta sekin qadam. Sekin zoom faqat Remotion'da.
Veo keshi boshlang'ich kadr hash'iga bog'langan.

## Subtitrlar — Blur-to-Sharp (`Subtitles.tsx`)
- Hali aytilmagan so'z xira (opacity 0.42, blur 3.5 px) → aytilganda ~6 kadrda keskin; kalit so'z `#E6A57E` + glow.
- Gap kirishi/chiqishi 6 kadr. Arabcha: Amiri, RTL.

## Brend (`Brand.tsx`)
- Tepa: arka/eshik logosi, y ≈ 8.5 %; tepa 0-16 % tinch.
- Past: subtitrlar ostida `siroat_eshigi`.
