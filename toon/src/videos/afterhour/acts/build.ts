// Afterhour acts, BUILD format (Dec 3): the hero USES the piece the line just added to the studio room.
// type_code (desk + screen, hands typing), point_map (marker on a map board), mocap_suit (dotted suit, a move),
// watch_counter (a big number counter ticking up, cheer), carry_box (a box carried in), hand_disc (game box handed over a counter).
// Every act is a pure function of t (seconds into the shot) and ctx.seed. Generic shapes only: no logos, no brand text.
import * as THREE from "three";
import { toonMat, outline, canvasTex, seeded } from "../common";
import { makeExtra } from "../char";
import type { Char, Look, Expr } from "../char";
import type { ActCtx, ActDef, ActRun } from "./types";
import { nameSign, themeParkStand } from "../signs";
import { foodStand, foodItem, isFood, type Food } from "../food";
import { EVERYDAY } from "./everyday";
import { isProduct, productItem, productStand, useProduct, type Product } from "../productsAll";
import { makeInsertRig, type InsertRig, type InsertComp } from "../insertrig";

type V3 = [number, number, number];
const Vec = THREE.Vector3;
const PI = Math.PI;
const cl = (x: number, a = 0, b = 1) => Math.min(b, Math.max(a, x));
const sm = (x: number) => { x = cl(x); return x * x * (3 - 2 * x); };
const seg = (t: number, a: number, b: number) => sm((t - a) / (b - a));
const mix = (a: number, b: number, k: number) => a + (b - a) * k;
const back = (u: number) => { u = cl(u); return u <= 0 ? 0.001 : 1 + 2.2 * (u - 1) ** 3 + 1.2 * (u - 1) ** 2; };
const lerpV = (a: THREE.Vector3, b: THREE.Vector3, k: number) => a.clone().lerp(b, k);
const mixHex = (a: string, b: string, k: number) => "#" + new THREE.Color(a).lerp(new THREE.Color(b), k).getHexString();
/** Dec 11 (B15, nintendo229 Famicom insert: pink-white on a red-brand table = 47% of its pixels differ from the backdrop, gate wants 50%): the insert table's tone. dark / pale are the brand colour darkened / lightened; slate / cream are NEUTRAL (never the brand colour), the
 * contrasting surface for a product whose colours are close to the brand table (pipeline/quality_gates.pick_tone picks it from the measured pixels of the failing still) */
const tableTop = (A: string) => { const t = ACT_BRAND.pinsTop; return t === "slate" ? "#2b3744" : t === "cream" ? "#f2ede1" : t === "pale" ? mixHex(A, "#ffffff", 0.7) : mixHex(A, "#000000", 0.55); };
const rigOf = (c: Char) => c.root.children[0] as THREE.Group;

// ---------------------------------------------------------------- arm IK (same as everyday.ts)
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
const armW = (c: Char, side: "l" | "r", p: THREE.Vector3, pole?: V3) => {
  const rig = rigOf(c); c.root.updateMatrixWorld(true);
  const s = side === "r" ? 1 : -1;
  ik(c, side, rig.worldToLocal(p.clone()), pole ?? [s * 1.2, -0.8, -0.3]);
};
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
const grp = (c: ActCtx) => { const g = new THREE.Group(); g.position.set(c.heroAt[0], c.heroAt[1], c.heroAt[2]); c.root.add(g); return g; };
type EL = [number, Expr][];
const ex = (t: number, l: EL): Expr => { let e = l[0][1]; for (const [a, x] of l) if (t >= a) e = x; return e; };
const world = (c: ActCtx, v: THREE.Vector3) => v.clone().add(new Vec(c.heroAt[0], c.heroAt[1], c.heroAt[2]));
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
const SKINS = ["#c68642", "#f1c27d", "#8d5524", "#e0ac69", "#a9743f"];
const partnerLook = (seed: number, body: string, legs = "#2a2f45"): Look =>
  ({ flat: true, body, legs, skin: SKINS[seed % SKINS.length], hat: "hair", hair: ["#2a1d16", "#1a1410", "#5a3a1a", "#161616"][seed % 4] });
const textMat = (w: number, h: number, draw: (g: CanvasRenderingContext2D) => void) => new THREE.MeshBasicMaterial({ toneMapped: false, map: canvasTex(w, h, draw) });

/** Dec 3 round 3: every line of text on a prop is drawn through ftext, which shrinks the font until it fits the panel (a "$1.11B" ran off the screen edge) */
/** the company colours of the HQ the shot is in (set by Ah.tsx before an act is built): act props use them instead of stock wood */
export const ACT_BRAND: { dark?: string; accent?: string; label?: string; food?: string; sign?: string; name?: string; value?: string; town?: boolean; kind?: string; product?: string; body?: string; skin?: string; pins?: boolean; pinsTop?: string; camYaw?: number; pinsH?: number; pinsComp?: InsertComp; pinsFrom?: [number, number, number]; pinsSg?: number; shelf?: { name: string; isNew: boolean }[] } = {};
export const ftext = (g: CanvasRenderingContext2D, txt: string, cx: number, cy: number, maxW: number, size: number, weight = 900) => {
  g.font = `${weight} ${size}px "Arial Black", Arial, sans-serif`; const w = g.measureText(txt).width;
  if (w > maxW) g.font = `${weight} ${Math.floor((size * maxW) / w)}px "Arial Black", Arial, sans-serif`;
  g.textAlign = "center"; g.textBaseline = "middle"; g.fillText(txt, cx, cy);
};

// ================================================================= acts
/** type_code: the hero sits at a desk, both hands tap the keyboard, a monitor facing the camera scrolls green code and ends on a check */
const type_code: ActDef = { pose: "sit", view: "actm", build(c): ActRun {
  const { hero } = c, G = grp(c);
  // Dec 12 (B22, pixar241 shots 3 / 7: occlusion 16 + edge_on_slab 2): the desk, its panel and the monitor stood at his +x, so a camera swung to his right (alt.yaw >= 0) saw them NEARER than him and covering him. Like place_model / show_product they now sit on the side AWAY from the camera: mirrored about his own seat (x = -0.55)
  const sd = (ACT_BRAND.camYaw ?? 0) >= 0 ? -1 : 1, mx = (x: number) => (sd > 0 ? x : -1.1 - x);
  hero.root.position.set(c.heroAt[0] - 0.55, c.heroAt[1] - 0.1, c.heroAt[2]); hero.root.rotation.y = 0.5 * sd;   // Dec 4: turned ~29 deg to the monitor, not 54: the camera sees his face (probe face_hidden)
  bx(G, 0.5, 0.05, 0.5, "#23252f", -0.55, 0.5, 0, 0.012); bx(G, 0.5, 0.6, 0.06, "#23252f", mx(-0.9) , 0.85, -0.05, 0.012);   // chair
  bx(G, 0.7, 0.2, 1.5, ACT_BRAND.dark ?? "#c79a62", mx(0.3), 0.7, 0, 0.02);      // (a thick top: a thin one seen edge-on is one flat bar, edge_on_slab) on four legs, never a solid side panel (a panel is a wall between the lens and him)
  for (const lx of [-0.27, 0.27]) for (const lz of [-0.62, 0.62]) bx(G, 0.08, 0.6, 0.08, ACT_BRAND.accent ?? "#8a6a4a", mx(0.3 + lx), 0.3, lz, 0.012);
  bx(G, 0.26, 0.025, 0.55, "#d7dbe6", mx(0.1), 0.82, 0.05, 0.008);   // keyboard
  const rnd = seeded(c.seed * 13 + 4), cols = ["#35e08a", "#5aff9a", "#b6ff6a", "#7affd8", "#e8fff0"];
  const tex = canvasTex(256, 512, (g) => { g.fillStyle = "#07120c"; g.fillRect(0, 0, 256, 512);
    for (let i = 0; i < 28; i++) { const ind = Math.floor(rnd() * 3) * 22, len = 40 + rnd() * 140; g.fillStyle = cols[Math.floor(rnd() * cols.length)]; g.fillRect(14 + ind, 8 + i * 18, len, 9); } });
  tex.wrapT = THREE.RepeatWrapping; tex.repeat.set(1, 0.4);
  const mon = new THREE.Group(); mon.position.set(mx(0.55), 0.81, -0.05); mon.rotation.y = -0.15 * sd; G.add(mon);
  bx(mon, 1.0, 0.64, 0.06, "#1c1c24", 0, 0.52, 0, 0.015); bx(mon, 0.08, 0.2, 0.08, "#1c1c24", 0, 0.1, 0, 0.01);
  const scr = new THREE.Mesh(new THREE.PlaneGeometry(0.9, 0.54), new THREE.MeshBasicMaterial({ map: tex, toneMapped: false })); scr.position.set(0, 0.52, 0.034); mon.add(scr);
  const ok = new THREE.Mesh(new THREE.PlaneGeometry(0.9, 0.54), textMat(256, 150, (g) => { g.fillStyle = "#0a2a14"; g.fillRect(0, 0, 256, 150); g.fillStyle = "#35ff8a"; g.beginPath(); g.arc(128, 62, 40, 0, PI * 2); g.fill();
    g.strokeStyle = "#07120c"; g.lineWidth = 12; g.lineCap = "round"; g.beginPath(); g.moveTo(108, 62); g.lineTo(124, 80); g.lineTo(152, 44); g.stroke(); g.fillStyle = "#35ff8a"; ftext(g, "RUNS!", 128, 130, 220, 28); }));
  ok.position.set(0, 0.52, 0.036); ok.visible = false; mon.add(ok);
  const star = sparks(G, new Vec(mx(0.55), 1.5, 0.3), 10, c.seed);
  const TD = 2.2, HE: EL = [[0, "focus"], [TD, "grin"]];
  return { tick(t) {
    const he = ex(t, HE); hero.set(t, "sit", he);
    tex.offset.y = (t * 0.35) % 1; ok.visible = t > TD;
    // two hands hop over the keys in turn (fast)
    for (const s of ["l", "r"] as const) {
      const ph = t * 14 + (s === "l" ? 0 : PI), hop = Math.max(0, Math.sin(ph)) * 0.12;
      armW(hero, s, world(c, new Vec(mx(0.1 + (s === "l" ? -0.04 : 0.04)), 0.88 + hop, 0.05 + (s === "l" ? -0.12 : 0.14) + Math.sin(t * 3 + (s === "l" ? 0 : 2)) * 0.05)), [s === "r" ? 1 : -1, -0.5, -0.3]);
    }
    star(t - TD);
    return { pose: "sit", t, expr: he };
  } };
} };

/** point_map: a big city map board; the hero walks along it with a marker, taps spots (pins pop), then sweeps an arm over the whole map */
const point_map: ActDef = { pose: "stand", view: "actm", build(c): ActRun {
  const { hero } = c, G = grp(c);
  hero.root.position.set(c.heroAt[0] - 0.5, c.heroAt[1], c.heroAt[2] + 0.1); hero.root.rotation.y = 0.55;
  const W = 2.4, Hh = 1.5;
  bx(G, W + 0.12, Hh + 0.12, 0.06, "#3a2f27", 0.9, 1.5, -0.35, 0.02);
  const rnd = seeded(c.seed * 17 + 2);
  const map = new THREE.Mesh(new THREE.PlaneGeometry(W, Hh), textMat(512, 320, (g) => {
    g.fillStyle = "#cfe8c4"; g.fillRect(0, 0, 512, 320);
    g.fillStyle = "#8fc7e8"; g.beginPath(); g.moveTo(0, 230); g.bezierCurveTo(140, 190, 300, 290, 512, 220); g.lineTo(512, 320); g.lineTo(0, 320); g.fill();   // water
    g.strokeStyle = "#ffffff"; g.lineWidth = 9; for (let i = 0; i < 7; i++) { g.beginPath(); g.moveTo(rnd() * 512, 0); g.lineTo(rnd() * 512, 320); g.stroke(); }
    g.strokeStyle = "#f2b630"; g.lineWidth = 12; g.beginPath(); g.moveTo(0, 90); g.lineTo(512, 140); g.stroke();
    for (let i = 0; i < 26; i++) { g.fillStyle = ["#e9d9b8", "#d4b98a", "#f1ece0"][i % 3]; g.fillRect(rnd() * 470, rnd() * 190, 24 + rnd() * 26, 18 + rnd() * 22); } }));
  map.position.set(0.9, 1.5, -0.31); G.add(map);
  const PTS: V3[] = [[0.2, 1.85, -0.28], [1.0, 1.35, -0.28], [1.65, 1.8, -0.28], [0.7, 2.0, -0.28]];
  const pins = PTS.map((p, i) => { const m = new THREE.Group(); m.position.set(...p);
    const hd = mesh(new THREE.SphereGeometry(0.115, 12, 10), toonMat(["#e5233b", "#2a7de0", "#ffc21f", "#37b85a"][i]), 0, 0.1, 0); outline(hd, 0.012); m.add(hd);
    m.add(mesh(new THREE.ConeGeometry(0.05, 0.16, 8), toonMat("#2b2b33"), 0, -0.04, 0)).rotation.x = PI; m.visible = false; G.add(m); return m; });
  const marker = new THREE.Group(); G.add(marker); const mk = mesh(new THREE.SphereGeometry(0.115, 12, 10), toonMat("#e5233b")); outline(mk, 0.012); marker.add(mk); marker.add(mesh(new THREE.ConeGeometry(0.05, 0.16, 8), toonMat("#2b2b33"), 0, -0.04, 0)).rotation.x = PI;   // the pin he carries to the board and presses in
  const T = [0.5, 1.1, 1.7, 2.3], SWEEP = 2.4, HE: EL = [[0, "focus"], [SWEEP, "grin"]];
  return { tick(t) {
    const he = ex(t, HE); hero.set(t, "stand", he);
    const i = Math.min(3, Math.max(0, T.findIndex((x, k) => t < (T[k + 1] ?? 99)) )), prev = i === 0 ? new Vec(0.3, 1.5, -0.2) : new Vec(...PTS[i - 1]);
    const tgt = new Vec(...PTS[Math.min(3, Math.max(0, T.filter((x) => t >= x).length - 1))]);
    const n = T.filter((x) => t >= x).length;
    let hand = n === 0 ? new Vec(0.3, 1.5, -0.1) : lerpV(prev.clone().add(new Vec(0, 0, 0.1)), tgt.clone().add(new Vec(0, 0, 0.1)), seg(t, T[i] - 0.45, T[i] - 0.05));
    if (n > 0) hand = tgt.clone().add(new Vec(0, 0, 0.12)).lerp(hand, 1 - seg(t, T[i] - 0.05, T[i]));
    if (t >= SWEEP) { const q = (t - SWEEP) / 0.5, j = Math.floor(q), u = seg(q - j, 0, 0.9), A = PTS[(j + 3) % 4], B = PTS[(j + 4) % 4]; hand = new Vec(mix(A[0], B[0], u), mix(A[1], B[1], u), 0.12); }   // then he keeps tracing the pinned route from pin to pin
    PTS.forEach((_, k) => { const a = t - T[k]; pins[k].visible = a >= 0; pins[k].scale.setScalar(back(a / 0.25)); });
    const s = "r"; marker.position.copy(hand).add(new Vec(0, 0.02, 0.1)); marker.rotation.set(0.5, 0, 0); marker.visible = t < SWEEP && !(n > 0 && t - T[Math.max(0, n - 1)] < 0.12);   // (after SWEEP the pins stay and the hand is the pointer)
    armW(hero, s, world(c, hand), [1, -0.6, -0.3]);
    armW(hero, "l", rest(hero, "l", -0.4, 0.2));
    return { pose: "stand", t, expr: he };
  } };
} };

/** mocap_suit: the hero in a dark suit covered in white dots (and ping-pong markers) does a dance move (arm wave, step, spin) while a camera ring tracks him */
const mocap_suit: ActDef = { pose: "stand", view: "actm", hideHat: true, build(c): ActRun {
  const { hero } = c, G = grp(c);
  hero.root.position.set(c.heroAt[0], c.heroAt[1], c.heroAt[2]);
  const rig = rigOf(hero), rnd = seeded(c.seed * 5 + 1);
  // Dec 3 round 2: a real suit. Dark navy sleeves, torso and legs over the whole body, then big white marker dots (and a few orange ping-pong balls) ON the suit. Everything hangs on the rig, so it spins / jumps with him.
  const SUIT = "#1b2340", dm = new THREE.MeshBasicMaterial({ color: "#ffffff", toneMapped: false }), om = new THREE.MeshBasicMaterial({ color: "#ff7a1a", toneMapped: false });
  const dg = new THREE.SphereGeometry(0.05, 10, 8), og = new THREE.SphereGeometry(0.07, 10, 8);
  const suitMat = toonMat(SUIT), cyl = (par: THREE.Object3D, r: number, h: number, x: number, y: number, z: number) => { const m = new THREE.Mesh(new THREE.CylinderGeometry(r, r * 0.92, h, 14), suitMat); m.position.set(x, y, z); par.add(m); return m; };
  const dot = (par: THREE.Object3D, x: number, y: number, z: number, big = false) => { const d = new THREE.Mesh(big ? og : dg, big ? om : dm); d.position.set(x, y, z); par.add(d); return d; };
  const torso = new THREE.Group(); rig.add(torso);
  const tm = new THREE.Mesh(new THREE.CapsuleGeometry(0.2, 0.42, 6, 14), suitMat); tm.position.set(0, 0.95, 0); tm.scale.set(1.15, 1, 0.8); torso.add(tm);
  for (const sx of [-1, 1]) cyl(torso, 0.085, 0.5, sx * 0.1, 0.34, 0);   // legs (standing)
  for (const [x, y] of [[-0.1, 1.2], [0.1, 1.2], [0, 1.05], [-0.14, 0.9], [0.14, 0.9], [0, 0.78], [-0.1, 0.55], [0.1, 0.55], [-0.1, 0.3], [0.1, 0.3], [-0.1, 0.1], [0.1, 0.1]]) dot(torso, x * 1.15, y, 0.17 * 0.8 + 0.05, y > 1.1 && x > 0);
  for (const [x, y] of [[-0.12, 1.25], [0.12, 1.25], [0, 0.9]]) dot(torso, x, y, -0.17);
  for (const sd of ["l", "r"] as const) {   // sleeves on the arms (upper arm on the shoulder, forearm on the elbow), dots on both
    const hand = hero.hand(sd), el = hand.parent!, sh = el.parent!, L1 = el.position.length(), L2 = hand.position.length();
    cyl(sh, 0.062, L1, 0, -L1 / 2, 0); cyl(el, 0.055, L2 * 0.85, 0, -L2 * 0.45, 0);
    dot(sh, 0, -L1 * 0.5, 0.07); dot(sh, 0.05, -L1 * 0.5, -0.05); dot(el, 0, -L2 * 0.25, 0.065); dot(el, 0, -L2 * 0.62, 0.065, true);
  }
  // the camera rig: two tripods with big lenses on both sides, a third overhead, red tally lights
  const camRig = (x: number, y: number, z: number, ry: number, sc = 1) => { const g = new THREE.Group(); g.position.set(x, 0, z); G.add(g);
    for (const a of [0, 2.1, 4.2]) { const l = bx(g, 0.04, y, 0.04, "#3a3a44", Math.cos(a) * 0.2, y / 2, Math.sin(a) * 0.2, 0); l.rotation.set(Math.sin(a) * 0.12, 0, -Math.cos(a) * 0.12); }
    const hd = new THREE.Group(); hd.position.set(0, y, 0); hd.rotation.y = ry; hd.scale.setScalar(sc); g.add(hd);
    bx(hd, 0.34, 0.26, 0.42, "#2b2b33", 0, 0.1, 0, 0.015); const lens = new THREE.Mesh(new THREE.CylinderGeometry(0.1, 0.12, 0.2, 16), toonMat("#111118")); lens.rotation.x = PI / 2; lens.position.set(0, 0.1, 0.3); hd.add(lens);
    bx(hd, 0.07, 0.07, 0.04, "#e5233b", 0.1, 0.26, 0.2, 0); const tl = new THREE.Mesh(new THREE.SphereGeometry(0.05, 8, 6), new THREE.MeshBasicMaterial({ color: "#ff3030", toneMapped: false })); tl.position.set(0.1, 0.26, 0.2); hd.add(tl);
    return hd; };
  const cams = [camRig(-1.05, 1.35, -0.5, 0.75), camRig(1.05, 1.35, -0.5, -0.75), camRig(0, 1.7, -1.3, 0, 1.15)];
  const spots: V3[] = Array.from({ length: 1 }, () => [0, 0, 0]); void spots; void rnd;
  const MOVES: [number, number][] = [[0.3, 1.0], [1.3, 2.0], [2.3, 3.2]];   // arm wave, step, spin (kid-safe: a dance, not a fight)
  const HE: EL = [[0, "focus"], [1.3, "effort"], [2.3, "grin"]];
  return { tick(t) {
    const he = ex(t, HE); hero.set(t, "stand", he);
    const rig = rigOf(hero), sp = seg(t, 2.3, 3.2);
    hero.root.rotation.set(0, 0.2 + sp * PI * 2, 0);
    cams.forEach((cm, i) => { cm.rotation.z = Math.sin(t * 2 + i) * 0.04; });
    const p1 = sm((t - MOVES[0][0]) / 0.25) - sm((t - MOVES[0][0] - 0.35) / 0.3);
    armW(hero, "r", lerpV(rest(hero, "r", -0.35, 0.3), world(c, new Vec(0.45, 1.3, 0.95)), cl(p1)), [1, -0.6, -0.3]);
    armW(hero, "l", lerpV(rest(hero, "l", -0.35, 0.3), world(c, new Vec(-0.3, 1.3, 0.4)), 0.7 * cl(p1) + 0.3 * sp), [-1, -0.6, -0.3]);
    const k = sm((t - MOVES[1][0]) / 0.25) - sm((t - MOVES[1][0] - 0.4) / 0.3);
    hero.root.position.y = c.heroAt[1] + Math.max(0, k) * 0.12 + (sp > 0 && sp < 1 ? Math.sin(sp * PI) * 0.25 : 0);
    if (sp >= 1) { armW(hero, "r", world(c, new Vec(0.55, 2.2, 0.1))); armW(hero, "l", world(c, new Vec(-0.55, 2.2, 0.1))); }
    return { pose: "stand", t, expr: he };
  } };
} };

/** watch_counter: a big screen counter ticks up in fast jumps, the hero stares then cheers with both fists and confetti */
const watch_counter: ActDef = { pose: "stand", view: "actm", build(c): ActRun {
  const { hero } = c, G = grp(c);
  hero.root.position.set(c.heroAt[0] - 0.6, c.heroAt[1], c.heroAt[2] + 0.2); hero.root.rotation.y = 0.5;
  bx(G, 2.3, 1.27, 0.12, "#14141c", 0.8, 1.9, -1.3, 0.02);      // Dec 10 (cloud occlusion 9.5%: the counter beside him was NEARER the lens than he was from a camera on its side): it hangs 1.5 m behind him, 15% bigger, a backdrop from every camera slot
  const cv = document.createElement("canvas"); cv.width = 512; cv.height = 256; const g2 = cv.getContext("2d")!;
  const tex = new THREE.CanvasTexture(cv); tex.colorSpace = THREE.SRGBColorSpace;
  const face = new THREE.Mesh(new THREE.PlaneGeometry(2.16, 1.08), new THREE.MeshBasicMaterial({ map: tex, toneMapped: false })); face.position.set(0.8, 1.9, -1.23); face.userData.popup = true; face.userData.sign = "counter"; G.add(face);   // (userData.txt: the probe's text_covered / duplicate_text read it)
  let last = "";
  // Dec 4 (Costco: the counter said "DAY ONE SALES $3.79B"): it counts up to the figure on the line's own card (ACT_BRAND.value, e.g. "$303 BILLION") with the card's label
  const m = /^(\D*)([\d][\d,]*(?:\.\d+)?)(.*)$/.exec(ACT_BRAND.value ?? "100"), pre = m ? m[1] : "", target = m ? parseFloat(m[2].replace(/,/g, "")) : 100, suf = m ? m[3] : "", dec = m && m[2].includes(".") ? m[2].split(".")[1].length : 0, comma = !!m && m[2].includes(",");
  const fmt = (v: number) => pre + (comma ? Math.round(v).toLocaleString("en-US") : v.toFixed(dec)) + suf;
  // Dec 11 (nintendo5 shot 16: "OM+ CONSOLES SO" on the board behind his head = the figure of the line's own card, twice and half hidden): when the line's figure is already on a card (ACT_BRAND.value) the in-room board prints NO text, it shows the rising bars of the count (a graph); with no card it still counts in digits
  const bars = !!ACT_BRAND.value; if (!bars) face.userData.txt = fmt(target) + " " + (ACT_BRAND.label ?? "");
  const draw = (v: number, done: boolean) => { const s = v.toFixed(2) + ":" + done; if (s === last) return; last = s;
    g2.fillStyle = "#06121c"; g2.fillRect(0, 0, 512, 256);
    if (bars) { const k = Math.min(1, v / Math.max(1e-6, target)); g2.fillStyle = done ? "#ffd84a" : "#3ad8ff"; for (let i = 0; i < 6; i++) { const hgt = 30 + 150 * ((i + 1) / 6) * Math.max(0.05, k); g2.fillRect(40 + i * 75, 226 - hgt, 55, hgt); } g2.fillStyle = "#8fa3b5"; g2.fillRect(30, 228, 452, 6); tex.needsUpdate = true; return; }
    g2.fillStyle = done ? "#ffd84a" : "#3ad8ff"; ftext(g2, fmt(v), 256, 110, 440, 150);
    g2.fillStyle = "#8fa3b5"; ftext(g2, (ACT_BRAND.label ?? "").toUpperCase(), 256, 218, 440, 38, 700); tex.needsUpdate = true; };
  const conf = sparks(G, new Vec(0.8, 1.6, 0.2), 18, c.seed), coin = sparks(G, new Vec(0.4, 1.4, 0.4), 10, c.seed + 3, "coin");
  const pointer = bx(G, 0.035, 0.035, 1, "#2a1d14", 0, 0, 0, 0.0); pointer.visible = false;      // Dec 11 (B10): the teacher's pointer
  const TD = 2.0, HE: EL = [[0, "neutral"], [0.4, "shock"], [TD, "laugh"]];
  return { tick(t) {
    const he = ex(t, HE); hero.set(t, "stand", he);
    // Dec 11 (B10, nintendo229 shot 18: he stood in front of a FINISHED chart, the bars were full from the first frame): with no digits on the board (the line's figure is on its card) the BARS climb to it over the first TD seconds, and he taps the top of the tallest bar with a pointer as it rises
    draw(bars && t < TD ? target * (Math.round(Math.max(0.04, t / TD) * 40) / 40) : target, t >= TD);   // (digits: ALWAYS the line's own figure: a count-up showed "$61 BILLION" next to the $303B card: it pops in, never counts through other numbers)
    const up = seg(t, TD, TD + 0.3), bob = t >= TD ? Math.abs(Math.sin((t - TD) * 8)) * 0.1 : 0;
    hero.root.position.y = c.heroAt[1] + bob;
    // Dec 11 (idle measure on his hands in his body frame: this act measured 0.01-0.08 m / 0.6 s for 5 s of its 6, arms hanging / held up still): while he watches the board his right hand JABS at the climbing figure and his left fist pumps with every tick (about 0.15 m a stroke); once it lands both fists pump overhead
    const wp = t < TD ? 0 : 1, ph = t * 8;
    // the pointer: from his right hand to the top of the tallest bar (the board hangs 1.5 m behind him), its tip taps the bar in rhythm while the figure climbs; once it lands it is put away and both fists pump
    const kk = Math.min(1, Math.max(0.04, t / TD)), tapY = 1.9 + (-68 + 150 * kk) * 0.00422, tip = new Vec(1.55 + 0.05 * Math.sin(ph), tapY - 0.05 + 0.08 * Math.abs(Math.sin(ph)), -1.15 + 0.1 * Math.max(0, Math.sin(ph))), handW = rigOf(hero).localToWorld(new Vec(0.34, shY(hero) + 0.02 + 0.1 * Math.sin(ph + 0.8), 0.5 + 0.06 * Math.sin(ph))), hand = handW.clone().sub(new Vec(c.heroAt[0], c.heroAt[1], c.heroAt[2]));
    if (bars && !wp) { const dir = tip.clone().sub(hand), len = dir.length(); pointer.visible = true; pointer.position.copy(hand).addScaledVector(dir.normalize(), len * 0.5); pointer.quaternion.setFromUnitVectors(new Vec(0, 0, 1), dir); pointer.scale.set(1, 1, len); } else pointer.visible = false;
    armW(hero, "r", lerpV(rest(hero, "r", -0.3, 0.3), (bars && !wp ? handW : world(c, new Vec(0.55, wp ? 1.95 + 0.34 * Math.sin((t - TD) * 10) : 1.75 + 0.16 * Math.sin(ph), 0.3))), seg(t, 0.2, 0.6)), [1, -0.6, -0.3]);
    armW(hero, "l", lerpV(rest(hero, "l", -0.3, 0.3), world(c, new Vec(wp ? -0.9 : -0.55, wp ? 1.95 + 0.34 * Math.sin((t - TD) * 10 + 3.14) : 1.35 + 0.16 * Math.sin(ph + 3.14), wp ? 0.3 : 0.35)), seg(t, 0.2, 0.6)), [-1, -0.6, -0.3]);
    void up;
    conf(t - TD); coin(t - TD - 0.2);
    return { pose: "stand", t, expr: he };
  } };
} };

/** carry_box: the hero walks in through a door frame carrying a big cardboard box, sets it down on the floor and dusts his hands */
const carry_box: ActDef = { pose: "walk", view: "actm", build(c): ActRun {
  const { hero } = c, G = grp(c);
  bx(G, 0.12, 2.3, 0.2, "#6a4a30", -1.0, 1.15, -0.9, 0.015); bx(G, 0.12, 2.3, 0.2, "#6a4a30", 1.0, 1.15, -0.9, 0.015); bx(G, 2.2, 0.12, 0.2, "#6a4a30", 0, 2.35, -0.9, 0.015);   // door frame
  bx(G, 1.9, 0.01, 0.9, "#efe9d8", 0, 0.01, -0.9, 0);   // doormat
  const box = new THREE.Group(); G.add(box);
  bx(box, 0.62, 0.46, 0.5, "#c89a5e", 0, 0, 0, 0.02); bx(box, 0.64, 0.05, 0.12, "#e9d7a9", 0, 0.24, 0, 0.008); bx(box, 0.2, 0.14, 0.02, "#2a7de0", 0, 0.02, 0.26, 0);
  const dust = sparks(G, new Vec(0.0, 0.2, 0.9), 10, c.seed + 1);
  const T0 = 1.4, T1 = 1.9, HE: EL = [[0, "focus"], [T0, "smile"], [T1, "grin"]];
  const walk = new Vec(0, 0, 0);
  return { tick(t) {
    const he = ex(t, HE), k = seg(t, 0, T0), z = mix(-1.5, -0.4, k);   // Dec 4: he stops short of the lens (his huge back filled the frame in the cloud render)
    const pose = t < T0 ? "walk" : "stand"; hero.set(t, pose, he);
    hero.root.position.set(c.heroAt[0], c.heroAt[1], c.heroAt[2] + z); hero.root.rotation.y = 0;
    walk.set(0, 0, 0);
    const down = seg(t, T0, T0 + 0.3), bend = down * (1 - seg(t, T0 + 0.35, T0 + 0.6));
    const bz = z + 0.55, by = mix(1.1, 0.25, down);
    box.position.set(0, by, bz); box.rotation.set(0, 0, 0);
    const brush = t >= T1 ? Math.sin((t - T1) * 14) * 0.08 : 0;
    const hold = (s: "l" | "r") => world(c, new Vec(s === "r" ? 0.34 : -0.34, by, bz));
    for (const s of ["l", "r"] as const) {
      const dusting = t >= T1 ? world(c, new Vec(s === "r" ? 0.2 : -0.2, 1.1 + (s === "r" ? brush : -brush), z + 0.35)) : hold(s);
      armW(hero, s, dusting, [s === "r" ? 1 : -1, -0.6, -0.1]);
    }
    void bend; dust(t - T0 - 0.28);
    return { pose, t, expr: he };
  } };
} };

/** carry_in (Dec 10, Nintendo "First, carry in a desk." showed him idle beside a desk that was already there): the line's NEW piece is carried in. The hero holds the real room piece
 *  (shrunk to an armful, his face stays clear above it), walks it to a spot 1.15 m short of its place, sets it down (it grows to its true size with a dust burst, a desk worker only
 *  sits down after), turns, walks back to his spot brushing off his hands and keeps brushing. A later cut of the same line (the piece is already there) starts at that last part. */
type CarryPiece = { g: THREE.Group; home?: V3; x0: number; x1: number; z0: number; z1: number; y1: number; carried?: boolean };
const carry_in: ActDef = { pose: "walk", view: "actm", build(c): ActRun {
  const { hero } = c, G = grp(c);
  const cp = (c.arg as { carry?: CarryPiece } | undefined)?.carry;
  const F = new Vec(c.heroAt[0], c.heroAt[1], c.heroAt[2]);
  const home = cp?.home ? new Vec(cp.home[0], cp.home[1], cp.home[2]) : F.clone().add(new Vec(2.5, 0, -2.4));
  // he crosses IN FRONT of the piece's spot in profile (the lens sees the piece in his arms and his face), stops 1.25 m short of it on the lens side, and sets it down behind that
  const sgn = home.x - F.x >= 0 ? 1 : -1;
  const D = home.clone().add(new Vec(0, 0, 1.25)); D.y = F.y;
  const S = D.clone().add(new Vec(-sgn * 1.9, 0, 0.3));
  const dW = S.distanceTo(D), dR = D.distanceTo(F);
  const T_W = Math.max(0.9, Math.min(1.5, dW / 1.4)), T_S = T_W + 0.5, T_R0 = T_S + 0.15, T_R1 = T_R0 + (dR < 0.2 ? 0 : Math.max(0.6, Math.min(1.4, dR / 1.4)));
  const CAP = 0.95, capY = (y: number) => Math.max(-CAP, Math.min(CAP, y));      // face gate: his face never turns more than ~55 deg from the lens (a sideways shuffle with the piece, not a walk away)
  const yawW = capY(sgn * CAP), yawR = capY(Math.atan2(F.x - D.x, F.z - D.z));
  const homeRot = cp ? cp.g.rotation.y : 0;
  const EX = cp ? cp.x1 - cp.x0 : 1, EZ = cp ? cp.z1 - cp.z0 : 1, W = Math.max(0.2, EX, EZ), H = cp ? Math.max(0.2, cp.y1) : 1, sc = Math.min(1, 0.7 / W, 0.38 / H);      // Dec 12 (B24, subway240 shot 1: occlusion 0.092 on the walk frame, the armful of B23 covered > 8% of a close lens): 0.7 x 0.38 m      // Dec 11 (nintendo229 / ikea230 shot 1: the carried top / sofa was a big white shape across his body, 10.9% of the frame): an armful, about 0.85 m wide and 0.45 m high (Dec 11, ikea230 shot 2: the carried armchair at 1.05 m covered 9.5% of the frame in front of his legs = 4 occlusion fails, the gate stays at 8%: it is a smaller armful)
  // Dec 10 (eye check: the carried desk / board read as a thin sliver): the piece is turned so its LONG side faces the lens while he walks past in profile (its long axis runs along his heading), and held far enough ahead that his body does not hide it
  const turn = EX >= EZ ? -PI / 2 : 0, ahead = 0.62 + 0.3 * W * sc, SIDE = Math.max(0.2, Math.min(EX, EZ));
  if (cp) cp.carried = true;
  const dust = sparks(G, new Vec(home.x - F.x, 0.15, home.z - F.z), 10, c.seed + 3);
  const HE: EL = [[0, "focus"], [T_S, "smile"], [T_R1, "grin"]];
  const BASE_Y = 0.34;      // held at the belt: above the red floor band, below his chin
  // Dec 10 (Nintendo cloud, eye check: the desk he carries is tiny and dark in a dim corner): a warm key light travels WITH the piece (above it, on the lens side), so what he carries is always lit
  const key = new THREE.PointLight("#fff4dc", 95, 8, 2); G.add(key);      // (Dec 10: 38 -> 95, a second warm fill from the lens side: the piece is the brightest thing in the shot)
  const fill = new THREE.PointLight("#ffe2b0", 45, 6, 2); G.add(fill);      // (G is the act's own group at heroAt: removed with the shot)
  return { tick(t) {
    const he = ex(t, HE), tt = cp ? t : T_R1 + 0.01 + t;      // no piece to carry (a later cut of the line): straight to the brushing
    let pos: THREE.Vector3, yaw: number, pose: "walk" | "stand" = "stand";
    if (tt < T_W) { pos = S.clone().lerp(D, seg(tt, 0, T_W) * 0.5 + (tt / T_W) * 0.5); yaw = yawW; pose = "walk"; }
    else if (tt < T_R0) { pos = D.clone(); yaw = yawW; }
    else if (tt < T_R1) { const k = (tt - T_R0) / (T_R1 - T_R0); pos = D.clone().lerp(F, seg(tt, T_R0, T_R1) * 0.5 + k * 0.5); yaw = yawR + (0 - yawR) * seg(k, 0.8, 1); pose = "walk"; }
    else { pos = F.clone(); yaw = 0; }
    hero.set(tt, pose, he);
    hero.root.position.copy(pos); hero.root.rotation.y = yaw; if (tt >= T_S + 0.2 && pose === "stand") hero.root.position.y += 0.07 * Math.abs(Math.sin((tt - T_S) * 6.5)); hero.root.updateMatrixWorld(true);
    const fw = new Vec(Math.sin(yaw), 0, Math.cos(yaw)), rt = new Vec(Math.cos(yaw), 0, -Math.sin(yaw));
    const rl = (s: "l" | "r", dy: number, z: number, dx = 0.2) => rigOf(hero).localToWorld(new Vec(s === "r" ? dx : -dx, shY(hero) + dy, z));
    // Dec 10 (eye check: "stands beside the desk smiling, arms down" = idle): after the set-down he CLAPS the dust off, both hands travelling together and apart at the chest (about 0.3 m a stroke), never hanging
    const clapDx = 0.04 + 0.27 * (0.5 + 0.5 * Math.sin((tt - T_S - 0.2) * 13));      // Dec 10: a real clap at the chest (each hand ~0.3 m a stroke) + a bounce: later cuts of the line show him celebrating the piece, never standing with his hands down
    if (cp && tt < T_S) {
      const u = seg(tt, T_W, T_S), hold = pos.clone().addScaledVector(fw, ahead); hold.y += BASE_Y;
      const at = hold.clone().lerp(home, u); at.y += Math.sin(u * PI) * 0.08;      // Dec 12 (B24, subway240 shot 2: 80% of his head hidden at the set-down frame): the piece is lifted only 0.08 m on its way down (was 0.3) and grows back to full size late (u^3), so in the middle of the set-down it is still an armful at belt height, not a full-size block at head height between the lens and him
      cp.g.position.copy(at); cp.g.rotation.order = "YXZ"; { const ry = (yaw + turn) + (homeRot - yaw - turn) * u, tl = 0.55 * (1 - u), nz = new THREE.Vector3(0, 1, 0).applyEuler(new THREE.Euler(tl, ry, 0, "YXZ")).z; cp.g.rotation.set(nz >= 0 ? tl : -tl, ry, 0); }   // Dec 11 (nintendo229 shot 1: the carried desk top seen EDGE-ON at lens height = one flat bar across the frame): the piece is rolled about its long axis (0.55 rad) so its top face turns toward the lens, and settles flat as it is set down
      cp.g.scale.setScalar(sc + (1 - sc) * u * u * u);
      cp.g.userData.down = false; cp.g.visible = true;
      const half = Math.max(0.24, Math.min(0.6, SIDE * sc / 2 + 0.08));
      for (const s of ["l", "r"] as const) {
        const side = rt.clone().multiplyScalar(s === "r" ? half : -half), pc = at.clone().add(side); pc.y += H * sc * 0.5 * (1 - u);
        const tgt = u > 0.55 ? lerpV(pc, rl(s, -0.5, 0.15), seg(u, 0.55, 1)) : pc;
        armW(hero, s, tgt, [s === "r" ? 1 : -1, -0.6, -0.1]);
      }
      dust(tt - T_W - 0.3);
    } else {
      if (cp) { cp.g.position.copy(home); cp.g.rotation.set(0, homeRot, 0); cp.g.scale.setScalar(1); cp.g.userData.down = true; }
      for (const s of ["l", "r"] as const) armW(hero, s, tt >= T_S + 0.2 ? rl(s, -0.1, 0.42, clapDx) : rl(s, -0.45, 0.3), [s === "r" ? 1 : -1, -0.6, -0.1]);
      if (cp) dust(tt - T_W - 0.3);
    }
    { const lp = cp && tt < T_S ? cp.g.position : pos; key.position.set(lp.x - F.x, lp.y + 2.1 - F.y, lp.z + 1.5 - F.z); fill.position.set(lp.x - F.x + sgn * 1.2, lp.y + 0.6 - F.y, lp.z + 1.9 - F.z); }
    void F; void rt;
    return { pose, t: tt, expr: he };
  } };
} };

/** hand_disc: a clerk behind a counter slides a game box across; the hero grabs it, holds it up and the clerk gives a thumbs-up cheer */
const hand_disc: ActDef = { pose: "stand", view: "actm", build(c): ActRun {
  const { hero } = c, G = grp(c);
  hero.root.position.set(c.heroAt[0] - 0.35, c.heroAt[1], c.heroAt[2] + 0.3); hero.root.rotation.y = 0.5;
  const clerk = makeExtra(partnerLook(c.seed + 1, "#8f5de5"));
  clerk.root.position.set(c.heroAt[0] + 1.3, c.heroAt[1], c.heroAt[2] - 0.55); clerk.root.rotation.y = -0.45; c.root.add(clerk.root); clerk.root.userData.actPartner = true;
  bx(G, 1.9, 0.95, 0.6, "#3a4a7a", 0.9, 0.475, -0.05); bx(G, 2.0, 0.19, 0.7, "#efe9d8", 0.9, 0.915, -0.05, 0.015);
  const game = new THREE.Group(); G.add(game);
  bx(game, 0.3, 0.42, 0.05, "#14141c", 0, 0, 0, 0.015); bx(game, 0.26, 0.26, 0.055, "#f2b630", 0, 0.04, 0, 0); bx(game, 0.26, 0.05, 0.06, "#e5233b", 0, -0.14, 0, 0);
  const star = sparks(G, new Vec(0.2, 1.7, 0.4), 12, c.seed), coin = sparks(G, new Vec(0.2, 1.5, 0.4), 8, c.seed + 2, "coin");
  const TG = 0.9, HE: EL = [[0, "neutral"], [0.5, "smile"], [TG, "laugh"]], CE: EL = [[0, "smile"], [TG, "laugh"]];
  const START = new Vec(1.3, 1.18, -0.2), MID = new Vec(0.45, 1.16, 0.15), UP = new Vec(0.1, 1.95, 0.35);
  return { tick(t) {
    const he = ex(t, HE), ce = ex(t, CE);
    hero.set(t, "stand", he); clerk.set(t + 0.3, "stand", ce);
    const slide = seg(t, 0.15, 0.7), lift = seg(t, TG, TG + 0.35);
    const p = lerpV(lerpV(START, MID, slide), UP, lift); game.position.copy(p); game.rotation.set(0, mix(0.4, -0.2, slide), 0);
    const hs = "r" as const;
    armW(hero, hs, lerpV(lerpV(rest(hero, hs, -0.35, 0.3), world(c, MID.clone().add(new Vec(0.25, 0.0, 0.05))), seg(t, 0.2, 0.62)), world(c, p.clone().add(new Vec(0.2, -0.05, 0.05))), seg(t, TG - 0.1, TG)), [1, -0.6, -0.2]);
    armW(hero, "l", lerpV(rest(hero, "l", -0.35, 0.3), world(c, p.clone().add(new Vec(-0.2, -0.05, 0.05))), seg(t, TG - 0.1, TG + 0.05)), [-1, -0.6, -0.2]);
    const cs = "l" as const, push = seg(t, 0.0, 0.4) * (1 - seg(t, 0.45, 0.7));
    armW(clerk, cs, lerpV(rest(clerk, cs, -0.35, 0.3), world(c, START.clone().add(new Vec(-0.1, 0.05, 0.1))), push), [-1, -0.6, -0.2]);
    armW(clerk, "r", lerpV(rest(clerk, "r", -0.35, 0.3), world(c, new Vec(1.9, 2.2, -0.2)), seg(t, TG, TG + 0.3)), [1, -0.6, -0.2]);
    clerk.root.position.y = c.heroAt[1] + (t > TG ? Math.abs(Math.sin((t - TG) * 8)) * 0.08 : 0);
    star(t - TG - 0.1); coin(t - TG - 0.3);
    return { pose: "stand", t, expr: he };
  } };
} };

/** high_five: the hero walks over to a coworker standing at a desk and they slap hands up high (confetti), then a fist bump */
const high_five: ActDef = { pose: "walk", view: "actm", build(c): ActRun {
  const { hero } = c, G = grp(c);
  const mate = makeExtra(partnerLook(c.seed + 4, ACT_BRAND.accent ?? "#3f7f6a")); mate.root.position.set(c.heroAt[0] + 0.7, c.heroAt[1], c.heroAt[2] - 0.45); mate.root.rotation.y = -1.2; c.root.add(mate.root); mate.root.userData.actPartner = true;   // a step behind the hero line: his back never fills the lens   // Dec 11 (B11, nintendo229 last room shot: he high-fived NOBODY): the add call sat INSIDE this comment, so the coworker was never in the scene
  bx(G, 1.2, 0.17, 0.6, "#c79a62", 1.45, 0.725, -0.3, 0.02);      // Dec 11 (B10, ikea230 shot 22: this desk top seen edge-on = a flat bar across 37% of the frame, edge_on_slab): a thick top (the smallest extent is no longer under a quarter of the next) bx(G, 0.06, 0.78, 0.55, "#8a6a4a", 1.45, 0.39, -0.3, 0.02); bx(G, 0.5, 0.34, 0.05, "#1c1c24", 1.55, 1.1, -0.35, 0.012);
  const star = sparks(G, new Vec(0.35, 1.9, 0.1), 14, c.seed), star2 = sparks(G, new Vec(0.35, 1.9, 0.1), 10, c.seed + 6);
  const TW = 0.5, TH = 0.7, HE: EL = [[0, "smile"], [TH, "laugh"]];   // quick: both walk in, hands meet at 0.7 s and hold with jumps + sparks (a still at any later frame shows the clap)
  const HIGH = new Vec(0.2, 2.15, 0.1);
  return { tick(t) {
    const he = ex(t, HE), k = seg(t, 0, TW), pose = t < TW ? "walk" : "stand";
    hero.set(t, pose, he); mate.set(t + 0.4, "stand", ex(t, [[0, "smile"], [TH, "laugh"]]));
    hero.root.position.set(c.heroAt[0] + mix(-1.6, -0.55, k), c.heroAt[1] + (t > TH ? Math.abs(Math.sin((t - TH) * 9)) * 0.08 : 0), c.heroAt[2]); hero.root.rotation.y = mix(PI / 2, 0.5, k) - 0.2;      // (Dec 11, B13: ends 0.3 rad (was 0.7) off the lens: the lenses that keep the mate's whole box in frame (framing.ACT_PEOPLE_AABB) are the far ones, his face must still read from them)
    mate.root.position.x = c.heroAt[0] + mix(1.25, 0.8, k);      // Dec 11 (B13): he walks in from 1.25 to 0.8 (was 1.8 to 0.95): the gate's person box (both arms, 0.6 m either side of his root) then fits a normal lens at the gate frames (framing.ACT_PEOPLE_AABB)
    const up = seg(t, TW - 0.3, TH), hit = t > TH ? Math.sin((t - TH) * 16) * 0.05 * Math.max(0, 1 - (t - TH) * 1.5) : 0;
    // Dec 11 (hand measure in his body frame: 0.13 m / 0.6 s at the dips of this act): after the slap the raised hand keeps waving with the cheer (about 0.12 m a stroke) and his free fist pumps at the chest, never a held pose
    const cheer = t > TH + 0.4 ? Math.sin((t - TH) * 9) : 0;
    armW(hero, "r", lerpV(rest(hero, "r", -0.35, 0.2), world(c, HIGH.clone().add(new Vec(-0.04 + hit, 0.12 * cheer, 0.1 * cheer))), up), [1, -0.6, -0.2]);
    armW(hero, "l", lerpV(rest(hero, "l", -0.3, 0.2), world(c, new Vec(-0.3, 1.35 + 0.22 * Math.sin((t - TH) * 9 + 1.6), 0.4)), seg(t, TH, TH + 0.4)), [-1, -0.6, -0.1]);
    armW(mate, "l", lerpV(rest(mate, "l", -0.35, 0.2), world(c, HIGH.clone().add(new Vec(0.04 - hit, 0, 0))), up), [-1, -0.6, -0.2]);
    armW(mate, "r", world(c, new Vec(mate.root.position.x - c.heroAt[0] + 0.45, 0.95, -0.2)), [1, -0.6, 0]);      // (his free hand rests 0.45 m beside him, on the desk top: it travels with him, never past the box the gate measures)
    mate.root.position.y = c.heroAt[1] + (t > TH ? Math.abs(Math.sin((t - TH) * 9 + 1)) * 0.08 : 0);
    star(t - TH); star2(t - TH - 0.25);
    return { pose, t, expr: he };
  } };
} };

/** push_button: a counter with a huge red button; the hero slams it again and again (his other hand stacks parcels beside it), the bar on the pre-order board fills and a bell flashes */
const push_button: ActDef = { pose: "stand", view: "actm", build(c): ActRun {
  const { hero } = c, G = grp(c);
  hero.root.position.set(c.heroAt[0] - 0.35, c.heroAt[1], c.heroAt[2] + 0.2); hero.root.rotation.y = 0.55;
  bx(G, 1.3, 0.95, 0.6, "#2b2b33", 0.75, 0.475, -0.1); bx(G, 1.4, 0.06, 0.7, "#fcaf17", 0.75, 0.98, -0.1, 0.015);
  const btn = new THREE.Group(); btn.position.set(0.45, 1.01, 0.0); G.add(btn);
  const cap = new THREE.Mesh(new THREE.CylinderGeometry(0.2, 0.22, 0.12, 20), toonMat("#e5233b")); cap.position.y = 0.06; outline(cap, 0.015); btn.add(cap);
  const cv = document.createElement("canvas"); cv.width = 512; cv.height = 256; const g2 = cv.getContext("2d")!;
  const tex = new THREE.CanvasTexture(cv); tex.colorSpace = THREE.SRGBColorSpace;
  const face = new THREE.Mesh(new THREE.PlaneGeometry(1.4, 0.7), new THREE.MeshBasicMaterial({ map: tex, toneMapped: false })); face.position.set(0.55, 1.95, -0.3); face.scale.setScalar(0.85); face.userData.popup = true; face.userData.sign = "board"; G.add(face);
  bx(G, 1.28, 0.68, 0.08, "#14141c", 0.55, 1.95, -0.36, 0.02);
  let last = -1;
  const draw = (fill: number, lit: boolean) => { const q = Math.round(fill * 40) + (lit ? 100 : 0); if (q === last) return; last = q;
    g2.fillStyle = "#06121c"; g2.fillRect(0, 0, 512, 256); g2.fillStyle = "#cfe8d8"; ftext(g2, (ACT_BRAND.label ?? "COUNT").toUpperCase(), 256, 60, 440, 70, 800);
    g2.fillStyle = "#1f3b66"; g2.fillRect(40, 130, 432, 70); g2.fillStyle = lit ? "#ffd84a" : "#3ee07a"; g2.fillRect(40, 130, 432 * fill, 70); tex.needsUpdate = true; };
  const star = sparks(G, new Vec(0.5, 1.7, 0.1), 10, c.seed + 8), coin = sparks(G, new Vec(0.5, 1.4, 0.2), 8, c.seed + 9, "coin");
  // Dec 12 (B17, ikea230 shots 15 / 20: 'he stands pointing at a counter'): the free hand WORKS too: with every order he takes a parcel from beside his hip, carries it over and stacks it beside the button (3 high, then a new stack)
  const mkp = (col: string) => { const g = new THREE.Group(); bx(g, 0.26, 0.17, 0.22, col, 0, 0, 0, 0.012); bx(g, 0.28, 0.03, 0.06, "#e9d7a9", 0, 0.095, 0, 0.006); G.add(g); return g; };
  const stack = ["#c89a5e", "#d9b27a", "#b8864a"].map(mkp), held = mkp("#c89a5e"), SX = 0.3, SZ = 0.0, FEED = new Vec(-0.15, 1.1, 0.4);
  stack.forEach((g, i) => { g.position.set(SX, 1.01 + 0.085 + 0.17 * i, SZ); g.visible = false; });
  const HE: EL = [[0, "focus"], [1.2, "grin"], [2.4, "laugh"]];
  return { tick(t) {
    const he = ex(t, HE); hero.set(t, "stand", he);
    const PP = 0.9, pn = Math.floor(Math.max(0, t - 0.3) / PP), pph = (Math.max(0, t - 0.3) % PP) / PP, carrying = t >= 0.3 && pph < 0.5, placed = t < 0.3 ? 0 : (pn + (pph >= 0.5 ? 1 : 0));
    stack.forEach((g, i) => { g.visible = placed > 0 && i < ((placed - 1) % 3) + 1; });
    const topY = 1.01 + 0.17 * (placed > 0 ? ((placed - 1) % 3) + (pph < 0.5 ? 1 : 0) : 0) + 0.12, hT = new Vec(SX, topY, SZ + 0.05);
    const handL = t < 0.3 ? FEED : carrying ? lerpV(FEED, hT, seg(pph, 0, 0.5)).add(new Vec(0, 0.18 * Math.sin(PI * Math.min(1, pph / 0.5)), 0)) : lerpV(hT, FEED, seg(pph, 0.5, 1));
    held.visible = carrying; held.position.copy(handL).add(new Vec(0, -0.06, 0.02));
    const per = 0.45, n = Math.floor(t / per), ph = (t % per) / per, press = t < 0.3 ? 0 : Math.sin(Math.min(1, ph * 2) * PI) * (ph < 0.5 ? 1 : 0);
    btn.position.y = 1.01 - 0.07 * press;
    const reach = world(c, new Vec(0.45, 1.2 + 0.22 * (1 - press) * (t < 0.3 ? 0 : 1) + (t < 0.3 ? -0.1 : 0), 0.0));
    armW(hero, "r", lerpV(rest(hero, "r", -0.35, 0.3), reach, seg(t, 0.0, 0.3)), [1, -0.6, -0.1]);
    armW(hero, "l", lerpV(rest(hero, "l", -0.3, 0.2), world(c, handL), seg(t, 0.0, 0.3)), [-1, -0.6, -0.1]);
    const fill = cl(Math.max(0, n - 1) / 5 + (t > 0.3 ? ph * 0.2 : 0)); draw(fill, ph < 0.3 && n > 0);
    star(t - 1.2); coin(t - 1.6);
    return { pose: "stand", t, expr: he };
  } };
} };

/** sand_wood: a carpenter's workbench with a saw, planks and little wooden toys; the hero holds a wooden duck and sands it with a block, sawdust flies, then he holds the duck up */
const sand_wood: ActDef = { pose: "stand", view: "actm", build(c): ActRun {
  const { hero } = c, G = grp(c);
  hero.root.position.set(c.heroAt[0] - 0.35, c.heroAt[1], c.heroAt[2] + 0.35); hero.root.rotation.y = 0.5;
  bx(G, 1.9, 0.09, 0.8, "#b97a3c", 0.75, 0.95, -0.1, 0.02);
  for (const x of [-0.1, 1.6]) for (const z of [-0.4, 0.2]) bx(G, 0.1, 0.92, 0.1, "#8a5a30", x, 0.46, z, 0.015);
  bx(G, 1.7, 0.05, 0.6, "#8a5a30", 0.75, 0.35, -0.1, 0.01);
  bx(G, 0.7, 0.05, 0.24, "#d9b27a", 1.2, 1.01, -0.3, 0.012); bx(G, 0.6, 0.05, 0.22, "#c99a62", 1.22, 1.06, -0.3, 0.012);          // planks
  const saw = new THREE.Group(); saw.position.set(1.15, 1.12, 0.05); saw.rotation.y = 0.25; G.add(saw);
  bx(saw, 0.7, 0.14, 0.012, "#c8ccd6", 0, 0, 0, 0.008); bx(saw, 0.16, 0.16, 0.05, "#7a4a22", -0.4, 0.02, 0, 0.01);                    // saw blade + handle
  for (const [x, col] of [[0.1, "#e5233b"], [0.3, "#2a7de0"], [0.5, "#ffc21f"]] as Array<[number, string]>) bx(G, 0.14, 0.14, 0.14, col, x, 1.07, -0.35, 0.012);   // painted wooden blocks
  const duck = new THREE.Group(); duck.position.set(0.62, 1.0, 0.0); G.add(duck);
  const dk = (g: THREE.BufferGeometry, col: string, x: number, y: number, z: number) => { const m = mesh(g, toonMat(col), x, y, z); outline(m, 0.012); duck.add(m); return m; };
  dk(new THREE.SphereGeometry(0.2, 14, 12), "#e6b86a", 0, 0.2, 0).scale.set(1.2, 0.85, 0.9); dk(new THREE.SphereGeometry(0.12, 12, 10), "#e6b86a", 0.2, 0.42, 0); dk(new THREE.ConeGeometry(0.05, 0.12, 8), "#d9602a", 0.34, 0.41, 0).rotation.z = -PI / 2;
  const block = new THREE.Group(); G.add(block); bx(block, 0.2, 0.07, 0.12, "#7d8a99", 0, 0, 0, 0.012); bx(block, 0.2, 0.012, 0.12, "#c9a24a", 0, -0.04, 0, 0);   // sanding block
  const dust = sparks(G, new Vec(0.7, 1.35, 0.05), 10, c.seed + 21), dust2 = sparks(G, new Vec(0.6, 1.35, 0.05), 10, c.seed + 22);
  const SANDT = 0.4, UP = 3.3, HE: EL = [[0, "focus"], [UP, "grin"]];
  return { tick(t) {
    const he = ex(t, HE); hero.set(t, "stand", he);
    const sway = t >= SANDT && t < UP ? Math.sin((t - SANDT) * 11) : Math.sin(t * 5);   // the whole body rocks with the strokes (and bounces when he holds the duck up)
    hero.root.position.set(c.heroAt[0] - 0.05 + sway * 0.05, c.heroAt[1] + Math.abs(sway) * 0.02, c.heroAt[2] + 0.4);
    const sanding = t >= SANDT && t < UP, up = seg(t, UP, UP + 0.4);
    const sx = 0.62 + (sanding ? Math.sin((t - SANDT) * 11) * 0.18 : 0);
    const hand = lerpV(new Vec(sx, 1.32, 0.1), new Vec(0.2 + Math.sin(t * 7) * 0.2, 1.8 + Math.sin(t * 6) * 0.16, 0.3), up);   // Dec 11 (hands in his body frame: 0.12-0.26 m / 0.6 s once the duck is up): he waves the finished duck about (about 0.2 m a stroke)
    block.position.copy(hand).add(new Vec(0, -0.1, 0)); block.rotation.set(0, 0.3, 0);
    block.visible = t < UP + 0.3;
    duck.position.set(mix(0.62, 0.2, up), mix(1.0, 1.55, up) + (up > 0.99 ? Math.sin(t * 6) * 0.16 : 0), mix(0.0, 0.35, up)); duck.position.x += up > 0.99 ? Math.sin(t * 7) * 0.2 : 0; duck.rotation.y = up * 0.7;
    armW(hero, "r", lerpV(rest(hero, "r", -0.35, 0.3), world(c, hand), seg(t, 0, SANDT)), [1, -0.6, -0.1]);
    armW(hero, "l", lerpV(rest(hero, "l", -0.3, 0.2), world(c, up > 0.99 ? new Vec(0.0, 1.55 + 0.2 * Math.sin(t * 7 + 2), 0.35) : new Vec(0.42 + sway * 0.04, 1.25 + Math.abs(sway) * 0.04, 0.1 + 0.2 * up)), seg(t, 0, SANDT)), [-1, -0.6, -0.1]);
    dust(t - 0.9); dust2(t - 1.8);
    return { pose: "stand", t, expr: he };
  } };
} };

/** mould_bricks: a brick-moulding machine (hopper on top, a press, a slot, a tray); the hero pulls the lever, the press drops and a brick pops onto the tray, three times; he catches the last brick and holds it up */
const mould_bricks: ActDef = { pose: "stand", view: "actm", build(c): ActRun {
  const { hero } = c, G = grp(c);
  hero.root.position.set(c.heroAt[0] - 0.4, c.heroAt[1], c.heroAt[2] + 0.35); hero.root.rotation.y = 0.5;
  const A = ACT_BRAND.accent ?? "#ffd500", D = ACT_BRAND.dark ?? "#d01012";
  bx(G, 1.1, 1.3, 0.75, "#59606e", 0.75, 0.65, -0.2); bx(G, 1.14, 0.1, 0.8, "#2b2f3a", 0.75, 1.35, -0.2); bx(G, 0.85, 0.32, 0.6, D, 0.75, 1.56, -0.2, 0.02);   // body, cap, hopper
  for (let i = 0; i < 4; i++) bx(G, 0.2, 0.12, 0.2, i % 2 ? A : "#2a7de0", 0.5 + i * 0.17, 1.78, -0.2 + (i % 2) * 0.1, 0.01);   // raw bricks in the hopper
  bx(G, 0.62, 0.17, 0.04, "#14141c", 0.75, 0.8, 0.19, 0.01); bx(G, 1.0, 0.05, 0.5, "#c8ccd6", 0.75, 0.6, 0.45, 0.012);          // slot, tray
  const press = new THREE.Group(); press.position.set(0.75, 1.08, 0.2); G.add(press); bx(press, 0.6, 0.2, 0.08, "#c8ccd6", 0, 0, 0, 0.012);
  const lever = new THREE.Group(); lever.position.set(0.12, 1.2, 0.1); G.add(lever);
  bx(lever, 0.06, 0.5, 0.06, "#c8ccd6", 0, -0.25, 0, 0.01); const knob = mesh(new THREE.SphereGeometry(0.09, 12, 10), toonMat("#e5233b"), 0, -0.52, 0); outline(knob, 0.01); lever.add(knob);
  const mkBrick = (col: string) => { const b = new THREE.Group(); bx(b, 0.26, 0.14, 0.16, col, 0, 0, 0, 0.012); for (const x of [-0.07, 0.07]) for (const z of [-0.035, 0.035]) { const st = mesh(new THREE.CylinderGeometry(0.03, 0.03, 0.04, 8), toonMat(col), x, 0.09, z); b.add(st); } b.visible = false; G.add(b); return b; };
  const bricks = [mkBrick(D), mkBrick(A), mkBrick(D)], SPOT = [0.95, 0.65, 0.3], T = [0.6, 1.4, 2.2], TAKE = 2.8;
  const dust = sparks(G, new Vec(0.75, 0.95, 0.3), 8, c.seed + 31);
  const HE: EL = [[0, "focus"], [TAKE, "grin"]];
  return { tick(t) {
    const he = ex(t, HE); hero.set(t, "stand", he);
    const pull = Math.max(...T.map((x) => Math.sin(Math.PI * cl((t - x) / 0.45))));
    const sway = Math.sin(t * 7) * 0.5 * (t < TAKE ? 1 : 0.4);
    hero.root.position.set(c.heroAt[0] - 0.4 + sway * 0.04, c.heroAt[1] + Math.abs(sway) * 0.015, c.heroAt[2] + 0.35);
    const a = -pull * 0.9; lever.rotation.x = a;
    const tip = new Vec(0.12, 1.2 - 0.5 * Math.cos(a), -0.5 * Math.sin(a) + 0.1);
    press.position.y = 1.08 - 0.12 * Math.max(0, pull - 0.4);
    bricks.forEach((b, i) => { const u = (t - T[i] - 0.25) / 0.45; b.visible = u > 0 && !(i === 2 && t > TAKE + 0.05);
      const land = new Vec(SPOT[i], 0.69, 0.45), slot = new Vec(0.75, 0.82, 0.25); b.position.copy(lerpV(slot, land, cl(u))).add(new Vec(0, Math.sin(Math.PI * cl(u)) * 0.22, 0)); b.rotation.y = (1 - cl(u)) * 1.2; });
    const up = seg(t, TAKE + 0.1, TAKE + 0.6), tray = new Vec(SPOT[2], 0.75, 0.45), top = new Vec(0.1, 1.75, 0.5);
    const held = lerpV(tray, top, up).add(new Vec(0, up > 0.99 ? Math.sin(t * 6) * 0.05 : 0, 0));
    const hand = t < TAKE - 0.3 ? tip : lerpV(tip, held, seg(t, TAKE - 0.3, TAKE + 0.1));
    if (t > TAKE + 0.05) { bricks[2].visible = true; bricks[2].position.copy(held).add(new Vec(0, 0.1, 0)); bricks[2].rotation.y = up * 0.8; }
    armW(hero, "r", lerpV(rest(hero, "r", -0.35, 0.3), world(c, hand), seg(t, 0, 0.35)), [1, -0.6, -0.1]);
    armW(hero, "l", rest(hero, "l", -0.3, 0.2), [-1, -0.6, -0.1]);
    dust(t - 2.3);
    return { pose: "stand", t, expr: he };
  } };
} };

/** eat_bite: the line named a food (a $1.50 hot dog): a tray with the food + a drink; he picks the food up, brings it to his mouth, takes a BITE (the end disappears, crumbs fly), chews happily, then holds it up */
const eat_bite: ActDef = { pose: "stand", view: "actm", build(c): ActRun {
  const { hero } = c, G = grp(c), kind: Food = isFood(ACT_BRAND.food ?? "") ? (ACT_BRAND.food as Food) : "hot_dog";
  const stand = foodStand(kind); stand.position.set(0.75, 0, 0.05); stand.rotation.y = -0.25; G.add(stand);
  const it = foodItem(kind); it.root.userData.product = true; G.add(it.root);   // the product in his hand is cartoon-big (probe gate: >= 8% of the frame)
  // Dec 12 (B22, subway240 shots 3 / 4 / 5: product_small 6, the sandwich covers 1-6% of the frame): a FLAT food (sandwich, taco, pizza: a small frontal area) is scaled up until its front covers about the same area as a hot dog / burger does at 2.0
  const fb = new THREE.Box3().setFromObject(it.root), fs = fb.getSize(new THREE.Vector3()), fa = Math.max(0.03, Math.max(fs.x, fs.z) * fs.y); it.root.scale.setScalar(Math.max(2.2, Math.min(3.6, 2.2 * Math.sqrt(0.13 / fa))));      // Dec 12 (B24, subway240 shot 3 / 4 / 5 still product_small 0.035-0.075 with the 3.2 cap): a little bigger, and held lower (BITE_UP) so the face rays stay clear
  const BASE = new Vec(-0.45, 0, 0.3), RY = 0.6, f = new Vec(Math.sin(RY), 0, Math.cos(RY)), axis = new Vec(Math.cos(RY), 0, -Math.sin(RY));
  const mouth = new Vec(BASE.x, hero.headY - 0.1, BASE.z).addScaledVector(f, 0.3);
  const crumbs = sparks(G, mouth.clone().add(new Vec(0, -0.05, 0)), 8, c.seed + 41, "coin");
  const plate = new Vec(0.62, 1.08, 0.07), GRAB = 0.3, MOUTH = 0.85, BITE = 1.0, END = 12, HE: EL = [[0, "focus"], [MOUTH, "grin"], [BITE, "laugh"], [4.5, "grin"]];      // Dec 12 (B22, subway240 eat_bite idle 0.009 m): he keeps eating (bite after bite) the whole cut, the quiet tail (food lowered, hands still) is gone
  return { tick(t) {
    const he = ex(t, HE); hero.set(t, "stand", he);
    const chew = t > BITE && t < END ? Math.sin((t - BITE) * 13) : 0;
    hero.root.position.set(c.heroAt[0] + BASE.x, c.heroAt[1] + Math.abs(chew) * 0.02, c.heroAt[2] + BASE.z); hero.root.rotation.y = RY;
    // Dec 12 (B24, subway240 shots 3 / 4 / 5 on cloud 48987553959: face_covered 3 (the food at his mouth hid 80-100% of his head) + idle 0.01 m (a bite along the line of sight moves nothing the lens sees)): a bite is a lift. The food rises from the belly to just under his chin (never in front of the 5 face rays of the probe) and sinks again, one bite every 1.1 s, 0.4 m a stroke, sideways to the lens; the hand counts for the idle gate only while it is outside the head disc (0.42 m round his head), so the stroke lives below it
    const BITE_UP = 0.33, STROKE = 0.5, PER = 1.0;      // (MOUTH 1.25 -> 0.85 and BITE 1.6 -> 1.0: a later cut of the line starts 0.2 s into the act and lasts 1.6 s, the bites must already run in it)
    const lift = t > BITE && t < END ? 0.5 + 0.5 * Math.cos((t - BITE) * 2 * PI / PER) : 1;
    const hold = mouth.clone().addScaledVector(axis, -0.17).add(new Vec(0, -BITE_UP - (1 - lift) * STROKE, 0));
    const lower = new Vec(0.1, mouth.y - 0.3, BASE.z + 0.45).addScaledVector(f, 0.0);
    let p = lerpV(plate, hold, seg(t, GRAB, MOUTH));
    if (t > END) p = lerpV(hold, lower, seg(t, END, END + 0.5));
    it.root.position.copy(p); it.root.rotation.set(0, RY * seg(t, GRAB, MOUTH), 0.12 * seg(t, GRAB, MOUTH));
    it.chunk.visible = t < BITE;
    armW(hero, "r", lerpV(rest(hero, "r", -0.35, 0.3), world(c, p.clone().add(new Vec(0, -0.03, 0))), seg(t, 0, GRAB)), [1, -0.6, -0.1]);
    armW(hero, "l", rest(hero, "l", -0.3, 0.2), [-1, -0.6, -0.1]);
    crumbs(t - BITE);
    return { pose: "stand", t, expr: he };
  } };
} };

/** hang_sign: the line NAMES / MEANS something (a name, a motto): a big sign with the words drops onto the wall (bounce), he taps it twice and grins */
const hang_sign: ActDef = { pose: "stand", view: "actm", build(c): ActRun {
  const { hero } = c, G = grp(c);
  const sign = nameSign(ACT_BRAND.sign ?? ACT_BRAND.name ?? ACT_BRAND.label ?? "NAME", ACT_BRAND.dark, ACT_BRAND.accent); sign.position.set(0.85, 3.4, -0.3); G.add(sign);
  const TAP = Array.from({ length: 16 }, (_, i) => 1.5 + 0.6 * i), HE: EL = [[0, "focus"], [1.3, "grin"]];      // Dec 12 (B22, subway240 hang_sign idle 0.007 m): he keeps tapping and underlining the sign for the whole cut, not just the first three taps
  return { tick(t) {
    const he = ex(t, HE); hero.set(t, "stand", he);
    const d = seg(t, 0.2, 0.9), bounce = t > 0.9 ? Math.exp(-(t - 0.9) * 5) * Math.sin((t - 0.9) * 14) * 0.08 : 0;
    sign.position.y = mix(3.4, 1.75, d) + bounce; sign.rotation.z = (1 - d) * 0.15;
    hero.root.position.set(c.heroAt[0] - 0.45, c.heroAt[1], c.heroAt[2] + 0.15); hero.root.rotation.y = 0.5;
    const hit = Math.max(...TAP.map((x) => Math.sin(PI * cl((t - x) / 0.35)))), tgt = new Vec(0.7 + Math.sin(t * 2.2) * 0.3, 1.55 + hit * 0.1 + Math.sin(t * 4) * 0.05, -0.12 + 0.1 * (1 - hit));      // (his hand underlines the sign left to right between the taps)
    armW(hero, "r", lerpV(rest(hero, "r", -0.35, 0.3), world(c, tgt), seg(t, 1.0, 1.4)), [1, -0.6, -0.3]);
    armW(hero, "l", rest(hero, "l", -0.4, 0.2));
    return { pose: "stand", t, expr: he };
  } };
} };

/** place_model: the line is about theme parks: a table, and he places a ride, a castle and a coaster onto it one by one (each pops in).
 *  Dec 12 (B20, ikea230 rows 3-4: "one arm stretched out toward the table, reads as pointing"): the models stand in a tight cluster at the NEAR end of the table, he steps in toward it and works with BOTH hands on the piece he is building: each beat the new model is lifted
 *  (hands under it, it settles with a bounce) and set down, then he turns / nudges the pieces one after another (both hands travel round the model he has hold of). */
const place_model: ActDef = { pose: "stand", view: "actm", build(c): ActRun {
  const { hero } = c, G = grp(c);
  // Dec 11 (ikea230 shot 13: the table stood on the lens side, nearer the lens than he was, and its top read as one flat edge-on bar across the frame): like show_product the table stands on the side AWAY from the camera (sd), he turns to it, his hands mirror
  const sd = (ACT_BRAND.camYaw ?? 0) >= 0 ? -1 : 1, mx = (x: number) => (sd > 0 ? x : -0.9 - x), hs = (s: "l" | "r"): "l" | "r" => (sd > 0 ? s : s === "r" ? "l" : "r"), ax1 = (s: "l" | "r") => (s === "r" ? 1 : -1);
  const TZ = 0.0, TX = 0.5;   // the table's centre (x in the mirrored frame): its near end is right beside him
  const table = themeParkStand(ACT_BRAND.accent, ACT_BRAND.dark, ACT_BRAND.town, ACT_BRAND.kind, ACT_BRAND.name); G.add(table); table.position.set(mx(TX), 0, TZ);
  const models = table.children.slice(-3) as THREE.Object3D[], bsc = models.map((m) => m.scale.x * 0.72);
  const LX = [-0.28, 0, 0.28];   // (mirrored frame) the cluster: 0.28 m apart, within his reach once he has stepped in
  models.forEach((m, i) => m.position.x = sd * LX[i]);
  const base = models.map((m) => m.position.clone());
  const T = [0.35, 0.85, 1.35], HE: EL = [[0, "focus"], [T[2], "grin"]];
  // the piece he works on is HELD in both hands in front of his chest (toward the lens: the probe sees both hands the whole time), lifted from its spot, turned and nudged, then set back down as the next one pops in; after the third he lifts each one in turn
  const wins: [number, number, number][] = [[0, T[0], T[1]], [1, T[1], T[2]], [2, T[2], T[2] + 0.55]];
  for (let m = 0; m < 12; m++) wins.push([m % 3, T[2] + 0.55 + 0.75 * m, T[2] + 0.55 + 0.75 * (m + 1)]);
  const heldness = (i: number, t: number) => Math.max(0, ...wins.filter((w) => w[0] === i).map((w) => seg(t, w[1], w[1] + 0.25) * (1 - seg(t, w[2] - 0.25, w[2]))));
  return { tick(t) {
    const he = ex(t, HE); hero.set(t, "stand", he);
    const step = seg(t, 0, 1.4), hx = mx(-0.45 + 0.5 * step), hz = 0.35;   // he steps in toward the table (his x in the mirrored frame: -0.45 -> 0.05)
    hero.root.position.set(c.heroAt[0] + hx, c.heroAt[1], c.heroAt[2] + hz); hero.root.rotation.y = 0.55 * sd;
    const hold = new Vec(hx - sd * 0.2, hero.headY * 0.6 + 0.04 * Math.sin(t * 7), hz + 0.5);   // (act frame) a little toward the table side of his chest, 0.5 m out toward the lens
    let hmax = 0, hp = hold;
    models.forEach((m, i) => {
      const a = t - T[i], h = a > 0 ? heldness(i, t) : 0, rest0 = new Vec(table.position.x + base[i].x, base[i].y + (a < 0.3 ? Math.max(0, 0.25 * (1 - a / 0.3)) : 0), TZ + base[i].z);
      const at = a > 0 ? lerpV(rest0, hold.clone().setY(hold.y - 0.17), h) : rest0;   // (the model's origin is its base: 0.17 m under its middle)
      m.visible = a > 0; m.scale.setScalar(bsc[i] * back(a / 0.3));
      m.position.set(at.x - table.position.x, at.y, at.z - TZ); m.rotation.y = a * 0.8 + h * Math.sin(t * 5) * 0.5;
      if (h > hmax) { hmax = h; hp = at.clone().setY(at.y + 0.17); }
    });
    const w = 0.15 + 0.03 * Math.sin(t * 9), tgtR = world(c, new Vec(hp.x - sd * w, hp.y + 0.03 * Math.sin(t * 9 + 1), hp.z + 0.06)), tgtL = world(c, new Vec(hp.x + sd * w, hp.y - 0.03 * Math.sin(t * 9 + 1), hp.z + 0.06));   // both hands one each side of the piece, working it
    const reach = (s: "l" | "r", tg: THREE.Vector3) => armW(hero, s, lerpV(rest(hero, s, s === "r" ? -0.35 : -0.4, 0.3), tg, Math.min(seg(t, 0.15, 0.5), 0.15 + 0.85 * hmax)), [ax1(s), -0.6, -0.1]);
    reach(hs("r"), tgtR); reach(hs("l"), tgtL);
    return { pose: "stand", t, expr: he };
  } };
} };

/** a warm key light on the act corner (Dec 4: the product / game shots were dark and wall-less) */
/** Dec 4 (Nintendo: "the room never visibly grows"): the display of every product shown so far stands behind him at eye height in the act framing; each newly added piece pops on (scale overshoot) early in the shot */
const SLOT = new Vec(0.8, 1.5, -0.15);   // where the newest product goes on the shelf: within his reach once he steps toward it
const actShelf = (G: THREE.Object3D, A: string, D: string) => {
  const items = (ACT_BRAND.shelf ?? []).filter((q) => isProduct(q.name)); if (!items.length) return (_t: number) => {};
  const gap = 0.72, n = items.length, w = n * gap + 0.3, sh = new THREE.Group(); sh.name = "display_shelf"; G.add(sh);
  const board = new THREE.Mesh(new THREE.BoxGeometry(w, 0.07, 0.4), new THREE.MeshBasicMaterial({ color: A })); board.name = "display_board"; board.position.set(SLOT.x - (n - 1) * gap / 2, SLOT.y - 0.2, SLOT.z); sh.add(board);
  for (const x of [board.position.x - w / 2 + 0.08, board.position.x + w / 2 - 0.08]) { const lg = new THREE.Mesh(new THREE.BoxGeometry(0.06, SLOT.y - 0.2, 0.06), new THREE.MeshBasicMaterial({ color: D })); lg.name = "display_leg"; lg.position.set(x, (SLOT.y - 0.2) / 2, SLOT.z); sh.add(lg); }
  const its = items.map((q, i) => { const it = productItem(q.name as Product, A, D); it.scale.setScalar(1.7); it.position.set(SLOT.x - (n - 1 - i) * gap, SLOT.y, SLOT.z); it.rotation.y = -0.2; sh.add(it); return { it, isNew: q.isNew }; });
  return (t: number) => { for (const { it, isNew } of its) { const k = isNew ? Math.max(0, Math.min(1, (t - 0.25) / 0.35)) : 1, pop = k < 1 ? 1.15 * Math.sin(k * Math.PI * 0.55) / Math.sin(Math.PI * 0.55) : 1; it.scale.setScalar(Math.max(0.001, 1.7 * (k >= 1 ? 1 : pop))); } };
};
const actLight = (G: THREE.Object3D) => { const L = new THREE.PointLight("#fff1d6", 30, 8, 2); L.position.set(0.5, 2.7, 1.6); G.add(L); return L; };

/** show_product: the line named a product. A table with it; he picks it up, holds it up and USES it (useProduct): cards fan and flick, the cartridge goes in and out of the console, the handheld is played, the grips slide onto the tablet.
 *  His working hand moves on the product the whole time (never "he just holds it"). */
const show_product: ActDef = { pose: "stand", view: "actm", build(c): ActRun {
  const { hero } = c, A = ACT_BRAND.accent ?? "#e60012", D = ACT_BRAND.dark ?? "#2b2b30", ins = !!ACT_BRAND.pins, kind: Product = isProduct(ACT_BRAND.product ?? "") ? (ACT_BRAND.product as Product) : "prod_console";
  const sd = ins ? 1 : (ACT_BRAND.camYaw ?? 0) >= 0 ? -1 : 1;   // Dec 8 (face_covered): the ACT shot holds the product chest-low and on the side AWAY from the camera (the camera swings to +x when yaw >= 0): a rule of the act, not of one shot
  const BASE = new Vec(-0.35, 0, 0.35), RY = 0.45 * sd, plate = new Vec(sd > 0 ? 0.75 : -1.45, 1.15, 0.1), GRAB = 0.3, UP = 1.0, HE: EL = [[0, "focus"], [UP, "grin"], [2.2, "laugh"]];
  // Dec 4 (Nintendo v7): a product INSERT is the shared insert rig (insertrig.ts): the room and the person are hidden, two sleeved forearms hold the product. The ACT shot keeps him: he uses the product, then reaches out and places it on the shelf.
  const rig: InsertRig | undefined = ins ? makeInsertRig(c, hero, { sleeve: ACT_BRAND.body ?? "#e60012", skin: ACT_BRAND.skin ?? "#c68642", mat: A, top: tableTop(A), look: world(c, new Vec(0.5, 1.2, 0.65)), tableY: c.heroAt[1] + (kind === "prod_console" ? -0.7 : 0.55), H: ACT_BRAND.pinsH, comp: ACT_BRAND.pinsComp, camFrom: ACT_BRAND.pinsFrom ? new THREE.Vector3(...ACT_BRAND.pinsFrom) : undefined, sg: ACT_BRAND.pinsSg }) : undefined;
  const G = grp(c); if (ins) G.userData.insertKeep = true;
  const camRight = (): Vec | undefined => { if (!ACT_BRAND.pinsFrom) return undefined; const r = new Vec(0, 1, 0).cross(new Vec(...ACT_BRAND.pinsFrom).sub(world(c, new Vec(0.5, 1.2, 0.65)))); r.y = 0; return r.lengthSq() > 1e-6 ? r.normalize() : undefined; };   // Dec 10: the lens's right axis (an insert composition looks from the side: "centred sideways" is along it, not along world x)
  const TALL = ins && kind === "prod_tablet" ? 1.35 : 1;   // Dec 8: the wide tablet is drawn chunkier in the insert (a 3:1 product could not be 15% of the frame without touching its edges)
  actLight(G);
  if (!ins) { const stand = productStand(kind, A, D); stand.position.set(sd > 0 ? 0.75 : -1.45, 0, 0.05); stand.rotation.y = -0.25 * sd; G.add(stand); }
  // insert: a lone cartridge is drawn big; the wide tablet is held upright to use the tall frame
  const SC = ins ? ({ prod_cartridge: 2.7, prod_tablet: 2.05, prod_fleet: 1.9, prod_console: 2.0 } as Record<string, number>)[kind] ?? 2.6 : 2.1, port = false, it = productItem(kind, A, D); it.userData.ins = ins; it.scale.set(SC, SC * TALL, SC); if (ins && kind === "prod_console") it.userData.padDrop = 0.03;   // Dec 7 insert: the console is seen above, the two wired pads (cords) are held in the hands below it
  const TILT = ins && kind === "prod_car" ? 0.9 : ins && kind === "prod_console" ? 0.42 : kind === "prod_console" ? 0.36 : ins && kind === "prod_fleet" ? 0.12 : 0.1;      // Dec 12 (B23, tesla242 shot 6 object_cut: the 2.6:1 car side view has NO camera distance where it is both inside the frame and >= 15% of it, every composition of insert_fit.json was a closed window): the insert car leans its roof toward the lens (0.9 rad) so the picture is a car seen from above-the-side, about 1.7:1
      // Dec 11 (B13, nintendo229 shot 7, edge_on_slab 46%): the console held in the ACT shot at 0.1 rad is a flat bar to a chest-level lens (the gate wants its face turned > 10 deg): 0.36 rad (21 deg) leans its top toward the lens
  it.userData.product = true; G.add(it);
  const shelfTick = ins ? (_t: number) => {} : actShelf(G, A, D);
  let cen: THREE.Vector3 | undefined;
  return { tick(t) {
    const he = ex(t, HE); hero.set(t, "stand", he); shelfTick(t);
    const bob = Math.sin(t * 5) * 0.03;   // Dec 10 (insert window): an INSERT holds the product in both hands from its FIRST frame and the use stroke runs the whole shot (it used to glide in from the shelf for 1 s, so the product's size in the frame doubled between the two gate frames and no camera distance could keep it >= 15% and uncut: tt54)
    const u = Math.max(0, t - GRAB), ss = ins ? 0.5 - 0.5 * Math.cos(Math.PI * 2 * t / 0.9) : 0.5 - 0.5 * Math.cos(Math.PI * 2 * u / 0.9), s = ss, tz = 0.5 * Math.sin(Math.PI * 2 * u / 0.9) * seg(t, GRAB, GRAB + 0.25);   // Dec 8 (idle): the ACT's use stroke starts the moment the hands arrive (the probe frame sits ~0.75 s into the shot) and repeats every 0.9 s; tz = the Game Boy's small tilt   // one real stroke every 0.7 s: the wrist travels >= 0.4 m each way, never a held still
    hero.root.position.set(c.heroAt[0] + (ins ? 0.5 : BASE.x), c.heroAt[1] + Math.abs(bob) * 0.5, c.heroAt[2] + (ins ? -0.05 : BASE.z)); hero.root.rotation.y = ins ? 0 : RY + Math.sin(t * 1.6) * 0.08;   // Dec 11 (nintendo5: the insert's hidden hero stood 0.9 m from the product, his arms were at full reach and could not travel: the probe measured 0.04-0.15 m / 0.6 s): in an insert he stands right behind the product (like play_game's insert) so the wrists really travel
    const up = 1, pres = ins ? 0 : 0.5 - 0.5 * Math.cos(Math.PI * 2 * t / 1.4); let hold = new Vec(BASE.x + 0.85, hero.headY * 0.66 + bob, BASE.z + 0.3);   // Dec 10 (nintendo4: the product hung at his hip / stood on the stand beside him): the ACT holds it in both hands from the FIRST frame (up = 1), at chest height toward the lens, and PRESENTS it: it rises and pushes out toward the lens every 1.4 s (pres)
    if (ins) {
      // Dec 7 (object_cut): the product is CENTRED in the frame between the hands (the camera looks at (0.5, 1.2, 0.65)); the use-moves are small strokes around that centre
      hold = new Vec(0.5, 1.2 - 0.02 * (ACT_BRAND.pinsH ?? 2), 0.65);
      if (kind === "prod_handheld") hold = hold.clone().add(new Vec(0, 0.15 * s, 0));   // lifted to play, then lowered
    } else hold = new Vec(BASE.x + sd * 0.42, hero.headY * 0.70 + 0.10 * pres + bob, BASE.z + 0.55 + 0.14 * pres);   // Dec 7 (every medium read 'points at a desk'): the ACT shot keeps the product HELD UP in front of his chest and uses it (deals / fans the cards, cartridge in and out, plays the handheld, slides the grips): it is never carried off to a shelf (the shelf already shows the earlier products)
    const sc = SC, p = lerpV(plate, hold, up);
    if (ins) {   // Dec 7 (object_cut): centre the product's real bounding box (not its origin) on the frame centre, measured once at rest
      if (!cen) { const H0 = new Vec(0.5, 1.2 - 0.02 * (ACT_BRAND.pinsH ?? 2), 0.65); it.scale.set(sc, sc * TALL, sc); it.position.copy(H0); it.rotation.set(TILT, 0.25, 0); useProduct(it, kind, 0, 0); G.updateMatrixWorld(true);
        cen = world(c, H0).sub(new THREE.Box3().setFromObject(it).getCenter(new Vec())); }
      p.add(cen); }
    it.scale.set(sc, sc * TALL, sc);
    it.position.copy(p); it.rotation.set(TILT, 0.25, !ins && kind === "prod_handheld" ? tz : 0); const off0 = useProduct(it, kind, t, s, ins ? 1 : -sd).multiplyScalar(sc), off = port ? new Vec(-off0.y, off0.x, off0.z) : off0;
    if (ins) { G.updateMatrixWorld(true); const rr = camRight(), gap = world(c, rr ? new Vec(0.5, 1.2, 0.65) : new Vec(0.5, 0, 0)).sub(new THREE.Box3().setFromObject(it).getCenter(new Vec())), sh = rr ? rr.multiplyScalar(gap.dot(rr)) : new Vec(gap.x, 0, 0); p.add(sh); it.position.add(sh); }   // the live box stays centred sideways (parts slide in the use-move)
    const free = new Vec(p.x + off.x, p.y + off.y, p.z + off.z + 0.05);
    if (ins && kind === "prod_handheld") { const th = Math.sin(t * 9); free.x += 0.06 * sc * th; free.y += 0.012 * sc * Math.abs(Math.cos(t * 9)); }   // Dec 11 (nintendo5 shot 11: handheld insert 0.065 m / 0.6 s = idle): the working thumb travels between the two buttons in rhythm with the presses (a hand-only move, the product's box is untouched: insert_fit.json stays valid)
    if (ins && kind === "prod_tablet") { const sw = t * 9.5; free.x -= 0.07 * sc * (0.5 + 0.5 * Math.sin(sw)); free.y += 0.06 * sc * Math.sin(sw + 1.0); }   // Dec 11 (shot 13: tablet insert 0.037 m): the thumb swipes across the screen   // the working hand follows the real use move (deal / insert / detach / place); no extra sway
    if (ins && kind === "prod_cartridge") { const th = Math.sin(t * 9.5); free.x += 0.07 * sc * th; free.z += 0.03 * sc * Math.cos(t * 9.5); }   // Dec 11 (hand measure in his body frame: cartridge insert 0.13-0.2 m / 0.6 s, under the gate): the working hand seats the cartridge with a rocking push (a hand-only move: the product's box is untouched, insert_fit.json stays valid)
    if (ins && kind === "prod_fleet") { const th = Math.sin(t * 8.5); free.x += 0.08 * sc * th; free.y += 0.05 * sc * Math.abs(Math.cos(t * 8.5)); }   // Dec 11 (fleet insert 0.05-0.29 m): the hand slides the newest unit along the row, to and fro
    const wsd = ins ? 1 : -sd, wN: "l" | "r" = wsd > 0 ? "r" : "l", hN: "l" | "r" = wsd > 0 ? "l" : "r";   // the working hand is the one on the near (body) side, the holding hand grips the far side
    const hTar = world(c, new Vec(p.x - wsd * (kind === "prod_tablet" ? 0.157 * sc : kind === "prod_cartridge" ? 0.07 * sc : 0.22), p.y - (kind === "prod_tablet" && ins ? 0 : 0.1), p.z + 0.02)), wTar = world(c, free);
    const wT = lerpV(rest(hero, wN, -0.35, 0.3), wTar, seg(t, 0, GRAB)), hT = lerpV(rest(hero, hN, -0.3, 0.2), hTar, seg(t, 0, GRAB));   // (the hands ARRIVE over the first second, the idle gate's relative hand motion; the INSERT's product does not move with them: it is placed from the hands' final targets, below)
    let rT = wsd > 0 ? wT : hT, lT = wsd > 0 ? hT : wT;
    if (!ins && kind === "prod_handheld") { G.updateMatrixWorld(true); it.updateMatrixWorld(true); lT = it.localToWorld(new Vec(-0.1, -0.06, 0.04)); rT = it.localToWorld(new Vec(0.1, -0.06, 0.04)); }   // Dec 8: both thumbs on the Game Boy's grips; the small tilt moves the two hands against each other (a real stroke)
    if (ins && kind === "prod_console") {   // Dec 7 (Famicom insert: no controllers visible): the two WIRED PADS hang below the console and the hands hold them, thumbs working
      it.updateMatrixWorld(true); const hp = (n: string, sx: number) => { const q = it.getObjectByName(n); return q ? q.getWorldPosition(new Vec()).add(new Vec(0.08 * sx * Math.sin(t * 8), -0.075 + 0.08 * Math.sin(t * 8 + (sx > 0 ? 0 : 2)), 0.07)) : undefined; };
      lT = hp("padL", -1) ?? lT; rT = hp("padR", 1) ?? rT; }
    armW(hero, "r", rT, [1, -0.6, -0.1]); armW(hero, "l", lT, [-1, -0.6, -0.1]);   // (his real arms keep working even when the rig shows the forearms: the idle probe watches the wrist path)
    if (rig) { const fin = kind === "prod_console" ? [lT, rT] : wsd > 0 ? [hTar, wTar] : [wTar, hTar]; const sh = rig.set(fin[0], fin[1]); it.position.add(sh); rig.set(lT, rT); }   // Dec 10: the product keeps the place the hands' FINAL targets give it from the first frame (a constant shift: the insert's size in the frame is the same at every gate frame); the visible forearms are drawn where the hands are now (arriving)   // both hands must reach: the PRODUCT moves with the clamped hands, the arm never stretches
    return { pose: "stand", t, expr: he };
  } };
} };

/** play_game: a game line: a TV with a moving game (a scrolling course, a red jumper), a console on the table and a controller in his hands, thumbs working; he cheers when the jumper clears a gap */
const play_game: ActDef = { pose: "stand", view: "actm", build(c): ActRun {
  const { hero } = c, A = ACT_BRAND.accent ?? "#e60012", D = ACT_BRAND.dark ?? "#2b2b30";
  const rig: InsertRig | undefined = ACT_BRAND.pins ? makeInsertRig(c, hero, { sleeve: ACT_BRAND.body ?? "#e60012", skin: ACT_BRAND.skin ?? "#c68642", mat: A, top: tableTop(A), look: world(c, new Vec(0.95, 1.1, 0.4)), tableY: c.heroAt[1] - 0.5, H: ACT_BRAND.pinsH, comp: ACT_BRAND.pinsComp, camFrom: ACT_BRAND.pinsFrom ? new THREE.Vector3(...ACT_BRAND.pinsFrom) : undefined, sg: ACT_BRAND.pinsSg }) : undefined;   // the shared insert rig (insertrig.ts): the room and the person are hidden, two sleeved forearms hold the controller
  const sd = ACT_BRAND.pins ? 1 : (ACT_BRAND.camYaw ?? 0) >= 0 ? -1 : 1, mx = (x: number) => (sd > 0 ? x : -0.7 - x);   // Dec 8 (face_covered): TV, table and console sit on the side AWAY from the camera (mirrored about the hero)
  const G = grp(c), OX = ACT_BRAND.pins ? 0 : 0.95; if (ACT_BRAND.pins) G.userData.insertKeep = true;   // Dec 7 (face_covered): in the act shot the TV and table sit further right, never behind his face
  actLight(G);
  const tv = new THREE.Group(); tv.name = "tv"; tv.userData.product = true;   // the game on the TV is the product being shown
  const shelfTick = ACT_BRAND.pins ? (_t: number) => {} : actShelf(G, A, D); tv.position.set(mx(0.95 + OX), ACT_BRAND.pins ? 1.18 : 1.1, -0.1); if (ACT_BRAND.pins) tv.scale.setScalar(0.9); tv.rotation.y = -0.3 * sd; G.add(tv);
  bx(tv, 1.5, 0.95, 0.1, "#15151a", 0, 0.5, 0, 0.015); bx(tv, 0.5, 0.08, 0.3, "#15151a", 0, 0.0, 0, 0.01);
  const W = 256, H = 160, cv = document.createElement("canvas"); cv.width = W; cv.height = H; const g2 = cv.getContext("2d")!, tex = new THREE.CanvasTexture(cv);
  const scr = new THREE.Mesh(new THREE.PlaneGeometry(1.38, 0.84), new THREE.MeshBasicMaterial({ map: tex, toneMapped: false })); scr.position.set(0, 0.5, 0.056); tv.add(scr);
  if (!ACT_BRAND.pins) { bx(G, 1.4, 0.06, 0.6, "#f4efe6", mx(0.95 + OX), 0.62, 0.2, 0.015); for (const x of [0.35 + OX, 1.55 + OX]) bx(G, 0.06, 0.6, 0.06, "#6b7280", mx(x), 0.3, 0.2, 0.01); }
  const con = productItem("prod_console", A, D); con.scale.setScalar(2.0); con.position.set(mx(0.95 + OX), 0.75, 0.2); con.userData.product = true; (con.getObjectByName("cart") as THREE.Object3D).position.y = 0.045; if (!ACT_BRAND.pins) G.add(con);
  const pad = bx(G, 0.26, 0.07, 0.12, "#e9e9ee", 0, 0, 0, 0.008); bx(pad, 0.05, 0.012, 0.012, D, -0.06, 0.04, 0, 0); bx(pad, 0.012, 0.05, 0.012, D, -0.06, 0.04, 0, 0); const btns = [0.04, 0.09].map((x) => bx(pad, 0.026, 0.012, 0.026, A, x, 0.04, 0, 0));
  const HE: EL = [[0, "focus"], [1.6, "grin"], [2.6, "laugh"]];
  return { tick(t) {
    const he = ex(t, HE); hero.set(t, "stand", he); shelfTick(t);
    g2.fillStyle = "#6ab4ff"; g2.fillRect(0, 0, W, H); g2.fillStyle = "#fff"; for (const x of [30, 150]) g2.fillRect(((x - t * 20) % 300 + 300) % 300 - 20, 30, 50, 14);
    const sc = (t * 90) % 64; g2.fillStyle = "#8a4b2a"; for (let i = -1; i < 6; i++) { if (i % 3 === 1) continue; g2.fillRect(i * 64 - sc, 120, 64, 40); }
    const jump = Math.max(0, Math.sin(t * 4)), jy = 100 - 46 * jump; g2.fillStyle = A; g2.fillRect(70, jy, 20, 20); g2.fillStyle = "#fff"; g2.fillRect(80, jy + 4, 6, 6); tex.needsUpdate = true;
    const bob = Math.sin(t * 6) * 0.015;
    hero.root.position.set(c.heroAt[0] + (ACT_BRAND.pins ? 0.75 : -0.35), c.heroAt[1] + Math.abs(bob), c.heroAt[2] + (ACT_BRAND.pins ? 0.4 : 0.45)); hero.root.rotation.y = ACT_BRAND.pins ? 0 : 0.3 * sd;   // (insert: the hidden hero stands at the pad so his arms can really reach it: the probe measures his real hands)
    const lift = 0.5 - 0.5 * Math.cos(Math.PI * 2 * t / 1.4), PS = ACT_BRAND.pins ? 2.0 : 1;
    // Dec 7 (SMB insert: pad and hands not visible): the INSERT is a player-POV shot: the TV with the level in the upper half, the pad (2x) held in both hands in the lower half; the room, table and console are not drawn
    const hp = ACT_BRAND.pins ? new Vec(0.95 + 0.09 * Math.sin(t * 3), 0.62 + 0.02 * lift + bob, 1.5) : new Vec(mx(0.3 * lift), 0.8 + 0.4 * lift + bob, 0.85);
    pad.scale.setScalar(PS); pad.position.copy(hp); pad.rotation.set(Math.sin(t * 7) * 0.2 + (ACT_BRAND.pins ? 0.9 : 0), 0.2, ACT_BRAND.pins ? -0.3 * Math.sin(t * 4) : Math.cos(t * 7) * 0.15);   // (insert: tilted back toward the player's face so the buttons read)
    // PLAYING: the right thumb hits A / B in rhythm (the button goes down with it), the left thumb works the D-pad on the off-beat: thumb presses of ~7 cm at ~1.4 Hz
    const PW = ACT_BRAND.pins ? 14 : 9, pr = Math.max(0, Math.sin(t * PW)), pl = Math.max(0, -Math.sin(t * PW)), lean = Math.sin(t * (ACT_BRAND.pins ? 5 : 4));   // Dec 11 (hands measured in his body frame: the play_game insert 0.18-0.30 m / 0.6 s, at the gate): the insert's player mashes the buttons faster (12.5 rad/s) and leans the pad more   // the player leans the pad left / right with the jumps on the TV (Dec 10: in the ROOM shot too: its thumbs alone measured 0.18-0.20 m / 0.6 s at every act time = idle at the gate limit, nintendo2 shot 9)
    btns[0].position.y = 0.04 - 0.012 * pr; btns[1].position.y = 0.04 - 0.012 * pl;
    const LEAN = ACT_BRAND.pins ? 0.19 : 0.13;      // Dec 11 (test_act_motion: ins:play_game measured 0.24 m / 0.6 s at 1.2 s, below the 0.25 bar): the insert's player leans the pad further (0.12 -> 0.19 m) and mashes harder      // Dec 10: the room shot leans the pad twice as far (hands counter-moving 0.26 m): the measured motion was 0.17-0.29 m / 0.6 s, at the idle limit
    const rT = world(c, new Vec(hp.x + 0.1 * PS, hp.y + (0.05 - 0.07 * pr) * PS + LEAN * lean, hp.z + 0.02 * PS + (ACT_BRAND.pins ? 0.1 : 0))), lT = world(c, new Vec(hp.x - 0.1 * PS, hp.y + (0.05 - 0.07 * pl) * PS - LEAN * lean, hp.z + 0.02 * PS + (ACT_BRAND.pins ? 0.1 : 0)));
    armW(hero, "r", rT, [1, -0.6, -0.1]); armW(hero, "l", lT, [-1, -0.6, -0.1]); if (rig) pad.position.add(rig.set(lT, rT));
    return { pose: "stand", t, expr: he };
  } };
} };

/** staff_in: designers walk in through the door, each sits at a desk, and the hero hands the first one a sketch */
const staff_in: ActDef = { pose: "stand", view: "actm", build(c): ActRun {
  const { hero } = c, G = grp(c);
  hero.root.position.set(c.heroAt[0] - 0.45, c.heroAt[1], c.heroAt[2] + 0.5); hero.root.rotation.y = 0.6;
  const A = ACT_BRAND.accent ?? "#ffd500", D = ACT_BRAND.dark ?? "#d01012";
  const X = [0.45, 1.1], arrive = [0.8, 1.2], start = [0.0, 0.3], X0 = 1.9;   // Dec 12 (B26, airbnb280 "8,200 people" / "2M a night": the designers were hidden by noBystanders (they stood 2.5 m off the lens) and he waved a sketch at EMPTY desks): two designers in a compact row, walking in from 1.9 m (framing.ACT_PEOPLE keeps head zone x 0.1..2.1 in frame), actPartner = drawn   // Dec 4: they are already walking in at the first cut (the 100,000 employees line showed an empty chair)
  bx(G, 0.1, 2.3, 0.2, "#6a4a30", 1.75, 1.15, -0.4, 0.015); bx(G, 0.1, 2.3, 0.2, "#6a4a30", 2.45, 1.15, -0.4, 0.015); bx(G, 0.8, 0.1, 0.2, "#6a4a30", 2.1, 2.35, -0.4, 0.015);   // the door they come through
  const folks = X.map((x, i) => {
    bx(G, 0.62, 0.06, 0.6, i % 2 ? D : A, x, 0.78, -0.55, 0.02); bx(G, 0.06, 0.78, 0.55, "#2b2f3a", x - 0.27, 0.39, -0.55, 0.012); bx(G, 0.06, 0.78, 0.55, "#2b2f3a", x + 0.27, 0.39, -0.55, 0.012);   // desks
    bx(G, 0.4, 0.06, 0.4, "#2b2f3a", x, 0.5, 0.0, 0.012); bx(G, 0.4, 0.55, 0.06, "#2b2f3a", x, 0.82, 0.2, 0.012);                                                                  // chairs
    const f = makeExtra(partnerLook(c.seed + 40 + i, i % 2 ? A : D)); f.root.position.set(c.heroAt[0] + X0, c.heroAt[1], c.heroAt[2] + 0.1); f.root.userData.actPartner = true; c.root.add(f.root); return f;
  });
  const sketch = new THREE.Group(); G.add(sketch); bx(sketch, 0.5, 0.012, 0.38, "#ffffff", 0, 0, 0, 0.008); bx(sketch, 0.3, 0.014, 0.03, "#2a7de0", 0, 0.008, 0, 0); bx(sketch, 0.2, 0.014, 0.03, "#e5233b", 0, 0.008, 0.08, 0); sketch.visible = false;
  const star = sparks(G, new Vec(0.5, 1.5, 0.1), 8, c.seed + 41);
  const HAND = 2.9, HE: EL = [[0, "focus"], [HAND, "grin"]];
  return { tick(t) {
    const he = ex(t, HE); hero.set(t, "stand", he);
    folks.forEach((f, i) => {
      const k = seg(t, start[i], arrive[i]), sitting = t >= arrive[i] + 0.25, sit = seg(t, arrive[i], arrive[i] + 0.35);
      const x = mix(X0, X[i], k);
      f.root.position.set(c.heroAt[0] + x, c.heroAt[1] - (sitting ? 0.12 : 0) * sit, c.heroAt[2] + (sitting ? 0 : 0.1));
      f.root.rotation.y = sitting ? PI : -PI / 2;
      f.set(t + i * 0.3, sitting ? "sit" : "walk", t > arrive[i] + 0.6 ? "grin" : "smile");
    });
    const give = seg(t, HAND - 0.9, HAND), sk = new Vec(mix(-0.3, 0.5, give), mix(1.25, 0.95, give) + Math.sin(t * 8) * (0.2 - 0.08 * give), mix(0.55, 0.0, give));   // Dec 11 (B12, spotify231 staff_in: idle 0.16 m / 0.6 s on 3 cuts, the table had NO start with all three windows moving): he waves the sketch the whole time (a 0.2 m bob while the designers arrive, 0.12 m as it is handed over), never a held pose
    sketch.visible = t > 0.1 && t < HAND + 1.6; sketch.position.copy(sk);
    armW(hero, "r", lerpV(rest(hero, "r", -0.35, 0.3), world(c, sk), seg(t, 0.0, 0.5)), [1, -0.6, -0.1]);
    armW(hero, "l", rest(hero, "l", -0.3 + 0.12 * Math.sin(t * 6), 0.2 + 0.12 * Math.cos(t * 6)), [-1, -0.6, -0.1]);      // (his free hand waves the designers to their desks)
    const bob = Math.sin(t * 9); hero.root.position.y = c.heroAt[1] + Math.abs(bob) * 0.03; hero.root.position.x = c.heroAt[0] - 0.45 + bob * 0.08;
    star(t - HAND);
    return { pose: "stand", t, expr: he };
  } };
} };

/** cut_ribbon: a red ribbon across a door, the hero snips it with giant scissors, the halves flutter down, a small crowd cheers */
const cut_ribbon: ActDef = { pose: "stand", view: "actm", build(c): ActRun {
  const { hero } = c, G = grp(c);
  hero.root.position.set(c.heroAt[0] - 0.3, c.heroAt[1], c.heroAt[2] + 0.5); hero.root.rotation.y = 0.35;
  bx(G, 0.12, 2.3, 0.2, "#6a4a30", -0.2, 1.15, -0.9, 0.015); bx(G, 0.12, 2.3, 0.2, "#6a4a30", 2.0, 1.15, -0.9, 0.015); bx(G, 2.3, 0.12, 0.2, "#6a4a30", 0.9, 2.35, -0.9, 0.015);
  const rA = bx(G, 1.1, 0.12, 0.03, "#e5233b", 0.35, 1.2, -0.3, 0.01), rB = bx(G, 1.1, 0.12, 0.03, "#e5233b", 1.45, 1.2, -0.3, 0.01);
  for (const x of [-0.2, 2.0]) { bx(G, 0.08, 1.2, 0.08, "#c0c0c8", x + (x < 0 ? -0.1 : 0.1), 0.6, -0.3, 0.01); bx(G, 0.2, 0.2, 0.05, "#e5233b", x + (x < 0 ? 0.0 : 0.0), 1.2, -0.3, 0.01); }
  const fans = [[-1.3, 0.2, 0.6], [2.8, 0.2, -0.6], [3.4, 0.5, -0.9]].map(([x, z, ry], i) => { const f = makeExtra(partnerLook(c.seed + 10 + i, i === 1 ? (ACT_BRAND.dark ?? "#ffc21f") : (ACT_BRAND.accent ?? "#2a9df4"))); f.root.position.set(c.heroAt[0] + x, c.heroAt[1], c.heroAt[2] + z); f.root.rotation.y = ry; c.root.add(f.root); return f; });
  const scis = new THREE.Group(); G.add(scis);
  const bl1 = bx(scis, 0.04, 0.32, 0.01, "#d8dce6", 0, 0.1, 0, 0.006), bl2 = bx(scis, 0.04, 0.32, 0.01, "#d8dce6", 0, 0.1, 0, 0.006);
  const star = sparks(G, new Vec(0.9, 1.5, -0.1), 18, c.seed + 3), conf = sparks(G, new Vec(0.9, 2.1, -0.1), 14, c.seed + 5);
  const TC = 1.5, HE: EL = [[0, "focus"], [TC, "laugh"]];
  return { tick(t) {
    const he = ex(t, HE); hero.set(t, "stand", he);
    const walkK = seg(t, 0, 0.9), sx = mix(-0.5, 0.0, walkK) + 0.7 * seg(t, TC + 0.6, TC + 1.6);      // Dec 12 (B21): after the cut he STEPS THROUGH the opening (0.7 m), he does not stand at the ribbon
    hero.root.position.x = c.heroAt[0] + sx;
    const snip = t < 0.5 ? 0.5 + 0.5 * Math.sin(t * 16) * 0.6 : t < 0.9 ? 0.5 : 0.5 + 0.5 * Math.sin((t - 0.9) * 14) * (t < TC + 0.2 ? 1 : 0.6), tip = world(c, new Vec(0.55, 1.2, -0.05));
    scis.position.copy(tip).sub(new Vec(c.heroAt[0], c.heroAt[1], c.heroAt[2])); bl1.rotation.z = 0.15 + snip * 0.35; bl2.rotation.z = -0.15 - snip * 0.35;
    // Dec 11: the scissors hand works the whole time: it snips (about 0.05 m a stroke at the blades) until the cut and swings the scissors overhead in triumph after it, never rests on the ribbon
    //Dec 12 (B23, ikea230 shot 7 idle 0 m on both gate frames: the hands worked ABOVE his head, behind the year card of the wide shot, where the probe counts no hand): the fist and the scissors pump at shoulder height beside him
    const tipW = tip.clone(); if (t >= 0.9 && t < TC + 0.2) tipW.y += Math.sin((t - 0.9) * 14) * 0.05; else if (t >= TC + 0.2) { tipW.y += 0.15 + Math.sin((t - TC) * 9) * 0.25; tipW.x += Math.sin((t - TC) * 4.5) * 0.2; }
    armW(hero, "r", lerpV(rest(hero, "r", -0.35, 0.3), tipW, seg(t, 0.2, 0.8)), [1, -0.6, -0.1]);
    // Dec 10 (cloud 48588032593: idle after ~1.6 s, every later cut of the line): once the ribbon is cut his free fist PUMPS (about 0.2 m a stroke, 1.6 Hz) with the cheering crowd, he never stands
    armW(hero, "l", lerpV(rest(hero, "l", -0.3, 0.2), world(c, new Vec(-0.6, 1.5 + Math.sin((t - TC) * 10) * 0.25, 0.25)), seg(t, TC + 0.2, TC + 0.5)), [-1, -0.6, -0.1]);
    const cut = seg(t, TC, TC + 0.9);
    rA.position.set(0.35 - cut * 0.5, 1.2 - cut * 0.9, -0.3); rA.rotation.z = cut * 1.1 + 0.12 * Math.sin(t * 9 + 1) * cut;   // the halves flutter as they fall
    rB.position.set(1.45 + cut * 0.5, 1.2 - cut * 0.9, -0.3); rB.rotation.z = -cut * 1.1 - 0.12 * Math.sin(t * 9) * cut;
    fans.forEach((f, i) => { f.set(t + i * 0.3, "cheer", t > TC ? "laugh" : "smile"); });
    star(t - TC); conf(t - TC - 0.1);
    return { pose: "stand", t, expr: he };
  } };
} };

/** cash_cart: the hero wheels a cart heaped with cash and gold coins under a big "$" screen, bills fly up when it stops */
const cash_cart: ActDef = { pose: "walk", view: "actm", build(c): ActRun {
  const { hero } = c, G = grp(c);
  const cv = document.createElement("canvas"); cv.width = 256; cv.height = 256; const g2 = cv.getContext("2d")!;
  g2.fillStyle = "#06121c"; g2.fillRect(0, 0, 256, 256); g2.fillStyle = "#ffd84a"; ftext(g2, "$", 128, 120, 200, 220); g2.fillStyle = "#8fa3b5"; ftext(g2, "SALES", 128, 226, 200, 40, 700);
  const tex = new THREE.CanvasTexture(cv); tex.colorSpace = THREE.SRGBColorSpace;
  bx(G, 1.1, 1.1, 0.08, "#14141c", 0.2, 2.15, -1.3, 0.02);
  const face = new THREE.Mesh(new THREE.PlaneGeometry(1.0, 1.0), new THREE.MeshBasicMaterial({ map: tex, toneMapped: false })); face.position.set(0.2, 2.15, -1.25); G.add(face);
  const cart = new THREE.Group(); G.add(cart);
  bx(cart, 0.9, 0.35, 0.6, "#555a66", 0, 0.45, 0, 0.02); bx(cart, 0.04, 0.5, 0.04, "#555a66", -0.5, 0.9, 0, 0.01); bx(cart, 0.04, 0.04, 0.6, "#555a66", -0.5, 1.15, 0, 0.01);
  for (const [x, z] of [[-0.35, -0.25], [0.35, -0.25], [-0.35, 0.25], [0.35, 0.25]]) { const w = new THREE.Mesh(new THREE.CylinderGeometry(0.1, 0.1, 0.06, 12), toonMat("#222")); w.rotation.x = PI / 2; w.position.set(x, 0.12, z); cart.add(w); }
  for (let i = 0; i < 6; i++) bx(cart, 0.34, 0.1, 0.22, i % 2 ? "#4fbf6a" : "#3aa05a", -0.2 + (i % 3) * 0.22, 0.68 + Math.floor(i / 3) * 0.1, (i % 2) * 0.16 - 0.08, 0.008);
  for (let i = 0; i < 8; i++) { const m = new THREE.Mesh(new THREE.CylinderGeometry(0.07, 0.07, 0.02, 12), new THREE.MeshBasicMaterial({ color: "#f6c21f", toneMapped: false })); m.position.set(0.2 + (i % 4) * 0.1 - 0.05, 0.8 + (i >> 2) * 0.03, (i % 3) * 0.1 - 0.1); cart.add(m); }
  const CZ = -0.45;      // Dec 10 (cloud occlusion 12.5%: the cart beside him was nearer the lens than he was): the cart rolls 0.45 m BEHIND his line (never a mesh in front of him), he steers it from the lens side
  const bills = sparks(G, new Vec(0.3, 1.0, 0.1 + CZ), 16, c.seed + 2, "coin");
  const carried = bx(G, 0.2, 0.07, 0.12, "#4fbf6a", 0, 1, 0, 0.008); bx(carried, 0.04, 0.075, 0.125, "#f2f2e8", 0, 0, 0, 0.004);      // the bundle in his hand (a paper band round it)
  const bundles = [0, 1, 2, 3, 4, 5].map((i) => bx(G, 0.2, 0.07, 0.12, "#3aa05a", 0, 0.9, CZ, 0.008));      // the pile he stacks in the cart
  const heap = bx(G, 0.3, 0.12, 0.2, "#3aa05a", 0, 0.7, CZ + 0.3, 0.01);      // the loose cash he takes the bundles from
  [carried, ...bundles, heap].forEach((m) => { m.userData.work = true; });      // probe.ts workGap: his hands must reach the money (gate hero_presenting)
  const TS = 1.3, HE: EL = [[0, "focus"], [TS, "grin"], [TS + 0.5, "laugh"]];
  return { tick(t) {
    const he = ex(t, HE), k = seg(t, 0, TS), x = t < TS ? mix(-1.5, 0.15, k) : 0.15 + 0.12 * Math.sin((t - TS) * 2.5), pose = "walk";   // he keeps the cart rolling a little (never stands)
    hero.set(t, pose, he); hero.root.position.set(c.heroAt[0] + x - 0.75, c.heroAt[1], c.heroAt[2]); hero.root.rotation.y = 0.75 - 0.15 * k;      // (cloud back_only 84 deg: a camera on the far side saw his back: he steers three-quarter to the lens, never in profile)
    cart.position.set(x, 0, CZ); cart.rotation.y = 0;
    const hs = world(c, new Vec(x - 0.5, 1.15, 0.2 + CZ)), hs2 = world(c, new Vec(x - 0.5, 1.15, -0.2 + CZ));
    armW(hero, "l", hs2, [-1, -0.6, -0.2]);
    // Dec 12 (B26, airbnb280 "$3.5B IPO" / "$12.2B a year", pixar241: he stood beside the cart with both hands on its handle = presenting): once the cart is in he WORKS the money, his right hand takes a bundle from the loose heap beside the cart, lifts it and lays it on the pile in the cart (the pile grows by one bundle a stroke, 1.1 s a stroke)
    const per = 1.1, tw = Math.max(0, t - TS), cyc = Math.floor(tw / per), ph = (tw % per) / per, N = bundles.length;
    const pick = new Vec(x - 0.62, 0.78, 0.0 + CZ + 0.3), top = new Vec(x - 0.05 + 0.08 * (cyc % 3), 0.98 + 0.07 * (cyc % 3), CZ + 0.05), up = new Vec((pick.x + top.x) / 2, 1.3, CZ + 0.2);
    heap.position.set(x - 0.62, 0.7, CZ + 0.3);
    let hp: Vec; if (ph < 0.3) hp = pick.clone().lerp(up, seg(ph, 0.0, 0.3)).add(new Vec(0, 0, 0)); else if (ph < 0.7) hp = up.clone().lerp(top, seg(ph, 0.3, 0.7)); else hp = top.clone().lerp(new Vec(x - 0.3, 1.1, CZ + 0.3), seg(ph, 0.7, 1.0)).lerp(pick, 0.0);
    if (t < TS) hp = hs;    // (arriving: both hands on the handle)
    armW(hero, "r", t < TS ? hs : world(c, hp), [1, -0.6, -0.2]);
    carried.visible = t >= TS && ph < 0.7; carried.position.copy(hp).add(new Vec(0, 0.06, 0));
    bundles.forEach((b, i) => { const shown = t >= TS && (cyc + (ph >= 0.7 ? 1 : 0)) > i; b.visible = shown || t < TS; b.position.set(x - 0.05 + 0.08 * (i % 3), 0.82 + 0.07 * (i % 3) + 0.05 * Math.floor(i / 3), CZ + 0.05); });
    bills(t - TS);
    return { pose, t, expr: he };
  } };
} };

const RAW_BUILD: Record<string, ActDef> = { type_code, point_map, mocap_suit, watch_counter, carry_box, carry_in, hand_disc, high_five, push_button, cut_ribbon, cash_cart, sand_wood, mould_bricks, staff_in, eat_bite, hang_sign, place_model, show_product, play_game };
/** Dec 4 (idle gate, no faking): an act that ends in a hold repeats its real action (he hands the next one over, claps again, places the next model) instead of freezing */
const LOOP: Record<string, number> = { hand_disc: 1.7, high_five: 1.5, place_model: 4.0 };      // Dec 12 (B23, subway240 shots 3 / 4 / 5: product_small 5 on the cloud, still-frames showed the food back ON THE PLATE and his arm reaching for it): eat_bite is NOT looped any more. B22 made it a take that runs bite after bite for 12 s, but the 3.3 s loop here restarted it (t % 3.3) at the gate frames (act clock 3.6 s = 0.3 s: the food on the plate, he is grabbing it)
const loopAct = (d: ActDef, L: number): ActDef => ({ ...d, build(c: ActCtx): ActRun { const r = d.build(c); return { tick: (t: number) => r.tick(t >= L ? t % L : t) }; } });
export const BUILD: Record<string, ActDef> = Object.fromEntries(Object.entries(RAW_BUILD).map(([k, d]) => [k, LOOP[k] ? { ...d, build(c: ActCtx): ActRun { const r = d.build(c), L = LOOP[k]; return { tick: (t: number) => r.tick(t >= L ? t % L : t) }; } } : d]));
BUILD.open_door = { ...EVERYDAY.open_door, build(c: ActCtx): ActRun {   // Dec 4: never a man standing in the doorway: he walks up, pushes the door and WALKS THROUGH it into the lit room, then it loops
  c.arg = { ...((c.arg ?? {}) as object), noSpark: true, doorClose: (t: number) => seg(t >= 3.4 ? t % 3.4 : t, 2.6, 3.2) };   // he walks in, back to the camera, and the door swings shut behind him
  const inner = EVERYDAY.open_door.build(c), L = 3.4, { hero } = c;
  return { tick(t: number) {
    const tt = t >= L ? t % L : t, out = inner.tick(tt);
    if (tt < 0.55) return out;
    const k = Math.min(1, (tt - 0.55) / (2.95 - 0.55)), x0 = 0.55, z0 = 0.28, kx = Math.min(1, k / 0.4), kz = Math.max(0, (k - 0.4) / 0.6), turn = Math.min(1, Math.max(0, (k - 0.3) / 0.15));
    hero.root.position.set(c.heroAt[0] + x0 + (1.17 - x0) * kx, c.heroAt[1], c.heroAt[2] + z0 - (z0 + 1.2) * kz);   // along the wall to the door, then THROUGH it (away from the camera) into the lit hallway
    hero.root.rotation.y = 1.2 + (Math.PI - 1.2) * turn;
    hero.set(tt, "walk", "smile"); return { pose: "walk", t: tt, expr: "smile" };
  } };
} };   // Dec 4: the doorway shots are never a man standing in a door: he keeps walking up, pushing the door and stepping in (the act loops across cuts)

/** Dec 8 (Nintendo ending: his face was hidden behind the door leaf, only his back at the door): the ENDING door shot. He is already in the doorway, TURNED TO THE CAMERA, face visible, the door open BEHIND him, and waves goodbye with one arm (a real wave: the hand swings across ~40 cm every 0.5 s) */
BUILD.door_wave = { ...EVERYDAY.open_door, build(c: ActCtx): ActRun {
  c.arg = { ...((c.arg ?? {}) as object), noSpark: true };
  const inner = EVERYDAY.open_door.build(c), { hero } = c, T0 = 1.5;      // inner time 1.5 s: stepped into the doorway and turned to the lens, the leaf open behind him
  return { tick(t: number) {
    const out = inner.tick(T0 + (t % 3.0));
    // Dec 10 (eye check: the ending read as him STANDING in the doorway): a big two-arm wave, hands swinging ~0.7 m across above his head, a bounce on the doorstep
    const bx0 = hero.root.position.x - c.heroAt[0], bz0 = hero.root.position.z - c.heroAt[2] + 0.1;
    hero.root.position.y += 0.06 * Math.abs(Math.sin(t * 7));
    armW(hero, "r", world(c, new Vec(bx0 + 0.42 + 0.35 * Math.sin(t * 11), 2.05 + 0.1 * Math.sin(t * 6), bz0)), [1, -0.6, -0.1]);
    armW(hero, "l", world(c, new Vec(bx0 - 0.42 - 0.35 * Math.sin(t * 11 + 1.6), 2.0 + 0.1 * Math.sin(t * 6 + 1), bz0)), [-1, -0.6, -0.1]);
    return out;
  } };
} };
