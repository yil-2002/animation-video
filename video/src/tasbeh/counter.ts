import { random } from "remotion";
import { PALETTES } from "./themes";
import { countAt, FPS, type Theme } from "./timeline";

export const RING = { x: 540, y: 1425, r: 128 };

let lens: HTMLCanvasElement | null = null;

/** Frosted glass: the pixels under the ring, shrunk and stretched back (a cheap, GPU-friendly blur). */
const glass = (ctx: CanvasRenderingContext2D) => {
  const { x, y, r } = RING;
  const size = r * 2;
  lens ??= document.createElement("canvas");
  lens.width = lens.height = 24;
  const small = lens.getContext("2d")!;
  small.drawImage(ctx.canvas, x - r, y - r, size, size, 0, 0, 24, 24);
  ctx.save();
  ctx.beginPath();
  ctx.arc(x, y, r, 0, Math.PI * 2);
  ctx.clip();
  ctx.imageSmoothingQuality = "high";
  // magnified slightly, like a thick lens
  ctx.drawImage(lens, x - r * 1.08, y - r * 1.08, size * 1.08, size * 1.08);
  const tint = ctx.createLinearGradient(x, y - r, x, y + r);
  tint.addColorStop(0, "rgba(255,255,255,0.2)");
  tint.addColorStop(0.45, "rgba(255,255,255,0.04)");
  tint.addColorStop(1, "rgba(0,0,0,0.24)");
  ctx.fillStyle = tint;
  ctx.fillRect(x - r, y - r, size, size);
  ctx.restore();
  const rim = ctx.createLinearGradient(x - r, y - r, x + r, y + r);
  rim.addColorStop(0, "rgba(255,255,255,0.75)");
  rim.addColorStop(0.5, "rgba(255,255,255,0.1)");
  rim.addColorStop(1, "rgba(255,255,255,0.45)");
  ctx.strokeStyle = rim;
  ctx.lineWidth = 2.5;
  ctx.beginPath();
  ctx.arc(x, y, r, 0, Math.PI * 2);
  ctx.stroke();
};

export const drawCounter = (ctx: CanvasRenderingContext2D, theme: Theme, tickFrames: number[], frame: number) => {
  const { x, y, r } = RING;
  const total = tickFrames.length;
  const done = countAt(tickFrames, frame);
  const age = done ? (frame - tickFrames[done - 1]!) / FPS : 99;
  const accent = PALETTES[theme].accent;
  const complete = done === total ? age : -1;

  if (complete >= 0) {
    const swell = (1 - Math.exp(-3 * complete)) * (0.82 + 0.18 * Math.cos(complete * 3));
    const glow = ctx.createRadialGradient(x, y, r * 0.7, x, y, r * 2.7);
    glow.addColorStop(0, `rgba(${accent},${0.5 * swell})`);
    glow.addColorStop(1, `rgba(${accent},0)`);
    ctx.fillStyle = glow;
    ctx.fillRect(x - r * 2.8, y - r * 2.8, r * 5.6, r * 5.6);
  }
  glass(ctx);

  const eased = done ? done - 1 + (1 - Math.exp(-14 * age)) : 0;
  const arcR = r - 13;
  ctx.lineCap = "round";
  ctx.strokeStyle = "rgba(255,255,255,0.16)";
  ctx.lineWidth = 9;
  ctx.beginPath();
  ctx.arc(x, y, arcR, 0, Math.PI * 2);
  ctx.stroke();
  if (eased > 0) {
    const gold = ctx.createLinearGradient(x - r, y - r, x + r, y + r);
    gold.addColorStop(0, "#fff0b8");
    gold.addColorStop(0.5, `rgb(${accent})`);
    gold.addColorStop(1, "#c98a26");
    ctx.strokeStyle = gold;
    ctx.shadowColor = `rgba(${accent},0.9)`;
    ctx.shadowBlur = 16;
    ctx.beginPath();
    ctx.arc(x, y, arcR, -Math.PI / 2, -Math.PI / 2 + (Math.PI * 2 * eased) / total);
    ctx.stroke();
    ctx.shadowBlur = 0;
  }

  const bump = 1 + 0.12 * Math.exp(-9 * age);
  ctx.save();
  ctx.translate(x, y - 8);
  ctx.scale(bump, bump);
  ctx.textAlign = "center";
  ctx.textBaseline = "middle";
  ctx.fillStyle = "#fffaf0";
  ctx.shadowColor = "rgba(0,0,0,0.55)";
  ctx.shadowBlur = 10;
  ctx.font = `800 ${total > 99 ? 68 : 82}px TasbehInter`;
  ctx.fillText(String(done), 0, 0);
  ctx.restore();
  ctx.textAlign = "center";
  ctx.textBaseline = "middle";
  ctx.font = "500 34px TasbehInter";
  ctx.fillStyle = "rgba(255,246,225,0.78)";
  ctx.fillText(`/ ${total}`, x, y + 52);
  ctx.textBaseline = "alphabetic";

  if (complete >= 0) {
    for (let i = 0; i < 90; i++) {
      const delay = random(`pd${i}`) * 0.35;
      const t = complete - delay;
      if (t <= 0) continue;
      const angle = random(`pa${i}`) * Math.PI * 2;
      const reach = (40 + random(`pr${i}`) * 190) * (1 - Math.exp(-2 * t));
      const px = x + Math.cos(angle) * (r + reach);
      const py = y + Math.sin(angle) * (r + reach) - 46 * t * t * random(`pu${i}`);
      const alpha = Math.max(0, 1 - t / 2.2) * (0.6 + 0.4 * Math.sin(t * 9 + i));
      ctx.fillStyle = `rgba(255,${205 + Math.round(random(`pg${i}`) * 45)},120,${alpha})`;
      ctx.beginPath();
      ctx.arc(px, py, 1.5 + random(`ps${i}`) * 3.5, 0, Math.PI * 2);
      ctx.fill();
    }
  }
};
