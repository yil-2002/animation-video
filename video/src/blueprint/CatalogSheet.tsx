// Contact sheet of the catalog: every prop as a drawing and as a solid object, with its manifest box (dashed).
//   npx remotion still src/blueprint/index.tsx CatalogSheet out/catalog.png
import React from "react";
import { AbsoluteFill } from "remotion";
import { Item } from "./catalog/shapes";
import { boxOf, type ObjectId } from "./catalog/boxes.ts";
import { C } from "./engine";
import manifest from "./manifest.json";

const IDS = Object.entries(manifest.objects).filter(([, o]) => o.kind === "prop" && (o as { tags?: string[] }).tags).map(([k]) => k as ObjectId);
const CELL = { w: 400, h: 390 };
export const SHEET = { w: CELL.w * 6, h: CELL.h * Math.ceil(IDS.length / 3) + 40 };

export const CatalogSheet: React.FC = () => (
  <AbsoluteFill style={{ background: C.emerald }}>
    <svg width={SHEET.w} height={SHEET.h}>
      {IDS.map((id, i) =>
        [0, 1].map((solid) => {
          const x = ((i % 3) * 2 + solid) * CELL.w + CELL.w / 2;
          const y = Math.floor(i / 3) * CELL.h + CELL.h - 40;
          const b = boxOf({ id });
          return (
            <g key={`${id}${solid}`}>
              <rect x={x + b.left} y={y + b.top} width={b.right - b.left} height={b.bottom - b.top} fill="none" stroke="#E5A56B" strokeOpacity={0.35} strokeDasharray="6 6" />
              <Item p={{ obj: { id }, x, y, s: 1 }} draw={1} solid={solid} />
              <text x={x} y={y + 30} textAnchor="middle" fill="#F4E3C1" fontSize={22} fontFamily="sans-serif">{`${id}${solid ? "" : " (chizma)"}`}</text>
            </g>
          );
        }),
      )}
    </svg>
  </AbsoluteFill>
);
