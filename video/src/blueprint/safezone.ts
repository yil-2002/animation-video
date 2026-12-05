// The safe zone every resting object obeys (1080x1920): below the arch logo, above the captions, off the side edges.
// Backgrounds, floors, light and things in motion may cross it. Values live in manifest.json.
import manifest from "./manifest.json" with { type: "json" };

export const SAFE: { top: number; bottom: number; left: number; right: number; captionTop: number } = manifest.safe;

export type Box = { left: number; right: number; top: number; bottom: number };

// Captions: at most two lines, centred in a box under the objects and above Instagram's Reels interface.
export const CAPTION = { top: SAFE.bottom + 6, height: 124, width: 760, maxLines: 2 };
export const SIGNATURE = "@siroat_eshigi";
