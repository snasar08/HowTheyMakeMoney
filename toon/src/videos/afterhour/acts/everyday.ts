// Afterhour acts, everyday money actions (Nov 29, helper C: "more than just dancing characters").
// The hero DOES the verb of a non-sport line: hands a case over, pays at a counter, tosses a card into a drawer, scrolls a phone,
// opens a door and walks in, pulls out his empty pockets, picks an item off a shelf. Partners (cashier, receiver) react with their
// own gestures. Every act is a pure function of t (seconds into the shot) and ctx.seed; props follow the real hand meshes (arm IK).
// Generic shapes only: no logos, no brand text.
import * as THREE from "three";
import { toonMat, glowMat, outline, canvasTex, seeded } from "../common";
import { makeExtra } from "../char";
import type { Char, Look, Expr } from "../char";
import type { ActCtx, ActDef, ActRun } from "./types";

type V3 = [number, number, number];
const Vec = THREE.Vector3;
const PI = Math.PI;
const cl = (x: number, a = 0, b = 1) => Math.min(b, Math.max(a, x));
const sm = (x: number) => { x = cl(x); return x * x * (3 - 2 * x); };
const seg = (t: number, a: number, b: number) => sm((t - a) / (b - a));
const mix = (a: number, b: number, k: number) => a + (b - a) * k;
const back = (u: number) => { u = cl(u); return u <= 0 ? 0.001 : 1 + 2.2 * (u - 1) ** 3 + 1.2 * (u - 1) ** 2; };
const lerpV = (a: THREE.Vector3, b: THREE.Vector3, k: number) => a.clone().lerp(b, k);
const rigOf = (c: Char) => c.root.children[0] as THREE.Group;

// ---------------------------------------------------------------- arm IK (copy of the sports.ts / biz.ts one)
const DOWN = new Vec(0, -1, 0), _q = new THREE.Quaternion(), _q2 = new THREE.Quaternion();
function ik(c: Char, side: "l" | "r", tgt: THREE.Vector3, pole: V3) {
  const hand = c.hand(side), el = hand.parent!, sh = el.parent!;
  const L1 = el.position.length(), L2 = hand.position.length(), P0 = sh.position;
  const v = tgt.clone().sub(P0); let D = v.length(); D = Math.min(Math.max(D, 0.12), L1 + L2 - 0.004);
  const dir = v.normalize(), pl = new Vec(...pole);
  const aa = (L1 * L1 - L2 * L2 + D * D) / (2 * D), h = Math.sqrt(Math.max(0, L1 * L1 - aa * aa));
  const perp = pl.clone().addScaledVector(dir, -pl.dot(dir)).normalize();
  const E = P0.clone().addScaledVector(dir, aa).addScaledVector(perp, h);
  sh.quaternion.setFromUnitVectors(DOWN, E.clone().sub(P0).normalize());
  const hp = P0.clone().addScaledVector(dir, D);
  _q.copy(sh.quaternion).invert(); _q2.setFromUnitVectors(DOWN, hp.sub(E).normalize());
  el.quaternion.copy(_q.multiply(_q2));
}
const shY = (c: Char) => c.hand("r").parent!.parent!.position.y;
/** hand to a world point; the elbow bends towards `pole` (rig space) */
const armW = (c: Char, side: "l" | "r", p: THREE.Vector3, pole?: V3) => {
  const rig = rigOf(c); c.root.updateMatrixWorld(true);
  const s = side === "r" ? 1 : -1;
  ik(c, side, rig.worldToLocal(p.clone()), pole ?? [s * 1.2, -0.8, -0.3]);
};
/** which hand is on the side of a world point (rig x >= 0 -> "r") */
const sideTo = (c: Char, p: THREE.Vector3): "l" | "r" => { c.root.updateMatrixWorld(true); return rigOf(c).worldToLocal(p.clone()).x >= 0 ? "r" : "l"; };
const other = (s: "l" | "r"): "l" | "r" => (s === "r" ? "l" : "r");
/** a relaxed hand spot beside the hip, in world space */
const rest = (c: Char, side: "l" | "r", dy = -0.55, z = 0.1) => rigOf(c).localToWorld(new Vec(side === "r" ? 0.22 : -0.22, shY(c) + dy, z));

// ---------------------------------------------------------------- building blocks
const mesh = (g: THREE.BufferGeometry, m: THREE.Material, x = 0, y = 0, z = 0) => {
  const o = new THREE.Mesh(g, m); o.position.set(x, y, z); o.castShadow = true; o.receiveShadow = true; return o;
};
const bx = (parent: THREE.Object3D, w: number, h: number, d: number, col: string | THREE.Material, x: number, y: number, z: number, ink = 0.02) => {
  const m = mesh(new THREE.BoxGeometry(w, h, d), typeof col === "string" ? toonMat(col) : col, x, y, z);
  if (ink) outline(m, ink);
  parent.add(m); return m;
};
const cyl = (parent: THREE.Object3D, r: number, h: number, col: string, x: number, y: number, z: number, ink = 0.015) => {
  const m = mesh(new THREE.CylinderGeometry(r, r, h, 18), toonMat(col), x, y, z); if (ink) outline(m, ink); parent.add(m); return m;
};
const grp = (c: ActCtx) => { const g = new THREE.Group(); g.position.set(c.heroAt[0], c.heroAt[1], c.heroAt[2]); c.root.add(g); return g; };
const P = (c: ActCtx, x: number, y: number, z: number) => new Vec(c.heroAt[0] + x, c.heroAt[1] + y, c.heroAt[2] + z);
type EL = [number, Expr][];
const ex = (t: number, l: EL): Expr => { let e = l[0][1]; for (const [a, x] of l) if (t >= a) e = x; return e; };
const wrapT = (t: number, period: number) => t - Math.floor(t / period) * period;

/** a burst of little gold stars at a world-local point (G space) */
const sparks = (parent: THREE.Object3D, o: THREE.Vector3, n: number, seed: number, kind: "star" | "coin" = "star") => {
  const rnd = seeded(seed * 53 + 5), sp = 1.5, up = 1.9, gr = 6, life = 0.85;
  const geo = kind === "star" ? new THREE.OctahedronGeometry(0.07) : new THREE.CylinderGeometry(0.07, 0.07, 0.016, 12);
  const mat = new THREE.MeshBasicMaterial({ color: kind === "star" ? "#fff3a6" : "#f6c21f", toneMapped: false });
  const items = Array.from({ length: n }, () => {
    const m = new THREE.Mesh(geo, mat); m.visible = false; m.renderOrder = 4; parent.add(m);
    const a = rnd() * PI * 2, e = 0.3 + rnd() * 0.9;
    return { m, v: new Vec(Math.cos(a) * sp * e, up * (0.45 + rnd() * 0.8), Math.sin(a) * sp * e * 0.5), w: new Vec(rnd() * 12, rnd() * 12, rnd() * 12), d: rnd() * 0.1 };
  });
  return (a: number) => { for (const it of items) { const q = a - it.d;
    if (q < 0 || q > life) { it.m.visible = false; continue; }
    it.m.visible = true; it.m.position.set(o.x + it.v.x * q, o.y + it.v.y * q - 0.5 * gr * q * q, o.z + it.v.z * q);
    it.m.rotation.set(it.w.x * q, it.w.y * q, it.w.z * q); it.m.scale.setScalar(kind === "star" ? 1 - 0.85 * (q / life) ** 2 : 1); } };
};
/** expanding ring at a point, facing +z */
const ringFx = (parent: THREE.Object3D, o: THREE.Vector3, color: string) => {
  const m = new THREE.Mesh(new THREE.RingGeometry(0.9, 1, 36), new THREE.MeshBasicMaterial({ color, transparent: true, toneMapped: false, depthWrite: false, side: THREE.DoubleSide }));
  m.visible = false; m.position.copy(o); m.renderOrder = 5; parent.add(m);
  return (a: number) => { const q = a / 0.5; if (q < 0 || q > 1) { m.visible = false; return; } m.visible = true; m.scale.setScalar(0.1 + 0.55 * q); (m.material as THREE.MeshBasicMaterial).opacity = 1 - q; };
};
/** a round green badge with a white check mark (paid / done) */
const checkBadge = (parent: THREE.Object3D, x: number, y: number, z: number, r = 0.2) => {
  const tex = canvasTex(128, 128, (g) => {
    g.fillStyle = "#14101a"; g.beginPath(); g.arc(64, 64, 62, 0, PI * 2); g.fill();
    g.fillStyle = "#2fbf5f"; g.beginPath(); g.arc(64, 64, 54, 0, PI * 2); g.fill();
    g.strokeStyle = "#ffffff"; g.lineWidth = 14; g.lineCap = "round"; g.lineJoin = "round"; g.beginPath(); g.moveTo(34, 66); g.lineTo(55, 88); g.lineTo(96, 42); g.stroke();
  });
  const m = new THREE.Mesh(new THREE.PlaneGeometry(r * 2, r * 2), new THREE.MeshBasicMaterial({ map: tex, transparent: true, toneMapped: false, depthWrite: false }));
  m.position.set(x, y, z); m.visible = false; m.renderOrder = 6; parent.add(m); return m;
};
const popAt = (o: THREE.Object3D, a: number, k = 1, dur = 0.28) => { o.visible = a >= 0; o.scale.setScalar(k * back(a / dur)); };

const SKINS = ["#c68642", "#f1c27d", "#8d5524", "#e0ac69", "#a9743f"];
const partnerLook = (seed: number, body: string, legs = "#2a2f45"): Look =>
  ({ body, legs, skin: SKINS[seed % SKINS.length], hat: "hair", hair: ["#2a1d16", "#1a1410", "#5a3a1a", "#161616"][seed % 4] });
const sparkle = (n: number) => `s${n}`; void sparkle;

// ---------------------------------------------------------------- props
const makeCase = () => {
  const g = new THREE.Group();
  bx(g, 0.52, 0.36, 0.14, "#f4f4ee", 0, 0, 0, 0.022);
  bx(g, 0.54, 0.05, 0.145, "#2fbf5f", 0, 0, 0, 0.0);
  bx(g, 0.2, 0.05, 0.05, "#2b2b33", 0, 0.205, 0, 0.012);
  for (const sx of [-1, 1]) bx(g, 0.06, 0.07, 0.15, "#f2b630", sx * 0.17, 0.12, 0, 0.008);
  return g;
};
const makeCard = (col = "#2a63e0") => {
  const g = new THREE.Group();
  bx(g, 0.32, 0.2, 0.014, col, 0, 0, 0, 0.012); bx(g, 0.07, 0.05, 0.018, "#f7d36a", -0.1, 0.035, 0, 0); bx(g, 0.26, 0.03, 0.018, "#ffffff", 0, -0.055, 0, 0);
  bx(g, 0.1, 0.1, 0.018, "#ff7a3d", 0.1, 0.04, 0, 0);
  return g;
};
const makeBills = () => {
  const g = new THREE.Group();
  for (let i = 0; i < 3; i++) { const b = bx(g, 0.34, 0.012, 0.17, "#3fae5e", 0, i * 0.016, 0, 0.01); b.rotation.y = (i - 1) * 0.12; bx(g, 0.22, 0.014, 0.09, "#a8e8b6", 0, i * 0.016 + 0.003, 0, 0).rotation.y = (i - 1) * 0.12; }
  return g;
};
const lcdMat = (text: string, fg: string, bg: string) =>
  new THREE.MeshBasicMaterial({ toneMapped: false, map: canvasTex(256, 128, (g) => { g.fillStyle = bg; g.fillRect(0, 0, 256, 128); g.fillStyle = fg; g.font = '900 78px "Arial Black", Arial, sans-serif'; g.textAlign = "center"; g.textBaseline = "middle"; g.fillText(text, 128, 68); }) });
const BOXCOLS = ["#e5233b", "#ffc21f", "#2a7de0", "#37b85a", "#ff8a3c", "#9b5de5", "#ff4da6", "#f4f4f4"];

// ================================================================= acts
/** hand_over: the hero hands a white case to another person, who grabs it, lifts it overhead and cheers while the hero shows open palms */
const hand_over: ActDef = { pose: "stand", view: "actm", build(c): ActRun {
  const { hero } = c, G = grp(c);
  hero.root.position.set(c.heroAt[0] - 0.05, c.heroAt[1], c.heroAt[2]); hero.root.rotation.y = 0.8;
  const guest = makeExtra(partnerLook(c.seed, "#f2b630"));
  guest.root.position.set(c.heroAt[0] + 1.25, c.heroAt[1], c.heroAt[2]); guest.root.rotation.y = -0.8; c.root.add(guest.root);
  const cs = makeCase(); G.add(cs);
  const A = new Vec(0.4, 1.02, 0.34), M = new Vec(0.8, 1.1, 0.3), B = new Vec(1.0, 1.05, 0.34), Z = new Vec(1.2, 2.28, 0.15);
  const TG = 0.78;   // the guest's hands close on the case
  const spark = sparks(G, new Vec(0.8, 1.3, 0.3), 14, c.seed), coin = sparks(G, new Vec(1.2, 2.2, 0.2), 8, c.seed + 2, "coin");
  const HE: EL = [[0, "smile"], [0.45, "focus"], [TG, "grin"], [1.1, "laugh"]], GE: EL = [[0, "neutral"], [0.35, "shock"], [TG, "laugh"]];
  return { tick(t) {
    const he = ex(t, HE), ge = ex(t, GE);
    hero.set(t, "stand", he); guest.set(t + 0.4, "stand", ge);
    const walkIn = seg(t, 0, 0.28), ext = seg(t, 0.28, TG - 0.02), pull = seg(t, TG, TG + 0.28), lift = seg(t, TG + 0.28, TG + 0.62);
    const C = A.clone(); C.x += 0; C.copy(lerpV(A, M, ext)); C.copy(lerpV(C, B, pull)); C.copy(lerpV(C, Z, lift)); C.y += Math.sin(walkIn * PI) * 0.03;
    const celeb = Math.max(0, t - (TG + 0.62));
    C.y += celeb > 0 ? Math.abs(Math.sin(celeb * 9)) * 0.1 : 0; C.x += 0.0;
    cs.position.copy(C).sub(new Vec(c.heroAt[0], c.heroAt[1], c.heroAt[2]).multiplyScalar(0)); cs.rotation.set(0, 0, lift > 0 ? Math.sin(celeb * 11) * 0.12 : 0);
    const world = (v: THREE.Vector3) => v.clone().add(new Vec(c.heroAt[0], c.heroAt[1], c.heroAt[2]));
    const cw = world(C), left = cw.clone().add(new Vec(-0.2, -0.03, 0)), right = cw.clone().add(new Vec(0.2, -0.03, 0));
    // hero: both hands under the case until the guest has it, then open palms
    const rel = seg(t, TG + 0.05, TG + 0.4);
    for (const [tgt, pal] of [[left, new Vec(-0.2, 1.05, 0.5)], [right, new Vec(0.55, 1.1, 0.45)]] as [THREE.Vector3, THREE.Vector3][]) {
      const s = sideTo(hero, tgt);
      armW(hero, s, lerpV(lerpV(rest(hero, s, -0.35, 0.3), tgt, seg(t, 0, 0.25)), world(pal), rel), [s === "r" ? 1 : -1, -0.7, -0.2]);
    }
    // guest: reaches for the case, grabs it, then both arms go up with it
    const gOpen = seg(t, 0.1, 0.5);
    for (const [tgt, ofs] of [[left, new Vec(-0.5, 0.05, 0.1)], [right, new Vec(0.5, 0.05, 0.1)]] as [THREE.Vector3, THREE.Vector3][]) {
      const s = sideTo(guest, tgt);
      const reach = lerpV(rest(guest, s, -0.35, 0.3), world(M).add(ofs.clone().multiplyScalar(0.5)), gOpen);
      armW(guest, s, t < TG ? reach : tgt.clone().add(new Vec(0, lift * 0.0, 0)), [s === "r" ? 1 : -1, -0.6, -0.1]);
    }
    guest.root.position.y = c.heroAt[1] + (celeb > 0 ? Math.abs(Math.sin(celeb * 9)) * 0.1 : 0);
    spark(t - TG); coin(t - TG - 0.5);
    return { pose: "stand", t, expr: he };
  } };
} };

/** pay_counter: the hero hands a card (or bills) across a shop counter, the cashier takes it, swipes it, the terminal says OK and both cheer */
const pay_counter: ActDef = { pose: "stand", view: "actm", build(c): ActRun {
  const { hero } = c, G = grp(c), cash = c.seed % 2 === 1;
  hero.root.position.set(c.heroAt[0] + 0.05, c.heroAt[1], c.heroAt[2] + 0.2); hero.root.rotation.y = 0.85;
  const clerk = makeExtra(partnerLook(c.seed + 2, "#2e8b8b", "#2a2f45"));
  clerk.root.position.set(c.heroAt[0] + 1.8, c.heroAt[1], c.heroAt[2] - 0.62); clerk.root.rotation.y = -0.3; c.root.add(clerk.root);
  // counter (front towards the camera), terminal and a small register on top, a jar of candy
  bx(G, 2.5, 0.95, 0.6, "#3a4a7a", 1.5, 0.475, -0.05); bx(G, 2.6, 0.06, 0.7, "#efe9d8", 1.5, 0.98, -0.05, 0.015);
  bx(G, 2.4, 0.07, 0.04, "#f2b630", 1.5, 0.62, 0.26, 0.008);
  const term = new THREE.Group(); term.position.set(1.2, 1.01, 0.02); term.rotation.y = 0.35; G.add(term);
  bx(term, 0.1, 0.1, 0.1, "#2a2a32", 0, 0.05, 0, 0.012);
  const tb = bx(term, 0.34, 0.4, 0.06, "#2a2a32", 0, 0.3, 0, 0.016); tb.rotation.x = -0.22;
  const scr = new THREE.Mesh(new THREE.PlaneGeometry(0.27, 0.3), lcdMat("PAY", "#0d3a6e", "#bfe3ff")); scr.position.set(0, 0.3, 0.034); scr.rotation.x = -0.22; term.add(scr);
  const okMat = lcdMat("OK", "#0b5a1f", "#c8f7d4"); const payMat = scr.material as THREE.MeshBasicMaterial;
  bx(G, 0.5, 0.3, 0.4, "#d9d2bf", 2.6, 1.16, -0.1, 0.015); bx(G, 0.34, 0.2, 0.05, "#2a2a32", 2.6, 1.4, -0.22, 0.012);
  const jar = new THREE.Mesh(new THREE.CylinderGeometry(0.1, 0.1, 0.24, 14), toonMat("#bfe3ff", { transparent: true })); jar.position.set(1.6, 1.13, -0.2); outline(jar, 0.012); G.add(jar);
  for (let i = 0; i < 5; i++) { const b = mesh(new THREE.SphereGeometry(0.04, 8, 6), toonMat(BOXCOLS[i]), 1.6 + (i % 2 - 0.5) * 0.08, 1.06 + Math.floor(i / 2) * 0.07, -0.2); G.add(b); }
  const item = cash ? makeBills() : makeCard(); G.add(item);
  const badge = checkBadge(G, 1.1, 1.85, 0.2, 0.26), ring = ringFx(G, new Vec(1.1, 1.3, 0.3), "#7dff9a"), spark = sparks(G, new Vec(0.8, 1.5, 0.3), 14, c.seed);
  // loop (0.9 s): hero reaches the card out to the reader, TAP (beep flash + check), leans back with the card, clerk nods and bounces
  const PER = 0.9, TAPU = 0.3, HOLD = new Vec(0.62, 1.12, 0.4), TAP = new Vec(1.0, 1.2, 0.1);
  const world = (v: THREE.Vector3) => v.clone().add(new Vec(c.heroAt[0], c.heroAt[1], c.heroAt[2]));
  hero.root.rotation.order = "YXZ";
  return { tick(t) {
    const n = Math.floor(t / PER), u = t - n * PER;
    const he: Expr = u < TAPU ? "focus" : u < 0.7 ? "grin" : "smile", ce: Expr = u < TAPU ? "neutral" : "smile";
    hero.set(t, "stand", he); clerk.set(t + 0.6, "stand", ce);
    const reach = seg(u, 0, TAPU - 0.02) - seg(u, 0.5, 0.88), tapDip = Math.sin(cl((u - TAPU + 0.06) / 0.16) * PI) * 0.06;
    const pos = lerpV(HOLD, TAP, reach); pos.x += tapDip; pos.y += 0.04 * Math.sin(u / PER * PI * 2);
    item.position.copy(pos); item.rotation.set(cash ? 0 : -0.3, 0.5, 0.15 * reach);
    // whole body: lean into the tap and shift weight towards the counter, then straighten
    hero.root.rotation.set(0.2 * reach, 0.85 - 0.12 * reach, -0.05 * reach);
    hero.root.position.set(c.heroAt[0] + 0.05 + 0.2 * reach, c.heroAt[1], c.heroAt[2] + 0.2);
    const hs = sideTo(hero, world(TAP));
    armW(hero, hs, world(pos), [hs === "r" ? 1 : -1, -0.7, -0.2]);
    const ho = other(hs); armW(hero, ho, lerpV(rest(hero, ho, -0.45, 0.1), world(new Vec(0.3, 1.25, 0.4)), 0.4 * reach));
    // clerk: hand beside the terminal, then arms up on the beep
    const cs = sideTo(clerk, world(TAP)), up = seg(u, TAPU, TAPU + 0.18) - seg(u, 0.7, 0.88);
    armW(clerk, cs, lerpV(world(new Vec(1.4, 1.12, 0.0)), world(new Vec(2.3, 2.15, -0.35)), up), [cs === "r" ? 1 : -1, -0.6, -0.3]);
    const co = other(cs); armW(clerk, co, lerpV(rest(clerk, co, -0.3, 0.2), world(new Vec(1.35, 2.15, -0.35)), up));
    clerk.root.position.y = c.heroAt[1] + (u > TAPU ? Math.abs(Math.sin((u - TAPU) * 8)) * 0.08 : 0);
    const a = u - TAPU;
    scr.material = a > 0 && u < 0.8 ? okMat : payMat;
    if (u < 0.8) { popAt(badge, a, 1, 0.2); badge.position.y = 1.85 + 0.06 * Math.sin(Math.max(0, a) * 6); } else badge.visible = false;
    ring(a); spark(a);
    return { pose: "stand", t, expr: he };
  } };
} };

/** toss_drawer: the hero pulls a drawer open, tosses a gift card into the junk inside, pushes it shut and shrugs */
const toss_drawer: ActDef = { pose: "stand", view: "actm", build(c): ActRun {
  const { hero } = c, G = grp(c);
  hero.root.position.set(c.heroAt[0] + 0.45, c.heroAt[1], c.heroAt[2] + 0.1); hero.root.rotation.y = 0.95;
  // a kitchen-height cabinet with one drawer (open-top box that slides out towards the camera)
  const DX = 1.2, ZF = 0.17, YT = 1.0;
  bx(G, 0.9, 1.0, 0.55, "#b5835a", DX, 0.5, -0.1); bx(G, 0.96, 0.05, 0.6, "#efe9d8", DX, YT + 0.02, -0.1, 0.015);
  bx(G, 0.72, 0.12, 0.02, "#8a5a38", DX, 0.55, ZF + 0.003, 0.008); bx(G, 0.72, 0.3, 0.02, "#a06f45", DX, 0.3, ZF + 0.003, 0.008); cyl(G, 0.02, 0.04, "#c9ccd6", DX, 0.3, ZF + 0.03).rotation.x = PI / 2;
  const drawer = new THREE.Group(); drawer.position.set(DX, 0.83, 0); G.add(drawer);
  const DEPTH = 0.5, DW = 0.74;
  bx(drawer, DW - 0.04, 0.02, DEPTH, "#7a5233", 0, -0.08, -DEPTH / 2 + ZF - 0.02, 0.01);
  for (const sx of [-1, 1]) bx(drawer, 0.02, 0.18, DEPTH, "#7a5233", sx * (DW / 2 - 0.03), 0, -DEPTH / 2 + ZF - 0.02, 0.01);
  bx(drawer, DW - 0.04, 0.18, 0.02, "#7a5233", 0, 0, -DEPTH + ZF - 0.02, 0.01);
  bx(drawer, DW, 0.2, 0.03, "#c08a58", 0, 0, ZF, 0.012);
  const knob = mesh(new THREE.SphereGeometry(0.035, 10, 8), toonMat("#f2c230"), 0, 0.0, ZF + 0.04); outline(knob, 0.01); drawer.add(knob);
  // junk inside: a pencil, a rubber ring, a coin, a key, tape, old cards
  const rnd = seeded(c.seed * 7 + 3);
  const junk: [THREE.Object3D, number, number][] = [];
  for (let i = 0; i < 6; i++) {
    const kind = i % 3; let o: THREE.Mesh;
    if (kind === 0) o = mesh(new THREE.CylinderGeometry(0.014, 0.014, 0.2, 8), toonMat(["#f2b630", "#e5233b", "#2a7de0"][i % 3]));
    else if (kind === 1) o = mesh(new THREE.TorusGeometry(0.05, 0.014, 6, 12), toonMat("#ff4da6"));
    else o = mesh(new THREE.BoxGeometry(0.15, 0.012, 0.1), toonMat(["#9b5de5", "#37b85a", "#ff8a3c"][i % 3]));
    outline(o, 0.008); o.position.set((rnd() - 0.5) * 0.46, -0.06, ZF - 0.16 - rnd() * 0.22); o.rotation.set(kind === 0 ? PI / 2 : kind === 1 ? PI / 2 : 0, 0, rnd() * PI); drawer.add(o); junk.push([o, 0, 0]);
  }
  const card = makeCard("#7b2cbf"); G.add(card);
  const spark = sparks(G, new Vec(DX, 1.05, 0.5), 10, c.seed);
  const T0 = 0.18, T1 = 0.5, TT = 0.62, TL = 0.98, TC = 1.08, TE = 1.4, OPEN = 0.7;
  const HE: EL = [[0, "neutral"], [0.2, "focus"], [TL, "smug"], [TE, "smug"]];
  const world = (v: THREE.Vector3) => v.clone().add(new Vec(c.heroAt[0], c.heroAt[1], c.heroAt[2]));
  return { tick(t) {
    const he = ex(t, HE);
    hero.set(t, "stand", he);
    const op = seg(t, T0, T1) * (1 - seg(t, TC, TE)); drawer.position.z = OPEN * op;
    const kw = new Vec(DX, 0.83, ZF + 0.04 + OPEN * op + 0.0), kworld = world(kw);
    const sp = sideTo(hero, kworld), st = other(sp);
    // pulling / pushing hand rides the knob; the other hand holds the card, then tosses it
    const pullHand = t < T0 ? lerpV(rest(hero, sp, -0.4, 0.3), kworld, seg(t, 0, T0)) : t < TC ? kworld : t < TE ? kworld.clone().add(new Vec(0, 0.06, 0.04)) : lerpV(kworld.clone().add(new Vec(0, 0.06, 0.04)), world(new Vec(1.0, 1.3, 0.6)), seg(t, TE, TE + 0.25));
    armW(hero, sp, pullHand, [sp === "r" ? 1 : -1, -0.8, -0.3]);
    const holdP = new Vec(0.75, 1.3, 0.42), landing = new Vec(DX + 0.05, 0.8 + 0.0, ZF + OPEN - 0.24);
    const hold = lerpV(rest(hero, st, -0.3, 0.35), world(holdP), seg(t, 0, 0.3));
    const tossK = seg(t, TT - 0.12, TL - 0.2);
    const out = t < TT ? hold : lerpV(world(holdP), world(new Vec(0.95, 1.5, 0.55)), seg(t, TT, TL - 0.2));
    armW(hero, st, t < TL ? out : lerpV(out, world(new Vec(0.1, 1.1, 0.5)), seg(t, TL, TL + 0.3)), [st === "r" ? 1 : -1, -0.8, -0.2]);
    // the card: held, then a flip through the air into the open drawer, then gone with the drawer
    const flight = cl((t - TT) / (TL - TT - 0.2));
    if (t < TT) { card.position.copy(holdP).add(new Vec(0, 0.02, 0.05)); card.rotation.set(-0.2, 0.9, 0.2); }
    else { card.position.copy(holdP.clone().lerp(landing, sm(flight))); card.position.y += Math.sin(flight * PI) * 0.45; card.rotation.set(-0.2 + flight * 9, 0.9, 0.2 + flight * 3); if (flight >= 1) { card.position.copy(landing); card.rotation.set(-PI / 2, 0.9, 0.5); } }
    card.visible = true; void tossK;
    spark(t - TL + 0.1);
    hero.root.rotation.y = 0.95 - 0.08 * seg(t, TE, TE + 0.3);
    return { pose: "stand", t, expr: he };
  } };
} };

/** phone_scroll: the hero holds up a phone, a thumb swipes through the screen, then taps the big green button; coins pop out */
const phone_scroll: ActDef = { pose: "stand", view: "actm", build(c): ActRun {
  const { hero } = c, G = grp(c);
  hero.root.position.set(c.heroAt[0] + 0.3, c.heroAt[1], c.heroAt[2]); hero.root.rotation.y = -0.3;
  const PW = 0.34, PH = 0.62, TW = 170, TH = 310;
  const tex = canvasTex(TW, TH, () => { /* drawn below */ }), cv = tex.image as HTMLCanvasElement, g2 = cv.getContext("2d")!;
  const ph = new THREE.Group(); G.add(ph);
  bx(ph, PW + 0.04, PH + 0.04, 0.035, "#1c1c24", 0, 0, 0, 0.014);
  const face = new THREE.Mesh(new THREE.PlaneGeometry(PW, PH), new THREE.MeshBasicMaterial({ map: tex, toneMapped: false })); face.position.z = 0.02; ph.add(face);
  const rnd = seeded(c.seed * 11 + 1); const rows = Array.from({ length: 12 }, (_, i) => ({ col: BOXCOLS[i % BOXCOLS.length], w: 70 + rnd() * 50 }));
  let last = "";
  const draw = (scroll: number, paid: number) => {
    const key = Math.round(scroll * 2) + ":" + Math.round(paid * 8); if (key === last) return; last = key;
    g2.fillStyle = paid > 0.5 ? "#e9fff0" : "#f7f7fb"; g2.fillRect(0, 0, TW, TH);
    if (paid <= 0.5) {
      g2.fillStyle = "#6a5cff"; g2.fillRect(0, 0, TW, 34);
      const off = -scroll % 64;
      for (let i = -1; i < 7; i++) {
        const y = 42 + i * 64 + off, r = rows[((i + Math.floor(scroll / 64)) % 12 + 12) % 12];
        g2.fillStyle = "#ffffff"; g2.fillRect(8, y, TW - 16, 56); g2.strokeStyle = "#d9d9e6"; g2.lineWidth = 2; g2.strokeRect(8, y, TW - 16, 56);
        g2.fillStyle = r.col; g2.fillRect(14, y + 6, 44, 44); g2.fillStyle = "#c9c9d8"; g2.fillRect(66, y + 12, r.w, 10); g2.fillStyle = "#e1e1ea"; g2.fillRect(66, y + 32, r.w * 0.6, 8);
      }
      g2.fillStyle = "#2fbf5f"; g2.fillRect(14, TH - 62, TW - 28, 48);
      g2.fillStyle = "#ffffff"; g2.beginPath(); g2.arc(TW / 2, TH - 38, 14, 0, PI * 2); g2.fill();
    } else {
      g2.fillStyle = "#2fbf5f"; g2.beginPath(); g2.arc(TW / 2, TH / 2, 62, 0, PI * 2); g2.fill();
      g2.strokeStyle = "#ffffff"; g2.lineWidth = 18; g2.lineCap = "round"; g2.lineJoin = "round"; g2.beginPath(); g2.moveTo(TW / 2 - 30, TH / 2 + 2); g2.lineTo(TW / 2 - 6, TH / 2 + 28); g2.lineTo(TW / 2 + 34, TH / 2 - 24); g2.stroke();
    }
    tex.needsUpdate = true;
  };
  draw(0, 0);
  const finger = mesh(new THREE.SphereGeometry(0.03, 10, 8), toonMat("#f0b890"), 0, 0, 0.05); finger.visible = false;
  const tap = ringFx(G, new Vec(0.56, 0.9, 0.5), "#7dff9a"), coins = sparks(G, new Vec(0.6, 1.2, 0.45), 12, c.seed, "coin"), star = sparks(G, new Vec(0.6, 1.3, 0.45), 10, c.seed + 1);
  const TT = 1.05, PHONE = new Vec(0.78, 1.2, 0.5);
  const HE: EL = [[0, "neutral"], [0.2, "focus"], [0.65, "shock"], [TT, "grin"], [TT + 0.4, "laugh"]];
  const world = (v: THREE.Vector3) => v.clone().add(new Vec(c.heroAt[0], c.heroAt[1], c.heroAt[2]));
  return { tick(t) {
    const he = ex(t, HE);
    hero.set(t, "stand", he);
    const up = seg(t, 0, 0.3), paid = t > TT + 0.08 ? 1 : 0;
    const base = lerpV(new Vec(0.5, 0.55, 0.5), PHONE, up); base.y += 0.03 * Math.sin(t * 3);
    ph.position.copy(base); ph.rotation.set(-0.12, -0.12, 0);
    const hs = sideTo(hero, world(PHONE)), os = other(hs);
    armW(hero, hs, lerpV(rest(hero, hs, -0.4, 0.3), world(base.clone().add(new Vec(0.1, -0.3, -0.04))), up), [hs === "r" ? 1 : -1, -0.8, -0.2]);
    // the swiping hand: down-to-up sweeps (the list scrolls with it), then one tap on the button
    const sw = wrapT(t - 0.3, 0.38) / 0.38, swiping = t >= 0.3 && t < TT - 0.12;
    const fy = swiping ? mix(-0.14, 0.12, sm(sw)) : t >= TT - 0.12 ? mix(-0.14, -0.19, seg(t, TT - 0.12, TT)) : -0.14;
    const fx = t >= TT - 0.12 ? 0 : 0.02;
    const tip = new Vec(fx, fy, 0.07).add(base);
    const handIn = lerpV(rest(hero, os, -0.4, 0.3), world(tip.clone().add(new Vec(-0.04, -0.07, 0.12))), seg(t, 0.12, 0.34));
    armW(hero, os, t < TT + 0.35 ? handIn : lerpV(handIn, world(new Vec(0.05, 1.1, 0.4)), seg(t, TT + 0.35, TT + 0.65)), [os === "r" ? 1 : -1, -0.8, -0.1]);
    finger.visible = false;
    draw(swiping ? (t - 0.3) * 300 : t >= TT - 0.12 ? 300 * (TT - 0.42) : 0, paid);
    tap(t - TT); coins(t - TT - 0.05); star(t - TT);
    return { pose: "stand", t, expr: he };
  } };
} };

/** open_door: the hero walks up to a door, pushes it open (warm light spills out) and steps into the doorway with open arms */
const open_door: ActDef = { pose: "stand", view: "actm", build(c): ActRun {
  const { hero } = c, G = grp(c);
  const DX0 = 0.7, DX1 = 1.65, DZ = -0.25, DH = 2.15;   // door leaf x range, wall plane z, door height
  hero.root.position.set(c.heroAt[0] - 0.1, c.heroAt[1], c.heroAt[2] + 0.35); hero.root.rotation.y = 1.0;
  // wall with a doorway: left / right posts, header, a bright room behind
  const WALL = "#6f8fd6";
  bx(G, 0.7, 2.7, 0.2, WALL, DX0 - 0.35 - 0.05, 1.35, DZ, 0.015); bx(G, 0.9, 2.7, 0.2, WALL, DX1 + 0.45 + 0.05, 1.35, DZ, 0.015);
  bx(G, DX1 - DX0 + 0.1, 0.6, 0.2, WALL, (DX0 + DX1) / 2, DH + 0.3, DZ, 0.015);
  const room = new THREE.Mesh(new THREE.PlaneGeometry(DX1 - DX0 + 0.05, DH), new THREE.MeshBasicMaterial({ color: "#fff3b8", toneMapped: false }));
  room.position.set((DX0 + DX1) / 2, DH / 2, DZ - 1.6); G.add(room);   // Dec 4: a real lit hallway behind the door (side walls, floor, ceiling, back wall 1.6 m in), not a flat yellow plane that a walker reads as printed on
  for (const x of [DX0 + 0.02, DX1 - 0.02]) bx(G, 0.04, DH, 1.4, "#f0c878", x, DH / 2, DZ - 0.9, 0.0);
  bx(G, DX1 - DX0, 0.04, 1.4, "#c99a58", (DX0 + DX1) / 2, DH, DZ - 0.9, 0.0); bx(G, DX1 - DX0, 0.03, 1.4, "#e8c27a", (DX0 + DX1) / 2, 0.015, DZ - 0.9, 0.0);
  bx(G, 0.06, DH, 0.06, "#e8e1d0", DX0 - 0.03, DH / 2, DZ + 0.06, 0.01); bx(G, 0.06, DH, 0.06, "#e8e1d0", DX1 + 0.03, DH / 2, DZ + 0.06, 0.01);
  const rug = bx(G, 1.0, 0.02, 0.9, "#ffd23a", (DX0 + DX1) / 2, 0.011, DZ - 0.05, 0.0); void rug;
  const hinge = new THREE.Group(); hinge.position.set(DX1, 0, DZ + 0.02); G.add(hinge);
  bx(hinge, DX1 - DX0, DH - 0.04, 0.06, "#e07a2f", -(DX1 - DX0) / 2, (DH - 0.04) / 2, 0, 0.015); bx(hinge, 0.5, 0.9, 0.065, "#c9631f", -(DX1 - DX0) / 2, 1.2, 0, 0.0);
  const knob = mesh(new THREE.SphereGeometry(0.04, 10, 8), toonMat("#f2c230"), -(DX1 - DX0) + 0.1, 1.0, 0.06); outline(knob, 0.01); hinge.add(knob);
  const glow = new THREE.Mesh(new THREE.PlaneGeometry(2.6, 2.6), new THREE.MeshBasicMaterial({ map: canvasTex(128, 128, (g) => { const r = g.createRadialGradient(64, 64, 0, 64, 64, 64); r.addColorStop(0, "rgba(255,240,170,0.9)"); r.addColorStop(1, "rgba(255,200,80,0)"); g.fillStyle = r; g.fillRect(0, 0, 128, 128); }), transparent: true, blending: THREE.AdditiveBlending, depthWrite: false, toneMapped: false }));
  glow.position.set((DX0 + DX1) / 2, 1.2, DZ - 1.2);   // behind the walker (it used to hang in front of him and print over his face) glow.renderOrder = 4; glow.visible = false; G.add(glow);
  const spark = sparks(G, new Vec((DX0 + DX1) / 2, 1.6, 0.0), 12, c.seed);
  G.traverse((o) => { o.userData.noOcc = true; });   // the doorway posts / header / hallway are the place he walks through, not blockers (probe occluder rule)
  const TK = 0.4, TO = 0.5, TOE = 1.05, TW = 0.95, dArg = (c.arg ?? {}) as { doorClose?: (t: number) => number; noSpark?: boolean };   // BUILD: the door swings shut behind him, no ta-da sparks
  const HE: EL = [[0, "neutral"], [0.3, "focus"], [TOE, "grin"], [1.5, "laugh"]];
  const world = (v: THREE.Vector3) => v.clone().add(new Vec(c.heroAt[0], c.heroAt[1], c.heroAt[2]));
  const knobPos = new Vec(DX0 + 0.1, 1.0, DZ + 0.12);
  return { tick(t) {
    const he = ex(t, HE);
    const open = seg(t, TO, TOE);
    hinge.rotation.y = -1.42 * open * (1 - (dArg.doorClose ? dArg.doorClose(t) : 0));
    glow.visible = open > 0.05; (glow.material as THREE.MeshBasicMaterial).opacity = 0.35 + 0.65 * open;
    // phases: walk to the door, push it, step into the doorway and turn to the camera with arms open
    const wk = seg(t, 0, TK), stepIn = seg(t, TW, TW + 0.5);
    const x0 = 0.5 - 0.6, z0 = 0.35;
    const px = mix(x0, 0.2 + 0.35, wk) + stepIn * (1.25 - 0.55 + 0.1 - 0.0), pz = mix(z0, 0.28, wk) - stepIn * 0.2;
    hero.root.position.set(c.heroAt[0] + px, c.heroAt[1], c.heroAt[2] + pz);
    hero.root.rotation.y = mix(1.0, 0.6, wk) - 0.0 + (stepIn > 0 ? -0.6 * stepIn : 0);
    const walking = t < TK || (t > TW && t < TW + 0.5);
    if (walking) { hero.set(t, "walk", he); return { pose: "walk", t, expr: he }; }
    hero.set(t, "stand", he);
    const s = sideTo(hero, world(knobPos)), os = other(s);
    if (t < TW) {
      const reach = lerpV(rest(hero, s, -0.4, 0.3), world(knobPos), seg(t, TK, TO));
      armW(hero, s, open > 0 ? lerpV(world(knobPos), world(knobPos.clone().add(new Vec(-0.1, 0, -0.45))), seg(t, TO, TOE)) : reach, [s === "r" ? 1 : -1, -0.8, -0.2]);
    } else {
      const k = seg(t, TW + 0.5, TW + 0.85);   // arms wide: ta-da
      armW(hero, s, lerpV(rest(hero, s, -0.4, 0.2), world(new Vec(px + 0.8 * (s === "r" ? 1 : -1) * 0.5, 1.75, pz + 0.1)), k), [s === "r" ? 1 : -1, -0.6, -0.1]);
    }
    if (t >= TW + 0.5) { const k = seg(t, TW + 0.5, TW + 0.85); armW(hero, os, lerpV(rest(hero, os, -0.4, 0.2), world(new Vec(px + 0.8 * (os === "r" ? 1 : -1) * 0.5, 1.75, pz + 0.1)), k), [os === "r" ? 1 : -1, -0.6, -0.1]); }
    else armW(hero, os, rest(hero, os, -0.5, 0.1));
    if (!dArg.noSpark) spark(t - TW - 0.5);
    return { pose: "stand", t, expr: he };
  } };
} };

/** empty_pockets: both hands dig into the pockets and pull them out inside-out; the hero shrugs, shakes his head, one last coin falls */
const empty_pockets: ActDef = { pose: "stand", view: "actm", build(c): ActRun {
  const { hero } = c, G = grp(c);
  hero.root.position.set(c.heroAt[0] + 0.55, c.heroAt[1], c.heroAt[2]); hero.root.rotation.y = 0.0;
  const rig = rigOf(hero), sy = shY(hero);
  const flaps: THREE.Group[] = [];
  for (const sx of [-1, 1]) {
    const f = new THREE.Group(); f.position.set(sx * 0.26, sy - 0.46, 0.2); rig.add(f);
    const fl = bx(f, 0.17, 0.26, 0.025, "#f6f2e6", 0, -0.13, 0, 0.012); void fl; bx(f, 0.17, 0.03, 0.03, "#cfc8b4", 0, -0.01, 0, 0.0); f.visible = false; flaps.push(f);
  }
  const coin = mesh(new THREE.CylinderGeometry(0.06, 0.06, 0.015, 14), toonMat("#f6c21f")); outline(coin, 0.008); coin.rotation.x = PI / 2; coin.visible = false; G.add(coin);
  const q = sparks(G, new Vec(0.55, 0.1, 0.3), 5, c.seed);
  const TP = 0.34, TO = 0.62, TS = 0.95;
  const HE: EL = [[0, "neutral"], [0.2, "focus"], [TO, "shock"], [TS, "sad"]];
  const world = (v: THREE.Vector3) => v.clone().add(new Vec(c.heroAt[0], c.heroAt[1], c.heroAt[2]));
  return { tick(t) {
    const he = ex(t, HE);
    hero.set(t, "stand", he);
    const dig = seg(t, 0, TP), pull = seg(t, TP, TO), wide = seg(t, TO, TS);
    const sway = t > TS ? Math.sin((t - TS) * 11) * 0.14 * Math.exp(-(t - TS) * 0.5) : 0;
    hero.root.rotation.y = sway;
    hero.root.position.y = c.heroAt[1] + (t > TO && t < TS ? Math.sin(seg(t, TO, TS) * PI) * 0.05 : 0);
    flaps.forEach((f, i) => { const sx = i ? 1 : -1; f.visible = t > TP; f.scale.setScalar(Math.max(0.01, back((t - TP) / 0.26))); f.rotation.z = sx * (0.35 * (1 - pull) * 0 + (t > TS ? Math.sin((t - TS) * 12 + i) * 0.25 * Math.exp(-(t - TS) * 0.7) : 0)); });
    for (const [s, sx] of [["l", -1], ["r", 1]] as ["l" | "r", number][]) {
      const pocket = rigOf(hero).localToWorld(new Vec(sx * 0.25, sy - 0.5, 0.17));
      const out = rigOf(hero).localToWorld(new Vec(sx * 0.78, sy - 0.12, 0.2));
      const lifted = lerpV(pocket, rigOf(hero).localToWorld(new Vec(sx * 0.4, sy - 0.32, 0.26)), pull);
      armW(hero, s, lerpV(lerpV(rest(hero, s, -0.5, 0.1), lifted, dig), out, wide), [sx, -0.9, -0.1]);
    }
    // the last coin drops out of the left pocket, bounces once and rolls away
    const a = t - TO - 0.1;
    if (a > 0) { coin.visible = true; const y = Math.max(0, 0.95 - 4.9 * a * a) + (a > 0.42 ? Math.abs(Math.sin((a - 0.42) * 7)) * 0.1 * Math.exp(-(a - 0.42) * 3) : 0); coin.position.set(world(new Vec(0.3, 0, 0)).x - c.heroAt[0] - 0.05 + Math.max(0, a - 0.42) * 0.35, y + 0.05, 0.3); coin.rotation.set(PI / 2, 0, a * 6); }
    q(t - TS);
    return { pose: "stand", t, expr: he };
  } };
} };

/** shop_browse: the hero runs a hand along a shelf, picks one box, turns it over to look, then holds it up: found it */
const shop_browse: ActDef = { pose: "stand", view: "actm", build(c): ActRun {
  const { hero } = c, G = grp(c);
  hero.root.position.set(c.heroAt[0] + 0.1, c.heroAt[1], c.heroAt[2] + 0.2); hero.root.rotation.y = 0.9;
  const SX = 1.3, SZ = -0.2;
  bx(G, 1.25, 0.04, 0.5, "#cfd6de", SX, 0.04, SZ, 0.012);
  for (const sx of [-1, 1]) bx(G, 0.05, 1.9, 0.5, "#4a5568", SX + sx * 0.64, 0.95, SZ, 0.012);
  bx(G, 1.3, 1.9, 0.04, "#cfd6de", SX, 0.95, SZ - 0.25, 0.01);
  const tiers = [0.5, 0.95, 1.4, 1.85];
  tiers.forEach((y) => bx(G, 1.25, 0.04, 0.5, "#9aa4b2", SX, y, SZ, 0.01));
  const rnd = seeded(c.seed * 13 + 9); let target: THREE.Mesh | null = null;
  for (let ti = 0; ti < 3; ti++) for (let i = 0; i < 5; i++) {
    const w = 0.15 + rnd() * 0.04, h = 0.2 + rnd() * 0.1, x = SX - 0.5 + i * 0.25, y = tiers[ti] + 0.02 + h / 2;
    const b = bx(G, w, h, 0.15, BOXCOLS[(i * 3 + ti * 5 + c.seed) % BOXCOLS.length], x, y, SZ + 0.12, 0.012);
    if (ti === 1 && i === 2) { target = b; b.visible = false; }
  }
  const item = new THREE.Group(); G.add(item);
  bx(item, 0.2, 0.28, 0.12, "#ff8a3c", 0, 0, 0, 0.014); bx(item, 0.2, 0.07, 0.125, "#ffffff", 0, 0.05, 0, 0.0); const star = mesh(new THREE.OctahedronGeometry(0.045), glowMat("#fff1a0", 2.0), 0, -0.05, 0.065); star.scale.set(1, 1, 0.3); item.add(star);
  const spark = sparks(G, new Vec(0.95, 2.0, 0.3), 12, c.seed);
  const SLOT = new Vec(SX, 0.95 + 0.17, SZ + 0.23), CHEST = new Vec(0.78, 1.2, 0.5), UP = new Vec(0.78, 1.8, 0.45);
  const TG = 0.55, TL = 0.85, TU = 1.5;
  const HE: EL = [[0, "neutral"], [0.2, "focus"], [TG, "smile"], [TL + 0.2, "grin"], [TU, "laugh"]];
  const world = (v: THREE.Vector3) => v.clone().add(new Vec(c.heroAt[0], c.heroAt[1], c.heroAt[2]));
  return { tick(t) {
    const he = ex(t, HE);
    hero.set(t, "stand", he);
    const scan = SLOT.clone().add(new Vec(0.38 * (1 - seg(t, 0.12, TG)) - 0.26 + 0.0 * Math.sin(t * 8), 0.0, 0.0)); scan.x = mix(SLOT.x - 0.5 - 0.0, SLOT.x, seg(t, 0.1, TG));
    const lift = seg(t, TG, TL), look = seg(t, TL, TL + 0.45), up = seg(t, TU, TU + 0.35);
    const ipos = lerpV(lerpV(lerpV(SLOT, CHEST, lift), CHEST, look), UP, up);
    const placed = t < TG;
    item.visible = true; item.position.copy(placed ? SLOT : ipos); item.rotation.set(0, (look * PI * 1.6 + lift * 0.4), up * 0.2 * 0 + 0.0);
    const s = sideTo(hero, world(SLOT)), os = other(s);
    const rhand = t < TG ? lerpV(rest(hero, s, -0.35, 0.3), world(scan.clone().add(new Vec(0, 0.02, 0.2))), seg(t, 0, 0.12)).lerp(world(scan.clone().add(new Vec(0, 0.02, 0.16))), seg(t, 0.12, TG)) : world(ipos).add(new Vec(0.0, -0.05, 0.1));
    armW(hero, s, rhand, [s === "r" ? 1 : -1, -0.8, -0.2]);
    const lhand = t < TL ? rest(hero, os, -0.45, 0.15) : lerpV(rest(hero, os, -0.45, 0.15), world(ipos.clone().add(new Vec(-0.16, -0.05, 0.1))), seg(t, TL, TL + 0.3));
    armW(hero, os, t < TU ? lhand : world(ipos.clone().add(new Vec(-0.16, -0.05, 0.1))), [os === "r" ? 1 : -1, -0.8, -0.1]);
    spark(t - TU - 0.1);
    return { pose: "stand", t, expr: he };
  } };
} };


// ---------------------------------------------------------------- number reactions (Nov 29 round 2): the host reacts to the big number sign above him
// Shared by every stat line that has a card or a figure and no other act. The hero stays under his card (view "ms"): hands go to the sides and the
// face stays free; nothing rises above head height + 0.35 so the name pops above heads keep their room.
const reactRun = (c: ActCtx, HE: EL, body: (t: number, o: { rig: THREE.Group; sy: number; wob: number }) => void): ActRun => {
  const { hero } = c, rig = rigOf(hero), sy = shY(hero);
  const x0 = hero.root.position.x, y0 = hero.root.position.y, z0 = hero.root.position.z, r0 = hero.root.rotation.y;
  return { tick(t) {
    const he = ex(t, HE);
    hero.set(t, "stand", he);
    hero.root.position.set(x0, y0, z0); hero.root.rotation.set(0, r0, 0);
    body(t, { rig, sy, wob: Math.sin(t * 7 + c.seed) });
    return { pose: "stand", t, expr: he };
  } };
};
const hw = (c: ActCtx, rig: THREE.Group, side: "l" | "r", x: number, y: number, z: number, pole?: V3) => armW(c.hero, side, rig.localToWorld(new Vec(side === "r" ? x : -x, y, z)), pole);

/** point_up_sign: turns towards the number above, points at it with the near hand, looks back at the camera */
const point_up_sign: ActDef = { pose: "stand", view: "actc", build(c): ActRun {
  const sgn = c.seed % 2 ? 1 : -1;
  return reactRun(c, [[0, "neutral"], [0.15, "shock"], [0.85, "smile"], [1.3, "grin"]], (t, { rig, sy, wob }) => {
    const turn = seg(t, 0, 0.3) * (1 - seg(t, 0.75, 1.05));
    c.hero.root.rotation.y += sgn * 0.5 * turn;
    c.hero.root.position.y += 0.03 * Math.max(0, Math.sin(seg(t, 0.2, 0.45) * PI));
    const up = seg(t, 0.05, 0.4), side: "l" | "r" = sgn > 0 ? "l" : "r", os = other(side);
    const sx = sgn > 0 ? -1 : 1;
    // near arm: straight up and out beside the head (never in front of the face)
    armW(c.hero, side, rig.localToWorld(new Vec(sx * mix(0.3, 0.55, up), sy + mix(-0.55, 0.62, up) + 0.04 * wob * up, 0.1)), [sx, 0, -0.3]);
    armW(c.hero, os, rest(c.hero, os, -0.5 + 0.05 * wob, 0.12));
    if (t > 1.0) armW(c.hero, side, rig.localToWorld(new Vec(sx * mix(0.55, 0.62, seg(t, 1.0, 1.3)), sy + 0.5 + 0.1 * Math.sin((t - 1) * 9), 0.1)), [sx, 0, -0.3]);
  });
} };

/** jaw_drop_step: leans back, steps back, both hands go to the cheeks (beside the face, never over it) */
const jaw_drop_step: ActDef = { pose: "stand", view: "actc", build(c): ActRun {
  c.hero.root.rotation.order = "YXZ";
  // 1.4 s loop: SHOCK (eyes huge) -> whole body jumps back a step, hands up beside the cheeks, mouth wide (jaw drop) -> small re-take: sag forward, snap back again
  const PER = 1.4, y0 = c.hero.root.position.y, r0 = c.hero.root.rotation.y, z0 = c.hero.root.position.z, x0 = c.hero.root.position.x;
  return { tick(t) {
    const u = wrapT(t, PER), rig = rigOf(c.hero), sy = shY(c.hero), wob = Math.sin(t * 9 + c.seed);
    // step back fast, ease half-way forward (the re-take), then snap back again
    const kk = seg(u, 0, 0.18) * (1 - 0.5 * seg(u, 0.55, 0.8) + 0.5 * seg(u, 0.8, 0.92)) * (1 - seg(u, 0.95, 1.4));
    const out = seg(u, 0.5, 0.65) * (1 - seg(u, 0.8, 0.92));   // arms fly out wide in the re-take
    const expr: Expr = "shock";
    c.hero.set(t, "stand", expr);
    const hop = Math.abs(Math.sin(cl(u / 0.22) * PI)) * 0.22 * (u < 0.22 ? 1 : 0) + 0.12 * Math.abs(Math.sin(cl((u - 0.84) / 0.16) * PI)) * (u > 0.84 ? 1 : 0);
    c.hero.root.position.set(x0, y0 + hop, z0 - 0.75 * kk + 0.03 * wob * kk);
    c.hero.root.rotation.set(-0.32 * kk - 0.04 * wob * kk, r0, 0.04 * wob * kk);
    for (const s of ["l", "r"] as ("l" | "r")[]) { const sx = s === "r" ? 1 : -1;
      armW(c.hero, s, rig.localToWorld(new Vec(sx * (mix(0.3, 0.5, kk) + 0.4 * out), sy + mix(-0.5, 0.3, kk) - 0.12 * out + 0.04 * wob * kk, 0.2)), [sx, 0.2, -0.4]); }
    return { pose: "stand", t, expr };
  } };
} };

/** arms_wide_big: both arms fly up and out: HUGE, with a bounce */
const arms_wide_big: ActDef = { pose: "stand", view: "actc", build(c): ActRun {
  return reactRun(c, [[0, "neutral"], [0.12, "shock"], [0.5, "laugh"]], (t, { rig, sy, wob }) => {
    const k = back(cl((t - 0.05) / 0.4));
    c.hero.root.position.y += 0.05 * Math.abs(Math.sin(t * 5)) * seg(t, 0.3, 0.5);
    for (const s of ["l", "r"] as ("l" | "r")[]) { const sx = s === "r" ? 1 : -1;
      armW(c.hero, s, rig.localToWorld(new Vec(sx * mix(0.3, 0.82, k), sy + mix(-0.5, 0.3, k) + 0.05 * wob, 0.1)), [sx, 0.1, -0.2]); }
  });
} };

/** shrug_small: shoulders up, palms out, head tilts: only that much? (small, negative or boring figures) */
const shrug_small: ActDef = { pose: "stand", view: "actc", build(c): ActRun {
  return reactRun(c, [[0, "neutral"], [0.15, "smug"], [1.2, "sad"]], (t, { rig, sy, wob }) => {
    const k = seg(t, 0.05, 0.35), sh = Math.sin(t * 6) * 0.5 + 0.5;
    c.hero.root.position.y += 0.035 * k * sh;
    c.hero.root.rotation.z = 0.05 * k * Math.sin(t * 3);
    for (const s of ["l", "r"] as ("l" | "r")[]) { const sx = s === "r" ? 1 : -1;
      armW(c.hero, s, rig.localToWorld(new Vec(sx * mix(0.3, 0.62, k), sy + mix(-0.5, -0.12, k) + 0.04 * sh * k, 0.3)), [sx, -0.5, -0.2]); }
    void wob;
  });
} };

export const EVERYDAY: Record<string, ActDef> = { point_up_sign, jaw_drop_step, arms_wide_big, shrug_small, hand_over, pay_counter, toss_drawer, phone_scroll, open_door, empty_pockets, shop_browse };
