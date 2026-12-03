---
description: Individual Blueprint Motion Studio - one lecture clip to a unique 1080x1920 reel
argument-hint: <audio file | lecture id> [slug]
---
Make a one-off reel from: $ARGUMENTS

Rules: answer in Uzbek, short. 0 Flow credits, no push, `reel.yml` stays off. Reel folders and lecture text never
enter git, memory or commit messages. Slug: neutral (`reel-YYYYMMDD-n`), never the lecture id or its words.
`PY="uv run --no-project --with-requirements pipeline/requirements.txt --with faster-whisper --with av<16 python pipeline/studio.py"`
(zsh: run it as `${=PY}`). `GROQ_API_KEY` in the environment = Groq Whisper, otherwise local faster-whisper
(`--model large-v3`; the first run downloads about 3 GB; `--start/--end` limit a long lecture).

## 1. Words and cut
1. `$PY transcribe <source> --slug <slug>` - numbered tokens.
2. Choose one self-contained passage (30-60 s, starts and ends on a full sentence).
3. Proofread its tokens: Uzbek Latin with oʻ gʻ ʼ, punctuation, recited Arabic in Arabic script. Spelling only -
   never another word; where unsure keep the token and list it as a question. Write `{index: text}` to
   `work/studio/<slug>/fixes.json` (`"-"` joins a token to the one before).
4. `$PY cut <slug> --from W --to W --fixes work/studio/<slug>/fixes.json --key i,j`

## 2. MANDATORY STOP
Show the full subtitle text and the doubtful tokens (about a 10-second read), ask "Matn to'g'rimi?" and **end the
turn**. No scene work before the user answers. Corrections: `$PY text <slug> --fixes <file>` (numbers of the shown
list), show again. Only after a clear yes: `$PY approve <slug>`. Never approve on your own.

## 3. Scenes
1. Load the skill `bashar-director`. Plan from zero: scenes of 3-5 s on sentence edges; per scene words, idea,
   metaphor, action, solid result, Foley.
2. Set `scenes: [{"startWord": n}, ...]` in `video/src/reels/<slug>/reel.json` (first is 0).
3. Run one `scene-coder` agent per scene in parallel (this command is the user's request for subagents). Give each
   the slug, number, word range, its row of the plan and the neighbours' compositions. No lecture text beyond its words.
4. Write `video/src/reels/<slug>/index.tsx` like `video/src/reels/demo/index.tsx`.

## 4. QA
`cd video && npx tsc --noEmit && node scripts/check_svg_bounds.mjs src/reels/<slug> && node scripts/qa_grid.mjs <slug>`,
then the `visual-qa` agent on `video/out/qa/<slug>/qa_grid.png`. Fix, render the grid again; at most 2 rounds, then
report what is left.

## 5. Final
`$PY render <slug>` (1080x1920, 30 fps, CRF 18; refuses an unapproved text). The finished MP4 is then sent to
Telegram by `pipeline/tg_send.py` (`TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID` from the environment or `.env`; never read
the values yourself). `--no-send` skips it, e.g. when the user wants to look first. A missing key or failed upload only
warns: say so in the report. Never resend on your own. Give the absolute path of `video/out/<slug>.mp4`, the duration
and anything still doubtful.
