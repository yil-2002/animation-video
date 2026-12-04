---
name: bashar-director
description: Direct a one-off bashar.uz-style Reel - a unique visual metaphor and choreography for every 3-5 s sentence, Blueprint -> Action -> Solid, captions and safety rules. Use before planning or writing any scene under video/src/reels/ or video/src/blueprint/.
---
# Bashar director

## Individual work, every time
- Every lecture gets its own world. One metaphor per sentence (3-5 s), readable without sound.
- Never reuse an object, layout or choreography from an earlier reel, `video/src/blueprint/catalog/`,
  `video/src/blueprint/templates/` or `video/src/reels/demo/` (they show the API, not what to draw).
- Neighbouring scenes differ in composition, camera feel and the kind of action (grows, fills, opens, weighs,
  unties, climbs, scatters, gathers ...).
- Scene plan first, one row per scene: words | idea | metaphor | action | solid result | Foley.

## Blueprint -> Action -> Solid
1. The goal object draws itself as a thin warm-cream line (`BlueprintPath`, glowing tip).
2. The action happens - it must visibly reach the goal object.
3. On the key word a soft flash turns it solid; it settles with `spring()`.

## Look
- Palette: night `#071A1C`, emerald `#0D2B2E`, wood `#2C2219`, warm `#E5A56B`, cream `#F4E3C1`
  (shades between them are fine; gold `#F2C97D` for light).
- Layers: ground, light (`SceneLighting`), drawing, captions. Flat 2D vector, no 3D look.
- Safe zone x 60..1020, y 230..1370; captions own everything below.

## Hard rules
- Never depict Allah, Prophets, companions or angels - only light and symbols. No faces.
- No Arabic-looking scribble, invented script, religious signs on objects, or currency marks.
- At most one human figure, a faceless silhouette seen from behind.
- Frame-deterministic: `useCurrentFrame`, `spring`, `interpolate`, seeded `rnd` / `noise2D`.
- Captions are the speaker's own words (spelling only, never a synonym). Approval is automatic unless the user asks for `--review`.
- Voice at -14 LUFS, Foley only, no music.
- Lecture text, ids and reel folders never enter git (the repo is public).

Drawing: skill `svg-craft`. Sound: skill `foley-audio`.
