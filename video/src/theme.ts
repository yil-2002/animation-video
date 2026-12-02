import { loadFont } from "@remotion/fonts";
import { staticFile } from "remotion";

// Fonts are bundled in public/fonts so rendering never depends on Google Fonts.
export const sans = "Inter";
const loading: Promise<void>[] = [];
for (const w of ["500", "700", "800"]) {
  loading.push(loadFont({ family: sans, url: staticFile(`fonts/inter-latin-${w}-normal.woff2`), weight: w }));
}
// emphasis words: bookish serif italic (editorial-emphasis idea from the HyperFrames catalog)
export const serif = "Lora";
const ranges: Record<string, string> = {
  latin: "U+0000-00FF, U+0131, U+0152-0153, U+02BB-02BC, U+02C6, U+02DA, U+02DC, U+2000-206F, U+20AC, U+2122, U+2191, U+2193, U+2212, U+2215, U+FEFF, U+FFFD",
  "latin-ext": "U+0100-02BA, U+02BD-02C5, U+02C7-02CC, U+02CE-02D7, U+02DD-02FF, U+1E00-1EFF, U+2020, U+20A0-20AB, U+20AD-20C0, U+2113, U+2C60-2C7F, U+A720-A7FF",
};
for (const sub of ["latin", "latin-ext"]) {
  loading.push(loadFont({
    family: serif,
    url: staticFile(`fonts/lora-${sub}-700-italic.woff2`),
    weight: "700",
    style: "italic",
    unicodeRange: ranges[sub],
  }));
}
// recited hadith / ayah lines: Amiri (Naskh) is bundled too, so Linux CI never renders Arabic as boxes
export const arabic = "Amiri";
for (const w of ["400", "700"]) {
  loading.push(loadFont({ family: arabic, url: staticFile(`fonts/amiri-arabic-${w}-normal.woff2`), weight: w }));
}
export const ARABIC_RE = /[\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF\uFB50-\uFDFF\uFE70-\uFEFF]/;
export const isArabic = (t: string): boolean => ARABIC_RE.test(t);
// hard filter: the old "~" hide-marker never reaches the screen ("~." included)
export const shownText = (t: string): string => {
  const s = t.replace(/~/g, "").trim();
  return /[\p{L}\p{N}]/u.test(s) ? s : "";
};
// captions measure real text widths (@remotion/layout-utils): only valid once these fonts are loaded
export const fontsReady: Promise<void> = Promise.all(loading).then(() => undefined);

// Measured from the reference reels.
export const theme = {
  ink: "#FFFFFF", // caption text – white, dark outline
  inkSoft: "rgba(255,255,255,0.85)", // word that is just appearing
  highlight: "#F2C97D", // keyword – Bashar warm gold
  glow: "rgba(246,240,228,0.92)", // cream glow (logo)
  outline: "rgba(10,20,16,0.9)", // caption / title outline
  brand: "#2f5a46",
};
