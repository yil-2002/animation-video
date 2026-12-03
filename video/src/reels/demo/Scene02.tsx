// Demo of the scene contract only: one outline morphs into another (path morphing), then fills.
import React from "react";
import { AbsoluteFill, useCurrentFrame } from "remotion";
import { BlueprintPath } from "../../blueprint/BlueprintPath";
import { SceneLighting } from "../../blueprint/SceneLighting";
import { C, H, W, ramp } from "../../blueprint/engine";
import type { SceneModule, SceneProps } from "../../studio/types";

const Component: React.FC<SceneProps> = ({ at, seed }) => {
  const f = useCurrentFrame();
  const word = at(6);
  return (
    <AbsoluteFill style={{ background: C.emerald }}>
      <svg width={W} height={H} viewBox={`0 0 ${W} ${H}`}>
        <BlueprintPath
          shapes={[{
            d: "M 540 640 C 660 640 760 740 760 860 C 760 980 660 1080 540 1080 C 420 1080 320 980 320 860 C 320 740 420 640 540 640 Z",
            morphTo: "M 540 560 C 580 800 600 820 840 860 C 600 900 580 920 540 1160 C 500 920 480 900 240 860 C 480 820 500 800 540 560 Z",
            fill: "#E5A56B",
          }]}
          draw={ramp(f, 0, 10)}
          morph={ramp(f, 10, word)}
          solid={ramp(f, word, word + 18)}
        />
      </svg>
      <SceneLighting seed={seed} lamps={[{ x: 540, y: 860, r: 500, power: 0.45 }]} />
    </AbsoluteFill>
  );
};

const scene: SceneModule = {
  Component,
  foley: ({ at }) => [{ name: "draw", frame: 0 }, { name: "impact", frame: at(6) }],
};
export default scene;
