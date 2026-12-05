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

// Sound marks only the moments that mean something: at most one effect per ACCENT_GAP_S, the turn to solid first,
// then a landing, then drawing; scene changes are silent unless the scene itself asks for a sound.
export const ACCENT_GAP_S = 1;
const weight = (name: string): number => (/chime/.test(name) ? 0 : /impact|thud/.test(name) ? 1 : /draw|write|pencil/.test(name) ? 2 : 3);

export const accents = <T>(events: T[], at: (e: T) => number, name: (e: T) => string, fps: number): T[] => {
  const kept: T[] = [];
  for (const e of [...events].sort((a, b) => weight(name(a)) - weight(name(b)) || at(a) - at(b))) {
    if (kept.every((k) => Math.abs(at(k) - at(e)) >= ACCENT_GAP_S * fps)) kept.push(e);
  }
  return kept.sort((a, b) => at(a) - at(b));
};
