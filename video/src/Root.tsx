import { CalculateMetadataFunction, Composition, Still } from "remotion";
import { Cover } from "./Cover";
import { HybridBasharReel } from "./hybrid/HybridBasharReel";
import { HybridProps, hybridSchema } from "./schema";
import sample from "./sample-props.json";

const FPS = 30;

const calculateMetadata: CalculateMetadataFunction<HybridProps> = ({ props }) => ({
  durationInFrames: Math.ceil((props.durationMs / 1000) * FPS),
});

// STYLE_V 8: the only production composition is HybridBasharReel (the v7 "Reel" with a picture per phrase is retired)
export const RemotionRoot: React.FC = () => {
  return (
    <>
      <Composition
        id="HybridBasharReel"
        component={HybridBasharReel}
        schema={hybridSchema}
        fps={FPS}
        width={1080}
        height={1920}
        durationInFrames={FPS * 60}
        defaultProps={sample as HybridProps}
        calculateMetadata={calculateMetadata}
      />
      <Still id="Cover" component={Cover} schema={hybridSchema} width={1080} height={1920} defaultProps={sample as HybridProps} />
    </>
  );
};
