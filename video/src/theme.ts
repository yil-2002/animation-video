import { loadFont } from "@remotion/fonts";
import { staticFile } from "remotion";

// Fonts are bundled in public/fonts so rendering never depends on Google Fonts.
export const sans = "Inter";
for (const w of ["500", "700", "800"]) {
  loadFont({ family: sans, url: staticFile(`fonts/inter-latin-${w}-normal.woff2`), weight: w });
}
// emphasis words: bookish serif italic (editorial-emphasis idea from the HyperFrames catalog)
export const serif = "Lora";
const ranges: Record<string, string> = {
  latin: "U+0000-00FF, U+0131, U+0152-0153, U+02BB-02BC, U+02C6, U+02DA, U+02DC, U+2000-206F, U+20AC, U+2122, U+2191, U+2193, U+2212, U+2215, U+FEFF, U+FFFD",
  "latin-ext": "U+0100-02BA, U+02BD-02C5, U+02C7-02CC, U+02CE-02D7, U+02DD-02FF, U+1E00-1EFF, U+2020, U+20A0-20AB, U+20AD-20C0, U+2113, U+2C60-2C7F, U+A720-A7FF",
};
for (const sub of ["latin", "latin-ext"]) {
  loadFont({
    family: serif,
    url: staticFile(`fonts/lora-${sub}-700-italic.woff2`),
    weight: "700",
    style: "italic",
    unicodeRange: ranges[sub],
  });
}

// Measured from the reference reels.
export const theme = {
  ink: "#173a2c", // caption text – deep green
  inkSoft: "rgba(23,58,44,0.45)", // word that is just appearing
  highlight: "#94621f", // keyword – deep ochre (the light #b48a52 vanished on the cream glow)
  glow: "rgba(246,240,228,0.92)", // cream caption glow
  brand: "#2f5a46",
};
