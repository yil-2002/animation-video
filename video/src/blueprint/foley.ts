// Foley events of a studio scene and how loud they play. The speaker is levelled to -14 LUFS; mix.ts keeps the
// effects at the approved balance under that voice and moves them with the measured loudness.
import { sfxGain, voiceGain } from "./mix.ts";

export const FOLEY = {
  draw: "draw_line",
  write: "pencil_write",
  impact: "soft_thud",
  chime: "materialize_chime",
  whoosh: "whoosh_transition",
  ambient: "ambient_bed",
} as const;

export type FoleyName = keyof typeof FOLEY;
/** frame: local frame of the picture event the sound belongs to; frames: cut the sound after this length */
export type FoleyEvent = { name: FoleyName; frame: number; frames?: number; volume?: number };

export const fileOf = (name: FoleyName): string => `blueprint/sfx/${FOLEY[name]}.wav`;

export const gainOf = (e: { name: FoleyName; volume?: number }, voiceLufs?: number): number =>
  (e.volume ?? 1) * (e.name === "ambient" ? voiceGain(voiceLufs) : sfxGain(FOLEY[e.name], voiceLufs));
