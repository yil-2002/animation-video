import { CalculateMetadataFunction, Composition, Still } from "remotion";
import { Cover } from "./Cover";
import { Reel } from "./Reel";
import { ReelProps, reelSchema } from "./schema";
import sample from "./sample-props.json";

const FPS = 30;

const calculateMetadata: CalculateMetadataFunction<ReelProps> = ({ props }) => ({
  durationInFrames: Math.ceil((props.durationMs / 1000) * FPS),
});

export const RemotionRoot: React.FC = () => {
  return (
    <>
    <Composition
      id="Reel"
      component={Reel}
      schema={reelSchema}
      fps={FPS}
      width={1080}
      height={1920}
      durationInFrames={FPS * 60}
      defaultProps={sample as ReelProps}
      calculateMetadata={calculateMetadata}
    />
    <Still id="Cover" component={Cover} schema={reelSchema} width={1080} height={1920} defaultProps={sample as ReelProps} />
    </>
  );
};
