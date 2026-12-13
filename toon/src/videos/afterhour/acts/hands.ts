// Afterhour acts, HANDS-ON format (Dec 3, style 4): close-ups where the hands are always busy doing the step, then a mid-shot of the result.
// hand_pour, hand_stack, hand_tap, hand_press, hand_hide, hand_open, hand_write (+ "_mid" twins: same action, wider camera, already at the result).
// The hero stands behind a table; the table, mat, wall, details, centerpiece, packaging and items come from the brand theme (ctx.arg, built by pipeline/hands.py
// hands_theme) and are laid out differently for every brand (seeded by its name). Objects the step names slide INTO the frame where the hands already are.
// Every act is a pure function of t (seconds into the shot). Generic shapes + plain text only: no logos, no brand marks.
import * as THREE from "three";
import { toonMat, glowMat, outline, canvasTex, seeded } from "../common";
import { makeThing } from "../things3d";
import { makeExtra } from "../char";
import { solids, personVis, peeks, flipText } from "../peek";
import { makeInsertRig } from "../insertrig";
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
const RAW = new WeakMap<Char, Partial<Record<"l" | "r", { d: number; t: THREE.Vector3; s: THREE.Vector3 }>>>();   // Dec 11 (H8): the last unclamped shoulder -> target distance of each arm (a target beyond the arm's length used to leave a straight stick)
const armW = (c: Char, side: "l" | "r", p: THREE.Vector3) => {
  const rig = rigOf(c); c.root.updateMatrixWorld(true);
  { const sw = c.hand(side).parent!.parent!.getWorldPosition(new Vec()); let m = RAW.get(c); if (!m) { m = {}; RAW.set(c, m); } m[side] = { d: sw.distanceTo(p), t: p.clone(), s: sw }; }
  ik(c, side, rig.worldToLocal(p.clone()), [side === "r" ? 1.2 : -1.2, -0.8, -0.3]);
};
const sideTo = (c: Char, p: THREE.Vector3): "l" | "r" => { c.root.updateMatrixWorld(true); return rigOf(c).worldToLocal(p.clone()).x >= 0 ? "r" : "l"; };
const other = (s: "l" | "r"): "l" | "r" => (s === "r" ? "l" : "r");
/** both hands: `b` is the target with the larger world x; each goes to the hero's hand on that side */
const twoHands0 = (c: Char, a: THREE.Vector3, b: THREE.Vector3) => { const sb = sideTo(c, b); armW(c, sb, b); armW(c, other(sb), a); };
/** INSERT RIG (Dec 4, how Zack D. Films cuts): a close-up is a tabletop insert, not the character's body under a ceiling camera. The person is hidden; two forearms (sleeves in his outfit colour, his skin
 *  tone) run from the hands out through the frame edge, so an arm can never float. Every body calls twoHands(): it drives the rig when there is one, the real arms otherwise. */
const RIGS = new WeakMap<Char, { set: (a: THREE.Vector3, b: THREE.Vector3) => void }>();
const twoHands = (c: Char, a: THREE.Vector3, b: THREE.Vector3) => { const r = RIGS.get(c); if (r) r.set(a, b); else twoHands0(c, a, b); };

const mesh = (g: THREE.BufferGeometry, m: THREE.Material, x = 0, y = 0, z = 0) => { const o = new THREE.Mesh(g, m); o.position.set(x, y, z); o.castShadow = true; o.receiveShadow = true; return o; };
const bx = (p: THREE.Object3D, w: number, h: number, d: number, col: string | THREE.Material, x: number, y: number, z: number, ink = 0.012) => {
  const m = mesh(new THREE.BoxGeometry(w, h, d), typeof col === "string" ? toonMat(col) : col, x, y, z); if (ink) outline(m, ink); p.add(m); return m;
};
const cy = (p: THREE.Object3D, r: number, h: number, col: string | THREE.Material, x: number, y: number, z: number, ink = 0.01, r2?: number) => {
  const m = mesh(new THREE.CylinderGeometry(r2 ?? r, r, h, 20), typeof col === "string" ? toonMat(col) : col, x, y, z); if (ink) outline(m, ink); p.add(m); return m;
};
const grp = (c: ActCtx) => { const g = new THREE.Group(); g.position.set(c.heroAt[0], c.heroAt[1], c.heroAt[2]); c.root.add(g); return g; };
const KS = 2.2, KS_MID = 2.0;   // step objects are drawn 2.2x so they fill the frame from a camera that also shows the hero's shoulders (pipeline/hands.py WORK_K)
const P0 = new Vec(0, 0.86, 0.6);
const W = (c: ActCtx, x: number, y: number, z: number) => { const k = (c as unknown as { ks?: number }).ks ?? 1, dx = (c as unknown as { dx?: number }).dx ?? 0, dz = (c as unknown as { dz?: number }).dz ?? 0, up = (c as unknown as { lift?: number }).lift ?? 0; return new Vec(c.heroAt[0] + P0.x + dx + k * (x - P0.x), c.heroAt[1] + P0.y + up + k * (y - P0.y), c.heroAt[2] + P0.z + dz + k * (z - P0.z)); };
const lerpV = (a: THREE.Vector3, b: THREE.Vector3, k: number) => a.clone().lerp(b, k);

// ---------------------------------------------------------------- brand theme (pipeline/hands.py hands_theme): the brand's own workspace
export type HTheme = { obj?: string; table?: string; top?: string; mat?: string; accent?: string; accent2?: string; deco?: string[]; liquid?: string; item?: string; style?: string; text?: string; num?: string; tcol?: string;
  name?: string; seed?: number; centerpiece?: string; details?: string[]; props?: string[]; walls?: string[]; kit?: string; view?: string; var?: number; line?: string; reveal?: string; spot?: string; surf?: string; lay?: number; vessel?: string; nosign?: number; bg?: string; pkg?: string; target?: string; noextra?: number; stock?: string[]; topic?: string };
const TH = (c: ActCtx): Required<HTheme> => {
  const a = (c.arg ?? {}) as HTheme;
  return { obj: a.obj ?? "", table: a.table ?? "#8a6a4a", top: a.top ?? "#c79a62", mat: a.mat ?? "#2b6cb0", accent: a.accent ?? "#f2b630", accent2: a.accent2 ?? "#35e08a",
    deco: a.deco ?? ["mug", "plant"], liquid: a.liquid ?? "#6b3f1d", item: a.item ?? "coin", style: a.style ?? "wood", text: a.text ?? "", num: a.num ?? "", tcol: a.tcol ?? "#ffffff",
    name: a.name ?? "", seed: a.seed ?? 1, centerpiece: a.centerpiece ?? "", details: a.details ?? [], props: a.props ?? [], walls: a.walls ?? [], kit: a.kit ?? "desk", view: a.view ?? "", var: a.var ?? 0, line: a.line ?? "", reveal: a.reveal ?? "", spot: a.spot ?? "table", surf: a.surf ?? "mat", lay: a.lay ?? -1, nosign: a.nosign ?? 0, bg: a.bg ?? "", vessel: a.vessel ?? "", pkg: a.pkg ?? "", target: a.target ?? "", noextra: a.noextra ?? 0, stock: a.stock ?? ["pack"], topic: a.topic ?? "" };
};
const TY = 0.86;   // table top height
const label0 = (txt: string, w: number, h: number, bg: string, fg: string, px = 96) => new THREE.Mesh(new THREE.PlaneGeometry(w, h), new THREE.MeshBasicMaterial({ toneMapped: false, map: canvasTex(512, Math.round(512 * h / w), (g) => {
  g.fillStyle = bg; g.fillRect(0, 0, 512, 512); g.fillStyle = fg; g.font = `900 ${px}px Arial Black, Arial, sans-serif`; g.textAlign = "center"; g.textBaseline = "middle"; g.fillText(txt, 256, Math.round(512 * h / w) / 2, 480); }) }));
const label = (txt: string, w: number, h: number, bg: string, fg: string, px = 96) => { const m = label0(txt, w, h, bg, fg, px); m.userData.txt = true; return m; };      // Dec 11: every text plate is tagged (peek.ts textUp / flipText, probe.ts text direction, gate text_upside_down)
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
function makeRig(c: ActCtx, parent: THREE.Object3D, sleeve: string, skin: string) {
  const at = new Vec(c.heroAt[0], c.heroAt[1], c.heroAt[2]), HX = [-0.25, 0.25].map((dx) => new Vec(HERO_X0 + dx, 1.15, -0.1));
  const arms = HX.map(() => { const g = new THREE.Group(); parent.add(g); const sl = cy(g, 0.055, 1, sleeve, 0, 0, 0, 0.008), cuff = cy(g, 0.064, 0.06, "#f4f1ea", 0, 0, 0, 0.006);
    const hand = mesh(new THREE.SphereGeometry(0.062, 14, 10), toonMat(skin), 0, 0, 0); outline(hand, 0.006); g.add(hand); const thumb = mesh(new THREE.SphereGeometry(0.026, 10, 8), toonMat(skin), 0.05, 0.01, 0.03); g.add(thumb); [sl, cuff, hand, thumb].forEach((m) => (m.userData.noOcc = true)); sl.userData.sleeve = true; return { g, sl, cuff, hand }; });
  const up = new Vec(0, 1, 0);
  return { set(a: THREE.Vector3, b: THREE.Vector3) { [a, b].forEach((w, i) => { const h = w.clone().sub(at), e = h.clone().add(HX[i].clone().sub(h).multiplyScalar(5)), d = e.clone().sub(h), L = d.length(), A = arms[i];
    A.hand.position.copy(h); A.sl.position.copy(h).addScaledVector(d, 0.5); A.sl.scale.y = L; A.sl.quaternion.setFromUnitVectors(up, d.clone().normalize()); A.cuff.position.copy(h).addScaledVector(d.clone().normalize(), 0.07); A.cuff.quaternion.copy(A.sl.quaternion); }); } };
}

/** Dec 11 (hands2h: tea boxes on a LEMONADE stand's shelf): one piece of the room's stock, by kind (pipeline/hands.py shelf_stock: the recipe's drink / food decides). Stands on y (the shelf top); at most ~0.3 m tall. Every part is dress (floating_prop checks it). */
function stockItem(p: THREE.Object3D, th: Required<HTheme>, kind: string, x: number, y: number, z: number, i: number) {
  const g = new THREE.Group(); g.position.set(x, y, z); p.add(g);
  const lab = (t: string, w: number, h: number, bg: string, fg: string, zz: number, yy: number) => { const l = label(t, w, h, bg, fg, 90); l.position.set(0, yy, zz); g.add(l); };
  if (kind === "lemon") { for (let k = 0; k < 4; k++) { const m = mesh(new THREE.SphereGeometry(0.07, 12, 9), toonMat(k % 2 ? "#f6e03a" : "#f2cf1f"), (k - 1.5) * 0.11, 0.058 + (k === 1 || k === 2 ? 0.0 : 0), (k % 2) * 0.05 - 0.02); m.scale.set(1.2, 0.85, 0.9); outline(m, 0.005); g.add(m); const nub = mesh(new THREE.SphereGeometry(0.015, 6, 5), toonMat("#c9b319"), (k - 1.5) * 0.11 + 0.08, 0.058, (k % 2) * 0.05 - 0.02); g.add(nub); }
    for (let k = 0; k < 2; k++) { const m = mesh(new THREE.SphereGeometry(0.07, 12, 9), toonMat("#f6e03a"), (k - 0.5) * 0.12, 0.17, 0.0); m.scale.set(1.2, 0.85, 0.9); outline(m, 0.005); g.add(m); } }
  else if (kind === "pitcher") { const sh = mesh(new THREE.CylinderGeometry(0.095, 0.085, 0.28, 20), new THREE.MeshToonMaterial({ color: "#dff4fa" }), 0, 0.14, 0); outline(sh, 0.006); g.add(sh); cy(g, 0.088, 0.2, "#f7e26b", 0, 0.1, 0, 0); cy(g, 0.097, 0.03, th.mat, 0, 0.2, 0, 0.004, 0.097);
    const hd = mesh(new THREE.TorusGeometry(0.07, 0.013, 8, 16, PI), toonMat(th.accent), 0.095, 0.15, 0); hd.rotation.z = -PI / 2; outline(hd, 0.005); g.add(hd); }
  else if (kind === "sugar") { bx(g, 0.2, 0.28, 0.1, "#fbfaf5", 0, 0.14, 0, 0.01); bx(g, 0.202, 0.09, 0.102, "#2d6cdf", 0, 0.15, 0, 0.004); lab("SUGAR", 0.17, 0.05, "#2d6cdf", "#ffffff", 0.0525, 0.15); bx(g, 0.2, 0.03, 0.09, "#e9e6dc", 0, 0.29, 0, 0.004); }
  else if (kind === "cocoa") { cy(g, 0.075, 0.26, "#5a3418", 0, 0.13, 0, 0.01); cy(g, 0.077, 0.1, "#f4ead2", 0, 0.13, 0, 0.004, 0.077); cy(g, 0.08, 0.03, "#c8884a", 0, 0.27, 0, 0.005); lab("COCOA", 0.13, 0.05, "#f4ead2", "#5a3418", 0.079, 0.13); }
  else if (kind === "marshmallow") { bx(g, 0.22, 0.28, 0.1, "#fdf6f8", 0, 0.14, 0, 0.01); bx(g, 0.222, 0.08, 0.102, "#ff8fb1", 0, 0.14, 0, 0.004); lab("MALLOW", 0.18, 0.05, "#ff8fb1", "#ffffff", 0.0525, 0.14); for (let k = 0; k < 3; k++) cy(g, 0.03, 0.04, "#ffffff", -0.06 + k * 0.06, 0.3, 0, 0.004); }
  else if (kind === "mugs" || kind === "cups") { for (let k = 0; k < 3; k++) { cy(g, 0.06, 0.11, k % 2 ? "#f4f1ea" : th.accent, (k - 1) * 0.15, 0.055, 0, 0.008, 0.045); bx(g, 0.02, 0.06, 0.02, k % 2 ? "#f4f1ea" : th.accent, (k - 1) * 0.15 + 0.07, 0.06, 0, 0.004); } }
  else if (kind === "coffee") { bx(g, 0.2, 0.28, 0.1, "#4a2c17", 0, 0.14, 0, 0.01); bx(g, 0.202, 0.09, 0.102, th.accent, 0, 0.14, 0, 0.004); lab("COFFEE", 0.17, 0.05, th.accent, "#2b1608", 0.0525, 0.14); }
  else if (kind === "bread") { bx(g, 0.3, 0.14, 0.16, "#c98a45", 0, 0.07, 0, 0.012); bx(g, 0.28, 0.05, 0.15, "#d99d55", 0, 0.165, 0, 0.012); }
  else if (kind === "cheese") { bx(g, 0.2, 0.12, 0.14, "#f2c230", 0, 0.06, 0, 0.01); for (let k = 0; k < 3; k++) cy(g, 0.02, 0.005, "#c9961c", -0.06 + k * 0.06, 0.122, 0.071, 0); }
  else if (kind === "butter") { bx(g, 0.2, 0.07, 0.1, "#fff1a8", 0, 0.035, 0, 0.008); bx(g, 0.202, 0.025, 0.102, "#d9e6f0", 0, 0.04, 0, 0.004); }
  else if (kind === "paper") { for (let k = 0; k < 4; k++) bx(g, 0.3, 0.03, 0.22, ["#fdfbf3", "#ffe9a8", "#cfe6ff", "#ffd1d1"][k], 0, 0.015 + k * 0.03, 0, 0.006); }
  else if (kind === "books") { for (let k = 0; k < 4; k++) bx(g, 0.05, 0.24 - (k % 2) * 0.03, 0.18, [th.accent, th.mat, th.accent2, "#f4f1ea"][k], (k - 1.5) * 0.055, (0.24 - (k % 2) * 0.03) / 2, 0, 0.006); }
  else if (kind === "tin") { cy(g, 0.075, 0.24, th.mat, 0, 0.12, 0, 0.01); cy(g, 0.077, 0.08, "#f4f1ea", 0, 0.12, 0, 0.004, 0.077); cy(g, 0.08, 0.025, th.accent, 0, 0.25, 0, 0.005); }
  else pack(g, th, 0, 0, 0, 0.34, 0.26 + (i % 3) * 0.04, 0.2, i);   // teabox / pack: the brand's own box with its badge
  return g;
}

function stage(c: ActCtx, th: Required<HTheme>) {
  const G = grp(c), rnd = seeded(th.seed * 7 + 3), v = th.lay >= 0 ? th.lay % 4 : th.seed % 4, st = th.style;   // Dec 10: arg.lay = the table layout of THIS shot (round pedestal / rect with legs / L-desk / solid counter front): the planner varies it so no two shots share one table
  const tw = 1.9 + (th.seed % 5) * 0.12;
  // --- the table: four shapes
  if (v === 1) { cy(G, 0.85, 0.08, th.top, 0, TY - 0.04, 0.6, 0.02); cy(G, 0.14, 0.82, th.table, 0, 0.41, 0.6, 0.012); cy(G, 0.5, 0.05, th.table, 0, 0.03, 0.6, 0); }
  else {
    bx(G, tw, 0.08, 1.0, th.top, 0, TY - 0.04, 0.62, 0.02);
    if (v === 2) { bx(G, 0.7, 0.08, 0.9, th.top, -tw / 2 + 0.35, TY - 0.04, -0.2, 0.02);                  // L-shaped desk: a wing at the back
      for (const lx of [-tw / 2 + 0.06, -tw / 2 + 0.64]) for (const lz of [-0.6, 0.2]) bx(G, 0.07, TY - 0.08, 0.07, th.table, lx, (TY - 0.08) / 2, lz, 0.012); }      // H36 (toast265 shot 3, floating_prop H34 + H35: the wing hung 0.78 m up, a pedestal / leg-less piece of the room): a wing stands on its own four legs, on the floor
    if (st === "counter" || st === "bench" || v === 3) bx(G, tw - 0.1, 0.82, 0.9, v === 3 ? th.mat : th.table, 0, 0.41, 0.66, 0.02);   // solid front in the brand colour (v 3) / a shop counter
    else for (const sx of [-1, 1]) for (const sz of [0.2, 1.0]) bx(G, 0.07, 0.82, 0.07, th.table, sx * (tw / 2 - 0.1), 0.41, sz, 0.012);
  }
  if (st === "stone") bx(G, tw, 0.06, 1.0, th.table, 0, TY - 0.11, 0.62, 0.012);
  // --- the work surface (Dec 10, Sam: every insert was the same green checker top): arg.surf = a patterned mat in the brand colours / a striped cloth / the bare wood top / a cutting board / a tray with a rim
  const sf = th.surf, SY = TY + 0.006, s0 = G.children.length;
  const flat = (w: number, d: number, m: THREE.Material, x = 0, z = 0.6, y = SY) => { const q = mesh(v === 1 && w > 0.9 ? new THREE.CircleGeometry(0.55, 28) : new THREE.PlaneGeometry(w, d), m, x, y, z); q.rotation.x = -PI / 2; q.castShadow = false; G.add(q); return q; };
  if (sf === "cloth") { flat(v === 1 ? 1.1 : 1.3, 0.8, pmat(0, th.accent, mixc(th.accent, "#ffffff", 0.45), 1)); bx(G, 1.34, 0.012, 0.03, th.mat, 0, SY + 0.003, 0.2, 0); }
  else if (sf === "wood") { flat(1.5, 0.95, pmat(0, th.top, mixc(th.top, "#000000", 0.14), 1)); bx(G, 1.3, 0.012, 0.02, mixc(th.top, "#000000", 0.3), 0, SY + 0.003, 0.14, 0); }
  else if (sf === "darkwood") { flat(1.7, 1.05, pmat(0, "#3a2415", "#2c1a0e", 1)); bx(G, 1.5, 0.012, 0.02, "#1c0f07", 0, SY + 0.003, 0.14, 0); bx(G, 1.5, 0.012, 0.02, "#1c0f07", 0, SY + 0.003, 0.95, 0); }   // Dec 10 (tea16: cream + green surfaces all landed in the same histogram bins): contrasting MATERIALS, not brand colours: dark wood / slate / brushed steel / a coloured cloth
  else if (sf === "slate") { flat(1.7, 1.05, pmat(0, "#3b424a", "#343a41", 1)); bx(G, 1.5, 0.012, 0.02, "#22272c", 0, SY + 0.003, 0.14, 0); }
  else if (sf === "steel") { flat(1.7, 1.05, pmat(0, "#b4bcc4", "#c9d0d6", 1)); bx(G, 1.5, 0.012, 0.02, "#7d868e", 0, SY + 0.003, 0.14, 0); }
  else if (sf === "redcloth") { flat(1.7, 1.05, pmat(0, "#b24a32", "#c25c42", 1)); bx(G, 1.74, 0.012, 0.03, "#f4ead2", 0, SY + 0.003, 0.2, 0); }
  else if (sf === "navycloth") { flat(1.7, 1.05, pmat(0, "#24396a", "#2d4580", 1)); bx(G, 1.74, 0.012, 0.03, "#f2c14e", 0, SY + 0.003, 0.2, 0); }
  else if (sf === "board") { bx(G, 0.86, 0.018, 0.56, "#c8955a", 0, TY + 0.009, 0.6, 0.008); bx(G, 0.78, 0.019, 0.48, "#dcae78", 0, TY + 0.0095, 0.6, 0.004); bx(G, 0.16, 0.018, 0.06, "#c8955a", 0.5, TY + 0.009, 0.6, 0.004); cy(G, 0.025, 0.02, "#6b4a2a", 0.5, TY + 0.009, 0.6, 0); }
  else if (sf === "tray") { bx(G, 0.92, 0.02, 0.6, th.accent, 0, TY + 0.01, 0.6, 0.01); bx(G, 0.84, 0.021, 0.52, mixc(th.accent, "#ffffff", 0.55), 0, TY + 0.0105, 0.6, 0.004);
    for (const [w, d, x, z] of [[0.92, 0.03, 0, 0.6 - 0.285], [0.92, 0.03, 0, 0.6 + 0.285], [0.03, 0.6, -0.445, 0.6], [0.03, 0.6, 0.445, 0.6]] as number[][]) bx(G, w, 0.05, d, th.accent, x, TY + 0.025, z, 0.006); }
  else { const mm = mesh(v === 1 ? new THREE.CircleGeometry(0.55, 28) : new THREE.PlaneGeometry(1.0, 0.62), pmat((th.seed >> 2) % 4, th.mat, mixc(th.mat, "#ffffff", 0.2), 1), 0, TY + 0.006, 0.6); mm.rotation.x = -PI / 2; mm.castShadow = false; G.add(mm);
    if (v !== 1) bx(G, 1.25, 0.014, 0.05, th.accent, 0, TY + 0.009, 0.28, 0); }
  for (let i = s0; i < G.children.length; i++) G.children[i].traverse((q) => { q.userData.noOcc = true; });   // the surface (board / tray rim) is what the object stands on, never an occluder of it
  G.userData.surfParts = G.children.slice(s0);   // H37: the work surface's own parts, moved with the object in a mid (see the end of the act's fit)
  const nKeep = G.children.length;   // the table + the surface stay whatever the camera does (cull below)
  // --- the brand's wall behind the hero: its colour, a pattern, the name in plain text, the hq details
  const spot = th.spot, W0 = th.kit === "range" ? 12 : spot === "shelf" ? 4.4 : 5.2, wy = 1.7, wz = -1.4, wx = th.kit === "range" ? 2.4 : 0;
  if (spot !== "counter") { const wall = mesh(new THREE.PlaneGeometry(W0, 3.6), th.bg ? pmat((th.seed >> 4) % 4, mixc(th.bg, "#000000", 0.1), mixc(th.bg, "#ffffff", 0.12), 3) : spot === "shelf" ? pmat((th.seed >> 4) % 4, mixc(th.table, "#ffffff", 0.12), mixc(th.table, "#ffffff", 0.24), 3) : pmat((th.seed >> 4) % 4, mixc(th.mat, "#ffffff", 0.25), mixc(th.mat, "#ffffff", 0.4), 3), wx, wy, wz); wall.castShadow = false; G.add(wall);
    bx(G, W0, 0.5, 0.08, th.table, wx, 0.25, wz + 0.05, 0.01); }                                                        // skirting (Dec 9: the counter spot works at the diner's own counter: no stage wall in front of it)
  const sgn = (rnd() < 0.5 ? -1 : 1) * (th.var % 2 ? -1 : 1);   // the second time a camera comes back the room is mirrored
  const sign = label((th.walls[0] || th.name || th.text).toUpperCase().slice(0, 22), 1.3, 0.38, th.accent, "#10131c", 100); sign.position.set(sgn * 0.7, spot === "shelf" ? 3.15 : 2.3, wz + 0.04); sign.userData.wallText = true; if (spot !== "counter" && !th.nosign) G.add(sign);   // Dec 10: wall text is fully visible or fully hidden (probe: wall_text_partial; the autofix sets arg.nosign)
  const wb = badge(th, 0.5, false); wb.position.set(sgn * 0.7 - sgn * 0.95, spot === "shelf" ? 3.15 : 2.3, wz + 0.05); if (spot !== "counter" && !th.nosign) G.add(wb);
  if (th.walls[1] && spot === "table") { const s2 = label(th.walls[1].toUpperCase().slice(0, 24), 1.2, 0.2, th.mat, th.tcol, 70); s2.position.set(sgn * 0.7, 2.02, wz + 0.04); s2.userData.wallText = true; if (!th.nosign) G.add(s2); }
  const det = th.details.length ? th.details : ["shelves", "screens"];
  if (spot === "shelf") {   const un = new THREE.Group(); G.add(un);   // one group: the cull never hides half a unit (a hidden upright left its boards hanging)
   // Dec 9 (tea9: the same café 8 times): the SHELF spot, a wall of tea boxes + tins right behind him (picked when the step uses a box / bag)
    for (const px of [-1.9, 1.9]) bx(un, 0.07, 2.9, 0.3, mixc(th.table, "#ffffff", 0.18), px, 1.45, wz + 0.2, 0.01);   // Dec 10: the wall of shelves stands on two floor-to-ceiling uprights
    for (let r = 0; r < 4; r++) { bx(un, 3.7, 0.04, 0.3, th.table, 0, 0.95 + r * 0.55, wz + 0.2, 0.01); for (let k = 0; k < 7; k++) { stockItem(un, th, th.stock[(k + r) % th.stock.length], -1.5 + k * 0.5, 0.97 + r * 0.55, wz + 0.2, k + r); } }   // Dec 11: the stock comes from the recipe (stockItem)
  }
  if (spot === "counter") {   // the COUNTER spot (picked for a kettle / cup step): the diner's own counter behind him, with the kettle, a rack of cups and tea tins on it (the counter top is y 1.1, 2.6 m behind him)
    const CZ = -2.6; bx(G, 3.4, 1.08, 0.6, mixc(th.table, "#000000", 0.15), 0.2, 0.54, CZ, 0.012);      // Dec 10 (hands2e shot 8: tins at x 0.5 / 0.8 hung in the air): the counter body is drawn under everything on it, wide enough for kettle, cups and tins
    const cold = th.stock.includes("pitcher"), isCup = (k: string) => k === "cups" || k === "mugs", goods = th.stock.filter((k) => !isCup(k));      // Dec 11: a lemonade stand's counter holds lemons + a pitcher, not a kettle + tea tins
    if (!cold) { const kt = kettleModel(th); kt.position.set(1.4, 1.1, CZ); G.add(kt); }
    if (th.stock.some(isCup) || th.stock[0] === "pack") stockItem(G, th, th.stock.find(isCup) ?? "cups", -0.7, 1.1, CZ + 0.1, 1);
    for (let i = 0; i < (cold ? 4 : 3); i++) stockItem(G, th, goods[i % goods.length] ?? "pack", cold ? -0.1 + i * 0.5 : 0.2 + i * 0.4, 1.1, CZ - 0.05, i + 2);
  }
  if (spot === "window") {   // Dec 10 (tea12: the same table 5 times): the WINDOW SEAT, a big sunny window and a booth bench behind him, the sill with a plant
    const wx0 = -sgn * 1.0, w0 = G.children.length;
    bx(G, 1.5, 1.2, 0.04, "#cfeaff", wx0, 1.75, wz + 0.035, 0.014); bx(G, 0.05, 1.2, 0.06, th.table, wx0, 1.75, wz + 0.06, 0); bx(G, 1.5, 0.05, 0.06, th.table, wx0, 1.75, wz + 0.06, 0);
    for (const dy of [-0.62, 0.62]) bx(G, 1.58, 0.05, 0.07, th.table, wx0, 1.75 + dy, wz + 0.06, 0.006);
    for (const dx of [-0.77, 0.77]) bx(G, 0.05, 1.24, 0.07, th.table, wx0 + dx, 1.75, wz + 0.06, 0.006);
    bx(G, 1.7, 0.05, 0.28, th.table, wx0, 1.08, wz + 0.16, 0.008); deco(G, "plant", wx0 + 0.4, 1.105, wz + 0.16, th);
    bx(G, 2.0, 0.42, 0.55, th.accent, 0, 0.21, wz + 0.55, 0.014); bx(G, 2.0, 0.6, 0.12, mixc(th.accent, "#000000", 0.18), 0, 0.72, wz + 0.3, 0.014);
    for (let i = w0; i < G.children.length - 2; i++) G.children[i].traverse((q) => { q.userData.wall = true; });   // Dec 10 (tea18): the window frame, panes and sill are fixed to the wall (probe floating_prop reads userData.wall); the bench (the last two boxes) stands on the floor
  }
  if (spot === "table") det.slice(0, 3).forEach((d, i) => {
    const x0 = -sgn * (1.0 + i * 0.1);
    if (d === "shelves") { const un = new THREE.Group(); G.add(un); for (const px of [-0.82, 0.82]) bx(un, 0.06, 1.74, 0.3, mixc(th.table, "#ffffff", 0.18), x0 - 0.4 + px, 0.87, wz + 0.2, 0.01);   // Dec 10 (tea17 shot 4: a cluster of boxes floated at head height): the unit stands on the floor on two uprights with a back panel, never boards hung in the air
      bx(un, 1.6, 1.0, 0.03, mixc(th.table, "#ffffff", 0.08), x0 - 0.4, 1.5, wz + 0.07, 0.008);
    for (let r = 0; r < 2; r++) { bx(un, 1.6, 0.05, 0.3, mixc(th.table, "#ffffff", 0.18), x0 - 0.4, 1.2 + r * 0.55, wz + 0.2, 0.01); for (let k = 0; k < 4; k++) stockItem(un, th, th.stock[(k + r) % th.stock.length], x0 - 1.0 + k * 0.4, 1.22 + r * 0.55, wz + 0.2, k + r); } }
    else if (d === "screens") for (let k = 0; k < 2; k++) { const m = label(["BAR", "OK"][k], 0.62, 0.38, "#0e1018", k ? th.accent2 : th.accent, 120); m.position.set(x0 - 0.35 + k * 0.7, 1.7 + k * 0.1, wz + 0.06); G.add(m); bx(G, 0.66, 0.42, 0.03, th.table, x0 - 0.35 + k * 0.7, 1.7 + k * 0.1, wz + 0.04, 0.008); }
    else if (d === "posters") for (let k = 0; k < 3; k++) { bx(G, 0.5, 0.7, 0.03, "#f4f1ea", x0 - 0.4 + k * 0.6, 1.5, wz + 0.04, 0.008); bx(G, 0.4, 0.35, 0.035, [th.mat, th.accent, th.accent2][(k + th.seed) % 3], x0 - 0.4 + k * 0.6, 1.62, wz + 0.05, 0); }
    else if (d === "neon") { const n = new THREE.Mesh(new THREE.PlaneGeometry(1.4, 0.22), new THREE.MeshBasicMaterial({ color: new THREE.Color(th.accent2).multiplyScalar(1.6), toneMapped: false })); n.position.set(x0 - 0.3, 1.25, wz + 0.05); G.add(n); }
    else if (d === "window") { bx(G, 1.1, 1.0, 0.04, "#bfe6ff", x0 - 0.3, 1.5, wz + 0.04, 0.012); bx(G, 0.04, 1.0, 0.05, th.table, x0 - 0.3, 1.5, wz + 0.05, 0); bx(G, 1.1, 0.04, 0.05, th.table, x0 - 0.3, 1.5, wz + 0.05, 0); }
    else if (d === "banner") { bx(G, 0.5, 1.4, 0.03, th.accent, x0 - 0.2, 1.6, wz + 0.04, 0.01); const t = label(th.name.toUpperCase().slice(0, 8), 0.42, 0.3, th.accent, "#10131c", 80); t.position.set(x0 - 0.2, 1.8, wz + 0.06); G.add(t); }
  });
  // Dec 8: the room holds ONLY what the line names (the step object itself is drawn by the act): brand dressing on the wall stays, loose props / parcels / the centerpiece go
  const said = (rx: RegExp) => rx.test((th.line + " " + th.obj).toLowerCase());
  // --- the place that fits the step: checkout counter + shelf + queue (tap), coffee bar (pour), desk with a monitor and lamp (press / write), parcel counter (open / stack / hide)
  const extras: Char[] = [];
  if (th.kit === "checkout") {
    bx(G, 0.5, 0.05, 0.3, th.accent, -sgn * 0.8, TY + 0.025, 0.22, 0.01); bx(G, 0.16, 0.2, 0.12, th.mat, -sgn * 0.8, TY + 0.15, 0.2, 0.01);          // scanner + card reader stand
    for (let r = 0; r < 3; r++) bx(G, 1.9, 0.04, 0.3, th.table, sgn * 0.2, 0.95 + r * 0.55, wz + 0.2, 0.01);                                        // a shelf wall of goods
    for (let r = 0; r < 3; r++) for (let k = 0; k < 6; k++) pack(G, th, sgn * 0.2 - 0.8 + k * 0.32, 0.97 + r * 0.55, wz + 0.2, 0.24, 0.2 + ((k + r) % 2) * 0.08, 0.18, k + r);
    const mk = (i: number) => { const e = makeExtra({ body: [th.accent2, th.mat, th.accent][i % 3], legs: "#2a2f45", skin: ["#8d5524", "#e0ac69", "#c68642"][(th.seed + i) % 3], hat: "hair", hair: ["#1a1410", "#5a3a1a"][i % 2] } as Look);
      e.root.position.set(c.heroAt[0] + (-sgn) * (1.0 + i * 0.5), c.heroAt[1], c.heroAt[2] - 0.5 - i * 0.15); e.root.rotation.y = (-sgn) * -0.3; e.root.userData.extra = true; c.root.add(e.root); extras.push(e); };
    if (th.view.startsWith("actmid")) { mk(0); mk(1); mk(2); }                                                                                                                                // the queue
  } else if (th.kit === "bar") {
    if (said(/machine|coffee|espresso/)) { bx(G, 0.5, 0.42, 0.32, th.mat, -sgn * 0.78, TY + 0.21, 0.2, 0.012); bx(G, 0.4, 0.1, 0.34, th.accent, -sgn * 0.78, TY + 0.47, 0.2, 0.012); cy(G, 0.025, 0.1, "#2b2b33", -sgn * 0.78, TY + 0.3, 0.38, 0.006); }
    if (said(/cup|mug|tea/)) for (let i = 0; i < 3; i++) cy(G, 0.045, 0.11, i % 2 ? "#f4f1ea" : th.accent, sgn * (0.6 + i * 0.12), TY + 0.055, 0.2, 0.008, 0.035);                                 // a rack of cups
  } else if (th.kit === "desk") {
    if (said(/screen|monitor|computer|tray|paper/)) { const m = label(["OK", "BAR"][th.seed % 2], 0.5, 0.32, "#0e1018", th.accent2, 110); m.position.set(-sgn * 0.8, TY + 0.36, 0.21); G.add(m); bx(G, 0.54, 0.36, 0.03, th.table, -sgn * 0.8, TY + 0.36, 0.2, 0.008); bx(G, 0.06, 0.2, 0.06, th.table, -sgn * 0.8, TY + 0.1, 0.2, 0); }
    if (said(/tray|paper|note|receipt/)) { bx(G, 0.26, 0.04, 0.34, "#f7f4ea", sgn * 0.82, TY + 0.02, 0.3, 0.006); bx(G, 0.24, 0.03, 0.32, th.accent, sgn * 0.82, TY + 0.055, 0.31, 0.006); }                          // paper tray

  } else if (said(/box|parcel|package|crate|gift|bag/)) {
    bx(G, 0.34, 0.22, 0.26, th.mat, -sgn * 0.8, TY + 0.11, 0.22, 0.012); bx(G, 0.34, 0.035, 0.27, th.accent, -sgn * 0.8, TY + 0.23, 0.22, 0.01);                              // parcels
    pack(G, th, sgn * 0.82, TY, 0.24, 0.26, 0.2, 0.18, 1);
  }
  G.userData.extras = extras; G.userData.keep = nKeep;
  // --- the brand's centerpiece (a thing from our library) and its packaging, side seeded by the name
  if (th.centerpiece && said(new RegExp(th.centerpiece.replace(/[^a-z]/g, "")))) { const cp = thingH(th.centerpiece, 0.42, th.accent); cp.position.set(-sgn * 0.78, TY, 0.3); G.add(cp); }
  if (said(/box|parcel|package|crate|gift|bag/)) for (let i = 0; i < 2; i++) pack(G, th, sgn * (0.8 + i * 0.28), TY, 0.22 + i * 0.05, 0.22, 0.14 + i * 0.05, 0.16, i);
  if (th.num) { const n = label(th.num, 0.34, 0.17, th.accent2, "#10131c", 150); n.position.set(0.3, TY + 0.2, 0.3); n.rotation.x = -0.25; G.add(n); G.userData.num = n; }
  th.props.slice(0, 2).filter((p) => said(new RegExp(p.replace(/[^a-z]/g, "")))).forEach((p, i) => { try { const o = thingH(p, 0.28, th.mat); o.position.set(-sgn * (0.95 + i * 0.3) * (v === 1 ? 0.7 : 1), TY, 0.12 + i * 0.1); G.add(o); } catch { /* unknown thing: skip */ } });
  th.deco.slice(0, 2).filter((d) => said(DECO_SAID[d] ?? new RegExp(d))).forEach((d, i) => deco(G, d, sgn * (1.2 - i * 0.55) * (v === 1 ? 0.6 : 1), TY, 0.42 + i * 0.1, th));
  {   // Dec 10 (tea18 shots 5, 7, 12, floating_prop: a parcel and a mug hung 10 cm past the table edge): everything standing on the top is pulled inward, uniformly, until it is within the top (round: radius 0.85 about x 0 z 0.6; rectangle: half-width tw / 2)
    const R = v === 1 ? 0.66 : tw / 2 - 0.16, onTop = G.children.slice(nKeep).filter((o) => o.position.y > TY - 0.01 && o.position.y < TY + 0.7 && o.position.z > -0.2 && o.position.z < 1.4 && o !== sign && o !== wb);
    const far = Math.max(0, ...onTop.map((o) => (v === 1 ? Math.hypot(o.position.x, o.position.z - 0.6) : Math.abs(o.position.x))));
    if (far > R) for (const o of onTop) { o.position.x *= R / far; if (v === 1) o.position.z = 0.6 + (o.position.z - 0.6) * (R / far); }
  }
  return G;
}
const DECO_SAID: Record<string, RegExp> = { mug: /mug|cup|tea|coffee/, cup: /cup|mug|tea|coffee|glass/, plant: /plant|leaf|leaves|tree/, jar: /jar|coin|cash|money|penn/, books: /book/, bucket: /bucket|popcorn|snack/, lamp: /lamp|light/, headphones: /headphone|music|song/, ticket: /ticket|pass/, phone: /phone|card|app/ };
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
const MID_T = 2.0; const MIDT: Record<string, number> = { blend: 1.8, throw: 1.15, cook: 2.3, serve: 1.0, pour: 1.3, open: 1.4, write: 1.1 };   // Dec 9: a tea-step mid shows the hero DOING the step (stream falling, lid up, pen moving), not a finished still   // the _mid twin starts here: the action is done and the RESULT holds (the plane in flight / landed, the sandwich golden)
const HERO_X0 = -0.4;   // the recurring person stands left of the work area (pipeline/hands.py HERO_X): a top-down camera sees him from behind   // the _mid twin starts here: the action is done and the result holds

/** Dec 12 (H22): printed brand paper (stripes / diagonals in the brand's pale colour, never one flat white face): a sheet, a plane's wing */
const sheetMat = (th: Required<HTheme>, i = 0) => pmat(((th.seed >> 1) + i) % 2 === 0 ? 0 : 3, "#fbf9f1", mixc(th.accent, "#ffffff", 0.5));
/** the brand badge lying flat on a surface (top of a slice / sheet) */
const flatBadge = (p: THREE.Object3D, th: Required<HTheme>, w: number, y: number, x: number, z: number) => { const b = badge(th, w, false); b.rotation.x = -PI / 2; b.position.set(x, y, z); b.castShadow = false; p.add(b); return b; };

/** the item on the table: coin / cash / card / box / book, in brand colours */
function item(th: Required<HTheme>, i = 0): THREE.Object3D {
  const g = new THREE.Group(), k = th.item;
  if (k === "coin") { cy(g, 0.07, 0.022, "#f6c21f", 0, 0, 0, 0.006); }
  else if (k === "cash") { bx(g, 0.22, 0.02, 0.1, "#58b36b", 0, 0, 0, 0.006); bx(g, 0.05, 0.022, 0.102, "#e9f5e3", 0, 0, 0, 0); }
  else if (k === "card") { bx(g, 0.2, 0.012, 0.125, i % 2 ? th.accent : th.accent2, 0, 0, 0, 0.005); bx(g, 0.2, 0.013, 0.025, "#22252e", 0, 0, -0.03, 0); }
  else if (k === "book") { bx(g, 0.22, 0.04, 0.16, i % 2 ? th.accent : th.accent2, 0, 0, 0, 0.006); bx(g, 0.2, 0.03, 0.14, "#f4f1ea", 0.01, 0, 0, 0); }
  else if (k === "paper") { bx(g, 0.2, 0.005, 0.14, sheetMat(th, i), 0, 0, 0, 0.005); flatBadge(g, th, 0.06, 0.0034, -0.05, 0.03); }
  // Dec 12 (H22, grilledcheese227 product_generic 4 + obj_small): a slice of bread / cheese is a recognisable, brand-marked thing: toast bars, the brand badge stamped on it, a wrapper band in the brand colour on the cheese (>= 3 colours, no colour over half the face)
  else if (k === "bread") { bx(g, 0.2, 0.03, 0.2, "#d9a55a", 0, 0, 0, 0.007); bx(g, 0.17, 0.034, 0.17, "#f3dcae", 0, 0, 0, 0); for (const z of [-0.07, 0.07]) bx(g, 0.15, 0.002, 0.018, "#a8651f", 0, 0.0175, z, 0); flatBadge(g, th, 0.1, 0.0185, 0, 0); }
  else if (k === "cheese") { bx(g, 0.2, 0.012, 0.2, "#ffc933", 0, 0, 0, 0.005); bx(g, 0.2, 0.0135, 0.11, th.accent2, 0, 0, 0.045, 0); bx(g, 0.2, 0.0138, 0.014, "#ffffff", 0, 0, -0.02, 0); for (const [hx, hz] of [[0.04, -0.06], [-0.06, -0.05], [-0.02, -0.085]]) cy(g, 0.016, 0.014, "#e0a41a", hx, 0, hz, 0); flatBadge(g, th, 0.07, 0.0075, 0.0, 0.045); }
  else { bx(g, 0.15, 0.1, 0.15, [th.accent, th.accent2, "#e76f51", "#4ea8de"][i % 4], 0, 0, 0, 0.008); }   // "box": only for an object that IS a box (pipeline/hands.py hands_missing fails every other unknown thing)
  return g;
}
const itemH = (th: Required<HTheme>) => ({ coin: 0.024, cash: 0.022, card: 0.014, book: 0.042, paper: 0.006, bread: 0.032, cheese: 0.014 } as Record<string, number>)[th.item] ?? 0.1;

const sparks = (parent: THREE.Object3D, o: THREE.Vector3, n: number, seed: number, col = "#fff3a6") => {
  const rnd = seeded(seed * 53 + 5), geo = new THREE.OctahedronGeometry(0.035), mat = new THREE.MeshBasicMaterial({ color: col, toneMapped: false });
  const items = Array.from({ length: n }, () => { const m = new THREE.Mesh(geo, mat); m.visible = false; m.userData.noBox = true; m.userData.spark = true; parent.add(m); const a = rnd() * PI * 2;
    return { m, v: new Vec(Math.cos(a) * 0.5, 0.8 + rnd() * 0.5, Math.sin(a) * 0.3), d: rnd() * 0.1 }; });
  return (a: number) => { for (const it of items) { const q = a - it.d; if (q < 0 || q > 0.8) { it.m.visible = false; continue; }
    it.m.visible = true; it.m.position.set(o.x + it.v.x * q, o.y + it.v.y * q - 2.4 * q * q, o.z + it.v.z * q); it.m.rotation.set(q * 6, q * 8, 0); it.m.scale.setScalar(1 - 0.8 * (q / 0.8) ** 2); } };
};

type Body = (c: ActCtx, th: Required<HTheme>, G: THREE.Group, hero: Char) => (t: number) => void;

// ================================================================= the seven hand acts (bodies: build once, tick(t) moves props + hands)

// ================================================================= recognisable objects (Dec 8, Sam: "blank cream boxes"): every model has its OWN features, in the brand's colours
let FITTING = false;   // true while an act fits its object to the camera (insertrig skips the hand clearance then)
const CER = "#f4f1ea";
const nameHas = (th: Required<HTheme>, rx: RegExp) => rx.test((th.obj + " " + th.line).toLowerCase());
/** steam: soft white puffs rising from a hot cup / spout (never part of the object's box) */
const steam = (parent: THREE.Object3D, o: THREE.Vector3, seed: number, n = 7) => {
  const rnd = seeded(seed * 31 + 7), puffs = Array.from({ length: n }, () => { const m = new THREE.Mesh(new THREE.SphereGeometry(0.03, 8, 6), new THREE.MeshBasicMaterial({ color: "#ffffff", transparent: true, opacity: 0.4, depthWrite: false, toneMapped: false }));
    m.userData.noBox = true; m.userData.noOcc = true; m.visible = false; parent.add(m); return { m, ph: rnd(), dx: (rnd() - 0.5) * 0.06 }; });
  return (t: number, on: number) => { for (const p of puffs) { const u = (t * 0.5 + p.ph) % 1; p.m.visible = on > 0.02; p.m.position.set(o.x + p.dx + 0.02 * Math.sin(u * 6 + p.ph * 6), o.y + u * 0.24, o.z + 0.01 * p.dx);
    p.m.scale.setScalar((0.5 + u * 1.3) * on); (p.m.material as THREE.MeshBasicMaterial).opacity = 0.42 * (1 - u) * on; } };
};
/** a tea bag: a paper pouch with a stitched folded top and the leaves showing, a thread up to a paper tag in the brand colours */
function teabag(th: Required<HTheme>, withString = true, stringLen = 0.12): THREE.Group {
  const g = new THREE.Group();
  bx(g, 0.075, 0.09, 0.014, "#e9d9b2", 0, 0, 0, 0.004);
  bx(g, 0.052, 0.056, 0.0145, "#7b4a1f", 0, -0.008, 0, 0);
  bx(g, 0.078, 0.014, 0.016, "#c3a263", 0, 0.045, 0, 0.002);
  if (withString) {
    const st = bx(g, 0.004, stringLen, 0.004, "#f4f1ea", 0.012, 0.045 + stringLen / 2, 0, 0); st.rotation.z = -0.1;
    const tag = new THREE.Group(); tag.position.set(0.012 + stringLen * 0.1, 0.045 + stringLen + 0.022, 0); g.add(tag);
    bx(tag, 0.046, 0.058, 0.006, th.mat, 0, 0, 0, 0.004); bx(tag, 0.03, 0.016, 0.0065, th.accent2, 0, 0.012, 0, 0); bx(tag, 0.026, 0.006, 0.0065, th.accent, 0, -0.012, 0, 0);
  }
  return g;
}
/** a ceramic mug: body in cream with a brand band, a handle, an inner liquid (colour / level set by the caller) */
function mugModel(th: Required<HTheme>) {
  const g = new THREE.Group();
  const shell = mesh(new THREE.CylinderGeometry(0.088, 0.072, 0.14, 28, 1, true), new THREE.MeshToonMaterial({ color: CER, side: THREE.DoubleSide, gradientMap: (toonMat(CER) as THREE.MeshToonMaterial).gradientMap }), 0, 0.07, 0); outline(shell, 0.008); g.add(shell);
  cy(g, 0.072, 0.012, CER, 0, 0.006, 0, 0);
  cy(g, 0.0805, 0.034, th.mat, 0, 0.065, 0, 0.004, 0.0805);                                     // brand band round the middle
  const h = mesh(new THREE.TorusGeometry(0.04, 0.011, 8, 16, PI), toonMat(CER), 0.093, 0.075, 0); h.rotation.z = -PI / 2; outline(h, 0.005); g.add(h);   // handle
  const lm = (toonMat("#c98a2b") as THREE.MeshToonMaterial).clone(), liq = new THREE.Mesh(new THREE.CylinderGeometry(0.081, 0.073, 1, 24), lm); liq.castShadow = false; g.add(liq); liq.scale.y = 0.001;
  return { g, liq, lm, top: 0.14 };
}
/** a kettle: steel body, a brand band, lid + knob, a SPOUT on the left and a HANDLE on the right (pivot = base centre) */
function kettleModel(th: Required<HTheme>): THREE.Group {
  const g = new THREE.Group(), steel = "#cfd5dd";
  cy(g, 0.1, 0.19, steel, 0, 0.1, 0, 0.01, 0.075); cy(g, 0.103, 0.03, th.mat, 0, 0.045, 0, 0.004, 0.103); cy(g, 0.11, 0.018, "#2b2b33", 0, 0.009, 0, 0.004);
  cy(g, 0.062, 0.03, "#9aa3ae", 0, 0.205, 0, 0.006); const kn = mesh(new THREE.SphereGeometry(0.02, 10, 8), toonMat(th.accent), 0, 0.235, 0); outline(kn, 0.004); g.add(kn);
  const sp = mesh(new THREE.CylinderGeometry(0.018, 0.04, 0.17, 12), toonMat(steel), -0.115, 0.13, 0); sp.rotation.z = 0.9; outline(sp, 0.006); g.add(sp);       // spout: base wide at the body, a narrow tip at the upper left
  const hd = mesh(new THREE.TorusGeometry(0.075, 0.014, 8, 18, PI * 1.1), toonMat("#2b2b33"), 0.1, 0.115, 0); hd.rotation.z = -PI / 2 - 0.55; outline(hd, 0.005); g.add(hd);    // handle arc on the right
  return g;
}
/** a milk jug: cream body, a brand band, a lip on the left, a handle on the right */
function jugModel(th: Required<HTheme>): THREE.Group {
  const g = new THREE.Group();
  cy(g, 0.085, 0.2, "#fbfaf5", 0, 0.1, 0, 0.01, 0.065); cy(g, 0.0845, 0.04, th.mat, 0, 0.07, 0, 0.004, 0.08); cy(g, 0.067, 0.014, th.accent, 0, 0.2, 0, 0.004, 0.067);
  const lp = mesh(new THREE.ConeGeometry(0.04, 0.06, 10), toonMat("#fbfaf5"), -0.075, 0.195, 0); lp.rotation.z = PI / 2 + 0.3; outline(lp, 0.005); g.add(lp);
  const hd = mesh(new THREE.TorusGeometry(0.06, 0.012, 8, 16, PI), toonMat(th.accent), 0.075, 0.12, 0); hd.rotation.z = -PI / 2; outline(hd, 0.005); g.add(hd);
  return g;
}
/** the tea box: brand-coloured body, a lighter lid, a label band across the front with the brand's name in plain text and its generic badge */
function teaBox(th: Required<HTheme>): { box: THREE.Group; lid: THREE.Group } {
  const box = new THREE.Group();
  bx(box, 0.4, 0.2, 0.3, th.mat, 0, 0.1, 0, 0.012);
  bx(box, 0.404, 0.075, 0.304, th.accent2, 0, 0.1, 0, 0.004);                                   // label band all the way round
  const nm = label((th.name || th.text || "TEA").toUpperCase().slice(0, 10), 0.24, 0.05, th.accent2, th.mat, 90); nm.position.set(0.05, 0.1, 0.1535); box.add(nm);
  const bd = badge(th, 0.1, false); bd.position.set(-0.12, 0.1, 0.1545); box.add(bd);
  const lid = new THREE.Group(); lid.position.set(0, 0.2, -0.15); box.add(lid);
  bx(lid, 0.42, 0.05, 0.32, th.accent, 0, 0.025, 0.15, 0.012); bx(lid, 0.3, 0.052, 0.04, th.mat, 0, 0.026, 0.3, 0);
  // Dec 8 (product_generic): the lid top is not one blank slab: a brand name plate, a badge and two stripes
  const ln = label((th.name || th.text || "TEA").toUpperCase().slice(0, 10), 0.26, 0.07, th.mat, th.accent2, 90); ln.rotation.x = -PI / 2; ln.position.set(0.06, 0.0515, 0.15); lid.add(ln);
  const lb = badge(th, 0.12, false); lb.rotation.x = -PI / 2; lb.position.set(-0.14, 0.0518, 0.15); lid.add(lb); bx(lid, 0.4, 0.002, 0.03, th.mat, 0, 0.0515, 0.03, 0); bx(lid, 0.4, 0.002, 0.03, th.mat, 0, 0.0515, 0.27, 0);
  return { box, lid };
}

// Dec 10 (hands2b / hands3b: 12-13 fails, most repeated_shot "same object"): every ingredient is poured from ITS OWN package, in its own size, so two pour inserts never show the same thing:
// hot water = kettle, milk = carton, lemon juice = lemon squeeze bottle, water = water jug, honey = honey bottle, syrup = syrup bottle, cocoa / sugar / flour = tin, lemonade = glass pitcher. Spout on the LEFT (-x), pivot = base centre.
export type Pkg = "kettle" | "jug" | "carton" | "pitcher" | "lemon" | "honey" | "syrup" | "tin" | "bottle";
const PKG_RX: [Pkg, RegExp][] = [["pitcher", /lemonade|squash|punch|iced/], ["kettle", /hot water|kettle|boil|\btea\b|coffee/], ["carton", /milk|cream/], ["lemon", /lemon|lime|orange juice|\bjuice\b/], ["syrup", /syrup|sauce|chocolate|caramel|ketchup/], ["honey", /honey|maple|sirup/],
  ["tin", /cocoa|sugar|flour|salt|powder|spice|cinnamon/], ["jug", /water|jug|pour/]];
export const pkgOf = (obj: string, forced?: string): Pkg => { if (forced && PKG_RX.some(([k]) => k === forced)) return forced as Pkg; const o = obj.toLowerCase(); return PKG_RX.find(([, rx]) => rx.test(o))?.[0] ?? "bottle"; };
function cartonModel(th: Required<HTheme>): THREE.Group {
  const g = new THREE.Group(), blue = "#2d6cdf";
  bx(g, 0.11, 0.2, 0.11, "#fbfaf5", 0, 0.1, 0, 0.01); bx(g, 0.082, 0.1, 0.006, blue, 0, 0.11, 0.0585, 0); bx(g, 0.05, 0.022, 0.0065, th.mat, 0, 0.14, 0.0585, 0); bx(g, 0.112, 0.03, 0.112, blue, 0, 0.035, 0, 0.004);
  bx(g, 0.11, 0.05, 0.05, "#fbfaf5", 0, 0.225, 0, 0.008); bx(g, 0.07, 0.034, 0.034, blue, -0.07, 0.235, 0, 0.004);       // the gable top + the pull-out spout on the left
  return g;
}
function pitcherModel(th: Required<HTheme>): { g: THREE.Group; liq: THREE.Mesh } {
  const g = new THREE.Group();
  const sh = mesh(new THREE.CylinderGeometry(0.095, 0.085, 0.28, 24, 1, true), new THREE.MeshToonMaterial({ color: "#d8f0f8", transparent: true, opacity: 0.4, side: THREE.DoubleSide }), 0, 0.14, 0); sh.userData.noBox = false; g.add(sh);
  cy(g, 0.085, 0.012, "#cfe7ee", 0, 0.006, 0, 0); const liq = cy(g, 0.088, 0.13, th.liquid, 0, 0.075, 0, 0); cy(g, 0.097, 0.03, th.mat, 0, 0.2, 0, 0.004, 0.097);
  const hd = mesh(new THREE.TorusGeometry(0.07, 0.013, 8, 16, PI), toonMat(th.accent), 0.095, 0.15, 0); hd.rotation.z = -PI / 2; outline(hd, 0.005); g.add(hd);
  const lp = mesh(new THREE.ConeGeometry(0.04, 0.06, 10), toonMat("#d8f0f8"), -0.09, 0.275, 0); lp.rotation.z = PI / 2 + 0.3; g.add(lp);
  return { g, liq };
}
function squeezeModel(th: Required<HTheme>, body: string, cap: string, r: number, h: number, band: string): THREE.Group {
  const g = new THREE.Group();
  cy(g, r, h, body, 0, h / 2, 0, 0.01, r * 0.92); cy(g, r * 1.02, h * 0.34, band, 0, h * 0.45, 0, 0.004, r * 1.02);                     // body + a label band
  cy(g, r * 0.5, h * 0.2, cap, 0, h + h * 0.08, 0, 0.008, r * 0.8); cy(g, r * 0.2, h * 0.16, "#f4f1ea", 0, h + h * 0.26, 0, 0.004);        // the neck + a nozzle
  return g;
}
function tinModel(th: Required<HTheme>): THREE.Group {
  const g = new THREE.Group();
  cy(g, 0.065, 0.15, th.mat, 0, 0.075, 0, 0.01); cy(g, 0.067, 0.05, "#f4f1ea", 0, 0.075, 0, 0.004, 0.067); cy(g, 0.07, 0.018, th.accent, 0, 0.15, 0, 0.005); cy(g, 0.05, 0.012, "#2b1a10", 0, 0.157, 0, 0);   // brand tin, label, rim, the open mouth
  return g;
}
const POUR_TARGET: Record<string, { top: number; r: number; full: number }> = { mug: { top: 0.14, r: 0.075, full: 0.112 }, tumbler: { top: 0.24, r: 0.088, full: 0.2 }, pitcher: { top: 0.28, r: 0.092, full: 0.2 } };

/** pour: the right hand tips an ingredient's own package (see pkgOf) over the vessel the left hand holds still (mug / tumbler / pitcher, arg.target); the liquid rises (steam on a hot one, a tea bag in the cup when the line names it) */
const pour: Body = (c, th, G, hero) => {
  const a = (c.arg ?? {}) as { pkg?: string; target?: string };
  const ob = th.obj.toLowerCase(), txt = ob + " " + th.line.toLowerCase(), milk = /milk|cream/.test(ob);
  const pkg = pkgOf(ob, a.pkg), hot = pkg === "kettle";
  const tgt = a.target && POUR_TARGET[a.target] ? a.target : milk || hot || /cup|mug/.test(ob) || /^(mug|cup)$/.test(th.vessel) ? "mug" : "tumbler", T = POUR_TARGET[tgt], mugV = tgt === "mug";
  const bag = mugV && nameHas(th, /tea ?bag|steep/);
  const glass = new THREE.Group(); glass.position.set(0, TY, 0.6); G.add(glass);
  let liq: THREE.Mesh, lm: THREE.MeshToonMaterial | null = null, vTop = T.top, vR = T.r;
  if (mugV) { const m = mugModel(th); glass.add(m.g); liq = m.liq; lm = m.lm; }
  else if (tgt === "pitcher") { const p = pitcherModel(th); glass.add(p.g); p.g.remove(p.liq); liq = cy(glass, 0.088, 1, th.liquid, 0, 0.0, 0, 0); liq.scale.y = 0.001; cy(glass, 0.0905, 0.03, th.accent2, 0, 0.12, 0, 0.004, 0.0905); }
  else {
    const gm = mesh(new THREE.CylinderGeometry(0.1, 0.08, 0.24, 20, 1, true), new THREE.MeshToonMaterial({ color: "#d8f0f8", transparent: true, opacity: 0.35, side: THREE.DoubleSide }), 0, 0.12, 0); glass.add(gm);
    cy(glass, 0.08, 0.012, "#cfe7ee", 0, 0.006, 0, 0); liq = cy(glass, 0.088, 1, th.liquid, 0, 0.0, 0, 0); liq.scale.y = 0.001;
    cy(glass, 0.0905, 0.03, th.mat, 0, 0.075, 0, 0.004, 0.0905); const straw = bx(glass, 0.012, 0.3, 0.012, th.accent2, 0.045, 0.16, -0.03, 0.002); straw.rotation.z = -0.12;   // a brand band + a straw: a clear tumbler + one liquid is a plain slab (product_generic)
  }
  const cupFull = T.full, pre = milk ? 0.07 : tgt === "pitcher" ? 0.02 : 0;                                   // milk goes into a cup that already holds tea
  if (bag) { const b = teabag(th, true, 0.08); b.position.set(0.0, 0.085, 0.0); b.rotation.z = 0.12; glass.add(b);
    const th2 = bx(glass, 0.004, 0.07, 0.004, "#f4f1ea", -0.04, 0.145, 0, 0); th2.rotation.z = 0.9; const tg = bx(glass, 0.046, 0.058, 0.006, th.mat, -0.103, 0.115, 0.0, 0.004); tg.rotation.z = 0.15; bx(tg, 0.03, 0.016, 0.0065, th.accent2, 0, 0.012, 0, 0); }
  // the vessel's spout is on its LEFT (-x), its handle on the right; a camera on the +x side of the table looks from behind the vessel's body, so there the vessel is mirrored (spout toward the lens, handle away)
  const camP = (c.arg as { cam?: number[][] } | undefined)?.cam, sx = camP && (camP[0][0] + camP[1][0]) / 2 > camP[2][0] + 0.2 ? -1 : 1;
  const flipG = new THREE.Group(); flipG.scale.x = sx; G.add(flipG);
  const bot = new THREE.Group(); flipG.add(bot);
  const SPEC: Record<Pkg, { tip: THREE.Vector3; grip: THREE.Vector3; tilt: number; r: number }> = {
    kettle: { tip: new Vec(-0.19, 0.2, 0), grip: new Vec(0.15, 0.1, 0.04), tilt: 0.85, r: 0.014 }, jug: { tip: new Vec(-0.105, 0.215, 0), grip: new Vec(0.12, 0.12, 0.04), tilt: 1.0, r: 0.014 },
    carton: { tip: new Vec(-0.105, 0.252, 0), grip: new Vec(0.04, 0.1, 0.07), tilt: 1.05, r: 0.013 }, pitcher: { tip: new Vec(-0.125, 0.285, 0), grip: new Vec(0.13, 0.15, 0.04), tilt: 0.95, r: 0.016 },
    lemon: { tip: new Vec(0, 0.3, 0), grip: new Vec(0, 0.1, 0.09), tilt: 1.6, r: 0.012 }, honey: { tip: new Vec(0, 0.255, 0), grip: new Vec(0, 0.07, 0.07), tilt: 1.6, r: 0.011 },
    syrup: { tip: new Vec(0, 0.4, 0), grip: new Vec(0, 0.14, 0.055), tilt: 1.6, r: 0.01 }, tin: { tip: new Vec(-0.05, 0.16, 0), grip: new Vec(0.05, 0.07, 0.07), tilt: 1.45, r: 0.02 }, bottle: { tip: new Vec(0, 0.4, 0), grip: new Vec(0, 0.14, 0.09), tilt: 1.6, r: 0.014 } };
  if (pkg === "kettle") bot.add(kettleModel(th)); else if (pkg === "jug") { const j = jugModel(th); bot.add(j); }
  else if (pkg === "carton") bot.add(cartonModel(th)); else if (pkg === "pitcher") bot.add(pitcherModel(th).g);
  else if (pkg === "lemon") bot.add(squeezeModel(th, "#f2d531", "#3f8f3a", 0.075, 0.2, "#fff3a8")); else if (pkg === "honey") bot.add(squeezeModel(th, "#d9931c", "#2b1a10", 0.062, 0.16, "#fbe3a1"));
  else if (pkg === "syrup") bot.add(squeezeModel(th, "#4a2a14", th.accent, 0.046, 0.3, "#f4f1ea")); else if (pkg === "tin") bot.add(tinModel(th));
  else { cy(bot, 0.075, 0.24, th.accent, 0, 0.12, 0, 0.01); cy(bot, 0.03, 0.12, th.accent, 0, 0.3, 0, 0.01, 0.075); cy(bot, 0.034, 0.03, "#f4f1ea", 0, 0.375, 0, 0); }
  const SQ = pkg === "lemon" || pkg === "honey" || pkg === "syrup" || pkg === "bottle";      // a squeeze bottle's tip sweeps wide: its "tilt" insert is framed on the TARGET + stream (the bottle is seen at the frame edge, in the hand); a "jug" insert is framed on the bottle itself
  if (SQ) bot.traverse((q) => { q.userData.noBox = true; });
  const { tip: TIP, grip: GRIP, tilt: MAXTILT } = SPEC[pkg];
  const stream = cy(G, SPEC[pkg].r, 1, th.liquid, 0, 0, 0, 0); stream.visible = false; stream.userData.noSupport = true;
  bot.userData.heldVessel = true; glass.userData.pourTarget = true; glass.userData.rimTop = vTop; glass.userData.rimR = vR + 0.03;   // (probe held_tilt / spout_off_target / spout_hidden): the held vessel, the spout tip marker and the cup it pours into
  const tipM = new THREE.Object3D(); tipM.position.copy(TIP); tipM.userData.pourTip = true; bot.add(tipM);
  if (subOf(c, "tilt") === "jug" && RIGS.has(hero)) { glass.traverse((q) => { q.userData.noBox = true; q.userData.fitBox = true; }); if (SQ) bot.traverse((q) => { q.userData.noBox = false; }); }   // the "jug" insert is framed on the package in the hand and its stream; the cup is only seen below it
  if (subOf(c, "tilt") === "cup" && RIGS.has(hero)) bot.traverse((q) => { q.userData.noBox = true; });   // the "cup" insert is framed on the vessel receiving the stream (its steam, the level rising); the package is only seen at the frame edge, in the hand
  const mouth0 = new Vec(0.0, TY + vTop + (RIGS.has(hero) ? 0.22 : 0.12), 0.6);
  const stm = hot ? steam(glass, new Vec(0, vTop + 0.02, 0), c.seed) : null;
  const c0 = new THREE.Color(milk ? "#a8671f" : hot && bag ? th.liquid : th.liquid), c1 = new THREE.Color(milk ? "#d6a56a" : hot && bag ? "#a8671f" : th.liquid);
  return (t) => {
    const tip = seg(t, 0.15, 1.1), back = RIGS.has(hero) ? seg(t, 2.7, 3.2) : seg(t, 1.9, 2.4),   // an insert rig holds the tilt until 2.7 s: every pour insert (starts at 0.6 s, <= 1.8 s long) shows the steady pour, never the package lifting away
           th2 = tip * MAXTILT * (1 - back * 0.85), fill = seg(t, 0.9, 2.0);
    const r = new THREE.Matrix4().makeRotationZ(th2), local = TIP.clone().applyMatrix4(r);          // the spout / neck tip
    const rise = 0.05 * Math.sin(t * 16) * tip * (1 - fill);
    const mouth = mouth0.clone().add(new Vec(0, 0.05 * (1 - tip) + rise, 0));
    bot.position.set(mouth.x - local.x + 0.1 * (1 - tip) * 3.0, mouth.y - local.y, mouth.z); bot.rotation.z = th2;
    const lh = pre + (cupFull - pre) * fill; liq.scale.y = Math.max(0.001, lh); liq.position.y = 0.012 + lh / 2;
    if (lm) lm.color.copy(c0).lerp(c1, mugV ? fill : 0);
    const on = tip > 0.65 && back < 0.2; stream.visible = on; bot.userData.pouring = on;
    if (on) { const top = mouth.y - TY, hh = Math.max(0.01, top - (0.012 + lh)); stream.scale.y = hh; stream.position.set(mouth.x, TY + 0.012 + lh + hh / 2, 0.6); }   // G-local, like the cup and the package
    if (stm) stm(t, hot ? 1 : 0);
    // right hand grips the handle / body, left hand holds the cup
    const gb = new Vec(bot.position.x, bot.position.y, bot.position.z).add(GRIP.clone().applyMatrix4(r));
    twoHands(hero, W(c, glass.position.x - 0.11 * sx, TY + 0.1, 0.62), W(c, sx * (gb.x + 0.02), gb.y, gb.z + 0.03));
  };
};

/** a teaspoon: a long thin handle, a small oval bowl at the bottom end (pivot = the bowl) */
function spoonModel(): THREE.Group {
  const g = new THREE.Group(), steel = "#cfd5dd";
  cy(g, 0.006, 0.17, steel, 0, 0.085, 0, 0.003, 0.006);   // 17 cm: a forearm reaches the top of a spoon that is not taller than the cup + 3 cm
  const b = mesh(new THREE.SphereGeometry(0.026, 12, 8), toonMat(steel), 0, 0.0, 0); b.scale.set(1, 0.4, 1.3); outline(b, 0.003); g.add(b);
  return g;
}
const subOf = (c: ActCtx, d: string) => ((c.arg ?? {}) as { sub?: string }).sub || d;

/** serve (Dec 9: hand steps, arg.sub; Dec 11: + "straw" (glass) and "wrap" (mug / cup)): "lift" one hand holds the saucer by its rim and the other lifts the cup by its handle; "dunk" one hand steadies the cup and the other dips the tea bag by its string;
 *  "stir" one hand steadies the cup and the other stirs a spoon. The saucer and cup always rest on the table or are held; the room stays (the café table). */
const serve: Body = (c, th, G, hero) => {
  const sub = subOf(c, "lift"), ins = RIGS.has(hero), yaw0 = ins ? ((c.arg ?? {}) as { yaw?: number }).yaw ?? 0 : 0;
  // Dec 10 (hands2g: a TEACUP ON A SAUCER served lemonade): the vessel follows the drink (arg.vessel, pipeline/hands.drink_vessel): "cup" = teacup + saucer, "mug" = a mug alone (hot chocolate, coffee), "glass" = a tall tumbler with a straw + a lemon slice and no steam (lemonade, juice, water)
  const vv = th.vessel === "glass" || th.vessel === "mug" ? th.vessel : "cup", glassV = vv === "glass", noSauc = vv !== "cup";
  const sauc = new THREE.Group(); G.add(sauc); cy(sauc, 0.14, 0.014, th.accent2, 0, 0.007, 0, 0.006, 0.12); sauc.name = "saucer";
  const cup = new THREE.Group(); G.add(cup); cup.name = "cup";
  const stm = steam(cup, new Vec(0, 0.17, 0), c.seed, 9);
  if (glassV) {
    const gm = mesh(new THREE.CylinderGeometry(0.1, 0.08, 0.24, 20, 1, true), new THREE.MeshToonMaterial({ color: "#d8f0f8", transparent: true, opacity: 0.35, side: THREE.DoubleSide }), 0, 0.12, 0); cup.add(gm);
    cy(cup, 0.08, 0.012, "#cfe7ee", 0, 0.006, 0, 0); cy(cup, 0.092, 0.19, th.liquid, 0, 0.1, 0, 0.004, 0.081);
    cy(cup, 0.0905, 0.03, th.mat, 0, 0.075, 0, 0.004, 0.0905);
    const straw = bx(cup, 0.012, 0.3, 0.012, th.accent2, 0.045, 0.16, -0.03, 0.002); straw.rotation.z = -0.12; straw.name = "straw";
    if (sub === "stir") straw.visible = false;      // Dec 11 (hands2j: three glass inserts, one object 0.312 m): a stirred glass has the spoon in it, no straw, so its object is 24 cm tall, another picture than the straw glass
    if (sub === "straw") { straw.position.y += 0.05; straw.rotation.z = -0.3; }      // the straw pulled up and tipped toward the viewer: a straw sip close-up (36 cm tall)
    const sl = cy(cup, 0.065, 0.012, "#f7e66a", 0.0, 0.248, 0.0, 0.004); sl.rotation.x = 0.35; sl.position.set(0.075, 0.245, 0.0);       // a lemon slice on the rim
  } else {
    const m = mugModel(th); cup.add(m.g); m.liq.scale.y = 0.108; m.liq.position.y = 0.012 + 0.054;
    (m.lm as THREE.MeshToonMaterial).color.set(vv === "mug" ? th.liquid : "#b0702a");
  }
  if (noSauc || sub === "sip" || sub === "hold" || sub === "wrap") sauc.visible = false;      // Dec 10: "sip" / "hold" show the cup alone in both hands (no saucer): another object than the lifted cup on its saucer; a mug / glass never has one
  const bag = sub === "dunk" ? teabag(th, true, RIGS.has(hero) ? 0.2 : 0.08) : null; if (bag) { bag.name = "teabag"; G.add(bag); }
  const spoon = sub === "stir" ? spoonModel() : null; if (spoon) { spoon.name = "spoon"; G.add(spoon); }
  const base = new Vec(0, TY + 0.014, 0.6);
  return (t) => {
    const a = seg(t, 0.0, 0.7), ang = (ins ? 0.3 : 0.9) * (1 - a) + yaw0 + (sub === "lift" ? 0 : 0.0);
    let lift = 0;
    if (sub === "lift") lift = 0.13 * seg(t, 0.05, 0.6); else if (sub === "sip") lift = 0.16 * seg(t, 0.05, 0.7);
    const pos = new Vec(base.x + (ins ? 0.1 : 0.2) * (1 - a), base.y + lift + 0.06 * (1 - a), base.z);
    sauc.position.set(base.x + (ins ? 0.1 : 0.2) * (1 - a), TY + 0.06 * (1 - a), 0.6); sauc.rotation.y = ang;
    cup.position.set(pos.x, pos.y - 0.014 + 0.014, pos.z); cup.rotation.y = ang; cup.position.y = pos.y;
    if (!glassV) stm(t, sub === "wrap" ? 1.6 * seg(t, 0.2, 0.7) : seg(t, 0.4, 0.9));
    const rot = (x: number, y: number, z: number) => new Vec(x * Math.cos(ang) + z * Math.sin(ang), y, -x * Math.sin(ang) + z * Math.cos(ang));
    const hnd = glassV ? rot(0.112, 0.09, 0) : rot(0.125, 0.09, 0), rim = rot(-0.15, 0.02, 0);
    if (sub === "lift" && noSauc) lift = 0.13 * seg(t, 0.05, 0.6);
    if (sub === "lift" && !noSauc) {      // left hand: the saucer's rim; right hand: the cup's handle (the cup rises with it)
      twoHands(hero, W(c, sauc.position.x + rim.x, TY + 0.03, sauc.position.z + rim.z), W(c, cup.position.x + hnd.x, cup.position.y + hnd.y, cup.position.z + hnd.z));
    } else if (sub === "wrap") {      // Dec 11: both hands wrapped round the steaming mug / cup (a palm on each side), the cup stays on the table
      twoHands(hero, W(c, cup.position.x - 0.115, cup.position.y + 0.06, cup.position.z + 0.01), W(c, cup.position.x + 0.115, cup.position.y + 0.06, cup.position.z + 0.01));
    } else if (sub === "straw") {      // Dec 11: one hand holds the glass, the other pinches the raised straw
      twoHands(hero, W(c, cup.position.x - 0.115, cup.position.y + 0.08, cup.position.z + 0.02), W(c, cup.position.x + 0.07, cup.position.y + 0.31, cup.position.z - 0.02));
    } else if (sub === "sip" || sub === "hold" || sub === "lift") {      // one hand round the cup's side, the other on its handle: it is raised (sip) or held where it stands (hold)
      twoHands(hero, W(c, cup.position.x - 0.115, cup.position.y + 0.07, cup.position.z + 0.02), W(c, cup.position.x + hnd.x, cup.position.y + hnd.y, cup.position.z + hnd.z));
    } else if (sub === "dunk") {
      const d = 0.5 + 0.5 * Math.sin(t * 5.5), by = TY + 0.14 + 0.07 * (1 - d) + 0.05 * (1 - seg(t, 0.0, 0.5)), bp = new Vec(cup.position.x - 0.005, by, cup.position.z);
      bag!.position.copy(bp); bag!.rotation.z = 0.05 * Math.sin(t * 3);
      const gripTop = new Vec(bp.x + 0.02, bp.y + (RIGS.has(hero) ? 0.27 : 0.15), bp.z);
      twoHands(hero, W(c, cup.position.x - 0.14, TY + 0.09, cup.position.z + 0.02), W(c, gripTop.x + 0.01, gripTop.y, gripTop.z + 0.02));
    } else {
      const ph = t * 7, r0 = 0.022, sp = new Vec(cup.position.x + r0 * Math.cos(ph), TY + 0.0105, cup.position.z + r0 * Math.sin(ph));   // Dec 10 (all 3 reels, unsupported shot 2: the spoon hung 7 cm over the table): the bowl rests on the cup floor (under the opaque tea), the hand only moves the handle
      spoon!.position.copy(sp); spoon!.rotation.set(0.35 * Math.sin(ph), 0, -0.35 * Math.cos(ph));
      const top = new Vec(sp.x + 0.15 * Math.sin(spoon!.rotation.z) * -1, sp.y + 0.15 * Math.cos(0.35), sp.z + 0.05 * Math.sin(ph));   // the hand grips the handle just over the cup rim (a fixed-length forearm cannot reach the very top)
      twoHands(hero, W(c, cup.position.x - 0.14, TY + 0.09, cup.position.z + 0.02), W(c, top.x + 0.01, top.y - 0.01, top.z + 0.02));
    }
  };
};

/** stack: one hand moves items from a pile, the other steadies the growing stack */
const stack: Body = (c, th, G, hero) => {
  const N = 7, h = itemH(th), pile = new Vec(0.2, TY + 0.012, 0.6), at = new Vec(-0.1, TY + 0.012, 0.58);
  // Dec 12 (H22, grilledcheese227 obj_small 7.6 / 4.4 / 3.7%: the object's box grew from the 4-slice pile to pile + stack while the shot ran, so no distance fitted both): the pile AND the stacking spot sit on ONE serving board in the brand's colours; the box is the board from the first frame (the fit judges one constant frame, the board is a brand-coloured thing) and the pieces rest on it (unsupported: a slice 1.3 cm over the table was 4 cm up once scaled)
  { const bd = bx(G, 0.58, 0.012, 0.36, th.accent, 0.05, TY + 0.006, 0.6, 0.006); bd.name = "board"; const bi = bx(G, 0.52, 0.0125, 0.3, pmat(((th.seed >> 3) % 2) ? 0 : 3, mixc(th.accent, "#ffffff", 0.6), "#fbf9f1"), 0.05, TY + 0.006, 0.6, 0); bi.name = "board"; }
  const pcs: THREE.Object3D[] = [], starts: number[] = [];
  for (let i = 0; i < N; i++) { const it = item(th, i); G.add(it); pcs.push(it); starts.push(0.2 + i * 0.27); }
  for (let i = 0; i < 4; i++) { const it = item(th, i + 3); it.position.set(pile.x + (i % 2) * 0.01, pile.y + h / 2 + h * i, pile.z); G.add(it); }
  const spk = sparks(G, new Vec(at.x, TY + 0.2, 0.58), 9, c.seed);
  return (t) => {
    let hand = new Vec(pile.x, TY + 0.2, 0.7);
    pcs.forEach((p, i) => { const u = (t - starts[i]) / 0.27, y = at.y + h * i + h / 2 + (i % 2 ? 0.004 : 0);
      if (u <= 0) { p.position.set(pile.x, TY + 0.02 + h * 3 + 0.02, pile.z); p.visible = false; return; }
      p.visible = true; const k = sm(u), arc = Math.sin(cl(u) * PI) * (RIGS.has(hero) ? 0.07 : 0.16);   // H38 (toast265 shot 14, forearm_long 1.74 x at the arc's top, every insert camera): in a close-up the carrying hand rides a low arc, so its fixed-length arm stays near the frame edge it comes in through
      p.position.set(mix(pile.x, at.x + (i % 3 - 1) * 0.004, k), mix(TY + 0.07, y, k) + arc, mix(pile.z, at.z, k)); p.rotation.y = (1 - k) * 0.7 + (i % 3 - 1) * 0.04;
      if (u > 0 && u < 1.6) hand = new Vec(p.position.x, p.position.y + (RIGS.has(hero) ? 0.05 : 0.08), p.position.z + 0.06); });
    const done = t > starts[N - 1] + 0.3; if (done) hand = new Vec(pile.x - 0.04, TY + (RIGS.has(hero) ? 0.12 : 0.2), 0.75);
    const topY = at.y + h * Math.min(N, Math.max(0, Math.floor((t - 0.2) / 0.27) + 1));
    if (!done) hand.y = Math.max(hand.y, topY + (RIGS.has(hero) ? 0.07 : 0.1));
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
  
  const lt = badge(th, 0.06, false); lt.position.set(0.1, 0.04, 0.122); term.add(lt); const lt2 = label(th.name.toUpperCase().slice(0, 10), 0.14, 0.03, "#2b2d38", th.accent, 54); lt2.position.set(-0.03, 0.04, 0.122); term.add(lt2);   // the brand name, small, on the terminal front
  const card = new THREE.Group(); G.add(card); 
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

/** a folded paper plane: keel + two swept wings (white, one accent stripe); nose along +z */
const paperPlane = (th: Required<HTheme>): THREE.Group => {
  const g = new THREE.Group();
  for (const sx of [-1, 1]) { const w = bx(g, 0.13, 0.004, 0.26, sheetMat(th, 1), sx * 0.065, 0.012, 0, 0.004); w.rotation.z = sx * -0.28; const st = bx(g, 0.03, 0.005, 0.2, th.accent, sx * 0.13, 0.03, 0, 0); st.rotation.z = sx * -0.28; }   // Dec 12 (H22): printed wings (paperplane226 product_generic 8: white wings were 60% of the object)
  bx(g, 0.012, 0.045, 0.26, th.accent2, 0, -0.008, 0, 0.003);
  const nose = bx(g, 0.03, 0.012, 0.05, th.accent, 0, 0.012, 0.15, 0); nose.rotation.y = 0.0;
  return g;
};

/** fold: a sheet is folded in half, the top corners fold in, a finger presses the edges flat, the sheet becomes a paper plane that the hand lifts */
const fold: Body = (c, th, G, hero) => {
  const P = new Vec(0.0, TY, 0.6), HW = 0.17;
  const base = bx(G, HW, 0.006, 0.3, sheetMat(th, 0), P.x - HW / 2, TY + 0.006, P.z, 0.006);
  // Dec 12 (H23, paperplane226 product_generic 3: a cream sheet on a cream / stripe table read as 2 colours, one flat face > 50%): origami paper is two-sided: the folded-over half and the corner flaps are the brand's colour side, the lower half carries a printed header band and a margin stripe (>= 3 colours, no colour over half the sheet at any step of the fold)
  bx(G, HW * 0.92, 0.0012, 0.045, th.accent, P.x - HW / 2, TY + 0.0096, P.z - 0.115, 0.002); bx(G, 0.012, 0.0012, 0.2, th.accent2, P.x - HW + 0.02, TY + 0.0096, P.z + 0.02, 0.002);
  const hinge = new THREE.Group(); hinge.position.set(P.x, TY + 0.009, P.z); G.add(hinge); bx(hinge, HW, 0.006, 0.3, mixc(th.accent2, "#ffffff", 0.35), HW / 2, 0, 0, 0.006); flatBadge(hinge, th, 0.07, 0.0034, HW / 2, 0.08);
  const crease = bx(G, 0.006, 0.004, 0.3, th.accent, P.x, TY + 0.013, P.z, 0); crease.visible = false;
  const flaps = [-1, 1].map((sx) => { const f = new THREE.Group(); f.position.set(P.x + sx * 0.045, TY + 0.016, P.z - 0.15); G.add(f); const b = bx(f, 0.085, 0.004, 0.11, th.accent, 0, 0, 0.055, 0.004); b.rotation.y = sx * 0.4; return f; });
  const plane = paperPlane(th); G.add(plane); plane.visible = false;
  return (t) => {
    const a = PI * 0.98 * seg(t, 0.2, 0.8);
    hinge.rotation.z = a; hinge.position.y = TY + 0.009 + 0.004 * Math.sin(a);
    crease.visible = t > 0.8 && t < 2.3;
    flaps.forEach((f, i) => { f.rotation.x = -PI * 0.97 * seg(t, 0.95 + i * 0.12, 1.4 + i * 0.12); });
    const form = seg(t, 2.1, 2.5), lift = seg(t, 2.7, 3.2) * (RIGS.has(hero) ? 0.3 : 1);   // H22: an insert lifts the finished plane a hand's width (the object's box stays compact: obj_small on the fold inserts)
    base.visible = hinge.visible = flaps[0].visible = flaps[1].visible = t < 2.3; for (const f of flaps) f.visible = t < 2.3;
    plane.visible = t >= 2.3; plane.scale.setScalar(0.6 + 0.4 * form); plane.position.set(P.x - 0.02, TY + 0.03 + 0.2 * lift, P.z - 0.02 * (1 - lift)); plane.rotation.set(-0.5 * lift, 0.0, 0);
    const press = seg(t, 1.5, 2.0);
    const tip = t < 0.8 ? new Vec(P.x + HW * Math.cos(a), TY + 0.01 + HW * Math.sin(a), P.z + 0.14) : t < 1.5 ? new Vec(P.x + (t > 1.2 ? 0.05 : -0.05), TY + 0.06, P.z - 0.1) : t < 2.3 ? new Vec(P.x - 0.01, TY + 0.03, P.z + 0.14 - 0.28 * press) : new Vec(plane.position.x + 0.1, plane.position.y + 0.05, plane.position.z);
    twoHands(hero, W(c, P.x - 0.17, TY + 0.06, P.z + 0.12), W(c, tip.x + 0.04, tip.y + 0.07, tip.z));
  };
};

/** Dec 12 (H24, a new flat-paper topic: the fortune teller): the finished thing is NOT a plane. The sheet lies FLAT and keeps ONE compact footprint through every step (the plane fold stands a 17 cm hinge up and flies a plane: a 0.34 x 0.43 x 0.14 m box that only a few steep cameras can frame):
 *  the four corners fold into the centre (each flap is a real triangle hinged on the crease between two side midpoints, so the sheet is a diamond + four flaps), the sheet turns over (squashed flat, not stood on edge), the four corners fold in again, and the square pops up into a four-pocket teller the hands hold up.
 *  Colours: no flap, face or back is one flat colour over half the object (gate product_generic): flaps alternate brand colours, the back is four numbered quarters. */
const foldTeller: Body = (c, th, G, hero) => {
  const P = new Vec(0.0, TY, 0.6), S = 0.26, S2 = S * Math.SQRT1_2, S3 = S2 * Math.SQRT1_2, TH = 0.005, Y0 = TY + 0.0115, L = (s: number) => s * Math.SQRT1_2, HH = (s: number) => s * Math.SQRT1_2 / 2;
  const q4 = [th.accent, th.accent2, mixc(th.accent, "#ffffff", 0.55), "#4ea8de"], pale = [mixc(th.accent2, "#ffffff", 0.3), mixc(th.accent, "#ffffff", 0.3), mixc("#4ea8de", "#ffffff", 0.3), mixc(th.accent2, "#fff0c8", 0.3)];
  const back = canvasTex(256, 256, (g) => { for (let i = 0; i < 4; i++) { g.fillStyle = q4[i]; g.fillRect((i % 2) * 128, Math.floor(i / 2) * 128, 128, 128); g.fillStyle = "#10131c"; g.font = "900 78px Arial Black, Arial, sans-serif"; g.textAlign = "center"; g.textBaseline = "middle"; g.fillText(String(i + 1), (i % 2) * 128 + 64, Math.floor(i / 2) * 128 + 68, 110); } });
  const side = toonMat("#efe9d8"), face = pmat(((th.seed >> 1) % 2) ? 0 : 3, mixc(th.accent2, "#ffffff", 0.55), mixc(th.accent, "#ffffff", 0.3)), bk = new THREE.MeshBasicMaterial({ map: back, toneMapped: false });
  const slab = (par: THREE.Object3D, s: number, top: THREE.Material, rot: number) => { const m = mesh(new THREE.BoxGeometry(s, TH, s), [side, side, top, side, side, side] as unknown as THREE.Material, 0, 0, 0); m.rotation.y = rot; outline(m, 0.004); par.add(m); return m; };
  // one set of four corner flaps of a square of side s (rotY = 0: axis-aligned, corners on the diagonals): a right triangle hinged on the crease between two side midpoints; folding swings its corner to the centre
  const flapSet = (par: THREE.Object3D, s: number, rotY: number, tops: string[], unders: string[]) => {
    const out: THREE.Group[] = [];
    for (let k = 0; k < 4; k++) {
      // the hinge turns about the crease (a world axis, set by quaternion: the pivot has NO yaw, the triangle's yaw is baked into its geometry, so the unfolded flap's world box is its true box (a yawed pivot inflated the measured footprint 0.26 -> 0.40 m))
      const piv = new THREE.Group(), a = rotY + k * PI / 2 + PI / 4, d = s / 4 * Math.SQRT2;
      piv.position.set(Math.cos(a) * d, TH / 2 + 0.0006, -Math.sin(a) * d); piv.userData.ax = new Vec(-Math.sin(a), 0, -Math.cos(a)); par.add(piv);
      const sh = new THREE.Shape(); sh.moveTo(-L(s) / 2, 0); sh.lineTo(L(s) / 2, 0); sh.lineTo(0, HH(s)); sh.closePath();
      const mk = (col: string, dy: number) => { const geo = new THREE.ExtrudeGeometry(sh, { depth: 0.0035, bevelEnabled: false }); geo.rotateX(PI / 2); geo.rotateY(a + PI / 2); const m = mesh(geo, toonMat(col), 0, dy, 0); outline(m, 0.003); piv.add(m); };
      mk(tops[k], 0.00215); mk(unders[k], -0.0004); out.push(piv);
    }
    return out;
  };
  const L1 = new THREE.Group(); L1.position.set(P.x, Y0, P.z); G.add(L1);
  slab(L1, S2, face, PI / 4); flatBadge(L1, th, 0.06, TH / 2 + 0.0008, 0, 0);
  const f1 = flapSet(L1, S, 0, pale, [th.accent2, th.accent, mixc(th.accent, "#ffffff", 0.55), "#4ea8de"]);
  const L2 = new THREE.Group(); L2.position.set(P.x, Y0, P.z); G.add(L2); L2.visible = false;
  slab(L2, S3, bk, 0);
  const f2 = flapSet(L2, S2, PI / 4, q4, pale);
  const teller = new THREE.Group(); G.add(teller); teller.visible = false;
  for (let j = 0; j < 4; j++) { const pk = new THREE.Group(); pk.rotation.y = j * PI / 2 + PI / 4; teller.add(pk); const w = bx(pk, S3 * 0.9, 0.08, 0.012, q4[j], 0, 0.04, S3 * 0.3, 0.003); w.rotation.x = -0.3; bx(pk, S3 * 0.5, 0.05, 0.008, pale[j], 0, 0.035, S3 * 0.18, 0.002).rotation.x = -0.3; }
  bx(teller, 0.012, 0.07, 0.012, "#10131c", 0, 0.035, 0, 0.002);
  return (t) => {
    const a = (i: number) => seg(t, 0.25 + i * 0.13, 0.75 + i * 0.13), b = (i: number) => seg(t, 1.8 + i * 0.12, 2.3 + i * 0.12), tr = seg(t, 1.05, 1.6);
    f1.forEach((p, i) => p.quaternion.setFromAxisAngle(p.userData.ax, -PI * 0.995 * a(i))); f2.forEach((p, i) => p.quaternion.setFromAxisAngle(p.userData.ax, -PI * 0.995 * b(i)));
    const flip = tr > 0.5 || t >= 1.6, sq = 0.55 + 0.45 * Math.abs(Math.cos(PI * tr));   // turned over = tilted toward the lens and squashed to about half through the middle (never stood on its edge, never a line: an insert sampled mid-turn still shows the sheet), the back (numbered quarters) comes up
    L1.visible = !flip && t < 2.75; L2.visible = flip && t < 2.75; const cur = flip ? L2 : L1, grow = seg(t, 2.0, 2.6); cur.scale.set(1 + 0.7 * grow, 1 + 0.7 * grow, (1 + 0.7 * grow) * sq); cur.position.y = Y0 + 0.04 * Math.sin(PI * tr) + 0.05 * grow;   // the folded square is held up toward the lens as it gets smaller (a sheet that halves its size at every fold would fall under the 15% object rule in the late phases)
    const form = seg(t, 2.75, 3.15), lift = seg(t, 3.1, 3.5) * (RIGS.has(hero) ? 0.35 : 1);
    teller.visible = t >= 2.75; teller.scale.setScalar(0.9 + 0.5 * form); teller.position.set(P.x, TY + 0.009 + 0.16 * lift, P.z - 0.02 * (1 - lift)); teller.rotation.set(-0.35 * lift, 0.5 * form, 0);
    const lh = W(c, P.x - 0.17, TY + 0.05 + 0.05 * Math.sin(PI * tr), P.z + 0.1);
    const ring = t < 1.05 ? Math.max(0, Math.min(3, Math.floor((t - 0.2) / 0.13))) : t < 1.6 ? 1 : Math.max(0, Math.min(3, Math.floor((t - 1.8) / 0.12)));
    const ang = PI / 4 + ring * PI / 2 + (t >= 1.6 ? PI / 4 : 0), rad = (t < 1.6 ? S2 : S3) * 0.55;
    const tip = t < 2.75 ? new Vec(P.x + Math.cos(ang) * rad, TY + 0.05 + 0.05 * Math.sin(PI * tr), P.z - Math.sin(ang) * rad) : new Vec(teller.position.x + 0.1, teller.position.y + 0.07, teller.position.z);
    twoHands(hero, lh, W(c, tip.x + 0.03, tip.y + 0.04, tip.z));
  };
};
const foldAny: Body = (c, th, G, hero) => (/fortune|cootie|catcher/.test((th.topic || "").toLowerCase()) ? foldTeller(c, th, G, hero) : fold(c, th, G, hero));   // the folded thing follows the topic (a plane reel keeps the plane, a fortune-teller reel folds a fortune teller)

const FLY0 = new Vec(0.15, TY + 0.36, 0.5), LAND_FAR = new Vec(3.3, 0.04, 1.1), LAND_NEAR = new Vec(1.15, 0.05, 0.62), T_REL = 1.0, T_LAND_FAR = 2.7;
// Dec 12 (H22, paperplane226: the near-wide result shows him at >= 25% of the frame, so the picture holds only ~1 m of flight beside him; the old 3.3 m flight left the frame and result_invisible / unsupported fired): a RESULT shot flies the plane a short arc to a landing beside him, paced over the seconds the shot really shows (arg.dur); the old long flight stays for an insert's looped wind-up
const flightPath = (land: THREE.Vector3) => (u: number): THREE.Vector3 => new Vec(mix(FLY0.x, land.x, u), mix(FLY0.y, land.y, Math.pow(u, 1.7)) + 0.45 * Math.sin(u * PI) * (1 - u * 0.5), mix(FLY0.z, land.z, u) + 0.08 * Math.sin(u * 9) * (1 - u));
/** throw: the hand picks the folded plane, winds up and releases it; the plane flies across the room along a trail and lands far away beside a tape measure */
const thr: Body = (c, th, G, hero) => {
  const ins = RIGS.has(hero);   // an insert only ever shows the pick-up and wind-up (looped); the release and flight are the wide result shot's
  const LAND = ins ? LAND_FAR : LAND_NEAR, flightAt = flightPath(LAND), shotDur = Number((c.arg as { dur?: number } | undefined)?.dur) || 1.0;
  const T_LAND = ins ? T_LAND_FAR : T_REL + Math.min(2.4, Math.max(1.1, shotDur + 0.35));
  const plane = paperPlane(th); G.add(plane);
  const trail = Array.from({ length: 18 }, () => { const m = mesh(new THREE.SphereGeometry(0.018, 8, 6), new THREE.MeshBasicMaterial({ color: th.accent2, toneMapped: false }), 0, 0, 0); m.castShadow = false; m.visible = false; G.add(m); return m; });
  const tape = new THREE.Group(); G.add(tape); const tl = LAND.x - HERO_X0;
  const band = bx(tape, 1, 0.004, 0.06, "#ffd23f", 0.5, 0, 0, 0.004); for (let i = 0; i <= 8; i++) bx(tape, 0.012, 0.006, 0.07, "#22252e", i / 8, 0, 0, 0);
  tape.position.set(HERO_X0, 0.012, LAND.z + 0.02); tape.scale.set(0.001, 1, 1); band.castShadow = false;
  const flag = th.num ? label(th.num, 0.5, 0.22, th.accent2, "#10131c", 150) : label("FAR", 0.4, 0.2, th.accent2, "#10131c", 150); flag.position.set(LAND.x, 0.35, LAND.z); G.add(flag); flag.visible = false;
  [tape, flag, ...trail].forEach((o) => o.traverse((q) => { q.userData.noBox = true; }));   // the flight trail, tape measure and flag are the RESULT shot's business: the insert's size/visibility rule is about the plane in the hand
  const wind = new Vec(0.0, 0, 0);
  const glide = ins && (c.arg as { sub?: string } | undefined)?.sub === "glide";   // Dec 12 (H23): a second kind of throw insert, the plane ALONE in motion: released from the fingers it glides a short arc over the table and settles (the wind-up insert only loops the pick-up; the wide result shows the long flight)
  return (t0) => {
    if (glide) {
      const tg = t0 % 1.8, rel = seg(tg, 0.35, 1.35), p0 = new Vec(0.0, TY + 0.09, 0.6);
      const gv = Math.round(Number((c.arg as { yaw?: number } | undefined)?.yaw || 0) / 2.1) % 3, pg = new Vec(p0.x + (0.12 + 0.05 * gv) * rel, TY + 0.012 + 0.12 * (1 - rel) + (0.10 + 0.045 * gv) * Math.sin(rel * PI), p0.z - 0.06 * rel);      // (gv: the 2nd / 3rd glide of a reel travels farther and arcs higher: another extent, no repeated object)   // a short HIGH arc (H23: a long low glide was a 7-10% sliver, obj_small): the plane stays compact and above the fingers
      const pos = tg < 0.35 ? p0.clone().add(new Vec(0, 0.03, 0.02)) : pg;
      plane.position.copy(pos); plane.scale.setScalar(1.5); plane.rotation.set(-0.15 * (1 - rel), PI / 2, 0); plane.userData.noSupport = tg >= 0.35 && rel < 0.98;
      trail.forEach((m) => { m.visible = false; }); tape.visible = false; flag.visible = false;
      const hg = tg < 0.35 ? p0 : pg.clone().add(new Vec(-0.08, -0.05, 0.05));
      twoHands(hero, W(c, -0.25, TY + 0.06, 0.45), W(c, hg.x + 0.05, hg.y + 0.05, hg.z + 0.04));
      return;
    }
    const t = ins ? (t0 % 1.0) : t0;
    const u = cl((t - T_REL) / (T_LAND - T_REL)), held = t < T_REL, tr = seg(t, T_LAND, T_LAND + 0.5);
    const pickU = seg(t, 0.0, 0.5), wind0 = seg(t, 0.5, 0.95);
    let hand = held ? lerpV(lerpV(new Vec(0.0, TY + 0.03, 0.6), new Vec(0.05, TY + 0.28, 0.45), pickU), new Vec(-0.2, TY + 0.4, 0.3), wind0) : lerpV(new Vec(0.15, TY + 0.36, 0.5), new Vec(0.35, TY + 0.4, 0.55), seg(t, T_REL, T_REL + 0.25));
    if (ins) { const b0 = new Vec(0.0, TY + 0.03, 0.6); hand = b0.clone().add(hand.clone().sub(b0).multiplyScalar(0.3)); hand.y = Math.max(hand.y, TY + 0.03); }   // the insert keeps the wind-up small and low, over the table (H22, paperplane226 obj_small 6-10% on every throw insert: a 0.4 m wind-up path made the fit frame 0.7 m for a 0.26 m plane)
    const pos = held ? hand.clone().add(new Vec(0, 0.03, 0.02)) : flightAt(u);
    const ahead = flightAt(Math.min(1, u + 0.03)); plane.position.copy(pos); plane.userData.noSupport = !held && u < 0.995;   // a plane in flight is held by nothing: probe.ts unsupported skips it until it lands (it is held in the hand before the release and rests on the floor after)
    plane.rotation.set(held ? -0.2 : Math.atan2(pos.y - ahead.y, 0.3) * 0.6, held ? 0 : Math.atan2(ahead.x - pos.x, ahead.z - pos.z) * 0.0 + PI / 2 - 0.0, 0);
    trail.forEach((m, i) => { const ui = u - (i + 1) * 0.045; m.visible = !held && ui > 0; if (m.visible) { m.position.copy(flightAt(ui)); m.scale.setScalar(Math.max(0.2, 1 - i / trail.length)); } });
    tape.scale.x = Math.max(0.001, tl * tr); tape.visible = t > T_LAND; flag.visible = t > T_LAND + 0.4; flag.scale.setScalar(Math.max(0.01, seg(t, T_LAND + 0.4, T_LAND + 0.8)));
    twoHands(hero, W(c, -0.25, TY + 0.06, 0.45), W(c, hand.x + 0.05, hand.y + 0.05, hand.z + 0.04));
    void wind;
  };
};

/** blend (Dec 12, H22: a smoothie is blended, not poured): a blender with the brand's badge on its base, a clear jar of fruit and liquid, a lid. One hand holds the lid down, the other presses the power button; the fruit swirls and the jar fills with the smooth drink */
const blender = (th: Required<HTheme>): { g: THREE.Group; jar: THREE.Group; lid: THREE.Group; liq: THREE.Mesh; fruit: THREE.Mesh[]; btn: THREE.Mesh } => {
  const g = new THREE.Group(), BASE = "#2b2d38";
  cy(g, 0.13, 0.12, BASE, 0, 0.06, 0, 0.01, 0.115);                                                  // the motor base: wider at the bottom
  cy(g, 0.133, 0.03, th.accent, 0, 0.06, 0, 0, 0.1185);                                              // a brand-colour ring round it
  for (const sz of [-1, 1]) { const b = badge(th, 0.07, false); b.position.set(0, 0.07, sz * 0.127); b.rotation.y = sz > 0 ? 0 : PI; b.castShadow = false; g.add(b); }
  const btn = bx(g, 0.04, 0.02, 0.02, th.accent2, 0.05, 0.1, 0.108, 0.004);                          // the power button, on the front of the base
  bx(g, 0.03, 0.014, 0.018, "#cdd1de", -0.015, 0.1, 0.112, 0.003);
  const jar = new THREE.Group(); jar.position.y = 0.12; g.add(jar);
  const glass = mesh(new THREE.CylinderGeometry(0.1, 0.075, 0.3, 20, 1, true), new THREE.MeshToonMaterial({ color: "#d8f0f8", transparent: true, opacity: 0.35, side: THREE.DoubleSide }), 0, 0.15, 0); jar.add(glass);
  cy(jar, 0.075, 0.015, "#cfe7ee", 0, 0.0075, 0, 0);
  const liq = cy(jar, 0.0795, 0.2, th.liquid, 0, 0.1, 0, 0.004, 0.0925); liq.name = "liquid";           // the drink inside the jar (clear glass: the liquid, fruit and lid are the object's colours)
  const fruit: THREE.Mesh[] = [th.accent2, "#ffd23f", "#7ac74f", "#e0607e", "#ffffff"].map((col, i) => { const m = mesh(new THREE.SphereGeometry(0.026, 10, 8), toonMat(col), 0, 0.1, 0); m.userData.fruit = i; jar.add(m); return m; });
  const lid = new THREE.Group(); jar.add(lid); lid.position.y = 0.3; cy(lid, 0.1, 0.035, th.accent, 0, 0.0175, 0, 0.006, 0.104); cy(lid, 0.032, 0.035, th.mat, 0, 0.05, 0, 0.004);
  return { g, jar, lid, liq, fruit, btn };
};
const blend: Body = (c, th, G, hero) => {
  const B = new Vec(0.0, TY, 0.6), bl = blender(th); bl.g.position.copy(B); G.add(bl.g);
  const smooth = new THREE.Color(th.liquid), chunky = new THREE.Color(mixc(th.liquid, "#ffffff", 0.35));
  return (t) => {
    // Dec 12 (H24, smoothie231 shot 12 "same object" as shot 11: two blend inserts of one line measured the SAME jar, 0.494 m x 0.28 m, because the lid sat down at 0.5 s and nothing changed the object's extent after it): the lid is held up while the fruit goes in (0-0.9 s), comes down and runs (1.3-2.2 s), and lifts off again for the finished drink (2.2-2.6 s): inserts at the three phases of the act (pipeline/hands.py INS_PHASE) show three different heights
    const lidUp = 0.26 * (1 - seg(t, 0.9, 1.3)) + 0.18 * seg(t, 1.9, 2.4), press = Math.sin(cl((t - 1.3) / 0.35) * PI), sw = Math.max(0, t - 1.4);
    bl.lid.position.y = 0.3 + lidUp; bl.btn.position.y = 0.1 - 0.012 * (t > 1.3 && t < 1.65 ? press : 0);
    const mixd = seg(t, 1.4, 3.0);      // the fruit is chopped smaller and smaller, the drink goes smooth
    bl.fruit.forEach((f, i) => { const a = sw * (9 + i * 1.3) + i * 1.26, r = 0.072 + 0.012 * (i % 2); f.position.set(Math.cos(a) * r, 0.07 + 0.07 * ((i * 0.37 + sw * 0.4) % 1), Math.sin(a) * r); f.scale.setScalar(Math.max(0.12, 1 - 0.88 * mixd)); });
    (bl.liq.material as THREE.MeshToonMaterial).color.copy(chunky).lerp(smooth, mixd); bl.liq.scale.y = 0.85 + 0.15 * seg(t, 0.0, 0.5);
    const lidHand = new Vec(B.x - 0.01, TY + 0.12 + 0.3 + lidUp + 0.045, B.z), btnHand = new Vec(B.x + 0.05, TY + 0.1 + (t < 1.65 ? 0.07 * (1 - press) : 0), B.z + 0.115);   // one hand inside the lid's box (pressing it down), the other ON the button and staying there while it runs
    twoHands(hero, W(c, lidHand.x, lidHand.y, lidHand.z), W(c, btnHand.x, btnHand.y, btnHand.z));
  };
};

/** cook: a skillet with a sandwich (bread, cheese, bread), butter sizzles, steam rises, the spatula flips it, it comes out golden with cheese oozing */
const cook: Body = (c, th, G, hero) => {
  const P = new Vec(0.0, TY, 0.6), pan = new THREE.Group(); pan.position.copy(P); G.add(pan);
  cy(pan, 0.2, 0.04, "#2c2f38", 0, 0.02, 0, 0.01); cy(pan, 0.17, 0.012, "#3b3f4b", 0, 0.036, 0, 0); bx(pan, 0.22, 0.02, 0.04, "#2c2f38", 0.3, 0.03, 0, 0.006);
  const butter = cy(pan, 0.1, 0.004, "#ffe27a", 0, 0.044, 0, 0); butter.visible = false;
  const sw = new THREE.Group(); pan.add(sw);
  const b1 = bx(sw, 0.2, 0.03, 0.2, "#e8b868", 0, 0, 0, 0.007), ch = bx(sw, 0.21, 0.014, 0.21, "#ffc933", 0, 0.022, 0, 0.004), b2 = bx(sw, 0.2, 0.03, 0.2, "#f1d49a", 0, 0.046, 0, 0.007);
  const oozeL = bx(sw, 0.05, 0.012, 0.16, "#ffc933", 0.115, 0.022, 0, 0); oozeL.visible = false;
  const steam = Array.from({ length: 6 }, (_, i) => { const m = mesh(new THREE.SphereGeometry(0.03, 8, 6), new THREE.MeshBasicMaterial({ color: "#ffffff", transparent: true, opacity: 0.6, toneMapped: false }), 0, 0, 0); m.castShadow = false; m.visible = false; pan.add(m); m.userData.noBox = true; return m; });
  const spat = new THREE.Group(); G.add(spat); bx(spat, 0.1, 0.006, 0.12, "#c9ccd6", 0, 0, 0.06, 0.004); cy(spat, 0.01, 0.2, "#7a4b22", 0, 0.01, 0.2, 0.003).rotation.x = PI / 2;
  const gold = new THREE.Color("#a8651f"), pale = new THREE.Color("#f1d49a");
  return (t) => {
    const drop = seg(t, 0.35, 1.0), flip = seg(t, 1.5, 2.1), fl = Math.sin(cl((t - 1.5) / 0.6) * PI);
    sw.position.set(0, mix(0.4, 0.07, drop) + fl * 0.22, 0); sw.rotation.x = flip * PI;
    butter.visible = t > 0.3; (b2.material as THREE.MeshToonMaterial).color.copy(pale).lerp(gold, seg(t, 1.0, 1.5) * 0.5 + seg(t, 2.2, 2.8) * 0.5);
    (b1.material as THREE.MeshToonMaterial).color.copy(pale).lerp(gold, seg(t, 2.2, 2.8) * 0.4 + seg(t, 1.0, 1.5) * 0.5);
    oozeL.visible = t > 2.3; steam.forEach((m, i) => { const q = ((t * 0.7 + i / 6) % 1); m.visible = t > 0.6; m.position.set(Math.sin(i * 2.1) * 0.06, 0.1 + q * 0.3, Math.cos(i * 1.7) * 0.06); m.scale.setScalar(0.5 + q); (m.material as THREE.MeshBasicMaterial).opacity = 0.55 * (1 - q); });
    const sp = lerpV(new Vec(P.x + 0.3, TY + 0.25, P.z + 0.2), new Vec(P.x + 0.02, TY + 0.1 + fl * 0.2, P.z + 0.1), seg(t, 1.3, 1.6)); sp.x += 0.25 * seg(t, 2.3, 2.7);
    spat.position.copy(sp); spat.rotation.x = -0.4 + fl * 0.3;
    twoHands(hero, W(c, P.x + 0.34, TY + 0.1, P.z), W(c, sp.x, sp.y + 0.12, sp.z + 0.2));
    void ch;
  };
};

/** decorate (Dec 12, H25, a NEW topic: "decorate a cupcake"; arg.sub): "frost" a piping bag in one hand swirls frosting onto the cupcake in four turns (the swirl rises layer by layer), "sprinkle" a shaker tipped over the finished swirl rains coloured sprinkles that stay where they land,
 *  "top" one hand lowers a cherry onto the tip of the swirl (sprinkles already on it). The other hand steadies the cupcake by its paper case. Generic: any small thing built up on a base; the model is the cupcake. */
const decorate: Body = (c, th, G, hero) => {
  const sub = subOf(c, "frost"), P = new Vec(0.0, TY, 0.6), cu = new THREE.Group(); cu.position.copy(P); G.add(cu);
  cy(cu, 0.066, 0.058, th.accent, 0, 0.029, 0, 0.006, 0.046);
  for (let k = 0; k < 6; k++) { const a = (k / 6) * PI * 2; bx(cu, 0.004, 0.05, 0.004, mixc(th.accent, "#ffffff", 0.35), Math.cos(a) * 0.056, 0.03, Math.sin(a) * 0.056, 0).rotation.y = -a; }
  cy(cu, 0.062, 0.03, "#d9a066", 0, 0.07, 0, 0.006, 0.062);
  const FR = "#e8467f", layers: THREE.Mesh[] = [];
  for (let i = 0; i < 4; i++) { const rb = 0.06 - i * 0.012; layers.push(cy(cu, rb - 0.01, 0.026, i % 2 ? mixc(FR, "#ffffff", 0.25) : FR, 0, 0.098 + i * 0.022, 0, 0.004, rb)); }
  const tip = cy(cu, 0.002, 0.03, FR, 0, 0.184, 0, 0.003, 0.014); layers.push(tip);
  const surf = (r: number) => 0.1 + Math.max(0, 0.06 - r) * 1.6;      // swirl surface height at radius r
  const spr: { m: THREE.Mesh; s: V3; e: V3; t: number }[] = []; const rnd = seeded(c.seed * 31 + 7), cols = ["#ff4d6d", "#ffd23f", "#2d9cdb", "#ffffff", "#6fcf6f"];
  for (let i = 0; i < 26; i++) { const a = rnd() * PI * 2, r = Math.sqrt(rnd()) * 0.044, m = bx(cu, 0.012, 0.005, 0.005, cols[i % cols.length], 0, 0, 0, 0); m.userData.noBox = true; m.visible = false; spr.push({ m, s: [Math.cos(a) * r * 0.5 + 0.04, 0.3 + rnd() * 0.1, Math.sin(a) * r * 0.5], e: [Math.cos(a) * r, surf(r) + 0.004, Math.sin(a) * r], t: 0.45 + rnd() * 1.5 }); }
  const bag = new THREE.Group(); G.add(bag); cy(bag, 0.026, 0.14, "#f4f1ea", 0, 0.07, 0, 0.005, 0.005); cy(bag, 0.0275, 0.02, FR, 0, 0.01, 0, 0, 0.008); bag.rotation.z = -0.5;
  const shk = new THREE.Group(); G.add(shk); cy(shk, 0.03, 0.085, "#2d6cdf", 0, 0.043, 0, 0.006); cy(shk, 0.032, 0.02, "#f4f1ea", 0, 0.095, 0, 0.004); for (let k = 0; k < 3; k++) cy(shk, 0.004, 0.004, "#2d6cdf", -0.012 + k * 0.012, 0.108, 0, 0);
  const cher = new THREE.Group(); G.add(cher); const cb = mesh(new THREE.SphereGeometry(0.02, 14, 10), toonMat("#d81e3a"), 0, 0.02, 0); outline(cb, 0.003); cher.add(cb); const st = bx(cher, 0.003, 0.03, 0.003, "#3f7d2a", 0.006, 0.048, 0, 0); st.rotation.z = -0.3;
  const spk = sparks(G, new Vec(P.x, TY + 0.24, P.z), 9, c.seed, th.accent2);
  return (t) => {
    const grow = sub === "frost" ? seg(t, 0.25, 2.3) : sub === "ring" ? 0.3 : 1;      // ring: the first coil only (two low layers); peak: the finished swirl
    layers.forEach((m, i) => { const q = cl(grow * layers.length - i); m.visible = q > 0.02; m.scale.set(0.3 + 0.7 * q, Math.max(0.05, q), 0.3 + 0.7 * q); m.position.y = (i < 4 ? 0.098 + i * 0.022 : 0.184) - (1 - Math.max(0.05, q)) * 0.013; });
    let hp: THREE.Vector3, lp = new Vec(P.x - 0.095, TY + 0.055, P.z + 0.03);
    bag.visible = sub === "frost" || sub === "ring" || sub === "peak"; bag.rotation.z = sub === "ring" ? -1.2 : -0.5; shk.visible = sub === "sprinkle"; cher.visible = sub === "top";
    if (sub === "frost") {
      const th_ = 1.0 + t * 7.5, tipP = new Vec(P.x + Math.cos(th_) * 0.03 * (1 - 0.6 * grow), TY + 0.11 + grow * 0.075, P.z + Math.sin(th_) * 0.03 * (1 - 0.6 * grow)), lift = seg(t, 2.3, 2.9);
      tipP.y += 0.06 * lift + 0.05 * (1 - seg(t, 0.0, 0.25)); bag.position.copy(tipP); hp = new Vec(tipP.x + 0.06, tipP.y + 0.1, tipP.z + 0.02);
    } else if (sub === "ring") {      // H26: the bag lies low and circles the base, laying the first coil (a low, wide picture: the swirl is two layers high)
      const a_ = 1.0 + t * 7.5, tipP = new Vec(P.x + Math.cos(a_) * 0.045, TY + 0.105 + 0.012 * Math.sin(t * 5), P.z + Math.sin(a_) * 0.045); bag.position.copy(tipP); hp = new Vec(tipP.x + 0.13, tipP.y + 0.05, tipP.z + 0.02);
    } else if (sub === "peak") {      // H26: the swirl is finished; the bag lifts away and pulls the tip up to a peak (a tall picture)
      const lf_ = seg(t, 0.2, 1.5), tipP = new Vec(P.x + 0.01 * Math.sin(t * 9) * (1 - lf_), TY + 0.186 + 0.09 * lf_, P.z); bag.position.copy(tipP); hp = new Vec(tipP.x + 0.06, tipP.y + 0.1, tipP.z + 0.02);
    } else if (sub === "sprinkle") {
      const sw = Math.sin(t * 14) * 0.012, tilt = seg(t, 0.1, 0.5);
      shk.position.set(P.x + 0.045 + sw, TY + 0.3, P.z); shk.rotation.z = 2.4 * tilt; hp = new Vec(P.x + 0.085 + sw, TY + 0.31, P.z);
      spr.forEach((s) => { const u = cl((t - s.t) / 0.45); s.m.visible = t > s.t - 0.05; s.m.position.set(mix(s.s[0], s.e[0], u), mix(s.s[1], s.e[1], u * u), mix(s.s[2], s.e[2], u)); s.m.rotation.y = u * 6; });
    } else {
      const d = seg(t, 0.3, 1.6), ch = lerpV(new Vec(P.x + 0.1, TY + 0.235, P.z + 0.04), new Vec(P.x, TY + 0.222, P.z), d); ch.y += 0.012 * Math.sin(cl((t - 0.3) / 1.3) * PI) * (1 - d);      // (H26: the cherry comes in low and level: the top step is a 29 cm picture at every frame, between the frosting (26 cm) and the sprinkles (33 cm), measured 31 / 34 / 38 cm when it dropped from 30 cm)
      cher.position.copy(ch); hp = new Vec(ch.x + 0.022, ch.y + 0.05, ch.z + 0.01);      // (H26, cupcake260 shot 13 unsupported: the hand 4.04 cm from the cherry, the gate holds 4.00: the fingers close on the stem)
      if (t > 1.7) spk(t - 1.7);
    }
    if (sub !== "frost" && sub !== "top") { /* sprinkles are placed above */ } else { spr.forEach((s) => { s.m.visible = sub === "top"; s.m.position.set(s.e[0], s.e[1], s.e[2]); }); }
    twoHands(hero, W(c, lp.x, lp.y, lp.z), W(c, hp.x, hp.y, hp.z));
  };
};

/** plant (Dec 12, H25, a NEW topic: "plant a seed in a pot"; arg.sub): "soil" a trowel carries soil from an open sack into the pot (the soil level rises with every scoop), "seed" a fingertip pair drops one seed into a hole in the soil,
 *  "pat" a flat hand pats the soil down over the seed, "sprout" a green shoot with two leaves grows out of the soil while one hand holds the pot. The other hand steadies the pot by its rim.
 *  H26 (more distinct steps per line, each with its own object extent): "fill" the trowel tips its load into the pot from high above (no sack: a tall, narrow picture), "pot" both hands lift the pot and tip it toward the lens (a tilted, taller one), "press" a tamper on a handle presses the soil flat (a tall, thin one).
 *  Only the "soil" step shows the sack (it is not part of the other steps' picture: the object box and the share of the frame are the pot's own). The work hand sits on the side of the pot AWAY from the lens, so it never covers the pot (probe: object_buried by a hand). */
const plant: Body = (c, th, G, hero) => {
  const sub = subOf(c, "soil"), P = new Vec(0.0, TY, 0.6), pot = new THREE.Group(); pot.position.copy(P); G.add(pot);
  { const pm = toonMat("#a8431f"); pm.side = THREE.DoubleSide; const body = mesh(new THREE.CylinderGeometry(0.072, 0.052, 0.1, 28, 1, true), pm, 0, 0.05, 0); outline(body, 0.004); pot.add(body); } { const rim = mesh(new THREE.TorusGeometry(0.078, 0.01, 8, 28), toonMat("#bd5a30"), 0, 0.108, 0); rim.rotation.x = PI / 2; outline(rim, 0.003); pot.add(rim); } cy(pot, 0.05, 0.004, "#8a3515", 0, 0.004, 0, 0);
  const soil = cy(pot, 0.07, 1, "#2a1a0f", 0, 0.05, 0, 0.003); soil.material = new THREE.MeshBasicMaterial({ color: "#3b2415", toneMapped: false }); const hole = cy(pot, 0.016, 0.003, "#120a05", 0, 0.1, 0, 0); const seed = mesh(new THREE.SphereGeometry(0.014, 10, 8), toonMat("#a86a2a"), 0, 0.1, 0); seed.scale.set(1, 0.6, 0.7); outline(seed, 0.002); pot.add(seed);
  const stem = cy(pot, 0.004, 1, "#4caf50", 0, 0.1, 0, 0.002); const lf = [-1, 1].map((s) => { const m = mesh(new THREE.SphereGeometry(0.03, 12, 8), toonMat(s < 0 ? "#5fcf5f" : "#43b043"), 0, 0.2, 0); m.scale.set(1, 0.18, 0.55); m.userData.s = s; outline(m, 0.002); pot.add(m); return m; });
  const sack = new THREE.Group(); sack.position.set(P.x + 0.24, TY, P.z - 0.02); G.add(sack); bx(sack, 0.13, 0.11, 0.09, "#b08b57", 0, 0.055, 0, 0.008); bx(sack, 0.12, 0.02, 0.08, "#2a1a0f", 0, 0.11, 0, 0.003); cy(sack, 0.03, 0.02, th.accent, 0, 0.06, 0.046, 0.002);
  const tw = new THREE.Group(); G.add(tw); bx(tw, 0.02, 0.02, 0.09, "#8a5a2b", 0, 0, 0.07, 0.003); const bl = bx(tw, 0.05, 0.008, 0.07, "#cfd4de", 0, 0.002, -0.01, 0.003); const load = bx(tw, 0.04, 0.012, 0.055, "#2a1a0f", 0, 0.012, -0.01, 0); const crumb = Array.from({ length: 6 }, (_, i) => { const m = bx(G, 0.008, 0.008, 0.008, "#2a1a0f", 0, 0, 0, 0); m.visible = false; m.userData.noBox = true; return m; });
  const spk = sparks(G, new Vec(P.x, TY + 0.25, P.z), 9, c.seed, th.accent2);
  const FULL = 0.088;
  const tamp = new THREE.Group(); G.add(tamp); cy(tamp, 0.012, 0.24, "#8a5a2b", 0, 0.15, 0, 0.003); cy(tamp, 0.05, 0.014, "#cfd4de", 0, 0.012, 0, 0.003); tamp.visible = false;
  const cp_ = (c.arg as { cam?: number[][] } | undefined)?.cam, sgn = cp_ && cp_[0] && cp_[0][2] > P.z + 0.05 ? -1 : 1;      // the lens stands in front of the pot (z beyond it): the hand works from behind it
  sack.visible = sub === "soil";
  return (t) => {
    let lvl = sub === "soil" || sub === "fill" ? 0.02 : sub === "pot" ? FULL * 0.5 : FULL, hp: THREE.Vector3 = new Vec(P.x + 0.14, TY + 0.2, P.z), lp = new Vec(P.x - 0.1, TY + 0.07, P.z + 0.02);
    tw.visible = sub === "soil" || sub === "fill"; seed.visible = sub === "seed" || sub === "pat"; hole.visible = sub === "seed"; stem.visible = lf[0].visible = lf[1].visible = sub === "sprout"; crumb.forEach((m) => (m.visible = false));
    pot.position.set(P.x, TY, P.z); pot.rotation.set(0, 0, 0);
    if (sub === "soil" || sub === "fill") {
      const hi = sub === "fill", cyc = 0.85, n = Math.floor(t / cyc), u = (t % cyc) / cyc, scoops = Math.min(3, n + (u > 0.55 ? 1 : 0)); lvl = 0.03 + (FULL - 0.03) * (scoops / 3);
      const sk = hi ? new Vec(P.x + 0.14, TY + 0.2, P.z - 0.02) : new Vec(sack.position.x - 0.02, TY + 0.125, sack.position.z), pp = new Vec(P.x + 0.03, hi ? TY + 0.25 : TY + 0.17, P.z), q = u < 0.4 ? seg(u, 0.0, 0.4) : u < 0.55 ? 1 : 1 - seg(u, 0.55, 1.0), pos = lerpV(sk, pp, q);
      pos.y += 0.04 * Math.sin(q * PI); tw.position.copy(pos); tw.rotation.z = 0; tw.rotation.x = u >= 0.4 && u < 0.6 ? -0.9 * Math.sin(cl((u - 0.4) / 0.2) * PI) : 0.12; tw.rotation.y = -0.3 * q + (sgn < 0 ? PI : 0); load.visible = u < 0.48 && n < 3;
      if (u > 0.42 && u < 0.6 && n < 3) crumb.forEach((m, i) => { const w = cl((u - 0.42 - i * 0.01) / 0.14); m.visible = w > 0 && w < 1; m.position.set(P.x + 0.03 + (i - 2.5) * 0.008, TY + 0.15 - w * (0.15 - lvl - 0.01), P.z + (i % 2 - 0.5) * 0.015); });
      hp = new Vec(pos.x + 0.02, pos.y + 0.07, pos.z + 0.1 * sgn);
    } else if (sub === "pot") {      // H26: both hands lift the pot a hand's width and tip its mouth toward the lens to show the soil (a taller box than the upright pot)
      const rs = 0.02 * seg(t, 0.15, 0.9); pot.position.set(P.x, TY + rs, P.z); pot.rotation.x = -sgn * 0.7 * seg(t, 0.3, 1.2); lp = new Vec(P.x - 0.1, TY + rs + 0.06, P.z + 0.01); hp = new Vec(P.x + 0.1, TY + rs + 0.06, P.z + 0.01);
    } else if (sub === "press") {      // H26: a tamper presses the soil flat (down, up, down), the other hand steadies the pot
      const pt = (t - 0.3) / 0.7, k = pt > 0 && pt < 3 ? Math.abs(Math.sin(pt * PI)) : 0; lvl = FULL - 0.012 * k; seed.visible = false; tamp.visible = true; const ty = TY + 0.012 + lvl + 0.007 + 0.07 * (1 - k); tamp.position.set(P.x, ty, P.z); hp = new Vec(P.x, ty + 0.21, P.z + 0.02 * sgn);
    } else if (sub === "seed") {
      const a = seg(t, 0.2, 0.9), d = seg(t, 1.1, 1.35), sx = mix(P.x + 0.15, P.x, a), sy = mix(TY + 0.24, TY + 0.2, a) - d * (0.2 - lvl - 0.012);
      seed.position.set(sx - P.x, sy - TY, 0); seed.position.z = mix(0.04, 0, a); hp = new Vec(sx + 0.02, Math.max(sy, TY + lvl + 0.03) + 0.03, P.z + 0.02 + seed.position.z); if (t > 1.5) hp = lerpV(hp, new Vec(P.x + 0.1, TY + 0.15, P.z), seg(t, 1.5, 2.1));      // (H26, plant261 idle_hands on the seed result: the hand left 10 cm from the pot; it stays at the rim) if (t > 1.2) spk(t - 1.3);
    } else if (sub === "pat") {
      const pt = (t - 0.3) / 0.55, k = pt > 0 && pt < 3 ? Math.abs(Math.sin(pt * PI)) : 0; lvl = FULL - 0.012 * k; seed.visible = false; hp = new Vec(P.x + 0.01, TY + lvl + 0.03 + 0.1 * (1 - k), P.z + 0.07 * sgn);
    } else {
      const g = seg(t, 0.3, 2.2), h = 0.003 + 0.09 * g; stem.scale.y = h; stem.position.y = 0.1 + h / 2;
      lf.forEach((m) => { const s = m.userData.s as number, q = seg(t, 1.0, 2.3); m.visible = q > 0.02; m.scale.set(q, 0.18 * q, 0.55 * q); m.position.set(s * 0.028 * q, 0.1 + h - 0.004, 0); m.rotation.z = s * -0.35; }); if (t > 1.6) spk(t - 1.7);
      hp = new Vec(P.x + 0.11, TY + 0.12, P.z + 0.03);
    }
    soil.scale.y = Math.max(0.001, lvl); soil.position.y = 0.012 + lvl / 2; hole.position.y = 0.012 + lvl + 0.002; if (sub !== "seed") seed.position.y = 0.012 + lvl - 0.002;
    twoHands(hero, W(c, lp.x, lp.y, lp.z), W(c, hp.x, hp.y, hp.z));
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

/** open (Dec 9, arg.sub): "lid" both hands lift the lid of the box (the box rests on the table); "bag" the lid is already up, one hand steadies the box and the other pinches the tea bag's tag and pulls the bag out by its string */
const open: Body = (c, th, G, hero) => {
  const sub = subOf(c, "lid"), B = new Vec(0, TY, 0.6), tb = teaBox(th), box = tb.box, lid = tb.lid; box.position.copy(B); box.name = "box"; G.add(box);
  const rev = th.reveal === "teabag";
  const gem = mesh(new THREE.OctahedronGeometry(0.1), glowMat("#ffe27a", 1.2), 0, 0.15, 0); gem.userData.noBox = false; if (!rev) box.add(gem); gem.visible = false;
  const bagG = rev ? teabag(th, true, RIGS.has(hero) ? 0.16 : 0.06) : null; if (bagG) { bagG.scale.setScalar(1.5); bagG.visible = false; bagG.name = "teabag"; if (sub === "bag") G.add(bagG); else box.add(bagG); }
  const spk = rev ? null : sparks(G, new Vec(B.x, TY + 0.4, B.z), 12, c.seed);
  if (sub === "bag") lid.traverse((q) => { q.userData.noBox = true; });   // the bag insert is framed on the bag and the box body, the open lid is only at the frame edge
  return (t) => {
    if (sub === "bag") {
      lid.rotation.x = -2.05;
      const pull = seg(t, 0.35, 1.5), bp = new Vec(B.x + 0.01, TY + 0.2 + (RIGS.has(hero) ? 0.2 : 0.1) * pull, B.z + 0.02);
      if (bagG) { bagG.visible = true; bagG.position.copy(bp).sub(new Vec(0, 0, 0)); bagG.rotation.z = 0.12 * Math.sin(t * 2.5) * pull; }
      const tagTop = new Vec(bp.x + 0.04, bp.y + (RIGS.has(hero) ? 0.3 : 0.2), bp.z + 0.02);
      twoHands(hero, W(c, B.x - 0.26, TY + 0.1, B.z + 0.05), W(c, tagTop.x, tagTop.y, tagTop.z));
      return;
    }
    const up = seg(t, 0.45, 1.25), reach = seg(t, 0, 0.45), ang = -2.05 * up; lid.rotation.x = ang;
    const rs = seg(t, 1.0, 1.9);
    gem.visible = !rev && up > 0.5; gem.position.y = 0.2 + 0.2 * rs; gem.rotation.y = t * 3; gem.scale.setScalar(Math.max(0.01, rs));
    if (bagG) { bagG.visible = up > 0.5; bagG.position.set(0, 0.2, 0.02); }   // Dec 10: the tea bag stays in the opened box (the lid insert starts with the lid up, ins_off): it was hidden again at 1.0 s, an empty box
    const lidFront = new Vec(B.x, B.y + 0.2 + Math.sin(-ang) * 0.3, B.z - 0.15 + Math.cos(ang) * 0.3);
    const hl = lerpV(new Vec(-0.42, TY + 0.2, 0.7), lidFront.clone().add(new Vec(-0.19, 0.0, 0.02)), reach);
    const hr = lerpV(new Vec(0.42, TY + 0.2, 0.7), lidFront.clone().add(new Vec(0.19, 0.0, 0.02)), reach);
    twoHands(hero, W(c, hl.x, hl.y, hl.z), W(c, hr.x, hr.y, hr.z));
    if (spk) spk(t - 1.45);
  };
};

/** write: the pen travels along lines on a sheet (ink lines appear behind it), the other hand holds the paper; a tick at the end */
const write: Body = (c, th, G, hero) => {   // Dec 11 (H12, tea228 shot 16: a 1.4 cm note sheet INSIDE a 2 cm tray slab, so the picture showed an empty tray and a pen): on a tray / cutting board the whole note (sheet, pen, timer) rests on the surface's top, 1.6 cm up (TYW)
  const TYW = TY;      // H22: make() lifts the whole step (objects + hands) onto a tray / board surface now (c.lift), for every act
  const M = 0.68, P = new Vec(-0.02, TYW, 0.6), sub  /* Dec 9: a real note pad, not a poster: a smaller sheet lets the camera sit nearer, so the hands are big in the frame (forearm_long) */ = subOf(c, "write");
  const timeSub = sub === "time";
  const parts: THREE.Object3D[] = [];   // the note's own pieces: hidden in the timer insert (Dec 10, tea17 shot 18: a white sheet on a cream tray was invisible but still counted in the object's box, so a 4% timer passed obj_small and no hand touched it)
  const paper = bx(G, 0.5 * M, 0.008, 0.38 * M, "#f7f4ea", P.x, TYW + 0.01, P.z, 0.006); paper.userData.paper = true; parts.push(paper);
  // Dec 8 (product_generic): a sheet is not one blank colour: a brand header band with the name, a margin stripe and a corner badge
  parts.push(bx(G, 0.5 * M, 0.004, 0.17 * M, th.mat, P.x, TYW + 0.0145, P.z - 0.105 * M, 0), bx(G, 0.5 * M, 0.004, 0.04 * M, th.accent, P.x, TYW + 0.0145, P.z + 0.17 * M, 0), bx(G, 0.012, 0.004, 0.15 * M, th.accent, P.x - 0.205 * M, TYW + 0.0145, P.z + 0.085 * M, 0));
  const hn = label((th.name || th.text || "NOTE").toUpperCase().slice(0, 10), 0.3 * M, 0.06 * M, th.mat, th.accent2, 90); hn.rotation.x = -PI / 2; hn.position.set(P.x + 0.05 * M, TYW + 0.0175, P.z - 0.105 * M); G.add(hn); parts.push(hn);
  const hb = badge(th, 0.11 * M, false); hb.rotation.x = -PI / 2; hb.position.set(P.x - 0.17 * M, TYW + 0.0178, P.z - 0.105 * M); G.add(hb); parts.push(hb);
  const lines: THREE.Mesh[] = []; for (let i = 0; i < 4; i++) { const m = bx(G, 0.36 * M, 0.004, 0.012, "#2a2f4a", P.x, TYW + 0.016, P.z + i * 0.045 * M, 0); m.scale.x = 0.001; lines.push(m); parts.push(m); }
  const tickM = bx(G, 0.07, 0.004, 0.02, th.accent2, P.x + 0.25 * M, TYW + 0.016, P.z + 0.1 * M, 0); tickM.rotation.y = -0.6; tickM.visible = false;
  // Dec 10 (tea17 shot 17: hands over a note and NO pen): a real pen, dark barrel + bright cap, leaning so it reads from above; its tip rests ON the paper and travels along the lines (pen group origin = the nib)
  const pen = new THREE.Group(); G.add(pen); pen.userData.pen = true; pen.rotation.set(0.0, 0, -0.9);
  cy(pen, 0.0135, 0.26, "#22252e", 0, 0.14, 0, 0.004, 0.0135); cy(pen, 0.0145, 0.05, th.accent2, 0, 0.215, 0, 0.003, 0.0145); cy(pen, 0.015, 0.035, th.accent, 0, 0.27, 0, 0.003, 0.015); cy(pen, 0.0135, 0.04, "#d8d8dc", 0, 0.02, 0, 0.003, 0.004); bx(pen, 0.006, 0.12, 0.012, "#d8d8dc", 0.0125, 0.19, 0, 0.002);
  // Dec 9 (arg.sub "time"): the second write insert shows the kitchen TIMER being set (a different object and action): one hand steadies it, the other turns its knob. It is THE object of the shot: big dial face, no note in the frame
  const TP = timeSub ? new Vec(P.x, TYW, P.z + 0.03) : new Vec(P.x + 0.34 * M, TYW, P.z + 0.02);
  const timer = new THREE.Group(); timer.position.copy(TP); timer.name = "timer"; G.add(timer); timer.visible = timeSub;
  cy(timer, 0.085, 0.06, th.mat, 0, 0.03, 0, 0.01, 0.07); cy(timer, 0.062, 0.006, "#fbf9f1", 0, 0.063, 0, 0.003); for (let k = 0; k < 12; k++) { const a = (k / 12) * PI * 2; bx(timer, 0.008, 0.004, k % 3 === 0 ? 0.02 : 0.012, k % 2 ? th.accent : "#22252e", Math.sin(a) * 0.048, 0.068, Math.cos(a) * 0.048, 0).rotation.y = a; }
  const dial = bx(timer, 0.008, 0.004, 0.05, "#c0392b", 0, 0.07, 0.02, 0); cy(timer, 0.022, 0.03, th.accent, 0, 0.08, 0, 0.004, 0.02);
  if (timeSub) { parts.forEach((o) => { o.visible = false; }); pen.visible = false; }
  return (t) => {
    if (timeSub) { const a = -1.2 * seg(t, 0.2, 1.8); dial.rotation.y = a; dial.position.set(Math.sin(a) * 0.02, 0.07, Math.cos(a) * 0.02);
      const k = new Vec(TP.x + Math.sin(a) * 0.03, TYW + 0.13, TP.z + Math.cos(a) * 0.03);
      twoHands(hero, W(c, TP.x - 0.07, TYW + 0.075, TP.z + 0.01), W(c, k.x + 0.02, k.y, k.z + 0.03)); return; }
    const per = 0.42; let tip = new Vec(P.x - 0.18 * M, TYW + 0.02, P.z - 0.02 * M);
    for (let i = 0; i < 4; i++) { const u = cl((t - 0.1 - i * per) / (per * 0.9)); lines[i].scale.x = Math.max(0.001, u); lines[i].position.x = P.x - 0.18 * M + (0.36 * M * u) / 2;
      if (u > 0 && u < 1) tip = new Vec(P.x - 0.18 * M + 0.36 * M * u, TYW + 0.02 + Math.abs(Math.sin(u * 28)) * 0.003, P.z + i * 0.045 * M); if (u >= 1) tip = new Vec(P.x - 0.18 * M + 0.36 * M, TYW + 0.02, P.z + i * 0.045 * M); }
    const fin = seg(t, 1.9, 2.3); tickM.visible = t > 2.1; tip = lerpV(tip, new Vec(P.x + 0.28 * M, TYW + 0.02, P.z + 0.1 * M), fin);
    pen.position.copy(tip);
    twoHands(hero, W(c, P.x - 0.3 * M, TYW + 0.06, P.z + 0.12 * M), W(c, tip.x + 0.12, tip.y + 0.1, tip.z + 0.03));
  };
};

const BODY: Record<string, { body: Body; view: string }> = { fold: { body: foldAny, view: "acthI" }, throw: { body: thr, view: "acthI" }, cook: { body: cook, view: "acthI" }, pour: { body: pour, view: "acthI" }, blend: { body: blend, view: "acthI" }, stack: { body: stack, view: "acthI" }, tap: { body: tap, view: "acthI" },
  press: { body: press, view: "acthI" }, hide: { body: hide, view: "acthI" }, open: { body: open, view: "acthI" }, write: { body: write, view: "acthI" }, serve: { body: serve, view: "acthI" }, decorate: { body: decorate, view: "acthI" }, plant: { body: plant, view: "acthI" } };

/** Round 3: nothing between the camera and the hands / object may cover more than ~3% of the frame (the sum stays under 8%): scenery in front of the hero is hidden for this shot's camera (arg.cam = [from, to, look], hero-relative). Returns how many were hidden. */
const CULL = 0.03, NEAR_CULL = 1.45;   // NEAR_CULL: the probe's near_intrusion band is 1.3 m from the lens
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
      if (pts.every((p) => p.z > -0.05) || Math.min(cz, ...pts.map((p) => -p.z)) >= dh - 0.05) continue;                    // wholly behind the camera, or wholly behind the hands (Dec 11 H7, lemonade229 shot 10: a long flat scenery piece whose CENTRE lay behind the hands but whose near end was 1 m from the lens = near_intrusion; now its NEAREST corner counts): harmless
      if (pts.some((p) => p.z > -0.05)) { worst = 1; continue; }                             // straddles the lens: huge
      const nd = pts.map((p) => p.applyMatrix4(pc.projectionMatrix)); const x0 = Math.max(-1, Math.min(...nd.map((p) => p.x))), x1 = Math.min(1, Math.max(...nd.map((p) => p.x))), y0 = Math.max(-1, Math.min(...nd.map((p) => p.y))), y1 = Math.min(1, Math.max(...nd.map((p) => p.y)));
      worst = Math.max(worst, Math.max(0, x1 - x0) * Math.max(0, y1 - y0) / 4);
    }
    if (worst > CULL) { o.visible = false; hid++; }
  }
  return hid;
}

/** H14 (near_intrusion came back in every round H8-H13, 7 fails in run 48887080278: a 10 cm jar 0.92 m from an insert lens, a thin shelf board 0.78 m away, a 36 cm crate the mid camera stood INSIDE): the process rule, not a table entry. After everything is built, the probe's near-plane test (probe.ts: a 12 x 20 grid of rays from the lens, a ray whose FIRST visible hit lies within 1.3 m
 *  and is not the hero / a card / the hand rig / the step object / a thing marked noOcc / a floor-like top is "foreign near") runs here for every camera the shot uses (both ends + the middle of its move) and the mesh each foreign hit belongs to is hidden for this shot, until no ray hits (a mesh behind it may come next). The ray reach is NEAR_GUARD_M = 1.3 + 0.25 so a camera that moves a little never meets a mesh at 1.31 m.
 *  Not hidden: the room envelope / big supports (any side >= 2.5 m, or a slab >= 1.2 m wide whose top lies under the lens: the work table; the H8 camera clamp keeps the lens off it). Returns how many meshes went. */
const NEAR_GUARD_M = 1.55, NEAR_GX = 12, NEAR_GY = 20;
function nearGuard(top: THREE.Object3D, heroRoot: THREE.Object3D, from: THREE.Vector3[], look: THREE.Vector3): number {
  top.updateMatrixWorld(true);
  const heroS = new Set<THREE.Object3D>(); heroRoot.traverse((o) => heroS.add(o));
  const ok = (o: THREE.Object3D) => { for (let q: THREE.Object3D | null = o; q; q = q.parent) { if (q.userData.noOcc || q.userData.stepObj || q.userData.insertRig || q.userData.noBox || q.userData.card || heroS.has(q)) return true; } return false; };
  const vis = (o: THREE.Object3D) => { for (let q: THREE.Object3D | null = o; q; q = q.parent) if (!q.visible) return false; return true; };
  const pcs = from.map((p) => { const pc = new THREE.PerspectiveCamera(62, 9 / 16, 0.05, 60); pc.position.copy(p); pc.lookAt(look); pc.updateMatrixWorld(true); return pc; });
  const rc = new THREE.Raycaster(), bb = new THREE.Box3(), sz = new THREE.Vector3(); let hid = 0;
  for (let it = 0; it < 6; it++) {
    const cand: THREE.Object3D[] = [];
    top.traverse((o) => { const m = o as THREE.Mesh; if (!m.isMesh || !vis(o)) return; const mt = m.material as THREE.MeshBasicMaterial | undefined; if (mt && ((mt.transparent && mt.opacity < 0.5) || mt.side === THREE.BackSide)) return; cand.push(o); });
    const gone = new Set<THREE.Object3D>();
    for (const pc of pcs) for (let i = 0; i < NEAR_GX; i++) for (let j = 0; j < NEAR_GY; j++) {
      const d = new THREE.Vector3(-1 + (2 * (i + 0.5)) / NEAR_GX, -1 + (2 * (j + 0.5)) / NEAR_GY, 0.5).unproject(pc).sub(pc.position).normalize();
      rc.set(pc.position, d); rc.near = 0; rc.far = NEAR_GUARD_M; const h = rc.intersectObjects(cand.filter((o) => !gone.has(o)), false)[0]; if (!h || ok(h.object)) continue;
      const nrm = h.face ? h.face.normal.clone().transformDirection(h.object.matrixWorld) : null; if (nrm && nrm.y > 0.7 && (h.object as THREE.Mesh).geometry.type !== "SphereGeometry") continue;
      bb.setFromObject(h.object); bb.getSize(sz); if (Math.max(sz.x, sz.y, sz.z) >= 2.5 || (Math.max(sz.x, sz.z) >= 1.2 && bb.max.y < pc.position.y)) continue;
      gone.add(h.object); }
    if (!gone.size) break;
    gone.forEach((o) => { o.visible = false; hid++; });
  }
  return hid;
}

/** H15 (cocoa230 shots 5 + 16, floating_prop: a tray / cup that rested on a counter or shelf the near-lens cull had just hidden hung 0.85 m up): the probe's floating_prop test (probe.ts, Dec 10: every visible userData.dress mesh must stand on the floor, be wall-fixed, or rest on ANY visible mesh below it, chained) run here after the culls;
 *  a dress piece that lost its support goes with it (hidden for this shot), until nothing floats. The supports stay hidden (the lens must stay clear); only the things on them follow. Returns how many pieces went. */
function dropFloaters(top: THREE.Object3D): number {
  top.updateMatrixWorld(true); let gone = 0;
  const vis = (o: THREE.Object3D) => { for (let q: THREE.Object3D | null = o; q; q = q.parent) if (!q.visible) return false; return true; };
  for (let rep = 0; rep < 4; rep++) {
    type It = { m: THREE.Mesh; bb: THREE.Box3; sz: THREE.Vector3 }; const it: It[] = [], others: It[] = [];
    top.traverse((o) => { const m = o as THREE.Mesh; if (!m.isMesh || !vis(o)) return; const mt = m.material as THREE.MeshBasicMaterial | undefined; if (mt && (mt.side === THREE.BackSide || (mt.transparent && mt.opacity < 0.5))) return;
      const bb = new THREE.Box3().setFromObject(m); if (bb.isEmpty()) return; const e = { m, bb, sz: bb.getSize(new THREE.Vector3()) }; if (o.userData.dress) it.push(e); else others.push(e); });
    const ok = it.map((q) => q.m.userData.wall === true || q.bb.min.y <= 0.1 || Math.max(q.sz.x, q.sz.y) > 3 || q.sz.z < 0.06 || (q.sz.y < 0.004 && q.bb.min.y < 1.2));
    const sup = (a: It, b: It) => b !== a && b.sz.z >= 0.06 && b.bb.min.y < a.bb.min.y - 0.005 && b.bb.max.y >= a.bb.min.y - 0.03 && b.bb.min.x < a.bb.max.x + 0.03 && b.bb.max.x > a.bb.min.x - 0.03 && b.bb.min.z < a.bb.max.z + 0.03 && b.bb.max.z > a.bb.min.z - 0.03;
    for (let r = 0; r < 8; r++) { let ch = false; it.forEach((a, i) => { if (ok[i]) return; if (it.some((b, j) => ok[j] && sup(a, b)) || others.some((b) => sup(a, b))) { ok[i] = true; ch = true; } }); if (!ch) break; }
    let n = 0; it.forEach((a, i) => { if (!ok[i]) { a.m.visible = false; n++; } }); gone += n; if (!n) break;
  }
  return gone;
}

const MID_TURN = 0.45;   // Dec 11 (tea228 / lemonade229 / cocoa230: the side of a bald head): a mid turns him 45% of the way from the lens to his work point, so a camera on his side sees a three-quarter face (same constant as pipeline/hands.py MID_TURN)
// Dec 11 (H6, Sam's eye on lemonade229: a mid stared into the lens with a flat face and straight rod arms): a mid's person WORKS. (1) he leans over the table from the feet (MID_LEAN) so the shoulders move toward the work and the elbows bend (the arms used to be at full reach and fell short of the object); the head is moved back to where it stood (the gates and the planner's head box stay true) and
// (2) looks DOWN at his hands (head pitch MID_PITCH; the face still reads: the camera elevation is limited by head_top, the yaw of his face is the body's); (3) he glances up to the lens once, with a smile, at the result moment (glanceAt), never a stare.
const MID_LEAN = 0.08, MID_PITCH = 0.44;   // Dec 11 (H7, Sam's eye on lemonade229: the 0.32 lean put his yellow dome torso in front of his hands like a head on a lump): the body stays upright (lean <= 0.1); the WORK comes to him (MID_NEAR in make) so the arms bend at the elbow
const headOf = (c: Char) => rigOf(c).children.find((o) => o.type === "Group" && o.name === "" && o.children.length >= 3 && Math.abs(o.position.y - c.headY) < 0.2 && Math.abs(o.position.x) < 0.02);
const glanceAt = (tt: number, t0: number, seed: number) => { const tg = t0 + 0.6 + (seed % 7) * 0.12; return seg(tt, tg - 0.3, tg) * (1 - seg(tt, tg + 0.5, tg + 0.8)); };
function workPose(c: Char, HX0: number, tt: number, t0: number, seed: number) {
  const rig = rigOf(c), head = headOf(c); if (!head) return;
  const lean = MID_LEAN * (1 + 0.04 * Math.sin(tt * 2.2)), g = glanceAt(tt, t0, seed), hy = head.position.y; head.userData.hy = hy;
  rig.rotation.x += lean; head.position.y = hy * Math.cos(lean); head.position.z = -hy * Math.sin(lean);   // the head stays where the standing body had it
  head.rotation.x += (MID_PITCH + 0.03 * Math.sin(tt * 1.7)) * (1 - g) + 0.03 * g - lean;
  head.rotation.y += -Math.atan2(-HX0, 0.6) * MID_TURN * 0.8 * g;   // the glance: his face swings back toward the lens (world +z)
}
// Dec 11 (H8, lemonade229: both forearms were straight horizontal sticks): the far shoulder of a mid stands 0.6-0.7 m from the glass (he stands 0.4 m to the side), so the arm was fully stretched (the IK clamps) and the elbow never bent. The BODY follows the hands: after the arms are placed, the rig slides toward the work (world xz, never more than FOLLOW_MAX)
// until both shoulders are within REACH_D of their targets (about 85% of the arm: 60+ degrees of elbow bend); the head stays where it was (the planner's head box + the gates stay true: the body leans toward the work under it, like workPose's forward lean).
const REACH_D = 0.5, FOLLOW_MAX = 0.2;
function follow(c: Char, rerun: () => void) {
  const rig = rigOf(c), head = headOf(c); if (!head) return;
  const hy = (head.userData.hy as number | undefined) ?? head.position.y, sx = new Vec(), inv = new THREE.Quaternion();
  for (let it = 0; it < 3; it++) {
    const m = RAW.get(c); if (!m) return;
    const need = new Vec(); let n = 0;
    for (const k of ["l", "r"] as const) { const e = m[k]; if (!e) continue; n++;
      const d = e.t.clone().sub(e.s), hx = Math.hypot(d.x, d.z), hn = Math.sqrt(Math.max(0, REACH_D * REACH_D - d.y * d.y));
      if (e.d > REACH_D && hx > 1e-3) need.add(new Vec(d.x / hx, 0, d.z / hx).multiplyScalar(hx - hn)); }
    need.multiplyScalar(1.5 / Math.max(1, n));
    if (need.length() < 0.004) break;
    sx.add(need); if (sx.length() > FOLLOW_MAX) sx.setLength(FOLLOW_MAX);
    c.root.getWorldQuaternion(inv).invert(); const sl = sx.clone().applyQuaternion(inv);
    rig.position.x += sl.x - ((rig.userData.fx as number) ?? 0); rig.position.z += sl.z - ((rig.userData.fz as number) ?? 0); rig.userData.fx = sl.x; rig.userData.fz = sl.z;
    head.position.set(-sl.x, hy, -sl.z).applyQuaternion(rig.quaternion.clone().invert());
    rerun();
  }
  rig.userData.fx = 0; rig.userData.fz = 0;
}
const make = (name: string, mid: boolean): ActDef => ({ pose: "stand", view: mid ? (name === "throw" ? "actwide" : "actmid") : BODY[name].view, build(c): ActRun {
  const { hero } = c, th = TH(c), G = stage(c, th), t0 = mid ? (MIDT[name] ?? MID_T) : 0, insert = !mid;
  G.traverse((o) => { if ((o as THREE.Mesh).isMesh) o.userData.dress = true; });   // Dec 10: every piece of the room dressing is tagged; probe.ts floating_prop checks each one stands on the floor or on another piece (the step object is added after this, so it is not tagged)
  const arg = (c.arg ?? {}) as { ks?: number; skin?: string; bg?: string; size?: string; dur?: number; t0?: number };
  const KSM = /^(serve|pour|open|write)$/.test(name) ? 1.45 : KS_MID;   // Dec 9: a tea-step mid keeps the work within HIS reach (the hands must hold what they work on: 2x objects floated out of his arms)
  const MID_NEAR = name === "throw" ? 0 : 0.24;   // Dec 11 (H7): every mid works MID_NEAR m nearer him (was 0.2 on tea steps only, none elsewhere; 0.3 put his head over the work in a serve mid): shoulders close to the work, hands reach it with bent elbows, no lean over it
  const ks = insert ? (arg.ks ?? 1.5) : KSM, DZ = insert ? 0 : -MID_NEAR;   // a tea-step mid works 20 cm nearer him: his arms reach what they hold
  (c as unknown as { dz: number }).dz = DZ;
  (c as unknown as { ks: number }).ks = ks;
  // Dec 9: a mid shows him at the table facing his WORK in profile / three-quarter (planner arg.hs = the side of the table he stands on, -1 left / +1 right; the camera is on that side too): he turns toward the work point, never to the lens
  const hs = ((c.arg as { hs?: number } | undefined)?.hs ?? -1) < 0 ? -1 : 1, HX0 = insert ? HERO_X0 : hs * 0.4;
  hero.root.position.set(c.heroAt[0] + HX0, c.heroAt[1], c.heroAt[2]); hero.root.rotation.y = insert ? 0 : Math.atan2(-HX0, 0.6) * MID_TURN;
  let parent: THREE.Object3D = G;
  if (insert) {   // the insert rig: hide the person + the kit, draw a plain tabletop in the kit colours on a soft backdrop, two forearms from the frame edge
    const ROOM = (c.arg as { room?: boolean } | undefined)?.room !== false;   // Dec 9: the insert is shot ON the café table (real table + mat + a bit of the room); arg.room=false = the old studio backdrop
    if (!ROOM) G.visible = false; (G.userData.extras as Char[]).forEach((e) => (e.root.visible = false));
    // the shared insert rig (insertrig.ts, ported from BUILD): hides the person and EVERYTHING else that draws (the whole scene, once, for the whole shot: a prop can never sit between the camera and the named object),
    // then two fixed-length forearms enter from the bottom edge, mirrored, elbows below the frame; the frame height at the work point sets their length
    const dollyRef = { v: 1, pan: new THREE.Vector3() }, cp = (arg as { cam?: number[][] }).cam, wk = new THREE.Vector3(c.heroAt[0] + P0.x, c.heroAt[1] + P0.y, c.heroAt[2] + P0.z);
    let Hf = 2; if (cp && cp.length === 3) { const d = [cp[0], cp[1]].map((p) => new THREE.Vector3(c.heroAt[0] + p[0], c.heroAt[1] + p[1], c.heroAt[2] + p[2]).distanceTo(wk)); Hf = 2 * ((d[0] + d[1]) / 2) * Math.tan((62 * PI) / 360); }
    const ir = makeInsertRig(c, hero, { sleeve: th.mat, skin: arg.skin ?? "#c68642", mat: th.mat, top: th.top, bg: (arg as { bg?: string }).bg, fitting: () => FITTING, room: ROOM, obj: () => { const bb = new THREE.Box3(), tb = new THREE.Box3(); const g = (c as unknown as { G2?: THREE.Object3D }).G2; if (!g) return null; g.updateWorldMatrix(true, true); const parts: THREE.Box3[] = []; g.traverse((o) => { const m = o as THREE.Mesh; if (!m.isMesh || o.userData.noBox) return; for (let q: THREE.Object3D | null = o; q && q !== c.root; q = q.parent) if (!q.visible) return; tb.setFromObject(m); if (!tb.isEmpty()) { bb.union(tb); parts.push(tb.clone()); } }); (bb as THREE.Box3 & { parts?: THREE.Box3[] }).parts = parts; return bb.isEmpty() ? null : bb; }, look: new Vec(wk.x, wk.y, wk.z), tableY: c.heroAt[1] + TY, H: () => Hf * dollyRef.v, cam: () => { const q = new THREE.PerspectiveCamera(62, 9 / 16, 0.05, 60), lk = new THREE.Vector3(c.heroAt[0] + (cp?.[2][0] ?? 0), c.heroAt[1] + (cp?.[2][1] ?? 0.9), c.heroAt[2] + (cp?.[2][2] ?? 0.55));
      const m = cp && cp.length === 3 ? new THREE.Vector3(c.heroAt[0] + (cp[0][0] + cp[1][0]) / 2, c.heroAt[1] + (cp[0][1] + cp[1][1]) / 2, c.heroAt[2] + (cp[0][2] + cp[1][2]) / 2) : new THREE.Vector3(c.heroAt[0] - 0.2, c.heroAt[1] + 1.35, c.heroAt[2] + 1.5);
      q.position.copy(lk).add(m.sub(lk).multiplyScalar(dollyRef.v)).add(dollyRef.pan); q.up.set(0, 1, 0); q.lookAt(lk.clone().add(dollyRef.pan)); q.updateMatrixWorld(true); return q; } });
    (c as unknown as { dollyRef: { v: number; pan: THREE.Vector3 } }).dollyRef = dollyRef;
    const IR = grp(c); ir.group.add(IR); parent = IR;   // IR: the step objects' frame, at the hero root like the old stage
    if (!ROOM) { const mm = mesh(new THREE.PlaneGeometry(1.5, 0.95), pmat((th.seed >> 2) % 4, th.mat, mixc(th.mat, "#ffffff", 0.2), 1), 0, TY + 0.004, 0.6); mm.rotation.x = -PI / 2; mm.castShadow = false; mm.userData.noOcc = true; mm.renderOrder = -1; (mm.material as THREE.Material).depthWrite = false; IR.add(mm); }
    const num = G.userData.num as THREE.Object3D | undefined; if (num && !ROOM) IR.add(num); else if (num) num.visible = false;
    RIGS.set(hero, ir);
  }
  // the step's objects live in G2, drawn ks times bigger about the work point (the hands' targets use the same scale: W), and slide INTO the frame where the hands already are
  // Dec 12 (H22, paperplane226 object_buried 100% / 82%: a sheet 6 mm thick INSIDE a 2 cm tray slab): on a tray / cutting board EVERY act's objects and hands rest on the surface's top (1.6 cm up), not only the write act's note
  const LIFT = th.surf === "tray" || th.surf === "board" ? 0.023 : 0; (c as unknown as { lift: number }).lift = LIFT;   // Dec 12 (H24, grilledcheese227 object_buried 60-100% on a board / tray, tops at TY + 0.019 / 0.021: the old 0.016 left the pan base and the flat parts 3-5 mm under the slab)
  const G2 = new THREE.Group(); G2.scale.setScalar(ks); G2.position.copy(P0).multiplyScalar(1 - ks); G2.position.z += DZ; G2.position.y += LIFT; G2.userData.stepObj = true; G2.userData.tableY = c.heroAt[1] + TY; parent.add(G2); (c as unknown as { G2: THREE.Object3D }).G2 = G2;
  const run = BODY[name].body(c, th, G2, hero), numS = G.userData.num as THREE.Object3D | undefined; let base = G2.position.clone();
  const entry = G2;
  if (!insert || (c.arg as { room?: boolean } | undefined)?.room !== false) cull(c, G, entry);
  if (th.noextra) { let top: THREE.Object3D = c.root; while (top.parent) top = top.parent; top.traverse((q) => { if (q.userData.extra) q.visible = false; }); }      // Dec 10 (hands2e shot 8 / hands3e shot 13: noextra only hid the checkout queue, a room person of the place stayed cut at the frame edge): arg.noextra hides EVERY background person of the scene, the room keeps its furniture
  const tickAt = (t: number) => {
    const tt = t + t0;
    const sl = 1 - seg(tt, 0.0, insert ? 0.18 : 0.42);   // Dec 12 (H26, plant261 shot 4 unsupported: the sack 5 cm up at the first gate frame, 0.2 s in): an insert has settled on the table by 0.18 s, before the earliest gate frame, so no loose part hangs over the table while another is in a hand
    if (insert) entry.position.set(base.x, base.y + 0.1 * sl, base.z);   // an insert is framed on its object: it settles onto the table from just above (never arrives from outside the frame)
    else entry.position.set(base.x + 0.9 * sl, base.y, base.z + 0.35 * sl);
    if (numS) numS.scale.setScalar(Math.max(0.001, seg(tt, 0.5, 0.8) * (1 + 0.15 * Math.sin(cl((tt - 0.8) * 3) * PI))));
    const ttr = !insert && name === "write" && tt > 2.4 ? 0.1 + ((tt - 0.1) % 2.3) : tt;   // Dec 12 (H28, fortune232 shot 13 pen_still: the 4.6 s mid ran past the 2.3 s writing, so the pen sat on the tick at both gate frames, 0.7 cm apart): a write mid keeps writing, the page is written again every 2.3 s (the pen never rests while he is shown writing)
    const work = !insert && name !== "throw";
    hero.set(tt, "stand", insert ? expr(tt) : work ? (glanceAt(tt, t0, th.seed) > 0.5 ? "smile" : "lookdown") : "neutral"); if (work) workPose(hero, HX0, tt, t0, th.seed); run(ttr); if (work) follow(hero, () => run(ttr));
    (G.userData.extras as Char[]).forEach((e, i) => { e.set(tt + i * 0.4, "phone", "neutral"); if (th.noextra) e.root.visible = false; });      // the queue behind: waiting, on their phones (arg.noextra: autofix hid the people a frame edge cuts)
    return { pose: "stand" as const, t: tt, expr: insert ? expr(tt) : work ? (glanceAt(tt, t0, th.seed) > 0.5 ? "smile" : "lookdown") as Expr : "neutral" as Expr };
  };
  // SELF-FRAMING (Dec 5): the act knows its own object, so it fits itself to the camera it is shot with (arg.cam, hero-relative) instead of trusting a footprint model.
  //  insert: the biggest scale at which the object's screen box, in its BIGGEST state over the shot, stays inside +-0.9 of the frame (never cut, as large as the frame allows);
  //  mid / result: the object may not sit between the camera and his face: shrink it, then move it aside (+x, away from him) until its box clears the face box.
  const camP = (arg as { cam?: number[][] }).cam;
  if (camP && camP.length === 3) {   // Dec 11 (tea24 shot 9: a bystander's head 0.3 m from the lens filled the top right of the picture): a room person (userData.extra) standing within 1.6 m (floor distance) of EITHER camera pose is hidden for this shot; probe near_intrusion is the net under it
    let top0: THREE.Object3D = c.root; while (top0.parent) top0 = top0.parent; top0.updateMatrixWorld(true);
    const cps = [camP[0], camP[1]].map((p) => new Vec(c.heroAt[0] + p[0], 0, c.heroAt[2] + p[2]));
    top0.traverse((q) => { if (q.userData.extra && q.visible) { const wp = q.getWorldPosition(new Vec()); wp.y = 0; if (cps.some((cp) => cp.distanceTo(wp) < 1.6)) q.visible = false; } });
  }
  if (camP && camP.length === 3) {
    const pc = new THREE.PerspectiveCamera(62, 9 / 16, 0.05, 60), at = c.heroAt, LK = new THREE.Vector3(at[0] + camP[2][0], at[1] + camP[2][1], at[2] + camP[2][2]);   // cameras are relative to the hero's root (which stands at HERO_X0)
    const poses = [camP[0], camP[1]].map((p) => new THREE.Vector3(at[0] + p[0], at[1] + p[1], at[2] + p[2]));
    const win = arg;   // the fit judges the object over the seconds this shot really shows (planner: dur = shot length, t0 = where it starts in the act), not the whole act
    const times = win.dur ? [0, 1, 2, 3, 4, 5].map((i) => (win.t0 ?? 0) + 0.04 + (win.dur as number) * i / 5) : insert ? [0.05, 0.25, 0.5, 0.9, 1.3, 1.7, 2.1, 2.6] : [1.2, 2.0, 2.8];   // result shots too (Dec 8): the seconds the shot really shows
    const worldBox = (all = false, fit = false) => {      // fit (Dec 11, H11, cocoa230 shot 10: the jug insert framed on the carton, the mug cut at the corner and a window wall filling the frame): the parts the gate's box skips for a "jug" / "cup" insert (userData.fitBox) still count for the FRAMING, so the pair is centred and whole   // all: a result shot's gate box counts the effects too (steam, trail: probe.ts only skips noBox parts of an insert rig)
      const bb = new THREE.Box3(), tb = new THREE.Box3(); G2.updateWorldMatrix(true, true);
      G2.traverse((o) => { const m = o as THREE.Mesh; if (!m.isMesh || (o.userData.noBox && !all && !(fit && o.userData.fitBox))) return; let vis = true; for (let q: THREE.Object3D | null = o; q && q !== c.root; q = q.parent) if (!q.visible) vis = false; if (!vis) return; tb.setFromObject(m); if (!tb.isEmpty()) bb.union(tb); });
      return bb.isEmpty() ? null : bb;
    };
    const projBox = (bb: THREE.Box3, k: THREE.Vector3, pan?: THREE.Vector3) => {
      pc.position.copy(k); if (pan) pc.position.add(pan); pc.lookAt(pan ? LK.clone().add(pan) : LK); pc.updateMatrixWorld(true); pc.updateProjectionMatrix();
      let x0 = 9, x1 = -9, y0 = 9, y1 = -9, front = true; const v = new THREE.Vector3();
      for (const x of [bb.min.x, bb.max.x]) for (const y of [bb.min.y, bb.max.y]) for (const z of [bb.min.z, bb.max.z]) { v.set(x, y, z).project(pc); if (v.z > 1) front = false; x0 = Math.min(x0, v.x); x1 = Math.max(x1, v.x); y0 = Math.min(y0, v.y); y1 = Math.max(y1, v.y); }
      return { x0, x1, y0, y1, front };
    };
    const objBox = (k: THREE.Vector3) => { const bb = worldBox(true); return bb ? projBox(bb, k) : null; };
    const setKs = (k: number, dx = 0) => { (c as unknown as { ks: number; dx: number }).ks = k; (c as unknown as { dx: number }).dx = dx; G2.scale.setScalar(k); base = new Vec(P0.x * (1 - k) + dx, P0.y * (1 - k), P0.z * (1 - k) + DZ); };
    FITTING = true;
    if (insert) {
      // the object is framed from its MEASURED box (world bounds of its visible meshes, every pose and every moment of the shot): for each camera distance (the dolly: 1x = the planned view, then back along
      // the view ray) the biggest scale (small things like a tea bag or spoon scale up to 14x) whose box stays inside +-0.9 of the frame; the first distance where the object's SMALLEST share of the frame is
      // >= 20% (target ~25%, never above 45% at its biggest) wins. The gate minimum (15%) is never lowered.
      const basePoses = poses.map((p) => p.clone()), dollied = (d: number) => basePoses.map((p) => LK.clone().add(p.clone().sub(LK).multiplyScalar(d)));
      const dr = (c as unknown as { dollyRef?: { v: number; pan: THREE.Vector3 } }).dollyRef;
      const SZ = arg.size === "wide" ? { lo: 0.2, hi: 0.42 } : { lo: 0.3, hi: 0.5 };   // size class: tight (28-45% of the frame) / wide (20-42%); the gate's 15% minimum is never lowered
      let best = { d: 1, k: 0.4, lo: -1, pan: new THREE.Vector3() }, k = 1, fitted = false, foEnd = 0, hzEnd = 0;   // H15: hzEnd = the biggest hand's diameter (frame heights) of the attempt; HAND_FIT_MAX 0.26 (the gate's hand_giant is 0.30)
      // the camera AIMS at the object: a fixed look point (the table) leaves a tall object (a glass + the stream above it) off-centre, so its extent hits the frame edge long before its smallest state is big enough.
      // pan = the union box of the object over the shot window, centred on the optical axis (a sideways / vertical slide of the whole camera: the view direction and the distance stay, only the aim moves; <= 0.5 m).
      const panFor = (ps: THREE.Vector3[], bbs: THREE.Box3[]) => {
        const u = new THREE.Box3(); bbs.forEach((q) => u.union(q)); const ctr = u.getCenter(new THREE.Vector3()).sub(LK), dir = LK.clone().sub(ps[0]).normalize();
        ctr.addScaledVector(dir, -ctr.dot(dir)); return ctr.length() > 0.5 ? ctr.setLength(0.5) : ctr; };
      // pass 1 keeps the size class (hi cap) and leaves room for the hands (0.72); pass 2 only when the smallest state is still under 17% (an object that grows a lot during the shot, e.g. a lid that opens): the cap rises to 60% / 0.8, the gate's 15% minimum is never lowered
      const DSETS = [[1, 1.12, 1.25, 1.4, 1.6, 1.85, 2.2, 0.88, 0.76], [0.88, 0.76, 0.66, 0.58, 0.5], [0.82], [0.76], [0.71], [0.67], [0.63], [1.4, 1.7, 2.1, 2.6]]; let keepA: { best: typeof best; fitted: boolean; fo: number; hz: number } | null = null; const HAND_FIT_MAX = 0.26;   // H15: the third DSETS set (a camera FARTHER than planned) runs only when the hands are still bigger than HAND_FIT_MAX
      for (const dset of DSETS) {
      best = { d: 1, k: 0.4, lo: -1, pan: new THREE.Vector3() }; fitted = false; foEnd = 0; hzEnd = 0;
      for (const pass of [0, 1]) {
        if (pass === 1 && best.lo >= 0.17) break;
        const hiCap = pass ? 0.6 : SZ.hi, wCap = pass ? 0.8 : 0.72;
      for (const d of dset) {
        const ps = dollied(d); let found = false;
        for (let kk = 14.0; kk >= 0.4; kk = Math.round(kk * 0.95 * 1000) / 1000) {
          setKs(kk); const bbs: THREE.Box3[] = [], bbf: THREE.Box3[] = [];
          for (const t of times) { tickAt(t); const w = worldBox(), wf = worldBox(false, true); if (w) bbs.push(w); if (wf) bbf.push(wf); }
          if (!bbs.length) continue;
          const pan = panFor(ps, bbf); let worst = 0, hi = 0, lo = 9, worstF = 0;
          for (const p of ps) for (const w of bbf) { const b = projBox(w, p, pan); worstF = Math.max(worstF, Math.abs(b.x0), Math.abs(b.x1), Math.abs(b.y0), Math.abs(b.y1), b.front ? 0 : 9); }      // the framing box (fitBox parts too) stays whole inside the frame (0.92) ...
          for (const p of ps) for (const w of bbs) { const b = projBox(w, p, pan); worst = Math.max(worst, Math.abs(b.x0), Math.abs(b.x1), Math.abs(b.y0), Math.abs(b.y1), b.front ? 0 : 9);      // ... the gate's own box keeps its room for the hands (wCap) and its share rules
            const sh = Math.max(0, Math.min(1, b.x1) - Math.max(-1, b.x0)) * Math.max(0, Math.min(1, b.y1) - Math.max(-1, b.y0)) / 4; hi = Math.max(hi, sh); lo = Math.min(lo, sh); }
          if (worstF > 0.92) continue;
          if (worst <= wCap && hi <= hiCap) { found = true; if (lo > best.lo) best = { d, k: kk, lo, pan }; break; }
          if (worst <= wCap && hi > hiCap) continue;
        }
        if (found && best.lo >= (pass ? 0.17 : SZ.lo) && best.d === d) break;
      }
      }
      (arg as { dolly?: number; pan?: number[] }).dolly = best.d; (arg as { pan?: number[] }).pan = best.pan.toArray(); if (dr) { dr.v = best.d; dr.pan.copy(best.pan); } k = best.k; fitted = best.lo >= 0;
      setKs(Math.max(0.4, best.k));
      // Dec 9 (tea10 shot 16, forearm_long: the write insert centres the sheet, so the hand sits mid-frame and its fixed-length arm shows 2.1 x the hand): for EVERY insert, slide the camera sideways / up a little (the pan) so the work moves toward the
      // side its arm comes in from; the hand then sits within the short forearm's reach. The score is the gate's own measure (rig.fore, over the seconds the shot shows); the object must still fit (<= 0.85 of the frame at every moment of the shot).
      const rg = RIGS.get(hero) as { fore?: () => number; handSz?: () => number } | undefined;
      if (dr && rg?.fore) {
        const ps = dollied(best.d), dirv = LK.clone().sub(ps[0]).normalize(), rgt = new THREE.Vector3().crossVectors(dirv, new THREE.Vector3(0, 1, 0)).normalize(), upv = new THREE.Vector3().crossVectors(rgt, dirv).normalize();
        const evalPan = (pn: THREE.Vector3) => { dr.pan.copy(pn); FITTING = false; let fo = 0, worst = 0, hi = 0, hz = 0;
          for (const t of times) { tickAt(t); fo = Math.max(fo, rg.fore!()); hz = Math.max(hz, rg.handSz ? rg.handSz() : 0); const w = worldBox(), wf = worldBox(false, true); if (wf) for (const p of ps) { const b = projBox(wf, p, pn); worst = Math.max(worst, Math.abs(b.x0), Math.abs(b.x1), Math.abs(b.y0), Math.abs(b.y1), b.front ? 0 : 9); } if (w) for (const p of ps) { const b = projBox(w, p, pn);
            hi = Math.max(hi, Math.max(0, Math.min(1, b.x1) - Math.max(-1, b.x0)) * Math.max(0, Math.min(1, b.y1) - Math.max(-1, b.y0)) / 4); } }
          FITTING = true; return { fo, worst, hi, hz }; };
        const base0 = evalPan(best.pan.clone()); foEnd = base0.fo; hzEnd = base0.hz;
        if (base0.fo > 1.4) {
          // slide first (a hand flanking the object sits nearer its edge when the object is off-centre), then make the object a little bigger too (its hands flank it further out: both stay inside the +-0.9 frame (the gate cuts at 0.97) and a 60% share)
          let pick = { fo: base0.fo, pn: best.pan.clone(), k: best.k, cost: 0 }, done = false;
          for (const mult of [1, 1.12, 1.25, 1.4, 1.6, 1.8, 2.1, 2.5]) { if (done) break; setKs(Math.max(0.4, best.k * mult));
            // Dec 9 (tea11 shot 10, the pour: a tall object that cannot grow, 1.7 x): also slide the camera UP (dy: the work sits lower in the frame, nearer the bottom edge the forearms come in through), for every two-hand insert around a held object (pour, stir, hold, lift)
            for (const dy of [0, 0.06, 0.12, 0.2, 0.3, 0.45]) for (const dx of [0, -0.08, 0.08, -0.16, 0.16, -0.24, 0.24, -0.32, 0.32, -0.45, 0.45]) {   // Dec 10: wider slide + bigger object (tea13 shot 0: the saucer hand sits mid-frame, 1.7-2.0 x)
              if (done) break;
              const pn = best.pan.clone().addScaledVector(rgt, dx).addScaledVector(upv, dy); if (pn.length() > 0.7) pn.setLength(0.7);
              const r = evalPan(pn), cost = Math.hypot(dx, dy, mult - 1);
              if (r.worst > 0.9 || r.hi > 0.6 || (r.hz > HAND_FIT_MAX && r.hz > base0.hz)) continue;   // H15: a slide / growth that makes a hand bigger than the cap (and bigger than it is now) is never taken
              if (r.fo < pick.fo - 0.05 || (Math.abs(r.fo - pick.fo) <= 0.05 && cost < pick.cost)) pick = { fo: r.fo, pn, k: best.k * mult, cost };
              if (r.fo <= 1.4) { done = true; break; } } }
          best.pan.copy(pick.pn); best.k = pick.k; (arg as { pan?: number[] }).pan = best.pan.toArray(); foEnd = pick.fo; if (rg.handSz) { setKs(Math.max(0.4, best.k)); hzEnd = evalPan(best.pan.clone()).hz; }
        }
        setKs(Math.max(0.4, best.k));
        dr.pan.copy(best.pan);
      }
      k = best.k; setKs(Math.max(0.4, k)); if (false) console.warn("HFIT d=" + best.d + " lo=" + best.lo.toFixed(2) + " " + name + " k=" + k.toFixed(2) + " fitted=" + fitted + " heroAt=" + at.join(",") + " cam0=" + poses[0].toArray().map((v) => v.toFixed(2)).join(",") + " look=" + LK.toArray().map((v) => v.toFixed(2)).join(","));
      // H14 (tea228 shot 0, 2.0 x; the Dec 9 / 10 slide + grow search below could not bring it under 1.6): the CAMERA DISTANCE is the rig geometry's last lever. The visible forearm is the part from the hand to the frame edge it comes in through; its ratio to the hand (a fixed 8.5 cm sphere) is (that length in metres) / 0.17,
      // so at a frame 1.6 m high (a far camera and a big scaled object) every hand beside the object is 0.3+ m from an edge and no slide helps. When the best attempt still reads above 1.4, the fit is run again with the camera NEARER (0.88 .. 0.5 of the planned distance: the frame shrinks, the object scale falls with it, the share stays)
      // and the attempt with the shortest forearm (a fitted one) is kept. The gate's 1.6 is untouched.
      const hzOk = hzEnd <= HAND_FIT_MAX, better = !keepA || (hzOk !== (keepA.hz <= HAND_FIT_MAX) ? hzOk : (fitted && (!keepA.fitted || foEnd < keepA.fo - 0.05)) || (!hzOk && hzEnd < keepA.hz - 0.01));
      if (better) keepA = { best: { ...best, pan: best.pan.clone() }, fitted, fo: foEnd, hz: hzEnd };   // H15: an attempt whose biggest hand is within the cap beats one that is not (tea228 shot 6: the nearer camera cut the forearm but put a fist across 40% of the frame); among equals the Dec 11 rule
      if (fitted && foEnd <= 1.4 && hzEnd <= HAND_FIT_MAX) break;
      }
      if (keepA && keepA.best.d !== best.d || (keepA && keepA.best.k !== best.k)) { best = keepA.best; fitted = keepA.fitted; (arg as { dolly?: number; pan?: number[] }).dolly = best.d; (arg as { pan?: number[] }).pan = best.pan.toArray(); if (dr) { dr.v = best.d; dr.pan.copy(best.pan); } k = best.k; setKs(Math.max(0.4, k)); }
    } else {
      const hp = new THREE.Vector3(at[0] + HX0, at[1] + hero.headY * hero.root.scale.y, at[2]), hR = 0.42;   // Dec 10 (tea12 shots 9 + 12: the work hidden by the back of his head): the object clears his whole head OUTLINE (0.42 m x 1.2), not only the 0.22 m face box (the face_covered gate still judges the face)
      const probeShare = (p: THREE.Vector3, ec: THREE.Vector3, ey: number, ex: number, b: { x0: number; x1: number; y0: number; y1: number; front: boolean } | null) => {   // Dec 11 (H10, lemonade229 shot 15 12% / cocoa230 shots 1 + 4 21% + 12%, the H8 estimate said clear): probe.ts's own headOver, step for step: the share of 12 x 12 sample points of the OBJECT's box (every part, effects too) inside the head ELLIPSE (0.42 m x scale x 1.3 high, / aspect wide), counted only while his head is nearer the lens than the object
          if (!b || !b.front || p.distanceTo(hp) >= p.distanceTo(objC)) return 0; let inn = 0;
          for (let i = 0; i < 12; i++) for (let j = 0; j < 12; j++) { const x = b.x0 + (b.x1 - b.x0) * (i + 0.5) / 12, y = b.y0 + (b.y1 - b.y0) * (j + 0.5) / 12; if (((x - ec.x) / ex) ** 2 + ((y - ec.y) / ey) ** 2 <= 1) inn++; }
          return inn / 144; };
      const objC = new THREE.Vector3(), covered = () => { let worst = 0; { const wb0 = worldBox(true); if (wb0) wb0.getCenter(objC); }
        for (const p of [poses[0], poses[1], poses[0].clone().lerp(poses[1], 0.5)]) { pc.position.copy(p); pc.lookAt(LK); pc.updateMatrixWorld(true); pc.updateProjectionMatrix();
          const c0 = hp.clone().project(pc), c1 = hp.clone().add(new THREE.Vector3(0, hR, 0)).project(pc), c2 = hp.clone().add(new THREE.Vector3(hR, 0, 0).applyQuaternion(pc.quaternion)).project(pc);
          const ry = Math.abs(c1.y - c0.y), rx = Math.abs(c2.x - c0.x);
          for (const t of times) { tickAt(t); const b = objBox(p); if (!b || !b.front) continue;
            const ov = Math.max(0, Math.min(c0.x + rx, b.x1) - Math.max(c0.x - rx, b.x0)) * Math.max(0, Math.min(c0.y + ry, b.y1) - Math.max(c0.y - ry, b.y0)); worst = Math.max(worst, ov / Math.max(1e-6, 4 * rx * ry));
            { const upH = new THREE.Vector3().setFromMatrixColumn(pc.matrixWorld, 1).multiplyScalar(0.42 * hero.root.scale.y), pt = hp.clone().add(upH).project(pc), eyH = Math.abs(pt.y - c0.y) * 1.3; worst = Math.max(worst, probeShare(p, c0, eyH, eyH / 0.5625, b)); }
            const wb = worldBox(false), b2 = wb ? projBox(wb, p) : null;   // Dec 11 (H8, lemonade229 / cocoa230 work_hidden 10-12%): the gate's headOver is the share of the OBJECT's box (the probe skips steam / trail parts) the head covers, so a small object behind a big head disc passed the %-of-the-disc test; its own share counts too (x0.6: the 0.42 m disc is bigger than the real head)
            if (b2 && b2.front) worst = Math.max(worst, 0.6 * Math.max(0, Math.min(c0.x + rx, b2.x1) - Math.max(c0.x - rx, b2.x0)) * Math.max(0, Math.min(c0.y + ry, b2.y1) - Math.max(c0.y - ry, b2.y0)) / Math.max(1e-6, (b2.x1 - b2.x0) * (b2.y1 - b2.y0))); } }
        return worst; };
      // BUILD rule (Dec 8, face_covered): a result shot holds the object chest-low and on the side AWAY from the camera: sd = -(the side the camera is on, relative to him). Shrink first, then slide
      // it sideways that way (never toward the camera's side) until its box clears his face box.
      const camX = (poses[0].x + poses[1].x) / 2 - (at[0] + HX0), sd = camX >= 0 ? -1 : 1;
      // Dec 11 (H8, lemonade229: both arms straight sticks, he stands 0.4 m to the side of a work that sat in the middle of the table): the work first comes 0.2 m TOWARD him (sd < 0 side), so both shoulders are within reach and the elbows bend; only when his head then covers it does it slide away from him in steps
      let k = KSM, dx = hs * 0.2;
      setKs(k, dx);
      const cov = () => { covered(); return covered(); };   // H16 (lemonade229 shots 12 + 16, 12-13% measured while the first pass read 0.04): the first sweep of the times runs on the rig state of the previous camera / time (follow() settles the arms over a pass), so only the second sweep reads what the gate's frames show
      let cv = cov(), bestCfg = { cv, k, dx };   // Dec 11 (H10): the least-covered (scale, slide) seen is kept, so a reel whose head covers the work at every step still gets the best one the slides found (not the smallest scale tried last)
      const tryCfg = (kk: number, dd: number) => { k = kk; dx = dd; setKs(k, dx); cv = cov(); if (cv < bestCfg.cv - 1e-6) bestCfg = { cv, k, dx }; return cv <= 0.05; };
      if (cv > 0.05) { let ok = false;
        for (const d of [hs * 0.12, hs * 0.04, sd * 0.06, sd * 0.15, sd * 0.3, sd * 0.45, sd * 0.6, sd * 0.75, sd * 0.9, sd * 1.05, sd * 1.2]) { if (tryCfg(k, d)) { ok = true; break; } }
        for (const f of [0.8, 0.65, 0.55, 0.45]) { if (ok) break; for (const d of [dx, sd * 0.3, sd * 0.6, sd * 0.9, sd * 1.2]) { if (tryCfg(KSM * f, d)) { ok = true; break; } } }
        if (!ok) { k = bestCfg.k; dx = bestCfg.dx; setKs(k, dx); } }
    }
  }
  if (camP && camP.length === 3) {   // Dec 11 (tea228 / lemonade229 / cocoa230): a bystander whose body is hidden by a booth back while his head shows over it is hidden for this shot (never a floating head); a flat text plate that reads upside down for this camera is turned round (the LEAF & CO card)
    const at2 = c.heroAt, k2 = insert ? (arg as { dolly?: number }).dolly ?? 1 : 1, pa = insert ? ((arg as { pan?: number[] }).pan ?? [0, 0, 0]) : [0, 0, 0],   // a mid's arg.cam already holds the planner's dolly + pan (framing_slots.apply); an insert's is the base view the fit then dollies
     pn2 = new Vec(pa[0], pa[1], pa[2]);
    const L2 = new Vec(at2[0] + camP[2][0], at2[1] + camP[2][1], at2[2] + camP[2][2]);
    const cp2 = [camP[0], camP[1]].map((p) => new Vec(at2[0] + p[0], at2[1] + p[1], at2[2] + p[2]).sub(L2).multiplyScalar(k2).add(L2).add(pn2));
    let top1: THREE.Object3D = c.root; while (top1.parent) top1 = top1.parent; top1.updateMatrixWorld(true);
    if (!insert) { const cand = solids(top1, (o) => { for (let q: THREE.Object3D | null = o; q; q = q.parent) if (q === hero.root) return true; return false; }); top1.traverse((q) => { if (q.userData.extra && q.visible && (cp2.some((cm) => peeks(personVis([cm], q, cand))) || peeks(personVis([cp2[0].clone().add(cp2[1]).multiplyScalar(0.5)], q, cand)))) q.visible = false; }); }
    if (!insert) {   // Dec 11 (H8, lemonade229 shot 10: a brown stall pole + a row of fruit 1 m from the lens filled the right edge, near_intrusion 15%): the room's own scenery (not the act's stage: cull() judged that) that hangs above table height within NEAR_CULL m of the lens is hidden for this shot
      const sz = new Vec(), bb = new THREE.Box3(), pts = [cp2[0], cp2[1], cp2[0].clone().add(cp2[1]).multiplyScalar(0.5)];
      top1.traverse((o) => { const m = o as THREE.Mesh; if (!m.isMesh || o.userData.stepObj) return; const mt = m.material as THREE.MeshBasicMaterial | undefined; if (mt && ((mt.transparent && mt.opacity < 0.5) || mt.side === THREE.BackSide)) return;
        for (let q: THREE.Object3D | null = o; q; q = q.parent) { if (!q.visible || q === hero.root || q.userData.noOcc || q.userData.stepObj || q.userData.insertRig || q.userData.extra) return; }
        bb.setFromObject(m); if (bb.isEmpty() || bb.min.y < 0.9 + c.heroAt[1] || bb.getSize(sz).length() > 6) return;
        if (pts.some((p) => bb.distanceToPoint(p) < NEAR_CULL)) m.visible = false; });
    }
    nearGuard(top1, hero.root, [cp2[0], cp2[1], cp2[0].clone().add(cp2[1]).multiplyScalar(0.5)], L2.clone().add(pn2));   // H14: the last word, for EVERY shot kind: the probe's own near-plane test, run for the shot's cameras, hides what it would flag
    dropFloaters(top1);   // H15: whatever stood on a mesh the culls hid goes with it (the probe's floating_prop test)
    const mc = new THREE.PerspectiveCamera(62, 9 / 16, 0.05, 60); mc.position.copy(cp2[0]).add(cp2[1]).multiplyScalar(0.5); mc.lookAt(L2.clone().add(pn2)); mc.updateMatrixWorld(true);
    flipText(top1, mc);
  }
  { // H37 (card264 shot 4 object_buried 58%, H34-H36: a mid works 0.2 m nearer him and slides aside (dx), the note sat half outside the tray, its left rim / back rim 3 cm over the paper): the work surface (tray / board / cloth) follows the object's final spot
    const sx = (c as unknown as { dx?: number }).dx ?? 0, sz = insert ? 0 : DZ;
    if (sx || sz) for (const q of (G.userData.surfParts as THREE.Object3D[] | undefined) ?? []) { q.position.x += sx; q.position.z += sz; } }
  FITTING = false;
  return { tick: tickAt };
} });

export const HANDS_KINDS = Object.keys(BODY);
export const HANDS: Record<string, ActDef> = {};
for (const k of HANDS_KINDS) { HANDS["hand_" + k] = make(k, false); HANDS["hand_" + k + "_mid"] = make(k, true); }
