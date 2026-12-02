// World look round 2 (Dec 2), gap 3 + 4: deep interiors. The hand-built rooms are short boxes (back wall 5-10 m behind the hero). The references shoot DOWN a long aisle: rows of
// fixtures shrinking to a vanishing point, ceiling lights in a line, a bright doorway at the far end. dressHall() cuts a wide opening into the back wall (the old wall is hidden,
// two wall pieces + a header take its place, in the SAME material), and builds a long hall behind it: floor, side walls, ceiling, a row of themed fixtures on both sides every
// ~3 m, a line of warm ceiling lamps (a few real point lights = warm pools on the floor), and a cool bright doorway / window at the end (warm interior vs cool exterior).
// Characters stand in front of the opening, so the camera (which looks -z at them) sees the whole aisle behind them. Deterministic, no models needed.
import * as THREE from "three";
import { toonMat, glowMat, seeded } from "./common";
import type { SetObj, SetName } from "./sets";
import { hallCrowd, CrowdSpec, Role } from "./crowd";

type Theme = "shelves" | "desks" | "booths" | "benches" | "counters" | "machines" | "classdesks" | "columns";
export type HallSpec = { z0: number; side: number; ceil: number; theme: Theme; role: Role; lamp: string; end: string | null; len: number; floorA: string; floorB: string; wall: string; ceilCol: string; trim: string; open?: number };

export const HALLS: Partial<Record<SetName, HallSpec>> = {
  store: { z0: -10.2, side: 7.0, ceil: 6.4, theme: "shelves", role: "shopper", lamp: "#fff3d6", end: "#dff0ff", len: 30, floorA: "#f2f2f4", floorB: "#d9e1ea", wall: "#f4e8c8", ceilCol: "#f2f2f4", trim: "#1ea05a" },
  office: { z0: -9.8, side: 5.5, ceil: 5.2, theme: "desks", role: "worker", lamp: "#fff1cf", end: null, len: 13, floorA: "#3b5b8f", floorB: "#34527f", wall: "#1fa3a0", ceilCol: "#e6ecef", trim: "#ffc21f" },
  diner: { z0: -9.0, side: 5.0, ceil: 6.3, theme: "booths", role: "shopper", lamp: "#ffd9a0", end: "#cfe8ff", len: 24, floorA: "#f4f4f4", floorB: "#d63a4c", wall: "#2fb6b0", ceilCol: "#f6ecd6", trim: "#ff5a7a" },
  lab: { z0: -9.0, side: 5.5, ceil: 6.3, theme: "benches", role: "coat", lamp: "#e8fff8", end: "#e6f6ff", len: 26, floorA: "#e9f1f1", floorB: "#c9dede", wall: "#12868a", ceilCol: "#e9f1f1", trim: "#37ffd5" },
  kitchen: { z0: -8.0, side: 8.5, ceil: 6.7, theme: "counters", role: "chef", lamp: "#fff0d0", end: "#fff4e0", len: 26, floorA: "#e9e9e9", floorB: "#cfcfd2", wall: "#ffffff", ceilCol: "#e9e6dc", trim: "#ff8a3a" },
  classroom: { z0: -5.0, side: 6.0, ceil: 3.9, theme: "classdesks", role: "student", lamp: "#fff6dc", end: "#e0f0ff", len: 22, floorA: "#c9a070", floorB: "#b88f5f", wall: "#ffffff", ceilCol: "#efe8d4", trim: "#e5233b" },
  gym: { z0: -6.0, side: 8.0, ceil: 4.5, theme: "machines", role: "athlete", lamp: "#fff4d8", end: "#e4f0ff", len: 26, floorA: "#4a78c8", floorB: "#436cb6", wall: "#ffffff", ceilCol: "#e8e2d0", trim: "#ffc21f" },
  studio: { z0: -6.0, side: 8.0, ceil: 4.5, theme: "desks", role: "worker", lamp: "#ffe9c4", end: "#e4f0ff", len: 24, floorA: "#b07a50", floorB: "#a56f46", wall: "#ffffff", ceilCol: "#c9b088", trim: "#37c8c8" },
  mansion: { z0: -7.0, side: 7.5, ceil: 6.9, theme: "columns", role: "guest", lamp: "#ffd98a", end: "#fff0c8", len: 28, floorA: "#efe6d4", floorB: "#d8cdb8", wall: "#f4e8c8", ceilCol: "#f6eedc", trim: "#d4aa3a" },
};

const PI = Math.PI;
const bx = (p: THREE.Object3D, w: number, h: number, d: number, mat: THREE.Material, x: number, y: number, z: number, cast = false) => {
  const m = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), mat); m.position.set(x, y, z); m.castShadow = cast; m.receiveShadow = true; m.userData.noFly = true; m.userData.hall = true; p.add(m); return m;
};
const firstMat = (m: THREE.Mesh): THREE.Material => (Array.isArray(m.material) ? m.material[0] : m.material);
const sizeOf = (b: THREE.Box3) => b.getSize(new THREE.Vector3());

/** the walls / ceiling / floor of the existing room, found by shape, so the hall wears the same paint */
const findParts = (s: SetObj, sp: HallSpec) => {
  s.root.updateMatrixWorld(true);
  const out = { back: [] as THREE.Mesh[], side: undefined as THREE.Mesh | undefined, ceil: undefined as THREE.Mesh | undefined, floor: undefined as THREE.Mesh | undefined, floorSize: [1, 1] as [number, number] };
  let fArea = 0;
  s.root.traverse((o) => {
    const m = o as THREE.Mesh; if (!m.isMesh || (m as unknown as THREE.InstancedMesh).isInstancedMesh || !m.visible) return;
    const b = new THREE.Box3().setFromObject(m), z = sizeOf(b), cz = (b.min.z + b.max.z) / 2;
    if (z.x > 100 || z.z > 100) return;
    if (z.z < 0.8 && z.x > sp.side * 1.3 && z.y > sp.ceil * 0.6 && Math.abs(cz - sp.z0) < 0.7) out.back.push(m);
    else if (z.x < 0.8 && z.z > 5 && z.y > sp.ceil * 0.6 && Math.abs(Math.abs((b.min.x + b.max.x) / 2) - sp.side) < 0.8 && !out.side) out.side = m;
    else if (z.y < 0.5 && z.x > sp.side && z.z > 5 && Math.abs(b.max.y - sp.ceil) < 0.6 && !out.ceil) out.ceil = m;
    else if (z.y < 0.05 && b.min.y > -0.1 && z.x * z.z > fArea && m.geometry instanceof THREE.PlaneGeometry) { fArea = z.x * z.z; out.floor = m; out.floorSize = [z.x, z.z]; }
  });
  return out;
};

const tile = (mat: THREE.Material | undefined, w: number, d: number, old: [number, number], a: string, b: string): THREE.Material => {
  const mm = mat as THREE.MeshToonMaterial | undefined;
  if (mm && mm.map) { const c = mm.clone(); c.map = mm.map.clone(); c.map.needsUpdate = true; c.map.wrapS = c.map.wrapT = THREE.RepeatWrapping; c.map.repeat.set(mm.map.repeat.x * (w / old[0]), mm.map.repeat.y * (d / old[1])); c.polygonOffset = true; c.polygonOffsetFactor = -2; return c; }
  if (mm) { const c = mm.clone(); c.polygonOffset = true; c.polygonOffsetFactor = -2; return c; }
  return toonMat(a || b);
};

/** repeated fixtures down both sides of the hall every `pitch` metres */
const fixtures = (g: THREE.Group, sp: HallSpec, r: () => number) => {
  const pitch = sp.theme === "classdesks" ? 2.2 : sp.theme === "columns" ? 4.2 : 3.2, goods = ["#e5233b", "#2a9df4", "#ffc21f", "#3fbf6a", "#c77dff", "#ff8a1a", "#ff6fa5", "#f2f2f2"];
  const n = Math.floor((sp.len - 1.5) / pitch);
  for (let i = 0; i < n; i++) {
    const z = sp.z0 - 1.2 - i * pitch;
    for (const sd of [-1, 1]) {
      const xw = sd * sp.side;   // wall face
      if (sp.theme === "shelves") {   // gondola shelves along the walls, coloured goods in rows
        bx(g, 0.7, 2.2, 2.7, toonMat("#cfd6de"), xw - sd * 0.5, 1.1, z, true);
        for (let k = 0; k < 4; k++) bx(g, 0.18, 0.34, 2.5, toonMat(goods[(i * 2 + k * 3 + (sd > 0 ? 1 : 0)) % goods.length]), xw - sd * 0.9, 0.35 + k * 0.5, z);
        if (i % 2 === 0) bx(g, 0.9, 0.95, 1.8, toonMat(goods[(i + 3 + (sd > 0 ? 2 : 0)) % goods.length]), sd * 2.9, 0.48, z + 0.5, true);   // an island display
      } else if (sp.theme === "desks") {
        bx(g, 1.1, 0.08, 2.2, toonMat("#b68a5a"), xw - sd * 1.1, 0.78, z, true);
        bx(g, 0.1, 0.75, 2.1, toonMat("#3a3a44"), xw - sd * 1.1, 0.38, z);
        bx(g, 0.1, 0.5, 0.95, glowMat("#9ee6ff", 0.9), xw - sd * 0.8, 1.15, z - 0.35); bx(g, 0.1, 0.5, 0.95, glowMat("#ffe9a8", 0.8), xw - sd * 0.8, 1.15, z + 0.75);
        bx(g, 0.5, 0.6, 0.5, toonMat(goods[(i + (sd > 0 ? 3 : 0)) % goods.length]), xw - sd * 1.7, 0.45, z + 0.2, true);
      } else if (sp.theme === "booths") {
        bx(g, 0.5, 1.15, 2.4, toonMat("#d63a4c"), xw - sd * 0.45, 0.58, z, true);
        bx(g, 0.8, 0.08, 1.4, toonMat("#f4f4f4"), xw - sd * 1.5, 0.76, z, true); bx(g, 0.12, 0.74, 0.12, toonMat("#aaaab4"), xw - sd * 1.5, 0.38, z);
        bx(g, 0.5, 0.9, 2.4, toonMat("#d63a4c"), xw - sd * 2.55, 0.5, z, true);
      } else if (sp.theme === "benches") {
        bx(g, 1.0, 0.95, 2.6, toonMat("#f4f6f6"), xw - sd * 1.0, 0.48, z, true); bx(g, 0.9, 0.06, 2.4, toonMat("#2a3a3a"), xw - sd * 1.0, 0.98, z);
        bx(g, 0.06, 0.06, 2.2, glowMat(sp.trim, 1.6), xw - sd * 0.45, 1.5, z); bx(g, 0.3, 0.4, 0.3, glowMat(goods[(i + (sd > 0 ? 2 : 0)) % goods.length], 1.0), xw - sd * 1.1, 1.2, z + 0.4);
      } else if (sp.theme === "counters") {
        bx(g, 1.1, 0.95, 2.6, toonMat("#c9ccd4"), xw - sd * 1.2, 0.48, z, true); bx(g, 1.2, 0.06, 2.7, toonMat("#eef0f4"), xw - sd * 1.2, 0.97, z);
        bx(g, 0.5, 0.1, 2.4, toonMat("#aeb2ba"), xw - sd * 0.5, 1.9, z, false); bx(g, 0.35, 0.35, 0.35, toonMat(goods[(i + 1 + (sd > 0 ? 3 : 0)) % goods.length]), xw - sd * 1.2, 1.2, z + 0.3);
      } else if (sp.theme === "classdesks") {
        for (const o of [0, 1.5]) { bx(g, 0.9, 0.06, 0.8, toonMat("#d9b27a"), xw - sd * (1.3 + o), 0.74, z, true); bx(g, 0.06, 0.72, 0.06, toonMat("#555560"), xw - sd * (1.3 + o), 0.37, z); bx(g, 0.4, 0.45, 0.4, toonMat(goods[(i + (o ? 3 : 0) + (sd > 0 ? 1 : 0)) % goods.length]), xw - sd * (1.3 + o + 0.65), 0.45, z); }
      } else if (sp.theme === "machines") {
        bx(g, 0.9, 1.3, 1.6, toonMat("#2a2f3a"), xw - sd * 1.1, 0.65, z, true); bx(g, 0.1, 0.4, 0.9, glowMat(sp.trim, 1.3), xw - sd * 0.62, 1.2, z); bx(g, 1.0, 0.08, 1.7, toonMat("#4a4f5a"), xw - sd * 1.1, 0.06, z);
      } else if (sp.theme === "columns") {
        bx(g, 0.7, sp.ceil, 0.7, toonMat("#f6eedc"), xw - sd * 0.9, sp.ceil / 2, z, false); bx(g, 0.95, 0.25, 0.95, toonMat(sp.trim), xw - sd * 0.9, 0.12, z); bx(g, 0.95, 0.25, 0.95, toonMat(sp.trim), xw - sd * 0.9, sp.ceil - 0.2, z);
        bx(g, 0.5, 1.0, 0.1, toonMat(["#7b1e3a", "#1f3a6a", "#0f5a4a"][(i + (sd > 0 ? 1 : 0)) % 3]), xw - sd * 0.12, 3.0, z + 2.1);   // a banner between columns
      }
    }
  }
  if (sp.theme === "columns") bx(g, 3.0, 0.04, sp.len, toonMat("#a8202f"), 0, 0.03, sp.z0 - sp.len / 2);   // red carpet down the middle
  if (sp.theme === "classdesks") void r;
};

/** cut the opening, build the hall. Returns the crowd spec for populate() */
export const dressHall = (name: SetName, s: SetObj): CrowdSpec | undefined => {
  const sp = HALLS[name]; if (!sp) return undefined;
  const parts = findParts(s, sp);
  if (!parts.back.length && name !== "office") { console.warn("hall: no back wall for", name); return undefined; }
  const g = new THREE.Group(); g.userData.noFly = true; g.userData.hallRoot = true;
  const r = seeded(31 + name.length), L = sp.len, open = sp.open ?? Math.min(4.6, sp.side - 0.9), zb = sp.z0, zEnd = sp.z0 - L;
  const wallMat = parts.back[0] ? firstMat(parts.back[0]) : toonMat(sp.wall);
  const sideMat = parts.side ? firstMat(parts.side) : wallMat, ceilMat = parts.ceil ? firstMat(parts.ceil) : toonMat(sp.ceilCol);
  // 1. the old back wall goes; two wall pieces and a header (same paint) frame the opening
  for (const m of parts.back) m.visible = false;
  const reach = (b: THREE.Box3) => (b.min.x + b.max.x) / 2;
  s.root.updateMatrixWorld(true);
  s.root.traverse((o) => {   // things hanging on the wall / standing against it in the opening would float in front of the hall
    const m = o as THREE.Mesh; if (!m.isMesh || !m.visible || (m as unknown as THREE.InstancedMesh).isInstancedMesh || m.userData.pool) return;
    const b = new THREE.Box3().setFromObject(m), z = sizeOf(b);
    if (z.x > 14 || z.y > 8 || z.z > 8 || (b.max.y - b.min.y) > sp.ceil * 0.95) return;
    const cz = (b.min.z + b.max.z) / 2;
    if (cz < sp.z0 + 0.9 && cz > sp.z0 - 1.2 && Math.abs(reach(b)) < open + 0.2 && b.max.y < sp.ceil - 0.05) m.visible = false;
  });
  const wl = (sp.side + 0.4 - open) / 1, headH = Math.max(0.6, sp.ceil - (sp.ceil > 4.2 ? 3.6 : 2.8));
  for (const sd of [-1, 1]) bx(g, wl, sp.ceil, 0.4, wallMat, sd * (open + wl / 2), sp.ceil / 2, zb, false);
  bx(g, open * 2, headH, 0.4, wallMat, 0, sp.ceil - headH / 2, zb, false);
  // 2. the hall: floor, side walls, ceiling
  const h = { ...sp, side: sp.side - 0.35, ceil: sp.ceil - 0.25 };   // the hall sits inside the old side walls / ceiling (no z-fighting)
  const fm = tile(parts.floor ? firstMat(parts.floor) : undefined, sp.side * 2, L, parts.floorSize, sp.floorA, sp.floorB);
  const floor = new THREE.Mesh(new THREE.PlaneGeometry(h.side * 2, L), fm); floor.rotation.x = -PI / 2; floor.position.set(0, 0.012, zb - L / 2); floor.receiveShadow = true; floor.userData.noFly = true; g.add(floor);
  for (const sd of [-1, 1]) bx(g, 0.2, h.ceil, L, sideMat, sd * (h.side + 0.1), h.ceil / 2, zb - L / 2, false);
  bx(g, h.side * 2 + 0.4, 0.2, L, ceilMat, 0, h.ceil + 0.1, zb - L / 2, false);
  // 3. fixtures + lamps (warm) + a cool bright end
  fixtures(g, h, r);
  const lampMat = glowMat(sp.lamp, 2.0), nLamp = Math.floor(L / 3.2);
  for (let i = 0; i < nLamp; i++) {
    const z = zb - 1.0 - i * 3.2;
    bx(g, 1.8, 0.06, 0.55, lampMat, 0, h.ceil - 0.23, z);
    if (h.side > 5.0) for (const sd of [-1, 1]) bx(g, 1.2, 0.06, 0.5, lampMat, sd * (h.side * 0.55), h.ceil - 0.23, z - 1.0);
    bx(g, 0.06, 0.06, 0.06, toonMat("#888"), 0, h.ceil - 0.15, z);
    if (i % 2 === 0 && i < 10) { const pl = new THREE.PointLight(sp.lamp, 20, 12, 1.6); pl.position.set(0, h.ceil - 0.8, z); pl.userData.hallLight = true; s.lights.push(pl); g.add(pl); }
    const pool = new THREE.Mesh(new THREE.CircleGeometry(2.3, 20), new THREE.MeshBasicMaterial({ color: sp.lamp, transparent: true, opacity: 0.16, blending: THREE.AdditiveBlending, depthWrite: false, fog: false, toneMapped: false })); pool.rotation.x = -PI / 2; pool.position.set(0, 0.03, z); pool.scale.set(1.2, 1, 1); pool.userData.noFly = true; g.add(pool);
  }
  if (sp.end) {   // the far doorway: cold daylight white-blue against the warm lamps
    bx(g, h.side * 2, h.ceil, 0.3, glowMat(sp.end, 1.05), 0, h.ceil / 2, zEnd, false);
    const dw = Math.min(3.4, h.side * 0.6);
    for (const sd of [-1, 1]) bx(g, 0.5, 3.0, 0.5, toonMat("#2a2f3a"), sd * dw, 1.5, zEnd + 0.5);
    bx(g, dw * 2 + 0.5, 0.5, 0.5, toonMat("#2a2f3a"), 0, 3.0, zEnd + 0.5);
    bx(g, dw * 2 - 0.5, 2.9, 0.1, glowMat(sp.end, 1.7), 0, 1.45, zEnd + 0.62);
  }
  s.root.add(g);
  return hallCrowd(sp.role, h.side, sp.z0, L);
};
