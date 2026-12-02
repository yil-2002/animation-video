"""bashar.uz-style prompt system: the DNA lives in pipeline/style_dna.py (one source for the pipeline, the Mac
Flow worker and this folder); this module adds the hero / prop libraries and the demo scene prompts."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))

from style_dna import (CHARACTER_DNA, CUTOUT_BACKDROP, NEGATIVE, PALETTE_DNA, STYLE_DNA,  # noqa: E402,F401
                       build_character_pose_prompt, build_scene_prompt)

PALETTE = {"night_emerald": "#0D2B2A", "emerald_teal": "#163834", "golden_amber": "#D49A42",
           "warm_sand_glow": "#F2C97D", "cedar_wood": "#5C3D28", "deep_earth": "#2A1F1A"}


def build_prop_prompt(prop_desc: str) -> str:
    """One object alone on the flat cut-out backdrop (a layer that is animated on its own)."""
    return " ".join([
        STYLE_DNA, PALETTE_DNA,
        f"OBJECT: {prop_desc.strip().rstrip('.')}, centred, upright, the whole object inside the frame with a margin.",
        f"BACKDROP: a perfectly flat, even, single solid colour {CUTOUT_BACKDROP} (light cyan) filling the whole "
        "picture edge to edge - no ground, no cast shadow, no gradient. No people.",
        NEGATIVE,
    ])


PROPS = {
    "p_column": "one tall classical carved stone column with a simple capital and base, warm ivory stone with "
                "soft gouache texture and a golden-amber rim light on one side",
    "p_sapling": "one young green sapling with a thin stem and four fresh leaves, its short pale root ball at the "
                 "bottom, soft gouache texture, golden-amber rim light",
}

# the five reusable poses of the hero library (assets/character/)
POSES = {
    "01_back_standing": "standing upright seen strictly from behind, looking towards a distant horizon, arms "
                        "relaxed at his sides",
    "02_side_walking": "walking calmly in side profile view, one quiet step mid-stride, hands relaxed",
    "03_desk_writing": "sitting cross-legged at a low traditional wooden table (xontaxta) in three-quarter back "
                       "view, writing in an open book with a pen, the low cedar-wood table included in the picture",
    "04_field_contemplating": "standing in a slightly turned three-quarter back view, head gently lowered in quiet "
                              "thought, hands clasped behind his back",
    "05_dua_hands": "standing in three-quarter back view with both hands raised softly open in front of his chest "
                    "in a calm dua (supplication), palms up",
}

# the three background plates of the demo (HybridBasharDemo)
SCENES = {
    "s1_courtyard": build_scene_prompt(
        "a quiet night courtyard of old Central Asian architecture opening onto a far horizon: three empty stone "
        "plinths (round column bases without columns) stand in a row on a raised stone terrace in the midground",
        "symmetrical, the terrace with the three plinths across the middle third, open sky in the upper half",
        "night, warm golden-amber glow rising from the horizon behind the plinths, long soft shadows"),
    "s2_soil": build_scene_prompt("a cross-section of the earth at dusk", template="roots_growth"),
    "s3_room": build_scene_prompt("a quiet study room at the end of the day", template="room_time_lapse"),
}
