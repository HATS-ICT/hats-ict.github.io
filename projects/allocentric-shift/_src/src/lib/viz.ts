/** Linear scale from a numeric domain to a pixel range. */
export function linear([d0, d1]: readonly [number, number], [r0, r1]: readonly [number, number]) {
  return (v: number) => Math.round((r0 + ((v - d0) / (d1 - d0)) * (r1 - r0)) * 10) / 10;
}

/** Evenly spaced ticks, inclusive of both ends. */
export function ticks(d0: number, d1: number, step: number): number[] {
  const out: number[] = [];
  for (let v = d0; v <= d1 + step / 1e6; v += step) out.push(Number(v.toFixed(6)));
  return out;
}

export const fmt = (v: number, digits = 3) => v.toFixed(digits);
export const signed = (v: number, digits = 3) => `${v >= 0 ? "+" : "\u2212"}${Math.abs(v).toFixed(digits)}`;

/** Colors for the interactive figures. */
export const COLORS = {
  mark: "#008678",
  markSoft: "#68c9b9",
  base: "#74849b",
  baseSoft: "#c9d7e3",
  surface: "#ffffff",
  ink: "#0d2035",
  inkSecondary: "#465b74",
} as const;
