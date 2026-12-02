// HybridBasharReel (STYLE_V 8): the production reel. 5-6 metaphor scenes (templates.tsx) joined by 0.6 s fades,
// compact white captions with gold keywords and Amiri RTL Arabic (Captions.tsx), the hook title and the
// send/save nudge (overlays.tsx), @siroat_eshigi at the bottom, the voice with an optional 1.5-2 s visual breath,
// a -26 dBFS ambient bed and soft template SFX.
import React from "react";
import { Audio } from "@remotion/media";
import { AbsoluteFill, Sequence, staticFile, useVideoConfig } from "remotion";
import { TransitionSeries, linearTiming } from "@remotion/transitions";
import { fade } from "@remotion/transitions/fade";
import { Captions } from "../Captions";
import { EndCta, HookTitle } from "../overlays";
import { sans } from "../theme";
import type { HybridProps, Scene, Word } from "../schema";
import { Grain, PALETTE, Vignette } from "./common";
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

// caption blocks: one per scene, cut at the breath (the pause stays free of text)
const captionBlocks = (scenes: Scene[], words: Word[], breath?: { atMs: number; durMs: number } | null) => {
  const edges = new Set<number>(scenes.map((s) => s.startMs));
  edges.add(scenes[scenes.length - 1].endMs);
  if (breath) {
    edges.add(breath.atMs);
    edges.add(breath.atMs + breath.durMs);
  }
  const e = [...edges].sort((a, b) => a - b);
  const blocks: { from: number; to: number; words: Word[] }[] = [];
  for (let k = 0; k + 1 < e.length; k++) {
    const [a, b] = [e[k], e[k + 1]];
    if (breath && a >= breath.atMs && b <= breath.atMs + breath.durMs) continue;
    const ws = words.filter((w) => w.startMs >= a && w.startMs < b);
    if (ws.length) blocks.push({ from: a, to: b, words: ws });
  }
  return blocks;
};

export const HybridBasharReel: React.FC<HybridProps> = ({ audioSrc, brand, scenes, words, breath, hook, endCta, ambient }) => {
  const { fps, durationInFrames } = useVideoConfig();
  const starts = scenes.map((s) => toF(s.startMs, fps));
  starts.push(durationInFrames);
  const lens = scenes.map((_, i) => Math.max(FADE_FRAMES + 2, starts[i + 1] - starts[i]));
  const blocks = captionBlocks(scenes, words, breath);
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
      <Grain />
      {/* soft scrim behind the caption zone */}
      <AbsoluteFill style={{ pointerEvents: "none" }}>
        <div style={{ position: "absolute", top: 1080, left: 0, right: 0, height: 440,
          background: "linear-gradient(180deg, rgba(6,16,15,0) 0%, rgba(6,16,15,0.5) 50%, rgba(6,16,15,0) 100%)" }} />
      </AbsoluteFill>
      {blocks.map((b, i) => {
        const from = toF(b.from, fps);
        const rel = b.words.map((w) => ({ ...w, startMs: w.startMs - b.from, endMs: w.endMs - b.from }));
        return (
          <Sequence key={`cap${i}`} name={`caption ${i + 1}`} from={from} durationInFrames={Math.max(1, toF(b.to, fps) - from)}>
            <Captions words={rel} />
          </Sequence>
        );
      })}
      {hook && hook.text ? (
        <Sequence name="hook title" durationInFrames={Math.max(1, Math.min(toF(hook.ms, fps), starts[1] ?? durationInFrames))}>
          <HookTitle text={hook.text} />
        </Sequence>
      ) : null}
      {endCta ? (
        <Sequence name="end cta" durationInFrames={Math.max(1, durationInFrames)}>
          <EndCta text={endCta} />
        </Sequence>
      ) : null}
      <AbsoluteFill style={{ justifyContent: "flex-end", alignItems: "center", paddingBottom: 70, pointerEvents: "none" }}>
        <div style={{ fontFamily: sans, fontWeight: 600, fontSize: 28, letterSpacing: 1.5, color: "rgba(255,255,255,0.75)",
          textShadow: "0 1px 6px rgba(0,0,0,0.65)" }}>
          {brand}
        </div>
      </AbsoluteFill>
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
      {ambient ? <Audio src={file(ambient)} loop volume={1} /> : null}
      {scenes.map((s, i) => {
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
    </AbsoluteFill>
  );
};
