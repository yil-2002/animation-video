export function parse(argv: string[]): {
  help?: boolean;
  props: { tempo: number };
  plan: { tickFrames: number[]; durationInFrames: number };
  out: string;
};
