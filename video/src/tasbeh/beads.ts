import { random } from "remotion";
import { PALETTES } from "./themes";
import { countAt, FPS, strandAt, type Theme, WIDTH } from "./timeline";

const SPRITE = 256;
const R = 112; // sphere radius inside the sprite
export const CENTER = { x: 540, y: 1085 };

/** Amber spheres with fixed lighting, rendered once. */
export const buildBeadSprites = (theme: Theme): HTMLCanvasElement[] =>
  Array.from({ length: 6 }, (_, v) => {
    const c = document.createElement("canvas");
    c.width = c.height = SPRITE;
    const ctx = c.getContext("2d")!;
    const m = SPRITE / 2;
    ctx.beginPath();
    ctx.arc(m, m, R, 0, Math.PI * 2);
    ctx.clip();
    const body = ctx.createRadialGradient(m - 38, m - 46, 8, m, m, R * 1.08);
    body.addColorStop(0, "#ffe7a8");
    body.addColorStop(0.24, v % 2 ? "#f2a532" : "#eb9a2b");
    body.addColorStop(0.62, v % 3 ? "#a3500f" : "#8f450e");
    body.addColorStop(1, "#2b1003");
    ctx.fillStyle = body;
    ctx.fillRect(0, 0, SPRITE, SPRITE);
    // light passing through the resin gathers opposite the highlight
    const inner = ctx.createRadialGradient(m + 34, m + 50, 4, m + 34, m + 50, 78);
    inner.addColorStop(0, "rgba(255,196,64,0.85)");
    inner.addColorStop(1, "rgba(255,170,40,0)");
    ctx.fillStyle = inner;
    ctx.fillRect(0, 0, SPRITE, SPRITE);
    for (let i = 0; i < 38; i++) {
      ctx.fillStyle = `rgba(${i % 3 ? "70,28,4" : "255,214,130"},${0.08 + random(`ia${v}-${i}`) * 0.2})`;
      ctx.beginPath();
      ctx.ellipse(
        m + (random(`ix${v}-${i}`) - 0.5) * R * 1.7,
        m + (random(`iy${v}-${i}`) - 0.5) * R * 1.7,
        1 + random(`iw${v}-${i}`) * 9,
        1 + random(`ih${v}-${i}`) * 3,
        random(`ir${v}-${i}`) * Math.PI,
        0,
        Math.PI * 2,
      );
      ctx.fill();
    }
    const spec = ctx.createRadialGradient(m - 42, m - 52, 0, m - 42, m - 52, 34);
    spec.addColorStop(0, "rgba(255,255,255,0.95)");
    spec.addColorStop(0.35, "rgba(255,250,225,0.55)");
    spec.addColorStop(1, "rgba(255,255,255,0)");
    ctx.fillStyle = spec;
    ctx.fillRect(0, 0, SPRITE, SPRITE);
    // reflected scene light along the lower rim
    ctx.strokeStyle = `rgba(${PALETTES[theme].glow},0.38)`;
    ctx.lineWidth = 7;
    ctx.beginPath();
    ctx.arc(m, m, R - 5, 0.12 * Math.PI, 0.72 * Math.PI);
    ctx.stroke();
    return c;
  });

const slotPoint = (slot: number) => {
  const spread = Math.sign(slot) * Math.min(1, Math.abs(slot)) * 26; // the current bead stands alone
  return { x: CENTER.x + slot * 112 + spread, y: CENTER.y - 10.5 * slot * slot };
};

const radiusAt = (slot: number) => 50 + 17 * Math.max(0, 1 - Math.abs(slot)) - Math.min(6, Math.abs(slot));

const thread = (ctx: CanvasRenderingContext2D, path: () => void) => {
  for (const [color, width] of [["rgba(40,18,4,0.8)", 9], ["#c99a4a", 5], ["rgba(255,232,180,0.7)", 1.5]] as const) {
    ctx.strokeStyle = color;
    ctx.lineWidth = width;
    ctx.beginPath();
    path();
    ctx.stroke();
  }
};

const bead = (ctx: CanvasRenderingContext2D, sprite: HTMLCanvasElement, x: number, y: number, r: number, stretch = 1) => {
  const shadow = ctx.createRadialGradient(x, y + r * 0.35, r * 0.3, x, y + r * 0.35, r * 1.6);
  shadow.addColorStop(0, "rgba(0,0,0,0.42)");
  shadow.addColorStop(1, "rgba(0,0,0,0)");
  ctx.fillStyle = shadow;
  ctx.fillRect(x - r * 1.7, y - r * 1.4, r * 3.4, r * 3.4);
  const size = (r * SPRITE) / R;
  ctx.drawImage(sprite, x - size / 2, y - (size * stretch) / 2, size, size * stretch);
};

/** Pendulum angle: a slow sway plus a damped kick from every tick. */
const swayAt = (tickFrames: number[], frame: number) => {
  let angle = 0.035 * Math.sin((frame / FPS) * 1.7);
  const done = countAt(tickFrames, frame);
  for (let i = Math.max(0, done - 6); i < done; i++) {
    const t = (frame - tickFrames[i]!) / FPS;
    angle += 0.085 * Math.exp(-1.5 * t) * Math.sin(5.4 * t);
  }
  return angle;
};

const drawImama = (ctx: CanvasRenderingContext2D, sprite: HTMLCanvasElement, tickFrames: number[], frame: number) => {
  const sway = swayAt(tickFrames, frame);
  const anchor = { x: 905, y: 1215 };
  thread(ctx, () => {
    ctx.moveTo(WIDTH + 20, 870);
    ctx.bezierCurveTo(1010, 1010, 925, 1080, anchor.x, anchor.y);
  });
  ctx.save();
  ctx.translate(anchor.x, anchor.y);
  ctx.rotate(sway);
  bead(ctx, sprite, 0, 52, 34, 1.65); // imama: the long leader bead
  bead(ctx, sprite, 0, 122, 17);
  ctx.translate(0, 138);
  ctx.rotate(sway * 1.4); // the tassel lags further than the imama
  const cap = ctx.createLinearGradient(-22, 0, 22, 0);
  cap.addColorStop(0, "#7a5418");
  cap.addColorStop(0.45, "#ffe29a");
  cap.addColorStop(1, "#8a601d");
  ctx.fillStyle = cap;
  ctx.beginPath();
  ctx.moveTo(-12, 0);
  ctx.lineTo(12, 0);
  ctx.lineTo(24, 34);
  ctx.lineTo(-24, 34);
  ctx.fill();
  ctx.lineCap = "round";
  for (let i = 0; i < 34; i++) {
    const k = i / 33 - 0.5;
    const wave = Math.sin((frame / FPS) * 2.2 + i * 0.5) * 3 + sway * 90;
    ctx.strokeStyle = i % 3 === 0 ? "rgba(255,222,150,0.95)" : "rgba(196,142,56,0.9)";
    ctx.lineWidth = 2.2;
    ctx.beginPath();
    ctx.moveTo(k * 40, 32);
    ctx.quadraticCurveTo(k * 56 + wave * 0.4, 90, k * 70 + wave, 148 + random(`len${i}`) * 22);
    ctx.stroke();
  }
  ctx.restore();
};

export const drawStrand = (
  ctx: CanvasRenderingContext2D,
  sprites: HTMLCanvasElement[],
  theme: Theme,
  tickFrames: number[],
  frame: number,
) => {
  const accent = PALETTES[theme].accent;
  const position = strandAt(tickFrames, frame);
  const done = countAt(tickFrames, frame);
  const age = done ? (frame - tickFrames[done - 1]!) / FPS : 99;

  drawImama(ctx, sprites[0]!, tickFrames, frame);

  const glow = ctx.createRadialGradient(CENTER.x, CENTER.y, 20, CENTER.x, CENTER.y, 190);
  glow.addColorStop(0, `rgba(${accent},${0.2 + 0.28 * Math.exp(-5 * age)})`);
  glow.addColorStop(1, `rgba(${accent},0)`);
  ctx.fillStyle = glow;
  ctx.fillRect(CENTER.x - 200, CENTER.y - 200, 400, 400);

  thread(ctx, () => {
    for (let s = -6; s <= 6.01; s += 0.25) {
      const p = slotPoint(s);
      if (s === -6) ctx.moveTo(p.x, p.y);
      else ctx.lineTo(p.x, p.y);
    }
  });

  const first = Math.floor(position) - 5;
  const order = Array.from({ length: 12 }, (_, i) => first + i).sort((a, b) => Math.abs(b - position) - Math.abs(a - position));
  for (const k of order) {
    const slot = k - position;
    const p = slotPoint(slot);
    const sprite = sprites[((k % sprites.length) + sprites.length) % sprites.length]!;
    bead(ctx, sprite, p.x, p.y, radiusAt(slot));
  }

  if (age < 0.75) {
    const k = age / 0.75;
    const ease = 1 - (1 - k) ** 3;
    ctx.strokeStyle = `rgba(${accent},${0.85 * (1 - k)})`;
    ctx.lineWidth = 6 * (1 - k) + 1;
    ctx.beginPath();
    ctx.arc(CENTER.x, CENTER.y, 70 + ease * 105, 0, Math.PI * 2);
    ctx.stroke();
    ctx.font = "800 52px TasbehInter";
    ctx.textAlign = "center";
    ctx.shadowColor = `rgba(${accent},0.9)`;
    ctx.shadowBlur = 18;
    ctx.fillStyle = `rgba(255,240,205,${Math.min(1, age * 14) * (1 - k * k)})`;
    ctx.fillText("+1", CENTER.x, CENTER.y - 108 - ease * 78);
    ctx.shadowBlur = 0;
  }
};
