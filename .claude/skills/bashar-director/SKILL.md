---
name: bashar-director
description: Direct a one-off bashar.uz-style Reel - a unique visual metaphor and choreography for every 3-5 s sentence, Blueprint -> Action -> Solid, captions and safety rules. Use before planning or writing any scene under video/src/reels/ or video/src/blueprint/.
---
# Bashar director

## Individual work, every time
- Every lecture gets its own world. One metaphor every 2.5-3.5 s, readable without sound.
- 0-second hook: the first frame already moves and the strongest sentence is already being said.
- No picture rests longer than 3.5 s: a new action or metaphor every 2.5-3.5 s. (The shared camera also reframes,
  but it does not replace the action.)
- Brand frame (arch on top, `@siroat_eshigi` below, emerald-night grade) and captions are added by the renderer;
  never draw your own.
- Never reuse an object, layout or choreography from an earlier reel, `video/src/blueprint/catalog/`,
  `video/src/blueprint/templates/` or `video/src/reels/demo/` (they show the API, not what to draw).
- Different worlds differ in composition, camera feel and the kind of action (grows, fills, opens, weighs,
  unties, climbs, scatters, gathers ...).
- Scene plan first, one row per scene: words | idea | metaphor | action | solid result | Foley.

## Hook and story
- Frame 0 shows a concrete situation with intrigue: faceless figure(s) already doing something the first sentence
  is about. Never an empty room or a lone prop.
- Tell it in one world: 2-3 neighbouring scenes continue the same place and characters (the camera moves closer,
  something changes) before the story moves on.

## Blueprint -> Action -> Solid
1. The goal object draws itself as a thin warm-cream line (`BlueprintPath`, glowing tip).
2. The action happens - it must visibly reach the goal object.
3. On the key word a soft flash turns it solid; it settles with `spring()`.

## Motion between and inside scenes
- Hand over, don't swap: in a shared world the next scene starts from the previous outline (`handover` / `morph` in
  `video/src/lib/motionPaths.ts`, built on `@remotion/paths`); lines draw themselves (`drawStroke`, `BlueprintPath`).
  The scene plan names, per cut, which shape turns into which.
- Faceless figures stay alive: `breathe`, `headTurn`, `gesture` from `video/src/lib/characterMotion.ts` - small,
  eased, never all figures in the same rhythm.

## Look
- Palette: night `#071A1C`, emerald `#0D2B2E`, wood `#2C2219`, warm `#E5A56B`, cream `#F4E3C1`
  (shades between them are fine; gold `#F2C97D` for light).
- Layers: ground, light (`SceneLighting`), drawing, captions. Flat 2D vector, no 3D look.
- Safe zone x 60..1020, y 230..1370; captions own everything below.

## Hard rules
- Never depict Allah, Prophets, companions or angels - only light and symbols.
- Ordinary people are allowed, several if the situation needs them: stylised flat figures with NO face features
  (no eyes, nose or mouth), seen from the side, from behind or half turned.
- No Arabic-looking scribble, invented script, religious signs on objects, or currency marks.
- Frame-deterministic: `useCurrentFrame`, `spring`, `interpolate`, seeded `rnd` / `noise2D`.
- Captions are the speaker's own words (spelling only, never a synonym). Approval is automatic unless the user asks for `--review`.
- Voice at -14 LUFS, Foley only, no music.
- Lecture text, ids and reel folders never enter git (the repo is public).

Drawing: skill `svg-craft`. Sound: skill `foley-audio`.
