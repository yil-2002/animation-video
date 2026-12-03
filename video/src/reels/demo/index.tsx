import type { ReelData } from "../../studio/timing.ts";
import Scene01 from "./Scene01";
import Scene02 from "./Scene02";
import data from "./reel.json";

export default { data: data as ReelData, scenes: [Scene01, Scene02] };
