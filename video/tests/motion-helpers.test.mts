import { test } from "node:test";
import assert from "node:assert/strict";
import { evolvePath, getLength } from "@remotion/paths";
import { along, drawStroke, handover, morph, morphChain, pathLength } from "../src/lib/motionPaths.ts";
import { breathe, gesture, headTurn } from "../src/lib/characterMotion.ts";

const A = "M 0 0 L 100 0 L 100 100";
const B = "M 0 0 L 50 80 L 200 100";

test("the cached stroke is exactly evolvePath", () => {
  assert.equal(pathLength(A), getLength(A));
  for (const p of [0, 0.001, 0.37, 1]) assert.deepEqual(drawStroke(A, p), evolvePath(p, A));
});

test("morphs start and end on their shapes and clamp outside", () => {
  assert.equal(morph(A, B, -1), A);
  assert.equal(morph(A, B, 2), B);
  assert.notEqual(morph(A, B, 0.5), A);
  assert.equal(morphChain([A, B, A], 1), B);
  assert.equal(morphChain([A], 3), A);
  assert.equal(handover(A, B, 0), A);
  assert.equal(handover(A, B, 14), B);
  assert.deepEqual(along(A, 0.5), { x: 100, y: 0, angle: along(A, 0.5).angle });
});

test("figures never freeze and never jump", () => {
  const keys: [number, number][] = [[10, 0], [40, 1], [90, -0.5]];
  for (let f = 1; f < 150; f++) {
    assert.ok(Math.abs(breathe(f).lift - breathe(f - 1).lift) < 0.5);
    assert.ok(Math.abs(headTurn(f, keys).turn - headTurn(f - 1, keys).turn) < 0.12);
    assert.ok(Math.abs(gesture(f, 20) - gesture(f - 1, 20)) < 0.16);
  }
  assert.notEqual(breathe(0).lift, breathe(10).lift);
  assert.ok(Math.abs(headTurn(40, keys).turn - 1) < 0.07);
  assert.equal(gesture(0, 20), 0);
  assert.ok(Math.abs(gesture(50, 20) - 1) < 0.03);
  assert.equal(gesture(200, 20), 0);
});
