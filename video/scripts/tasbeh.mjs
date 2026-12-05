#!/usr/bin/env node
// Tasbeh (zikr) video generator: H.264 1080x1920 60fps + AAC at -14 LUFS.
//   node scripts/tasbeh.mjs --zikr astagfirulloh --count 33 --theme rainy_night [--tempo 0.95]
import { bundle } from "@remotion/bundler";
import { renderMedia, selectComposition } from "@remotion/renderer";
import { execFileSync, spawnSync } from "node:child_process";
import { mkdirSync, mkdtempSync, readFileSync, rmSync, statSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { parseArgs } from "node:util";
import { FPS, THEMES, timeline } from "../src/tasbeh/timeline.ts";
import { synth, writeWav } from "./tasbeh_audio.mjs";

const root = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const ZIKR = JSON.parse(readFileSync(join(root, "src/tasbeh/zikr.json"), "utf8"));
const TARGET_LUFS = -14;

const USAGE = `node scripts/tasbeh.mjs [parametrlar]
  --zikr   ${Object.keys(ZIKR).join(" | ")}   (default astagfirulloh)
  --count  sanoq soni, masalan 33, 99, 100              (default 33)
  --tempo  soniya/munchoq                               (default zikrga mos)
  --theme  ${THEMES.join(" | ")}   (default rainy_night)
  --out    MP4 yo'li                                    (default out/tasbeh/<nom>.mp4)
  --brand  pastdagi yozuv                               (default @siroat_eshigi)`;

export const parse = (argv) => {
  const { values } = parseArgs({
    args: argv,
    options: {
      zikr: { type: "string", default: "astagfirulloh" },
      count: { type: "string", default: "33" },
      tempo: { type: "string" },
      theme: { type: "string", default: "rainy_night" },
      out: { type: "string" },
      brand: { type: "string", default: "@siroat_eshigi" },
      help: { type: "boolean", default: false },
    },
  });
  if (values.help) return { help: true };
  const preset = ZIKR[values.zikr];
  if (!preset) throw new Error(`noma'lum zikr: ${values.zikr}`);
  if (!THEMES.includes(values.theme)) throw new Error(`noma'lum theme: ${values.theme}`);
  const count = Number(values.count);
  const tempo = values.tempo === undefined ? preset.tempo : Number(values.tempo);
  const plan = timeline(count, tempo);
  const out = resolve(values.out ?? join(root, "out/tasbeh", `${values.zikr}-${count}-${values.theme}.mp4`));
  const props = { arabic: preset.arabic, latin: preset.latin, meaning: preset.meaning, arabicSize: preset.arabicSize, count, tempo, theme: values.theme, brand: values.brand };
  return { props, plan, out };
};

const measure = (file) => {
  const log = spawnSync("ffmpeg", ["-hide_banner", "-nostats", "-i", file, "-af", "ebur128=peak=true", "-f", "null", "-"], { encoding: "utf8" }).stderr;
  const summary = log.slice(log.lastIndexOf("Summary:"));
  return { lufs: Number(/I:\s+(-?[\d.]+) LUFS/.exec(summary)?.[1]), peak: Number(/Peak:\s+(-?[\d.]+) dBFS/.exec(summary)?.[1]) };
};

/** Gain + peak limiter + AAC, corrected on the encoded file (AAC shifts loudness and peaks). */
const master = (raw, out) => {
  let gain = TARGET_LUFS - measure(raw).lufs;
  for (let pass = 0; pass < 5; pass++) {
    execFileSync("ffmpeg", ["-v", "error", "-y", "-i", raw, "-af", `volume=${gain.toFixed(2)}dB,alimiter=limit=0.7:level=false:attack=1:release=60:latency=1`, "-c:a", "aac", "-b:a", "256k", "-ar", "48000", out]);
    const error = TARGET_LUFS - measure(out).lufs;
    if (Math.abs(error) < 0.15) return;
    gain += error;
  }
};

export const render = async ({ props, plan, out }) => {
  const work = mkdtempSync(join(tmpdir(), "tasbeh-"));
  const started = Date.now();
  try {
    mkdirSync(dirname(out), { recursive: true });
    const raw = join(work, "raw.wav");
    const sound = join(work, "sound.m4a");
    const silent = join(work, "video.mp4");
    writeWav(raw, synth({ tickFrames: plan.tickFrames, durationInFrames: plan.durationInFrames, fps: FPS, rain: props.theme === "rainy_night" }));
    master(raw, sound);

    const serveUrl = await bundle({ entryPoint: join(root, "src/tasbeh/index.tsx"), publicDir: join(root, "public/fonts"), rspack: true });
    const chromiumOptions = process.platform === "darwin" ? { gl: "angle" } : {};
    const composition = await selectComposition({ serveUrl, id: "Tasbeh", inputProps: props, chromiumOptions });
    let shown = -1;
    await renderMedia({
      serveUrl,
      composition,
      inputProps: props,
      chromiumOptions,
      codec: "h264",
      pixelFormat: "yuv420p",
      colorSpace: "bt709",
      crf: 19,
      imageFormat: "jpeg",
      jpegQuality: 93,
      muted: true,
      outputLocation: silent,
      onProgress: ({ progress }) => {
        const percent = Math.floor(progress * 10) * 10;
        if (percent > shown) process.stdout.write(`render ${(shown = percent)}%\n`);
      },
    });
    execFileSync("ffmpeg", ["-v", "error", "-y", "-i", silent, "-i", sound, "-map", "0:v:0", "-map", "1:a:0", "-c", "copy", "-shortest", "-movflags", "+faststart", out]);
    const loud = measure(out);
    console.log(`tayyor: ${out}`);
    console.log(`${(plan.durationInFrames / FPS).toFixed(2)} s, ${plan.durationInFrames} kadr, ${(statSync(out).size / 1e6).toFixed(1)} MB, ${loud.lufs} LUFS, peak ${loud.peak} dBFS, ${((Date.now() - started) / 1000).toFixed(0)} s da`);
  } finally {
    rmSync(work, { recursive: true, force: true });
  }
};

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  try {
    const job = parse(process.argv.slice(2));
    if (job.help) console.log(USAGE);
    else await render(job);
  } catch (error) {
    console.error(`xato: ${error.message}\n\n${USAGE}`);
    process.exit(1);
  }
}
