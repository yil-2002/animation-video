// node --test (Node 24 runs TypeScript directly): template motion rules that must never regress
import { test } from "node:test";
import assert from "node:assert/strict";
import { journeyPath, WALKER_FACING } from "../src/hybrid/motion.ts";

test("02_side_walking_fg.png faces right, so journey_walk moves him to the right (no moonwalk)", () => {
  assert.equal(WALKER_FACING, "right");
  const start = journeyPath(0);
  const end = journeyPath(1);
  assert.ok(end.x - start.x > 0, "deltaX must be > 0");
  for (let p = 0; p < 1; p += 0.05) assert.ok(journeyPath(p + 0.05).x >= journeyPath(p).x);
});

test("the place slides the other way (right -> left) for a natural forward walk", () => {
  assert.ok(journeyPath(1).bgShift < journeyPath(0).bgShift);
});

test("the walk stays inside the frame", () => {
  assert.ok(journeyPath(0).x >= 150 && journeyPath(1).x <= 930);
});
