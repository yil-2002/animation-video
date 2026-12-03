// Demo of the scene contract only (not a template to copy): a line draws a gate, light turns it solid.
import React from "react";
import { AbsoluteFill, useCurrentFrame } from "remotion";
import { BlueprintPath } from "../../blueprint/BlueprintPath";
import { SceneLighting } from "../../blueprint/SceneLighting";
import { C, H, W, ramp } from "../../blueprint/engine";
import type { SceneModule, SceneProps } from "../../studio/types";

const Component: React.FC<SceneProps> = ({ at, seed }) => {
  const f = useCurrentFrame();
  const word = at(3);
  return (
    <AbsoluteFill style={{ background: C.night }}>
      <svg width={W} height={H} viewBox={`0 0 ${W} ${H}`}>
        <BlueprintPath
          shapes={[
            { d: "M 360 1180 V 760 C 360 640 460 580 540 520 C 620 580 720 640 720 760 V 1180 Z", fill: "#0D2B2E", stroke: "#E5A56B", strokeWidth: 6 },
            { d: "M 430 1180 V 790 C 430 710 490 660 540 620 C 590 660 650 710 650 790 V 1180 Z", fill: "#F4E3C1" },
          ]}
          draw={ramp(f, 4, word)}
          solid={ramp(f, word, word + 18)}
        />
      </svg>
      <SceneLighting seed={seed} lamps={[{ x: 540, y: 860, r: 520, power: 0.2 + 0.35 * ramp(f, word, word + 18) }]} />
    </AbsoluteFill>
  );
};

const scene: SceneModule = {
  Component,
  foley: ({ at }) => [{ name: "draw", frame: 4 }, { name: "chime", frame: at(3) }],
};
export default scene;
