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

/** Chart colors, validated with the dataviz palette checker (see README). */
export const COLORS = {
  mark: "#b3261e",
  markSoft: "#e8b4ae",
  base: "#8f8a85",
  baseSoft: "#d6d3d1",
  surface: "#ffffff",
  ink: "#1c1917",
  inkSecondary: "#57534e",
} as const;
