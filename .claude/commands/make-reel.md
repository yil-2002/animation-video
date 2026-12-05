---
description: Individual Blueprint Motion Studio - one lecture clip to a unique 1080x1920 reel
argument-hint: <audio file | lecture id> [slug]
---
Make a one-off reel from: $ARGUMENTS

Fully automatic: never stop to ask for approval, run every step to the Telegram delivery - as long as the audio
check (`verify`) approves the text. Only if the arguments contain `--review`, skip `verify`, show the text and end the
turn until the user confirms (then `approve`).
Rules: answer in Uzbek, short. 0 Flow credits, no push, `reel.yml` stays off. Reel folders and lecture text never
enter git, memory or commit messages. Slug: neutral (`reel-YYYYMMDD-n`), never the lecture id or its words.
`PY="uv run --no-project --with-requirements pipeline/requirements.txt --with faster-whisper --with av<16 python pipeline/studio.py"`
(zsh: run it as `${=PY}`). `GROQ_API_KEY` in the environment = Groq Whisper, otherwise local faster-whisper
(`--model large-v3`; the first run downloads about 3 GB; `--start/--end` limit a long lecture).

## 1. Words and cut
1. `$PY transcribe <source> --slug <slug>` - numbered tokens.
2. Choose one self-contained passage (30-45 s, full sentences) not used before. Its FIRST sentence is the strongest
   question, claim or fact (0-second hook): `--from` is that sentence's first word, never a greeting, a lead-in or a
   filler. `cut` trims the silence before it.
3. Proofread its tokens: Uzbek Latin with oʻ gʻ ʼ, punctuation, recited Arabic in Arabic script. Spelling only -
   never another word; where unsure keep the token. Write `{index: text}` to `work/studio/<slug>/fixes.json`
   (`"-"` joins a token to the one before).
4. `$PY cut <slug> --from W --to W --fixes work/studio/<slug>/fixes.json --key i,j --review` (never approved here).
5. `$PY verify <slug>` - Gemini hears the cut voice, fixes the spelling and approves the text when its confidence is
   90 or more, it has no doubts and no change was refused as a rewrite (report: `work/studio/<slug>/verify.json`).

## 2. Text safety
Nobody reads a verified text before it is rendered. `verify` exits 2 (NOT approved) on low confidence, doubts, a
refused change, or fails without a Gemini key: then never `approve` yourself - show the text with the doubtful and
refused tokens, ask "Matn to'g'rimi?" and end the turn. If the wording of a recited ayah or hadith, or of a ruling,
is uncertain, do not guess - pick another passage. Never add a source or attribution the speaker did not say, also not
in the cover title or caption. Scene start words are set after `verify` (it can join tokens). List the confidence,
the fixes and every doubtful token in the final report.

## 3. Scenes
1. Load the skill `bashar-director`. Plan from zero: movement on the very first frame (hook), a new micro-story or metaphor every
   2.5-3.5 s on sentence edges, nothing at rest longer than 3.5 s.
   Frame 0: faceless figure(s) in a clear, intriguing situation. 2-3 neighbouring scenes share one world (same place
   and characters); give each scene-coder that shared design; per scene words, idea, metaphor, action, solid result, Foley.
2. Set `scenes: [{"startWord": n}, ...]` in `video/src/reels/<slug>/reel.json` (first is 0).
3. Run one `scene-coder` agent per scene in parallel (this command is the user's request for subagents). Give each
   the slug, number, word range, its row of the plan and the neighbours' compositions. No lecture text beyond its words.
4. Write `video/src/reels/<slug>/index.tsx` like `video/src/reels/demo/index.tsx`.

## 4. QA
`cd video && npx tsc --noEmit && node scripts/check_svg_bounds.mjs src/reels/<slug> && node scripts/qa_grid.mjs <slug>`,
then the `visual-qa` agent on `video/out/qa/<slug>/qa_grid.png`. Fix and render the grid again until it answers OK
(at most 3 rounds; if defects remain, deliver and name them in the report).

## 5. Post
1. `video/src/reels/<slug>/post.json`: `{"title": "...", "caption": "..."}`. Title 2-4 words. Caption in Uzbek, short:
   1 strong hook line, 2-3 lines of takeaway, 1 question that invites saving or sharing, 4-5 precise hashtags.
2. `video/src/reels/<slug>/Cover.tsx`: default-exported static component, the reel's strongest symbol as full-frame
   art (no `useCurrentFrame` animation needed, no text); symbol inside x 100..980, y 760..1360 so the title above it
   and the profile-grid square (y 420..1500) stay clean. Check the still before delivering.

## 6. Render and deliver
`$PY render <slug>`: video (1080x1920, 30 fps, CRF 18), `video/out/<slug>/cover.png`, `caption.txt`, then all three
to Telegram through `pipeline/tg_send.py` (`TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID` from the environment or `.env`;
never read the values yourself). `--no-send` skips sending. A missing key or failed upload only warns: say so in the
report. Never resend a delivered package on your own. Check duration, loudness (~-14 LUFS) and give the absolute
paths, the Telegram result and the doubtful tokens.
