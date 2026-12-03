// the storyboard contract of Motion Engine v2 (synthetic neutral fixture, built by pipeline/storyboard.py):
// the Python output is renderable here, and bad storyboards are refused
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { SAFE } from "../src/blueprint/safezone.ts";
import { boxOf, unsafe } from "../src/blueprint/catalog/boxes.ts";
import { problems, timeline, totalFrames, type Storyboard } from "../src/blueprint/storyboard.ts";
import { TEMPLATES, layoutOf, type TemplateId } from "../src/blueprint/templates/meta.ts";

const load = (): Storyboard =>
  JSON.parse(readFileSync(new URL("../src/blueprint/storyboards/synthetic.storyboard.json", import.meta.url), "utf8"));
const broken = (change: (sb: Storyboard) => void) => {
  const sb = load();
  change(sb);
  return problems(sb).join("\n");
};

test("the planner's storyboard is valid and starts each scene on its word", () => {
  assert.deepEqual(problems(load()), []);
  assert.deepEqual(timeline(load()).map((t) => t.from), [0, 122, 305, 520, 652]);
  assert.equal(totalFrames(load()), 809);
});

test("default and accepted objects rest inside the safe zone", () => {
  for (const [id, meta] of Object.entries(TEMPLATES)) {
    const slots = meta.places.filter((p) => p.slot);
    const picks = [{}, ...slots.flatMap((p) => p.accept!.map((o) => ({ [p.slot!]: o })))];
    for (const objects of picks) for (const p of layoutOf(id as TemplateId, objects)) assert.equal(unsafe(p), null, id);
  }
});

test("objects may not reach the logo, the captions or the side edges", () => {
  const lantern = { obj: { id: "lantern" as const }, x: 540, y: 1200 };
  const box = boxOf(lantern.obj);
  assert.equal(unsafe(lantern), null);
  assert.match(unsafe({ ...lantern, y: SAFE.bottom + 1 })!, /safe zone/);
  assert.match(unsafe({ ...lantern, y: SAFE.top - box.top - 1 })!, /safe zone/);
  assert.match(unsafe({ ...lantern, x: SAFE.left - box.left - 1 })!, /safe zone/);
  assert.match(unsafe({ ...lantern, x: SAFE.right - box.right + 1 })!, /safe zone/);
});

test("a bad storyboard is reported, not rendered", () => {
  assert.match(broken((sb) => { sb.scenes[1].template = "fireworks"; }), /unknown template/);
  assert.match(broken((sb) => { sb.scenes[1].start = { word: 999 }; }), /outside the transcript/);
  assert.match(broken((sb) => { delete sb.scenes[0].anchors.slide; }), /anchor "slide" is missing/);
  assert.match(broken((sb) => { sb.scenes[0].anchors.slide = 30; }), /falls outside the scene/);
  assert.match(broken((sb) => { sb.scenes[1] = { ...sb.scenes[0], start: sb.scenes[1].start }; }), /twice in a row/);
  assert.match(broken((sb) => { sb.scenes[1].start = 1; }), /allowed 3-6 s/);
  assert.match(broken((sb) => { sb.scenes[1].template = "calm-end"; }), /last scene/);
  assert.match(broken((sb) => { sb.scenes[0].objects = { subject: "dragon" }; }), /unknown object "dragon"/);
  assert.match(broken((sb) => { sb.scenes[0].objects = { subject: "kite" }; }), /does not fit slot/);
  assert.match(broken((sb) => { sb.scenes[0].objects = { hero: "ball" }; }), /unknown slot/);
  assert.match(broken((sb) => { sb.scenes = []; }), /no scenes/);
});

test("only a held scene may outlast its template", () => {
  const long = (hold: boolean) => broken((sb) => { sb.durationS += 8; sb.scenes[sb.scenes.length - 1].hold = hold; });
  assert.match(long(false), /allowed 3-6 s/);
  assert.equal(long(true), "");
});
