import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { checkSource } from "../scripts/check_svg_bounds.mjs";
import { FOLEY, fileOf, gainOf } from "../src/blueprint/foley.ts";
import { spans, totalFrames, wordFrame, type ReelData } from "../src/studio/timing.ts";

const demo = JSON.parse(readFileSync(new URL("../src/reels/demo/reel.json", import.meta.url), "utf8")) as ReelData;

test("studio scenes start on their word and fill the reel", () => {
  const s = spans(demo);
  assert.equal(s[0].from, 0);
  assert.equal(s[1].from, 108);
  assert.equal(s[0].frames + s[1].frames, totalFrames(demo));
  assert.deepEqual([s[0].words, s[1].words], [[0, 4], [5, 7]]);
  assert.equal(wordFrame(demo, s[1], 6), 18);
  assert.throws(() => spans({ ...demo, scenes: [{ startWord: 0 }, { startWord: 99 }] }), /outside/);
});

test("every Foley event has a file and stays under the voice", () => {
  for (const name of Object.keys(FOLEY) as (keyof typeof FOLEY)[]) {
    assert.ok(readFileSync(new URL(`../public/${fileOf(name)}`, import.meta.url)).length > 1000, name);
    assert.ok(gainOf({ name }, -14) <= 1.05, name);
  }
});

test("svg bounds: safe art passes, broken and outside paths are reported", () => {
  const ok = `<path d="M 100 300 H 900 V 1300 Z" />\n// bounds: bg\nconst floor = { d: "M 0 1400 H 1080 V 1920 Z" };`;
  assert.deepEqual(checkSource(ok), { problems: [], count: 2 });
  const bad = `<path d="" />\n<path d={"M 10 300 H 900"} />\nconst a = { d: "L 3 4" }, b = { d: "M 100 300 H 200 M 300 400 H 500" };`;
  const found = checkSource(bad).problems.join("\n");
  for (const want of ["empty path", "outside the safe zone", "broken path", "more than one subpath"]) assert.match(found, new RegExp(want));
  assert.deepEqual(checkSource(`const el = <div id="x" data-d="nope" />;`).problems, []);
});
