// Studio entry: every folder video/src/reels/<slug>/ with an index.tsx becomes a composition named <slug>.
//   npx remotion render src/studio/index.tsx <slug> out/<slug>.mp4 --crf=18
import React from "react";
import { Composition, registerRoot } from "remotion";
import { H, W } from "../blueprint/engine";
import { QaLabel } from "./QaLabel";
import { Reel } from "./Reel";
import { FPS, totalFrames, type ReelData } from "./timing.ts";
import type { SceneModule } from "./types";

declare const require: {
  context: (dir: string, deep: boolean, match: RegExp) => { keys: () => string[]; (key: string): unknown };
};

const found = require.context("../reels", true, /^\.\/[a-z0-9-]+\/index\.tsx$/);
const reels = found.keys().map((k) => (found(k) as { default: { data: ReelData; scenes: SceneModule[] } }).default);

const Root: React.FC = () => (
  <>
    {reels.map(({ data, scenes }) => (
      <Composition key={data.slug} id={data.slug} component={() => <Reel data={data} scenes={scenes} />} fps={FPS}
        width={W} height={H} durationInFrames={totalFrames(data)} />
    ))}
    <Composition id="QaLabel" component={QaLabel} fps={FPS} width={360} height={40} durationInFrames={1}
      defaultProps={{ text: "" }} />
  </>
);

registerRoot(Root);
