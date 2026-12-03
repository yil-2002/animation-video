// Universal objects: any lecture theme can be told with them. Anchor = bottom centre (y negative upwards).
// One path = one subpath (the line drawing follows it). Boxes and meanings: manifest.json.
import type { Shape } from "../BlueprintPath";
import { ellipse, line, poly, rect } from "../engine.ts";

const GOLD = "#F2C97D";
const BRASS = "#C98F45";
const BRONZE = "#8A6234";
const WARM = "#E5A56B";
const PAPER = "#F7EDD6";
const SHADE = "#B9A585";
const EMERALD = "#2F7A6C";
const DEEP = "#1F5B50";
const LEAF = "#4FA38E";
const WOOD = "#7A5533";
const WOOD_LIGHT = "#A87C4E";
const WOOD_DARK = "#4A3220";
const RUST = "#8C4A3C";

const stroke = (d: string, color: string, width: number): Shape => ({ d, fill: "none", stroke: color, strokeWidth: width });

const OPEN_BOOK: Shape[] = [
  { d: "M -150 -14 L -150 -140 Q -76 -168 0 -132 Q 76 -168 150 -140 L 150 -14 Q 76 -36 0 0 Q -76 -36 -150 -14 Z", fill: DEEP },
  { d: "M -136 -30 L -136 -146 Q -70 -166 -4 -132 L -4 -18 Q -70 -46 -136 -30 Z", fill: PAPER },
  { d: "M 136 -30 L 136 -146 Q 70 -166 4 -132 L 4 -18 Q 70 -46 136 -30 Z", fill: PAPER },
  stroke("M -114 -118 Q -70 -128 -26 -108", SHADE, 5),
  stroke("M -114 -92 Q -70 -102 -26 -82", SHADE, 5),
  stroke("M -114 -66 Q -70 -76 -26 -56", SHADE, 5),
  stroke("M 26 -108 Q 70 -128 114 -118", SHADE, 5),
  stroke("M 26 -82 Q 70 -102 114 -92", SHADE, 5),
  stroke("M 26 -56 Q 70 -76 114 -66", SHADE, 5),
  { d: "M 8 -132 L 24 -140 L 24 -58 L 16 -72 L 8 -58 Z", fill: WARM },
];

const COMPASS: Shape[] = [
  stroke(ellipse(0, -254, 18, 16), BRASS, 9),
  { d: ellipse(0, -120, 120, 120), fill: BRASS },
  { d: ellipse(0, -120, 98, 98), fill: PAPER, stroke: BRONZE, strokeWidth: 4 },
  stroke(line([0, -214], [0, -198]), BRONZE, 6),
  stroke(line([0, -42], [0, -26]), BRONZE, 6),
  stroke(line([-94, -120], [-78, -120]), BRONZE, 6),
  stroke(line([78, -120], [94, -120]), BRONZE, 6),
  { d: poly([0, -196], [22, -120], [-22, -120]), fill: RUST },
  { d: poly([0, -44], [22, -120], [-22, -120]), fill: EMERALD },
  { d: ellipse(0, -120, 13, 13), fill: GOLD, stroke: BRONZE, strokeWidth: 3 },
];

const HEART = "M 0 -18 C -60 -62 -140 -118 -140 -188 C -140 -238 -102 -264 -66 -264 C -36 -264 -12 -246 0 -218 C 12 -246 36 -264 66 -264 C 102 -264 140 -238 140 -188 C 140 -118 60 -62 0 -18 Z";
const HEART_VESSEL: Shape[] = [
  { d: rect(-52, -20, 104, 20, 6), fill: BRONZE },
  { d: HEART, fill: DEEP, stroke: GOLD, strokeWidth: 6 },
  { d: "M 0 -74 C -34 -100 -82 -134 -82 -176 C -82 -206 -60 -220 -40 -220 C -22 -220 -8 -208 0 -190 C 8 -208 22 -220 40 -220 C 60 -220 82 -206 82 -176 C 82 -134 34 -100 0 -74 Z", fill: BRASS },
  { d: "M 0 -104 C -18 -118 -44 -138 -44 -164 C -44 -182 -32 -190 -22 -190 C -12 -190 -4 -182 0 -172 C 4 -182 12 -190 22 -190 C 32 -190 44 -182 44 -164 C 44 -138 18 -118 0 -104 Z", fill: GOLD },
  stroke("M -112 -206 Q -104 -236 -76 -242", PAPER, 7),
];

const SHIELD: Shape[] = [
  { d: "M 0 0 C -80 -34 -128 -96 -128 -180 L -128 -246 Q -64 -246 0 -280 Q 64 -246 128 -246 L 128 -180 C 128 -96 80 -34 0 0 Z", fill: EMERALD, stroke: GOLD, strokeWidth: 6 },
  { d: "M 0 -28 C -60 -56 -100 -104 -100 -178 L -100 -224 Q -50 -228 0 -252 Q 50 -228 100 -224 L 100 -178 C 100 -104 60 -56 0 -28 Z", fill: DEEP, stroke: WARM, strokeWidth: 3 },
  { d: poly([0, -196], [48, -148], [0, -100], [-48, -148]), fill: GOLD },
  { d: poly([-34, -182], [34, -182], [34, -114], [-34, -114]), fill: BRASS },
  { d: ellipse(0, -148, 16, 16), fill: PAPER },
];

const HOURGLASS: Shape[] = [
  stroke(line([-84, -266], [-84, -26]), WOOD_LIGHT, 12),
  stroke(line([84, -266], [84, -26]), WOOD_LIGHT, 12),
  { d: "M -68 -266 C -68 -196 -12 -178 -12 -146 C -12 -114 -68 -96 -68 -26 L 68 -26 C 68 -96 12 -114 12 -146 C 12 -178 68 -196 68 -266 Z", fill: "#A9CBC1", stroke: PAPER, strokeWidth: 4 },
  { d: "M -48 -222 L 48 -222 C 36 -190 8 -176 0 -156 C -8 -176 -36 -190 -48 -222 Z", fill: GOLD },
  { d: "M -58 -28 C -42 -68 -14 -82 0 -94 C 14 -82 42 -68 58 -28 Z", fill: GOLD },
  stroke(line([0, -156], [0, -94]), GOLD, 5),
  { d: rect(-100, -290, 200, 26, 8), fill: WOOD },
  { d: rect(-100, -28, 200, 28, 8), fill: WOOD },
];

const STAIRS: Shape[] = [
  { d: poly([-150, 0], [-150, -56], [-75, -56], [-75, -112], [0, -112], [0, -168], [75, -168], [75, -224], [150, -224], [150, 0]), fill: WOOD },
  { d: rect(-150, -56, 75, 14, 3), fill: WOOD_LIGHT },
  { d: rect(-75, -112, 75, 14, 3), fill: WOOD_LIGHT },
  { d: rect(0, -168, 75, 14, 3), fill: BRASS },
  { d: rect(75, -224, 75, 14, 3), fill: GOLD },
  stroke(line([-75, -42], [-75, 0]), WOOD_DARK, 5),
  stroke(line([0, -98], [0, 0]), WOOD_DARK, 5),
  stroke(line([75, -154], [75, 0]), WOOD_DARK, 5),
  { d: poly([112, -292], [122, -272], [142, -262], [122, -252], [112, -232], [102, -252], [82, -262], [102, -272]), fill: GOLD },
];

const SEED_SPROUT: Shape[] = [
  { d: "M -118 0 C -100 -44 -52 -62 0 -62 C 52 -62 100 -44 118 0 Z", fill: "#5E3F24" },
  stroke("M 0 -58 C -4 -110 8 -150 2 -206", LEAF, 12),
  { d: "M 0 -132 C -38 -186 -98 -186 -122 -160 C -92 -120 -40 -110 0 -132 Z", fill: EMERALD },
  { d: "M 3 -186 C 28 -248 88 -262 122 -240 C 100 -196 48 -174 3 -186 Z", fill: LEAF },
  stroke("M -6 -136 Q -50 -158 -96 -158", LEAF, 4),
  stroke("M 10 -190 Q 52 -224 98 -234", PAPER, 4),
  { d: ellipse(0, -28, 22, 15), fill: GOLD },
];

const QUILL_SCROLL: Shape[] = [
  { d: poly([-130, -26], [-130, -186], [70, -186], [70, -26]), fill: PAPER },
  { d: rect(-150, -208, 240, 28, 14), fill: "#D9C7A0" },
  { d: rect(-150, -28, 240, 28, 14), fill: "#D9C7A0" },
  stroke(line([-104, -148], [30, -148]), SHADE, 6),
  stroke(line([-104, -116], [36, -116]), SHADE, 6),
  stroke(line([-104, -84], [2, -84]), SHADE, 6),
  { d: "M 36 -66 C 52 -164 94 -252 156 -288 C 170 -220 128 -128 36 -66 Z", fill: WARM, stroke: RUST, strokeWidth: 3 },
  stroke(line([22, -46], [142, -262]), WOOD_DARK, 5),
];

const CHEST: Shape[] = [
  { d: rect(-140, -130, 280, 130, 10), fill: WOOD },
  { d: "M -146 -128 C -146 -196 -100 -222 0 -222 C 100 -222 146 -196 146 -128 Z", fill: "#8F673F" },
  { d: rect(-106, -202, 22, 202, 4), fill: BRASS },
  { d: rect(84, -202, 22, 202, 4), fill: BRASS },
  { d: rect(-150, -140, 300, 22, 8), fill: BRONZE },
  { d: rect(-28, -134, 56, 60, 10), fill: GOLD, stroke: BRONZE, strokeWidth: 4 },
  { d: ellipse(0, -110, 9, 9), fill: WOOD_DARK },
  stroke(line([0, -104], [0, -90]), WOOD_DARK, 6),
];

const coins = (cx: number, n: number): Shape[] => [
  ...Array.from({ length: n }, (_, i): Shape => ({ d: rect(cx - 44, -22 * (i + 1), 88, 22, 9), fill: i % 2 ? BRASS : GOLD, stroke: BRONZE, strokeWidth: 3 })),
  { d: ellipse(cx, -22 * n, 44, 12), fill: GOLD, stroke: BRONZE, strokeWidth: 3 },
];
const COIN_STACK: Shape[] = [...coins(-94, 3), ...coins(0, 6), ...coins(94, 4)];

const MIRROR: Shape[] = [
  { d: poly([-76, 0], [76, 0], [46, -24], [-46, -24]), fill: WOOD },
  { d: rect(-13, -52, 26, 30, 4), fill: BRONZE },
  { d: ellipse(0, -172, 104, 126), fill: BRASS },
  { d: ellipse(0, -172, 82, 104), fill: "#9CC7BF", stroke: BRONZE, strokeWidth: 4 },
  stroke("M -52 -196 Q -42 -244 -6 -258", PAPER, 10),
  stroke("M -50 -160 Q -52 -170 -50 -180", PAPER, 10),
  { d: ellipse(0, -299, 12, 12), fill: GOLD },
];

const link = (cx: number, cy: number, flat: boolean): Shape => stroke(ellipse(cx, cy, flat ? 44 : 27, flat ? 27 : 42), "#9FA9A5", 15);
const CHAINS: Shape[] = [
  link(-112, -36, true),
  link(-68, -76, false),
  link(0, -104, true),
  link(68, -76, false),
  link(112, -36, true),
  stroke("M -22 -62 L -22 -84 C -22 -114 22 -114 22 -84 L 22 -62", "#C8CFCB", 12),
  { d: rect(-40, -66, 80, 66, 10), fill: BRASS, stroke: BRONZE, strokeWidth: 4 },
  { d: ellipse(0, -40, 9, 9), fill: WOOD_DARK },
  stroke(line([0, -34], [0, -18]), WOOD_DARK, 7),
];

const ARCH_GATE: Shape[] = [
  { d: "M -128 -8 L -128 -188 C -128 -250 -66 -276 0 -306 C 66 -276 128 -250 128 -188 L 128 -8 Z", fill: "#B98E5A" },
  { d: "M -88 -8 L -88 -178 C -88 -222 -46 -244 0 -266 C 46 -244 88 -222 88 -178 L 88 -8 Z", fill: "#FFE2A6" },
  { d: "M -88 -8 L -88 -178 C -88 -208 -70 -228 -42 -243 L -42 -24 Z", fill: WOOD, stroke: WOOD_DARK, strokeWidth: 4 },
  { d: "M 88 -8 L 88 -178 C 88 -208 70 -228 42 -243 L 42 -24 Z", fill: WOOD, stroke: WOOD_DARK, strokeWidth: 4 },
  { d: ellipse(-54, -112, 6, 6), fill: GOLD },
  { d: ellipse(54, -112, 6, 6), fill: GOLD },
  { d: rect(-142, -12, 284, 12, 4), fill: WOOD_DARK },
];

const DARK_CLOUD: Shape[] = [
  { d: "M -118 -62 C -168 -62 -172 -122 -122 -126 C -126 -180 -52 -196 -26 -156 C -2 -212 92 -200 94 -142 C 152 -152 172 -64 118 -62 Z", fill: "#3B4A55", stroke: "#7A8B96", strokeWidth: 4 },
  { d: "M -92 -74 C -118 -76 -116 -108 -86 -108 C -80 -140 -34 -142 -22 -112 C 0 -146 62 -138 62 -100 C 98 -106 112 -74 82 -74 Z", fill: "#2A3640" },
  stroke(line([-84, -48], [-100, -8]), "#7FA0B0", 8),
  stroke(line([-24, -48], [-40, -8]), "#7FA0B0", 8),
  stroke(line([36, -48], [20, -8]), "#7FA0B0", 8),
  stroke(line([96, -48], [80, -8]), "#7FA0B0", 8),
];

const BEADS = 22;
const TASBIH: Shape[] = [
  stroke(ellipse(0, -166, 96, 96), BRASS, 4),
  ...Array.from({ length: BEADS }, (_, i): Shape => {
    const a = Math.PI / 2 + ((i + 1) * 2 * Math.PI) / (BEADS + 1); // the gap at the bottom holds the tassel
    const r = (v: number) => Math.round(v * 10) / 10;
    return { d: ellipse(r(96 * Math.cos(a)), r(-166 + 96 * Math.sin(a)), 12, 12), fill: i % 7 === 6 ? GOLD : LEAF, stroke: DEEP, strokeWidth: 3 };
  }),
  { d: ellipse(0, -66, 16, 18), fill: GOLD, stroke: BRONZE, strokeWidth: 3 },
  stroke(line([0, -48], [-20, -4]), WARM, 6),
  stroke(line([0, -48], [0, -2]), WARM, 6),
  stroke(line([0, -48], [20, -4]), WARM, 6),
];

export const UNIVERSAL = {
  "open-book": OPEN_BOOK,
  compass: COMPASS,
  "heart-vessel": HEART_VESSEL,
  shield: SHIELD,
  hourglass: HOURGLASS,
  stairs: STAIRS,
  "seed-sprout": SEED_SPROUT,
  "quill-scroll": QUILL_SCROLL,
  chest: CHEST,
  "coin-stack": COIN_STACK,
  mirror: MIRROR,
  chains: CHAINS,
  "arch-gate": ARCH_GATE,
  "dark-cloud": DARK_CLOUD,
  tasbih: TASBIH,
};
