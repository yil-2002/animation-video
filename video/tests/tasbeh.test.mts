import assert from "node:assert/strict";
import { test } from "node:test";
import { parse } from "../scripts/tasbeh.mjs";
import { SAMPLE_RATE, synth } from "../scripts/tasbeh_audio.mjs";
import { countAt, FPS, strandAt, timeline } from "../src/tasbeh/timeline.ts";

test("33 x 0.95 s gives a 34 s video with ticks on whole frames", () => {
  const { tickFrames, durationInFrames } = timeline(33, 0.95);
  assert.equal(durationInFrames, 34 * FPS);
  assert.deepEqual([tickFrames[0], tickFrames[1], tickFrames[32]], [60, 117, 1884]);
});

test("the bead lands and the counter changes on the tick frame", () => {
  const { tickFrames } = timeline(33, 0.95);
  assert.equal(countAt(tickFrames, 59), 0);
  assert.equal(countAt(tickFrames, 60), 1);
  assert.equal(strandAt(tickFrames, 0), -1);
  for (const [i, frame] of tickFrames.entries()) assert.ok(Math.abs(strandAt(tickFrames, frame) - i) < 0.001, `tick ${i}`);
  for (let f = 1; f < 34 * FPS; f++) assert.ok(Math.abs(strandAt(tickFrames, f) - strandAt(tickFrames, f - 1)) < 0.25, `jump at ${f}`);
});

test("every tick starts on its exact audio sample", () => {
  const plan = timeline(3, 1.3);
  const quiet = synth({ ...plan, tickFrames: [], fps: FPS, rain: false });
  const loud = synth({ ...plan, fps: FPS, rain: false });
  for (const frame of plan.tickFrames) {
    const start = Math.round((frame / FPS) * SAMPLE_RATE);
    // before the tick only the duck ramp differs (it can only lower the bed); the click itself starts on `start`
    assert.ok(Math.abs(loud[0][start - 1]) <= Math.abs(quiet[0][start - 1]) + 1e-12);
    assert.ok(Math.abs(loud[0][start] - quiet[0][start] * 0.55) > 0.01);
  }
});

test("CLI arguments are validated", () => {
  const job = parse(["--zikr", "salovat", "--count", "100", "--theme", "warm_mihrab"]);
  assert.equal(job.props.tempo, 3.4);
  assert.equal(job.plan.tickFrames.length, 100);
  for (const bad of [["--zikr", "x"], ["--theme", "x"], ["--count", "0"], ["--count", "2.5"], ["--tempo", "0.1"]]) assert.throws(() => parse(bad));
});
