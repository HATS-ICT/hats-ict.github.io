// Every number on the page comes from the ICLR 2027 paper. Each block names its source.
import cellsCsv from "./location_probe_cells.csv?raw";

export const ENCODERS = [
  { id: "clip", name: "CLIP" },
  { id: "dinov2", name: "DINOv2" },
  { id: "siglip2", name: "SigLIP2" },
  { id: "vjepa2", name: "V-JEPA2" },
] as const;
export type EncoderId = (typeof ENCODERS)[number]["id"];

export const HORIZONS = [0, 5, 10, 20] as const;
export type Target = "teammate" | "enemy";

export interface Cell {
  encoder: EncoderId;
  target: Target;
  horizon: number;
  n: [number, number];
  auroc: [number, number];
  aurocSd: [number, number];
  f1: [number, number];
  f1Sd: [number, number];
}

/** Location probe cells of the Mirage benchmark (Table 22, Fig. 4), from the paper's source data. */
export const CELLS: Cell[] = (() => {
  const [header, ...rows] = cellsCsv.trim().split(/\r?\n/);
  const cols = header.split(",");
  return rows.map((line) => {
    const v = Object.fromEntries(line.split(",").map((x, i) => [cols[i], x]));
    const m = /^(teammate|enemy)_location_(\d+)s$/.exec(v.task);
    if (!m) throw new Error(`unexpected task ${v.task}`);
    const num = (k: string) => Number(v[k]);
    return {
      encoder: v.model as EncoderId,
      target: m[1] as Target,
      horizon: Number(m[2]),
      n: [num("baseline_n"), num("cecl_n")],
      auroc: [num("baseline_auroc"), num("cecl_auroc")],
      aurocSd: [num("baseline_auroc_sd"), num("cecl_auroc_sd")],
      f1: [num("baseline_f1"), num("cecl_f1")],
      f1Sd: [num("baseline_f1_sd"), num("cecl_f1_sd")],
    };
  });
})();

/** Self-speed R² per encoder, unadapted vs CECL (Table 21). */
export const SELF_SPEED: { encoder: EncoderId; r2: [number, number] }[] = [
  { encoder: "clip", r2: [0.466, 0.344] },
  { encoder: "dinov2", r2: [0.42, 0.359] },
  { encoder: "siglip2", r2: [0.541, 0.402] },
  { encoder: "vjepa2", r2: [0.658, 0.424] },
];

/**
 * Match-held-out SigLIP2 study, other-player macro-AUROC (×100), mean over encoder seeds
 * (Appendix L, Tables 30 and 31). Per-seed values are reported for S, H and C only.
 */
export const HELD_OUT_ARMS = [
  { key: "frozen", label: "Frozen encoder", detail: "No adaptation", mean: 69.35, seeds: [] as number[] },
  { key: "single-view", label: "Same-clip pairing", detail: "One clip, two augmentations", mean: 69.77, seeds: [69.84, 70.04, 69.96, 69.6, 69.42] },
  { key: "time-shifted", label: "Time-shifted teammates", detail: "Same round, 10-20 s apart", mean: 70.93, seeds: [] },
  { key: "pseudo-teams", label: "Different rounds", detail: "Same side and round phase", mean: 72.34, seeds: [72.42, 72.2, 72.33, 72.54, 72.23] },
  { key: "synchronized-size-matched", label: "Synchronized, size-matched", detail: "Same moment, time-shifted group sizes", mean: 73.35, seeds: [] },
  { key: "synchronized", label: "Synchronized teammates", detail: "Same moment", mean: 73.4, seeds: [73.44, 73.2, 73.52, 73.3, 73.52] },
] as const;

/** ViZDoom Remedy Rush, normalized deterministic return, IQM [95% CI] over three seeds (Table 6, Appendix K). */
export const VIZDOOM = [
  { budget: "5M frames", rows: [
    { method: "MAPPO", iqm: 0.565, ci: [0.554, 0.58] },
    { method: "CECL-MAPPO", iqm: 0.734, ci: [0.729, 0.743] },
  ] },
  { budget: "10M frames", rows: [
    { method: "MAPPO", iqm: 0.685, ci: [0.673, 0.693] },
    { method: "CECL-MAPPO", iqm: 0.679, ci: [0.672, 0.684] },
  ] },
] as const;

/** X-EGO-CS Dataset at a glance (Sec. 3). */
export const STATS = [
  { value: "273", unit: "hours", label: "Synchronized multi-ego video" },
  { value: "101", unit: "matches", label: "High-skill Counter-Strike 2" },
  { value: "8", unit: "maps", label: "Benchmark on Mirage, replicated on Dust2 and Inferno" },
  { value: "720", unit: "players", label: "Unique players across 2,168 rounds" },
  { value: "33", unit: "tasks", label: "Linear probes on one egocentric observation" },
] as const;

/** Table 7, Appendix A. Each timed prediction counts as one probe. */
export const TASK_GROUPS = [
  { name: "Self", color: "#0663ae", example: "Where am I? How fast am I moving?", rows: [
    ["Region", "Multiclass", "Now, +5, +10, +20 s", 4],
    ["Kill", "Binary", "Within 5, 10, 20 s", 3],
    ["Death", "Binary", "Within 5, 10, 20 s", 3],
    ["In combat", "Binary", "Now", 1],
    ["Movement speed", "Regression", "Now", 1],
  ] },
  { name: "Teammate", color: "#007568", example: "Which regions do my teammates occupy?", rows: [
    ["Occupied regions", "Multi-label", "Now, +5, +10, +20 s", 4],
    ["In combat", "Binary", "Now", 1],
    ["Alive count", "Multiclass", "Now", 1],
    ["Movement speed", "Regression", "Now", 1],
  ] },
  { name: "Opponent", color: "#b51d47", example: "Where will opponents be in 10 seconds?", rows: [
    ["Occupied regions", "Multi-label", "Now, +5, +10, +20 s", 4],
    ["Alive count", "Multiclass", "Now", 1],
  ] },
  { name: "Global", color: "#7152a1", example: "Who will win the round?", rows: [
    ["Any kill", "Binary", "Within 5, 10, 20 s", 3],
    ["Bomb planted", "Binary", "Now", 1],
    ["Plant site", "Binary", "Eventual", 1],
    ["Will plant", "Binary", "Eventual", 1],
    ["Post-plant outcome", "Binary", "Eventual", 1],
    ["Round winner", "Binary", "Eventual", 1],
    ["Round outcome reason", "Multiclass", "Eventual", 1],
  ] },
] as const;
