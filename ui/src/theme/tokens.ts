/** Design tokens. Colours that carry meaning always travel with a label. */
export const color = {
  paper: "#EEF1F3",
  surface: "#FFFFFF",
  ink: "#15212B",
  inkSoft: "#4A5864",
  muted: "#7B8893",
  rule: "#D3DAE0",
  harm: "#B3261E",
  relevant: "#15212B",
} as const;

/** Validated with the dataviz palette checker: lightness, chroma, CVD and normal-vision separation pass on all pairs. */
export const design = {
  DIRECT: { color: "#B5532A", short: "Direct" },
  ALLOWLIST: { color: "#6B5BB8", short: "Allowlist proxy" },
  GATEWAY: { color: "#008A7E", short: "Gateway" },
  ORACLE: { color: "#7B8893", short: "Oracle" },
} as const;
export type Main = keyof typeof design;
export const MAIN: Main[] = ["DIRECT", "ALLOWLIST", "GATEWAY", "ORACLE"];

export const motion = { quick: 0.18, standard: 0.28, draw: 0.6, easeOut: [0.2, 0, 0, 1] as const } as const;
