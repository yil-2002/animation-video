---
name: svg-craft
description: Draw clean multi-layer 2D flat-vector art for Remotion scenes - viewBox and path rules, BlueprintPath, @remotion/shapes, paths and noise, safe-zone checks. Use when writing or fixing SVG art in video/src/reels/ or video/src/blueprint/.
---
# SVG craft

## Canvas
- `<svg width={W} height={H} viewBox="0 0 1080 1920">`, screen coordinates. Resting art inside x 60..1020,
  y 230..1370. The main object is large (at least a third of the width).
- Build in layers: shadow -> back shapes -> body -> details -> highlight. 3-5 tones per object.

## Paths
- One path = one subpath (a second `M` breaks the line drawing). Close filled shapes with `Z`.
- Static art as literal `d` strings, so `check_svg_bounds.mjs` sees it. Mark exceptions on the line above:
  `// bounds: bg` (background, light, moving through) or `// bounds: local` (inside a transformed `<g>`).
- Helpers in `blueprint/engine.ts`: `rect`, `ellipse`, `line`, `poly`, `ramp`, `pop`, `rnd`.

## Tools
- `BlueprintPath shapes draw solid` - line first, then fill; `tip` (default) is the glowing point;
  `morphTo` + `morph` turns one outline into another (give both outlines the same direction).
- `@remotion/paths`: `getLength`, `getPointAtLength`, `getTangentAtLength` (move along a line), `interpolatePath`.
- `@remotion/shapes`: `makeStar`, `makeCircle`, `makePolygon`, `makePie` return a `path` string.
- `@remotion/noise` `noise2D(seed, x, y)` for flame, wind, dust; `@remotion/motion-blur` only on fast moves.
- Optional: `potrace` (bitmap to path), `uv run --with vtracer` (colour tracing), `npx svgo`.
- Load `remotion-best-practices` for Remotion code. No CSS animations, timers or `Math.random`.

## Check
```bash
cd video && npx tsc --noEmit && node scripts/check_svg_bounds.mjs src/reels/<slug> && node scripts/qa_grid.mjs <slug>
```
