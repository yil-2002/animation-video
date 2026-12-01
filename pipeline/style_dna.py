"""One source of truth for the reel look, shared by pipeline/run.py and mac/flow_agent.py (2026-12-01).
STYLE_DNA opens every picture prompt; CHARACTER_DNA describes the fixed main character whose photo is
assets/character_anchor.png (passed as the reference image wherever the generator takes one)."""
from pathlib import Path

STYLE_DNA = ("STYLE DNA (identical for every frame of this reel): Cinematic Moody Realism - 4K anamorphic film still, "
             "35mm cinema lens, shallow depth of field, ultra-crisp contemporary realism, moody chiaroscuro lighting, "
             "deep charcoal shadows (#121619), slate night tones (#1E293B), warm golden amber rim light (#D49A42), "
             "subtle 35mm film grain, vertical 9:16 composition. NO watercolor, NO painting, NO illustration, "
             "NO cartoon, NO anime, NO 3D CGI render, NO flat vector art, NO historical/vintage costume, NO heavy "
             "traditional overcoat, NO split-screen collage, NO garbled text or watermarks.")

CHARACTER_DNA = ("MAIN CHARACTER (always exactly the same man, as in the character anchor photo): a contemporary, "
                 "thoughtful 30-year-old Central Asian / Uzbek man with calm, grounded expression, clean modern short "
                 "dark hair, neatly trimmed short beard, wearing a modern minimalist matte dark charcoal structured "
                 "overshirt jacket over a clean matte black crewneck t-shirt and a sleek black minimalist watch.")

CHARACTER_ANCHOR = Path(__file__).resolve().parent.parent / "assets" / "character_anchor.png"
STYLE_V = 4  # 2026-12-01: Cinematic Moody Realism + fixed main character (older plans / Flow jobs are re-made)
