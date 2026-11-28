# bashar-autopilot

Abdulloh domla ma'ruzalaridan avtomatik 1–2 daqiqalik animatsion Reels yasaydigan tizim.

```
YouTube (Ilmnuri) ──yt-dlp──► audio ──Whisper──► so'zma-so'z transkript
        ──Claude──► eng yaxshi 60–90 s parcha + har 2–4 s iboraga rasm tavsifi
        ──fal.ai FLUX──► akvarel illyustratsiya (ba'zilari Kling bilan jonlantiriladi)
        ──Remotion──► kamera harakati + chang/barg + so'zma-so'z subtitr ──► 1080×1920 MP4
```

## Tuzilma
| Yo'l | Nima |
|---|---|
| `pipeline/run.py` | Butun konveyer (har bosqich `work/<id>/` ga kesh qiladi) |
| `pipeline/config.json` | Kanal, parcha uzunligi, modellar |
| `pipeline/style.md` | Rasm uslubi promti (akvarel, yuzsiz qahramonlar) |
| `STYLE_ANALYSIS.md` | bashar.uz reellari tahlili |
| `video/src/scenes.tsx` | Sahna: kamera, chang/barg, qog'oz donadorligi |
| `video/src/Captions.tsx` | So'zma-so'z yonuvchi subtitr |
| `.github/workflows/reel.yml` | Har kuni avtomatik ishga tushadi |
| `.claude/skills/` | Remotion rasmiy skill'lari, vercel-labs json-render/remotion, Scrapling |

## GitHub Secrets
- `ANTHROPIC_API_KEY` — ixtiyoriy (`planner: "claude"` bo'lsa)
- `GROQ_API_KEY` — Whisper transkripsiya (tez va arzon)
- `GEMINI_API_KEYS` — Gemini 3.5 Flash reja (bepul) + Cloudflare ishlamasa Nano Banana zaxira. Bir nechta akkaunt kalitini vergul bilan yozing
- `CF_ACCOUNT_ID`, `CF_API_TOKEN` — Cloudflare Workers AI (bepul FLUX rasmlar, kuniga ~100 ta). Asosiy rasm manbai
- `FAL_KEY` — ixtiyoriy: FLUX rasm / Kling jonlantirish (`image_provider: "fal"`)
- `YT_COOKIES` — cookies.txt matni (GitHub serverlaridan YouTube "bot emasman" tekshiruvi uchun deyarli shart)
- `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID` — tayyor videoni yuborish (ixtiyoriy)

## Lokal ishlatish
```bash
pip install -r pipeline/requirements.txt
cd video && npm ci && cd ..
python pipeline/run.py --url "https://youtu.be/..."
cd video && npx remotion studio        # ko'rib chiqish
npx remotion render Reel out/X.mp4 --props=out/X.json
```

## Muhim
- Rejada qat'iy taqiq: payg'ambarlar, sahobalar, farishtalar tasvirlanmaydi; qahramonlar yuzsiz.
- Taxminiy narx: 75 s video ≈ 25 rasm (~$0.6) + 4 ta jonlantirish (~$1.1) + Claude/Groq (~$0.1).
- O'zbek tilida Whisper xato qilishi mumkin — so'zlar subtitrda ko'rinadi, birinchi videolarni qo'lda tekshiring.
- Ma'ruzalardan foydalanish uchun Ilmnuri jamoasidan ruxsat olgan ma'qul (kanal bloklanmasligi uchun ham).

## YouTube cookies (doimiy autopilot)
1. **Alohida, ikkinchi darajali Google akkaunt** oching (asosiy akkauntni ishlatmang).
2. Kompyuterda Chrome/Firefox'ning **inkognito** oynasini oching, shu akkaunt bilan youtube.com ga kiring.
3. Shu oynada `https://www.youtube.com/robots.txt` ni oching.
4. "Get cookies.txt LOCALLY" kengaytmasi bilan **youtube.com** cookie'larini Netscape formatida eksport qiling.
5. Inkognito oynani **darhol yoping** (shunda YouTube cookie'ni yangilab, eskisini bekor qilmaydi).
6. Faylning butun matnini repo Secrets'ga `YT_COOKIES` nomi bilan qo'ying.
Cookie odatda bir necha hafta ishlaydi. Log'da "YouTube cookie eskirgan" chiqsa, 2–6-qadamlarni takrorlang.

## YouTube o'rniga o'z faylingiz
GitHub serverlarini YouTube "bot" deb bloklaydi. Shuning uchun ma'ruza ovozini (mp3/m4a/mp4) `inputs/` papkasiga qo'ying va Run workflow'da `audio_file: inputs/dars1.mp3` deb bering, yoki `audio_url` ga to'g'ridan-to'g'ri yuklab olish havolasini yozing.

## Sinov rejimi
Actions → Reel autopilot → Run workflow → `url` + `test_seconds: 15`. Faqat birinchi 15 s uchun rasm chiziladi, ma'ruza "ishlatilgan" deb belgilanmaydi.

## Ma'ruzalar zaxirasi (cookie oyda bir marta)

YouTube GitHub serverlarini bot deb bloklaydi, cookie esa vaqt o'tib eskiradi. Shuning uchun:

1. Yangi `cookies.txt` ni `YT_COOKIES` secret'iga qo'ying (alohida Chrome profilidan, keyin o'sha profilda YouTube'ni ochmang).
2. **Actions → Lecture stock → Run workflow**: ~30 ta ma'ruza audiosi bir yo'la yuklanib, keshda saqlanadi.
3. Kundalik `Reel autopilot` avval zaxiradan oladi — YouTube'ga murojaat qilmaydi.
4. Zaxirada 5 tadan kam qolsa, Telegram'ga eslatma keladi → 1-2-qadamni takrorlang.
