// Loudness of the Foley. The approved balance (effects ~22 dB under the speaker) was set against a voice at
// manifest.sfxRefLufs; a storyboard with another measured voiceLufs moves the effects and the room bed with it.
import manifest from "./manifest.json" with { type: "json" };

export const REF_LUFS: number = manifest.sfxRefLufs;
// chimes and line drawing sit a touch lower still; the quiet room bed stays as it is
const SFX_DB: Record<string, number> = {
  materialize_chime: -7, draw_line: -7, pencil_write: -6.5, soft_thud: -6.5, whoosh_transition: -6.5,
};
const db = (v: number) => 10 ** (v / 20);

/** follows the voice, never by more than 6 dB either way */
export const voiceGain = (voiceLufs?: number): number =>
  db(Math.max(-6, Math.min(6, (voiceLufs ?? REF_LUFS) - REF_LUFS)));

export const sfxGain = (name: string, voiceLufs?: number): number => db(SFX_DB[name] ?? 0) * voiceGain(voiceLufs);
