// The six Hybrid Bashar 2.5D scene templates. Each one = the scene's AI background (an empty place) + the hero
// cut-out + its own calm animation, driven only by the scene's JSON props (schema.ts sceneSchema).
import React from "react";
import { AbsoluteFill, Easing, Img, interpolate, interpolateColors, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { evolvePath } from "@remotion/paths";
import { noise2D } from "@remotion/noise";
import type { Scene, Template } from "../schema";
import { Background, Bokeh, clamp, ease, Glow, H, Hero, PALETTE, rnd, src, useProgress, W } from "./common";

const COLUMN = "bashar/props/p_column_fg.png";
const SAPLING = "bashar/props/p_sapling_fg.png";
const pose = (s: Scene, fallback: string) => s.pose || fallback;
const side = (s: Scene) => ((s.seed ?? 0) % 2 === 0 ? -1 : 1); // the hero stands left or right of centre

// 1) a wide calm place, the hero contemplating; strong 2.5D separation
const ParallaxContemplation: React.FC<{ s: Scene }> = ({ s }) => {
  const p = useProgress();
  const frame = useCurrentFrame();
  const glow = 0.35 + 0.15 * Math.sin(frame / 30);
  return (
    <AbsoluteFill>
      <Background file={s.bg} origin={side(s) < 0 ? "60% 50%" : "40% 50%"} />
      <Glow x={540} y={820} rx={520} ry={260} opacity={glow * (0.6 + 0.4 * p)} />
      {s.pose !== null ? (
        <Hero file={pose(s, "bashar/character/01_back_standing_fg.png")} x={540 + side(s) * 190} feetY={1835} height={720} extra={0.05} />
      ) : null}
      <Bokeh seed={`pc${s.seed}`} count={12} />
    </AbsoluteFill>
  );
};

// 2) columns fall onto the terrace with spring physics, each landing spreads a soft golden light
export const COLUMN_DELAYS = [18, 38, 58]; // frames into the scene (thud SFX on the landings, +6 frames)
const PillarsDrop: React.FC<{ s: Scene }> = ({ s }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const floor = Math.min(1500, Math.max(900, s.floorY ?? 1150));
  const colW = 116;
  const colH = Math.round((897 / 211) * colW);
  const xs = [270, 540, 810];
  return (
    <AbsoluteFill>
      <Background file={s.bg} />
      {xs.map((x, i) => {
        const d = COLUMN_DELAYS[i];
        const drop = spring({ frame: frame - d, fps, config: { damping: 11, mass: 0.9, stiffness: 140 } });
        const hit = interpolate(frame, [d + 5, d + 12, d + 75], [0, 1, 0.4], clamp);
        return (
          <React.Fragment key={x}>
            <Glow x={x} y={floor + 4} rx={250} ry={95} opacity={hit} />
            <Img
              src={src(COLUMN)}
              style={{
                position: "absolute", left: x - colW / 2, width: colW, height: colH,
                top: floor - colH + 10 - (1 - drop) * 1500,
                filter: `drop-shadow(0 0 ${16 * hit}px ${PALETTE.sand})`,
              }}
            />
          </React.Fragment>
        );
      })}
      {s.pose !== null ? (
        <Hero file={pose(s, "bashar/character/01_back_standing_fg.png")} x={540 + side(s) * 250} feetY={1850} height={640} extra={0.05} />
      ) : null}
      <Bokeh seed={`pd${s.seed}`} count={10} />
    </AbsoluteFill>
  );
};

// organic golden roots: cubic Bezier branches with natural bends, generated from the scene seed
const rootPaths = (seed: number, x0: number, y0: number, bottom: number) => {
  const out: { d: string; w: number; at: number; len: number }[] = [];
  const mains = 4;
  for (let r = 0; r < mains; r++) {
    let ang = (-62 + (124 * (r + 0.5)) / mains + (rnd(seed, r) - 0.5) * 18) * (Math.PI / 180); // from straight down
    let x = x0;
    let y = y0;
    let seg = (bottom - y0) / 3.6;
    let d = `M${x.toFixed(1)},${y.toFixed(1)}`;
    for (let k = 0; k < 4; k++) {
      ang += (rnd(seed, r * 10 + k) - 0.5) * 0.7;
      const nx = x + Math.sin(ang) * seg;
      const ny = Math.min(bottom, y + Math.cos(ang) * seg);
      const bend = (rnd(seed, r * 31 + k) - 0.5) * seg * 0.55; // sideways bend of this segment
      const c1x = x + Math.sin(ang) * seg * 0.33 + Math.cos(ang) * bend;
      const c1y = y + Math.cos(ang) * seg * 0.33 - Math.sin(ang) * bend * 0.3;
      const c2x = x + Math.sin(ang) * seg * 0.7 - Math.cos(ang) * bend * 0.6;
      const c2y = y + Math.cos(ang) * seg * 0.7;
      d += ` C${c1x.toFixed(1)},${c1y.toFixed(1)} ${c2x.toFixed(1)},${c2y.toFixed(1)} ${nx.toFixed(1)},${ny.toFixed(1)}`;
      if (k === 1 || k === 2) {  // a side rootlet from this joint
        const ba = ang + (rnd(seed, r * 7 + k) > 0.5 ? 1 : -1) * (0.6 + rnd(seed, r + k) * 0.4);
        const bl = seg * 0.7;
        const bx = nx + Math.sin(ba) * bl;
        const by = Math.min(bottom, ny + Math.cos(ba) * bl);
        out.push({
          d: `M${nx.toFixed(1)},${ny.toFixed(1)} C${(nx + Math.sin(ba) * bl * 0.4).toFixed(1)},${(ny + Math.cos(ba) * bl * 0.2).toFixed(1)} ${(bx - Math.sin(ba) * bl * 0.2).toFixed(1)},${(by - 12).toFixed(1)} ${bx.toFixed(1)},${by.toFixed(1)}`,
          w: 3.5, at: 40 + r * 10 + k * 22, len: 70,
        });
      }
      x = nx;
      y = ny;
      seg *= 0.82;
    }
    out.push({ d, w: 7 - r * 0.6, at: 24 + r * 10, len: 140 });
  }
  return out;
};

// 3) cross-section of the earth: glowing organic roots grow down, the sapling breaks through the ground line
const RootsGrowth: React.FC<{ s: Scene }> = ({ s }) => {
  const frame = useCurrentFrame();
  const gy = Math.min(1250, Math.max(650, s.groundY ?? 920));
  const seedY = gy + 34; // the seed sits a little inside the soil
  const roots = React.useMemo(() => rootPaths(s.seed ?? 1, 540, seedY + 6, Math.min(H - 220, gy + 760)), [s.seed, seedY, gy]);
  const grow = interpolate(frame, [20, 130], [0, 1], { ...clamp, easing: ease });
  const sh = 400;
  const sw = Math.round((316 / 557) * sh);
  const crack = interpolate(frame, [14, 34, 90], [0, 1, 0.35], clamp);
  return (
    <AbsoluteFill>
      <Background file={s.bg} zoom={0.03} origin="50% 45%" />
      <svg width={W} height={H} style={{ position: "absolute", inset: 0 }}>
        <defs>
          <filter id={`rg${s.seed}`}><feGaussianBlur stdDeviation="5" result="b" /><feMerge><feMergeNode in="b" /><feMergeNode in="SourceGraphic" /></feMerge></filter>
        </defs>
        {roots.map((r, i) => {
          const prog = interpolate(frame, [r.at, r.at + r.len], [0, 1], { ...clamp, easing: Easing.out(Easing.cubic) });
          if (prog <= 0) return null;
          const ev = evolvePath(prog, r.d);
          return (
            <path key={i} d={r.d} stroke={PALETTE.sand} strokeWidth={r.w} strokeLinecap="round" fill="none"
              strokeDasharray={ev.strokeDasharray} strokeDashoffset={ev.strokeDashoffset}
              filter={`url(#rg${s.seed})`} opacity={0.9} />
          );
        })}
      </svg>
      <Glow x={540} y={gy + 6} rx={180} ry={40} opacity={crack} />
      <Img
        src={src(SAPLING)}
        style={{
          position: "absolute", width: sw, height: sh, left: 540 - sw / 2, top: seedY + 20 - sh,
          transformOrigin: "50% 92%", transform: `scale(${0.4 + 0.6 * grow})`,
          clipPath: `inset(${(1 - grow) * 88}% 0 0 0)`, filter: `drop-shadow(0 0 10px ${PALETTE.gold}77)`,
        }}
      />
      {s.pose ? <Hero file={s.pose} x={540 + side(s) * 300} feetY={gy + 4} height={330} extra={0.03} shadow={0.4} /> : null}
      <Bokeh seed={`rg${s.seed}`} count={8} />
    </AbsoluteFill>
  );
};

// 4) a room: the sky behind the window passes from day to golden dusk to a starry night, the window light on the
// floor turns with it (angle + colour), the wall clock runs, the hero writes at his low table
const RoomTimeLapse: React.FC<{ s: Scene }> = ({ s }) => {
  const frame = useCurrentFrame();
  const { durationInFrames } = useVideoConfig();
  const p = interpolate(frame, [0, durationInFrames], [0, 1], clamp); // linear: the day passes evenly
  const [wx, wy, ww, wh] = s.window ?? [300, 420, 480, 620];
  const top = interpolateColors(p, [0, 0.45, 1], ["#9CC7C4", "#4A3E5E", "#071522"]);
  const low = interpolateColors(p, [0, 0.45, 1], ["#F2E3B8", PALETTE.gold, PALETTE.emerald]);
  const stars = interpolate(p, [0.55, 0.9], [0, 1], clamp);
  const sunY = interpolate(p, [0, 0.62], [wh * 0.25, wh + 70], clamp);
  const beamColor = interpolateColors(p, [0, 0.5, 0.75, 1], [PALETTE.sand, "#E39A6B", "#B9A4C8", "#AFC6DE"]);
  const beamSkew = interpolate(p, [0, 1], [-20, 16]);
  const beamOp = interpolate(p, [0, 0.5, 1], [0.5, 0.36, 0.24]);
  const cx = Math.min(W - 100, wx + ww + 140);
  const cy = Math.max(300, wy + 130);
  const minute = frame * 6; // one turn every 2 s: hours pass while he writes
  const hour = frame * 0.5;
  return (
    <AbsoluteFill style={{ backgroundColor: PALETTE.night }}>
      {s.window ? (
        <div style={{ position: "absolute", left: wx - 12, top: wy - 12, width: ww + 24, height: wh + 24, overflow: "hidden",
          background: `linear-gradient(${top}, ${low})` }}>
          <div style={{ position: "absolute", left: ww / 2 - 55, top: sunY - 55, width: 110, height: 110, borderRadius: "50%",
            opacity: 1 - stars, background: `radial-gradient(circle, ${PALETTE.sand} 0%, ${PALETTE.sand} 45%, ${PALETTE.gold}00 72%)` }} />
          <div style={{ position: "absolute", left: ww * 0.66, top: interpolate(p, [0.6, 1], [wh, wh * 0.18], clamp), width: 60,
            height: 60, borderRadius: "50%", opacity: stars, background: "#F4F0E0", boxShadow: "0 0 28px rgba(244,240,224,0.6)" }} />
          {Array.from({ length: 34 }, (_, i) => (
            <div key={i} style={{ position: "absolute", left: (i * 97) % ww, top: (i * 53) % Math.max(60, wh - 140),
              width: i % 3 ? 3 : 4, height: i % 3 ? 3 : 4, borderRadius: "50%", background: "#FFF6DC",
              opacity: stars * (0.5 + 0.5 * Math.sin(frame / 7 + i)) }} />
          ))}
        </div>
      ) : null}
      <Background file={s.bg} zoom={0.025} origin="50% 45%" />
      {/* window light on the floor: its angle and colour follow the sun and then the moon */}
      <div style={{ position: "absolute", left: wx - 40, top: wy + wh, width: ww + 80, height: Math.max(300, H - (wy + wh) - 120),
        transformOrigin: "50% 0%", transform: `skewX(${beamSkew}deg)`, mixBlendMode: "screen", opacity: beamOp,
        background: `linear-gradient(${beamColor}bb, ${beamColor}00 85%)`,
        clipPath: "polygon(16% 0, 84% 0, 100% 100%, 0 100%)", filter: "blur(7px)" }} />
      {/* wall clock in the room's own palette */}
      <svg width={W} height={H} style={{ position: "absolute", inset: 0 }}>
        <defs>
          <radialGradient id={`face${s.seed}`} cx="45%" cy="40%" r="70%">
            <stop offset="0%" stopColor="#F3E6CC" />
            <stop offset="100%" stopColor="#CDB894" />
          </radialGradient>
        </defs>
        <circle cx={cx + 4} cy={cy + 7} r={66} fill="rgba(5,12,11,0.35)" />
        <circle cx={cx} cy={cy} r={66} fill={PALETTE.cedar} />
        <circle cx={cx} cy={cy} r={57} fill={`url(#face${s.seed})`} />
        {Array.from({ length: 12 }, (_, i) => (
          <rect key={i} x={cx - 2} y={cy - 52} width={4} height={i % 3 ? 7 : 12} rx={2} fill={PALETTE.earth}
            transform={`rotate(${i * 30} ${cx} ${cy})`} />
        ))}
        <rect x={cx - 3.5} y={cy - 30} width={7} height={34} rx={3.5} fill={PALETTE.earth} transform={`rotate(${hour} ${cx} ${cy})`} />
        <rect x={cx - 2.5} y={cy - 46} width={5} height={50} rx={2.5} fill={PALETTE.earth} transform={`rotate(${minute} ${cx} ${cy})`} />
        <circle cx={cx} cy={cy} r={5} fill={PALETTE.gold} />
      </svg>
      <Hero file={pose(s, "bashar/character/03_desk_writing_fg.png")} x={600} feetY={1770} height={540} extra={0.04} />
      <Glow x={560} y={1330} rx={240} ry={150} opacity={interpolate(p, [0.45, 1], [0, 0.5], clamp)} />
    </AbsoluteFill>
  );
};

// 5) the road: the hero walks across at a calm pace, the place slides the other way (2.5D)
export const STEP_FRAMES = 14;
const JourneyWalk: React.FC<{ s: Scene }> = ({ s }) => {
  const frame = useCurrentFrame();
  const { durationInFrames } = useVideoConfig();
  const p = interpolate(frame, [0, durationInFrames], [0, 1], clamp);
  const dir = side(s);
  const x = interpolate(p, [0, 1], dir < 0 ? [250, 780] : [830, 300]);
  const bob = -Math.abs(Math.sin((frame * Math.PI) / STEP_FRAMES)) * 7;
  return (
    <AbsoluteFill>
      <Background file={s.bg} zoom={0.06} shiftX={interpolate(p, [0, 1], dir < 0 ? [26, -26] : [-26, 26])} />
      <Hero file={pose(s, "bashar/character/02_side_walking_fg.png")} x={x} feetY={1830} height={660} extra={0.03}
        bobY={bob} flip={dir > 0} />
      <Bokeh seed={`jw${s.seed}`} count={9} />
    </AbsoluteFill>
  );
};

// 6) dua: soft golden light flows down from above onto the hero's open hands
const DuaLight: React.FC<{ s: Scene }> = ({ s }) => {
  const frame = useCurrentFrame();
  const p = useProgress();
  const heroH = 700;
  return (
    <AbsoluteFill>
      {/* the whole picture sits ~7 % lower: its sun / moon / dome top leaves the logo's safe zone */}
      <Background file={s.bg} zoom={0.03} origin="50% 35%" shiftY={140} />
      <AbsoluteFill style={{ mixBlendMode: "screen", pointerEvents: "none" }}>
        {[-1, 0, 1].map((k) => {
          const flick = 0.75 + 0.25 * noise2D(`dl${s.seed}`, k, frame / 45);
          return (
            <div key={k} style={{
              position: "absolute", left: 540 - 300 + k * 150, top: -260, width: 600, height: 2000,
              transformOrigin: "50% 0%", transform: `rotate(${k * 11 + Math.sin(frame / 60 + k) * 1.5}deg)`,
              opacity: (0.1 + 0.16 * p) * flick, filter: "blur(40px)",
              background: `linear-gradient(${PALETTE.sand}aa, ${PALETTE.gold}44 50%, ${PALETTE.gold}00 90%)`,
              clipPath: "polygon(30% 0, 70% 0, 100% 100%, 0 100%)",
            }} />
          );
        })}
      </AbsoluteFill>
      <Hero file={pose(s, "bashar/character/05_dua_hands_fg.png")} x={540} feetY={1840} height={heroH} extra={0.04} />
      <Glow x={540} y={1840 - heroH * 0.62} rx={190} ry={150} opacity={0.25 + 0.45 * p} />
      <Bokeh seed={`dl${s.seed}`} count={14} rise={-0.6} />
    </AbsoluteFill>
  );
};

export const TEMPLATE_VIEW: Record<Template, React.FC<{ s: Scene }>> = {
  parallax_contemplation: ParallaxContemplation,
  pillars_drop: PillarsDrop,
  roots_growth: RootsGrowth,
  room_time_lapse: RoomTimeLapse,
  journey_walk: JourneyWalk,
  dua_light: DuaLight,
};

// the template's own sound cues (frames into the scene) - quiet, on the visual events
export const templateSfx = (s: Scene, frames: number): { at: number; file: string; volume: number }[] => {
  const cue = (at: number, name: string, volume: number) => ({ at, file: `bashar/sound/sfx_${name}.mp3`, volume });
  switch (s.template) {
    case "pillars_drop":
      return COLUMN_DELAYS.map((d) => cue(d + 5, "thud", 0.3));
    case "roots_growth":
      return [cue(22, "shimmer", 0.2)];
    case "room_time_lapse":
      return Array.from({ length: Math.floor(frames / 30) }, (_, k) => cue(10 + k * 30, "tick", 0.09));
    case "journey_walk":
      return Array.from({ length: Math.floor(frames / (2 * STEP_FRAMES)) }, (_, k) => cue(k * 2 * STEP_FRAMES + STEP_FRAMES, "step", 0.07));
    case "dua_light":
      return [cue(4, "swell", 0.18)];
    default:
      return [cue(0, "whoosh", 0.08)];
  }
};
