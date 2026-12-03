// Plays a list of Foley events, each starting exactly on its frame, plus the quiet room bed.
import React from "react";
import { Audio } from "@remotion/media";
import { Sequence, staticFile } from "remotion";
import { fileOf, gainOf, type FoleyEvent } from "./foley.ts";

export const FoleyTrack: React.FC<{ events: FoleyEvent[]; voiceLufs?: number; ambient?: boolean }> = ({
  events, voiceLufs, ambient = true,
}) => (
  <>
    {ambient ? <Audio src={staticFile(fileOf("ambient"))} volume={gainOf({ name: "ambient" }, voiceLufs)} /> : null}
    {events.map((e, i) => (
      <Sequence key={i} from={Math.max(0, Math.round(e.frame))} durationInFrames={e.frames} layout="none">
        <Audio src={staticFile(fileOf(e.name))} volume={gainOf(e, voiceLufs)} />
      </Sequence>
    ))}
  </>
);
