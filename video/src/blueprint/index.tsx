// Separate Remotion entry: the production root (src/index.ts) stays untouched.
//   npx remotion render src/blueprint/index.tsx BlueprintReel out/reel.mp4 --props=<storyboard.json>
//   npx remotion render src/blueprint/index.tsx BlueprintPoc out/blueprint_poc.mp4
import React from "react";
import { CalculateMetadataFunction, Composition, registerRoot } from "remotion";
import { BlueprintReel } from "./BlueprintReel";
import { CatalogSheet, SHEET } from "./CatalogSheet";
import { H, W } from "./engine";
import { BlueprintPoc } from "./Poc";
import { FPS, Storyboard, totalFrames } from "./storyboard.ts";
import demo from "./storyboards/synthetic.storyboard.json";

const metadata: CalculateMetadataFunction<Storyboard> = ({ props }) => ({ durationInFrames: totalFrames(props) });

const Root: React.FC = () => (
  <>
    <Composition id="BlueprintPoc" component={BlueprintPoc} fps={FPS} width={W} height={H} durationInFrames={450} />
    <Composition id="CatalogSheet" component={CatalogSheet} fps={FPS} width={SHEET.w} height={SHEET.h} durationInFrames={1} />
    <Composition id="BlueprintReel" component={BlueprintReel} fps={FPS} width={W} height={H}
      durationInFrames={totalFrames(demo as unknown as Storyboard)} defaultProps={demo as unknown as Storyboard} calculateMetadata={metadata} />
  </>
);

registerRoot(Root);
