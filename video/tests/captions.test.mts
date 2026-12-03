// Arabic caption blocks of the blueprint reel read right to left; the pipeline's -14 LUFS voice keeps the
// approved effect balance
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { captionStyle, cuesOf } from "../src/blueprint/captions.ts";
import { REF_LUFS, sfxGain, voiceGain } from "../src/blueprint/mix.ts";

const word = (text: string, startMs: number, highlight = true) => ({ text, startMs, endMs: startMs + 300, highlight });
const block = (rtl: boolean, words: ReturnType<typeof word>[]) => ({ words, showMs: words[0].startMs, hideMs: words[words.length - 1].endMs, rtl });

test("an Arabic block is right to left in Amiri, keeps its word order and has no key colour", () => {
  const spoken = [word("الحمد", 0), word("لله", 400), word("shukr", 900)];
  const [ar, uz] = cuesOf([block(true, spoken.slice(0, 2)), block(false, spoken.slice(2))], spoken);
  assert.equal(ar.rtl, true);
  assert.deepEqual(ar.words.map((w) => w.text), ["الحمد", "لله"]); // logical order: the browser lays it out RTL
  assert.deepEqual(ar.words.map((w) => w.key), [false, false]);
  assert.equal(uz.words[0].key, true);
  assert.deepEqual([captionStyle(ar.rtl).direction, captionStyle(ar.rtl).lang, captionStyle(ar.rtl).fontFamily], ["rtl", "ar", "Amiri"]);
  assert.deepEqual([captionStyle(uz.rtl).direction, captionStyle(uz.rtl).fontFamily], ["ltr", "Inter"]);
});

test("the caption families are the ones theme.ts loads", () => {
  const theme = readFileSync(new URL("../src/theme.ts", import.meta.url), "utf8");
  for (const rtl of [true, false]) assert.ok(theme.includes(`= "${captionStyle(rtl).fontFamily}"`));
});

test("the effects follow the measured voice loudness, within 6 dB", () => {
  assert.equal(voiceGain(undefined), 1);
  assert.equal(voiceGain(REF_LUFS), 1);
  assert.ok(Math.abs(20 * Math.log10(voiceGain(-14) / voiceGain(REF_LUFS)) - 0.3) < 1e-9);
  assert.ok(Math.abs(20 * Math.log10(voiceGain(0)) - 6) < 1e-9 && Math.abs(20 * Math.log10(voiceGain(-60)) + 6) < 1e-9);
  assert.ok(sfxGain("materialize_chime") < 0.5 && sfxGain("ambient_bed") === 1);
});
