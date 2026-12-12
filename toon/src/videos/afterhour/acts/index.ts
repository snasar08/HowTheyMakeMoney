import type { ActDef } from "./types";
import { SPORTS } from "./sports";
import { DAILY } from "./daily";
import { SPORTS2 } from "./sports2";
import { BIZ } from "./biz";
import { CREATOR, cashInsert } from "./creator";
import { FOOD } from "./food";
import { SPORTS3 } from "./sports3";
import { SPORTS4 } from "./sports4";
import { EVERYDAY } from "./everyday";
import { BUILD } from "./build";
import { LIVE } from "./live";
import { LIVE2 } from "./live2";
import { LIVE3 } from "./live3";
import loopsJson from "./act_loops.json";
export type { ActCtx, ActRun, ActDef } from "./types";
const RAW_ACTS: Record<string, ActDef> = { ...SPORTS, ...DAILY, ...SPORTS2, ...BIZ, ...CREATOR, ...FOOD, ...SPORTS3, ...SPORTS4, ...EVERYDAY, ...BUILD, ...LIVE, ...LIVE2, ...LIVE3 };
// Dec 12 (L32): an act whose pose repeats seamlessly (act_loops.json) keeps doing its own hand work for as long as the cut runs, instead of holding its last pose
const LOOPS = (loopsJson as { loops: Record<string, [number, number]> }).loops;
export const ACTS: Record<string, ActDef> = Object.fromEntries(Object.entries(RAW_ACTS).map(([k, d]) => { const lp = LOOPS[k]; if (!lp) return [k, d]; const [a, b] = lp; return [k, { ...d, build: (c) => { const r = d.build(c); return { ...r, tick: (t: number) => r.tick(t < b ? t : a + ((t - a) % (b - a))) }; } } as ActDef]; }));   // SPORTS3: its golf_swing / count_cash replace the Nov 27 failures; SPORTS4: football_catch, gym_flip, swim, boxing_combo
const CC0 = ACTS.count_cash; if (CC0) ACTS.count_cash = { ...CC0, build: (c) => (c.arg?.pins ? cashInsert(c) : CC0.build(c)) };      // Dec 8: the cash hand INSERT is the shared insert rig (fanned notes), not a camera on the act
