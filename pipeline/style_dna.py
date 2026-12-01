"""One source of truth for the reel look, shared by pipeline/run.py and mac/flow_agent.py.
2026-12-01 v5: Zero-Face Cinematic POV & Silhouette - the moody 4K film look stays, but no human face is ever
shown: every frame is a POV / hands shot, a back-to-camera silhouette or a symbolic close-up without people."""

STYLE_DNA = ("STYLE DNA (identical for every frame of this reel): Zero-Face Cinematic Moody Realism - 4K anamorphic "
             "film still, 35mm cinema lens, shallow depth of field, ultra-crisp contemporary realism, moody chiaroscuro "
             "lighting, deep charcoal shadows (#121619), slate night tones (#1E293B), warm golden amber rim light "
             "(#D49A42), subtle 35mm anamorphic film grain, vertical 9:16 composition. STRICTLY NO human faces, NO "
             "visible eyes, NO nose or mouth, NO front-facing portraits, NO recognizable facial profiles, NO people "
             "looking at camera, NO watercolor, NO illustration, NO cartoon, NO anime, NO 3D CGI render, NO flat "
             "vector art, NO historical/vintage costume, NO split-screen collage, NO garbled text or watermarks.")

# the recurring figure of the back_silhouette frames: recognisable by his clothes and build only, never by a face
SILHOUETTE_DNA = ("The figure: a contemporary man in a modern matte dark charcoal structured overshirt jacket over a "
                  "black crewneck t-shirt, seen ONLY from behind (back to the camera or over the shoulder) or as a "
                  "dark silhouette whose head and face are completely hidden in shadow; his face is never visible.")

# the three face-free compositions of the storyboard and their share of a reel's frames
SHOTS = {"pov_hands": 0.35, "back_silhouette": 0.35, "symbolic_closeup": 0.30}
SHOT_DNA = {
    "pov_hands": ("First-person POV shot or a shot of hands only (no head, no face in the frame): e.g. hands holding "
                  "a phone in a dark room, the night city through a rainy window, footsteps on wet asphalt."),
    "back_silhouette": SILHOUETTE_DNA,
    "symbolic_closeup": ("Symbolic 4K cinematic close-up with NO people at all: a single meaningful detail "
                         "(e.g. a locked heavy wooden door, a lone lantern at night, raindrops on glass, an empty "
                         "night corridor, morning fog)."),
}
STYLE_V = 5  # 2026-12-01 v4 realism + face; v5 Zero-Face POV / silhouette (older plans / Flow jobs are re-made)
