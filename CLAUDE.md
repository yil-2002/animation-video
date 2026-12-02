# siroat-flow / animation-video — Claude qo'llanmasi

Abdulloh domla ma'ruzalaridan avtomatik bashar.uz uslubidagi Reels (`HybridBasharReel`, STYLE_V 9) yasaydigan pipeline.
Repo **PUBLIC** (`yil-2002/animation-video`), branch `main`. Javoblar o'zbek tilida, qisqa.

## Sessiya boshida (xotira)
1. Avval **faqat** `memory/STATE.md` ni o'qi — hozirgi holat, oxirgi commit, keyingi 3 vazifa.
2. `memory/DECISIONS.md` ni faqat qaror/arxitektura/regressiya masalasida och (eski xatoni takrorlamaslik uchun).
3. `memory/STYLE_DNA.md` ni faqat vizual/prompt/Remotion ko'rinishi ustida ishlaganda och.
4. `memory/RUNS/` — faqat aniq run tafsiloti kerak bo'lsa. Xarita: `memory/INDEX.md`.
5. Uzun handoff kerak emas: `STATE.md` yetarli. Ziddiyat bo'lsa — kod va `git log` haqiqat, `STATE.md` ni tuzat.

## Sessiya davomida / oxirida
- Har katta o'zgarish yoki commit'dan keyin `memory/STATE.md` ni qisqa yangila (oxirgi commit, holat, keyingi 3 vazifa, `updated:` sanasi).
- Yangi texnik qaror yoki dars bo'lsa — `memory/DECISIONS.md` ga sana bilan qo'sh (eskisini o'chirma, "bekor qilindi" deb belgila).
- Muhim test/CI run → `memory/RUNS/YYYY-MM-DD-<tur>-<id>.md` (≤15 qator) + `INDEX.md` ga havola.
- `/handoff` buyrug'i shularni avtomatik qiladi (`.claude/commands/handoff.md`).
- Qaydlar Obsidian bilan mos: `[[wiki-link]]`, frontmatter `tags`/`updated`. Qisqa yoz, kodni takrorlama.

## QAT'IY XAVFSIZLIK
- `memory/` (va har qanday commit qilinadigan fayl) ga **hech qachon** API kalit, token, cookie, parol, `VAULT_KEY` qiymati yozilmaydi. Faqat kalit nomi yoki `<set>` / `<missing>`.
- Repo public: `vault.enc` ichidagi matnlar (`pipeline/style.md`, `rules.md`, `config.json`, `sources_policy.json`, `state/`, brand/music) `memory/` ga ko'chirilmaydi.
- `.env`, `.env.*` ni o'qib chiqarma, subagentga berma. Sirni ko'chirish faqat jim pipe bilan.
- Vault yo'llarini hech qachon `git add -f` qilma. Yangi maxfiy fayl → `scripts/vault.sh` PATHS + `.gitignore` birga.
- `vault.enc` ga faqat `scripts/vault.sh lock` orqali tegiladi.

## Tuzilma
| Yo'l | Nima |
|---|---|
| `pipeline/run.py` | Butun konveyer (tanlash, reja, ovoz, props) |
| `pipeline/style_dna.py` | Vizual DNK, ACTS, SHOT_DNA, VEO_STYLE_LOCK, `STYLE_V` |
| `pipeline/veo.py` | Veo 3.1 Lite klip (hook / act-2 / oxirgi), `veo-cache` |
| `pipeline/keypool.py` | Gemini kalit rotatsiyasi + model fallback |
| `video/src/hybrid/` | `HybridBasharReel.tsx`, `film.tsx`, `Subtitles.tsx`, `Brand.tsx`, `motion.ts` |
| `mac/` | Mac ishchilari: `flow_agent.py`, `flow_worker.py`, `veo_worker.py` (gflow-cli) |
| `hybrid_25d/` | Demo / manba tayyorlash skriptlari |
| `.github/workflows/reel.yml` | Reel autopilot (`smoke=keys|veo|telegram`) |
| `scripts/vault.sh`, `scripts/check_keys.py` | Vault, kalit diagnostikasi |
| `memory/` | Loyiha xotirasi (Obsidian vault) |

## Buyruqlar
```bash
scripts/vault.sh unlock            # lokal pipeline'dan oldin (kalit .env da)
scripts/vault.sh check             # commit oldidan
python -m pytest -q                # Python testlar
cd video && npm test && npx tsc --noEmit
gh workflow run reel.yml           # production run (inputs: reel.yml ga qara)
```

## Commit qoidalari
- Commit oldidan: `pytest`, `npm test`, `tsc`, `vault.sh check` toza bo'lsin.
- Foydalanuvchi so'ragan / tasdiqlagan narsani commit qil; begona untracked fayllarni qo'shma.
- Commit'dan keyin `memory/STATE.md` ni yangila (shu commit ichida yoki darhol keyingi).
