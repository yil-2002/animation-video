import { Composition, registerRoot } from "remotion";
import { Tasbeh, type TasbehProps } from "./Tasbeh";
import { FPS, HEIGHT, timeline, WIDTH } from "./timeline";
import zikr from "./zikr.json";

const defaults: TasbehProps = { ...zikr.astagfirulloh, count: 33, theme: "rainy_night", brand: "@siroat_eshigi" };

const Root: React.FC = () => (
  <Composition
    id="Tasbeh"
    component={Tasbeh}
    fps={FPS}
    width={WIDTH}
    height={HEIGHT}
    durationInFrames={timeline(defaults.count, defaults.tempo).durationInFrames}
    defaultProps={defaults}
    calculateMetadata={({ props }) => ({ durationInFrames: timeline(props.count, props.tempo).durationInFrames })}
  />
);

registerRoot(Root);
