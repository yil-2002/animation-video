"""One source of truth for the reel look, shared by pipeline/run.py, mac/flow_agent.py and hybrid_25d/.
2026-12-02 v8: Hybrid Bashar 2.5D - the first bashar.uz 2D look (replaced by v10 flat vector).
The AI generator draws ONLY the empty place (no person): the one faceless hero is composited by Remotion from the
ready cut-outs in video/public/bashar/character/*_fg.png, so he looks the same in every reel. Each scene is one of
six animated templates (video/src/hybrid/templates.tsx).
v7 dark graphic novel / v6 painterly / v5 photoreal POV are retired (older plans are re-made)."""

import re


STYLE_DNA = (
    "STYLE: clean flat geometric 2D vector illustration, modern After Effects motion-graphics aesthetic: smooth vector "
    "shapes, no ink outlines, no brushstrokes, no fabric folds, soft atmospheric gradients and a gentle golden soft "
    "glow. Vertical 9:16 full-bleed composition."
)

PALETTE_DNA = (
    "PALETTE (locked): deep night emerald-teal (#071A1C, #0D2B2E, #143B3E), muted earth and stone (#3D3628, #5A4A35), "
    "warm golden dawn light (#E6B469, #F4C97A, #FFF0C2). Only the colours of the act's mood, no other dominant hues."
)

CHARACTER_DNA = (
    "THE HERO (identical in every picture): a minimalist faceless young Uzbek / Central Asian man - strictly no "
    "eyes, no nose, no mouth, a clean smooth face silhouette (a subtle neat beard outline only when seen in side "
    "profile) - wearing a clean matte off-white modest long-sleeve tunic shirt, dark charcoal trousers and a "
    "traditional dark minimalist skullcap (doppi); slim, calm posture."
)

NEGATIVE = (
    "STRICTLY NO photorealism, NO 3D CGI render, NO painterly brushstrokes or paper texture, NO ink outlines, NO human facial "
    "features or eyes, NO text, letters, watermarks or UI elements, NO neon colors, NO cluttered visual noise in "
    "the lower-middle subtitle zone (keep the lower-middle third calm and simple)."
)

# every production background: an empty stage, the hero is added later as his own layer
EMPTY_SCENE = ("EMPTY SCENE: no person, no character, no figure, no silhouette, no crowd, no animals in the "
               "foreground - only the place itself, with calm open floor or ground in the lower third where a "
               "figure will be placed later. The upper part of the picture stays calm and uncluttered - the scene's "
               "own dark sky, ceiling or shade continuing naturally to the top edge (no band, stripe or border); keep "
               "the sun, moon, lamps and domes in the middle of the picture.")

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

STYLE_V = 10  # v10 the flat-vector bashar.uz silhouette film; v5 photoreal; v6 painterly; v7 graphic novel; v8 Hybrid Bashar 2.5D; v9 the 3-act Bashar film (Veo shots)


# ---------------------------------------------------------------- v8.1: the 3-act Bashar film (2026-12-03)
# One continuous 2D flat-vector journey per reel: a dark rainy trial -> the road and the light -> calm dawn.
ACTS = {
    1: {"name": "trial", "share": 0.35,
        "palette": "dominant deep emerald-teal night (#071A1C, #0D2B2E, #143B3E), muted earth and stone (#3D3628, "
                   "#5A4A35), a single warm lantern glow, mist",
        "physics": "distant mist drifting far behind"},
    2: {"name": "road", "share": 0.35,
        "palette": "deep emerald-teal night (#071A1C, #0D2B2E, #143B3E), muted earth and stone (#3D3628, #5A4A35), "
                   "clouds parting",
        "physics": "distant mist drifting far behind"},
    3: {"name": "peace", "share": 0.30,
        "palette": "a strong, bright, radiant warm golden dawn glowing from the horizon (#E6B469, #F4C97A, #FFF0C2) "
                   "over a wide calm valley with many layers of soft rounded hills (no sharp spiky grass); the dawn "
                   "light draws a vivid golden rim light around the traveler's head and shoulders",
        "physics": "distant mist drifting far behind, subtle warm sunrise glow"},
}
SHOT_TYPES = ["wide_establishing", "low_angle_footsteps", "macro_detail", "over_shoulder_horizon"]
# plans saved before 2026-12-03 may still name the removed side view
LEGACY_SHOTS = {"side_profile_rim": "wide_establishing"}
SHOT_DNA = {
    "wide_establishing": "wide establishing shot, the traveler seen from behind, small in a large atmospheric place",
    "low_angle_footsteps": ("low-angle shot close to the ground, seen from behind: the straight flat hem of the traveler's long coat "
                            "hanging down to mid-calf, below it his lower legs as smooth solid single-colour shapes with clean "
                            "straight edges, his boots in the middle of one slow step, wet ground"),
    "macro_detail": "macro close-up of ONE single calm detail of the place (no person), filling the frame with "
                    "a soft blurred background of the same place: e.g. a dripping lantern, dew on a grass blade, a "
                    "puddle with ripples, clouds parting - only that one subject",
    "over_shoulder_horizon": "wide view from directly behind the distant traveler towards a glowing horizon",
}
SHOT_DNA.update({"empty_scene": EMPTY_SCENE})
# the hero of the film: drawn INTO the Veo start frames, so Veo moves him naturally (no paper-doll cut-out)
TRAVELER_DNA = ("THE TRAVELER: one man drawn as an elegant cinematic flat dark silhouette (#0A1012) with natural realistic "
                "human proportions: a small natural head, relaxed shoulders, arms hanging loosely, a long coat. He is "
                "clearly seen from behind: the back line of the coat collar below the nape, a thin "
                "centre-back seam and vent, both heels towards the camera and the toes pointing away into the distance. "
                "Absolutely no face, eyes, nose, beard, clothing folds or texture. Only a soft golden rim light.")
# the feet close-up: the full-body description (head, shoulders) would make the model zoom out to the whole man
TRAVELER_FEET = ("THE TRAVELER: extreme close-up crop - the picture shows ONLY the lower half of the walking man from "
                 "behind; his waist, back, shoulders and head are far above the top edge, out of frame. The straight "
                 "hem of his long dark coat crosses the upper part of the picture at mid-calf; below it two legs and "
                 "two boots, large in the frame. Flat solid dark silhouette (#0A1012), smooth single-colour shapes "
                 "with clean straight edges and a soft golden rim light.")
# the calm stance belongs to the trial and the peace acts only; in act 2 (the road) he walks
STILL_ACTS = {1, 3}
TRAVELER_STILL = ("He stands calm and still, not walking, feet at a natural width; the coat hem hangs naturally, barely "
                  "moving.")
STEP_SHOT = "low_angle_footsteps"
# film scale: a small figure in a wide landscape (not for the feet close-up)
TRAVELER_SCALE = {
    "wide_establishing": "SCALE: very wide cinematic shot, the traveler is small, about one fifth of the frame height "
                         "(18-22%), far away, entirely above the bottom 30% of the frame.",
    "over_shoulder_horizon": "SCALE: wide shot, the traveler is clearly readable, more than a quarter of the frame "
                             "height (25-30%), on a distant hill, entirely above the bottom 30% of the frame.",
}
# the camera is locked in every Veo clip: a Veo push-in turned the silhouette into a blurred, see-through ghost;
# the slow zoom is Remotion's (film.tsx Clip)
LOCK_HEAD = ("Strict 2D flat vector animation matching the exact start frame. Zero 3D camera rotation, zero "
             "photorealistic morphing, zero face reveal. The dark silhouette traveler stays strictly viewed from "
             "behind and never turns his head. Locked static camera. ")
VEO_STYLE_LOCK = LOCK_HEAD + (
    "The dark silhouette stays completely solid, opaque, sharp, and exactly the same size and position from the first "
    "frame to the last. Only distant ambient mist behind the silhouette drifts slowly and the existing lighting "
    "breathes softly. Strictly no new objects appearing.")
# the one shot whose subject moves
STEP_LOCK = LOCK_HEAD + (
    "The dark silhouette stays completely solid, opaque and sharp from the first frame to the last. Only one slow "
    "footstep with its small ripples moves, and distant mist drifts slowly behind. Strictly no new objects appearing.")
# motion clauses the lock already decides: camera moves, and mist that could be painted over the silhouette
CAMERA_OR_MIST = re.compile(r"push[- ]?in|zoom|dolly|camera|\bpan(s|ning)?\b|\btilt|orbit|tracking shot|mist|\bfog|haze", re.I)
# water moves only where the start frame has it; naming it anywhere else makes Veo invent a stream
WATER = re.compile(r"\b(water|puddles?|river|stream|pond|lake|fountain|canal)\b", re.I)
# a motion clause naming these makes Veo burst sparks or grow grass out of nothing: dropped
# (and a start frame with dots in the air makes Veo multiply them into bokeh)
AIR_DOTS = re.compile(r"particle|\bdust\b|motes|spark|bokeh|firefl|pollen|\bstars?\b|starry|glitter", re.I)
VEO_BANNED = re.compile(r"particle|dust|spark|bokeh|firefl|firework|grass|motes|pollen", re.I)
HERO_SHOTS = {"wide_establishing", "low_angle_footsteps", "over_shoulder_horizon"}  # all of them back views
# the one fixed picture of the traveler, uploaded with every picture order that has him
CHARACTER_REF = "assets/character_ref.png"


def build_shot_prompt(frame: str, shot_type: str, act: int, with_traveler: bool | None = None) -> str:
    """Nano Banana Pro start frame of one shot: Bashar DNA + the act's palette + the shot's camera; the traveler is
    in the picture for every shot except a macro detail (Veo then moves him naturally)."""
    a = ACTS.get(act, ACTS[1])
    hero = (shot_type in HERO_SHOTS) if with_traveler is None else with_traveler
    return " ".join([
        STYLE_DNA, PALETTE_DNA, f"ACT {act} MOOD: {a['palette']}.",
        f"SHOT: {SHOT_DNA.get(shot_type, SHOT_DNA['wide_establishing'])}.",
        f"SCENE: {', '.join(c.strip() for c in frame.strip().rstrip('.').split(',') if not AIR_DOTS.search(c)) or 'a calm quiet place'}.",
        (TRAVELER_FEET if shot_type == STEP_SHOT else TRAVELER_DNA) if hero else "No people in this picture: only the detail and its place.",
        *([TRAVELER_STILL] if hero and act in STILL_ACTS and shot_type != STEP_SHOT else []),
        *([TRAVELER_SCALE[shot_type]] if hero and shot_type in TRAVELER_SCALE else []),
        "Layered depth with soft mist: the sky and the hills are perfectly smooth, clean, even gradients.",
        "One single continuous full-bleed scene from edge to edge (no band, stripe, border, frame or inset "
        "panel; never a collage of several things). The upper part stays calm: the scene's own dark sky or shade "
        "continuing naturally to the top edge, no bright object near the top. The bottom 30% is the empty caption zone: "
        "one smooth deep gradient from emerald-black #071A1C down to #040C0E, never a flat brown block.",
        NEGATIVE.replace("NO human facial features or eyes, ", "NO facial features, eyes, nose or mouth, "),
    ])


def build_motion_prompt(motion: str, act: int, shot_type: str | None = None, frame: str = "") -> str:
    """Veo 3.1 Lite motion: the planner's calm motion (without camera moves, mist and clauses that make Veo invent
    things) + the act's small physics + rippling water only if the start frame has water + the locked-camera lock."""
    kept = [c.strip() for c in (motion or "").strip().rstrip(".").split(",")
            if c.strip() and not VEO_BANNED.search(c) and not CAMERA_OR_MIST.search(c)]
    kept += ACTS.get(act, ACTS[1])["physics"].split(", ")
    water = ", rippling water" if WATER.search(f"{frame} {motion}") else ""
    return f"{', '.join(kept)}{water}. {STEP_LOCK if shot_type == STEP_SHOT else VEO_STYLE_LOCK}"
