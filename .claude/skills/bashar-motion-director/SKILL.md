---
name: bashar-motion-director
description: Direct and build bashar.uz-style motion-graphics Reels with Motion Engine v2 (blueprint_2d) in Remotion - one visual metaphor per sentence, Blueprint -> Action -> Solid, 4 layers, Foley SFX and a mandatory 3-still visual QA loop. Use for any new scene, storyboard or change under video/src/blueprint/.
---

# Bashar Motion Director (`blueprint_2d`)

Code: `video/src/blueprint/` (separate entry `index.tsx`; production `HybridBasharReel` is untouched).
Load `remotion-best-practices` too when writing Remotion code.

## 0. Library first
A reel is data: `storyboards/<id>.storyboard.json` (words, scenes, anchors tied to words) rendered by `BlueprintReel`.
Reuse the 7 templates (`templates/meta.ts`: reveal-hide, weigh, pour, pile-block, shelf-collect, part-reveal,
calm-end) and the objects in `catalog/`. A new object needs its box in `catalog/boxes.ts`. Resting places must stay
inside `safezone.ts` (y 230..1370); `problems()` refuses the render otherwise.

Plan it with `python pipeline/storyboard.py words.json --out work/storyboard/<id>.storyboard.json` (`--print-prompt`,
`--answer plan.json`): the model only chooses templates, objects and word indices; code times everything.
`manifest.json` is the single source for templates, slots, objects, durations and the safe zone (x 60..1020,
y 230..1370) - change it there, never in Python or TypeScript copies.

## 1. Rhythm
- One scene per logical sentence, every 3-5 s. A 30 s video has 6-7 scenes.
- Each scene is one metaphor that can be read without sound. Never reuse the previous scene's composition.
- Write the storyboard first, one row per scene: sentence | goal object | foundation action | solid result | SFX.

## 2. Signature mechanic: Blueprint -> Action -> Solid
1. First half of the sentence: the goal object draws itself as a thin warm-cream line (`#F4E3C1`,
   `strokeWidth` 1.8, soft gold glow) with `evolvePath` (`BlueprintPath`, `draw` 0..1).
2. Middle: the foundation action happens (steps rise, a pencil writes, tools line up, a sieve shakes, light falls).
3. End of the sentence: a soft flash turns the drawing into a flat-vector colour object (`solid` 0..1) and it
   settles with `spring()` physics.

Of a 150-frame scene: draw 4-46, action 50-105, solid 100-125, settle until the cut.

## 3. Four layers
1. Background: deep emerald night or warm wood (`#071A1C`, `#0D2B2E`, `#2C2219`, `#E5A56B`).
2. Light (`SceneLighting`): lantern / lamp radial glow, window light cone, slow dust only inside a cone.
3. Blueprint + moving SVG objects.
4. `BasharSubtitles`: bottom dark gradient, white sans captions blur-to-sharp, key words `#E5A56B`, channel name
   below, minimal arch logo on top. Nothing important below y = 1370.

## Hard rules
- Frame-deterministic: only `useCurrentFrame`, `spring`, `interpolate`, seeded `rnd`. No CSS animations,
  `Math.random` or timers.
- Captions are the speaker's own words (spelling fixes only, no synonyms). Demo text must be called demo text.
- No faces. No Prophets, companions, angels or Allah depicted. No Arabic-looking scribble, signs or currency marks.
- At most one human figure: the same silhouette (`video/public/blueprint/traveler_*.png`), seen from behind.
- One path = one subpath (otherwise the line drawing breaks into pieces).
- Pinned versions: every `@remotion/*` package equals the `remotion` version.

## Sound (Foley only, no music)
`uv run --no-project --with numpy --with pillow python scripts/make_blueprint_assets.py` writes `assets/sfx/` and
`video/public/blueprint/sfx/`: `draw_line`, `soft_thud`, `materialize_chime`, `pencil_write`,
`whoosh_transition`, `ambient_bed`. Soft Foley only: low-passed, no raw hiss; a warm body at 600-1400 Hz for phone
speakers, peaks -20..-22 dBFS (bed -38) under a voice peaking near -4 dBFS. Each sound starts on the frame of the event it belongs to. With a voice track,
keep SFX under the speaker. Production keeps `ENABLE_BG_AUDIO = False`; SFX belong to this engine only.

## Mandatory visual QA loop
For every scene render 3 stills and look at them before the final MP4:

```bash
cd video
npx remotion still src/blueprint/index.tsx BlueprintReel /tmp/s_blueprint.png --props=<storyboard.json> --frame=<start + 20%>
npx remotion still src/blueprint/index.tsx BlueprintReel /tmp/s_action.png    --props=<storyboard.json> --frame=<start + 55%>
npx remotion still src/blueprint/index.tsx BlueprintReel /tmp/s_solid.png     --props=<storyboard.json> --frame=<start + 90%>
```

Check: coordinates and proportions, overlaps, whether the action visibly reaches the goal object (hand touches,
stairs reach), floating objects, caption zone free. Fix, re-render the stills, only then render the MP4:

```bash
npx remotion render src/blueprint/index.tsx BlueprintPoc out/blueprint_poc.mp4
```

Then check the file: duration, 1080x1920, 30 fps, an audio stream, and a few frames around each transition.

## Tools
`potrace` (bitmap -> SVG path, 1-colour), `vtracer` (colour, Python: `uv run --with vtracer`), `ffmpeg`, `sox`.
