import { loadFont } from "@remotion/fonts";
import { useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import { AbsoluteFill, interpolate, staticFile, useCurrentFrame, useDelayRender } from "remotion";
import { buildBackdrop, drawAtmosphere } from "./background";
import { buildBeadSprites, drawStrand } from "./beads";
import { drawCounter } from "./counter";
import { PALETTES } from "./themes";
import { HEIGHT, type Theme, timeline, WIDTH } from "./timeline";

export type TasbehProps = {
  arabic: string;
  latin: string;
  meaning: string;
  arabicSize: number;
  count: number;
  tempo: number;
  theme: Theme;
  brand: string;
};

// publicDir is public/fonts (see scripts/tasbeh.mjs)
const fonts = [
  { family: "TasbehAmiri", url: "amiri-arabic-700-normal.woff2", weight: "700" },
  { family: "TasbehInter", url: "inter-latin-500-normal.woff2", weight: "500" },
  { family: "TasbehInter", url: "inter-latin-700-normal.woff2", weight: "700" },
  { family: "TasbehInter", url: "inter-latin-800-normal.woff2", weight: "800" },
];

const useFonts = () => {
  const { delayRender, continueRender, cancelRender } = useDelayRender();
  const [handle] = useState(() => delayRender("tasbeh fonts"));
  const [ready, setReady] = useState(false);
  useEffect(() => {
    Promise.all(fonts.map((f) => loadFont({ family: f.family, url: staticFile(f.url), weight: f.weight })))
      .then(() => setReady(true))
      .catch(cancelRender);
  }, [cancelRender]);
  useEffect(() => {
    if (ready) continueRender(handle);
  }, [ready, handle, continueRender]);
  return ready;
};

export const Tasbeh: React.FC<TasbehProps> = ({ arabic, latin, meaning, arabicSize, count, tempo, theme, brand }) => {
  const frame = useCurrentFrame();
  const ready = useFonts();
  const ref = useRef<HTMLCanvasElement>(null);
  const { tickFrames } = useMemo(() => timeline(count, tempo), [count, tempo]);
  const backdrop = useMemo(() => buildBackdrop(theme), [theme]);
  const sprites = useMemo(() => buildBeadSprites(theme), [theme]);
  const palette = PALETTES[theme];

  useLayoutEffect(() => {
    const ctx = ref.current?.getContext("2d");
    if (!ctx || !ready) return;
    drawAtmosphere(ctx, backdrop, theme, frame);
    drawStrand(ctx, sprites, theme, tickFrames, frame);
    drawCounter(ctx, theme, tickFrames, frame);
  }, [frame, ready, backdrop, sprites, theme, tickFrames]);

  // the first frame is already fully readable (it is the thumbnail); text only settles a few pixels
  const rise = interpolate(frame, [0, 50], [16, 0], { extrapolateRight: "clamp" });
  const line: React.CSSProperties = { width: "100%", textAlign: "center", whiteSpace: "pre-line" };

  return (
    <AbsoluteFill style={{ backgroundColor: "#000" }}>
      <canvas ref={ref} width={WIDTH} height={HEIGHT} />
      <AbsoluteFill style={{ top: 190, height: 520, justifyContent: "center", transform: `translateY(${rise}px)` }}>
        <div
          dir="rtl"
          lang="ar"
          style={{
            ...line,
            fontFamily: "TasbehAmiri",
            fontWeight: 700,
            fontSize: arabicSize,
            lineHeight: arabic.includes("\n") ? 1.95 : 1.62,
            color: palette.text,
            textShadow: `0 0 18px rgba(${palette.accent},0.65), 0 0 60px rgba(${palette.accent},0.4), 0 4px 18px rgba(0,0,0,0.5)`,
          }}
        >
          {arabic}
        </div>
        <div style={{ ...line, fontFamily: "TasbehInter", fontWeight: 700, fontSize: latin.includes("\n") ? 42 : 60, lineHeight: 1.3, color: palette.text, textShadow: "0 2px 14px rgba(0,0,0,0.7)" }}>
          {latin}
        </div>
        <div style={{ ...line, marginTop: 14, fontFamily: "TasbehInter", fontWeight: 500, fontSize: 36, lineHeight: 1.35, color: palette.sub, textShadow: "0 2px 12px rgba(0,0,0,0.75)" }}>
          {meaning}
        </div>
      </AbsoluteFill>
      <div style={{ ...line, position: "absolute", top: 1612, fontFamily: "TasbehInter", fontWeight: 500, fontSize: 34, letterSpacing: 3, color: "rgba(255,244,218,0.82)", textShadow: "0 2px 12px rgba(0,0,0,0.8)" }}>
        {brand}
      </div>
    </AbsoluteFill>
  );
};
