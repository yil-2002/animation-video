import { z } from "zod";

// One spoken word, times relative to the start of the reel.
export const wordSchema = z.object({
  text: z.string(),
  startMs: z.number(),
  endMs: z.number(),
  highlight: z.boolean().optional(), // gold keyword
});

export const TEMPLATES = [
  "parallax_contemplation",
  "pillars_drop",
  "roots_growth",
  "room_time_lapse",
  "journey_walk",
  "dua_light",
] as const;

// One metaphor scene (6-9 s): an AI background (an empty place) + the hero cut-out + its animation template.
export const sceneSchema = z.object({
  startMs: z.number(),
  endMs: z.number(),
  template: z.enum(TEMPLATES).optional(), // v8 one-template scenes (v8.1 film cuts have `act` instead)
  bg: z.string(), // public/ path of the background picture (room_time_lapse: PNG with transparent window panes)
  pose: z.string().nullable().optional(), // public/ path of the hero cut-out (bashar/character/*_fg.png) or null
  sfx: z.string().optional(), // none|chime|thud|shimmer|tick|whoosh|step|swell (planner), on top of the template's own
  peak: z.boolean().optional(), // the strongest metaphor of the reel
  highlight: z.array(z.string()).optional(),
  seed: z.number().optional(),
  groundY: z.number().optional(), // roots_growth: soil line (px)
  floorY: z.number().optional(), // pillars_drop: terrace line (px)
  window: z.tuple([z.number(), z.number(), z.number(), z.number()]).optional(), // room_time_lapse: panes x,y,w,h
  videoSrc: z.string().optional(), // a Veo 3.1 Lite clip (muted) that replaces the still background of this scene
  fx: z.enum(["rain", "mist", "glow"]).optional(), // the act's procedural atmosphere over the cut
  traveler: z.boolean().optional(), // the one silhouette layer stands on this cut (Vector 2.5D)
  light: z.tuple([z.number(), z.number()]).optional(), // warm light spot of the picture (px), for flicker / glow
  // v8.1 film cut (3 acts of 2.2-3.8 s cuts)
  act: z.number().optional(), // 1 trial (rain) | 2 road (light opens) | 3 peace (dawn)
  shotType: z.enum(["wide_establishing", "low_angle_footsteps", "macro_detail",
    "over_shoulder_horizon"]).optional(),
  videoTrim: z.number().optional(), // seconds into the Veo clip where this cut starts
  zoom: z.number().optional(), // 1.0 wide, 1.12 crop / detail
  take: z.number().optional(), // 0 first use of the shot, 1+ another part / re-take
  transition: z.enum(["cut", "fade"]).optional(), // "fade" only where a new act begins
});

export const hybridSchema = z.object({
  audioSrc: z.string(),
  durationMs: z.number(),
  brand: z.string(), // small handle at the bottom (@siroat_eshigi)
  scenes: z.array(sceneSchema),
  words: z.array(wordSchema),
  hook: z.object({ text: z.string(), ms: z.number().default(2800) }).optional(),
  endCta: z.string().optional(),
  cover: z.object({ title: z.string(), speaker: z.string().optional() }).optional(),
});

export type HybridProps = z.infer<typeof hybridSchema>;
export type Scene = z.infer<typeof sceneSchema>;
export type Word = z.infer<typeof wordSchema>;
export type Template = (typeof TEMPLATES)[number];
