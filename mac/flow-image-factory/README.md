# flow-image-factory

3 ta Google akkaunt (gflow-cli profillari) bo'ylab rasm generatsiyasini taqsimlaydi.
Akkaunt limitiga yetsa keyingisiga o'tadi, login tugasa belgilaydi, kuniga haqiqiy limitni o'lchaydi.

## Birinchi sozlash (Mac, bir marta)
1. `uv tool install gflow-cli` (yoki `pip install gflow-cli`)
2. `uv tool run --from gflow-cli playwright install chromium`
3. Har akkaunt uchun: `gflow auth login --browser chrome --profile acc1` (acc2, acc3 ham)
4. `gflow auth list` bilan 3 profil ko'rinishini tekshiring.
5. Model nomi: `nano-pro` (gflow v0.101.0 bo'yicha tekshirilgan).
6. `project` ixtiyoriy: bo'sh qoldirsangiz gflow har safar vaqtinchalik loyiha ochadi.

## 2K
`config.json` da `"upscale": "2k"` bo'lsa, har rasm 1024 px da yaratilib, keyin `gflow image upscale --scale 2k` bilan 2048 px qilinadi (kredit sarflamaydi, vaqtinchalik exit 23 xatosida 3 marta qayta uriniladi). Asl 1K nusxa `out/_1k/` da qoladi. Upscale yiqilsa 1K rasm saqlanadi va jurnalga `upscale_failed` yoziladi. O'chirish uchun `"upscale": null`.

## Ishlatish
- `python3 factory.py calibrate acc1` — haqiqiy kunlik limitni o'lchaydi (avval shuni qiling).
- `python3 factory.py run prompts.txt` — har qator bitta prompt. To'xtasa qayta ishga tushirsangiz davom etadi.
- `python3 factory.py status` — akkauntlar holati va kuzatilgan limitlar.
- Natija: `out/`, jurnal: `results.jsonl`.

## Test
`python3 -m unittest tests.test_factory` (soxta gflow bilan, tarmoq kerak emas).

## Eslatma
gflow-cli noofitsial. Sessiya papkalari (`profile_*`) parol kabi sir. Yuklamang va gitga qo'shmang.
Tekshirilmagan: 2K chiqishi, `model` nomi, project ID olish buyrug'i.
