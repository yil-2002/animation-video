// One composition for any storyboard.json: voice, word-synced captions, templates, soft Foley.
//   npx remotion render src/blueprint/index.tsx BlueprintReel out/x.mp4 --props=src/blueprint/storyboards/x.storyboard.json
// The voice file is local only (video/public/clips/, git-ignored).
import React, { useEffect, useState } from "react";
import { Audio } from "@remotion/media";
import { AbsoluteFill, Sequence, continueRender, delayRender, interpolate, staticFile, useCurrentFrame } from "remotion";
import { TransitionSeries, linearTiming } from "@remotion/transitions";
import { fade } from "@remotion/transitions/fade";
import { toBlocks } from "../hybrid/Subtitles";
import { fontsReady } from "../theme";
import { BasharSubtitles } from "./BasharSubtitles";
import { cuesOf, type Cue } from "./captions.ts";
import { clamp } from "./engine";
import { sfxGain, voiceGain } from "./mix.ts";
import { FADE, Storyboard, problems, timeline, totalFrames } from "./storyboard.ts";
import { REGISTRY } from "./templates";
import { layoutOf } from "./templates/meta.ts";

// the speaker's words grouped like the production captions (<= 2 lines), measured once the fonts are in
const useCues = ({ words, durationS }: Storyboard): Cue[] => {
  const [cues, setCues] = useState<Cue[]>([]);
  const [handle] = useState(() => delayRender("caption fonts"));
  useEffect(() => {
    fontsReady.then(() => {
      const spoken = words.map((w) => ({ ...w, highlight: !!w.highlight }));
      setCues(cuesOf(toBlocks(spoken, null, Math.round(durationS * 1000)), spoken));
      continueRender(handle);
    });
  }, [handle, words, durationS]);
  return cues;
};

export const BlueprintReel: React.FC<Storyboard> = (sb) => {
  const frame = useCurrentFrame();
  const cues = useCues(sb);
  const errors = problems(sb); // safe zone, templates, objects and timings are mandatory
  if (errors.length) throw new Error(`storyboard "${sb.id}":\n${errors.join("\n")}`);
  const scenes = timeline(sb);
  const total = totalFrames(sb);
  const black = interpolate(frame, [total - 16, total - 1], [0, 0.85], clamp);
  const sounds = [
    ...scenes.flatMap((t) => REGISTRY[t.template].sfx(t).map((s) => ({ ...s, at: t.from + s.at }))),
    ...scenes.slice(1).map((t) => ({ name: "whoosh_transition", at: t.from - 8, volume: 0.5, frames: undefined })),
  ];
  return (
    <AbsoluteFill style={{ backgroundColor: "#071A1C" }}>
      <TransitionSeries>
        {scenes.map((t, i) => {
          const { Scene } = REGISTRY[t.template];
          return (
            <React.Fragment key={i}>
              {i ? <TransitionSeries.Transition presentation={fade()} timing={linearTiming({ durationInFrames: FADE })} /> : null}
              <TransitionSeries.Sequence durationInFrames={t.frames + (i < scenes.length - 1 ? FADE : 0)}>
                <Scene t={t} places={layoutOf(t.template, t.objects)} seed={11 + i} />
              </TransitionSeries.Sequence>
            </React.Fragment>
          );
        })}
      </TransitionSeries>
      <BasharSubtitles cues={cues} channel={sb.channel} />
      <AbsoluteFill style={{ background: "#000", opacity: black }} />
      {sb.voice ? <Audio src={staticFile(sb.voice)} /> : null}
      <Audio src={staticFile("blueprint/sfx/ambient_bed.wav")} volume={voiceGain(sb.voiceLufs)} />
      {sounds.map((s, i) => (
        <Sequence key={i} from={Math.max(0, s.at)} durationInFrames={s.frames}>
          <Audio src={staticFile(`blueprint/sfx/${s.name}.wav`)} volume={(s.volume ?? 1) * sfxGain(s.name, sb.voiceLufs)} />
        </Sequence>
      ))}
    </AbsoluteFill>
  );
};
