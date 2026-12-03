// The templates as data, read from manifest.json - the single source shared with pipeline/storyboard.py.
// layoutOf() turns a template and the chosen objects into resting places (pipeline/storyboard.py: layout()).
import manifest from "../manifest.json" with { type: "json" };
import { boxOf, isObjectId, type ObjectRef, type Placement } from "../catalog/boxes.ts";

export type TemplateId = keyof typeof manifest.templates;
export type AnchorRule = { name: string; action?: number[]; at?: number; after?: string; plus?: number; item?: number };
export type Place = {
  x: number; y: number; s: number; group?: number; crate?: number[];
  obj?: string; // fixed object
  slot?: string; default?: string; accept?: string[]; fit?: number[]; // choosable object
};
export type TemplateMeta = {
  description: string;
  tags: string[];
  refFrames: number; // length its internal beats were tuned for (they scale with the scene)
  seconds: number[]; // allowed scene length [min, max]
  anchors: AnchorRule[]; // moments of the scene; the planner computes them from the speaker's words
  places: Place[];
  lastOnly?: boolean;
};
export type Slots = Record<string, string>; // slot -> object id

export const TEMPLATES = manifest.templates as unknown as Record<TemplateId, TemplateMeta>;
export const isTemplateId = (id: string): id is TemplateId => Object.prototype.hasOwnProperty.call(TEMPLATES, id);

export const layoutOf = (template: TemplateId, objects: Slots = {}): Placement[] => {
  const { places } = TEMPLATES[template];
  for (const slot of Object.keys(objects)) {
    if (!places.some((p) => p.slot === slot)) throw new Error(`unknown slot "${slot}"`);
  }
  return places.map((p) => {
    const id = p.slot ? objects[p.slot] ?? p.default! : p.obj!;
    if (!isObjectId(id)) throw new Error(`unknown object "${id}"`);
    if (p.slot && !p.accept!.includes(id)) throw new Error(`"${id}" does not fit slot "${p.slot}" (${p.accept!.join(", ")})`);
    const obj: ObjectRef = id === "crate" ? { id, w: p.crate![0], h: p.crate![1] } : { id };
    let s = p.s;
    if (p.fit) {
      // a larger object shrinks to the room of its slot, never grows
      const b = boxOf(obj);
      s = Math.min(s, p.fit[0] / (b.right - b.left), p.fit[1] / (b.bottom - b.top));
    }
    return { obj, x: p.x, y: p.y, s, group: p.group };
  });
};
