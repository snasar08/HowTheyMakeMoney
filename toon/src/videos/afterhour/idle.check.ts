import { idleMotion, IDLE_DT, IDLE_MIN, type IdleSample, type P3 } from "./idle.ts";
const run = (f: (t: number) => { l: P3; r: P3 }) => { const s: IdleSample[] = []; for (let t = 0; t <= 0.6001; t += IDLE_DT) { const h = f(t); s.push({ ...h, m: [0, 1.5, 0], root: [0, 0, 0] }); } return idleMotion(s); };
const press = (t: number) => ({ l: [-0.1, 0.8 - 0.07 * Math.max(0, -Math.sin(t * 9 + 0.5)), 0] as P3, r: [0.1, 0.8 - 0.07 * Math.max(0, Math.sin(t * 9 + 0.5)), 0] as P3 });
const still = run(() => ({ l: [-0.1, 0.8, 0], r: [0.1, 0.8, 0] }));
const carried = run((t) => ({ l: [-0.1, 0.8 + 0.4 * Math.sin(t * 4.5), 0], r: [0.1, 0.8 + 0.4 * Math.sin(t * 4.5), 0] }));   // both hands lift the object together: not an action
const pressing = run(press);
const onehand = run((t) => ({ l: [-0.1, 0.8, 0], r: [0.1 + 0.25 * Math.sin(t * 5), 0.8, 0] }));
console.log(JSON.stringify({ still, carried, pressing, onehand }));
if (!(still < IDLE_MIN && carried < IDLE_MIN && pressing >= IDLE_MIN && onehand >= IDLE_MIN)) { console.error("idle check FAILED"); (globalThis as { Deno?: { exit(n: number): void } }).Deno?.exit(1); }
