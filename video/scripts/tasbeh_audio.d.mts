export const SAMPLE_RATE: number;
export function synth(options: { tickFrames: number[]; durationInFrames: number; fps: number; rain: boolean }): [Float64Array, Float64Array];
