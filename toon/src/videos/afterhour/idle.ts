// Dec 7: the idle measure, shared by the render probe (probe.ts) and its check (idle.check.ts).
// Sampled at 10 Hz over the last 0.6 s (the old 4 coarse samples ALIASED real thumb presses). Each hand is measured RELATIVE TO THE PAIR'S MIDPOINT, so both hands carrying an object up and down together is
// not an action, while a hand working on the object (a press, a grip sliding, cards dealt) is. motion = max(sum of the two hands' relative path lengths, mouth path, root path), in metres per 0.6 s; idle below 0.18.
export type P3 = [number, number, number];
export type IdleSample = { l: P3; r: P3; m: P3; root: P3; /** Dec 11 (WORLD w22): the hand is SEEN in the picture (undefined = seen) */ lv?: boolean; rv?: boolean };
export const IDLE_DT = 0.1, IDLE_WINDOW = 0.6, IDLE_MIN = 0.18;
const dist = (a: P3, b: P3) => Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2]);
const rel = (h: P3, o: P3): P3 => [(h[0] - o[0]) / 2, (h[1] - o[1]) / 2, (h[2] - o[2]) / 2];   // hand minus the midpoint of the pair
// Dec 11 (WORLD w22, tighten only): a hand counts only over steps where it is seen in both samples; `tracked` (a picture the lens follows him in) credits no mouth / root path
export function idleMotion(s: IdleSample[], tracked = false): number {
  let hands = 0, mouth = 0, root = 0;
  for (let i = 1; i < s.length; i++) {
    if (s[i].lv !== false && s[i - 1].lv !== false) hands += dist(rel(s[i].l, s[i].r), rel(s[i - 1].l, s[i - 1].r));
    if (s[i].rv !== false && s[i - 1].rv !== false) hands += dist(rel(s[i].r, s[i].l), rel(s[i - 1].r, s[i - 1].l));
    if (!tracked) { mouth += dist(s[i].m, s[i - 1].m); root += dist(s[i].root, s[i - 1].root); }
  }
  return Math.max(hands, mouth, root);
}
