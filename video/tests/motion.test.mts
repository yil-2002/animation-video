// node --test (Node 24 runs TypeScript directly): template motion rules that must never regress
import { test } from "node:test";
import assert from "node:assert/strict";
import { journeyPath, WALKER_FACING } from "../src/hybrid/motion.ts";

test("02_side_walking_fg.png faces left, so journey_walk moves him right -> left (deltaX < 0, no moonwalk)", () => {
  assert.equal(WALKER_FACING, "left");
  const start = journeyPath(0);
  const end = journeyPath(1);
  assert.ok(start.x > end.x, "startX > endX");
  assert.ok(end.x - start.x < 0, "deltaX must be < 0");
  for (let p = 0; p < 1; p += 0.05) assert.ok(journeyPath(p + 0.05).x <= journeyPath(p).x);
});

test("the place slides the other way (left -> right, bgDeltaX > 0)", () => {
  assert.ok(journeyPath(1).bgShift - journeyPath(0).bgShift > 0);
});

test("the walk stays inside the frame", () => {
  assert.ok(journeyPath(0).x <= 930 && journeyPath(1).x >= 150);
});

import { videoShots, SHOT_S, VEO_CLIP_S } from "../src/hybrid/motion.ts";

test("a Veo clip is cut into 2-3 s shots that tile the scene and stay inside the 8 s clip", () => {
  const fps = 30;
  for (const frames of [90, 180, 255, 300]) {
    const shots = videoShots(frames, fps, 7);
    assert.equal(shots[0].from, 0);
    assert.equal(shots.reduce((a, s) => a + s.dur, 0), frames);
    for (let j = 1; j < shots.length; j++) assert.equal(shots[j].from, shots[j - 1].from + shots[j - 1].dur);
    for (const s of shots) {
      assert.ok(s.dur / fps >= 2 && s.dur / fps <= 4.1, `shot ${s.dur / fps}s`);
      assert.ok(s.trim >= 0 && s.trim + s.dur <= Math.round(VEO_CLIP_S * fps) + Math.round(1.4 * fps));
    }
    if (shots.length > 1) assert.notEqual(shots[0].zoom, shots[1].zoom); // wide <-> zoom-in crop
  }
  assert.ok(SHOT_S >= 2 && SHOT_S <= 3);
});

test("a cached clip re-used by another reel gets other cuts", () => {
  assert.notDeepEqual(videoShots(240, 30, 3).map((s) => s.trim), videoShots(240, 30, 11).map((s) => s.trim));
});
