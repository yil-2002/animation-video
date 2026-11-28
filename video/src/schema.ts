import { z } from "zod";

// One spoken word, times relative to the start of the clip.
export const wordSchema = z.object({
  text: z.string(),
  startMs: z.number(),
  endMs: z.number(),
  highlight: z.boolean().optional(), // ochre keyword colour
});

// A beat = one illustration on screen + the caption phrase spoken over it (~2-4 s).
export const beatSchema = z.object({
  startMs: z.number(),
  endMs: z.number(),
  src: z.string(), // image (.png/.jpg/.webp) or video (.mp4) in public/ or https URL
  depth: z.string().optional(), // depth map for 2.5D parallax (white = near)
  focus: z.tuple([z.number(), z.number()]).optional(), // Ken Burns anchor (0..1, the subject), from the depth map
  emph: z.number().optional(), // 0..1 vocal accent on the first word: cut type, camera punch, zoom range
  leak: z.boolean().optional(), // warm light-leak overlay on this cut (new thought starts)
  motion: z.enum(["zoomIn", "zoomOut", "panLeft", "panRight", "panUp", "still"]).default("zoomIn"),
  particles: z.enum(["dust", "leaves", "none"]).default("dust"),
  hookFrame: z.boolean().optional(), // the contrasting opening picture: a little more 2.5D parallax
  words: z.array(wordSchema),
});

export const reelSchema = z.object({
  audioSrc: z.string(),
  durationMs: z.number(),
  brand: z.string(), // small watermark under the caption
  logo: z.enum(["corner", "under", "outro", "none"]).optional(),
  // on-screen hook title for the first seconds (retention: tells the viewer why to stay)
  endCta: z.string().optional(),
  hook: z.object({ text: z.string(), ms: z.number().default(2800) }).optional(),
  outroMs: z.number().optional(), // brand card after the last word (the audio bed carries it)
  sfx: z.boolean().optional(), // soft whoosh on whip/push cuts, chime on a new thought
  beats: z.array(beatSchema),
  // profile-grid cover (separate still image): picture + topic title
  cover: z.object({ src: z.string(), title: z.string(), speaker: z.string().optional() }).optional(),
});

export type ReelProps = z.infer<typeof reelSchema>;
export type Beat = z.infer<typeof beatSchema>;
export type Word = z.infer<typeof wordSchema>;
