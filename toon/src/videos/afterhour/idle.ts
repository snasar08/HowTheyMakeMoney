// Dec 7: the idle measure, shared by the render probe (probe.ts) and its check (idle.check.ts).
// Dec 11 (nintendo229: he stood with his arms hanging and the probe said 1.3 m "moving"; ported from LIVE IT L8): what Sam sees is HIS ARMS working. Sampled at 10 Hz over the last 0.6 s:
//   arms = the summed path of the two HANDS (as before) measured in HIS BODY FRAME (probe.ts reports l / r root-local: a walk, a bounce or a body sway moves the whole rig and the hands with it, that is not an action),
//   body = his real ground travel (x / z of the root; a vertical bounce of the rig is not travel; the head / mouth no longer counts: a nod is not an action).
// Dec 11 (B8, nintendo229 shots 2 / 14 / 18: standing, arms hanging, and still 0.7-1.4): a hand only counts while it is INSIDE the picture (it works off-screen = he stands), and the probe judges the cut's LAST 0.6 s too (min of the two windows), not only the 25 % frame.
// Dec 11 (B10): body travel is credited only on segments where he WALKS (a walking pose at either end; a standing rig's sway, step or bounce is no action).
// motion = max(arms, body), metres per 0.6 s; idle below 0.18 (unchanged).
export type P3 = [number, number, number];
export type IdleSample = { l: P3; r: P3; m: P3; root: P3; /** Dec 11: the hand is inside the picture (probe.ts); a hand off-screen is not an action Sam can see */ lv?: boolean; rv?: boolean; /** Dec 11 (B10): the hero is in a walking pose at this sample */ walk?: boolean };
export const WALK_POSES = new Set(["walk", "run", "dribble", "jump", "dunk"]);      // Dec 11 (B10, ported from LIVE IT L18): ground travel is credited only for these poses; a standing rig's sway / step / bounce is not an action (nintendo229 shots 2 / 14 / 18: standing and smiling, 0.6-1.9 m)
export const IDLE_DT = 0.1, IDLE_WINDOW = 0.6, IDLE_MIN = 0.18;
const dist = (a: P3, b: P3) => Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2]);
export function armMotion(s: IdleSample[]): number {
  let l = 0, r = 0;
  for (let i = 1; i < s.length; i++) { if (s[i].lv !== false && s[i - 1].lv !== false) l += dist(s[i].l, s[i - 1].l); if (s[i].rv !== false && s[i - 1].rv !== false) r += dist(s[i].r, s[i - 1].r); }
  return l + r;
}
export function bodyMotion(s: IdleSample[]): number {
  let b = 0;
  for (let i = 1; i < s.length; i++) if (s[i].walk !== false || s[i - 1].walk !== false) b += Math.hypot(s[i].root[0] - s[i - 1].root[0], s[i].root[2] - s[i - 1].root[2]);
  return b;
}
export function idleMotion(s: IdleSample[]): number { return Math.max(armMotion(s), bodyMotion(s)); }
