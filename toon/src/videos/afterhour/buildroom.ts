// Dec 3 BUILD format (BUILD_SPEC.md): the home room that keeps getting built. Pieces (code things, library / kit models) stand at the spots of the "buildroom" set
// (sets.ts: p1..p12 on the floor, wall1..wall4 on the walls), the new ones pop in with a dust puff, and the camera frames the hero AND the newest piece.
import * as THREE from "three";
import { makeThing } from "./things3d";
import { toonMat } from "./common";

type V3 = [number, number, number];
export type AhBuildPiece = { name: string; at: string; scale?: number; rot?: number; text?: string };
export type AhBuild = { pieces: AhBuildPiece[]; add?: number; theme?: import("./sets").RoomTheme };
export type BuildPiece = { g: THREE.Group; puff: THREE.Mesh[]; idx: number; name: string; at: string; x0: number; x1: number; z0: number; z1: number; y1: number; cx: number; cz: number; r: number };
export type BuildSol = { ang: number; d: number; h: number; look: V3 } | null;

const WALL_ROT: Record<string, number> = { wall1: 0, wall2: 0, wall3: Math.PI / 2, wall4: -Math.PI / 2 };
/** small gadgets stand on a little table so they read from the camera (a laptop on the floor is a speck) */
const PEDESTAL = new Set(["laptop", "phone", "controller", "console", "headset", "mic", "camera", "cash", "cashstack", "coins", "goldbar", "chip", "gpu", "glasses", "medal", "crown", "ring", "key", "lock", "clock", "lightbulb", "legobrick", "puzzlecube", "coffee", "tradingcard", "notebookpc", "keyboard", "pcmouse", "desklamp", "tablelamp", "mug", "coffee_cup", "trophy", "globe", "robot", "drone", "chatbot", "books", "letter", "briefcase", "hanger", "satellite"]);
const BIG: Record<string, number> = { car: 2.7, sportscar: 2.7, bus: 3, truck: 3, rocket: 2.8, house: 2.6, factory: 2.8, stadium: 3, plane: 3, yacht: 3, rollercoaster: 3, eiffeltower: 3, horse: 2.4, tv: 1.7, hoop: 2.4, chart: 1.9, fountain: 2.2, dome: 2.4, desk: 2.0, workbench: 2.1, sofa: 2.1, longsofa: 2.4, kitchencounter: 2.2, bigfridge: 2.2, tvstand: 1.9 };
const fitOf = (p: AhBuildPiece): number => (p.scale ?? 1) * (/^wall/.test(p.at) ? 2.1 : PEDESTAL.has(p.name) ? 0.95 : BIG[p.name] ?? 1.55);

/** put every piece at its spot (pop animation is driven by tickPieces) */
export const buildPieces = (root: THREE.Group, spots: Record<string, V3>, build: AhBuild): BuildPiece[] => {
  const puffGeo = new THREE.SphereGeometry(1, 8, 6);
  return build.pieces.map((pc, idx) => {
    const sp = spots[pc.at] ?? spots.p1 ?? [3, 0, -2], wall = /^wall/.test(pc.at), g = new THREE.Group();
    g.position.set(sp[0], sp[1], sp[2]);
    g.rotation.y = pc.rot ?? (wall ? WALL_ROT[pc.at] ?? 0 : Math.atan2(-sp[0], -sp[2]) * 0.7);   // floor pieces turn toward the hero
    const th = makeThing(pc.name, { text: pc.text }), fit = fitOf(pc), ped = !wall && PEDESTAL.has(pc.name);
    th.root.updateMatrixWorld(true);
    const sz = new THREE.Box3().setFromObject(th.root).getSize(new THREE.Vector3()), mx = Math.max(0.05, sz.x, sz.y, sz.z);
    let k = fit / mx; if (sz.y * k > 2.7) k = 2.7 / sz.y;   // never taller than the room allows
    th.root.scale.setScalar(k);
    if (ped) {
      const w = Math.max(0.9, Math.min(1.4, sz.x * k * 1.1, 1.4)), top = new THREE.Mesh(new THREE.BoxGeometry(w, 0.1, w * 0.85), toonMat("#b98a5c")), leg = new THREE.Mesh(new THREE.BoxGeometry(w * 0.86, 0.66, w * 0.7), toonMat("#8a5a36"));
      top.position.y = 0.7; leg.position.y = 0.33; top.castShadow = leg.castShadow = true; g.add(top, leg); th.root.position.y = 0.75;
    }
    g.add(th.root); root.add(g); g.updateMatrixWorld(true);
    const bb = new THREE.Box3().setFromObject(g);
    const puff: THREE.Mesh[] = [];
    const bw = Math.max(bb.max.x - bb.min.x, bb.max.z - bb.min.z);
    for (let i = 0; i < 7; i++) {
      const m = new THREE.Mesh(puffGeo, new THREE.MeshBasicMaterial({ color: "#fff4e0", transparent: true, opacity: 0, depthWrite: false, fog: false }));
      m.visible = false; m.userData.a = (i / 7) * Math.PI * 2 + 0.4; m.userData.w = bw; m.renderOrder = 6; root.add(m); m.position.set(sp[0], sp[1], sp[2]); puff.push(m);
    }
    return { g, puff, idx, name: pc.name, at: pc.at, x0: bb.min.x, x1: bb.max.x, z0: bb.min.z, z1: bb.max.z, y1: bb.max.y, cx: (bb.min.x + bb.max.x) / 2, cz: (bb.min.z + bb.max.z) / 2, r: bw / 2 };
  });
};

/** pieces with idx >= add pop in (scale 0 -> 1.1 -> 1 in ~0.4 s, staggered, with a dust puff) unless `fresh` is false (a later shot of the same line: already there) */
export const tickPieces = (pieces: BuildPiece[] | undefined, add: number, fresh: boolean, ts: number) => {
  for (const p of pieces ?? []) {
    const isNew = fresh && add >= 0 && p.idx >= add, t = ts - 0.12 - (p.idx - add) * 0.16, u = Math.max(0, Math.min(1, t / 0.42));
    const k = !isNew ? 1 : u <= 0 ? 0.001 : u < 0.65 ? 1.1 * Math.sin((u / 0.65) * Math.PI / 2) : 1.1 - 0.1 * ((u - 0.65) / 0.35);
    p.g.scale.setScalar(Math.max(0.001, k)); p.g.visible = !isNew || t > -0.001;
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
const BV: Record<string, { d: number; h: number; off: number; full: boolean }> = {
  face: { d: 3.4, h: 1.5, off: 6, full: false }, cu: { d: 3.8, h: 1.55, off: 9, full: false }, hook: { d: 4.2, h: 1.7, off: 8, full: false },
  ms: { d: 4.8, h: 1.5, off: 12, full: false }, msL: { d: 4.8, h: 1.45, off: 18, full: false }, msR: { d: 4.8, h: 1.45, off: 18, full: false },
  thirdL: { d: 5.2, h: 1.35, off: 14, full: false }, thirdR: { d: 5.2, h: 1.35, off: 14, full: false }, ots: { d: 5.4, h: 1.6, off: 26, full: false },
  low: { d: 5.0, h: 0.7, off: 12, full: false }, worm: { d: 5.0, h: 0.45, off: 14, full: false },
  wide: { d: 7.4, h: 2.0, off: 14, full: true }, wideL: { d: 7.4, h: 2.1, off: 22, full: true }, wideR: { d: 7.4, h: 2.1, off: 22, full: true }, ws: { d: 9.0, h: 2.5, off: 12, full: true },
  wideLow: { d: 7.5, h: 0.7, off: 16, full: true }, hi: { d: 8.0, h: 4.6, off: 10, full: true }, hi2: { d: 7.0, h: 4.2, off: 20, full: true }, top: { d: 7.0, h: 4.6, off: 14, full: true },
};
const PROBE = new THREE.PerspectiveCamera(40, 1080 / 1920, 0.1, 400), PV = new THREE.Vector3();
const proj = (x: number, y: number, z: number) => PV.set(x, y, z).project(PROBE);

const solve = (view: string, a: number, hero: V3, hy: number, fov: number, pieces: BuildPiece[], fresh: BuildPiece[], strict: boolean): BuildSol => {
  const bv = BV[view] ?? BV.ms, pref = /L$/.test(view) ? -1 : /R$/.test(view) ? 1 : ((a >> 1) & 1) ? 1 : -1;
  const tx = fresh.reduce((s, p) => s + p.cx, 0) / fresh.length, tz = fresh.reduce((s, p) => s + p.cz, 0) / fresh.length, ty = Math.min(1.0, Math.max(...fresh.map((p) => p.y1)) * 0.5);
    const lk: V3 = [hero[0] + (tx - hero[0]) * 0.45, hero[1] + (1.1 + (ty - 1.1) * 0.45), hero[2] + (tz - hero[2]) * 0.45];
  const mags = [Math.min(bv.off, 30), 0, 8, 16, 24, 32, 40].filter((m, i, A) => A.indexOf(m) === i);   // the hero faces the lens: the camera stays within 40 degrees of straight on
  PROBE.fov = fov; PROBE.updateProjectionMatrix();
  const head = hero[1] + hy + 0.4;
  const ok = (ang: number, d: number, h: number): boolean => {
    if (Math.cos(ang) < 0.7) return false;
    for (const fac of [1.04, 0.94]) {
      const cx = hero[0] + Math.sin(ang) * d * fac, cz = hero[2] + Math.cos(ang) * d * fac, cy = hero[1] + h;
      if (Math.abs(cx) > 7.3 || cz > 13.4 || cy > 5.9) return false;
      PROBE.position.set(cx, cy, cz); PROBE.lookAt(...lk); PROBE.updateMatrixWorld(true);
      const hd = proj(hero[0], head, hero[2]);
      if (hd.z > 1 || Math.abs(hd.x) > 0.7 || hd.y > 0.55 || hd.y < (bv.full ? -0.25 : -0.05)) return false;
      if (bv.full) { const ft = proj(hero[0], hero[1], hero[2]); if (ft.z > 1 || ft.y < -0.8) return false; }
      const top = proj(hero[0], head, hero[2]).y, bot = proj(hero[0], hero[1], hero[2]).y;
      if (Math.abs(top - bot) / 2 < (strict ? 0.2 : 0.1)) return false;
      for (const p of fresh) for (const x of [p.x0, p.x1]) for (const z of [p.z0, p.z1]) for (const y of [0.05, p.y1]) { const q = proj(x, y, z); if (q.z > 1 || Math.abs(q.x) > 0.92 || q.y > 0.66 || q.y < -0.8) return false; }
      for (const p of pieces) {   // nothing stands between the lens and the hero's head (or around the lens)
        if (p.y1 < 0.9) continue;
        const rq = p.r * 0.85, dx = hero[0] - cx, dz = hero[2] - cz, L2 = dx * dx + dz * dz || 1, t = Math.max(0, Math.min(1, ((p.cx - cx) * dx + (p.cz - cz) * dz) / L2));
        const px = cx + dx * t, pz = cz + dz * t, y = cy + (head - cy) * t;
        if (Math.hypot(px - p.cx, pz - p.cz) < rq + 0.2 && y < p.y1 + 0.1) return false;
        if (Math.hypot(cx - p.cx, cz - p.cz) < rq + 0.3 && cy < p.y1 + 0.3) return false;
      }
    }
    return true;
  };
  for (let i = 0; i < 22; i++) {
    const d = bv.d * 1.1 ** i;
    for (const m of mags) for (const sg of m === 0 ? [1] : [pref, -pref]) {
      const ang = (sg * m * Math.PI) / 180;
      if (ok(ang, d, bv.h)) return { ang, d, h: bv.h, look: lk };
    }
  }
  return null;
};

/** camera for a plain buildroom shot (no act / explicit cam): null = no piece to frame, use the ordinary view */
export const buildCam = (bsol: Map<string, BuildSol>, view: string, a: number, add: number, hero: V3, hy: number, fov: number, pieces: BuildPiece[] | undefined, uu: number): { pos: V3; look: V3 } | null => {
  if (!pieces?.length) return null;
  const key = view;
  if (!bsol.has(key)) {
    const last = pieces[pieces.length - 1], fresh = add >= 0 ? pieces.filter((p) => p.idx >= add) : [last];
    bsol.set(key, solve(view, a, hero, hy, fov, pieces, fresh, true) ?? (fresh.length > 1 ? solve(view, a, hero, hy, fov, pieces, [fresh[fresh.length - 1]], true) : null)
      ?? solve(view, a, hero, hy, fov, pieces, [fresh[fresh.length - 1]], false));
  }
  const s = bsol.get(key); if (!s) return null;
  const fac = 1.04 - 0.1 * uu;
  return { pos: [hero[0] + Math.sin(s.ang) * s.d * fac, hero[1] + s.h, hero[2] + Math.cos(s.ang) * s.d * fac], look: s.look };
};
