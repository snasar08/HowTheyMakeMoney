// Afterhour acts, HANDS-ON format (Dec 3, style 4): close-ups where the hands are always busy doing the step, then a mid-shot of the result.
// hand_pour, hand_stack, hand_tap, hand_press, hand_hide, hand_open, hand_write (+ "_mid" twins: same action, wider camera, already at the result).
// The hero stands behind a table; the table, mat, wall, details, centerpiece, packaging and items come from the brand theme (ctx.arg, built by pipeline/hands.py
// hands_theme) and are laid out differently for every brand (seeded by its name). Objects the step names slide INTO the frame where the hands already are.
// Every act is a pure function of t (seconds into the shot). Generic shapes + plain text only: no logos, no brand marks.
import * as THREE from "three";
import { toonMat, glowMat, outline, canvasTex, seeded } from "../common";
import { makeThing } from "../things3d";
import { makeExtra } from "../char";
import type { Char, Expr, Look } from "../char";
import type { ActCtx, ActDef, ActRun } from "./types";

type V3 = [number, number, number];
const Vec = THREE.Vector3;
const PI = Math.PI;
const cl = (x: number, a = 0, b = 1) => Math.min(b, Math.max(a, x));
const sm = (x: number) => { x = cl(x); return x * x * (3 - 2 * x); };
const seg = (t: number, a: number, b: number) => sm((t - a) / (b - a));
const mix = (a: number, b: number, k: number) => a + (b - a) * k;
const rigOf = (c: Char) => c.root.children[0] as THREE.Group;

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
const armW = (c: Char, side: "l" | "r", p: THREE.Vector3) => {
  const rig = rigOf(c); c.root.updateMatrixWorld(true);
  ik(c, side, rig.worldToLocal(p.clone()), [side === "r" ? 1.2 : -1.2, -0.8, -0.3]);
};
const sideTo = (c: Char, p: THREE.Vector3): "l" | "r" => { c.root.updateMatrixWorld(true); return rigOf(c).worldToLocal(p.clone()).x >= 0 ? "r" : "l"; };
const other = (s: "l" | "r"): "l" | "r" => (s === "r" ? "l" : "r");
/** both hands: `b` is the target with the larger world x; each goes to the hero's hand on that side */
const twoHands = (c: Char, a: THREE.Vector3, b: THREE.Vector3) => { const sb = sideTo(c, b); armW(c, sb, b); armW(c, other(sb), a); };

const mesh = (g: THREE.BufferGeometry, m: THREE.Material, x = 0, y = 0, z = 0) => { const o = new THREE.Mesh(g, m); o.position.set(x, y, z); o.castShadow = true; o.receiveShadow = true; return o; };
const bx = (p: THREE.Object3D, w: number, h: number, d: number, col: string | THREE.Material, x: number, y: number, z: number, ink = 0.012) => {
  const m = mesh(new THREE.BoxGeometry(w, h, d), typeof col === "string" ? toonMat(col) : col, x, y, z); if (ink) outline(m, ink); p.add(m); return m;
};
const cy = (p: THREE.Object3D, r: number, h: number, col: string | THREE.Material, x: number, y: number, z: number, ink = 0.01, r2?: number) => {
  const m = mesh(new THREE.CylinderGeometry(r2 ?? r, r, h, 20), typeof col === "string" ? toonMat(col) : col, x, y, z); if (ink) outline(m, ink); p.add(m); return m;
};
const grp = (c: ActCtx) => { const g = new THREE.Group(); g.position.set(c.heroAt[0], c.heroAt[1], c.heroAt[2]); c.root.add(g); return g; };
const W = (c: ActCtx, x: number, y: number, z: number) => new Vec(c.heroAt[0] + x, c.heroAt[1] + y, c.heroAt[2] + z);
const lerpV = (a: THREE.Vector3, b: THREE.Vector3, k: number) => a.clone().lerp(b, k);

// ---------------------------------------------------------------- brand theme (pipeline/hands.py hands_theme): the brand's own workspace
export type HTheme = { obj?: string; table?: string; top?: string; mat?: string; accent?: string; accent2?: string; deco?: string[]; liquid?: string; item?: string; style?: string; text?: string; num?: string; tcol?: string;
  name?: string; seed?: number; centerpiece?: string; details?: string[]; props?: string[]; walls?: string[]; kit?: string; view?: string; var?: number };
const TH = (c: ActCtx): Required<HTheme> => {
  const a = (c.arg ?? {}) as HTheme;
  return { obj: a.obj ?? "", table: a.table ?? "#8a6a4a", top: a.top ?? "#c79a62", mat: a.mat ?? "#2b6cb0", accent: a.accent ?? "#f2b630", accent2: a.accent2 ?? "#35e08a",
    deco: a.deco ?? ["mug", "plant"], liquid: a.liquid ?? "#6b3f1d", item: a.item ?? "coin", style: a.style ?? "wood", text: a.text ?? "", num: a.num ?? "", tcol: a.tcol ?? "#ffffff",
    name: a.name ?? "", seed: a.seed ?? 1, centerpiece: a.centerpiece ?? "", details: a.details ?? [], props: a.props ?? [], walls: a.walls ?? [], kit: a.kit ?? "desk", view: a.view ?? "", var: a.var ?? 0 };
};
const TY = 0.86;   // table top height
const label = (txt: string, w: number, h: number, bg: string, fg: string, px = 96) => new THREE.Mesh(new THREE.PlaneGeometry(w, h), new THREE.MeshBasicMaterial({ toneMapped: false, map: canvasTex(512, Math.round(512 * h / w), (g) => {
  g.fillStyle = bg; g.fillRect(0, 0, 512, 512); g.fillStyle = fg; g.font = `900 ${px}px Arial Black, Arial, sans-serif`; g.textAlign = "center"; g.textBaseline = "middle"; g.fillText(txt, 256, Math.round(512 * h / w) / 2, 480); }) }));
/** a pattern in the brand's colours (stripes / checks / dots / diagonals), picked by the brand name's seed */
const pattern = (kind: number, c1: string, c2: string, w = 256, h = 256, n = 8) => canvasTex(w, h, (g) => {
  g.fillStyle = c1; g.fillRect(0, 0, w, h); g.fillStyle = c2; const u = w / n;
  if (kind === 0) for (let i = 0; i < n; i += 2) g.fillRect(i * u, 0, u, h);
  else if (kind === 1) { for (let i = 0; i < n; i++) for (let j = 0; j < n; j++) if ((i + j) % 2) g.fillRect(i * u, j * u, u, u); }
  else if (kind === 2) { for (let i = 0; i < n; i++) for (let j = 0; j < n; j++) { g.beginPath(); g.arc((i + 0.5) * u, (j + 0.5) * u, u * 0.18, 0, PI * 2); g.fill(); } }
  else { g.lineWidth = u * 0.5; g.strokeStyle = c2; for (let i = -n; i < n * 2; i += 2) { g.beginPath(); g.moveTo(i * u, 0); g.lineTo(i * u + w, h); g.stroke(); } } });
const pmat = (kind: number, c1: string, c2: string, rep = 1) => { const t = pattern(kind, c1, c2); t.wrapS = t.wrapT = THREE.RepeatWrapping; t.repeat.set(rep, rep); return new THREE.MeshBasicMaterial({ map: t, toneMapped: false }); };
const mixc = (a: string, b: string, k: number) => "#" + new THREE.Color(a).lerp(new THREE.Color(b), k).getHexString();
const thingH = (name: string, h: number, color?: string, text?: string) => { const th = makeThing(name, { color, text }), g = new THREE.Group(); th.root.scale.setScalar(h / th.size); g.add(th.root); return g; };
/** the brand BADGE: its colours + a generic symbol (never a real logo) + the name as plain small text; shown on the terminal, card, pouch, packaging, apron */
const badge = (th: Required<HTheme>, w: number, text = true) => new THREE.Mesh(new THREE.PlaneGeometry(w, w * (text ? 1.0 : 0.8)), new THREE.MeshBasicMaterial({ toneMapped: false, transparent: true, map: canvasTex(256, text ? 256 : 205, (g) => {
  g.fillStyle = th.mat; g.beginPath(); g.arc(128, text ? 108 : 102, 96, 0, PI * 2); g.fill(); g.strokeStyle = th.accent; g.lineWidth = 12; g.beginPath(); g.arc(128, text ? 108 : 102, 84, 0, PI * 2); g.stroke();
  g.fillStyle = th.accent; const cx = 128, cy0 = text ? 108 : 102, k = th.seed % 5;
  if (k === 0) { g.beginPath(); for (let i = 0; i < 10; i++) { const r = i % 2 ? 22 : 52, a = -PI / 2 + i * PI / 5; g.lineTo(cx + Math.cos(a) * r, cy0 + Math.sin(a) * r); } g.fill(); }          // star
  else if (k === 1) { g.beginPath(); g.moveTo(cx + 8, cy0 - 56); g.lineTo(cx - 34, cy0 + 8); g.lineTo(cx - 2, cy0 + 8); g.lineTo(cx - 10, cy0 + 56); g.lineTo(cx + 36, cy0 - 12); g.lineTo(cx + 4, cy0 - 12); g.fill(); }   // bolt
  else if (k === 2) { g.beginPath(); g.moveTo(cx, cy0 - 56); g.lineTo(cx + 46, cy0); g.lineTo(cx, cy0 + 56); g.lineTo(cx - 46, cy0); g.fill(); }   // diamond
  else if (k === 3) { g.beginPath(); g.arc(cx, cy0, 46, 0, PI * 2); g.fill(); g.fillStyle = th.mat; g.beginPath(); g.arc(cx + 16, cy0 - 8, 36, 0, PI * 2); g.fill(); }  // crescent
  else { g.fillRect(cx - 48, cy0 - 12, 96, 24); g.fillRect(cx - 12, cy0 - 48, 24, 96); }                                                           // plus
  if (text) { g.fillStyle = "#10131c"; g.font = "900 34px Arial Black, Arial, sans-serif"; g.textAlign = "center"; g.fillText(th.name.toUpperCase().slice(0, 10), 128, 246, 240); } }) }));
/** a packaged box with the brand's name as plain text on the front */
function pack(p: THREE.Object3D, th: Required<HTheme>, x: number, y: number, z: number, w: number, h: number, d: number, i: number) {
  const col = i % 2 ? th.mat : th.accent, g = new THREE.Group(); g.position.set(x, y, z); p.add(g);
  bx(g, w, h, d, col, 0, h / 2, 0, 0.012); const l = badge(th, Math.min(w, h) * 0.7, false); l.position.set(0, h * 0.55, d / 2 + 0.003); g.add(l);
}

/** the table, the mat, the brand's wall behind, details and a centerpiece: laid out differently for every brand (seeded by its name) */
function stage(c: ActCtx, th: Required<HTheme>) {
  const G = grp(c), rnd = seeded(th.seed * 7 + 3), v = th.seed % 4, st = th.style;
  const tw = 1.9 + (th.seed % 5) * 0.12;
  // --- the table: four shapes
  if (v === 1) { cy(G, 0.85, 0.08, th.top, 0, TY - 0.04, 0.6, 0.02); cy(G, 0.14, 0.82, th.table, 0, 0.41, 0.6, 0.012); cy(G, 0.5, 0.05, th.table, 0, 0.03, 0.6, 0); }
  else {
    bx(G, tw, 0.08, 1.0, th.top, 0, TY - 0.04, 0.62, 0.02);
    if (v === 2) bx(G, 0.7, 0.08, 0.9, th.top, -tw / 2 + 0.35, TY - 0.04, -0.2, 0.02);                  // L-shaped desk: a wing at the back
    if (st === "counter" || st === "bench" || v === 3) bx(G, tw - 0.1, 0.82, 0.9, v === 3 ? th.mat : th.table, 0, 0.41, 0.66, 0.02);   // solid front in the brand colour (v 3) / a shop counter
    else for (const sx of [-1, 1]) for (const sz of [0.2, 1.0]) bx(G, 0.07, 0.82, 0.07, th.table, sx * (tw / 2 - 0.1), 0.41, sz, 0.012);
  }
  if (st === "stone") bx(G, tw, 0.06, 1.0, th.table, 0, TY - 0.11, 0.62, 0.012);
  const nKeep = G.children.length + 2;   // the table + mat stay whatever the camera does (cull below)
  // --- the mat: a patterned top in the brand colours (checks / stripes / dots / diagonals)
  const mm = mesh(v === 1 ? new THREE.CircleGeometry(0.55, 28) : new THREE.PlaneGeometry(1.0, 0.62), pmat((th.seed >> 2) % 4, th.mat, mixc(th.mat, "#ffffff", 0.2), 1), 0, TY + 0.006, 0.6); mm.rotation.x = -PI / 2; mm.castShadow = false; G.add(mm);
  if (v !== 1) bx(G, 1.25, 0.014, 0.05, th.accent, 0, TY + 0.009, 0.28, 0);
  // --- the brand's wall behind the hero: its colour, a pattern, the name in plain text, the hq details
  const W0 = 5.2, wy = 1.7, wz = -1.4;
  const wall = mesh(new THREE.PlaneGeometry(W0, 3.6), pmat((th.seed >> 4) % 4, mixc(th.mat, "#ffffff", 0.25), mixc(th.mat, "#ffffff", 0.4), 3), 0, wy, wz); wall.castShadow = false; G.add(wall);
  bx(G, W0, 0.5, 0.08, th.table, 0, 0.25, wz + 0.05, 0.01);                                                         // skirting
  const sgn = (rnd() < 0.5 ? -1 : 1) * (th.var % 2 ? -1 : 1);   // the second time a camera comes back the room is mirrored
  const sign = label((th.walls[0] || th.name || th.text).toUpperCase().slice(0, 22), 1.3, 0.38, th.accent, "#10131c", 100); sign.position.set(sgn * 0.7, 2.3, wz + 0.04); G.add(sign);
  const wb = badge(th, 0.5, false); wb.position.set(sgn * 0.7 - sgn * 0.95, 2.3, wz + 0.05); G.add(wb);
  if (th.walls[1]) { const s2 = label(th.walls[1].toUpperCase().slice(0, 24), 1.2, 0.2, th.mat, th.tcol, 70); s2.position.set(sgn * 0.7, 2.02, wz + 0.04); G.add(s2); }
  const det = th.details.length ? th.details : ["shelves", "screens"];
  det.slice(0, 3).forEach((d, i) => {
    const x0 = -sgn * (1.0 + i * 0.1);
    if (d === "shelves") for (let r = 0; r < 2; r++) { bx(G, 1.6, 0.04, 0.3, th.table, x0 - 0.4, 1.2 + r * 0.55, wz + 0.2, 0.01); for (let k = 0; k < 4; k++) pack(G, th, x0 - 1.0 + k * 0.4, 1.22 + r * 0.55, wz + 0.2, 0.28, 0.22 + (k % 2) * 0.06, 0.2, k + r); }
    else if (d === "screens") for (let k = 0; k < 2; k++) { const m = label(["BAR", "OK"][k], 0.62, 0.38, "#0e1018", k ? th.accent2 : th.accent, 120); m.position.set(x0 - 0.35 + k * 0.7, 1.7 + k * 0.1, wz + 0.06); G.add(m); bx(G, 0.66, 0.42, 0.03, th.table, x0 - 0.35 + k * 0.7, 1.7 + k * 0.1, wz + 0.04, 0.008); }
    else if (d === "posters") for (let k = 0; k < 3; k++) { bx(G, 0.5, 0.7, 0.03, "#f4f1ea", x0 - 0.4 + k * 0.6, 1.5, wz + 0.04, 0.008); bx(G, 0.4, 0.35, 0.035, [th.mat, th.accent, th.accent2][(k + th.seed) % 3], x0 - 0.4 + k * 0.6, 1.62, wz + 0.05, 0); }
    else if (d === "neon") { const n = new THREE.Mesh(new THREE.PlaneGeometry(1.4, 0.22), new THREE.MeshBasicMaterial({ color: new THREE.Color(th.accent2).multiplyScalar(1.6), toneMapped: false })); n.position.set(x0 - 0.3, 1.25, wz + 0.05); G.add(n); }
    else if (d === "window") { bx(G, 1.1, 1.0, 0.04, "#bfe6ff", x0 - 0.3, 1.5, wz + 0.04, 0.012); bx(G, 0.04, 1.0, 0.05, th.table, x0 - 0.3, 1.5, wz + 0.05, 0); bx(G, 1.1, 0.04, 0.05, th.table, x0 - 0.3, 1.5, wz + 0.05, 0); }
    else if (d === "banner") { bx(G, 0.5, 1.4, 0.03, th.accent, x0 - 0.2, 1.6, wz + 0.04, 0.01); const t = label(th.name.toUpperCase().slice(0, 8), 0.42, 0.3, th.accent, "#10131c", 80); t.position.set(x0 - 0.2, 1.8, wz + 0.06); G.add(t); }
  });
  // --- the place that fits the step: checkout counter + shelf + queue (tap), coffee bar (pour), desk with a monitor and lamp (press / write), parcel counter (open / stack / hide)
  const extras: Char[] = [];
  if (th.kit === "checkout") {
    bx(G, 0.5, 0.05, 0.3, th.accent, -sgn * 0.8, TY + 0.025, 0.22, 0.01); bx(G, 0.16, 0.2, 0.12, th.mat, -sgn * 0.8, TY + 0.15, 0.2, 0.01);          // scanner + card reader stand
    for (let r = 0; r < 3; r++) bx(G, 1.9, 0.04, 0.3, th.table, sgn * 0.2, 0.95 + r * 0.55, wz + 0.2, 0.01);                                        // a shelf wall of goods
    for (let r = 0; r < 3; r++) for (let k = 0; k < 6; k++) pack(G, th, sgn * 0.2 - 0.8 + k * 0.32, 0.97 + r * 0.55, wz + 0.2, 0.24, 0.2 + ((k + r) % 2) * 0.08, 0.18, k + r);
    const mk = (i: number) => { const e = makeExtra({ body: [th.accent2, th.mat, th.accent][i % 3], legs: "#2a2f45", skin: ["#8d5524", "#e0ac69", "#c68642"][(th.seed + i) % 3], hat: "hair", hair: ["#1a1410", "#5a3a1a"][i % 2] } as Look);
      e.root.position.set(c.heroAt[0] + (-sgn) * (1.0 + i * 0.5), c.heroAt[1], c.heroAt[2] - 0.5 - i * 0.15); e.root.rotation.y = (-sgn) * -0.3; c.root.add(e.root); extras.push(e); };
    if (th.view.startsWith("actmid")) { mk(0); mk(1); mk(2); }                                                                                                                                // the queue
  } else if (th.kit === "bar") {
    bx(G, 0.5, 0.42, 0.32, th.mat, -sgn * 0.78, TY + 0.21, 0.2, 0.012); bx(G, 0.4, 0.1, 0.34, th.accent, -sgn * 0.78, TY + 0.47, 0.2, 0.012); cy(G, 0.025, 0.1, "#2b2b33", -sgn * 0.78, TY + 0.3, 0.38, 0.006);
    for (let i = 0; i < 4; i++) cy(G, 0.045, 0.11, i % 2 ? "#f4f1ea" : th.accent, sgn * (0.6 + i * 0.12), TY + 0.055, 0.2, 0.008, 0.035);                                 // a rack of cups
  } else if (th.kit === "desk") {
    const m = label(["OK", "BAR"][th.seed % 2], 0.5, 0.32, "#0e1018", th.accent2, 110); m.position.set(-sgn * 0.8, TY + 0.36, 0.21); G.add(m); bx(G, 0.54, 0.36, 0.03, th.table, -sgn * 0.8, TY + 0.36, 0.2, 0.008); bx(G, 0.06, 0.2, 0.06, th.table, -sgn * 0.8, TY + 0.1, 0.2, 0);
    bx(G, 0.26, 0.04, 0.34, "#f7f4ea", sgn * 0.82, TY + 0.02, 0.3, 0.006); bx(G, 0.24, 0.03, 0.32, th.accent, sgn * 0.82, TY + 0.055, 0.31, 0.006);                          // paper tray
  } else {
    bx(G, 0.34, 0.22, 0.26, th.mat, -sgn * 0.8, TY + 0.11, 0.22, 0.012); bx(G, 0.34, 0.035, 0.27, th.accent, -sgn * 0.8, TY + 0.23, 0.22, 0.01);                              // parcels
    pack(G, th, sgn * 0.82, TY, 0.24, 0.26, 0.2, 0.18, 1);
  }
  G.userData.extras = extras; G.userData.keep = nKeep;
  // --- the brand's centerpiece (a thing from our library) and its packaging, side seeded by the name
  if (th.centerpiece) { const cp = thingH(th.centerpiece, 0.42, th.accent); cp.position.set(-sgn * 0.78, TY, 0.3); G.add(cp); }
  for (let i = 0; i < 2; i++) pack(G, th, sgn * (0.8 + i * 0.28), TY, 0.22 + i * 0.05, 0.22, 0.14 + i * 0.05, 0.16, i);
  if (th.num) { const n = label(th.num, 0.34, 0.17, th.accent2, "#10131c", 150); n.position.set(0.3, TY + 0.2, 0.3); n.rotation.x = -0.25; G.add(n); G.userData.num = n; }
  th.props.slice(0, 2).forEach((p, i) => { try { const o = thingH(p, 0.28, th.mat); o.position.set(-sgn * (0.95 + i * 0.3) * (v === 1 ? 0.7 : 1), TY, 0.12 + i * 0.1); G.add(o); } catch { /* unknown thing: skip */ } });
  th.deco.slice(0, 2).forEach((d, i) => deco(G, d, sgn * (1.2 - i * 0.55) * (v === 1 ? 0.6 : 1), TY, 0.42 + i * 0.1, th));
  return G;
}
function deco(G: THREE.Object3D, kind: string, x: number, y: number, z: number, th: Required<HTheme>) {
  const g = new THREE.Group(); g.position.set(x, y, z); G.add(g);
  if (kind === "mug") { cy(g, 0.07, 0.13, th.accent, 0, 0.065, 0); bx(g, 0.03, 0.08, 0.03, th.accent, 0.08, 0.07, 0); }
  else if (kind === "plant") { cy(g, 0.08, 0.12, "#b85c38", 0, 0.06, 0, 0.01, 0.06); const m = mesh(new THREE.IcosahedronGeometry(0.13, 0), toonMat("#3fae5a"), 0, 0.22, 0); outline(m, 0.01); g.add(m); }
  else if (kind === "jar") { cy(g, 0.1, 0.2, "#d8ecf0", 0, 0.1, 0); for (let i = 0; i < 4; i++) cy(g, 0.07, 0.02, "#f6c21f", 0, 0.03 + i * 0.03, 0, 0); }
  else if (kind === "books") { bx(g, 0.28, 0.05, 0.2, th.accent, 0, 0.025, 0); bx(g, 0.26, 0.05, 0.19, th.accent2, 0.01, 0.075, 0); bx(g, 0.24, 0.04, 0.18, "#f4f1ea", -0.01, 0.12, 0); }
  else if (kind === "bucket") { cy(g, 0.1, 0.2, th.accent, 0, 0.1, 0, 0.01, 0.075); for (let i = 0; i < 6; i++) { const m = mesh(new THREE.IcosahedronGeometry(0.04, 0), toonMat("#fff3b0"), Math.cos(i) * 0.05, 0.22 + (i % 2) * 0.02, Math.sin(i) * 0.05); g.add(m); } }
  else if (kind === "lamp") { cy(g, 0.07, 0.02, "#2b2b33", 0, 0.01, 0); cy(g, 0.01, 0.3, "#2b2b33", 0, 0.17, 0, 0); const sh = mesh(new THREE.ConeGeometry(0.1, 0.12, 16), toonMat(th.accent), 0.02, 0.36, 0); outline(sh, 0.01); g.add(sh); }
  else if (kind === "headphones") { const m = mesh(new THREE.TorusGeometry(0.09, 0.015, 8, 20, PI), toonMat("#2b2b33"), 0, 0.09, 0); g.add(m); cy(g, 0.04, 0.03, th.accent, -0.09, 0.07, 0); cy(g, 0.04, 0.03, th.accent, 0.09, 0.07, 0); }
  else if (kind === "ticket") { bx(g, 0.2, 0.01, 0.1, th.accent, 0, 0.005, 0, 0); bx(g, 0.2, 0.011, 0.015, "#ffffff", 0, 0.006, 0.02, 0); }
  else if (kind === "phone") { bx(g, 0.1, 0.012, 0.18, "#22252e", 0, 0.006, 0); bx(g, 0.085, 0.013, 0.15, th.accent2, 0, 0.007, 0, 0); }
  else if (kind === "cup") { cy(g, 0.06, 0.13, "#f4f1ea", 0, 0.065, 0, 0.01, 0.045); cy(g, 0.062, 0.04, th.accent, 0, 0.07, 0, 0); }
}

const HE: [number, Expr][] = [[0, "neutral"], [0.9, "smile"], [1.8, "grin"]];
const expr = (t: number): Expr => { let e = HE[0][1]; for (const [a, x] of HE) if (t >= a) e = x; return e; };
const MID_T = 2.0;   // the _mid twin starts here: the action is done and the result holds

/** the item on the table: coin / cash / card / box / book, in brand colours */
function item(th: Required<HTheme>, i = 0): THREE.Object3D {
  const g = new THREE.Group(), k = th.item;
  if (k === "coin") { cy(g, 0.07, 0.022, "#f6c21f", 0, 0, 0, 0.006); }
  else if (k === "cash") { bx(g, 0.22, 0.02, 0.1, "#58b36b", 0, 0, 0, 0.006); bx(g, 0.05, 0.022, 0.102, "#e9f5e3", 0, 0, 0, 0); }
  else if (k === "card") { bx(g, 0.2, 0.012, 0.125, i % 2 ? th.accent : th.accent2, 0, 0, 0, 0.005); bx(g, 0.2, 0.013, 0.025, "#22252e", 0, 0, -0.03, 0); }
  else if (k === "book") { bx(g, 0.22, 0.04, 0.16, i % 2 ? th.accent : th.accent2, 0, 0, 0, 0.006); bx(g, 0.2, 0.03, 0.14, "#f4f1ea", 0.01, 0, 0, 0); }
  else { bx(g, 0.15, 0.1, 0.15, [th.accent, th.accent2, "#e76f51", "#4ea8de"][i % 4], 0, 0, 0, 0.008); }
  return g;
}
const itemH = (th: Required<HTheme>) => ({ coin: 0.024, cash: 0.022, card: 0.014, book: 0.042 } as Record<string, number>)[th.item] ?? 0.1;

const sparks = (parent: THREE.Object3D, o: THREE.Vector3, n: number, seed: number, col = "#fff3a6") => {
  const rnd = seeded(seed * 53 + 5), geo = new THREE.OctahedronGeometry(0.035), mat = new THREE.MeshBasicMaterial({ color: col, toneMapped: false });
  const items = Array.from({ length: n }, () => { const m = new THREE.Mesh(geo, mat); m.visible = false; parent.add(m); const a = rnd() * PI * 2;
    return { m, v: new Vec(Math.cos(a) * 0.5, 0.8 + rnd() * 0.5, Math.sin(a) * 0.3), d: rnd() * 0.1 }; });
  return (a: number) => { for (const it of items) { const q = a - it.d; if (q < 0 || q > 0.8) { it.m.visible = false; continue; }
    it.m.visible = true; it.m.position.set(o.x + it.v.x * q, o.y + it.v.y * q - 2.4 * q * q, o.z + it.v.z * q); it.m.rotation.set(q * 6, q * 8, 0); it.m.scale.setScalar(1 - 0.8 * (q / 0.8) ** 2); } };
};

type Body = (c: ActCtx, th: Required<HTheme>, G: THREE.Group, hero: Char) => (t: number) => void;

// ================================================================= the seven hand acts (bodies: build once, tick(t) moves props + hands)
/** pour: the right hand tips a bottle over a glass the left hand holds still; the liquid rises */
const pour: Body = (c, th, G, hero) => {
  const glass = new THREE.Group(); glass.position.set(0, TY, 0.6); G.add(glass);
  const gm = mesh(new THREE.CylinderGeometry(0.1, 0.08, 0.24, 20, 1, true), new THREE.MeshToonMaterial({ color: "#d8f0f8", transparent: true, opacity: 0.35, side: THREE.DoubleSide }), 0, 0.12, 0); glass.add(gm);
  cy(glass, 0.08, 0.012, "#cfe7ee", 0, 0.006, 0, 0);
  const liq = cy(glass, 0.088, 1, th.liquid, 0, 0.0, 0, 0); liq.scale.y = 0.001;
  const bot = new THREE.Group(); G.add(bot);
  cy(bot, 0.075, 0.24, th.accent, 0, 0.12, 0, 0.01); cy(bot, 0.03, 0.12, th.accent, 0, 0.3, 0, 0.01, 0.075); cy(bot, 0.034, 0.03, "#f4f1ea", 0, 0.375, 0, 0);
  const stream = cy(G, 0.014, 1, th.liquid, 0, 0, 0, 0); stream.visible = false;
  const mouth0 = new Vec(0.0, TY + 0.46, 0.6);
  return (t) => {
    const tip = seg(t, 0.15, 1.1), back = seg(t, 1.9, 2.4), th2 = tip * 2.0 * (1 - back * 0.85), fill = seg(t, 0.9, 2.0);
    const r = new THREE.Matrix4().makeRotationZ(th2), local = new Vec(0, 0.4, 0).applyMatrix4(r);       // the neck tip
    const rise = 0.05 * Math.sin(t * 16) * tip * (1 - fill);
    const mouth = mouth0.clone().add(new Vec(0, 0.05 * (1 - tip) + rise, 0));
    bot.position.set(mouth.x - local.x + 0.1 * (1 - tip) * 3.0, mouth.y - local.y, mouth.z); bot.rotation.z = th2;
    const lh = 0.2 * fill; liq.scale.y = Math.max(0.001, lh); liq.position.y = 0.012 + lh / 2;
    const on = tip > 0.65 && back < 0.2; stream.visible = on;
    if (on) { const top = mouth.y - TY, hh = Math.max(0.01, top - (0.012 + lh)); stream.scale.y = hh; stream.position.set(mouth.x - c.heroAt[0], TY + 0.012 + lh + hh / 2, 0.6); }
    // right hand grips the bottle body, left hand holds the glass
    const gb = new Vec(bot.position.x, bot.position.y, bot.position.z).add(new Vec(0, 0.14, 0.09).applyMatrix4(r));
    twoHands(hero, W(c, glass.position.x - 0.11, TY + 0.1, 0.62), W(c, gb.x + 0.02, gb.y, gb.z + 0.03));
  };
};

/** stack: one hand moves items from a pile, the other steadies the growing stack */
const stack: Body = (c, th, G, hero) => {
  const N = 7, h = itemH(th), pile = new Vec(0.34, TY + 0.02, 0.6), at = new Vec(-0.12, TY + 0.012, 0.58);
  const pcs: THREE.Object3D[] = [], starts: number[] = [];
  for (let i = 0; i < N; i++) { const it = item(th, i); G.add(it); pcs.push(it); starts.push(0.2 + i * 0.27); }
  for (let i = 0; i < 4; i++) { const it = item(th, i + 3); it.position.set(pile.x + (i % 2) * 0.01, TY + 0.02 + h * i, pile.z); G.add(it); }
  const spk = sparks(G, new Vec(-0.12, TY + 0.2, 0.58), 9, c.seed);
  return (t) => {
    let hand = new Vec(0.34, TY + 0.2, 0.7);
    pcs.forEach((p, i) => { const u = (t - starts[i]) / 0.27, y = at.y + h * i + h / 2 + (i % 2 ? 0.004 : 0);
      if (u <= 0) { p.position.set(pile.x, TY + 0.02 + h * 3 + 0.02, pile.z); p.visible = false; return; }
      p.visible = true; const k = sm(u), arc = Math.sin(cl(u) * PI) * 0.16;
      p.position.set(mix(pile.x, at.x + (i % 3 - 1) * 0.004, k), mix(TY + 0.07, y, k) + arc, mix(pile.z, at.z, k)); p.rotation.y = (1 - k) * 0.7 + (i % 3 - 1) * 0.04;
      if (u > 0 && u < 1.6) hand = new Vec(p.position.x, p.position.y + 0.08, p.position.z + 0.06); });
    const done = t > starts[N - 1] + 0.3; if (done) hand = new Vec(0.3, TY + 0.2, 0.75);
    const topY = at.y + h * Math.min(N, Math.max(0, Math.floor((t - 0.2) / 0.27) + 1));
    if (!done) hand.y = Math.max(hand.y, topY + 0.1);
    twoHands(hero, W(c, at.x - 0.17, TY + 0.1 + Math.min(0.2, topY - at.y) * 0.5, 0.6), W(c, hand.x, hand.y, hand.z));
    spk(t - starts[N - 1] - 0.3);
  };
};

/** tap: the card comes in from the side and taps a payment terminal twice; the screen turns to a green tick */
const tap: Body = (c, th, G, hero) => {
  const T = new Vec(-0.05, TY, 0.6), term = new THREE.Group(); term.position.copy(T); G.add(term);
  bx(term, 0.34, 0.07, 0.24, "#2b2d38", 0, 0.035, 0, 0.012); bx(term, 0.24, 0.015, 0.1, "#0e1018", 0, 0.078, -0.04, 0);
  const scr = bx(term, 0.22, 0.012, 0.085, "#0e1018", 0, 0.085, -0.04, 0); const okM = new THREE.MeshBasicMaterial({ color: "#2fe07a", toneMapped: false }); const idleM = scr.material as THREE.Material;
  for (let i = 0; i < 9; i++) bx(term, 0.04, 0.012, 0.03, "#8f93a3", -0.07 + (i % 3) * 0.07, 0.076, 0.03 + Math.floor(i / 3) * 0.035, 0);
  const tick = new THREE.Group(); tick.position.set(0, 0.094, -0.04); term.add(tick); tick.visible = false;      // a white check mark on the green screen
  const k1 = bx(tick, 0.035, 0.006, 0.014, "#ffffff", -0.03, 0, 0.008, 0), k2 = bx(tick, 0.07, 0.006, 0.014, "#ffffff", 0.018, 0, -0.004, 0); k1.rotation.y = -0.9; k2.rotation.y = 0.75;
  term.scale.setScalar(1.25);
  const lt = badge(th, 0.06, false); lt.position.set(0.1, 0.04, 0.122); term.add(lt); const lt2 = label(th.name.toUpperCase().slice(0, 10), 0.14, 0.03, "#2b2d38", th.accent, 54); lt2.position.set(-0.03, 0.04, 0.122); term.add(lt2);   // the brand name, small, on the terminal front
  const card = new THREE.Group(); G.add(card); card.scale.setScalar(1.5);
  if (/phone/i.test(th.obj)) { bx(card, 0.1, 0.014, 0.19, "#22252e", 0, 0, 0, 0.005); bx(card, 0.085, 0.015, 0.16, th.accent2, 0, 0.001, 0, 0); }          // pay by phone
  else { bx(card, 0.2, 0.012, 0.125, th.accent, 0, 0, 0, 0.005); bx(card, 0.2, 0.013, 0.025, "#22252e", 0, 0, -0.03, 0); cy(card, 0.02, 0.014, "#f6c21f", -0.06, 0, 0.03, 0); const cl2 = badge(th, 0.06, false); cl2.rotation.x = -PI / 2; cl2.position.set(0.05, 0.0075, 0.0); card.add(cl2); }
  const spk = sparks(G, new Vec(T.x, TY + 0.2, T.z), 8, c.seed, th.accent2);
  return (t) => {
    const come = seg(t, 0, 0.55), p = (k: number) => Math.max(0, Math.sin(cl((t - k) / 0.28) * PI));
    const dip = Math.max(p(0.6), p(1.05)), ok = t > 1.12;
    const pos = lerpV(new Vec(T.x + 0.4, TY + 0.3, T.z + 0.15), new Vec(T.x, TY + 0.2, T.z + 0.02), come); pos.y -= dip * 0.12; pos.x += seg(t, 1.6, 2.2) * 0.3; pos.y += seg(t, 1.6, 2.2) * 0.12;
    card.position.copy(pos); card.rotation.y = (1 - come) * 0.5; card.rotation.z = seg(t, 1.6, 2.2) * 0.2;
    (scr as THREE.Mesh).material = ok ? okM : idleM; tick.visible = ok;
    twoHands(hero, W(c, T.x - 0.24, TY + 0.1, T.z + 0.1), W(c, pos.x + 0.1, pos.y + 0.09, pos.z + 0.08));
    spk(t - 1.12);
  };
};

/** press: a finger taps three keys on a keypad in turn, then the big green key; the display lights up */
const press: Body = (c, th, G, hero) => {
  const K = new Vec(0, TY, 0.62), pad = new THREE.Group(); pad.position.copy(K); G.add(pad);
  bx(pad, 0.44, 0.07, 0.42, "#2b2d38", 0, 0.035, 0, 0.012);
  const disp = bx(pad, 0.36, 0.012, 0.08, "#0e1018", 0, 0.076, -0.15, 0);
  const keys: THREE.Mesh[] = [], pos: V3[] = [];
  for (let i = 0; i < 9; i++) { const x = -0.11 + (i % 3) * 0.11, z = -0.06 + Math.floor(i / 3) * 0.1; pos.push([x, 0.08, z]); keys.push(bx(pad, 0.085, 0.025, 0.08, i % 2 ? "#cdd1de" : "#e7e9f2", x, 0.082, z, 0.006)); }
  const go = bx(pad, 0.34, 0.03, 0.07, th.accent2, 0, 0.082, 0.19, 0.008); const seq = [4, 2, 6], T0 = [0.35, 0.8, 1.25];
  const digits = [0, 1, 2].map((i) => bx(pad, 0.04, 0.014, 0.045, "#35ff8a", -0.1 + i * 0.07, 0.085, -0.15, 0)); digits.forEach((d) => (d.visible = false));
  const spk = sparks(G, new Vec(0, TY + 0.25, 0.62), 9, c.seed, th.accent2);
  return (t) => {
    let hand = new Vec(0.35, TY + 0.3, 0.8);
    for (let i = 0; i < 3; i++) { const u = (t - T0[i]) / 0.4; const kp = pos[seq[i]]; keys[seq[i]].position.y = 0.082 - 0.016 * Math.sin(cl(u) * PI) * (u > 0 && u < 1 ? 1 : 0); digits[i].visible = t > T0[i] + 0.2;
      if (u > -0.7 && u < 0.9) hand = new Vec(K.x + kp[0], TY + 0.15 + 0.09 * (1 - Math.sin(cl(u) * PI)), K.z + kp[2] + 0.04); }
    const gu = (t - 1.75) / 0.4; if (gu > -0.7) hand = new Vec(K.x, TY + 0.15 + 0.09 * (1 - Math.sin(cl(gu) * PI)), K.z + 0.23);
    go.position.y = 0.082 - 0.014 * (gu > 0 && gu < 1 ? Math.sin(cl(gu) * PI) : 0);
    if (t > 2.15) hand = hand.clone().add(new Vec(0.22 * seg(t, 2.15, 2.7), 0.1 * seg(t, 2.15, 2.7), 0.05));
    (disp as THREE.Mesh).material = t > 1.9 ? glowMat(th.accent2, 1.4) : toonMat("#0e1018");
    twoHands(hero, W(c, -0.3, TY + 0.1, 0.62), W(c, hand.x, hand.y, hand.z));
    spk(t - 2.05);
  };
};

/** hide: the hand picks the item up, drops it into a brand-coloured pouch on the table, folds the flap over it and pats it shut */
const hide: Body = (c, th, G, hero) => {
  const it = item(th, 0); G.add(it); const S = new Vec(-0.12, TY + 0.014, 0.6), Pz = new Vec(0.3, TY, 0.6);
  const pouch = new THREE.Group(); pouch.position.copy(Pz); G.add(pouch);
  bx(pouch, 0.3, 0.2, 0.2, th.mat, 0, 0.1, 0, 0.012); bx(pouch, 0.3, 0.025, 0.2, th.accent, 0, 0.19, 0, 0.008);
  const flap = new THREE.Group(); flap.position.set(0, 0.2, -0.1); pouch.add(flap); bx(flap, 0.3, 0.02, 0.22, th.accent, 0, 0.01, 0.11, 0.01);
  const lb = badge(th, 0.1, true); lb.position.set(0, 0.09, 0.102); pouch.add(lb);
  const spk = sparks(G, new Vec(Pz.x, TY + 0.3, Pz.z), 8, c.seed, th.accent2);
  return (t) => {
    const a = seg(t, 0.0, 0.45), b = seg(t, 0.45, 1.15), fold = seg(t, 1.25, 1.65), pat = t > 1.7 ? Math.sin((t - 1.7) * 16) * 0.02 * (1 - seg(t, 2.2, 2.5)) : 0;
    const over = new Vec(Pz.x, TY + 0.36, Pz.z), mid = lerpV(new Vec(S.x, TY + 0.014, S.z), new Vec(S.x + 0.1, TY + 0.25, S.z), a), pos = lerpV(mid, over, b);
    const drop = seg(t, 1.0, 1.25); pos.y = mix(pos.y, TY + 0.1, drop); it.position.copy(pos); it.rotation.set(0, 0.5 * b, 0.3 * b);
    it.visible = drop < 0.98; flap.rotation.x = -1.4 * (1 - fold);
    const hp = t < 1.25 ? W(c, pos.x, pos.y + 0.1, pos.z + 0.04) : W(c, Pz.x + pat, TY + 0.3 - 0.1 * fold + 0.0, Pz.z + 0.05);
    twoHands(hero, W(c, -0.35, TY + 0.12, 0.55), hp);
    spk(t - 1.65);
  };
};

/** open: both hands lift the lid of a gift box; something glowing rises out and sparkles */
const open: Body = (c, th, G, hero) => {
  const B = new Vec(0, TY, 0.6), box = new THREE.Group(); box.position.copy(B); G.add(box);
  bx(box, 0.4, 0.2, 0.3, th.accent, 0, 0.1, 0, 0.012); bx(box, 0.05, 0.2, 0.31, th.accent2, 0, 0.1, 0, 0);
  const lid = new THREE.Group(); lid.position.set(0, 0.2, -0.15); box.add(lid); bx(lid, 0.42, 0.06, 0.32, th.accent, 0, 0.03, 0.15, 0.012); bx(lid, 0.05, 0.062, 0.33, th.accent2, 0, 0.03, 0.15, 0);
  const gem = mesh(new THREE.OctahedronGeometry(0.1), glowMat("#ffe27a", 1.2), 0, 0.15, 0); box.add(gem); gem.visible = false;
  const spk = sparks(G, new Vec(B.x, TY + 0.4, B.z), 12, c.seed);
  return (t) => {
    const up = seg(t, 0.45, 1.25), reach = seg(t, 0, 0.45), ang = -2.05 * up; lid.rotation.x = ang;
    gem.visible = up > 0.5; const rs = seg(t, 1.0, 1.9); gem.position.y = 0.2 + 0.2 * rs; gem.rotation.y = t * 3; gem.scale.setScalar(Math.max(0.01, rs));
    const lidFront = new Vec(B.x, B.y + 0.2 + Math.sin(-ang) * 0.3, B.z - 0.15 + Math.cos(ang) * 0.3);
    const spread = seg(t, 1.5, 2.1);
    const hl = lerpV(lerpV(new Vec(-0.42, TY + 0.2, 0.7), lidFront.clone().add(new Vec(-0.19, 0.0, 0.02)), reach), new Vec(-0.4, TY + 0.4, 0.75), spread);
    const hr = lerpV(lerpV(new Vec(0.42, TY + 0.2, 0.7), lidFront.clone().add(new Vec(0.19, 0.0, 0.02)), reach), new Vec(0.4, TY + 0.4, 0.75), spread);
    twoHands(hero, W(c, hl.x, hl.y, hl.z), W(c, hr.x, hr.y, hr.z));
    spk(t - 1.45);
  };
};

/** fold: a sheet of paper is folded in half along a centre crease, a finger presses the crease flat, then it opens a little to show the crease */
const fold: Body = (c, th, G, hero) => {
  const P = new Vec(0.0, TY, 0.6);
  bx(G, 0.17, 0.006, 0.3, "#f7f4ea", P.x - 0.085, TY + 0.006, P.z, 0.006);
  const hinge = new THREE.Group(); hinge.position.set(P.x, TY + 0.009, P.z); G.add(hinge); bx(hinge, 0.17, 0.006, 0.3, "#fbf9f1", 0.085, 0, 0, 0.006);
  const crease = bx(G, 0.006, 0.004, 0.3, th.accent, P.x, TY + 0.013, P.z, 0); crease.visible = false;
  const tickM = bx(G, 0.07, 0.004, 0.02, th.accent2, P.x + 0.22, TY + 0.016, P.z + 0.1, 0); tickM.rotation.y = -0.6; tickM.visible = false;
  return (t) => {
    const a = PI * 0.98 * seg(t, 0.3, 1.0) - (PI * 0.35) * seg(t, 1.8, 2.3);
    hinge.rotation.z = a; hinge.position.y = TY + 0.009 + 0.004 * Math.sin(a);
    crease.visible = t > 1.0; tickM.visible = t > 2.2;
    const press = seg(t, 1.1, 1.6), tipZ = P.z + 0.14 - 0.28 * press;
    const tip = t < 1.1 ? new Vec(P.x + 0.17 * Math.cos(a), TY + 0.01 + 0.17 * Math.sin(a), P.z + 0.14) : new Vec(P.x - 0.01, TY + 0.03, tipZ);
    twoHands(hero, W(c, P.x - 0.17, TY + 0.06, P.z + 0.12), W(c, tip.x + 0.04, tip.y + 0.07, tip.z));
  };
};

/** write: the pen travels along lines on a sheet (ink lines appear behind it), the other hand holds the paper; a tick at the end */
const write: Body = (c, th, G, hero) => {
  const P = new Vec(-0.02, TY, 0.6);
  bx(G, 0.5, 0.008, 0.38, "#f7f4ea", P.x, TY + 0.01, P.z, 0.006);
  const lines: THREE.Mesh[] = []; for (let i = 0; i < 4; i++) { const m = bx(G, 0.36, 0.004, 0.012, "#2a2f4a", P.x, TY + 0.016, P.z - 0.12 + i * 0.075, 0); m.scale.x = 0.001; lines.push(m); }
  const tickM = bx(G, 0.07, 0.004, 0.02, th.accent2, P.x + 0.25, TY + 0.016, P.z + 0.1, 0); tickM.rotation.y = -0.6; tickM.visible = false;
  const pen = new THREE.Group(); G.add(pen); cy(pen, 0.011, 0.2, th.accent, 0, 0.1, 0, 0.004, 0.011); cy(pen, 0.003, 0.03, "#22252e", 0, -0.012, 0, 0); pen.rotation.set(0.0, 0, -0.5);
  return (t) => {
    const per = 0.42; let tip = new Vec(P.x - 0.18, TY + 0.03, P.z - 0.24);
    for (let i = 0; i < 4; i++) { const u = cl((t - 0.1 - i * per) / (per * 0.9)); lines[i].scale.x = Math.max(0.001, u); lines[i].position.x = P.x - 0.18 + (0.36 * u) / 2;
      if (u > 0 && u < 1) tip = new Vec(P.x - 0.18 + 0.36 * u, TY + 0.03 + Math.sin(u * 28) * 0.006, P.z - 0.12 + i * 0.075); if (u >= 1) tip = new Vec(P.x - 0.18 + 0.36, TY + 0.03, P.z - 0.12 + i * 0.075); }
    const fin = seg(t, 1.9, 2.3); tickM.visible = t > 2.1; tip = lerpV(tip, new Vec(P.x + 0.28, TY + 0.03, P.z + 0.1), fin);
    pen.position.copy(tip);
    twoHands(hero, W(c, P.x - 0.3, TY + 0.06, P.z + 0.12), W(c, tip.x + 0.1, tip.y + 0.17, tip.z + 0.05));
  };
};

const BODY: Record<string, { body: Body; view: string }> = { fold: { body: fold, view: "acthT" }, pour: { body: pour, view: "acthT" }, stack: { body: stack, view: "acthT" }, tap: { body: tap, view: "acthT" },
  press: { body: press, view: "acthT" }, hide: { body: hide, view: "acthT" }, open: { body: open, view: "acthT" }, write: { body: write, view: "acthT" } };

/** Round 3: nothing between the camera and the hands / object may cover more than ~3% of the frame (the sum stays under 8%): scenery in front of the hero is hidden for this shot's camera (arg.cam = [from, to, look], hero-relative). Returns how many were hidden. */
const CULL = 0.03;
function cull(c: ActCtx, G: THREE.Group, entry: THREE.Object3D): number {
  const cam = (c.arg as { cam?: V3[] } | undefined)?.cam; if (!cam) return 0;
  const at = new Vec(c.heroAt[0], c.heroAt[1], c.heroAt[2]), hero = at.clone().add(new Vec(0, TY, 0.65)), cs: THREE.PerspectiveCamera[] = [];
  for (const k of [0, 1]) { const pc = new THREE.PerspectiveCamera(44, 1080 / 1920, 0.05, 60); pc.position.copy(at).add(new Vec(...cam[k])); pc.lookAt(at.clone().add(new Vec(...cam[2]))); pc.updateMatrixWorld(true); cs.push(pc); }
  G.updateMatrixWorld(true); c.root.updateMatrixWorld(true);
  const keep = (G.userData.keep as number) ?? 0, num = G.userData.num as THREE.Object3D | undefined;
  const cands = [...G.children.slice(keep).filter((o) => o !== entry && o !== num), ...(G.userData.extras as Char[]).map((e) => e.root)];
  let hid = 0;
  for (const o of cands) {
    const box = new THREE.Box3().setFromObject(o); if (box.isEmpty()) continue;
    let worst = 0;
    for (const pc of cs) {
      const inv = pc.matrixWorldInverse, dh = -hero.clone().applyMatrix4(inv).z, cz = -box.getCenter(new Vec()).applyMatrix4(inv).z;
      const pts = [0, 1, 2, 3, 4, 5, 6, 7].map((i) => new Vec(i & 1 ? box.max.x : box.min.x, i & 2 ? box.max.y : box.min.y, i & 4 ? box.max.z : box.min.z).applyMatrix4(inv));
      if (pts.every((p) => p.z > -0.05) || cz >= dh - 0.05) continue;                    // wholly behind the camera, or behind the hands: harmless
      if (pts.some((p) => p.z > -0.05)) { worst = 1; continue; }                             // straddles the lens: huge
      const nd = pts.map((p) => p.applyMatrix4(pc.projectionMatrix)); const x0 = Math.max(-1, Math.min(...nd.map((p) => p.x))), x1 = Math.min(1, Math.max(...nd.map((p) => p.x))), y0 = Math.max(-1, Math.min(...nd.map((p) => p.y))), y1 = Math.min(1, Math.max(...nd.map((p) => p.y)));
      worst = Math.max(worst, Math.max(0, x1 - x0) * Math.max(0, y1 - y0) / 4);
    }
    if (worst > CULL) { o.visible = false; hid++; }
  }
  return hid;
}

const make = (name: string, mid: boolean): ActDef => ({ pose: "stand", view: mid ? "actmid" : BODY[name].view, build(c): ActRun {
  const { hero } = c, th = TH(c), G = stage(c, th);
  hero.root.position.set(c.heroAt[0], c.heroAt[1], c.heroAt[2]); hero.root.rotation.y = 0;
  const n0 = G.children.length, run = BODY[name].body(c, th, G, hero), numS = G.userData.num as THREE.Object3D | undefined;
  // every object the step names is slid INTO the frame where the hands already are (never fetched off-screen): the step's props start beside the table and glide in
  const entry = new THREE.Group(); for (const o of G.children.slice(n0)) entry.add(o); G.add(entry);
  cull(c, G, entry);
  return { tick(t) {
    const tt = mid ? t + MID_T : t;
    entry.position.set(0.9 * (1 - seg(tt, 0.0, 0.42)), 0, 0.35 * (1 - seg(tt, 0.0, 0.42)));
    if (numS) numS.scale.setScalar(Math.max(0.001, seg(tt, 0.5, 0.8) * (1 + 0.15 * Math.sin(cl((tt - 0.8) * 3) * PI))));
    hero.set(tt, "stand", expr(tt)); run(tt);
    (G.userData.extras as Char[]).forEach((e, i) => e.set(tt + i * 0.4, "phone", "neutral"));      // the queue behind: waiting, on their phones return { pose: "stand", t: tt, expr: expr(tt) };
  } };
} });

export const HANDS_KINDS = Object.keys(BODY);
export const HANDS: Record<string, ActDef> = {};
for (const k of HANDS_KINDS) { HANDS["hand_" + k] = make(k, false); HANDS["hand_" + k + "_mid"] = make(k, true); }
