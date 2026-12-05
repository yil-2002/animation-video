import type { Theme } from "./timeline";

export type Palette = {
  sky: [number, string][];
  glow: string; // r,g,b of the main light
  accent: string; // r,g,b of halos and the progress arc
  text: string;
  sub: string;
  water: boolean;
  rain: boolean;
};

export const PALETTES: Record<Theme, Palette> = {
  rainy_night: {
    sky: [[0, "#010a0c"], [0.35, "#042221"], [0.6, "#0a3a34"], [1, "#021113"]],
    glow: "196,238,222", accent: "255,205,112", text: "#fdf6e3", sub: "#a9d8c8", water: true, rain: true,
  },
  fajr_dawn: {
    sky: [[0, "#0b1233"], [0.3, "#2b2f63"], [0.5, "#8a5b7c"], [0.615, "#f2a878"], [1, "#1a1430"]],
    glow: "255,214,170", accent: "255,214,130", text: "#fff6ea", sub: "#ffd9c2", water: true, rain: false,
  },
  starry_night: {
    sky: [[0, "#02030d"], [0.4, "#0a1034"], [0.62, "#1b2460"], [1, "#03040f"]],
    glow: "214,224,255", accent: "255,208,128", text: "#f6f4ff", sub: "#b7c0f0", water: false, rain: false,
  },
  warm_mihrab: {
    sky: [[0, "#150b06"], [0.35, "#35190c"], [0.62, "#5a2c12"], [1, "#120804"]],
    glow: "255,196,120", accent: "255,201,102", text: "#fff3dc", sub: "#f1cda0", water: false, rain: false,
  },
};
