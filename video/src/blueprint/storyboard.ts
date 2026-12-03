// storyboard.json: what the planner will write and BlueprintReel renders. Times come from the speaker's words;
// frames are computed here, never by a model.
import { unsafe } from "./catalog/boxes.ts";
import manifest from "./manifest.json" with { type: "json" };
import { TEMPLATES, isTemplateId, layoutOf, type Slots, type TemplateId } from "./templates/meta.ts";

export const FPS: number = manifest.fps;
export const FADE: number = manifest.fade;

export type Word = { text: string; startMs: number; endMs: number; highlight?: boolean };
export type Anchor = number | { word: number; offset?: number }; // seconds, or the start of a word (+ offset s)
// hold: a stretch of speech too long to split - the template plays at its longest and rests on its last picture
export type StoryScene = { template: string; start: Anchor; anchors: Record<string, Anchor>; objects?: Slots; hold?: boolean };
export type Storyboard = {
  id: string;
  durationS: number;
  channel: string;
  voice: string; // path under video/public; "" = silent
  voiceLufs?: number; // measured loudness of the voice; the effects follow it (mix.ts)
  words: Word[];
  scenes: StoryScene[];
};

export const seconds = (a: Anchor, words: Word[]): number => {
  if (typeof a === "number") return a;
  const w = words[a.word];
  if (!w) throw new Error(`word ${a.word} is outside the transcript 0-${words.length - 1}`);
  return w.startMs / 1000 + (a.offset ?? 0);
};

export const totalFrames = (sb: Storyboard): number => Math.ceil(sb.durationS * FPS) + 1;

export type Timed = {
  index: number;
  template: TemplateId;
  from: number; // first frame in the reel
  frames: number; // own length (the crossfade comes on top)
  anchors: Record<string, number>; // local frames
  objects: Slots;
};

export const timeline = (sb: Storyboard): Timed[] => {
  const starts = sb.scenes.map((sc) => Math.round(seconds(sc.start, sb.words) * FPS));
  return sb.scenes.map((sc, index) => {
    if (!isTemplateId(sc.template)) throw new Error(`unknown template "${sc.template}"`);
    const from = starts[index];
    const anchors = Object.fromEntries(
      Object.entries(sc.anchors).map(([k, a]) => [k, Math.round(seconds(a, sb.words) * FPS) - from]),
    );
    const frames = (index < starts.length - 1 ? starts[index + 1] : totalFrames(sb)) - from;
    return { index, template: sc.template, from, frames, anchors, objects: sc.objects ?? {} };
  });
};

/** every problem of a storyboard; an empty list means it may be rendered */
export const problems = (sb: Storyboard): string[] => {
  const out: string[] = [];
  if (!sb.scenes.length) return ["no scenes"];
  let scenes: Timed[];
  try {
    scenes = timeline(sb);
  } catch (e) {
    return [(e as Error).message];
  }
  if (scenes[0].from !== 0) out.push("the first scene must start at 0");
  scenes.forEach((t, i) => {
    const meta = TEMPLATES[t.template];
    const where = `scene ${i + 1} (${t.template})`;
    const sec = t.frames / FPS;
    if (sec < meta.seconds[0] || (sec > meta.seconds[1] && !sb.scenes[i].hold)) out.push(`${where}: ${sec.toFixed(2)} s, allowed ${meta.seconds.join("-")} s`);
    if (meta.lastOnly && i < scenes.length - 1) out.push(`${where}: only allowed as the last scene`);
    if (i && scenes[i - 1].template === t.template) out.push(`${where}: same template twice in a row`);
    for (const { name: a } of meta.anchors) {
      if (!(a in t.anchors)) out.push(`${where}: anchor "${a}" is missing`);
      else if (t.anchors[a] < 0 || t.anchors[a] >= t.frames) out.push(`${where}: anchor "${a}" falls outside the scene`);
    }
    try {
      for (const p of layoutOf(t.template, t.objects)) {
        const u = unsafe(p);
        if (u) out.push(`${where}: ${u}`);
      }
    } catch (e) {
      out.push(`${where}: ${(e as Error).message}`);
    }
  });
  return out;
};
