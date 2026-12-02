// HybridBasharReel (STYLE_V 8): the production reel. 5-6 metaphor scenes (templates.tsx) joined by 0.6 s fades,
// bashar.uz captions (Subtitles.tsx: one sentence at a time, words blur-to-sharp as they are spoken, peach-gold
// key words, Amiri RTL Arabic), the line arch logo at the top and "siroat_eshigi" under the captions (Brand.tsx),
// the hook title, the voice with an optional 1.5-2 s visual breath, a -26 dBFS ambient bed, soft template SFX and
// a calm 0.8 s fade to black at the end (no CTA card).
import React from "react";
import { Audio } from "@remotion/media";
import { AbsoluteFill, Sequence, interpolate, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { TransitionSeries, linearTiming } from "@remotion/transitions";
import { fade } from "@remotion/transitions/fade";
import { HookTitle } from "../overlays";
import type { HybridProps, Scene } from "../schema";
import { ArchLogo, ChannelName } from "./Brand";
import { Subtitles } from "./Subtitles";
import { Grain, PALETTE, TopSafeZone, Vignette } from "./common";
import { TEMPLATE_VIEW, templateSfx } from "./templates";

export const FADE_FRAMES = 18; // 0.6 s at 30 fps
const toF = (ms: number, fps: number) => Math.round((ms / 1000) * fps);
const file = (p: string) => (p.startsWith("http") ? p : staticFile(p));

export const SceneView: React.FC<{ scene: Scene }> = ({ scene }) => {
  const View = TEMPLATE_VIEW[scene.template] ?? TEMPLATE_VIEW.parallax_contemplation;
  return (
    <AbsoluteFill style={{ backgroundColor: PALETTE.night }}>
      <View s={scene} />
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

export const HybridBasharReel: React.FC<HybridProps> = ({ audioSrc, brand, scenes, words, breath, hook, ambient, sfx = true }) => {
  const { fps, durationInFrames } = useVideoConfig();
  const starts = scenes.map((s) => toF(s.startMs, fps));
  starts.push(durationInFrames);
  const lens = scenes.map((_, i) => Math.max(FADE_FRAMES + 2, starts[i + 1] - starts[i]));
  const atF = breath ? toF(breath.atMs, fps) : 0;
  const pauseF = breath ? toF(breath.durMs, fps) : 0;
  return (
    <AbsoluteFill style={{ backgroundColor: PALETTE.night }}>
      {/* each scene is lengthened by the fade that follows it: scene k+1 still starts at its own time */}
      <TransitionSeries>
        {scenes.map((s, i) => (
          <React.Fragment key={i}>
            <TransitionSeries.Sequence name={`${i + 1} ${s.template}`} durationInFrames={lens[i] + (i < scenes.length - 1 ? FADE_FRAMES : 0)}>
              <SceneView scene={s} />
            </TransitionSeries.Sequence>
            {i < scenes.length - 1 ? (
              <TransitionSeries.Transition presentation={fade()} timing={linearTiming({ durationInFrames: FADE_FRAMES })} />
            ) : null}
          </React.Fragment>
        ))}
      </TransitionSeries>
      <Vignette />
      <TopSafeZone />
      <Grain />
      {/* soft dark gradient over the lower 38 %: the captions read without any box */}
      <AbsoluteFill style={{ pointerEvents: "none" }}>
        <div style={{ position: "absolute", left: 0, right: 0, bottom: 0, height: Math.round(0.38 * 1920),
          background: "linear-gradient(to top, rgba(6,16,15,0.78) 0%, rgba(6,16,15,0.35) 55%, transparent 100%)" }} />
      </AbsoluteFill>
      <Subtitles words={words} breathAt={breath ? breath.atMs : null} endMs={(durationInFrames / fps) * 1000} />
      {hook && hook.text ? (
        <Sequence name="hook title" durationInFrames={Math.max(1, Math.min(toF(hook.ms, fps), starts[1] ?? durationInFrames))}>
          <HookTitle text={hook.text} />
        </Sequence>
      ) : null}
      <ArchLogo />
      <ChannelName name={brand} />
      {/* voice: with a breath it plays in two parts and pauses in between (the picture keeps moving) */}
      {breath ? (
        <>
          <Sequence name="voice 1" durationInFrames={Math.max(1, atF)}>
            <Audio src={file(audioSrc)} trimAfter={atF} />
          </Sequence>
          <Sequence name="voice 2" from={atF + pauseF}>
            <Audio src={file(audioSrc)} trimBefore={atF} />
          </Sequence>
        </>
      ) : (
        <Audio src={file(audioSrc)} />
      )}
      {ambient ? (
        <Audio src={file(ambient)} loop
          volume={(f) => interpolate(f, [0, 12, durationInFrames - END_FADE_FRAMES, durationInFrames - 1], [0, 1, 1, 0], { extrapolateLeft: "clamp", extrapolateRight: "clamp" })} />
      ) : null}
      {sfx && scenes.map((s, i) => {
        const cues = templateSfx(s, lens[i]);
        if (s.sfx && s.sfx !== "none" && !cues.some((c) => c.file.endsWith(`sfx_${s.sfx}.mp3`))) {
          cues.push({ at: 8, file: `bashar/sound/sfx_${s.sfx}.mp3`, volume: 0.14 });
        }
        return cues.map((c, k) => (
          <Sequence key={`sfx${i}-${k}`} name={`sfx ${s.template}`} from={starts[i] + c.at} durationInFrames={Math.round(4.5 * fps)}>
            <Audio src={file(c.file)} volume={c.volume} />
          </Sequence>
        ));
      })}
      <EndFade />
    </AbsoluteFill>
  );
};
