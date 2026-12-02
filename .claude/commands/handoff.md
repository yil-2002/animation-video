---
description: Sessiyani yopish — o'zgarishlar, qarorlar va keyingi qadamni memory/ ga yozish
---
Joriy sessiyani yangi Claude Code oynasiga topshirish uchun loyiha xotirasini yangila. Javob o'zbek tilida, qisqa.

1. Faktlarni yig' (taxmin qilma):
   - `git log --oneline -10`, `git status --short`, `git diff --stat` (commit qilinmaganlar).
   - Shu sessiyada nima qilingani, qaysi testlar/run'lar o'tdi yoki yiqildi (raqamlar bilan).
2. `memory/STATE.md` ni yangila (qayta yoz, uzaytirma — maks ~60 qator):
   - `updated:` sanasi, oxirgi commit hash + mazmuni, commit qilinmagan fayllar.
   - `HybridBasharReel`, Veo 3.1 Lite, kalitlar holati — faqat o'zgargan joylari.
   - "Keyingi 3 ta aniq vazifa" — har biri bitta aniq, tekshiriladigan qadam.
3. Yangi texnik qaror yoki dars bo'lsa `memory/DECISIONS.md` ga sana bilan qo'sh (eskisini o'chirma).
4. Muhim run bo'lgan bo'lsa `memory/RUNS/YYYY-MM-DD-<tur>-<id>.md` (≤15 qator) yarat va `memory/INDEX.md` ga `[[...]]` havola qo'sh.
5. XAVFSIZLIK: yozishdan oldin `memory/` ni sir uchun tekshir:
   `grep -rnE '(AIza[0-9A-Za-z_-]{20,}|gsk_[0-9A-Za-z]{20,}|sk-[0-9A-Za-z-]{20,}|ghp_[0-9A-Za-z]{20,}|[0-9]{8,}:[A-Za-z0-9_-]{30,}|cookie=|Bearer [A-Za-z0-9._-]{20,})' memory/`
   Topilsa — o'chir, hech qachon commit qilma. Faqat kalit nomi / `<set>`.
6. `memory/` o'zgarishlarini commit qil (`memory: handoff <qisqa mazmun>`) va `main` ga push qil. Boshqa fayllarni bu commit'ga qo'shma.
7. Yakuniy javob (≤6 qator): nima yozildi, oxirgi commit, keyingi 1-vazifa, "Yangi oynaga tayyor — u `memory/STATE.md` dan boshlaydi."
