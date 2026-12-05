// One studio reel: its own scenes, crossfaded, under the shared captions, voice and Foley.
import React from "react";
import { Audio } from "@remotion/media";
import { TransitionSeries, linearTiming } from "@remotion/transitions";
import { fade } from "@remotion/transitions/fade";
import { AbsoluteFill, interpolate, staticFile, useCurrentFrame } from "remotion";
import { BasharSubtitles } from "../blueprint/BasharSubtitles";
import { Camera } from "../blueprint/Camera";
import { FoleyTrack } from "../blueprint/FoleyTrack";
import { accents } from "../blueprint/foley.ts";
import { C, clamp } from "../blueprint/engine";
import { useCues } from "../blueprint/useCues";
import { FADE, FPS, spans, totalFrames, wordFrame, type ReelData } from "./timing.ts";
import type { SceneModule, SceneProps } from "./types";

export const Reel: React.FC<{ data: ReelData; scenes: SceneModule[] }> = ({ data, scenes }) => {
  const frame = useCurrentFrame();
  const cues = useCues(data);
  const list = spans(data);
  if (list.length !== scenes.length) {
    throw new Error(`reel "${data.slug}": ${list.length} scenes in reel.json, ${scenes.length} scene files`);
  }
  const props: SceneProps[] = list.map((s, i) => ({ frames: s.frames, at: (w) => wordFrame(data, s, w), seed: 11 + i }));
  const marked = list.flatMap((s, i) =>
    (scenes[i].foley?.(props[i]) ?? []).map((e) => ({ ...e, frame: s.from + e.frame })));
  const sounds = accents(marked, (e) => e.frame, (e) => e.name, FPS);
  const total = totalFrames(data);
  const black = interpolate(frame, [total - 16, total - 1], [0, 0.85], clamp);
  return (
    <AbsoluteFill style={{ backgroundColor: C.night }}>
      <Camera sceneStarts={list.map((s) => s.from)} total={total} words={data.words}>
      <TransitionSeries>
        {list.map((s, i) => {
          const { Component } = scenes[i];
          return (
            <React.Fragment key={i}>
              {i ? <TransitionSeries.Transition presentation={fade()} timing={linearTiming({ durationInFrames: FADE })} /> : null}
              <TransitionSeries.Sequence durationInFrames={s.frames + (i < list.length - 1 ? FADE : 0)}>
                <Component {...props[i]} />
              </TransitionSeries.Sequence>
            </React.Fragment>
          );
        })}
      </TransitionSeries>
      </Camera>
      <BasharSubtitles cues={cues} />
      <AbsoluteFill style={{ background: "#000", opacity: black }} />
      {data.voice ? <Audio src={staticFile(data.voice)} /> : null}
      <FoleyTrack events={sounds} voiceLufs={data.voiceLufs} />
    </AbsoluteFill>
  );
};
