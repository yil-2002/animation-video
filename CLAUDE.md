# siroat-flow / animation-video — Claude qo'llanmasi

Abdulloh domla ma'ruzalaridan bashar.uz uslubidagi Reels: **Individual Blueprint Motion Studio** — har ma'ruzaga noldan
chizilgan sahnalar, Remotion, 0 Flow krediti. Repo **PUBLIC** (`yil-2002/animation-video`), branch `main`.
Javoblar o'zbek tilida, qisqa.

## Sessiya boshida (xotira)
1. Avval **faqat** `memory/STATE.md`.
2. `memory/DECISIONS.md` — faqat qaror/arxitektura/regressiya masalasida; `memory/RUNS/` — aniq run kerak bo'lsa.
3. Ziddiyat bo'lsa kod va `git log` haqiqat, `STATE.md` ni tuzat.

## Asosiy yo'l
`/make-reel <audio_yoki_id>` — kesish, noyob sahnalar (`scene-coder`), QA, muqova + izoh, render, Telegram. To'xtashsiz; qo'lda tasdiq faqat `--review`.
Dizayn qoidalari faqat kerak bo'lganda: skill `bashar-director`, `svg-craft`, `foley-audio`.

## Tuzilma
| Yo'l | Nima |
|---|---|
| `pipeline/studio.py` | `transcribe` / `cut` / `text` / `approve` / `render` (video + cover + izoh → Telegram) |
| `video/src/studio/` | studiya entry, `Reel`, sahna shartnomasi (`types.ts`) |
| `video/src/reels/<slug>/` | bitta reel sahnalari (git'da yo'q; `demo` — sun'iy namuna) |
| `video/src/blueprint/` | SDK: `BlueprintPath`, `SceneLighting`, `BasharSubtitles`, `FoleyTrack`; arxiv shablonlar |
| `video/scripts/` | `qa_grid.mjs`, `check_svg_bounds.mjs` |
| `.claude/` | skills, agents, `make-reel`, `handoff`, PostToolUse hook |
| `pipeline/run.py`, `.github/workflows/reel.yml` | avtomatik konveyer (shablonli `blueprint`; `reel.yml` o'chiq). `hybrid`/Veo/Flow — arxiv |
| `scripts/vault.sh`, `memory/` | vault, loyiha xotirasi |

## Buyruqlar
```bash
scripts/vault.sh unlock            # lokal pipeline'dan oldin
scripts/vault.sh check             # commit oldidan
python -m pytest -q
cd video && npm test && npx tsc --noEmit
```

## Sessiya davomida / oxirida
- Katta o'zgarish/commit'dan keyin `memory/STATE.md` ni qisqa yangila; yangi qaror → `DECISIONS.md` (eskisini o'chirma).
- Muhim run → `memory/RUNS/YYYY-MM-DD-<tur>-<id>.md` + `INDEX.md`. `/handoff` shularni qiladi.

## QAT'IY XAVFSIZLIK
- Commit qilinadigan hech bir faylga API kalit, token, cookie, parol, `VAULT_KEY` qiymati yozilmaydi (faqat nom, `<set>`/`<missing>`).
- **Ma'ruza matni va ID'si** repo, memory, commit xabariga kirmaydi; testlarda sun'iy matn.
- `vault.enc` ichidagi matnlar `memory/` ga ko'chirilmaydi.
- `.env*` ni o'qib chiqarma, subagentga berma; sir faqat jim pipe bilan.
- Vault yo'llarini `git add -f` qilma. Yangi maxfiy fayl → `scripts/vault.sh` PATHS + `.gitignore`.
- `vault.enc` faqat `scripts/vault.sh lock` orqali.

## Commit
- Oldin: `pytest`, `npm test`, `tsc`, `vault.sh check` toza.
- Faqat so'ralgan/tasdiqlangan narsa; begona untracked fayllar qo'shilmaydi. Push va `reel.yml` — faqat buyruq bilan.
