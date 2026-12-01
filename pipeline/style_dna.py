"""One source of truth for the reel look, shared by pipeline/run.py and mac/flow_agent.py.
2026-12-01 v6: Moody Cinematic Painterly Realism - the look of the best reel so far ("Og'ir odamlar bilan muloqot",
26.7k views, 1.8% shares): painterly cinema concept art, slate-teal shadows against glowing golden-amber street
light on wet pavement. No face, no phone, no raw photo: 70% a lone figure seen only from behind, 30% an
atmospheric landscape / architectural detail. Frame 1 (the Reels cover) is always a lit outdoor street scene."""

STYLE_DNA = ("STYLE DNA (identical for every frame of this reel): Moody Cinematic Painterly Realism - atmospheric "
             "semi-realistic painterly cinema art, crisp architectural edges with rich textured brushwork, deep moody "
             "slate-teal shadows (#16222A) contrasting with luminous glowing golden-amber streetlights and wet pavement "
             "reflections (#E09F3E), dramatic volumetric mist and rain glow, Makoto Shinkai / moody graphic novel "
             "lighting depth, vertical 9:16 composition. STRICTLY NO human faces, NO visible eyes or facial profiles, "
             "NO smartphones or hands holding phones, NO raw stock photography, NO pale washed-out watercolor, NO flat "
             "vector cartoon, NO garbled text, NO split-screen collage, NO watermarks.")

# the recurring lone figure: recognisable by his coat and build only, never by a face
SILHOUETTE_DNA = ("The figure: a lone man in a dark charcoal coat or jacket, seen ONLY from behind (back to the "
                  "camera), standing or walking in an atmospheric setting - a rainy night city street, a wet sidewalk "
                  "mirroring golden streetlights, a narrow sunlit alley, a bridge or a window; his face is never "
                  "visible, no phone in his hands.")

# the two compositions of the storyboard and their share of a reel's frames
SHOTS = {"back_silhouette": 0.70, "symbolic_closeup": 0.30}
SHOT_DNA = {
    "back_silhouette": SILHOUETTE_DNA,
    "symbolic_closeup": ("Atmospheric landscape or architectural detail with NO people, matching the words: e.g. a "
                         "rain-soaked lantern glowing at night, a closed heavy wooden door under a warm lamp, a "
                         "winding mountain road in mist, a wet cobbled alley shining with amber light."),
}

# frame 1 becomes the Reels cover: never a dark closed room
COVER_DNA = ("COVER FRAME: a lone figure in a dark charcoal coat seen only from behind, standing on a night street "
             "glowing with bright golden-amber streetlights reflected on the wet pavement (or in a sunlit narrow "
             "alley), strong luminous light against deep slate-teal shadow; outdoors, never a dark closed room.")

STYLE_V = 6  # v5 Zero-Face photoreal POV; v6 painterly back-view figure (older plans / Flow jobs are re-made)
