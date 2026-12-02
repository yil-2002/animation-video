// HybridBasharReel (STYLE_V 8): the production reel. 5-6 metaphor scenes (templates.tsx) joined by 0.6 s fades,
// bashar.uz captions (Subtitles.tsx: one sentence at a time, words blur-to-sharp as they are spoken, peach-gold
// key words, Amiri RTL Arabic), the line arch logo at the top and "siroat_eshigi" under the captions (Brand.tsx),
// the hook title, ONLY the speaker's clean voice (no ambient bed, no SFX: ENABLE_BG_AUDIO = False in run.py) and
// a calm 0.8 s fade to black over silence at the end (no CTA card).
import React from "react";
import { Audio } from "@remotion/media";
import { AbsoluteFill, Sequence, interpolate, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { TransitionSeries, linearTiming } from "@remotion/transitions";
import { fade } from "@remotion/transitions/fade";
import { HookTitle } from "../overlays";
import type { HybridProps, Scene } from "../schema";
import { ArchLogo, ChannelName } from "./Brand";
import { Subtitles } from "./Subtitles";
import { Grain, PALETTE, Rain, TopSafeZone, Vignette } from "./common";
import { TEMPLATE_VIEW } from "./templates";
import { FilmCut } from "./film";

export const FADE_FRAMES = 18; // 0.6 s at 30 fps
const toF = (ms: number, fps: number) => Math.round((ms / 1000) * fps);
const file = (p: string) => (p.startsWith("http") ? p : staticFile(p));

export const ACT_FADE_FRAMES = 11; // 0.35 s crossfade only where a new act begins; hard cuts inside an act

export const SceneView: React.FC<{ scene: Scene }> = ({ scene }) => {
  if (scene.act) return <FilmCut s={scene} />;
  const View = TEMPLATE_VIEW[scene.template ?? "parallax_contemplation"] ?? TEMPLATE_VIEW.parallax_contemplation;
  return (
    <AbsoluteFill style={{ backgroundColor: PALETTE.night }}>
      <View s={scene} />
      {scene.fx === "rain" && !scene.videoSrc ? <Rain seed={scene.seed ?? 1} /> : null}
    </AbsoluteFill>
  );
};

export const END_FADE_FRAMES = 24; // 0.8 s to black after the 0.8 s calm that follows the last word

// the reel ends calmly: every layer (scene, logo, captions, name) fades to black in the last 0.8 s
const EndFade: React.FC = () => {
  const frame = useCurrentFrame();
  const { durationInFrames } = useVideoConfig();
  const o = interpolate(frame, [durationInFrames - END_FADE_FRAMES, durationInFrames - 1], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  return <AbsoluteFill style={{ backgroundColor: "#000", opacity: o, pointerEvents: "none" }} />;
};

export const HybridBasharReel: React.FC<HybridProps> = ({ audioSrc, brand, scenes, words, hook }) => {
  const { fps, durationInFrames } = useVideoConfig();
  const starts = scenes.map((s) => toF(s.startMs, fps));
  starts.push(durationInFrames);
  const film = !!scenes[0]?.act;
  const lens = scenes.map((_, i) => Math.max((film ? ACT_FADE_FRAMES : FADE_FRAMES) + 2, starts[i + 1] - starts[i]));
  return (
    <AbsoluteFill style={{ backgroundColor: PALETTE.night }}>
      {/* each scene is lengthened by the fade that follows it: scene k+1 still starts at its own time */}
      <TransitionSeries>
        {scenes.map((s, i) => {
          // v8.1 film: a hard cut inside an act (no transition), a 0.35 s fade where the next act begins
          const nxt = scenes[i + 1];
          const fadeTo = nxt ? (film ? (nxt.transition === "fade" ? ACT_FADE_FRAMES : 0) : FADE_FRAMES) : 0;
          return (
            <React.Fragment key={i}>
              <TransitionSeries.Sequence name={`${i + 1} ${s.act ? `A${s.act} ${s.shotType}` : s.template}`}
                durationInFrames={lens[i] + fadeTo}>
                <SceneView scene={s} />
              </TransitionSeries.Sequence>
              {fadeTo ? <TransitionSeries.Transition presentation={fade()} timing={linearTiming({ durationInFrames: fadeTo })} /> : null}
            </React.Fragment>
          );
        })}
      </TransitionSeries>
      <Vignette />
      <TopSafeZone />
      <Grain />
      {/* soft dark gradient over the lower 38 %: the captions read without any box */}
      <AbsoluteFill style={{ pointerEvents: "none" }}>
        <div style={{ position: "absolute", left: 0, right: 0, bottom: 0, height: Math.round(0.38 * 1920),
          background: "linear-gradient(to top, rgba(6,16,15,0.78) 0%, rgba(6,16,15,0.35) 55%, transparent 100%)" }} />
      </AbsoluteFill>
      <Subtitles words={words} breathAt={null} endMs={(durationInFrames / fps) * 1000} />
      {hook && hook.text ? (
        <Sequence name="hook title" durationInFrames={Math.max(1, Math.min(toF(hook.ms, fps), starts[1] ?? durationInFrames))}>
          <HookTitle text={hook.text} />
        </Sequence>
      ) : null}
      <ArchLogo />
      <ChannelName name={brand} />
      {/* the speaker's voice only - it already ends in silence after the last word (run.py end_on_silence) */}
      <Audio src={file(audioSrc)} />
      <EndFade />
    </AbsoluteFill>
  );
};
