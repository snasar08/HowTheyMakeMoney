// World look round 2 (Dec 2), gap 1: the hero must not stand ALONE. Background people in OUR character style (makeExtra: round head, face, outline), with realistic varied
// skin tones and varied clothes that fit the place (shoppers in a store, suits in a boardroom, chefs in a kitchen, a queue down a long aisle), at several depths, small and
// off to the sides. They are ordinary set objects: the camera round's pickHidden still hides whatever stands between the lens and the hero's face.
// Deterministic (seeded); idle breathing/gestures are ticked by Ah.tsx through root.userData.extras.
import * as THREE from "three";
import { seeded } from "./common";
import { makeExtra, Look, Pose, Expr, Char } from "./char";
import type { SetObj, SetName } from "./sets";

export type Role = "shopper" | "worker" | "suit" | "chef" | "coat" | "student" | "athlete" | "guest" | "mechanic" | "guard" | "fan";
export type ExtraTick = { ch: Char; pose: Pose; expr: Expr; ph: number };

export const SKINS = ["#f1c9a0", "#e8bf94", "#d19a6a", "#c28a46", "#a8683a", "#84492a", "#5e3a26", "#3b2216"];   // realistic, evenly spread light -> dark
const HAIRS = ["#1a1410", "#2a1d16", "#3a2a20", "#5a3b2a", "#8a5a2a", "#c9a46a", "#7a7a7a", "#101010"];
const BRIGHT = ["#e5233b", "#2a9df4", "#ffc21f", "#3fbf6a", "#c77dff", "#ff8a1a", "#ff6fa5", "#37c8c8", "#f2f2f2"];
const DARKS = ["#1f2937", "#2b2f3a", "#3b3f4a", "#24304a", "#3a2f2f"];
const PANTS = ["#26324f", "#3a3a40", "#5a4a3a", "#1f2a44", "#4a5a6a", "#2c2c34"];
const ROLE: Record<Role, { body: string[]; legs: string[]; tie?: boolean; hat?: ("hair" | "cap")[]; hatColor?: string[]; poses: Pose[] }> = {
  shopper: { body: BRIGHT, legs: PANTS, hat: ["hair", "hair", "cap"], hatColor: BRIGHT, poses: ["stand", "stand", "talk", "phone", "think", "walk"] },
  worker: { body: ["#4a6fa5", "#6b7a8f", "#e8e8ee", "#7a4e3a", "#3f7f6a", "#a5513a"], legs: PANTS, tie: true, hat: ["hair"], poses: ["stand", "talk", "think", "phone", "stand"] },
  suit: { body: DARKS, legs: ["#1b1f2a", "#22252e"], tie: true, hat: ["hair"], poses: ["stand", "talk", "stand", "think", "shrug"] },
  chef: { body: ["#f6f6f6", "#ffffff", "#eeeeee"], legs: ["#2c2c34", "#444450"], hat: ["cap"], hatColor: ["#ffffff"], poses: ["stand", "talk", "stand", "think"] },
  coat: { body: ["#f4f6f8", "#e8eef2"], legs: PANTS, hat: ["hair"], poses: ["stand", "think", "talk", "stand"] },
  student: { body: BRIGHT, legs: PANTS, hat: ["hair", "hair", "cap"], hatColor: BRIGHT, poses: ["stand", "wave", "talk", "stand", "think"] },
  athlete: { body: ["#e5233b", "#2a7de0", "#ffc21f", "#3fbf6a", "#f2f2f2", "#ff8a1a"], legs: ["#1f2a44", "#2c2c34", "#f2f2f2"], hat: ["hair", "cap"], hatColor: BRIGHT, poses: ["stand", "stand", "talk", "think", "cheer"] },
  guest: { body: ["#7b1e3a", "#1f3a6a", "#2a2a3a", "#0f5a4a", "#6a2a7a", "#b8892a"], legs: ["#1b1f2a", "#22252e"], hat: ["hair"], poses: ["stand", "talk", "stand", "think"] },
  mechanic: { body: ["#2a5aa8", "#c43a2a", "#3a6a4a"], legs: ["#2a3a5a", "#3a3a40"], hat: ["cap", "hair"], hatColor: ["#e5233b", "#ffc21f", "#2a7de0"], poses: ["stand", "think", "talk"] },
  guard: { body: ["#1b2236", "#2a1f3a"], legs: ["#141418"], hat: ["cap"], hatColor: ["#1b2236"], poses: ["stand"] },
  fan: { body: ["#e5233b", "#ffffff", "#2a7de0", "#ffc21f"], legs: PANTS, hat: ["hair", "cap"], hatColor: ["#e5233b", "#2a7de0"], poses: ["cheer", "wave", "stand", "talk"] },
};
const EXPRS: Expr[] = ["smile", "neutral", "grin", "smile", "smug", "neutral"];

const pick = <T,>(r: () => number, a: T[]): T => a[Math.floor(r() * a.length) % a.length];

export const lookFor = (r: () => number, role: Role, body?: string): Look => {
  const R = ROLE[role], hat = pick(r, R.hat ?? ["hair"]) as Look["hat"];
  const l: Look = { body: body ?? pick(r, R.body), legs: pick(r, R.legs), skin: pick(r, SKINS), hat, hair: pick(r, HAIRS), glasses: r() < 0.14 ? "round" : "none" };
  if (hat === "cap") l.hatColor = pick(r, R.hatColor ?? BRIGHT);
  if (R.tie) l.tie = pick(r, ["#c0392b", "#2a7de0", "#f2c230", "#3a3a4a", "#7b3fe4"]);
  if (r() < 0.08) { l.beard = "stubble"; }
  return l;
};

let _blob: THREE.CircleGeometry | null = null;
/** one background person at (x, z) (floor y); registers its idle tick on `g.userData.extras` */
export const addExtra = (g: THREE.Object3D, o: { x: number; z: number; ry?: number; role: Role; r: () => number; body?: string; y?: number; s?: number; pose?: Pose }): Char => {
  const r = o.r, R = ROLE[o.role], ch = makeExtra(lookFor(r, o.role, o.body));
  const s = (o.s ?? 1) * (0.9 + r() * 0.16);
  ch.root.position.set(o.x, o.y ?? 0, o.z); ch.root.rotation.y = o.ry ?? 0; ch.root.scale.setScalar(s); ch.root.userData.noFly = true; ch.root.userData.extra = true;
  const blob = new THREE.Mesh(_blob ??= new THREE.CircleGeometry(0.34, 14), new THREE.MeshBasicMaterial({ color: "#10082a", transparent: true, opacity: 0.4, depthWrite: false }));
  blob.rotation.x = -Math.PI / 2; blob.position.y = 0.03; blob.scale.set(1, 0.7, 1); blob.userData.noFly = true; ch.root.add(blob);
  const pose = o.pose ?? pick(r, R.poses), expr = pick(r, EXPRS), ph = r() * 6;
  ch.set(ph, pose, expr, false);
  g.add(ch.root);
  const list = ((g.userData.extras ??= []) as ExtraTick[]); list.push({ ch, pose, expr, ph });
  return ch;
};

// ---------- finding free floor ----------
type Boxes = { floors: THREE.Box3[]; obst: THREE.Box3[] };
const _s = new THREE.Vector3();
const collect = (root: THREE.Object3D): Boxes => {
  root.updateMatrixWorld(true);
  const floors: THREE.Box3[] = [], obst: THREE.Box3[] = [];
  root.traverse((o) => {
    const m = o as THREE.Mesh; if (!m.isMesh || m.userData.pool || m.userData.extra) return;
    for (let p: THREE.Object3D | null = o; p; p = p.parent) if (p.userData.extra || !p.visible) return;
    if ((m as unknown as THREE.InstancedMesh).isInstancedMesh) return;
    const b = new THREE.Box3().setFromObject(m); if (b.isEmpty()) return; b.getSize(_s);
    if (_s.x > 120 || _s.y > 60 || _s.z > 120) return;   // sky domes and ground planes of the outdoors
    if (_s.y < 0.9 && Math.max(_s.x, _s.z) >= 1.5 && b.min.y < 0.12 && b.max.y < 0.7) { floors.push(b); return; }
    if (b.max.y < 0.2 || b.min.y > 2.1) return;
    obst.push(b);
  });
  return { floors, obst };
};
const onFloor = (B: Boxes, x: number, z: number, pad: number): boolean => {
  if (!B.floors.some((f) => x > f.min.x + 0.2 && x < f.max.x - 0.2 && z > f.min.z + 0.2 && z < f.max.z - 0.2)) return false;
  return !B.obst.some((b) => x > b.min.x - pad && x < b.max.x + pad && z > b.min.z - pad && z < b.max.z + pad);
};

export type Band = { x: [number, number]; z: [number, number]; n: number; role?: Role; sep?: number; s?: number; face?: number };
const taken = new WeakMap<object, [number, number][]>();

/** fill a band with people on free floor: |x| in x[0]..x[1] (both sides), z in z[0]..z[1] (z[0] nearer the lens) */
export const fillBand = (s: SetObj, B: Boxes, b: Band, role: Role, r: () => number): number => {
  const sep = b.sep ?? 1.15; let placed = 0;
  const list = taken.get(s) ?? []; taken.set(s, list);
  const avoid: [number, number, number][] = [[0, 0, 1.25]];
  for (const k of Object.keys(s.spots)) { const p = s.spots[k]; if (p[1] < 1) avoid.push([p[0], p[2], 1.0]); }
  for (let t = 0; t < b.n * 40 && placed < b.n; t++) {
    const side = r() < 0.5 ? -1 : 1, x = side * (b.x[0] + r() * (b.x[1] - b.x[0])), z = b.z[0] + r() * (b.z[1] - b.z[0]);
    if (avoid.some(([ax, az, ar]) => Math.hypot(x - ax, z - az) < ar)) continue;
    if (list.some(([px, pz]) => Math.hypot(x - px, z - pz) < sep)) continue;
    if (!onFloor(B, x, z, 0.32)) continue;
    const ry = Math.max(-1.1, Math.min(1.1, Math.atan2(-x * 0.25, 2) + (r() - 0.5) * (b.face ?? 1.1)));
    addExtra(s.root, { x, z, ry, role: b.role ?? role, r, s: b.s ?? 1 });
    list.push([x, z]); placed++;
  }
  return placed;
};

/** a queue down the aisle: people one behind the other on two lanes, all looking at the lens-ward end */
const queue = (s: SetObj, B: Boxes, role: Role, r: () => number, x: number, z0: number, step: number, n: number) => {
  const list = taken.get(s) ?? []; taken.set(s, list);
  for (let i = 0; i < n; i++) {
    const xx = x + (r() - 0.5) * 0.5, zz = z0 - i * step - r() * 0.4;
    if (!onFloor(B, xx, zz, 0.3) || list.some(([px, pz]) => Math.hypot(xx - px, zz - pz) < 0.9)) continue;
    addExtra(s.root, { x: xx, z: zz, ry: (r() - 0.5) * 0.4, role, r, pose: "stand" }); list.push([xx, zz]);
  }
};

export type CrowdSpec = { role: Role; bands: Band[]; queue?: { x: number; z0: number; step: number; n: number }[] };
export const CROWD: Partial<Record<SetName, CrowdSpec>> = {
  boardroom: { role: "suit", bands: [{ x: [2.0, 4.8], z: [-2.5, -8.5], n: 4 }, { x: [1.2, 4.8], z: [-9, -18], n: 4, s: 0.95 }] },
  garage: { role: "mechanic", bands: [{ x: [2.0, 3.8], z: [-4.2, 1.5], n: 2 }] },
  factory: { role: "worker", bands: [{ x: [2.2, 13], z: [-8, -1], n: 6 }] },
  showroom: { role: "guest", bands: [{ x: [2.5, 12], z: [-10, 0.5], n: 6 }] },
  throne: { role: "guard", bands: [{ x: [3.0, 9], z: [-9, -2.5], n: 6 }] },
  stage: { role: "fan", bands: [{ x: [3.5, 9], z: [-9, -2], n: 4 }] },
  stall: { role: "shopper", bands: [{ x: [2.5, 9], z: [-6, 2], n: 5 }] },
  farm: { role: "worker", bands: [{ x: [3, 9], z: [-14, -4], n: 3 }] },
};

/** crowd bands for a set that got a deep hall: a few people in the room, many receding down the hall, plus a queue on one lane */
export const hallCrowd = (role: Role, side: number, z0: number, len: number): CrowdSpec => ({
  role,
  bands: [{ x: [2.0, Math.max(2.6, side - 0.9)], z: [-0.5, z0 + 0.9], n: 3, s: 1 }, { x: [1.5, Math.max(2.4, side - 1.2)], z: [z0 - 0.5, z0 - len * 0.45], n: 6, s: 1 }, { x: [1.4, Math.max(2.2, side - 1.4)], z: [z0 - len * 0.45, z0 - len + 3], n: 6, s: 1 }],
  queue: [{ x: side > 4 ? 1.7 : -1.5, z0: z0 - 1.8, step: 2.1, n: 6 }],
});

export const populate = (name: SetName, s: SetObj, hall?: CrowdSpec): void => {
  const spec = hall ?? CROWD[name]; if (!spec) return;
  const r = seeded(97 + name.length * 13 + name.charCodeAt(0));
  const B = collect(s.root);
  for (const b of spec.bands) fillBand(s, B, b, spec.role, r);
  for (const q of spec.queue ?? []) queue(s, B, spec.role, r, q.x, q.z0, q.step, q.n);
};

/** Ah.tsx: breathing / small gestures of every background person (cheap: a few dozen rigs) */
export const tickExtras = (root: THREE.Object3D, t: number): void => {
  const l = root.userData.extras as ExtraTick[] | undefined; if (!l) return;
  for (const e of l) e.ch.set(t + e.ph, e.pose, e.expr, false);
};
