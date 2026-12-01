// World look round 3 (Dec 1), coordinator gap 3: the walls and floors were plain flat paint ("a toy box"). dressDetail() finds the walls of any indoor set by shape
// (the same trick hall.ts uses) and hangs a lived-in layer on them: a two-tone wainscot + baseboard + chair rail, framed pictures / posters / a chart / a clock,
// windows with cool daylight (and a patch of light on the floor), a shelf with things on it, hazard strips, and a rug / floor markings. Placement avoids anything
// that already stands against the wall (screens, boards, doors, shelves). Deterministic; no models needed. Everything is flagged noFly (coins never rain on it).
import * as THREE from "three";
import { toonMat, glowMat, seeded } from "./common";
import type { SetObj, SetName } from "./sets";

type Style = { frame: string; trim: string; wain?: string; art: string[]; win?: boolean; clock?: boolean; shelf?: boolean; hazard?: boolean; rug?: [string, string, string]; mark?: string; n?: number };
const ART_COOL = ["landscape", "chart", "abstract", "poster"], ART_MENU = ["menu", "poster", "abstract", "landscape"];
export const DETAIL: Partial<Record<SetName, Style>> = {
  store: { frame: "#2a2f3a", trim: "#1ea05a", wain: "#d9c9a0", art: ART_MENU, win: true, clock: true, shelf: true, mark: "#1ea05a" },
  office: { frame: "#2a2f3a", trim: "#ffc21f", wain: "#168f8c", art: ["chart", "abstract", "landscape", "poster"], win: true, clock: true, shelf: true, rug: ["#2a3f6a", "#ffc21f", "#c93a4a"] },
  diner: { frame: "#7a1f2a", trim: "#ff5a7a", wain: "#e6f4f2", art: ART_MENU, win: true, clock: true, mark: "#d63a4c" },
  lab: { frame: "#e8f1f1", trim: "#37ffd5", wain: "#0f6d70", art: ["chart", "poster", "abstract"], clock: true, shelf: true, hazard: true },
  kitchen: { frame: "#c9ccd4", trim: "#ff8a3a", wain: "#e8e8ea", art: ART_MENU, win: true, clock: true, shelf: true },
  classroom: { frame: "#7a5a3a", trim: "#e5233b", wain: "#d9b27a", art: ["poster", "abstract", "landscape", "chart"], win: true, clock: true, shelf: true, rug: ["#c93a4a", "#ffc21f", "#2a9df4"] },
  gym: { frame: "#2a2f3a", trim: "#ffc21f", wain: "#2a4f8f", art: ["poster", "chart", "abstract"], clock: true, hazard: true, mark: "#ffc21f" },
  studio: { frame: "#1b1b24", trim: "#37c8c8", wain: "#6a4a30", art: ["abstract", "poster", "landscape"], shelf: true, rug: ["#4a2a5a", "#37c8c8", "#ff8a3a"] },
  mansion: { frame: "#c9a040", trim: "#d4aa3a", wain: "#e8dcb8", art: ["landscape", "portrait", "abstract", "landscape"], win: true, clock: true, rug: ["#7a1e3a", "#d4aa3a", "#f4e8c8"] },
  boardroom: { frame: "#1b1b24", trim: "#ffc21f", wain: "#14757a", art: ["chart", "landscape", "abstract"], clock: true, shelf: true },
  garage: { frame: "#2a2f3a", trim: "#ffc21f", wain: "#6a7686", art: ["poster", "chart"], clock: true, shelf: true, hazard: true, mark: "#ffc21f" },
  bathroom: { frame: "#e8f1f1", trim: "#2aa6a0", art: ["poster", "abstract"], clock: false },
  factory: { frame: "#2a2f3a", trim: "#ffc21f", art: ["chart", "poster"], clock: true, hazard: true, mark: "#ffc21f" },
  showroom: { frame: "#1b1b24", trim: "#c9ccd4", art: ["poster", "abstract", "landscape"], win: true, clock: false },
  throne: { frame: "#c9a040", trim: "#d4aa3a", art: ["portrait", "landscape", "abstract"], win: false, clock: false, rug: ["#7a1e3a", "#d4aa3a", "#f4e8c8"] },
  stage: { frame: "#1b1b24", trim: "#c77dff", art: ["poster", "abstract"], clock: false },
  stall: { frame: "#7a5a3a", trim: "#ff8a1a", art: ["poster", "menu"], clock: true },
};

const PI = Math.PI, PAL = ["#e5233b", "#2a9df4", "#ffc21f", "#3fbf6a", "#c77dff", "#ff8a1a", "#ff6fa5", "#1d8f94"];
type Rect = { a0: number; a1: number; y0: number; y1: number };

const bx = (p: THREE.Object3D, w: number, h: number, d: number, mat: THREE.Material, x: number, y: number, z: number) => {
  const m = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), mat); m.position.set(x, y, z); m.receiveShadow = true; m.userData.noFly = true; m.userData.detail = true; p.add(m); return m;
};
const disc = (p: THREE.Object3D, r: number, mat: THREE.Material, x: number, y: number, z: number) => {
  const m = new THREE.Mesh(new THREE.CircleGeometry(r, 20), mat); m.position.set(x, y, z); m.userData.noFly = true; m.userData.detail = true; p.add(m); return m;
};
/** a picture / poster centred on (0,0), facing +z in its own group */
const picture = (w: number, h: number, kind: string, frame: string, r: () => number): THREE.Group => {
  const g = new THREE.Group(), fr = toonMat(frame), pick = () => PAL[Math.floor(r() * PAL.length)];
  bx(g, w + 0.14, h + 0.14, 0.05, fr, 0, 0, 0);
  bx(g, w, h, 0.02, toonMat("#f6f2e8"), 0, 0, 0.03);
  const z = 0.05;
  if (kind === "landscape") {
    bx(g, w - 0.08, (h - 0.08) * 0.62, 0.012, toonMat("#8fd0f2"), 0, (h - 0.08) * 0.19, z); bx(g, w - 0.08, (h - 0.08) * 0.38, 0.012, toonMat("#4aa05a"), 0, -(h - 0.08) * 0.31, z);
    disc(g, h * 0.14, toonMat("#ffd23a"), w * 0.22, h * 0.22, z + 0.008); bx(g, w * 0.5, h * 0.18, 0.016, toonMat("#2f7f46"), -w * 0.18, -h * 0.1, z + 0.004);
  } else if (kind === "chart") {
    const n = 4 + Math.floor(r() * 2);
    for (let i = 0; i < n; i++) { const bh = (h - 0.2) * (0.25 + 0.7 * ((i + 1) / n) * (0.6 + 0.4 * r())); bx(g, (w - 0.24) / n * 0.7, bh, 0.014, toonMat(i === n - 1 ? "#3fbf6a" : pick()), -w / 2 + 0.14 + (i + 0.5) * ((w - 0.24) / n), -h / 2 + 0.08 + bh / 2, z); }
    bx(g, w - 0.14, 0.02, 0.016, toonMat("#2a2f3a"), 0, -h / 2 + 0.07, z + 0.003);
  } else if (kind === "menu") {
    bx(g, w - 0.06, h - 0.06, 0.012, toonMat("#1d2a2f"), 0, 0, z); bx(g, w * 0.6, h * 0.12, 0.016, toonMat("#ffc21f"), 0, h * 0.32, z + 0.003);
    for (let i = 0; i < 4; i++) { bx(g, w * (0.45 + 0.25 * r()), h * 0.06, 0.016, toonMat("#e8f1f1"), -w * 0.1, h * 0.12 - i * h * 0.17, z + 0.003); bx(g, w * 0.14, h * 0.06, 0.016, toonMat("#3ee07a"), w * 0.3, h * 0.12 - i * h * 0.17, z + 0.003); }
  } else if (kind === "portrait") {
    bx(g, w - 0.08, h - 0.08, 0.012, toonMat("#3a2a20"), 0, 0, z); disc(g, w * 0.2, toonMat("#d19a6a"), 0, h * 0.14, z + 0.008); bx(g, w * 0.52, h * 0.34, 0.016, toonMat(pick()), 0, -h * 0.22, z + 0.004);
  } else if (kind === "poster") {
    const bg = pick(); bx(g, w - 0.08, h - 0.08, 0.012, toonMat(bg), 0, 0, z); disc(g, Math.min(w, h) * 0.26, toonMat("#fff6dc"), 0, h * 0.08, z + 0.006);
    bx(g, w * 0.7, h * 0.09, 0.016, toonMat("#1b1b24"), 0, -h * 0.3, z + 0.004); bx(g, w * 0.45, h * 0.05, 0.016, toonMat("#fff6dc"), 0, -h * 0.4, z + 0.004);
  } else {
    bx(g, w - 0.08, h - 0.08, 0.012, toonMat(pick()), 0, 0, z);
    for (let i = 0; i < 3; i++) { const s = 0.18 + r() * 0.3; disc(g, s * Math.min(w, h) * 0.5, toonMat(pick()), (r() - 0.5) * w * 0.5, (r() - 0.5) * h * 0.5, z + 0.006 + i * 0.002); }
    bx(g, w * 0.9, h * 0.07, 0.016, toonMat("#1b1b24"), 0, -h * 0.1 + (r() - 0.5) * h * 0.4, z + 0.016).rotation.z = (r() - 0.5) * 0.8;
  }
  return g;
};
const clock = (): THREE.Group => {
  const g = new THREE.Group(); disc(g, 0.34, toonMat("#2a2f3a"), 0, 0, 0.01); disc(g, 0.29, toonMat("#fffdf4"), 0, 0, 0.02);
  bx(g, 0.03, 0.2, 0.01, toonMat("#1b1b24"), 0, 0.09, 0.03); bx(g, 0.16, 0.03, 0.01, toonMat("#1b1b24"), 0.06, 0, 0.032); return g;
};
/** a window: dark frame, cool bright pane, mullions, sill */
const windowObj = (w: number, h: number): THREE.Group => {
  const g = new THREE.Group();
  bx(g, w + 0.24, h + 0.24, 0.12, toonMat("#2a2f3a"), 0, 0, 0.0); bx(g, w, h, 0.02, glowMat("#cfe8ff", 1.5), 0, 0, 0.07);
  bx(g, 0.07, h, 0.05, toonMat("#2a2f3a"), 0, 0, 0.09); bx(g, w, 0.07, 0.05, toonMat("#2a2f3a"), 0, 0.1, 0.09); bx(g, w + 0.4, 0.08, 0.3, toonMat("#d8d8dc"), 0, -h / 2 - 0.16, 0.12);
  return g;
};
const shelf = (w: number, r: () => number): THREE.Group => {
  const g = new THREE.Group(); bx(g, w, 0.06, 0.34, toonMat("#7a5a3a"), 0, 0, 0.17);
  let x = -w / 2 + 0.2;
  while (x < w / 2 - 0.2) {
    const k = r(), c = PAL[Math.floor(r() * PAL.length)];
    if (k < 0.5) { const bw = 0.07 + r() * 0.05, bh = 0.25 + r() * 0.15; bx(g, bw, bh, 0.22, toonMat(c), x, 0.03 + bh / 2, 0.17); x += bw + 0.02; }
    else if (k < 0.75) { const pot = new THREE.Mesh(new THREE.CylinderGeometry(0.07, 0.055, 0.12, 10), toonMat("#c77a4a")); pot.position.set(x, 0.09, 0.17); pot.userData.noFly = true; g.add(pot); const lf = new THREE.Mesh(new THREE.SphereGeometry(0.13, 8, 6), toonMat("#3fbf6a")); lf.position.set(x, 0.24, 0.17); lf.userData.noFly = true; g.add(lf); x += 0.3; }
    else { const jar = new THREE.Mesh(new THREE.CylinderGeometry(0.08, 0.08, 0.2, 10), toonMat(c)); jar.position.set(x, 0.13, 0.17); jar.userData.noFly = true; g.add(jar); x += 0.24; }
  }
  return g;
};

type Seg = { m: THREE.Mesh; box: THREE.Box3 };
const free = (rects: Rect[], a0: number, a1: number, y0: number, y1: number, pad = 0.3) => !rects.some((q) => a0 < q.a1 + pad && a1 > q.a0 - pad && y0 < q.y1 + pad && y1 > q.y0 - pad);

export const dressDetail = (name: SetName, s: SetObj): void => {
  const st = DETAIL[name]; if (!st) return;
  const r = seeded(77 + name.length * 13 + name.charCodeAt(0)), g = new THREE.Group(); g.userData.noFly = true; g.userData.detailRoot = true;
  s.root.updateMatrixWorld(true);
  const segs: Seg[] = [];
  s.root.traverse((o) => { const m = o as THREE.Mesh; if (!m.isMesh || !m.visible || (m as unknown as THREE.InstancedMesh).isInstancedMesh || m.userData.pool) return; for (let p: THREE.Object3D | null = m; p; p = p.parent) if (!p.visible) return; const b = new THREE.Box3().setFromObject(m); if (!b.isEmpty()) segs.push({ m, box: b }); });
  const sz = (b: THREE.Box3) => b.getSize(new THREE.Vector3());
  const wall = (m: THREE.Mesh) => m.geometry instanceof THREE.BoxGeometry || m.geometry instanceof THREE.PlaneGeometry;
  // back wall pieces: thin in z, tall, at the nearest plane behind the hero
  const backs = segs.filter(({ m, box }) => { const z = sz(box), cz = (box.min.z + box.max.z) / 2; return wall(m) && z.z < 0.9 && z.x > 1.0 && z.y > 2.0 && box.min.y < 0.8 && cz < -1.5 && cz > -16 && z.x < 60; });
  const backZ = backs.length ? Math.max(...backs.map(({ box }) => (box.min.z + box.max.z) / 2)) : undefined;
  const bp = backZ === undefined ? [] : backs.filter(({ box }) => Math.abs((box.min.z + box.max.z) / 2 - backZ) < 0.6);
  const zFace = (b: THREE.Box3) => b.max.z;
  const decor = (face: "back" | "L" | "R", items: THREE.Object3D[], at: (o: THREE.Object3D) => void) => { void face; items.forEach(at); };
  void decor;
  const placeOn = (o: THREE.Object3D, kind: "back" | "L" | "R", a: number, y: number, face: number) => {
    if (kind === "back") { o.position.set(a, y, face + 0.02); }
    else if (kind === "L") { o.position.set(face + 0.02, y, a); o.rotation.y = PI / 2; }
    else { o.position.set(face - 0.02, y, a); o.rotation.y = -PI / 2; }
    g.add(o);
  };
  const addBand = (kind: "back" | "L" | "R", a0: number, a1: number, face: number, ytop: number, wain: string | undefined) => {
    const len = a1 - a0, c = (a0 + a1) / 2, put = (w: number, h: number, d: number, col: string, y: number, off: number) => {
      const mat = toonMat(col); mat.polygonOffset = true; mat.polygonOffsetFactor = -1;
      const m = bx(g, kind === "back" ? len : d, h, kind === "back" ? d : len, mat, kind === "back" ? c : face + (kind === "L" ? 1 : -1) * off, y, kind === "back" ? face + off : c); void w; return m;
    };
    if (wain) put(len, 1.0, 0.03, wain, 0.5, 0.016);
    put(len, 0.16, 0.07, st.trim, 0.08, 0.035); put(len, 0.07, 0.06, st.trim, 1.02, 0.03);
    if (ytop > 3.3 && st.hazard) { /* hazard strip along the skirting */
      for (let i = 0; i < Math.floor(len / 0.5); i++) if (i % 2 === 0) { const hz = bx(g, kind === "back" ? 0.25 : 0.04, 0.12, kind === "back" ? 0.04 : 0.25, toonMat("#1b1b24"), kind === "back" ? a0 + 0.25 + i * 0.5 : face + (kind === "L" ? 1 : -1) * 0.04, 0.28, kind === "back" ? face + 0.04 : a0 + 0.25 + i * 0.5); void hz; }
    }
  };
  const rectsBack = (face: number): Rect[] => segs.filter(({ m, box }) => !bp.some((q) => q.m === m) && box.max.z > face - 0.1 && box.min.z < face + 1.1 && box.max.y > 0.25 && !(sz(box).x > 40)).map(({ box }) => ({ a0: box.min.x, a1: box.max.x, y0: box.min.y, y1: box.max.y }));
  // ---- back wall
  const sorted = [...bp].sort((p, q) => p.box.min.x - q.box.min.x);
  for (const { box } of sorted) {
    const x0 = box.min.x, x1 = box.max.x, face = zFace(box), ytop = Math.min(box.max.y, 5);
    if (x1 - x0 < 1.0) continue;
    addBand("back", x0, x1, face, box.max.y, st.wain);
    const rc = rectsBack(face);
    let x = x0 + 0.9;
    const kinds = st.art;
    while (x < x1 - 0.7) {
      const w = 0.7 + r() * 0.7, h = w * (0.7 + r() * 0.5), yc = Math.min(2.5 + r() * 0.4, ytop - h / 2 - 0.3), roll = r();
      if (x + w / 2 > x1 - 0.2) break;
      if (yc - h / 2 > 1.2 && free(rc, x - w / 2, x + w / 2, yc - h / 2, yc + h / 2)) {
        let o: THREE.Object3D;
        if (roll < 0.14 && st.clock) o = clock(); else if (roll < 0.3 && st.shelf) { o = shelf(w * 1.4, r); } else o = picture(w, h, kinds[Math.floor(r() * kinds.length)], st.frame, r);
        placeOn(o, "back", x, o instanceof THREE.Group && roll >= 0.14 && roll < 0.3 && st.shelf ? yc - 0.2 : yc, face);
        rc.push({ a0: x - w * 0.8, a1: x + w * 0.8, y0: yc - h / 2, y1: yc + h / 2 });
        x += w + 0.9 + r() * 1.3;
      } else x += 0.8;
    }
  }
  // ---- side walls: thin in x, long in z, one on each side, the one nearest the middle
  for (const kind of ["L", "R"] as const) {
    const sd = kind === "L" ? -1 : 1;
    const cand = segs.filter(({ m, box }) => { const z = sz(box), cx = (box.min.x + box.max.x) / 2; return wall(m) && z.x < 0.9 && z.z > 3 && z.y > 2.0 && box.min.y < 0.8 && Math.sign(cx) === sd && Math.abs(cx) > 2.5 && Math.abs(cx) < 20; });
    if (!cand.length) continue;
    const near = cand.reduce((p, q) => (Math.abs((p.box.min.x + p.box.max.x) / 2) < Math.abs((q.box.min.x + q.box.max.x) / 2) ? p : q));
    const nx = Math.abs((near.box.min.x + near.box.max.x) / 2), same = cand.filter(({ box }) => Math.abs(Math.abs((box.min.x + box.max.x) / 2) - nx) < 0.6);
    for (const { m, box } of same) {
      const face = sd < 0 ? box.max.x : box.min.x, ytop = Math.min(box.max.y, 5), za = Math.max(box.min.z, -9), zb = Math.min(box.max.z, 4.5);
      if (zb - za < 2) continue;
      addBand(kind, za, zb, face, box.max.y, st.wain);
      const rc = segs.filter((q) => q.m !== m && !(q.box.max.y < 0.25) && (sd < 0 ? q.box.min.x < face + 1.1 && q.box.max.x > face - 0.1 : q.box.max.x > face - 1.1 && q.box.min.x < face + 0.1) && sz(q.box).z < 40).map((q) => ({ a0: q.box.min.z, a1: q.box.max.z, y0: q.box.min.y, y1: q.box.max.y }));
      let z = zb - 1.1, n = 0;
      while (z > za + 0.8 && n < 6) {
        const w = 0.8 + r() * 0.8, h = st.win && r() < 0.5 ? 1.5 + r() * 0.4 : w * (0.7 + r() * 0.4), isWin = !!st.win && n % 2 === 0, hh = isWin ? 1.55 : h, ww = isWin ? 1.3 + r() * 0.5 : w, yc = isWin ? Math.min(2.5, ytop - hh / 2 - 0.5) : Math.min(2.4 + r() * 0.3, ytop - hh / 2 - 0.3);
        if (yc - hh / 2 > 1.1 && free(rc, z - ww / 2, z + ww / 2, yc - hh / 2, yc + hh / 2)) {
          const roll = r();
          const o = isWin ? windowObj(ww, hh) : roll < 0.12 && st.clock ? clock() : roll < 0.3 && st.shelf ? shelf(ww * 1.3, r) : picture(ww, hh, st.art[Math.floor(r() * st.art.length)], st.frame, r);
          placeOn(o, kind, z, o instanceof THREE.Group && !isWin && roll >= 0.12 && roll < 0.3 && st.shelf ? yc - 0.2 : yc, face);
          if (isWin) { const sp = new THREE.Mesh(new THREE.PlaneGeometry(1.9, 3.4), new THREE.MeshBasicMaterial({ color: "#dcecff", transparent: true, opacity: 0.12, blending: THREE.AdditiveBlending, depthWrite: false, fog: false, toneMapped: false })); sp.rotation.x = -PI / 2; sp.rotation.z = sd * 0.55; sp.position.set(face - sd * 1.6, 0.04, z); sp.userData.noFly = true; sp.userData.detail = true; g.add(sp); }
          rc.push({ a0: z - ww * 0.8, a1: z + ww * 0.8, y0: yc - hh / 2, y1: yc + hh / 2 });
          z -= ww + 0.9 + r() * 1.2; n++;
        } else z -= 0.7;
      }
    }
  }
  // ---- floor: a rug under the action, or floor markings (lane stripes / hazard / path) on the bare floors
  const floor = segs.filter(({ m, box }) => m.geometry instanceof THREE.PlaneGeometry && sz(box).y < 0.05 && box.min.y > -0.1 && sz(box).x > 6 && sz(box).z > 6).sort((p, q) => sz(q.box).x * sz(q.box).z - sz(p.box).x * sz(p.box).z)[0];
  const fy = floor ? floor.box.max.y + 0.018 : 0.02;
  if (st.rug) {
    const [a, b, c] = st.rug, rg = new THREE.Group(); rg.userData.noFly = true;
    const rb = (w: number, d: number, col: string, y: number) => { const mat = toonMat(col); mat.polygonOffset = true; mat.polygonOffsetFactor = -3; const m = bx(rg, w, 0.012, d, mat, 0, y, 0); return m; };
    rb(6.4, 3.8, c, 0); rb(6.0, 3.4, a, 0.004); rb(5.5, 2.9, b, 0.007); rb(5.3, 2.7, a, 0.01); rb(3.2, 1.4, c, 0.013);
    for (let i = -2; i <= 2; i++) { const d = new THREE.Mesh(new THREE.CircleGeometry(0.28, 4), toonMat(b)); d.rotation.x = -PI / 2; d.position.set(i * 0.62, 0.018, 0); d.userData.noFly = true; rg.add(d); }
    rg.position.set(0, fy, 0.4); g.add(rg);
  } else if (st.mark) {
    for (const sx of [-1, 1]) { const mat = toonMat(st.mark); mat.polygonOffset = true; mat.polygonOffsetFactor = -3; bx(g, 0.1, 0.012, 14, mat, sx * 2.5, fy, -2); }
    for (let i = 0; i < 5; i++) { const mat = toonMat(st.mark); mat.polygonOffset = true; mat.polygonOffsetFactor = -3; bx(g, 5.0, 0.012, 0.1, mat, 0, fy, 2.5 - i * 3.2); }
  }
  s.root.add(g);
};
