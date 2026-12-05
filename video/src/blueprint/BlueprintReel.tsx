// One composition for any storyboard.json: voice, word-synced captions, templates, soft Foley.
//   npx remotion render src/blueprint/index.tsx BlueprintReel out/x.mp4 --props=src/blueprint/storyboards/x.storyboard.json
// The voice file is local only (video/public/clips/, git-ignored).
import React, { useMemo } from "react";
import { Audio } from "@remotion/media";
import { AbsoluteFill, Sequence, interpolate, staticFile, useCurrentFrame } from "remotion";
import { TransitionSeries, linearTiming } from "@remotion/transitions";
import { fade } from "@remotion/transitions/fade";
import { BasharSubtitles } from "./BasharSubtitles";
import { Camera } from "./Camera";
import { accents } from "./foley.ts";
import { useCues } from "./useCues";
import { clamp } from "./engine";
import { sfxGain, voiceGain } from "./mix.ts";
import { FADE, FPS, Storyboard, problems, timeline, totalFrames } from "./storyboard.ts";
import { REGISTRY } from "./templates";
import { layoutOf } from "./templates/meta.ts";

export const BlueprintReel: React.FC<Storyboard> = (sb) => {
  const frame = useCurrentFrame();
  const cues = useCues(sb);
  // checked and laid out once per storyboard, not on every frame
  const { scenes, starts, sounds } = useMemo(() => {
    const errors = problems(sb); // safe zone, templates, objects and timings are mandatory
    if (errors.length) throw new Error(`storyboard "${sb.id}":\n${errors.join("\n")}`);
    const scenes = timeline(sb);
    const marked = scenes.flatMap((t) => REGISTRY[t.template].sfx(t).map((s) => ({ ...s, at: t.from + s.at })));
    return { scenes, starts: scenes.map((t) => t.from), sounds: accents(marked, (s) => s.at, (s) => s.name, FPS) };
  }, [sb]);
  const total = totalFrames(sb);
  const black = interpolate(frame, [total - 16, total - 1], [0, 0.85], clamp);
  return (
    <AbsoluteFill style={{ backgroundColor: "#071A1C" }}>
      <Camera sceneStarts={starts} total={total} words={sb.words}>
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
      </Camera>
      <BasharSubtitles cues={cues} />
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
