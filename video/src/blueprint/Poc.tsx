// 15 s proof of concept of Motion Engine v2: three Blueprint -> Solid scenes with Foley sounds. Demo captions only
// (not the lecturer's words, no voice). Not wired into the production pipeline.
import React from "react";
import { Audio } from "@remotion/media";
import { AbsoluteFill, Sequence, staticFile } from "remotion";
import { TransitionSeries, linearTiming } from "@remotion/transitions";
import { fade } from "@remotion/transitions/fade";
import { BasharSubtitles, cue } from "./BasharSubtitles";
import { ChestScene, T1 } from "./scenes/ChestScene";
import { DeskScene, T2 } from "./scenes/DeskScene";
import { RugScene, T3 } from "./scenes/RugScene";

export const FADE = 10;
export const LENGTHS = [155, 160, 155] as const; // minus 2 fades = 450 frames
export const STARTS = [0, 145, 295] as const;
const SCENES = [ChestScene, DeskScene, RugScene];

const CUES = [
  cue(300, 4750, "Maqsad *katta* bo'lsa, avval *poydevor* quriladi."),
  cue(5100, 9750, "Har bir *rizq* hisob va *sabr* bilan yoziladi."),
  cue(10150, 14800, "Xotirjamlik esa *sajdada* topiladi."),
];

type Sfx = [name: string, at: number, volume?: number, frames?: number];
const SFX: Sfx[] = [
  ["draw_line", STARTS[0] + T1.draw[0]],
  ...T1.steps.map((f): Sfx => ["soft_thud", STARTS[0] + f + 6, 0.6]),
  ["materialize_chime", STARTS[0] + T1.solid[0]],
  ["soft_thud", STARTS[0] + T1.land],
  ["whoosh_transition", STARTS[1] - 6],
  ["draw_line", STARTS[1] + T2.draw[0]],
  ["pencil_write", STARTS[1] + T2.write[0], 1, T2.write[1] - T2.write[0]],
  ["materialize_chime", STARTS[1] + T2.solid[0]],
  ...T2.fall.map((f): Sfx => ["soft_thud", STARTS[1] + f + 8, 0.75]),
  ["whoosh_transition", STARTS[2] - 6],
  ["draw_line", STARTS[2] + T3.draw[0]],
  ["materialize_chime", STARTS[2] + T3.solid[0]],
];

const sound = (name: string) => staticFile(`blueprint/sfx/${name}.wav`);

export const BlueprintPoc: React.FC = () => (
  <AbsoluteFill style={{ backgroundColor: "#071A1C" }}>
    <TransitionSeries>
      {SCENES.map((Scene, i) => (
        <React.Fragment key={i}>
          {i ? <TransitionSeries.Transition presentation={fade()} timing={linearTiming({ durationInFrames: FADE })} /> : null}
          <TransitionSeries.Sequence durationInFrames={LENGTHS[i]}>
            <Scene />
          </TransitionSeries.Sequence>
        </React.Fragment>
      ))}
    </TransitionSeries>
    <BasharSubtitles cues={CUES} channel="siroat_eshigi" />
    <Audio src={sound("ambient_bed")} />
    {SFX.map(([name, at, volume = 1, frames], i) => (
      <Sequence key={i} from={at} durationInFrames={frames}>
        <Audio src={sound(name)} volume={volume} />
      </Sequence>
    ))}
  </AbsoluteFill>
);
