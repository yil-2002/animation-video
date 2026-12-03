---
name: foley-audio
description: Bind Foley sounds (draw, write, impact, chime, whoosh, ambient) to the exact frame of the picture event under a -14 LUFS voice. Use when adding or fixing sound in a studio reel or the blueprint engine.
---
# Foley

A scene file exports `foley: (props) => FoleyEvent[]`; `frame` is local to the scene.

| name | when | frame to use |
|---|---|---|
| `draw` | a line starts being drawn | the first frame of `draw` |
| `write` | a pen or something scratching | start of the stroke |
| `impact` | something lands or locks | the contact frame, not the start of the fall |
| `chime` | the drawing turns solid | the first frame of `solid` (usually `at(keyWord)`) |
| `whoosh` | scene change | added by `Reel` itself |
| `ambient` | room bed | added by `FoleyTrack` itself |

- Compute the frame with the same expression the picture uses (one shared constant), so they cannot drift.
  One frame is 33 ms at 30 fps.
- `frames` cuts a long sound; `volume` 0..1 only lowers it.
- Balance: voice -14 LUFS, effects about -21..-22 dB under it (`blueprint/mix.ts`, follows `voiceLufs`).
  At most about 3 events per second; silence is allowed. No music.
