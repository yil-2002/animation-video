#!/usr/bin/env node
// Fast check of the literal SVG paths in studio scene files: none empty or broken, resting art inside the safe zone
// (x 60..1020, y 230..1370, screen coordinates).
//   node scripts/check_svg_bounds.mjs [file-or-folder ...]     (default: src/reels)
// A path that is not resting art says so on its own line or the line above:
//   // bounds: bg      background, floor, light, or something passing through (only checked for being valid)
//   // bounds: local   drawn inside a transformed <g> (only checked for being valid)
// Paths built from variables are not seen here; the contact sheet (qa_grid.mjs) covers them.
import { readFileSync, readdirSync, statSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { svgPathBbox } from "svg-path-bbox";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const SAFE = JSON.parse(readFileSync(path.join(root, "src/blueprint/manifest.json"), "utf8")).safe;
// d="..."  d={"..."}  d: "..."  morphTo: "..."
const PATH_LITERAL = /(?<![\w-])(?:d|morphTo)\s*(?:=\s*\{?|:)\s*(["'`])((?:(?!\1).)*)\1/g;

export const checkSource = (source, file = "source") => {
  const lines = source.split("\n");
  const problems = [];
  let count = 0;
  for (const m of source.matchAll(PATH_LITERAL)) {
    const d = m[2];
    if (d.includes("${")) continue;
    const line = source.slice(0, m.index).split("\n").length;
    const where = `${file}:${line}`;
    const mark = /bounds:\s*(bg|local)/.exec(`${lines[line - 2] ?? ""}\n${lines[line - 1]}`)?.[1];
    count += 1;
    if (!d.trim()) {
      problems.push(`${where}: empty path`);
      continue;
    }
    let box;
    try {
      if (!/^\s*[Mm]/.test(d) || /NaN|undefined|Infinity/.test(d)) throw new Error("bad");
      box = svgPathBbox(d);
      if (box.some((v) => !Number.isFinite(v)) || (box[0] === box[2] && box[1] === box[3])) throw new Error("bad");
    } catch {
      problems.push(`${where}: broken path "${d.slice(0, 40)}"`);
      continue;
    }
    if ((d.match(/[Mm]/g) ?? []).length > 1) problems.push(`${where}: more than one subpath (the line drawing breaks)`);
    const [x0, y0, x1, y1] = box;
    if (!mark && (x0 < SAFE.left || x1 > SAFE.right || y0 < SAFE.top || y1 > SAFE.bottom)) {
      problems.push(`${where}: outside the safe zone: x ${Math.round(x0)}..${Math.round(x1)}, y ${Math.round(y0)}..${Math.round(y1)}`);
    }
  }
  return { problems, count };
};

const sceneFiles = (target) =>
  statSync(target).isDirectory()
    ? readdirSync(target).flatMap((n) => sceneFiles(path.join(target, n)))
    : /\.tsx$/.test(target) ? [target] : [];

if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  const targets = process.argv.slice(2);
  const files = (targets.length ? targets : [path.join(root, "src/reels")]).flatMap((t) => sceneFiles(path.resolve(t)));
  const results = files.map((f) => checkSource(readFileSync(f, "utf8"), path.relative(process.cwd(), f)));
  const problems = results.flatMap((r) => r.problems);
  for (const p of problems) console.error(p);
  console.log(`svg bounds: ${files.length} files, ${results.reduce((n, r) => n + r.count, 0)} paths, ${problems.length} problems`);
  process.exit(problems.length ? 1 : 0);
}
