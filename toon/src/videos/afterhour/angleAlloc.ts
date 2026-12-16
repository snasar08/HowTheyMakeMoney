// Dec 16 (WORLD billy, five rounds of greedy per-shot angle fixes that each only MOVED the similar_shot look-alike: gates 49719361239 / 49758021620 / 49783300134): the camera azimuths of ONE line are chosen TOGETHER.
// The gate (pipeline/quality_gates.py similar_shot, YAW_APART = 25 deg): within one line a shot fails when one of the previous 2 shots has the same size class (wide / act; an insert is exempt) and the median camera yaw is < 25 deg apart.
// worldpic.ts gives every allocatable shot of a line a list of candidates (a swing `dd` of its azimuth and the camera yaw round the pad that swing REALISES inside the shot's face window, measured at the gate's two frames);
// this picks one candidate per shot so every same-class pair within 2 shots is as far apart as possible, as close to the requested (dd = 0) view as possible. Pure, no three.js: tests/test_world_angle_alloc.py runs it.

export type AllocCand = { dd: number; yaw: number };
/** cls 0 = insert / fixed exempt, 1 = act, 2 = wide; cands[0] must be the requested view (dd = 0) */
export type AllocPart = { cls: number; cands: AllocCand[] };

const TWO_PI = Math.PI * 2;
export const angDiff = (a: number, b: number): number => Math.abs(((a - b + Math.PI) % TWO_PI + TWO_PI) % TWO_PI - Math.PI);

/** the gate's pairs: (i, j) with j - i <= 2, the same size class, neither an insert */
export const gatePairs = (cls: number[]): [number, number][] => {
  const out: [number, number][] = [];
  for (let j = 0; j < cls.length; j++) for (let i = Math.max(0, j - 2); i < j; i++) if (cls[i] && cls[j] && cls[i] === cls[j]) out.push([i, j]);
  return out;
};

/** the smallest gap (rad) over the gate's pairs of a chosen yaw list (Infinity when there is no pair) */
export const minGap = (cls: number[], yaws: number[]): number => gatePairs(cls).reduce((m, [i, j]) => Math.min(m, angDiff(yaws[i], yaws[j])), Infinity);

/**
 * indexes of the chosen candidate per part. Walks the target gap down from `aim` in 1 degree steps: the first target some allocation reaches wins (so the result has the LARGEST minimum gap when the aim cannot be met),
 * and among the allocations that reach it the one with the least total deviation from the requested yaw (cands[0]) is taken. aim defaults to 28 deg (the gate wants 25).
 */
export const allocateAngles = (parts: AllocPart[], aim = 28 * Math.PI / 180): number[] => {
  const n = parts.length, cls = parts.map((p) => p.cls), pairs = gatePairs(cls);
  const base = parts.map((p) => p.cands[0].yaw);
  if (!pairs.length) return parts.map(() => 0);
  const dev = parts.map((p) => p.cands.map((c) => angDiff(c.yaw, p.cands[0].yaw)));
  const prevOf: number[][] = parts.map((_, j) => pairs.filter((q) => q[1] === j).map((q) => q[0]));
  void base;
  for (let t = Math.round(aim * 180 / Math.PI); t >= 0; t--) {
    const target = t * Math.PI / 180 - 1e-9;
    let bestCost = Infinity, best: number[] | null = null;
    const pick: number[] = new Array(n).fill(0);
    const go = (j: number, cost: number) => {
      if (cost >= bestCost - 1e-12) return;
      if (j === n) { bestCost = cost; best = pick.slice(); return; }
      const order = parts[j].cands.map((_, k) => k).sort((a, b) => dev[j][a] - dev[j][b]);
      for (const k of order) {
        if (cost + dev[j][k] >= bestCost - 1e-12) break;
        let ok = true;
        for (const i of prevOf[j]) if (angDiff(parts[i].cands[pick[i]].yaw, parts[j].cands[k].yaw) < target) { ok = false; break; }
        if (!ok) continue;
        pick[j] = k; go(j + 1, cost + dev[j][k]);
      }
    };
    go(0, 0);
    if (best) return best;
  }
  return parts.map(() => 0);
};
