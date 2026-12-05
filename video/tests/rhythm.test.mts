// the viral standard of story reels: no framing rests longer than 3.5 s, the camera moves from frame 0, only the
// spoken word is lit, captions sit inside the Reels safe zone
import { test } from "node:test";
import assert from "node:assert/strict";
import { GOLD, activity, wordStyle, type Cue } from "../src/blueprint/captions.ts";
import { MAX_HOLD_S, SHOTS, beatFrames, cameraAt } from "../src/blueprint/rhythm.ts";
import { ACCENT_GAP_S, accents } from "../src/blueprint/foley.ts";
import { CAPTION, SAFE, SIGNATURE } from "../src/blueprint/safezone.ts";

const FPS = 30;

test("every scene is reframed at least every 3.5 s, on a word when one fits", () => {
  const words = Array.from({ length: 80 }, (_, i) => i * 13);
  for (const starts of [[0], [0, 90], [0, 180, 420], [0, 100, 212, 600]]) {
    const total = 900;
    const beats = beatFrames(starts, total, words, FPS);
    for (const s of starts) assert.ok(beats.includes(s));
    [...beats, total].slice(1).forEach((b, i) => assert.ok(b > beats[i] && b - beats[i] <= MAX_HOLD_S * FPS, `${starts}: ${beats}`));
  }
  assert.ok(beatFrames([0], 180, [0, 84, 170], FPS).includes(84));
  assert.deepEqual(beatFrames([0], 180, [], FPS), [0, 90]);
});

test("the camera glides from frame 0: always moving, never jumping, never showing an edge", () => {
  const beats = beatFrames([0, 150, 300], 450, [], FPS);
  let before = cameraAt(0, beats, 450);
  for (let f = 1; f < 450; f++) {
    const c = cameraAt(f, beats, 450);
    assert.notDeepEqual(c, before, `frame ${f}`);
    assert.ok(Math.abs(c.scale - before.scale) < 0.002 && Math.abs(c.x - before.x) < 1 && Math.abs(c.y - before.y) < 1, `jump at ${f}`);
    assert.ok(c.scale >= 1 && Math.abs(c.x) <= 540 * (c.scale - 1) + 1e-9 && Math.abs(c.y) <= 960 * (c.scale - 1) + 1e-9);
    before = c;
  }
  for (const s of SHOTS) assert.ok(Math.abs(s.x) <= 540 * (s.scale - 1) + 1e-9);
});

test("only the spoken word is bright; key words turn gold; the others are dim and soft", () => {
  const cue: Cue = { fromMs: 0, toMs: 2000, words: [{ text: "a", atMs: 60 }, { text: "b", atMs: 500, key: true }, { text: "c", atMs: 900 }] };
  const lit = (ms: number) => cue.words.map((_, i) => activity(cue, i, ms));
  assert.deepEqual(lit(0), [1, 0, 0]);
  assert.deepEqual(lit(700), [0, 1, 0]);
  assert.deepEqual(lit(1900), [0, 0, 1]);
  assert.deepEqual(wordStyle(1), { color: "#FFFFFF", opacity: 1, filter: undefined });
  assert.equal(wordStyle(1, true).color, GOLD);
  assert.equal(wordStyle(0, true).color, "#FFFFFF");
  assert.ok(wordStyle(0).opacity < 0.5 && /blur/.test(wordStyle(0).filter!));
});

test("sound marks only accents: no two within the gap, the turn to solid wins", () => {
  const events = [{ n: "draw", f: 0 }, { n: "impact", f: 70 }, { n: "chime", f: 90 }, { n: "whoosh", f: 100 }, { n: "draw", f: 200 }];
  assert.equal(ACCENT_GAP_S, 1);
  const kept = accents(events, (e) => e.f, (e) => e.n, FPS);
  assert.deepEqual(kept.map((e) => e.f), [0, 90, 200]);
  kept.slice(1).forEach((e, i) => assert.ok(e.f - kept[i].f >= ACCENT_GAP_S * FPS));
});

test("captions sit under the objects, above Instagram's interface, with one signature", () => {
  assert.ok(CAPTION.top >= SAFE.bottom && CAPTION.top + CAPTION.height <= 1920 * 0.8);
  assert.equal(CAPTION.maxLines, 2);
  assert.ok(CAPTION.width >= 740); // toBlocks measures the two lines at 740 px
  assert.equal(SIGNATURE, "@siroat_eshigi");
});
