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
  template: z.enum(TEMPLATES),
  bg: z.string(), // public/ path of the background picture (room_time_lapse: PNG with transparent window panes)
  pose: z.string().nullable().optional(), // public/ path of the hero cut-out (bashar/character/*_fg.png) or null
  sfx: z.string().optional(), // none|chime|thud|shimmer|tick|whoosh|step|swell (planner), on top of the template's own
  peak: z.boolean().optional(), // the strongest metaphor of the reel
  highlight: z.array(z.string()).optional(),
  seed: z.number().optional(),
  groundY: z.number().optional(), // roots_growth: soil line (px)
  floorY: z.number().optional(), // pillars_drop: terrace line (px)
  window: z.tuple([z.number(), z.number(), z.number(), z.number()]).optional(), // room_time_lapse: panes x,y,w,h
});

export const hybridSchema = z.object({
  audioSrc: z.string(),
  durationMs: z.number(),
  brand: z.string(), // small handle at the bottom (@siroat_eshigi)
  ambient: z.string().optional(), // quiet bed (-26 dBFS), looped
  sfx: z.boolean().optional(), // false: no template SFX (a re-render over a voice track that already has them)
  scenes: z.array(sceneSchema),
  words: z.array(wordSchema),
  // a 1.5-2 s caption-free breath: the voice pauses at atMs for durMs (all later times are already shifted)
  breath: z.object({ atMs: z.number(), durMs: z.number() }).nullable().optional(),
  hook: z.object({ text: z.string(), ms: z.number().default(2800) }).optional(),
  endCta: z.string().optional(),
  cover: z.object({ title: z.string(), speaker: z.string().optional() }).optional(),
});

export type HybridProps = z.infer<typeof hybridSchema>;
export type Scene = z.infer<typeof sceneSchema>;
export type Word = z.infer<typeof wordSchema>;
export type Template = (typeof TEMPLATES)[number];
