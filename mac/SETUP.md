# Mac: Google Flow rasm ishchisini reel tizimiga ulash

Bu faylni Mac'dagi Claude Code bajaradi. Factory (`~/flow-image-factory`) O'ZGARTIRILMAYDI — ishchi uni
`python3 factory.py run <prompts>` bilan chaqiradi va faqat `output_dir`ni vaqtincha o'zgartirib, qaytarib qo'yadi.

## Qanday ishlaydi
- GitHub har reel'dan keyin keyingi 5 ta reel'ning sahna ko'rsatmalarini `flow-jobs` branch'iga "buyurtma" qilib qo'yadi.
- Mac yoqiq bo'lsa, `flow_worker.py` buyurtmalarni olib, factory bilan (3 akkaunt, nano-pro, 2K) chizadi va
  `results/<reel>/b0042.jpg` qilib qaytaradi (1080 px JPEG). Har 5 daqiqada "tirikman" signali yuboradi.
- Kundalik reel Mac'ni KUTMAYDI: tayyor Flow rasmlari bo'lsa oladi, yetishmaganini Kaggle chizadi.
- Akkauntlar limiti tugasa, ishchi 1 soat dam oladi (Flow'ni bezovta qilmaydi), keyin qayta urinadi.

## O'rnatish (bir marta)
0. GitHub'ga kirish: `gh auth login` (GitHub.com → HTTPS → web browser, `yil-2002` akkaunti), keyin `gh auth setup-git`.
1. Factory: `~/flow-image-factory` bo'lsa o'sha ishlatiladi, bo'lmasa repo ichidagi `mac/flow-image-factory` (bir xil kod).
   gflow va 3 ta profil kerak:
   - `which gflow || uv tool install gflow-cli` ; `uv tool run --from gflow-cli playwright install chromium`
   - `gflow auth list` – `acc1`, `acc2`, `acc3` yo'q bo'lsa, foydalanuvchi bilan birga har biri uchun
     `gflow auth login --browser chrome --profile accN` (har biri boshqa Google akkaunt, Chrome oynasida foydalanuvchi o'zi kiradi).
   - Tekshirish: `cd <factory> && python3 factory.py status` va 1 ta sinov: `printf 'a red apple on a wooden table\n' > /tmp/p.txt && python3 factory.py run /tmp/p.txt`.
2. Reel repo'sini klonla (push huquqi bilan – git yoki `gh auth login` orqali):
   `mkdir -p ~/siroat-flow && git clone https://github.com/yil-2002/animation-video.git ~/siroat-flow/animation-video`
3. `flow-jobs` branch'i GitHub'da paydo bo'lganini tekshir (`git ls-remote origin flow-jobs`). Yo'q bo'lsa,
   foydalanuvchidan GitHub Actions'da `Reel autopilot` → smoke = `prepare` ni ishga tushirishni so'ra.
4. Ishchini bir marta qo'lda sinab ko'r (Ctrl+C bilan to'xtat): `python3 ~/siroat-flow/animation-video/mac/flow_worker.py`
   – `flow-jobs` klonlanishi, heartbeat push bo'lishi va bitta buyurtma chizilishini kuzat.
   Ishchi push uchun `git` ishlatadi: `~/siroat-flow/flow-jobs` ichida `git push` parol so'ramasligiga ishonch hosil qil.
5. launchd agent (Mac yoqilganda o'zi ishga tushadi, yiqilsa qayta turadi, ishlayotganda Mac'ni uxlatmaydi):
   ```bash
   P=$(which python3); sed -e "s#__PYTHON__#$P#g" -e "s#__HOME__#$HOME#g" \
     ~/siroat-flow/animation-video/mac/com.siroat.flowworker.plist > ~/Library/LaunchAgents/com.siroat.flowworker.plist
   launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/com.siroat.flowworker.plist
   launchctl print gui/$(id -u)/com.siroat.flowworker | head -20
   tail -f ~/siroat-flow/worker.log
   ```
6. (Ixtiyoriy, foydalanuvchi rozi bo'lsa) Mac'ni har kuni o'zi uyg'otish – quvvatga ulangan, qopqoq ochiq bo'lsa:
   `sudo pmset repeat wakeorpoweron MTWRFSU 05:30:00` (bekor qilish: `sudo pmset repeat cancel`).

## Xavfsizlik
- `profile_*` papkalari, cookie, token – hech qachon repo'ga yoki logga tushmaydi. Ishchi faqat rasm va done.json yuklaydi.
- `flow-jobs` branch'i OCHIQ repoda: u yerda faqat sahna ko'rsatmalari va tayyor rasmlar bo'ladi.

## Ish tartibi (2026-11-19 dan)
- Mac FAQAT buyurtma bo'lganda chizadi: GitHub → Actions → Reel autopilot → Run workflow → `flow` = reel soni (masalan 3)
  (yoki Cloudflare: `https://lingering-frog-07c7.isqov007.workers.dev/?flow=3`). Buyurtma `mac/GO.json` bo'lib keladi.
- Avval Flow **Agent** (mac/flow_agent.py): bitta reelning barcha sahnalari bir necha chat xabarida, ~1 daqiqa.
  Har akkaunt alohida reelni oladi – bir vaqtda bir nechta reel. Agent chizolmagan sahnalarni factory to'ldiradi
  (har akkauntda ketma-ket, barcha akkauntlar parallel). `FLOW_ENGINE=factory` – Agent'siz.
- Navbat tugasa yoki limit tugasa buyurtma o'chadi, Mac kutish rejimiga qaytadi. Claude ishtirok etmaydi – oddiy skript.

- Model tartibi: **Nano Banana Pro** → limit tugasa **Nano Banana 2** → keyin **2 Lite**. Har akkaunt uchun alohida,
  yangi kunda yana Pro'dan boshlanadi. Agent ham, oddiy usul ham shunday (`FLOW_AGENT_MODEL=pro|2|lite`).

## Yangilash / to'xtatish
- Yangilash: ishchi har 15 daqiqada repo'ni o'zi tortadi va o'zgargan bo'lsa qayta ishga tushadi (launchd KeepAlive).
  Qo'lda: `cd ~/siroat-flow/animation-video && git pull` → `launchctl kickstart -k gui/$(id -u)/com.siroat.flowworker`
- To'xtatish: `launchctl bootout gui/$(id -u)/com.siroat.flowworker`

## Ogohlantirishlar (ixtiyoriy)
Hech narsa sozlash shart emas: Mac'da bot token bo'lmasa, ogohlantirish `flow-jobs` branchidagi `mac/alerts/` ga
yoziladi va Reel workflow uni repo'dagi mavjud `BOT_TOKEN` / `TELEGRAM_CHAT_ID` secret'lari bilan Telegram'ga yuboradi.
Darhol kelishini xohlasangiz: repo `.env`, `~/siroat-flow/.env` yoki muhitga `TELEGRAM_BOT_TOKEN` (yoki `BOT_TOKEN`) va `TELEGRAM_CHAT_ID`.
Push 3 marta o'tmasa, Flow Agent timeout bo'lsa yoki worker xato bersa, Telegram'ga xabar keladi (har tur uchun soatiga 1 marta).
Timeout'lar: `FLOW_AGENT_TIMEOUT` (standart 900 s), `FLOW_PICTURE_TIMEOUT` (600 s). Tarmoq yo'q bo'lsa natijalar lokal commit bo'lib turadi va keyin o'zi push qilinadi.
