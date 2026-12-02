# Hybrid Bashar 2.5D (STYLE_V 8): the production look

The single source of the DNA is `pipeline/style_dna.py`: style, palette, hero, negatives, empty-scene rule and the six templates. `bashar_prompts.py` adds the hero and prop libraries on top of it.

## The production pipeline
1. **Plan.** The planner (Gemini, with Groq as fallback) cuts the 40–50 s clip into 5–6 metaphor scenes of 6–9 s. Each scene gets a `template`, a `character_pose`, a `bg_prompt` (an empty place), `sfx`, `highlight_words` and `peak`.
2. **Draw.** The Mac draws one EMPTY background per scene with Google Flow. Gemini or Kaggle draw instead when the Mac is not available. QA rejects any picture with a person, a photo look, a 3D look, clip-art, neon or text.
3. **Prepare.** `pipeline/hybrid_scene.py` (numpy and Pillow only, no torch or rembg on CI) finds the ground line (`roots_growth`) and the terrace line (`pillars_drop`). It also keys out the green window panes (`room_time_lapse`), so the live sky can show through them.
4. **Animate.** Remotion `HybridBasharReel` composites the scene from:
   - the background with a slow push-in;
   - the ready hero cut-out (`video/public/bashar/character/*_fg.png`), with an extra 1.02–1.05x parallax and a soft contact shadow;
   - the template animation, joined to the next scene by 0.6 s fades.

   Captions are compact white text with `#F2C97D` gold keywords and Amiri RTL Arabic. After an Arabic quote, or at the end of the peak scene, there is a 1.7 s breath with no captions. The bottom of the frame carries `@siroat_eshigi`, a -26 dBFS ambient bed and soft SFX.

## The six templates
| Template | What happens | Hero pose |
|---|---|---|
| `parallax_contemplation` | the hero stands before a wide calm place | `back_standing` / `field_contemplating` |
| `pillars_drop` | 3 columns fall onto the terrace (spring), golden light at each landing | `back_standing` |
| `roots_growth` | organic Bezier golden roots grow underground (`evolvePath`); the sapling breaks the ground | none |
| `room_time_lapse` | day, dusk, then a starry night behind the window; the floor light turns golden, then rose, then cool moonlight; a wall clock runs | `desk_writing` |
| `journey_walk` | the hero walks across with a step rhythm while the place slides the other way | `side_walking` |
| `dua_light` | soft golden light flows down onto his open hands | `dua_hands` |

## Tools in this folder (run on the Mac)
- **`layer_split.py`** uses rembg and LaMa. Its `--cutout` mode makes the transparent hero and prop PNGs, with alpha edge refinement and backdrop despill.
- **`flow_draw.py`** and **`flow_templates.py`** draw the hero library and the template sample backgrounds on Google Flow.
- **`make_sound_assets.py`** writes the ambient bed and SFX files to `video/public/bashar/sound/`.
