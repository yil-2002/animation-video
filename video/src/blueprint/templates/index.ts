// registry: template id -> component + sounds (data about each one is in meta.ts)
import type { TemplateId } from "./meta.ts";
import { CalmEnd } from "./CalmEnd";
import { PartReveal } from "./PartReveal";
import { PileBlock } from "./PileBlock";
import { Pour } from "./Pour";
import { RevealHide } from "./RevealHide";
import type { Template } from "./shared";
import { ShelfCollect } from "./ShelfCollect";
import { Weigh } from "./Weigh";

export const REGISTRY: Record<TemplateId, Template> = {
  "reveal-hide": RevealHide,
  weigh: Weigh,
  pour: Pour,
  "pile-block": PileBlock,
  "shelf-collect": ShelfCollect,
  "part-reveal": PartReveal,
  "calm-end": CalmEnd,
};
