---
name: video-preview
description: Preview and QA a reel without watching it - contact sheet, scene-cut frames, motion GIF and a JSON report (duration, fps, cuts, seconds per scene, loudness). Use after every render, when comparing to the bashar.uz references, or when the user sends an mp4.
---

# video-preview

Run on any mp4 (our render, a reference reel, a GitHub Actions artifact):

```bash
python pipeline/preview.py path/to/video.mp4 --every 3 --out previews/
```

Then **Read** the images (they are what you actually look at):
- `previews/<name>_sheet.jpg` - one frame every N s with a timestamp. Check: caption box position and wrapping, keyword colour, brand line, faces drawn by mistake, text/letters inside illustrations, style drift between beats.
- `previews/<name>_cuts.jpg` - one frame per scene change. Check: does every phrase get its own picture, are consecutive scenes visually different (shot size, angle).
- `previews/<name>.gif` - first 6 s at 8 fps. Check: camera move is slow and smooth, dust/leaves visible, no flicker on cuts.
- `previews/<name>_report.json`.

## Targets (measured on the 5 bashar.uz references)

| Metric | Target |
|---|---|
| `avg_scene_s` | 2.5-3.5 |
| `loudness_lufs` | about -14 (below -30 means the audio is missing) |
| size / fps | 1080x1920 / 30 (references are 720x1280 / 24) |
| duration | 60-90 s |

## For a comparison

Run it on a reference and on our render with the same `--every`, then read both sheets one after the other and list the differences: palette, line weight, faces, caption, scene rhythm.

## Fixing what you find

- Style drift or faces → `pipeline/style.md`, the `use_style_anchor` setting in `pipeline/config.json`
- Scenes too long or too short → `make_beats()` in `pipeline/run.py`
- Caption look → `video/src/Captions.tsx`; camera, dust, grain → `video/src/scenes.tsx`
- Re-render the stills only, without rebuilding the video: `cd video && npx remotion render Reel out/f --props=out/<id>.json --frames=0,90,180 --image-format=jpeg`
