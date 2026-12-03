#!/usr/bin/env node
// One contact sheet for a whole reel: every scene at 20 % (drawing), 55 % (action) and 90 % (solid), one row per
// scene, each cell labelled with scene number and time.
//   node scripts/qa_grid.mjs <slug>                              studio reel (src/reels/<slug>)
//   node scripts/qa_grid.mjs --props storyboard.json             BlueprintReel storyboard
//   options: --out qa_grid.png (default out/qa/<name>/qa_grid.png), --concurrency 4
import { execFileSync } from "node:child_process";
import { mkdirSync, readFileSync, rmSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { parseArgs } from "node:util";
import { bundle } from "@remotion/bundler";
import { openBrowser, renderStill, selectComposition } from "@remotion/renderer";
import { FPS, spans } from "../src/studio/timing.ts";
import { timeline } from "../src/blueprint/storyboard.ts";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const { values, positionals } = parseArgs({
  allowPositionals: true,
  options: { props: { type: "string" }, out: { type: "string" }, concurrency: { type: "string", default: "4" } },
});
const slug = positionals[0];
if (!slug && !values.props) {
  console.error("usage: node scripts/qa_grid.mjs <slug> | --props storyboard.json [--out file.png]");
  process.exit(2);
}
const inputProps = values.props ? JSON.parse(readFileSync(path.resolve(values.props), "utf8")) : {};
const id = values.props ? "BlueprintReel" : slug;
const entry = path.join(root, values.props ? "src/blueprint/index.tsx" : "src/studio/index.tsx");
const scenes = values.props
  ? timeline(inputProps)
  : spans(JSON.parse(readFileSync(path.join(root, "src/reels", slug, "reel.json"), "utf8")));

const name = values.props ? inputProps.id ?? "storyboard" : slug;
const dir = path.join(root, "out/qa", name);
const out = path.resolve(values.out ?? path.join(dir, "qa_grid.png"));
const tmp = path.join(dir, "cells");
rmSync(tmp, { recursive: true, force: true });
mkdirSync(tmp, { recursive: true });

const publicDir = path.join(root, "public");
const serveUrl = await bundle({ entryPoint: entry, publicDir, rspack: true });
const labelUrl = values.props
  ? await bundle({ entryPoint: path.join(root, "src/studio/index.tsx"), publicDir, rspack: true })
  : serveUrl;
const browser = await openBrowser("chrome", { chromiumOptions: { gl: "angle" } });
try {
  const composition = await selectComposition({ serveUrl, id, inputProps, puppeteerInstance: browser });
  const label = await selectComposition({ serveUrl: labelUrl, id: "QaLabel", inputProps: { text: "" }, puppeteerInstance: browser });
  const cells = scenes.flatMap((s, i) =>
    [0.2, 0.55, 0.9].map((share) => {
      const frame = Math.min(composition.durationInFrames - 1, s.from + Math.round(share * (s.frames - 1)));
      return { scene: i + 1, share, frame };
    }),
  );
  let next = 0;
  const worker = async () => {
    while (next < cells.length) {
      const n = next++;
      const c = cells[n];
      const pic = path.join(tmp, `p${n}.png`);
      const tag = path.join(tmp, `t${n}.png`);
      await renderStill({ serveUrl, composition, inputProps, frame: c.frame, output: pic, scale: 1 / 3, puppeteerInstance: browser });
      const text = `S${c.scene}  ${(c.frame / FPS).toFixed(2)}s  ${Math.round(c.share * 100)}%`;
      await renderStill({ serveUrl: labelUrl, composition: { ...label, props: { text } }, inputProps: { text }, output: tag, puppeteerInstance: browser });
      execFileSync("ffmpeg", ["-y", "-loglevel", "error", "-i", tag, "-i", pic, "-filter_complex", "vstack",
        path.join(tmp, `cell${String(n).padStart(3, "0")}.png`)]);
    }
  };
  await Promise.all(Array.from({ length: Number(values.concurrency) }, worker));
  mkdirSync(path.dirname(out), { recursive: true });
  const rows = scenes.length;
  execFileSync("ffmpeg", ["-y", "-loglevel", "error", "-framerate", "1", "-i", path.join(tmp, "cell%03d.png"),
    "-vf", `tile=3x${rows}:padding=6:color=0xE5A56B`, "-frames:v", "1", out]);
  console.log(`qa_grid: ${rows} scenes, ${cells.length} frames -> ${out}`);
} finally {
  await browser.close({ silent: true });
}
