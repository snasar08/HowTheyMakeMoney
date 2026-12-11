// Dec 3 BUILD format (BUILD_SPEC.md): the home room that keeps getting built. Pieces (code things, library / kit models) stand at the spots of the "buildroom" set
// (sets.ts: p1..p12 on the floor, wall1..wall4 on the walls), the new ones pop in with a dust puff, and the camera frames the hero AND the newest piece.
import * as THREE from "three";
import { makeThing } from "./things3d";
import { toonMat, canvasTex, seeded, outline } from "./common";
import { makeExtra } from "./char";
import type { Char } from "./char";
import { lookFor } from "./crowd";
import { Hq, badgePlane } from "./hq";
import { foodStand, isFood } from "./food";
import { isProduct, productStand, productItem } from "./products";
import { nameSign, themeParkStand } from "./signs";

type V3 = [number, number, number];
export type AhBuildPiece = { name: string; at: string; scale?: number; rot?: number; text?: string; /** Dec 9 LIVE place track: kept in the list (so the pop-in indexes stay) but not drawn in this zone (a wall banner in the studio) */ skip?: boolean };
export type AhBuild = { pieces: AhBuildPiece[]; add?: number; hq?: Hq; theme?: import("./sets").RoomTheme };
export type BuildPiece = { g: THREE.Group; puff: THREE.Mesh[]; idx: number; name: string; at: string; x0: number; x1: number; z0: number; z1: number; y1: number; cx: number; cz: number; r: number; hidden?: boolean; skipped?: boolean; worker?: DeskWorker; home?: V3; veh?: boolean };
export type DeskWorker = { ch: Char; deskTop: number; kb: number; ph: number };
export type BuildSol = { ang: number; d: number; h: number; look: V3 } | null;

const WALL_ROT: Record<string, number> = { wall1: 0, wall2: 0, wall3: Math.PI / 2, wall4: -Math.PI / 2 };
/** small gadgets stand on a little table so they read from the camera (a laptop on the floor is a speck) */
const PEDESTAL = new Set(["laptop", "phone", "controller", "console", "headset", "mic", "camera", "cash", "cashstack", "coins", "goldbar", "chip", "gpu", "glasses", "medal", "crown", "ring", "key", "lock", "clock", "lightbulb", "legobrick", "puzzlecube", "coffee", "tradingcard", "notebookpc", "keyboard", "pcmouse", "desklamp", "tablelamp", "mug", "coffee_cup", "trophy", "globe", "robot", "drone", "chatbot", "books", "letter", "briefcase", "hanger", "satellite"]);
const PI = Math.PI;
const BIG: Record<string, number> = { souv_sapling_pot: 1.3, souv_trash_trophy: 1.2, souv_water_jug: 1.1, mould_machine: 1.9, car: 2.7, sportscar: 2.7, bus: 3, truck: 3, rocket: 2.8, house: 2.6, factory: 2.8, stadium: 3, plane: 3, yacht: 3, rollercoaster: 3, eiffeltower: 3, horse: 2.4, tv: 1.7, hoop: 2.4, chart: 1.9, fountain: 2.2, dome: 2.4, desk: 2.0, workbench: 2.1, sofa: 2.1, longsofa: 2.4, kitchencounter: 2.2, bigfridge: 2.2, tvstand: 1.9 };
const fitOf = (p: AhBuildPiece): number => /^wall/.test(p.at) ? Math.min(3.0, (p.scale ?? 1) * 2.1) : (p.scale ?? 1) * ( PEDESTAL.has(p.name) ? 0.95 : BIG[p.name] ?? 1.55);



const VEH = new Set(["car", "sportscar", "bus", "truck", "van", "taxi", "bike", "scooter", "cart", "trolley"]);   // wheeled in through the door, not popped
/** a brick-moulding machine: hopper, press, slot and a tray of fresh bricks (the line named a machine / moulding / factory) */
const mouldMachine = (): THREE.Group => {
  const g = new THREE.Group(), add = (w: number, h: number, d: number, col: string, x: number, y: number, z: number) => mb(g, w, h, d, col, x, y, z, 0.02);
  add(1.1, 1.3, 0.75, "#59606e", 0, 0.65, 0); add(1.14, 0.1, 0.8, "#2b2f3a", 0, 1.35, 0); add(0.85, 0.32, 0.6, "#d01012", 0, 1.56, 0); add(0.62, 0.17, 0.04, "#14141c", 0, 0.8, 0.39);
  add(1.0, 0.05, 0.5, "#c8ccd6", 0, 0.6, 0.65); [["#d01012", -0.3], ["#ffd500", 0], ["#2a7de0", 0.3]].forEach(([col, x]) => add(0.26, 0.14, 0.16, col as string, x as number, 0.69, 0.65));
  add(0.06, 0.5, 0.06, "#c8ccd6", -0.62, 0.95, 0.3);
  return g;
};
/** a carpenter's workbench: planks, a saw, painted wooden blocks and a wooden duck (the line named a carpenter / wood / workshop) */
const carpenterBench = (): THREE.Group => {
  const g = new THREE.Group(), add = (w: number, h: number, d: number, col: string, x: number, y: number, z: number) => mb(g, w, h, d, col, x, y, z, 0.02);
  add(2.4, 0.1, 0.9, "#b97a3c", 0, 0.9, 0); for (const x of [-1.1, 1.1]) for (const z of [-0.35, 0.35]) add(0.1, 0.86, 0.1, "#8a5a30", x, 0.43, z); add(2.2, 0.05, 0.7, "#8a5a30", 0, 0.3, 0);
  add(0.8, 0.05, 0.26, "#d9b27a", 0.6, 0.98, -0.2); add(0.7, 0.05, 0.24, "#c99a62", 0.62, 1.03, -0.2); add(0.75, 0.13, 0.012, "#c8ccd6", -0.55, 0.99, 0.2); add(0.16, 0.14, 0.05, "#7a4a22", -0.95, 1.0, 0.2);
  [["#e5233b", -0.1], ["#2a7de0", 0.1], ["#ffc21f", 0.3]].forEach(([col, x]) => add(0.14, 0.14, 0.14, col as string, x as number, 1.02, -0.25));
  const duck = new THREE.Mesh(new THREE.SphereGeometry(0.17, 12, 10), toonMat("#e6b86a")); duck.scale.set(1.2, 0.85, 0.9); duck.position.set(-0.1, 1.15, 0.1); outline(duck, 0.015); g.add(duck);
  const head = new THREE.Mesh(new THREE.SphereGeometry(0.1, 10, 8), toonMat("#e6b86a")); head.position.set(0.06, 1.33, 0.1); outline(head, 0.012); g.add(head); add(0.1, 0.04, 0.06, "#d9602a", 0.17, 1.32, 0.1);
  return g;
};
/** Dec 4 LIVE souvenirs he brings home from a trip (procedural, no library part): a sapling in a pot, a trash-bag trophy, a water jug */
const souvenirPiece = (name: string): THREE.Group => {
  const g = new THREE.Group(), add = (w: number, h: number, d: number, col: string, x: number, y: number, z: number) => mb(g, w, h, d, col, x, y, z, 0.02);
  const cy = (rt: number, rb: number, h: number, col: string, x: number, y: number, z: number) => { const m = new THREE.Mesh(new THREE.CylinderGeometry(rt, rb, h, 18), toonMat(col)); m.position.set(x, y, z); outline(m, 0.02); g.add(m); return m; };
  const sp = (r: number, col: string, x: number, y: number, z: number, sy = 1) => { const m = new THREE.Mesh(new THREE.SphereGeometry(r, 14, 10), toonMat(col)); m.position.set(x, y, z); m.scale.y = sy; outline(m, 0.02); g.add(m); return m; };
  if (name === "souv_sapling_pot") { cy(0.34, 0.26, 0.42, "#c2693a", 0, 0.21, 0); cy(0.36, 0.36, 0.06, "#a8532c", 0, 0.45, 0); cy(0.3, 0.3, 0.03, "#5a3a22", 0, 0.47, 0); cy(0.03, 0.04, 0.6, "#7a5230", 0, 0.78, 0); sp(0.22, "#3fae4a", 0, 1.15, 0); sp(0.15, "#56c85f", 0.2, 1.0, 0.05); sp(0.15, "#56c85f", -0.19, 1.02, -0.05); }
  else if (name === "souv_trash_trophy") { add(0.7, 0.14, 0.7, "#c9a227", 0, 0.07, 0); add(0.5, 0.5, 0.5, "#e8c34a", 0, 0.39, 0); sp(0.34, "#1c2430", 0, 0.98, 0, 1.15); cy(0.06, 0.1, 0.16, "#1c2430", 0, 1.38, 0); add(0.34, 0.1, 0.02, "#2d9cdb", 0, 0.39, 0.26); sp(0.12, "#e86a6a", 0.2, 0.9, 0.28, 0.8); }
  else { cy(0.32, 0.36, 0.08, "#b9c0cc", 0, 0.04, 0); cy(0.3, 0.3, 0.72, "#58b8f5", 0, 0.44, 0); cy(0.14, 0.3, 0.2, "#58b8f5", 0, 0.9, 0); cy(0.16, 0.16, 0.12, "#2d9cdb", 0, 1.06, 0); const h = new THREE.Mesh(new THREE.TorusGeometry(0.16, 0.035, 8, 16, PI), toonMat("#2d9cdb")); h.position.set(0.3, 0.55, 0); h.rotation.z = -PI / 2; outline(h, 0.015); g.add(h); add(0.3, 0.08, 0.02, "#ffffff", 0, 0.46, 0.3); }
  return g;
};
/** the company's own desk (hq.family): never the stock desk model */
const brandDesk = (hq: Hq): THREE.Group => {
  const g = new THREE.Group(), C = hq.colors, top = 0.78; g.name = "brand_desk";
  const add = (w: number, h: number, d: number, col: string, x: number, y: number, z: number) => mb(g, w, h, d, col, x, y, z, 0.02);
  if (hq.family === "round") { const t = new THREE.Mesh(new THREE.CylinderGeometry(0.95, 0.95, 0.07, 28), toonMat(C.accent)); t.position.y = top; outline(t, 0.02); g.add(t); const l = new THREE.Mesh(new THREE.CylinderGeometry(0.16, 0.3, top, 14), toonMat(C.dark)); l.position.y = top / 2; outline(l, 0.02); g.add(l); }
  else if (hq.family === "bench") { add(2.7, 0.07, 0.75, C.mid, 0, top, 0); add(2.7, 0.04, 0.78, C.accent, 0, top - 0.06, 0); for (const x of [-1.25, 0, 1.25]) add(0.06, top, 0.7, C.dark, x, top / 2, 0); }
  else if (hq.family === "pod") { add(2.0, 0.07, 1.0, C.light, 0, top, 0); add(2.0, 0.9, 0.06, C.dark, 0, top + 0.47, -0.5); add(2.04, 0.06, 0.08, C.accent, 0, top + 0.94, -0.5); add(0.06, top, 0.9, C.dark, -0.9, top / 2, 0); add(0.06, top, 0.9, C.dark, 0.9, top / 2, 0); }
  else { add(2.0, 0.08, 0.95, C.dark, 0, top, 0); add(2.04, 0.04, 0.99, C.accent, 0, top - 0.06, 0); add(0.08, top, 0.9, C.accent, -0.9, top / 2, 0); add(0.08, top, 0.9, C.accent, 0.9, top / 2, 0); }
  return g;
};

// ---------------- desk workers: every desk gets a seated coworker typing at it (varied skin tones and shirts) ----------------
const SHIRTS = ["#4a6fa5", "#e5233b", "#3f7f6a", "#ffc21f", "#c77dff", "#e8e8ee", "#ff8a1a", "#2a9df4", "#a5513a", "#3fbf6a"];
const DOWN = new THREE.Vector3(0, -1, 0), _q = new THREE.Quaternion(), _q2 = new THREE.Quaternion();
function ik(c: Char, side: "l" | "r", tgt: THREE.Vector3, pole: V3) {
  const hand = c.hand(side), el = hand.parent!, sh = el.parent!;
  const L1 = el.position.length(), L2 = hand.position.length(), P0 = sh.position;
  const v = tgt.clone().sub(P0); let D = v.length(); D = Math.min(Math.max(D, 0.12), L1 + L2 - 0.004);
  const dir = v.normalize(), pl = new THREE.Vector3(...pole);
  const aa = (L1 * L1 - L2 * L2 + D * D) / (2 * D), h = Math.sqrt(Math.max(0, L1 * L1 - aa * aa));
  const perp = pl.clone().addScaledVector(dir, -pl.dot(dir)).normalize();
  const E = P0.clone().addScaledVector(dir, aa).addScaledVector(perp, h);
  sh.quaternion.setFromUnitVectors(DOWN, E.clone().sub(P0).normalize());
  const hp = P0.clone().addScaledVector(dir, D);
  _q.copy(sh.quaternion).invert(); _q2.setFromUnitVectors(DOWN, hp.sub(E).normalize());
  el.quaternion.copy(_q.multiply(_q2));
}
const mb = (parent: THREE.Object3D, w: number, h: number, d: number, col: string, x: number, y: number, z: number, ink = 0.015) => {
  const m = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), toonMat(col)); m.position.set(x, y, z); m.castShadow = true; if (ink) outline(m, ink); parent.add(m); return m;
};
const deskWorker = (g: THREE.Group, thRoot: THREE.Object3D, k: number, idx: number, hq?: Hq): DeskWorker => {
  thRoot.updateMatrixWorld(true);
  const bb = new THREE.Box3().setFromObject(thRoot), gw = new THREE.Vector3(); g.getWorldPosition(gw);
  const top = Math.min(0.95, Math.max(0.7, bb.max.y - gw.y)), dep = Math.max(0.7, bb.max.z - bb.min.z), r = seeded(idx * 29 + 11);
  const look = lookFor(r, "worker", hq ? [hq.colors.accent, hq.colors.dark][idx % 2] : SHIRTS[(idx * 3 + 1) % SHIRTS.length]);
  if (hq) { look.text = hq.text.toUpperCase().slice(0, 9); look.trim = hq.colors.dark; look.flat = true; }   // shirts carry the name (plain text)
  const ch = makeExtra(look), zc = -(dep / 2) - 0.32;
  ch.root.position.set(0, -0.12, zc); ch.root.rotation.y = 0; ch.root.scale.setScalar(1.05); ch.root.userData.noFly = true; ch.root.userData.extra = true;
  g.add(ch.root);
  mb(g, 0.55, 0.06, 0.5, "#2b2f3a", 0, 0.5, zc + 0.02); mb(g, 0.5, 0.55, 0.06, "#2b2f3a", 0, 0.82, zc - 0.28); mb(g, 0.06, 0.5, 0.06, "#555", 0, 0.25, zc + 0.02, 0);   // chair
  const kb = top + 0.03, mx = (idx % 2 ? 1 : -1) * 0.5;
  mb(g, 0.5, 0.025, 0.2, "#d7dbe6", -mx * 0.15, kb, -dep * 0.1, 0.008);   // keyboard
  const mon = new THREE.Group(); mon.position.set(mx, top, -dep * 0.12); mon.rotation.y = -mx * 0.5; g.add(mon);
  mb(mon, 0.6, 0.4, 0.05, "#1c1c24", 0, 0.36, 0, 0.01); mb(mon, 0.07, 0.16, 0.07, "#1c1c24", 0, 0.08, 0, 0);
  const rr = seeded(idx * 7 + 5), cols = ["#35e08a", "#5aff9a", "#b6ff6a", "#7affd8", "#e8fff0"];
  const tex = canvasTex(256, 170, (c2) => { c2.fillStyle = "#07120c"; c2.fillRect(0, 0, 256, 170); for (let i = 0; i < 12; i++) { c2.fillStyle = cols[Math.floor(rr() * cols.length)]; c2.fillRect(12 + Math.floor(rr() * 3) * 16, 10 + i * 13, 40 + rr() * 150, 7); } });
  const scr = new THREE.Mesh(new THREE.PlaneGeometry(0.54, 0.34), new THREE.MeshBasicMaterial({ map: tex, toneMapped: false })); scr.position.set(0, 0.36, 0.03); mon.add(scr);
  if (hq) {   // a brand mug with the badge on the desk
    const mug = new THREE.Mesh(new THREE.CylinderGeometry(0.07, 0.065, 0.12, 14), toonMat(hq.colors.accent)); mug.position.set(-mx * 0.8, top + 0.06, -dep * 0.05); outline(mug, 0.008); g.add(mug);
    const bp = badgePlane(hq, 0.1, false); bp.position.set(-mx * 0.8, top + 0.06, -dep * 0.05 + 0.072); g.add(bp);
  }
  return { ch, deskTop: top, kb: -dep * 0.1, ph: r() * 6 };
};
const _t = new THREE.Vector3();
const tickWorker = (g: THREE.Group, w: DeskWorker, ts: number) => {
  const t = ts + w.ph, ch = w.ch;
  ch.set(t, "sit", Math.sin(t * 0.7) > 0.8 ? "grin" : "focus");
  ch.root.updateMatrixWorld(true); g.updateMatrixWorld(true);
  const rig = ch.root.children[0] as THREE.Group;
  for (const sd of ["l", "r"] as const) {
    const s = sd === "r" ? 1 : -1, ph = t * 11 + (sd === "l" ? 0 : Math.PI), hop = Math.max(0, Math.sin(ph)) * 0.04;
    _t.set(s * 0.1 + Math.sin(t * 2 + s) * 0.03, w.deskTop + 0.09 + hop, w.kb + Math.sin(t * 3 + s * 2) * 0.03);
    g.localToWorld(_t); rig.worldToLocal(_t);
    ik(ch, sd, _t, [s * 1.2, -0.5, -0.3]);
  }
};
const wallScreen = (g: THREE.Group, thRoot: THREE.Object3D, idx: number, text?: string) => {
  thRoot.updateMatrixWorld(true);
  const bb = new THREE.Box3().setFromObject(thRoot), gw = new THREE.Vector3(); g.getWorldPosition(gw);
  const w = Math.max(0.8, bb.max.x - bb.min.x) * 0.86, h = Math.max(0.5, bb.max.y - bb.min.y) * 0.78, cy0 = (bb.min.y + bb.max.y) / 2 - gw.y, front = bb.max.z - gw.z + 0.02;
  const rr = seeded(idx * 41 + 3), W = 512, H = Math.round(512 * h / w);
  const tex = canvasTex(W, H, (c2) => {
    c2.fillStyle = "#0b1a33"; c2.fillRect(0, 0, W, H);
    c2.strokeStyle = "#1f3b66"; c2.lineWidth = 2; for (let i = 1; i < 8; i++) { c2.beginPath(); c2.moveTo(0, (H * i) / 8); c2.lineTo(W, (H * i) / 8); c2.stroke(); }
    const cols = ["#35e08a", "#ffc21f", "#2a9df4", "#ff6fa5"];
    for (let i = 0; i < 9; i++) { const bh = 30 + rr() * (H * 0.5); c2.fillStyle = cols[i % 4]; c2.fillRect(30 + i * 52, H - 30 - bh, 36, bh); }
    c2.strokeStyle = "#fff4e0"; c2.lineWidth = 6; c2.beginPath(); c2.moveTo(20, H * 0.7); for (let i = 1; i < 9; i++) c2.lineTo(20 + i * 58, H * (0.7 - 0.06 * i - rr() * 0.08)); c2.stroke();
    if (text) { c2.fillStyle = "#fff4e0"; c2.font = "900 64px Arial Black, Arial, sans-serif"; c2.textAlign = "center"; c2.fillText(text.slice(0, 14), W / 2, 80); }
  });
  const m = new THREE.Mesh(new THREE.PlaneGeometry(w, h), new THREE.MeshBasicMaterial({ map: tex, toneMapped: false })); m.position.set(0, cy0, front); g.add(m);
};

/** put every piece at its spot (pop animation is driven by tickPieces) */
export const buildPieces = (root: THREE.Group, spots: Record<string, V3>, build: AhBuild): BuildPiece[] => {
  const puffGeo = new THREE.SphereGeometry(1, 8, 6);
  { const prods = build.pieces.filter((q) => isProduct(q.name));   // Dec 4 (Nintendo: "the room doesn't visibly grow"): every product shown stays on a display shelf along the back wall: a lineup that grows line by line
    if (prods.length && build.hq) {
      const sh = new THREE.Group(); sh.name = "display_shelf"; const n = prods.length, w = 1.0 + n * 0.95;
      const board = new THREE.Mesh(new THREE.BoxGeometry(w, 0.07, 0.45), new THREE.MeshBasicMaterial({ color: build.hq.colors.accent })); board.name = "display_board"; board.position.set(0, 1.45, -5.55); sh.add(board);
      for (const x of [-w / 2 + 0.1, w / 2 - 0.1]) { const leg = new THREE.Mesh(new THREE.BoxGeometry(0.06, 1.4, 0.06), new THREE.MeshBasicMaterial({ color: build.hq.colors.dark })); leg.name = "display_leg"; leg.position.set(x, 0.72, -5.55); sh.add(leg); }
      prods.forEach((q, i) => { const it = productItem(q.name as never, build.hq!.colors.accent, build.hq!.colors.dark); it.scale.setScalar(1.7); it.position.set(-w / 2 + 0.6 + i * 0.95, 1.5 + 0.2, -5.5); it.rotation.y = -0.15; sh.add(it); });
      root.add(sh);
    } }
  if (build.hq && build.pieces.length) {   // Dec 4 (Chipotle: "the room looks the same from shot 4 to 31"): the room visibly GROWS with every line: one more brand pennant on the bunting across the back wall per piece added so far
    const gb = new THREE.Group(); gb.name = "growth_bunting"; const n = Math.min(14, build.pieces.length);
    const cord = new THREE.Mesh(new THREE.BoxGeometry(1 + n * 0.5, 0.025, 0.025), new THREE.MeshBasicMaterial({ color: "#2a2a30" })); cord.position.set(0, 3.62, -6.0); gb.add(cord);
    for (let i = 0; i < n; i++) {
      const side = i % 2 ? 1 : -1, x = side * (0.3 + Math.floor(i / 2) * 0.5 + (i % 2 ? 0 : 0)), pen = new THREE.Mesh(new THREE.ConeGeometry(0.2, 0.46, 3), new THREE.MeshBasicMaterial({ color: i % 2 ? build.hq.colors.accent : build.hq.colors.light }));
      pen.rotation.z = Math.PI; pen.position.set(x, 3.38, -5.98); pen.name = "pennant"; gb.add(pen);
    }
    root.add(gb);
  }
  return build.pieces.map((pc, idx) => {
    const sp = spots[pc.at] ?? spots.p1 ?? [3, 0, -2], wall = /^wall/.test(pc.at), g = new THREE.Group();
    g.name = pc.name;      // a named piece: the probe's unnamed-big-object rule knows it
    g.position.set(sp[0], sp[1], sp[2]);
    g.rotation.y = pc.rot ?? (wall ? WALL_ROT[pc.at] ?? 0 : Math.atan2(-sp[0], -sp[2]) * 0.7);   // floor pieces turn toward the hero
    const own = !!build.hq && !wall && pc.name === "desk", th = own ? { root: brandDesk(build.hq!), size: 2 } : pc.name === "workbench" && !wall ? { root: carpenterBench(), size: 2 } : pc.name === "mould_machine" && !wall ? { root: mouldMachine(), size: 2 } : pc.name.startsWith("souv_") && !wall ? { root: souvenirPiece(pc.name), size: 1.4 } : isFood(pc.name) && !wall ? { root: foodStand(pc.name), size: 2 } : isProduct(pc.name) && !wall ? { root: productStand(pc.name, build.hq?.colors.accent, build.hq?.colors.dark), size: 2 } : (pc.name === "theme_park" || pc.name === "mini_town") && !wall ? { root: themeParkStand(build.hq?.colors.accent, build.hq?.colors.dark, pc.name === "mini_town", build.hq?.kind, build.hq?.text), size: 2 } : pc.name === "name_sign" ? { root: nameSign(pc.text ?? build.hq?.text ?? "NAME", build.hq?.colors.dark, build.hq?.colors.accent), size: 2 } : makeThing(pc.name, { text: wall ? undefined : pc.text }), fit = fitOf(pc), ped = !wall && PEDESTAL.has(pc.name);
    th.root.updateMatrixWorld(true);
    const sz = new THREE.Box3().setFromObject(th.root).getSize(new THREE.Vector3()), mx = Math.max(0.05, sz.x, sz.y, sz.z);
    let k = fit / mx; if (sz.y * k > 2.7) k = 2.7 / sz.y;   // never taller than the room allows
    th.root.scale.setScalar(k);
    if (ped) {
      const w = Math.max(0.9, Math.min(1.4, sz.x * k * 1.1, 1.4)), top = new THREE.Mesh(new THREE.BoxGeometry(w, 0.1, w * 0.85), toonMat("#b98a5c")), leg = new THREE.Mesh(new THREE.BoxGeometry(w * 0.86, 0.66, w * 0.7), toonMat("#8a5a36"));
      top.position.y = 0.7; leg.position.y = 0.33; top.castShadow = leg.castShadow = true; g.add(top, leg); th.root.position.y = 0.75;
    }
    g.add(th.root); root.add(g);
    if (pc.skip) g.visible = false;      // Dec 9: not drawn in this LIVE zone
    // a monitor standing on a desk of the same spot is replaced by our own small one (below): the worker behind it must stay visible
    const hiddenMon = !!pc.skip || (pc.name === "pcmonitor" || pc.name === "monitor") && build.pieces.some((o) => o.at === pc.at && (o.name === "desk" || o.name === "workbench"));
    let worker: DeskWorker | undefined;
    if (hiddenMon) th.root.visible = false;
    if (!wall && pc.name === "desk" && !pc.skip) worker = deskWorker(g, th.root, k, idx, build.hq);
    if (wall && /screen|tv|flat|monitor/.test(pc.name)) wallScreen(g, th.root, idx, pc.text);
    g.updateMatrixWorld(true);
    const bb = hiddenMon ? new THREE.Box3(new THREE.Vector3(sp[0], 0, sp[2]), new THREE.Vector3(sp[0], 0, sp[2])) : new THREE.Box3().setFromObject(g);
    const puff: THREE.Mesh[] = [];
    const bw = Math.max(bb.max.x - bb.min.x, bb.max.z - bb.min.z);
    for (let i = 0; i < 7; i++) {
      const m = new THREE.Mesh(puffGeo, new THREE.MeshBasicMaterial({ color: "#fff4e0", transparent: true, opacity: 0, depthWrite: false, fog: false }));
      m.visible = false; m.userData.a = (i / 7) * Math.PI * 2 + 0.4; m.userData.w = bw; m.renderOrder = 6; root.add(m); m.position.set(sp[0], sp[1], sp[2]); puff.push(m);
    }
    return { g, puff, idx, name: pc.name, at: pc.at, x0: bb.min.x, x1: bb.max.x, z0: bb.min.z, z1: bb.max.z, y1: bb.max.y, cx: (bb.min.x + bb.max.x) / 2, cz: (bb.min.z + bb.max.z) / 2, r: hiddenMon ? 0 : bw / 2, hidden: hiddenMon, skipped: !!pc.skip, worker, home: [sp[0], sp[1], sp[2]], veh: VEH.has(pc.name) };
  });
};

/** pieces with idx >= add pop in (scale 0 -> 1.1 -> 1 in ~0.4 s, staggered, with a dust puff) unless `fresh` is false (a later shot of the same line: already there) */
export const tickPieces = (pieces: BuildPiece[] | undefined, add: number, fresh: boolean, ts: number) => {
  for (const p of pieces ?? []) {
    if (p.skipped) { p.g.visible = false; p.puff.forEach((m) => { m.visible = false; }); continue; }      // Dec 10: a piece skipped in this zone stays hidden with its worker / monitor (the pop-in used to switch the group back on)
    const isNew = fresh && add >= 0 && p.idx >= add, t = ts - 0.12 - (p.idx - add) * 0.16;
    if (p.veh && p.home) {   // a vehicle is wheeled in through the door, then settles (no pop)
      const w = isNew ? Math.max(0, Math.min(1, t / 1.0)) : 1, e = 1 - (1 - w) ** 2;
      p.g.scale.setScalar(1); p.g.visible = !isNew || t > -0.001; p.g.position.set(p.home[0] * e, p.home[1], -6.3 + (p.home[2] + 6.3) * e); p.g.rotation.z = isNew && w < 1 ? Math.sin(w * 18) * 0.02 : 0; p.puff.forEach((m) => { m.visible = false; });
      continue;
    }
    const u = Math.max(0, Math.min(1, t / 0.42));
    const k = !isNew ? 1 : u <= 0 ? 0.001 : u < 0.65 ? 1.1 * Math.sin((u / 0.65) * Math.PI / 2) : 1.1 - 0.1 * ((u - 0.65) / 0.35);
    p.g.scale.setScalar(Math.max(0.001, k)); p.g.visible = !isNew || t > -0.001;
    if (p.worker && p.g.visible) tickWorker(p.g, p.worker, ts);
    const a = isNew ? t : -1;
    p.puff.forEach((m) => {
      const on = a > 0 && a < 0.7; m.visible = on; if (!on) return;
      const w = m.userData.w as number, ang = m.userData.a as number, r = 0.15 + a * 1.6 * (0.5 + w / 3);
      m.position.set(p.g.position.x + Math.cos(ang) * r, 0.15 + a * 0.6, p.g.position.z + Math.sin(ang) * r);
      m.scale.setScalar(0.12 + a * 0.45); (m.material as THREE.MeshBasicMaterial).opacity = 0.75 * (1 - a / 0.7);
    });
  }
};

// ---------------- camera: the hero AND the newest piece in frame ----------------
// Dec 3 round 2 (Montra Explains): the lens sits at chest height close to the hero. Hero (feet to hair) fills fr x 2 of the frame in the medium views, the floor under his
// feet never takes more than ~25 % of the frame (feet land at NDC y -0.5: the pitch is solved), the newest piece is framed only as far as that allows.
const BV: Record<string, { d: number; h: number; off: number; full: boolean; fr: number }> = {
  face: { d: 3.0, h: 1.5, off: 6, full: false, fr: 0.62 }, cu: { d: 3.3, h: 1.45, off: 9, full: false, fr: 0.58 }, hook: { d: 3.6, h: 1.4, off: 8, full: false, fr: 0.55 },
  ms: { d: 4.0, h: 1.2, off: 12, full: false, fr: 0.45 }, msL: { d: 4.0, h: 1.2, off: 18, full: false, fr: 0.45 }, msR: { d: 4.0, h: 1.2, off: 18, full: false, fr: 0.45 },
  thirdL: { d: 4.3, h: 1.15, off: 14, full: false, fr: 0.42 }, thirdR: { d: 4.3, h: 1.15, off: 14, full: false, fr: 0.42 }, ots: { d: 4.4, h: 1.3, off: 26, full: false, fr: 0.42 },
  low: { d: 4.2, h: 0.7, off: 12, full: false, fr: 0.42 }, worm: { d: 4.2, h: 0.5, off: 14, full: false, fr: 0.42 },
  wide: { d: 6.0, h: 1.3, off: 14, full: true, fr: 0.3 }, wideL: { d: 6.0, h: 1.3, off: 22, full: true, fr: 0.3 }, wideR: { d: 6.0, h: 1.3, off: 22, full: true, fr: 0.3 }, ws: { d: 7.0, h: 1.5, off: 12, full: true, fr: 0.26 },
  wideLow: { d: 6.0, h: 0.8, off: 16, full: true, fr: 0.3 }, hi: { d: 6.5, h: 2.6, off: 10, full: true, fr: 0.28 }, hi2: { d: 6.0, h: 2.4, off: 20, full: true, fr: 0.28 }, top: { d: 6.0, h: 2.8, off: 14, full: true, fr: 0.28 },
};
const PROBE = new THREE.PerspectiveCamera(40, 1080 / 1920, 0.1, 400), PV = new THREE.Vector3();
const proj = (x: number, y: number, z: number) => PV.set(x, y, z).project(PROBE).clone();
const FEET_NDC = -0.58;   // the floor below the hero's feet is at most a quarter of the frame

/** pitch the lens (look.y) so the hero's feet land at FEET_NDC; returns the look point */
const pitchLook = (cam: V3, lookXZ: [number, number], hero: V3, fov: number, feet = FEET_NDC): V3 => {
  PROBE.fov = fov; PROBE.updateProjectionMatrix(); PROBE.position.set(...cam);
  let lo = -1, hi = 4;
  for (let i = 0; i < 14; i++) {
    const m = (lo + hi) / 2; PROBE.lookAt(lookXZ[0], m, lookXZ[1]); PROBE.updateMatrixWorld(true);
    const ft = proj(hero[0], hero[1], hero[2]);
    if (ft.y > feet) lo = m; else hi = m;   // feet too high in frame -> look higher moves them down
  }
  return [lookXZ[0], (lo + hi) / 2, lookXZ[1]];
};
export const ACT_FR: Record<string, number> = { mocap_suit: 0.4, type_code: 0.42, point_map: 0.42, carry_box: 0.42, watch_counter: 0.42, hand_disc: 0.45, high_five: 0.4, push_button: 0.42, cut_ribbon: 0.4, cash_cart: 0.4, sand_wood: 0.42, mould_bricks: 0.42, staff_in: 0.42, eat_bite: 0.42, hang_sign: 0.42, place_model: 0.42, show_product: 0.42, play_game: 0.42 };
/** an act / explicit shot in the buildroom: dolly along the lens->hero ray until the hero is big enough, drop to chest height, and pitch so the floor stays small */
export const frameFix = (pos: V3, look: V3, fov: number, hero: V3, hy: number, fr: number, feet = FEET_NDC): { pos: V3; look: V3 } => {
  PROBE.fov = fov; PROBE.updateProjectionMatrix();
  const head = hero[1] + hy + 0.4, mid = hero[1] + (head - hero[1]) * 0.5;
  let p: V3 = [pos[0], Math.min(pos[1], hero[1] + 1.55), pos[2]];
  for (let it = 0; it < 14; it++) {
    const lk = pitchLook(p, [look[0], look[2]], hero, fov, feet);
    PROBE.position.set(...p); PROBE.lookAt(...lk); PROBE.updateMatrixWorld(true);
    const top = proj(hero[0], head, hero[2]), bot = proj(hero[0], hero[1], hero[2]);
    const frac = Math.abs(top.y - bot.y) / 2;
    if (top.z > 1 || frac >= fr || frac < 0.01) break;
    const kk = Math.max(0.8, frac / fr), dx = p[0] - hero[0], dz = p[2] - hero[2];
    if (Math.hypot(dx, dz) < 2.1) break;
    p = [hero[0] + dx * kk, mid + (p[1] - mid) * kk, hero[2] + dz * kk];
  }
  let out = { pos: p, look: pitchLook(p, [look[0], look[2]], hero, fov, feet) };
  for (const bl of [0.5, 0.3, 0]) {   // keep the hero near the middle: props beside him come second
    const lx: [number, number] = [hero[0] + (look[0] - hero[0]) * bl, hero[2] + (look[2] - hero[2]) * bl];
    out = { pos: p, look: pitchLook(p, lx, hero, fov, feet) };
    PROBE.position.set(...p); PROBE.lookAt(...out.look); PROBE.updateMatrixWorld(true);
    if (Math.abs(proj(hero[0], hero[1] + 1, hero[2]).x) <= 0.5) break;
  }
  return out;
};

/** Dec 10 round 2 (LIVE cloud 48707446678: face_cut / bystander_big on messi 5, oprah 12 / 13 although alt.k >= 1.0): a two-person act is framed on the PAIR at render time, whatever alt / zoom / side / the hero-size rules did before.
 *  PAIR_AT = [hero dx, partner dx] from heroAt (acts/biz.ts handshake_deal). The lens dollies back along the ray to the pair's midpoint until both whole bodies (+0.32 m of arm / head) sit inside +-PAIR_EDGE, never below PAIR_MIN_FR of the frame height for the hero. */
export const PAIR_AT: Record<string, [number, number]> = { handshake_deal: [0.25, 0.95] };
const PAIR_EDGE = 0.86, PAIR_MIN_FR = 0.3;
/** Dec 11 (oprah 13, cloud 48717244822: face_dark luma 33, his face 50 deg off the lens): the hero stands turned toward his partner (+x), so the lens must sit on the partner's side or his face is a dark profile: azimuth (from +z toward +x) >= this */
const PAIR_AZ_MIN: Record<string, number> = { handshake_deal: 0.4 };
/** Dec 11 (oprah 12 / 13: the pad of +0.32 m was a body, not a head: the chibi head is ~0.9 m wide, the partner's face was cut and he filled 26-37% of the frame): `fit(cam)` is the gate's own bystander measure on the real scene (probe.bystanderFit), tested at every dolly step */
export const pairFix = (pos: V3, look: V3, fov: number, heroAt: V3, hy: number, kind: string, feet = FEET_NDC, fit?: (cam: THREE.PerspectiveCamera) => boolean): { pos: V3; look: V3 } | null => {
  const pr = PAIR_AT[kind]; if (!pr) return null;
  PROBE.fov = fov; PROBE.updateProjectionMatrix();
  const mx = heroAt[0] + (pr[0] + pr[1]) / 2, mid: V3 = [mx, heroAt[1], heroAt[2]];
  const dir0 = [pos[0] - mx, pos[2] - heroAt[2]]; const d0 = Math.hypot(dir0[0], dir0[1]) || 1;
  const az0 = Math.atan2(dir0[0], dir0[1]), azMin = PAIR_AZ_MIN[kind];
  // Dec 11 (messi 5, cloud 48730028237: subject_occluded 73-75%): the lens on the partner's side puts HIM between the lens and the hero, so the azimuth is searched too: the floor first (his face reads), then the lens swings back toward square-on (0) and across, every candidate dollied back until the gate's own measures hold (pair inside the frame, bystander, subject visible)
  const azs = [azMin === undefined ? az0 : Math.max(az0, azMin)]; if (fit) for (const d of [0.12, 0.24, 0.36, 0.48, 0.6]) { const a = azs[0] - d; if (!azs.some((x) => Math.abs(x - a) < 0.05)) azs.push(a); }
  let first: { pos: V3; look: V3 } | null = null;
  for (const az of azs) {
    const dir = [Math.sin(az) * d0, Math.cos(az) * d0];
    let best: { pos: V3; look: V3 } | null = null;
    for (let it = 0; it <= 40; it++) {
      const k = 1 + it * 0.06, d = Math.max(2.1, d0) * k, p: V3 = [mx + (dir[0] / d0) * d, Math.min(pos[1], heroAt[1] + 1.55), heroAt[2] + (dir[1] / d0) * d];
      const lk = pitchLook(p, [mx, heroAt[2]], mid, fov, feet);
      PROBE.position.set(...p); PROBE.lookAt(...lk); PROBE.updateMatrixWorld(true);
      let ok = true, xm = 0;
      for (const [x, y] of [[heroAt[0] + pr[0] - 0.32, hy + 0.3], [heroAt[0] + pr[0] - 0.32, 0.3], [heroAt[0] + pr[1] + 0.32, hy + 0.3], [heroAt[0] + pr[1] + 0.32, 0.3]]) { const q = proj(x, heroAt[1] + y, heroAt[2]); xm = Math.max(xm, Math.abs(q.x)); if (q.z > 1) ok = false; }
      const top = proj(heroAt[0] + pr[0], heroAt[1] + hy + 0.3, heroAt[2]), bot = proj(heroAt[0] + pr[0], heroAt[1], heroAt[2]), fr = Math.abs(top.y - bot.y) / 2;
      best = { pos: p, look: lk };
      if (ok && xm <= PAIR_EDGE && (!fit || fit(PROBE))) return best;
      if (fr < PAIR_MIN_FR) break;
    }
    first = first ?? best;
  }
  return first;
};

const solve = (view: string, a: number, hero: V3, hy: number, fov: number, pieces: BuildPiece[], fresh: BuildPiece[], tier: number): BuildSol => {
  const bv = BV[view] ?? BV.ms, pref = /L$/.test(view) ? -1 : /R$/.test(view) ? 1 : ((a >> 1) & 1) ? 1 : -1;
  const tx = fresh.reduce((s, p) => s + p.cx, 0) / fresh.length, tz = fresh.reduce((s, p) => s + p.cz, 0) / fresh.length;
  const mags = [Math.min(bv.off, 30), 0, 8, 16, 24, 32, 40].filter((m, i, A) => A.indexOf(m) === i);   // the hero faces the lens: the camera stays within 40 degrees of straight on
  PROBE.fov = fov; PROBE.updateProjectionMatrix();
  const head = hero[1] + hy + 0.4;
  let lastLook: V3 = [hero[0], 1.2, hero[2]];
  const ok = (ang: number, d: number, h: number): boolean => {
    if (Math.cos(ang) < 0.7) return false;
    for (const fac of [1.04, 0.94]) {
      const cx = hero[0] + Math.sin(ang) * d * fac, cz = hero[2] + Math.cos(ang) * d * fac, cy = hero[1] + h;
      if (Math.abs(cx) > 7.3 || cz > 13.4 || cy > 5.9) return false;
      const w = tier >= 2 ? 0 : 0.45;   // how far the lens turns toward the newest piece
      const lk = pitchLook([cx, cy, cz], [hero[0] + (tx - hero[0]) * w, hero[2] + (tz - hero[2]) * w], hero, fov);
      PROBE.position.set(cx, cy, cz); PROBE.lookAt(...lk); PROBE.updateMatrixWorld(true);
      const hd = proj(hero[0], head, hero[2]);
      if (hd.z > 1 || Math.abs(hd.x) > 0.7 || hd.y > 0.85) return false;
      const bot = proj(hero[0], hero[1], hero[2]);
      if (Math.abs(hd.y - bot.y) / 2 < bv.fr) return false;
      if (tier === 0) { for (const p of fresh) for (const x of [p.x0, p.x1]) for (const z of [p.z0, p.z1]) for (const y of [0.05, Math.min(p.y1, 1.6)]) { const q = proj(x, y, z); if (q.z > 1 || Math.abs(q.x) > 0.95 || q.y > 0.8 || q.y < -0.9) return false; } }
      else if (tier === 1) { const q = proj(tx, Math.min(1.0, Math.max(...fresh.map((p) => p.y1)) * 0.5), tz); if (q.z > 1 || Math.abs(q.x) > 0.9 || q.y > 0.8 || q.y < -0.9) return false; }
      for (const p of pieces) {   // nothing stands between the lens and the hero's head (or around the lens)
        if (p.y1 < 0.9 || p.hidden) continue;
        const rq = p.r * 0.85, dx = hero[0] - cx, dz = hero[2] - cz, L2 = dx * dx + dz * dz || 1, t = Math.max(0, Math.min(1, ((p.cx - cx) * dx + (p.cz - cz) * dz) / L2));
        const px = cx + dx * t, pz = cz + dz * t, y = cy + (head - cy) * t;
        if (Math.hypot(px - p.cx, pz - p.cz) < rq + 0.2 && y < p.y1 + 0.1) return false;
        if (Math.hypot(cx - p.cx, cz - p.cz) < rq + 0.3 && cy < p.y1 + 0.3) return false;
      }
      lastLook = lk;
    }
    return true;
  };
  const cap = bv.full ? 1.55 : 1.5;
  for (let i = 0; i < 12; i++) {
    const d = bv.d * 0.88 * 1.06 ** i; if (d > bv.d * cap) break;
    for (const m of mags) for (const sg of m === 0 ? [1] : [pref, -pref]) {
      const ang = (sg * m * Math.PI) / 180;
      if (ok(ang, d, bv.h)) return { ang, d, h: bv.h, look: lastLook };
    }
  }
  return null;
};

/** camera for a plain buildroom shot (no act / explicit cam): null = no piece to frame, use the ordinary view */
export const buildCam = (bsol: Map<string, BuildSol>, view: string, a: number, add: number, hero: V3, hy: number, fov: number, pieces: BuildPiece[] | undefined, uu: number): { pos: V3; look: V3 } | null => {
  if (!pieces?.length) return null;
  const key = view;
  if (!bsol.has(key)) {
    const last = pieces[pieces.length - 1], fresh = (add >= 0 ? pieces.filter((p) => p.idx >= add && !p.hidden) : [last]).filter((p) => !p.hidden);
    const fr = fresh.length ? fresh : [last];
    let r: BuildSol = null;
    for (const tier of [0, 1, 2]) { r = solve(view, a, hero, hy, fov, pieces, fr, tier) ?? (fr.length > 1 ? solve(view, a, hero, hy, fov, pieces, [fr[fr.length - 1]], tier) : null); if (r) break; }
    bsol.set(key, r);
  }
  const s = bsol.get(key); if (!s) return null;
  const fac = 1.04 - 0.1 * uu, pos: V3 = [hero[0] + Math.sin(s.ang) * s.d * fac, hero[1] + s.h, hero[2] + Math.cos(s.ang) * s.d * fac];
  return { pos, look: pitchLook(pos, [s.look[0], s.look[2]], hero, fov) };
};
