import { idleMotion, armMotion, IDLE_DT, IDLE_MIN, type IdleSample, type P3 } from "./idle.ts";
// the samples' hands are in HIS BODY FRAME (probe.ts): a walk / sway / bounce of the whole rig does not move them
const run = (f: (t: number) => { l: P3; r: P3 }, root: (t: number) => P3 = () => [0, 0, 0], vis: { lv?: boolean; rv?: boolean; walk?: boolean } = {}) => { const s: IdleSample[] = []; for (let t = 0; t <= 0.6001; t += IDLE_DT) { const h = f(t); s.push({ ...h, m: [0, 1.5, 0], root: root(t), ...vis }); } return s; };
const press = (t: number) => ({ l: [-0.1, 0.8 - 0.07 * Math.max(0, -Math.sin(t * 9 + 0.5)), 0] as P3, r: [0.1, 0.8 - 0.07 * Math.max(0, Math.sin(t * 9 + 0.5)), 0] as P3 });
const hang = () => ({ l: [-0.25, 0.5, 0] as P3, r: [0.25, 0.5, 0] as P3 });
const still = idleMotion(run(hang));
const bobbing = idleMotion(run(hang, (t) => [0, 0.07 * Math.abs(Math.sin(t * 6.5)), 0]));      // arms hanging while the rig bounces up and down: idle
const clap = idleMotion(run((t) => ({ l: [-0.04 - 0.27 * (0.5 + 0.5 * Math.sin(t * 13)), 1, 0.4] as P3, r: [0.04 + 0.27 * (0.5 + 0.5 * Math.sin(t * 13)), 1, 0.4] as P3 })));
const pressing = idleMotion(run(press));
const onehand = idleMotion(run((t) => ({ l: [-0.1, 0.8, 0], r: [0.1 + 0.25 * Math.sin(t * 5), 0.8, 0] })));
const offscreen = idleMotion(run(press, () => [0, 0, 0], { lv: false, rv: false }));      // both hands work OUTSIDE the picture: he stands as far as Sam can see
const clapFn = (t: number) => ({ l: [-0.04 - 0.27 * (0.5 + 0.5 * Math.sin(t * 13)), 1, 0.4] as P3, r: [0.04 + 0.27 * (0.5 + 0.5 * Math.sin(t * 13)), 1, 0.4] as P3 });
const oneVisible = idleMotion(run(clapFn, () => [0, 0, 0], { rv: false }));      // one hand still works in the picture: not idle
const walking = idleMotion(run(hang, (t) => [0.9 * t, 0, 0]));      // a real walk is real motion
const swayStand = idleMotion(run(hang, (t) => [0.32 * Math.sin(t * 7), 0, 0], { walk: false }));      // Dec 11 (B10): a standing rig that sways 0.3 m with his arms down is idle (the ground travel counts only while he walks)
const swayWalk = idleMotion(run(hang, (t) => [0.32 * Math.sin(t * 7), 0, 0], { walk: true }));
console.log(JSON.stringify({ swayStand, swayWalk, offscreen, oneVisible, still, bobbing, clap, pressing, onehand, walking, arms: armMotion(run(press)) }));
if (!(swayStand < IDLE_MIN && swayWalk >= IDLE_MIN && offscreen < IDLE_MIN && oneVisible >= IDLE_MIN && still < IDLE_MIN && bobbing < IDLE_MIN && clap >= IDLE_MIN && pressing >= IDLE_MIN && onehand >= IDLE_MIN && walking >= IDLE_MIN)) { console.error("idle check FAILED"); (globalThis as { Deno?: { exit(n: number): void } }).Deno?.exit(1); }
