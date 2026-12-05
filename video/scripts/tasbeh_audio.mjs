// Synthesised tasbeh sound: bead ticks on exact sample positions over rain and quiet air. No music.
import { writeFileSync } from "node:fs";

export const SAMPLE_RATE = 48000;

const rng = (seed) => () => {
  seed = (seed + 0x6d2b79f5) | 0;
  let t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
  t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
  return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
};

const BED_GAIN = 2.2; // puts rain/air near the loudness target, so mastering does not crush the ticks
const TICK_GAIN = 0.4;

const onePole = (hz) => {
  const a = 1 - Math.exp((-2 * Math.PI * hz) / SAMPLE_RATE);
  let y = 0;
  return (x) => (y += a * (x - y));
};

/** Two wooden/resin beads meeting: a 2 ms noise edge and a few fast-decaying resonances. */
const tick = (out, start, random, { gain = 1, pitch = 1 } = {}) => {
  const detune = pitch * (0.96 + random() * 0.08);
  const modes = [[820, 0.5, 0.045], [2150, 0.55, 0.022], [3480, 0.34, 0.012], [5300, 0.16, 0.007]];
  const pan = 0.45 + random() * 0.1;
  for (let i = 0; i < SAMPLE_RATE * 0.2 && start + i < out[0].length; i++) {
    const t = i / SAMPLE_RATE;
    let v = (random() * 2 - 1) * Math.exp(-t / 0.0012) * 0.5;
    for (const [hz, amp, decay] of modes) v += Math.sin(2 * Math.PI * hz * detune * t) * amp * Math.exp(-t / decay);
    v *= gain * TICK_GAIN;
    out[0][start + i] += v * (1 - pan) * 2;
    out[1][start + i] += v * pan * 2;
  }
};

export const synth = ({ tickFrames, durationInFrames, fps, rain }) => {
  const length = Math.round((durationInFrames / fps) * SAMPLE_RATE);
  const out = [new Float64Array(length), new Float64Array(length)];

  out.forEach((channel, c) => {
    const random = rng(101 + c);
    const rainHigh = onePole(500);
    const rainLow = onePole(5200);
    const airA = onePole(260);
    const airB = onePole(260);
    for (let i = 0; i < length; i++) {
      const t = i / SAMPLE_RATE;
      const white = random() * 2 - 1;
      const swell = 0.8 + 0.2 * Math.sin(t * 0.45 + c) * Math.sin(t * 0.17);
      let v = airB(airA(random() * 2 - 1)) * 0.32 * swell; // quiet air / far wind
      if (rain) v += rainLow(white - rainHigh(white)) * 0.11 * (0.92 + 0.08 * Math.sin(t * 0.9 + c * 2));
      channel[i] = v;
    }
    if (rain) {
      // single drops close to the listener
      for (let n = 0; n < (length / SAMPLE_RATE) * 16; n++) {
        const start = Math.floor(random() * length);
        const hz = 1500 + random() * 2800;
        const amp = 0.012 + random() ** 3 * 0.05;
        for (let i = 0; i < 700 && start + i < length; i++) {
          channel[start + i] += Math.sin((2 * Math.PI * hz * i) / SAMPLE_RATE) * amp * Math.exp(-i / 140);
        }
      }
    }
  });

  // the bed steps back for a moment under every tick
  const duck = new Float64Array(length).fill(1);
  for (const frame of tickFrames) {
    const start = Math.round((frame / fps) * SAMPLE_RATE);
    for (let i = -240; i < SAMPLE_RATE * 0.35 && start + i < length; i++) {
      if (start + i < 0) continue;
      const depth = i < 0 ? 1 + i / 240 : Math.exp(-i / (SAMPLE_RATE * 0.09));
      duck[start + i] = Math.min(duck[start + i], 1 - 0.45 * depth);
    }
  }
  for (const channel of out) for (let i = 0; i < length; i++) channel[i] *= BED_GAIN * duck[i];

  const random = rng(7);
  tickFrames.forEach((frame, i) => {
    const start = Math.round((frame / fps) * SAMPLE_RATE);
    tick(out, start, random);
    // the imama closes the round with a deeper double click
    if (i === tickFrames.length - 1) tick(out, start + Math.round(0.16 * SAMPLE_RATE), random, { gain: 0.8, pitch: 0.62 });
  });

  const fadeIn = SAMPLE_RATE * 0.4;
  const fadeOut = SAMPLE_RATE * 0.9;
  for (const channel of out) {
    for (let i = 0; i < length; i++) channel[i] *= Math.min(1, i / fadeIn, (length - 1 - i) / fadeOut);
  }
  return out;
};

export const writeWav = (path, [left, right]) => {
  const data = Buffer.alloc(left.length * 8);
  for (let i = 0; i < left.length; i++) {
    data.writeFloatLE(left[i], i * 8);
    data.writeFloatLE(right[i], i * 8 + 4);
  }
  const header = Buffer.alloc(44);
  header.write("RIFF", 0);
  header.writeUInt32LE(36 + data.length, 4);
  header.write("WAVEfmt ", 8);
  header.writeUInt32LE(16, 16);
  header.writeUInt16LE(3, 20); // 32-bit float
  header.writeUInt16LE(2, 22);
  header.writeUInt32LE(SAMPLE_RATE, 24);
  header.writeUInt32LE(SAMPLE_RATE * 8, 28);
  header.writeUInt16LE(8, 32);
  header.writeUInt16LE(32, 34);
  header.write("data", 36);
  header.writeUInt32LE(data.length, 40);
  writeFileSync(path, Buffer.concat([header, data]));
};
