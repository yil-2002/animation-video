"""One source of truth for the reel look, shared by pipeline/run.py, mac/flow_agent.py and hybrid_25d/.
2026-12-02 v8: Hybrid Bashar 2.5D - refined 2D editorial flat-vector / soft gouache book illustration (bashar.uz).
The AI generator draws ONLY the empty place (no person): the one faceless hero is composited by Remotion from the
ready cut-outs in video/public/bashar/character/*_fg.png, so he looks the same in every reel. Each scene is one of
six animated templates (video/src/hybrid/templates.tsx).
v7 dark graphic novel / v6 painterly / v5 photoreal POV are retired (older plans are re-made)."""

STYLE_DNA = (
    "STYLE: refined 2D editorial flat-vector and soft gouache book illustration, the look of a poetic animated "
    "short film: clean artistic silhouettes, textured matte surfaces, atmospheric light gradients, long soft "
    "directional shadows, subtle paper grain. Vertical 9:16 full-bleed composition."
)

PALETTE_DNA = (
    "PALETTE (locked): deep night emerald-teal background (#0D2B2A to #163834), luminous warm golden-amber horizon "
    "and rim light (#D49A42 / #F2C97D), muted warm cedar wood and deep earth tones (#5C3D28 / #2A1F1A). No other "
    "dominant hues."
)

CHARACTER_DNA = (
    "THE HERO (identical in every picture): a minimalist faceless young Uzbek / Central Asian man - strictly no "
    "eyes, no nose, no mouth, a clean smooth face silhouette (a subtle neat beard outline only when seen in side "
    "profile) - wearing a clean matte off-white modest long-sleeve tunic shirt, dark charcoal trousers and a "
    "traditional dark minimalist skullcap (doppi); slim, calm posture."
)

NEGATIVE = (
    "STRICTLY NO photorealism, NO 3D CGI render, NO cheap geometric clip-art or PowerPoint look, NO human facial "
    "features or eyes, NO text, letters, watermarks or UI elements, NO neon colors, NO cluttered visual noise in "
    "the lower-middle subtitle zone (keep the lower-middle third calm and simple)."
)

# every production background: an empty stage, the hero is added later as his own layer
EMPTY_SCENE = ("EMPTY SCENE: no person, no character, no figure, no silhouette, no crowd, no animals in the "
               "foreground - only the place itself, with calm open floor or ground in the lower third where a "
               "figure will be placed later. TOP SAFE ZONE: the top 16% of the picture is plain calm dark sky or "
               "ceiling - no sun, moon, lamp, dome top or bright object there (a logo sits on it); keep the sun, "
               "moon and domes in the middle of the picture.")

CUTOUT_BACKDROP = "#7FD4E6"  # flat light cyan, far from every palette colour: rembg cuts without a halo

# the six animated scene templates (Remotion) and what their background picture must contain
TEMPLATES = {
    "parallax_contemplation": "a wide calm landscape or place with a distant horizon and soft depth layers",
    "pillars_drop": ("a quiet courtyard of old Central Asian architecture with a long empty stone terrace across the "
                     "middle of the picture and an open glowing horizon above it (no columns: they fall in later)"),
    "roots_growth": ("a cross-section of the earth: in the upper part a calm field at golden dusk, a straight level "
                     "ground line at about 45% of the height, below it rich dark soil strata, empty in the middle "
                     "(no plant, no seed, no roots in the centre)"),
    "room_time_lapse": ("a complete minimalist room interior with depth: a large wooden window in the back wall whose "
                        "panes are a PLAIN FLAT solid #00FF00 green (replaced by a live sky later), a plain wall "
                        "without a clock, an empty floor with a soft wool rug in the lower middle (no table, no "
                        "furniture in the middle)"),
    "journey_walk": "a long quiet road or path crossing the picture horizontally through a calm landscape at dusk",
    "dua_light": ("a calm night courtyard of a mosque with a tall arch, soft lanterns and an open sky above, an "
                  "empty stone floor in the lower third"),
}
POSES = {  # character_pose -> cut-out file (video/public/bashar/character/)
    "back_standing": "01_back_standing_fg.png",
    "side_walking": "02_side_walking_fg.png",
    "desk_writing": "03_desk_writing_fg.png",
    "field_contemplating": "04_field_contemplating_fg.png",
    "dua_hands": "05_dua_hands_fg.png",
}
DEFAULT_POSE = {"parallax_contemplation": "back_standing", "pillars_drop": "back_standing",
                "roots_growth": "none", "room_time_lapse": "desk_writing", "journey_walk": "side_walking",
                "dua_light": "dua_hands"}


def build_scene_prompt(metaphor: str, composition: str = "", lighting: str = "", include_character: bool = False,
                       template: str = "") -> str:
    """A 9:16 frame for one lecture metaphor. Production backgrounds never include the hero (EMPTY_SCENE)."""
    who = (f"{CHARACTER_DNA} He is part of the scene, small to medium in frame." if include_character
           else EMPTY_SCENE)
    parts = [STYLE_DNA, PALETTE_DNA, f"SCENE (visual metaphor): {metaphor.strip().rstrip('.')}."]
    if template in TEMPLATES:
        parts.append(f"SETTING (required for the animation): {TEMPLATES[template]}.")
    if composition:
        parts.append(f"COMPOSITION: {composition.strip().rstrip('.')}.")
    if lighting:
        parts.append(f"LIGHTING: {lighting.strip().rstrip('.')}.")
    parts += [who, NEGATIVE]
    return " ".join(parts)


def build_character_pose_prompt(pose_desc: str) -> str:
    """The hero alone, full body, on a perfectly flat single-colour backdrop for a clean cut-out."""
    return " ".join([
        STYLE_DNA, PALETTE_DNA, CHARACTER_DNA, f"POSE: {pose_desc.strip().rstrip('.')}.",
        f"BACKDROP: a perfectly flat, even, single solid colour {CUTOUT_BACKDROP} (light cyan) filling the whole "
        "picture edge to edge - no ground line, no floor, no cast shadow, no gradient, no vignette, no props "
        "unless the pose needs them; the whole figure fits inside the frame with a clear margin, nothing cropped. "
        "Rim light in warm golden-amber (#F2C97D) on the figure's edges, matte off-white tunic.",
        NEGATIVE,
    ])


# names the rest of the pipeline still imports (v7 had two compositions; v8 has only empty places)
SILHOUETTE_DNA = ""
SHOTS = {"empty_scene": 1.0}
SHOT_DNA = {"empty_scene": EMPTY_SCENE}
COVER_DNA = ("COVER FRAME: the most luminous, inviting scene of the reel, warm golden-amber light against deep "
             "emerald-teal shade.")

STYLE_V = 8  # v5 photoreal POV; v6 painterly; v7 dark graphic novel; v8 Hybrid Bashar 2.5D (older plans re-made)
