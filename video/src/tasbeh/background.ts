import { random } from "remotion";
import { PALETTES } from "./themes";
import { FPS, HEIGHT, WIDTH, type Theme } from "./timeline";

export const HORIZON = 1180;
const MOON = { x: 812, y: 745, r: 66 };

const makeCanvas = (w: number, h: number) => {
  const c = document.createElement("canvas");
  c.width = w;
  c.height = h;
  return c;
};

const glowAt = (ctx: CanvasRenderingContext2D, x: number, y: number, r: number, rgb: string, alpha: number) => {
  const g = ctx.createRadialGradient(x, y, 0, x, y, r);
  g.addColorStop(0, `rgba(${rgb},${alpha})`);
  g.addColorStop(0.35, `rgba(${rgb},${alpha * 0.35})`);
  g.addColorStop(1, `rgba(${rgb},0)`);
  ctx.fillStyle = g;
  ctx.fillRect(x - r, y - r, r * 2, r * 2);
};

const ridge = (ctx: CanvasRenderingContext2D, seed: string, base: number, height: number, color: string) => {
  ctx.beginPath();
  ctx.moveTo(0, HEIGHT);
  for (let i = 0; i <= 12; i++) {
    const x = (i * WIDTH) / 12;
    const y = base - height * (0.25 + 0.75 * random(`${seed}-${i}`)) * (0.45 + Math.abs(i - 6) / 11);
    ctx.lineTo(x, y);
  }
  ctx.lineTo(WIDTH, HEIGHT);
  ctx.closePath();
  ctx.fillStyle = color;
  ctx.fill();
};

const arch = (ctx: CanvasRenderingContext2D, half: number, top: number, spring: number) => {
  const cx = WIDTH / 2;
  ctx.beginPath();
  ctx.moveTo(cx - half, HEIGHT);
  ctx.lineTo(cx - half, spring);
  ctx.bezierCurveTo(cx - half, spring - (spring - top) * 0.62, cx - half * 0.28, top + 70, cx, top);
  ctx.bezierCurveTo(cx + half * 0.28, top + 70, cx + half, spring - (spring - top) * 0.62, cx + half, spring);
  ctx.lineTo(cx + half, HEIGHT);
};

/** Everything that never moves, drawn once per renderer tab. */
export const buildBackdrop = (theme: Theme): HTMLCanvasElement => {
  const p = PALETTES[theme];
  const canvas = makeCanvas(WIDTH, HEIGHT);
  const ctx = canvas.getContext("2d")!;
  const sky = ctx.createLinearGradient(0, 0, 0, HEIGHT);
  p.sky.forEach(([stop, color]) => sky.addColorStop(stop, color));
  ctx.fillStyle = sky;
  ctx.fillRect(0, 0, WIDTH, HEIGHT);

  if (theme === "rainy_night") {
    glowAt(ctx, MOON.x, MOON.y, 520, p.glow, 0.34);
    glowAt(ctx, MOON.x, MOON.y, 150, p.glow, 0.6);
    const disc = ctx.createRadialGradient(MOON.x - 20, MOON.y - 22, 6, MOON.x, MOON.y, MOON.r);
    disc.addColorStop(0, "#ffffff");
    disc.addColorStop(1, `rgb(${p.glow})`);
    ctx.fillStyle = disc;
    ctx.beginPath();
    ctx.arc(MOON.x, MOON.y, MOON.r, 0, Math.PI * 2);
    ctx.fill();
    for (let i = 0; i < 9; i++) {
      ctx.fillStyle = "rgba(60,110,100,0.13)";
      ctx.beginPath();
      ctx.arc(MOON.x + (random(`cx${i}`) - 0.5) * 90, MOON.y + (random(`cy${i}`) - 0.5) * 90, 4 + random(`cr${i}`) * 12, 0, Math.PI * 2);
      ctx.fill();
    }
    ridge(ctx, "far", HORIZON, 120, "#06231f");
    ridge(ctx, "near", HORIZON + 4, 66, "#031715");
  }
  if (theme === "starry_night") {
    // crescent: a disc with a second disc cut out of it, on its own layer
    const moon = makeCanvas(160, 160);
    const m = moon.getContext("2d")!;
    m.fillStyle = `rgb(${p.glow})`;
    m.beginPath();
    m.arc(80, 80, 58, 0, Math.PI * 2);
    m.fill();
    m.globalCompositeOperation = "destination-out";
    m.beginPath();
    m.arc(108, 64, 54, 0, Math.PI * 2);
    m.fill();
    glowAt(ctx, 878, 835, 300, p.glow, 0.24);
    ctx.drawImage(moon, 798, 755);
  }
  if (theme === "starry_night") {
    glowAt(ctx, 260, 900, 600, "110,90,200", 0.22);
    ridge(ctx, "dune-a", 1330, 140, "#0a0d2a");
    ridge(ctx, "dune-b", 1520, 110, "#060820");
  }
  if (theme === "fajr_dawn") {
    glowAt(ctx, 540, HORIZON, 700, p.glow, 0.75);
    ridge(ctx, "fajr-a", HORIZON, 210, "rgba(74,48,92,0.85)");
    glowAt(ctx, 292, HORIZON - 60, 280, "255,226,180", 0.8);
    ctx.fillStyle = "#fff0d6";
    ctx.beginPath();
    ctx.arc(292, HORIZON - 52, 78, 0, Math.PI * 2);
    ctx.fill();
    ridge(ctx, "fajr-b", HORIZON + 4, 115, "#2c2048");
  }
  if (theme === "warm_mihrab") {
    glowAt(ctx, 540, 760, 760, p.glow, 0.38);
    // eight-point star lattice on the wall
    ctx.strokeStyle = "rgba(255,200,130,0.07)";
    ctx.lineWidth = 2;
    for (let y = 60; y < HEIGHT; y += 150) {
      for (let x = ((y / 150) % 2 | 0) * 75; x < WIDTH + 75; x += 150) {
        for (const turn of [0, Math.PI / 4]) {
          ctx.save();
          ctx.translate(x, y);
          ctx.rotate(turn);
          ctx.strokeRect(-36, -36, 72, 72);
          ctx.restore();
        }
      }
    }
    for (const [half, top, alpha] of [[505, 130, 0.5], [470, 185, 0.28], [440, 235, 0.16]] as const) {
      arch(ctx, half, top, 760);
      ctx.strokeStyle = `rgba(255,205,130,${alpha})`;
      ctx.lineWidth = 5;
      ctx.stroke();
    }
    arch(ctx, 440, 235, 760);
    const niche = ctx.createRadialGradient(540, 720, 60, 540, 900, 820);
    niche.addColorStop(0, "rgba(120,62,24,0.55)");
    niche.addColorStop(1, "rgba(12,5,2,0.7)");
    ctx.fillStyle = niche;
    ctx.fill();
  }

  const vignette = ctx.createRadialGradient(540, 900, 500, 540, 960, 1250);
  vignette.addColorStop(0, "rgba(0,0,0,0)");
  vignette.addColorStop(1, "rgba(0,0,0,0.5)");
  ctx.fillStyle = vignette;
  ctx.fillRect(0, 0, WIDTH, HEIGHT);

  // static grain hides banding in the dark gradients without costing bitrate on every frame
  const grain = makeCanvas(270, 480);
  const gctx = grain.getContext("2d")!;
  const data = gctx.createImageData(270, 480);
  for (let i = 0; i < data.data.length; i += 4) {
    const v = random(`g${i}`) > 0.5 ? 255 : 0;
    data.data.set([v, v, v, 5], i);
  }
  gctx.putImageData(data, 0, 0);
  ctx.drawImage(grain, 0, 0, WIDTH, HEIGHT);
  return canvas;
};

const drawWater = (ctx: CanvasRenderingContext2D, backdrop: HTMLCanvasElement, theme: Theme, t: number) => {
  const p = PALETTES[theme];
  const depth = HEIGHT - HORIZON;
  // mirrored sky in thin slices, each pushed sideways by two waves
  for (let y = 0; y < depth; y += 5) {
    const k = y / depth;
    const dx = Math.sin(y * 0.11 + t * 2.1) * (1 + k * 12) + Math.sin(y * 0.037 - t * 1.3) * (k * 16);
    ctx.drawImage(backdrop, 0, Math.max(0, HORIZON - 6 - y * 1.05), WIDTH, 6, dx - 14, HORIZON + y, WIDTH + 28, 5);
  }
  const shade = ctx.createLinearGradient(0, HORIZON, 0, HEIGHT);
  shade.addColorStop(0, "rgba(0,8,10,0.28)");
  shade.addColorStop(1, "rgba(0,4,6,0.82)");
  ctx.fillStyle = shade;
  ctx.fillRect(0, HORIZON, WIDTH, depth);

  // broken glitter path of the light source
  const lx = theme === "fajr_dawn" ? 292 : MOON.x;
  ctx.lineCap = "round";
  for (let i = 0; i < 46; i++) {
    const k = i / 46;
    const y = HORIZON + 8 + k * k * 620 + k * 60;
    const wobble = Math.sin(t * (1.6 + random(`ws${i}`)) + i * 1.7);
    const half = (14 + k * 74) * (0.35 + 0.65 * Math.abs(Math.sin(t * 1.1 + i * 2.3)));
    ctx.strokeStyle = `rgba(${p.glow},${(0.55 - k * 0.42) * (0.55 + 0.45 * wobble)})`;
    ctx.lineWidth = 2 + k * 3;
    ctx.beginPath();
    const shift = wobble * 24 * k + (random(`wx${i}`) - 0.5) * 60 * k;
    ctx.moveTo(lx - half + shift, y);
    ctx.lineTo(lx + half + shift, y);
    ctx.stroke();
  }
};

const drawRipples = (ctx: CanvasRenderingContext2D, rgb: string, t: number) => {
  for (let i = 0; i < 34; i++) {
    const period = 1.5 + random(`rp${i}`) * 1.4;
    const cycle = Math.floor(t / period + random(`ro${i}`));
    const age = (t / period + random(`ro${i}`)) % 1;
    const k = random(`ry${i}-${cycle}`);
    const x = random(`rx${i}-${cycle}`) * WIDTH;
    const y = HORIZON + 20 + k * (HEIGHT - HORIZON - 60);
    const r = (8 + age * 74) * (0.45 + k);
    ctx.strokeStyle = `rgba(${rgb},${0.34 * (1 - age) ** 2})`;
    ctx.lineWidth = 2;
    for (const scale of [1, 0.55]) {
      ctx.beginPath();
      ctx.ellipse(x, y, r * scale, r * scale * 0.24, 0, 0, Math.PI * 2);
      ctx.stroke();
    }
  }
};

const drawRain = (ctx: CanvasRenderingContext2D, t: number) => {
  const layers = [
    { n: 210, speed: 1100, len: 30, width: 1, alpha: 0.16 },
    { n: 120, speed: 1500, len: 52, width: 1.6, alpha: 0.24 },
    { n: 36, speed: 2100, len: 90, width: 2.4, alpha: 0.2 },
  ];
  const slant = -0.2;
  ctx.lineCap = "round";
  layers.forEach((l, li) => {
    ctx.strokeStyle = `rgba(200,232,226,${l.alpha})`;
    ctx.lineWidth = l.width;
    ctx.beginPath();
    for (let i = 0; i < l.n; i++) {
      const span = HEIGHT + 200;
      const y = ((random(`y${li}-${i}`) * span + t * l.speed) % span) - 100;
      const x = ((random(`x${li}-${i}`) * 1500 + y * slant) % 1500) - 100;
      ctx.moveTo(x, y);
      ctx.lineTo(x + l.len * slant, y + l.len);
    }
    ctx.stroke();
  });
};

export const drawAtmosphere = (ctx: CanvasRenderingContext2D, backdrop: HTMLCanvasElement, theme: Theme, frame: number) => {
  const t = frame / FPS;
  const p = PALETTES[theme];
  ctx.drawImage(backdrop, 0, 0);

  if (theme === "starry_night" || theme === "rainy_night" || theme === "fajr_dawn") {
    const count = theme === "starry_night" ? 230 : theme === "rainy_night" ? 40 : 60;
    for (let i = 0; i < count; i++) {
      const twinkle = 0.45 + 0.55 * Math.sin(t * (0.8 + random(`ts${i}`) * 2.4) + i);
      const y = random(`sy${i}`) * (theme === "fajr_dawn" ? 600 : 1050);
      ctx.fillStyle = `rgba(235,242,255,${twinkle * (theme === "starry_night" ? 0.9 : 0.4)})`;
      ctx.beginPath();
      ctx.arc(random(`sx${i}`) * WIDTH, y, 0.8 + random(`sr${i}`) ** 3 * 2.6, 0, Math.PI * 2);
      ctx.fill();
    }
  }
  if (theme === "starry_night") {
    const age = (t % 9) - 3;
    if (age > 0 && age < 0.9) {
      const x = 180 + age * 640;
      const y = 180 + age * 250;
      const trail = ctx.createLinearGradient(x - 150, y - 58, x, y);
      trail.addColorStop(0, "rgba(255,255,255,0)");
      trail.addColorStop(1, `rgba(255,255,255,${0.8 * Math.sin((age / 0.9) * Math.PI)})`);
      ctx.strokeStyle = trail;
      ctx.lineWidth = 2.5;
      ctx.beginPath();
      ctx.moveTo(x - 150, y - 58);
      ctx.lineTo(x, y);
      ctx.stroke();
    }
  }
  if (p.water) drawWater(ctx, backdrop, theme, t);
  if (p.rain) {
    drawRipples(ctx, p.glow, t);
    drawRain(ctx, t);
  }
  if (theme === "fajr_dawn") {
    for (let i = 0; i < 4; i++) glowAt(ctx, ((i * 380 + t * (9 + i * 3)) % 1500) - 200, HORIZON - 20 + i * 34, 260, "255,225,205", 0.13);
  }
  if (theme === "warm_mihrab") {
    for (const [x, phase] of [[150, 0], [930, 2.2]] as const) {
      const flicker = 1 + 0.06 * Math.sin(t * 7 + phase) + 0.04 * Math.sin(t * 13 + phase * 3);
      ctx.strokeStyle = "rgba(255,205,130,0.5)";
      ctx.lineWidth = 2;
      ctx.beginPath();
      ctx.moveTo(x, 0);
      ctx.lineTo(x, 640);
      ctx.stroke();
      glowAt(ctx, x, 690, 260 * flicker, "255,170,80", 0.55);
      ctx.fillStyle = "rgba(255,214,150,0.9)";
      ctx.beginPath();
      ctx.moveTo(x, 636);
      ctx.quadraticCurveTo(x + 40, 680, x + 20, 735);
      ctx.lineTo(x - 20, 735);
      ctx.quadraticCurveTo(x - 40, 680, x, 636);
      ctx.fill();
    }
    for (let i = 0; i < 70; i++) {
      const y = (random(`dy${i}`) * 1500 - t * (8 + random(`dv${i}`) * 16) + 3000) % 1500 + 150;
      const x = random(`dx${i}`) * WIDTH + Math.sin(t * 0.6 + i) * 22;
      ctx.fillStyle = `rgba(255,214,150,${0.12 + 0.2 * random(`da${i}`)})`;
      ctx.beginPath();
      ctx.arc(x, y, 1 + random(`dr${i}`) * 2.4, 0, Math.PI * 2);
      ctx.fill();
    }
  }
};
