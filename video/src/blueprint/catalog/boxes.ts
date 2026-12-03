// Bounding box of every catalog object relative to its anchor (bottom centre; "stall", "window" and "rug" are in
// screen coordinates, anchored at 0,0). The numbers live in manifest.json - keep them in step with shapes.tsx.
import manifest from "../manifest.json" with { type: "json" };
import { SAFE, type Box } from "../safezone.ts";

export type ObjectId = keyof typeof manifest.objects;
export type ObjectRef = { id: ObjectId; w?: number; h?: number }; // w, h: crate only
export type Placement = { obj: ObjectRef; x: number; y: number; s?: number; group?: number };

export const isObjectId = (id: string): id is ObjectId => Object.prototype.hasOwnProperty.call(manifest.objects, id);

export const boxOf = (o: ObjectRef): Box => {
  if (!isObjectId(o.id)) throw new Error(`unknown object "${o.id}"`);
  if (o.id === "crate") {
    if (!o.w || !o.h) throw new Error("crate needs w and h");
    return { left: -o.w / 2, right: o.w / 2, top: -o.h, bottom: 0 };
  }
  const [left, right, top, bottom] = manifest.objects[o.id].box as number[];
  return { left, right, top, bottom };
};

/** error text when a resting object leaves the safe zone, else null */
export const unsafe = (p: Placement): string | null => {
  const b = boxOf(p.obj);
  const s = p.s ?? 1;
  const [left, right, top, bottom] = [p.x + b.left * s, p.x + b.right * s, p.y + b.top * s, p.y + b.bottom * s];
  if (top >= SAFE.top && bottom <= SAFE.bottom && left >= SAFE.left && right <= SAFE.right) return null;
  return `${p.obj.id} at x=${p.x} y=${p.y} spans x ${Math.round(left)}..${Math.round(right)}, y ${Math.round(top)}..${Math.round(bottom)}; ` +
    `safe zone is x ${SAFE.left}..${SAFE.right}, y ${SAFE.top}..${SAFE.bottom}`;
};
