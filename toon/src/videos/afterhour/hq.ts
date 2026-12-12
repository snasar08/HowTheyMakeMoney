// Dec 3 round 3 (Sam): the buildroom starts as THAT company's own empty HQ, never a plain beige room. The plan carries `build.hq`
// (pipeline/brand_hq.py normalises the script's "brand" block): brand colours on walls / carpet / light strips, the name as big PLAIN wall text (no logo),
// a wall shape, a furniture family and a unique centerpiece. Shape, family and centerpiece are picked by words in the brand block and, when the writer gives none,
// by a hash of the brand name, so two companies never share a layout. Called from sets.ts buildroom(hq).
import * as THREE from "three";
import SLOTS from "./wallslots.json";
import { productItem, isProduct } from "./productsAll";
import { foodItem, isFood } from "./food";
import { makeThing } from "./things3d";
import { toonMat, paintMat, glowMat, canvasTex, outline, seeded } from "./common";

export type Hq = { name: string; text: string; colors: { dark: string; accent: string; mid: string; light: string }; shape: "hall" | "chamfer" | "alcove" | "arches"; family: "slab" | "round" | "bench" | "pod";
  center: "star" | "bricks" | "globe" | "podium" | "ring" | "tower" | "product" | "none"; product?: string; details: string[]; badge: "controller" | "brick" | "gear" | "star" | "burger" | "ball" | "rocket" | "cart"; kind?: "office" | "warehouse" | "factory" | "store" | "studio"; seed: number; key: string };

const PI = Math.PI;
/** centre + size of a wall slot (wallslots.json is the one list of wall rects; pipeline test checks they never overlap) */
const slot = (id: string) => { const q = (SLOTS.slots as { id: string; u: number[]; v: number[] }[]).find((x) => x.id === id)!; return { u: (q.u[0] + q.u[1]) / 2, v: (q.v[0] + q.v[1]) / 2, w: q.u[1] - q.u[0], h: q.v[1] - q.v[0] }; };
export const hex = (c: string) => new THREE.Color(c);
export const mixHex = (a: string, b: string, k: number) => "#" + hex(a).lerp(hex(b), k).getHexString();
export const lumOf = (c: string) => { const o = hex(c); return 0.2126 * o.r + 0.7152 * o.g + 0.0722 * o.b; };

/** surface colours of the HQ: walls, trim, carpet, rug, wainscot */
export const hqPalette = (hq: Hq) => {
  const { dark, accent, mid, light } = hq.colors;
  const wall = dark, carpet = lumOf(dark) < 0.05 ? "#1f1f22" : mixHex(dark, "#000000", 0.35);
  return { wall, trim: accent, carpet, rug: mid, rug2: accent, band: accent, ceil: mixHex(dark, "#ffffff", 0.12), light, accent, dark, mid };
};

const bxm = (p: THREE.Object3D, w: number, h: number, d: number, col: string, x: number, y: number, z: number, ink = 0, glow = false) => {
  const m = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), glow ? glowMat(col, 1.6) : paintMat(col)); m.position.set(x, y, z); m.castShadow = !glow; if (ink) outline(m, ink); p.add(m); return m;
};
const cyl = (p: THREE.Object3D, rt: number, rb: number, h: number, col: string, x: number, y: number, z: number, ink = 0.02, seg = 24) => {
  const m = new THREE.Mesh(new THREE.CylinderGeometry(rt, rb, h, seg), paintMat(col)); m.position.set(x, y, z); m.castShadow = true; if (ink) outline(m, ink); p.add(m); return m;
};

/** Dec 4: wall text / badge plates are WHOLE or ABSENT. Decided at draw time with the camera that is really rendering (onBeforeRender), so no frame ever shows a clipped "NINTE": opacity 0 when any corner is outside the frame. */
const _bb = new THREE.Box3(), _v = new THREE.Vector3();
const hideWhenPartial = (m: THREE.Mesh) => {
  const mat = m.material as THREE.MeshBasicMaterial; mat.transparent = true;
  m.onBeforeRender = (_r, _s, cam) => {
    m.updateWorldMatrix(true, false); _bb.setFromObject(m); let ok = true;
    for (const x of [_bb.min.x, _bb.max.x]) for (const y of [_bb.min.y, _bb.max.y]) for (const z of [_bb.min.z, _bb.max.z]) { _v.set(x, y, z).project(cam as THREE.Camera); if (_v.z > 1 || Math.abs(_v.x) > 0.96 || Math.abs(_v.y) > 0.96) ok = false; }
    mat.opacity = ok ? 1 : 0;
  };
};

/** big plain brand text on a wall: fits the panel, no logo, no outline art */
const wallText = (g: THREE.Object3D, txt: string, w: number, h: number, fg: string, bg: string | null, x: number, y: number, z: number, ry = 0) => {
  const W = 1024, H = Math.round((1024 * h) / w);
  const tex = canvasTex(W, H, (c) => {
    if (bg) { c.fillStyle = bg; c.fillRect(0, 0, W, H); }
    c.fillStyle = fg; c.textAlign = "center"; c.textBaseline = "middle";
    let size = Math.floor(H * 0.78); c.font = `900 ${size}px "Arial Black", Arial, sans-serif`; const tw = c.measureText(txt).width;
    if (tw > W * 0.92) { size = Math.floor((size * W * 0.92) / tw); c.font = `900 ${size}px "Arial Black", Arial, sans-serif`; }
    c.fillText(txt, W / 2, H / 2 + size * 0.04);
  });
  const m = new THREE.Mesh(new THREE.PlaneGeometry(w, h), new THREE.MeshBasicMaterial({ map: tex, transparent: !bg, toneMapped: false })); m.position.set(x, y, z); m.rotation.y = ry; m.userData.wallText = true; hideWhenPartial(m); g.add(m); return m;
};


// ---------------- the BADGE (no logos, nothing copied): a plain shape in the brand colours with a generic symbol for what the company does, plus the name as plain text ----------------
const BTEX = new Map<string, THREE.Texture>();
export const badgeTex = (hq: Hq, withName = true): THREE.Texture => {
  const key = hq.key + (withName ? "n" : "s"), hit = BTEX.get(key); if (hit) return hit;
  const P = hqPalette(hq), W = 512, H = withName ? 640 : 512;
  const t = canvasTex(W, H, (c) => {
    c.clearRect(0, 0, W, H);
    const cx = 256, cy = 256, R = 236;
    c.fillStyle = P.accent; c.strokeStyle = P.dark; c.lineWidth = 22; c.beginPath();
    if (hq.seed % 3 === 0) c.arc(cx, cy, R, 0, PI * 2); else if (hq.seed % 3 === 1) { for (let i = 0; i < 6; i++) { const a = (i / 6) * PI * 2 + PI / 6; i ? c.lineTo(cx + Math.cos(a) * R, cy + Math.sin(a) * R) : c.moveTo(cx + Math.cos(a) * R, cy + Math.sin(a) * R); } c.closePath(); }
    else { c.roundRect(cx - R, cy - R, R * 2, R * 2, 70); }
    c.fill(); c.stroke();
    c.fillStyle = P.dark; c.strokeStyle = P.dark; c.lineWidth = 16; c.lineCap = "round";
    const b = hq.badge;
    if (b === "controller") { c.beginPath(); c.roundRect(cx - 150, cy - 70, 300, 140, 70); c.fill(); c.fillStyle = P.accent; c.fillRect(cx - 105, cy - 12, 70, 20); c.fillRect(cx - 80, cy - 37, 20, 70); c.beginPath(); c.arc(cx + 80, cy - 20, 16, 0, 7); c.arc(cx + 112, cy + 14, 16, 0, 7); c.fill(); }
    else if (b === "brick") { c.fillRect(cx - 140, cy - 40, 280, 130); for (const x of [-85, 0, 85]) { c.beginPath(); c.roundRect(cx + x - 32, cy - 85, 64, 50, 12); c.fill(); } }
    else if (b === "gear") { c.beginPath(); c.arc(cx, cy, 90, 0, 7); c.fill(); for (let i = 0; i < 8; i++) { const a = (i / 8) * PI * 2; c.save(); c.translate(cx + Math.cos(a) * 105, cy + Math.sin(a) * 105); c.rotate(a); c.fillRect(-22, -22, 44, 44); c.restore(); } c.fillStyle = P.accent; c.beginPath(); c.arc(cx, cy, 38, 0, 7); c.fill(); }
    else if (b === "star") { c.beginPath(); for (let i = 0; i < 10; i++) { const r = i % 2 ? 62 : 150, a = (i / 10) * PI * 2 - PI / 2; i ? c.lineTo(cx + Math.cos(a) * r, cy + Math.sin(a) * r) : c.moveTo(cx + Math.cos(a) * r, cy + Math.sin(a) * r); } c.closePath(); c.fill(); }
    else if (b === "burger") { c.beginPath(); c.arc(cx, cy - 20, 120, PI, 0); c.fill(); c.fillRect(cx - 125, cy - 10, 250, 26); c.fillRect(cx - 120, cy + 34, 240, 24); c.beginPath(); c.roundRect(cx - 118, cy + 70, 236, 40, 18); c.fill(); }
    else if (b === "ball") { c.beginPath(); c.arc(cx, cy, 130, 0, 7); c.stroke(); c.beginPath(); c.moveTo(cx - 130, cy); c.lineTo(cx + 130, cy); c.moveTo(cx, cy - 130); c.lineTo(cx, cy + 130); c.stroke(); }
    else if (b === "rocket") { c.beginPath(); c.moveTo(cx, cy - 150); c.quadraticCurveTo(cx + 80, cy - 40, cx + 50, cy + 90); c.lineTo(cx - 50, cy + 90); c.quadraticCurveTo(cx - 80, cy - 40, cx, cy - 150); c.fill(); c.beginPath(); c.moveTo(cx - 50, cy + 30); c.lineTo(cx - 110, cy + 110); c.lineTo(cx - 40, cy + 90); c.moveTo(cx + 50, cy + 30); c.lineTo(cx + 110, cy + 110); c.lineTo(cx + 40, cy + 90); c.fill(); }
    else { c.fillRect(cx - 120, cy - 70, 250, 20); c.fillRect(cx - 90, cy - 50, 210, 100); for (const x of [-60, 70]) { c.beginPath(); c.arc(cx + x, cy + 90, 24, 0, 7); c.fill(); } }
    if (withName) { c.fillStyle = P.accent; c.strokeStyle = P.dark; c.lineWidth = 14; c.textAlign = "center"; c.textBaseline = "middle"; let sz = 110; const nm = hq.text.toUpperCase(); c.font = `900 ${sz}px "Arial Black", Arial, sans-serif`; const w = c.measureText(nm).width; if (w > 480) { sz = Math.floor((sz * 480) / w); c.font = `900 ${sz}px "Arial Black", Arial, sans-serif`; } c.lineJoin = "round"; c.strokeText(nm, cx, 575); c.fillText(nm, cx, 575); }
  });
  BTEX.set(key, t); return t;
};
export const badgePlane = (hq: Hq, w: number, withName = true, lit = false) => {
  const h = withName ? w * 1.25 : w, m = new THREE.Mesh(new THREE.PlaneGeometry(w, h), new THREE.MeshBasicMaterial({ map: badgeTex(hq, withName), transparent: true, toneMapped: false, side: THREE.DoubleSide, ...(lit ? {} : {}) })); m.userData.wallText = true; hideWhenPartial(m); return m;
};

/** the wall shape: extra structure on top of the plain 16 x 12 box (the box itself stays, so the camera rules keep working) */
const shape = (g: THREE.Group, hq: Hq, P: ReturnType<typeof hqPalette>) => {
  const H = 6.5;
  if (hq.shape === "chamfer") {   // the back corners are cut by diagonal walls with a glowing seam
    for (const sx of [-1, 1]) {
      const d = bxm(g, 4.4, H, 0.3, P.wall, sx * 6.3, H / 2, -5.6); d.rotation.y = -sx * PI / 4; d.castShadow = false;
      const s = bxm(g, 0.12, H - 0.4, 0.34, P.accent, sx * 4.85, H / 2, -4.55, 0, true); s.rotation.y = -sx * PI / 4;
      bxm(g, 3.6, 0.5, 0.06, P.accent, sx * 6.3, 1.0, -5.45).rotation.y = -sx * PI / 4;
    }
  } else if (hq.shape === "alcove") {   // a raised stage along the back wall, two big pillars at its front corners
    bxm(g, 10.5, 0.28, 3.4, P.accent, 0, 0.14, -5.2); bxm(g, 10.9, 0.1, 3.8, P.dark, 0, 0.05, -5.2);
    for (const sx of [-1, 1]) { cyl(g, 0.38, 0.38, H, P.dark, sx * 5.4, H / 2, -3.5, 0.02); bxm(g, 0.9, 0.3, 0.9, P.accent, sx * 5.4, 0.15, -3.5); bxm(g, 0.82, 0.12, 0.82, P.accent, sx * 5.4, 4.0, -3.5); }
    bxm(g, 10.8, 0.4, 0.5, P.accent, 0, H - 0.25, -3.5);
  } else if (hq.shape === "arches") {   // a rhythm of tall arch frames along both side walls
    for (const sx of [-1, 1]) for (const z of [-4.8, -1.4, 2.0, 5.4]) {
      const a = new THREE.Group(); a.position.set(sx * 7.55, 0, z); a.rotation.y = sx * PI / 2; g.add(a);
      for (const q of [-1, 1]) bxm(a, 0.28, 3.9, 0.28, P.accent, q * 1.0, 1.95, 0);
      const arc = new THREE.Mesh(new THREE.TorusGeometry(1.0, 0.14, 8, 20, PI), paintMat(P.accent)); arc.position.set(0, 3.9, 0); a.add(arc);
    }
  }
};

/** library furniture models a centerpiece may show (pipeline/room_kits.py LIBRARY_PARTS: a test keeps them equal) */
const LIB_CENTER = new Set(["modernsofa", "bookshelf", "armchair", "designchair", "doublebed", "diningtable"]);
/** a unique centerpiece, always behind the hero's spot and clear of the door lane sides */
const centerpiece = (g: THREE.Group, hq: Hq, P: ReturnType<typeof hqPalette>) => {
  const c = new THREE.Group(); c.name = "centerpiece"; c.position.set(0, 0, -4.9); g.add(c);
  if (hq.center === "none") return;
  const plinth = (r: number) => { cyl(c, r, r * 1.08, 0.3, P.dark, 0, 0.15, 0, 0.02); cyl(c, r * 0.92, r * 0.92, 0.06, P.accent, 0, 0.33, 0, 0); };
  const gold = P.accent, body = mixHex(P.accent, "#ffffff", 0.25);
  if (hq.center === "product") {   // Dec 4 (Nintendo): the centerpiece IS the brand's product: a big model of it on a plinth (a console, a deck of cards, a burrito ...)
    plinth(1.0); const pn = hq.product ?? "";
    let it: THREE.Object3D | undefined;
    if (isProduct(pn)) it = productItem(pn, P.accent, P.dark); else if (isFood(pn)) it = foodItem(pn).root;
    else if (LIB_CENTER.has(pn)) { const th = makeThing(pn); th.root.scale.setScalar(2.4 / Math.max(0.1, th.size)); it = th.root; }      // Dec 10 (IKEA): a furniture brand's centerpiece is a big furniture model on the plinth
    if (it && LIB_CENTER.has(pn)) { it.name = "centerpiece_" + pn; it.position.set(0, 0.36, 0); it.rotation.y = -0.35; c.add(it); }
    else if (it) { it.name = "centerpiece_" + pn; it.scale.setScalar(isProduct(pn) ? 4.4 : 5.5); it.position.set(0, 1.35, 0); it.rotation.y = -0.35; c.add(it); }
  } else if (hq.center === "star") {   // a giant faceted star on a plinth
    plinth(1.1);
    const st = new THREE.Shape(); for (let i = 0; i < 10; i++) { const r = i % 2 ? 0.55 : 1.2, a = (i / 10) * PI * 2 + PI / 2; i ? st.lineTo(Math.cos(a) * r, Math.sin(a) * r) : st.moveTo(Math.cos(a) * r, Math.sin(a) * r); }
    const m = new THREE.Mesh(new THREE.ExtrudeGeometry(st, { depth: 0.3, bevelEnabled: true, bevelSize: 0.05, bevelThickness: 0.05, bevelSegments: 1 }), paintMat(gold)); m.position.set(0, 1.9, -0.15); m.castShadow = true; outline(m, 0.02); c.add(m);
  } else if (hq.center === "bricks") {   // a toy-brick tower
    plinth(1.3);
    const cols = [P.accent, P.dark, P.mid, body];
    for (let i = 0; i < 6; i++) { const w = 1.5 - i * 0.14, b = bxm(c, w, 0.42, w * 0.62, cols[i % cols.length], 0, 0.55 + i * 0.43, 0, 0.02); b.rotation.y = (i % 2 ? 0.1 : -0.08);
      for (const sx of [-1, 1]) for (const sz of [-1, 1]) cyl(b, 0.12, 0.12, 0.1, cols[i % cols.length], sx * w * 0.24, 0.24, sz * w * 0.14, 0.01, 12); }
  } else if (hq.center === "globe") {   // a recognisable world globe: blue oceans, green continents, a tilted brand-coloured ring, on a plinth (Dec 4: a plain red ball read as nothing)
    plinth(0.8); c.name = "centerpiece_globe";
    const W = 512, H = 256, tex = canvasTex(W, H, (g2) => {
      g2.fillStyle = "#2a6fd0"; g2.fillRect(0, 0, W, H); g2.fillStyle = "#4fae5a";
      const blob = (x: number, y: number, rx: number, ry: number) => { g2.beginPath(); g2.ellipse(x, y, rx, ry, 0.3, 0, PI * 2); g2.fill(); };
      for (const k of [0, 1]) { blob(110 + k * 256, 80, 60, 38); blob(90 + k * 256, 150, 34, 50); blob(190 + k * 256, 120, 40, 60); blob(170 + k * 256, 205, 30, 20); }
    });
    const gl = new THREE.Mesh(new THREE.SphereGeometry(0.8, 28, 20), toonMat("#ffffff", { map: tex })); gl.name = "globe_ball"; gl.position.y = 1.4; gl.rotation.set(0.35, 0, 0.4); gl.castShadow = true; outline(gl, 0.02); c.add(gl);
    const r = new THREE.Mesh(new THREE.TorusGeometry(0.9, 0.035, 6, 40), paintMat(gold)); r.name = "globe_ring"; r.position.y = 1.4; r.rotation.set(PI / 2 - 0.35, 0, 0.4); c.add(r);
  } else if (hq.center === "podium") {   // a trophy podium with three steps and a cup
    for (let i = 0; i < 3; i++) bxm(c, 2.4 - i * 0.6, 0.3, 1.2 - i * 0.2, i % 2 ? P.accent : P.dark, 0, 0.15 + i * 0.3, 0, 0.02);
    cyl(c, 0.3, 0.12, 0.5, gold, 0, 1.2, 0, 0.02); cyl(c, 0.12, 0.12, 0.35, gold, 0, 0.8, 0, 0.02); bxm(c, 0.5, 0.1, 0.5, gold, 0, 0.98, 0, 0.02);
  } else if (hq.center === "ring") {   // a glowing ring gate
    plinth(0.9);
    const r = new THREE.Mesh(new THREE.TorusGeometry(1.2, 0.12, 12, 40), glowMat(gold, 1.6)); r.position.y = 1.9; c.add(r);
    const r2 = new THREE.Mesh(new THREE.TorusGeometry(0.8, 0.06, 8, 32), paintMat(P.dark)); r2.position.y = 1.9; r2.rotation.y = 0.5; c.add(r2);
  } else {   // tower: a stack of lit blocks, a skyline model
    plinth(1.2);
    const rr = seeded(hq.seed + 3);
    for (let i = 0; i < 5; i++) { const w = 0.38 + rr() * 0.3, h = 0.9 + rr() * 1.3; bxm(c, w, h, w, i % 2 ? P.accent : P.mid, (i - 2) * 0.46, 0.36 + h / 2, (rr() - 0.5) * 0.4, 0.02); }
  }
};

// ---------------- Dec 3: the hq KIND drives the GEOMETRY (not only the colours) ----------------
// warehouse: high ceiling + steel trusses + hanging lamps, tall pallet racks with bulk boxes down both side walls, concrete floor with painted aisle lines, flatbed carts.
// factory: same hall, hazard-striped concrete, conveyor belts + steel columns + pipes. store: shop-tile floor, low shelf gondolas with products, a checkout lane. studio: dark floor, light rig, backdrop drapes.
const name4 = (hq: Hq) => hq.text.toUpperCase();
const BULK = ["#c9a26b", "#b98a52", "#d8b987", "#a97b45"];
const floorPlane = (g: THREE.Group, tex: THREE.Texture) => { const m = new THREE.Mesh(new THREE.PlaneGeometry(16, 22), new THREE.MeshBasicMaterial({ map: tex, toneMapped: false })); m.rotation.x = -PI / 2; m.position.set(0, 0.02, 3); m.material.color.setScalar(0.62); m.material.polygonOffset = true; m.material.polygonOffsetFactor = -2; g.add(m); };
const concreteTex = (P: ReturnType<typeof hqPalette>, hazard: boolean) => { const t = canvasTex(512, 512, (c) => {
  c.fillStyle = "#5a5e66"; c.fillRect(0, 0, 512, 512); c.strokeStyle = "#7a7d83"; c.lineWidth = 4; for (const k of [0, 256]) { c.beginPath(); c.moveTo(k, 0); c.lineTo(k, 512); c.moveTo(0, k); c.lineTo(512, k); c.stroke(); }
  c.fillStyle = "rgba(255,255,255,0.05)"; for (let i = 0; i < 40; i++) c.fillRect((i * 97) % 512, (i * 53) % 512, 60, 18);
  c.fillStyle = hazard ? "#f2c200" : "#e9c21c"; c.fillRect(0, 0, 512, 10); c.fillRect(0, 502, 512, 10);   // a painted line along the tile edge: tiles repeat, so the aisle lines form a grid
  if (hazard) { c.fillStyle = "#222"; for (let i = 0; i < 16; i++) c.fillRect(i * 32 + 8, 0, 14, 10); }
}); t.wrapS = t.wrapT = THREE.RepeatWrapping; t.repeat.set(3, 4); void P; return t; };
const rackBay = (g: THREE.Group, x: number, z: number, ry: number, P: ReturnType<typeof hqPalette>, rr: () => number, len = 2.6, H = 3.3) => {
  const paint = (k: number) => (rr() < 0.5 ? [P.accent, P.mid, P.dark, P.light][k] : BULK[k]);   // half the boxes are shrink-wrapped in the brand colours
  const r = new THREE.Group(); r.position.set(x, 0, z); r.rotation.y = ry; g.add(r);
  for (const sx of [-len / 2, len / 2]) for (const sz of [-0.45, 0.45]) bxm(r, 0.1, H, 0.1, P.accent, sx, H / 2, sz, 0.015);   // uprights in the brand accent
  for (const y of [0.18, 1.2, 2.25]) {
    for (const sz of [-0.45, 0.45]) bxm(r, len + 0.1, 0.12, 0.08, P.mid, 0, y, sz, 0.01);   // beams
    bxm(r, len, 0.05, 0.9, "#6e5a43", 0, y + 0.08, 0);   // pallet deck
    let bx0 = -len / 2 + 0.3; while (bx0 < len / 2 - 0.2) { const w = 0.45 + rr() * 0.3, h = 0.55 + rr() * 0.35, k = Math.floor(rr() * 4); bxm(r, w, h, 0.7, paint(k), bx0 + w / 2 - 0.1, y + 0.1 + h / 2, (rr() - 0.5) * 0.08, 0.015); if (rr() > 0.5) bxm(r, w * 0.9, 0.3, 0.6, k % 2 ? P.accent : P.mid, bx0 + w / 2 - 0.1, y + 0.1 + h + 0.15, 0, 0.012); bx0 += w + 0.06; }
  }
};
const flatbed = (g: THREE.Group, x: number, z: number, ry: number, P: ReturnType<typeof hqPalette>) => {
  const c = new THREE.Group(); c.position.set(x, 0, z); c.rotation.y = ry; g.add(c);
  bxm(c, 1.5, 0.08, 0.8, P.mid, 0, 0.38, 0, 0.02);   // flat deck
  for (const [sx, sz] of [[-0.62, -0.32], [0.62, -0.32], [-0.62, 0.32], [0.62, 0.32]]) cyl(c, 0.1, 0.1, 0.07, "#222", sx, 0.12, sz, 0.01, 14).rotation.x = PI / 2;
  bxm(c, 0.05, 0.9, 0.7, P.accent, -0.78, 0.8, 0, 0.015); bxm(c, 0.05, 0.05, 0.8, P.accent, -0.84, 1.22, 0);   // push handle
  bxm(c, 0.6, 0.45, 0.5, BULK[0], 0.1, 0.65, 0.12, 0.015); bxm(c, 0.5, 0.35, 0.45, P.accent, 0.35, 0.6, -0.15, 0.015); bxm(c, 0.45, 0.3, 0.4, BULK[2], 0.12, 1.02, 0.1, 0.015);
};
const trusses = (g: THREE.Group, H: number, P: ReturnType<typeof hqPalette>) => {
  const deck = new THREE.Mesh(new THREE.PlaneGeometry(16, 22), paintMat("#3c3f46")); deck.rotation.x = PI / 2; deck.position.set(0, H - 0.02, 3); g.add(deck);
  for (let z = -6; z <= 12; z += 3) { bxm(g, 15.8, 0.28, 0.2, "#5c6168", 0, H - 0.4, z, 0.01); for (let x = -7; x <= 7; x += 2.3) bxm(g, 0.08, 0.5, 0.08, "#5c6168", x, H - 0.55, z + 0.1); }
  for (const x of [-5.5, -2, 2, 5.5]) for (const z of [-4, 1, 6]) { cyl(g, 0.01, 0.01, 1.8, "#222", x, H - 1.3, z, 0, 6); const sh = new THREE.Mesh(new THREE.ConeGeometry(0.55, 0.4, 20, 1, true), paintMat("#d9dde2")); sh.position.set(x, H - 2.3, z); g.add(sh); bxm(g, 0.5, 0.05, 0.5, "#fff6d6", x, H - 2.45, z, 0, true); }
};
const kindDecor = (g: THREE.Group, hq: Hq, P: ReturnType<typeof hqPalette>): boolean => {
  const k = hq.kind, rr = seeded(hq.seed + 11);
  if (k === "office" || !k) return false;
  if (k === "warehouse" || k === "factory") {
    const H = 9; floorPlane(g, concreteTex(P, k === "factory")); trusses(g, H, P);
    // brand wall band high up (the walls below are grey concrete): the red stays an upper band, the hall itself is steel + boxes
    const band = (w: number, d: number, x: number, z: number) => bxm(g, w, H - 6.1, d, P.wall, x, 6.1 + (H - 6.1) / 2, z);
    band(16, 0.04, 0, -6.985); for (const sx of [-1, 1]) band(0.04, 22, sx * 7.985, 3.0);
    // floor: bold painted aisle lines down the hall (they converge from every hero camera) + dashed cross lines, in the brand accent (hazard yellow in a factory)
    const line = k === "factory" ? "#f2c200" : P.accent, strip = (w: number, d: number, x: number, z: number, col = line) => { const m = new THREE.Mesh(new THREE.PlaneGeometry(w, d), new THREE.MeshBasicMaterial({ color: col, toneMapped: false })); m.rotation.x = -PI / 2; m.position.set(x, 0.035, z); m.material.polygonOffset = true; m.material.polygonOffsetFactor = -6; g.add(m); };
    for (const x of [-2.3, 2.3]) { strip(0.32, 21, x, 3.4); strip(0.1, 21, x * 1.0 + (x < 0 ? -0.3 : 0.3), 3.4, "#ffffff"); }
    for (const z of [-5, -2, 1, 4, 7, 10]) for (const x of [-5.5, -3.4, 3.4, 5.5]) strip(1.2, 0.22, x, z);
    // brand banners hanging from the trusses
    for (const [bx0, bz] of [[-3.6, -2.0], [3.6, -2.0], [-5.4, 2.8], [5.4, 2.8]]) { wallText(g, name4(hq), 2.6, 1.1, P.accent, P.wall, bx0, 5.1, bz); for (const dx of [-1.2, 1.2]) bxm(g, 0.03, 3.5, 0.03, "#222", bx0 + dx, 6.9, bz - 0.01); }
    if (k === "warehouse") {
      for (const sx of [-1, 1]) for (let z = -5.2; z < 9; z += 2.7) rackBay(g, sx * 7.15, z, sx * PI / 2 * -1 + PI, P, rr);   // tall pallet racks with bulk boxes down both side walls
      flatbed(g, -3.4, 3.4, 0.3, P); flatbed(g, 4.0, 5.0, -0.5, P); flatbed(g, 3.6, -3.4, 1.2, P);
      for (let i = 0; i < 6; i++) bxm(g, 0.8, 0.7, 0.7, BULK[i % 4], -5.2 + (i % 3) * 0.85, 0.35 + Math.floor(i / 3) * 0.7, -5.9, 0.015);   // a stack of bulk boxes by the back wall
    } else {
      for (const sx of [-1, 1]) { bxm(g, 1.0, 0.7, 22, "#3b3f46", sx * 7.1, 0.35, 3, 0.02); bxm(g, 0.8, 0.06, 22, "#222", sx * 7.1, 0.73, 3); for (let z = -5; z < 9; z += 1.8) bxm(g, 0.5, 0.4, 0.5, BULK[Math.floor(rr() * 4)], sx * 7.1, 0.95, z, 0.015); }   // conveyor belts carrying parts
      for (const sx of [-1, 1]) for (let z = -4; z < 9; z += 4.5) bxm(g, 0.35, H, 0.35, P.accent, sx * 6.2, H / 2, z, 0.02);   // steel columns
      for (const x of [-3, 3]) cyl(g, 0.18, 0.18, 22, "#7b8088", x, H - 1.1, 3, 0.01, 12).rotation.x = PI / 2;   // pipes along the ceiling
    }
    return true;
  }
  if (k === "store") {
    const t = canvasTex(512, 512, (c) => { c.fillStyle = "#e9e6df"; c.fillRect(0, 0, 512, 512); c.fillStyle = "#cfcac0"; for (let i = 0; i < 8; i++) for (let j = 0; j < 8; j++) if ((i + j) % 2) c.fillRect(i * 64, j * 64, 64, 64); }); t.wrapS = t.wrapT = THREE.RepeatWrapping; t.repeat.set(4, 5.5); floorPlane(g, t);
    for (const sx of [-1, 1]) for (let z = -5; z < 9; z += 2.4) { const s = new THREE.Group(); s.position.set(sx * 7.0, 0, z); g.add(s); bxm(s, 0.6, 1.9, 2.0, P.dark, 0, 0.95, 0, 0.02); for (const y of [0.45, 0.95, 1.45]) { bxm(s, 0.7, 0.05, 2.05, P.accent, 0, y, 0); for (let i = 0; i < 4; i++) bxm(s, 0.35, 0.3, 0.35, [P.accent, P.light, P.mid, "#ffffff"][(i + Math.floor(rr() * 4)) % 4], 0.0, y + 0.18, -0.75 + i * 0.5, 0.012); } }
    bxm(g, 2.4, 1.0, 0.9, P.dark, 3.4, 0.5, -3.0, 0.02); bxm(g, 2.4, 0.06, 1.0, P.accent, 3.4, 1.03, -3.0);   // checkout lane
    return true;
  }
  if (k === "studio") {
    const t = canvasTex(256, 256, (c) => { c.fillStyle = "#1c1d22"; c.fillRect(0, 0, 256, 256); c.strokeStyle = "#2c2e36"; c.lineWidth = 3; c.strokeRect(0, 0, 256, 256); }); t.wrapS = t.wrapT = THREE.RepeatWrapping; t.repeat.set(5, 7); floorPlane(g, t);
    for (const sx of [-1, 1]) for (let z = -4; z < 9; z += 3.6) bxm(g, 0.12, 5.2, 1.6, mixHex(P.dark, "#000000", 0.4), sx * 7.5, 2.6, z, 0.01);   // heavy drapes
    bxm(g, 15, 0.12, 0.12, "#111", 0, 6.0, -1.5); bxm(g, 15, 0.12, 0.12, "#111", 0, 6.0, 4.5); for (const x of [-5, -2.5, 0, 2.5, 5]) { bxm(g, 0.4, 0.4, 0.5, "#222", x, 5.8, -1.5, 0.01); bxm(g, 0.32, 0.32, 0.05, "#fff6d6", x, 5.8, -1.26, 0, true); }
    return true;
  }
  return false;
};

/** all the HQ decor that goes in the set group (the set's own box is built with the palette in sets.ts) */
export const hqDecor = (g: THREE.Group, hq: Hq) => {
  const P = hqPalette(hq), H = hq.kind === "warehouse" || hq.kind === "factory" ? 9 : 6.5, name = hq.text.toUpperCase();
  shape(g, hq, P); centerpiece(g, hq, P);
  // the name, big and plain, each item in its own wall slot (never under the clock, never cut by a neighbour): back wall row above the door + both side walls
  { const t = slot("text_main"), tl = slot("text_l"), tr = slot("text_r"); wallText(g, name, t.w, t.h, P.accent, null, t.u, t.v, -6.96); wallText(g, name, tl.w, tl.h, P.accent, null, tl.u, tl.v, -6.96); wallText(g, name, tr.w, tr.h, P.accent, null, tr.u, tr.v, -6.96);
    for (const [sd, sx, ry] of [["left", -1, PI / 2], ["right", 1, -PI / 2]] as [string, number, number][]) for (const id of ["text_a_", "text_b_"]) { const q = slot(id + sd); wallText(g, name, q.w, q.h, P.accent, null, sx * 7.96, q.v, q.u, ry); }
    // badges (generic symbol + plain name) on the walls and as a floor decal
    for (const id of ["badge_l", "badge_r"]) { const q = slot(id), b = badgePlane(hq, Math.min(q.w, q.h / 1.25)); b.position.set(q.u, q.v, -6.94); g.add(b); }
    for (const [sd, sx, ry] of [["left", -1, PI / 2], ["right", 1, -PI / 2]] as [string, number, number][]) { const q = slot("badge_" + sd), b = badgePlane(hq, Math.min(q.w, q.h / 1.25)); b.position.set(sx * 7.93, q.v, q.u); b.rotation.y = ry; g.add(b); }
    const fl = badgePlane(hq, 3.6, false); fl.rotation.x = -PI / 2; fl.position.set(0, 0.02, -2.9); g.add(fl); }
  // accent band round the walls + brand light strips on the ceiling
  bxm(g, 16, 0.35, 0.06, P.accent, 0, 1.55, -6.95); for (const sx of [-1, 1]) bxm(g, 0.06, 0.35, 22, P.accent, sx * 7.96, 1.55, 3.0);
  bxm(g, 16, 0.08, 0.05, P.accent, 0, 3.74, -6.93, 0, true);
  const kinded = kindDecor(g, hq, P);   // warehouse / factory / store / studio: own floor, ceiling, racks (no carpet, no office light strips)
  if (!kinded) for (const x of [-4.6, -1.5, 1.5, 4.6]) bxm(g, 0.35, 0.05, 20, P.accent, x, H - 0.06, 2.5, 0, true);
  const rr = seeded(hq.seed);
  // carpet: a bold brand pattern (stripes / diamonds / rings by seed) so the floor is never plain
  const pat = hq.seed % 3, ctex = canvasTex(512, 512, (c) => {
    c.fillStyle = P.carpet; c.fillRect(0, 0, 512, 512); c.fillStyle = P.rug; c.strokeStyle = P.accent; c.lineWidth = 14;
    if (pat === 0) { for (let i = 0; i < 4; i++) c.fillRect(i * 128 + 40, 0, 48, 512); }
    else if (pat === 1) { for (let i = 0; i < 4; i++) for (let j = 0; j < 4; j++) { c.beginPath(); c.moveTo(i * 128 + 64, j * 128 + 12); c.lineTo(i * 128 + 116, j * 128 + 64); c.lineTo(i * 128 + 64, j * 128 + 116); c.lineTo(i * 128 + 12, j * 128 + 64); c.closePath(); if ((i + j) % 2) c.fill(); else c.stroke(); } }
    else { for (let k = 1; k <= 3; k++) { c.beginPath(); c.arc(256, 256, k * 80, 0, PI * 2); c.stroke(); } }
  });
  ctex.wrapS = ctex.wrapT = THREE.RepeatWrapping; ctex.repeat.set(4, 5.5);
  if (!kinded) {
  const car = new THREE.Mesh(new THREE.PlaneGeometry(16, 22), new THREE.MeshBasicMaterial({ map: ctex, toneMapped: false })); car.rotation.x = -PI / 2; car.position.set(0, 0.006, 3); car.material.color.setScalar(0.78); g.add(car);
  const lane = new THREE.Mesh(new THREE.PlaneGeometry(3.4, 12), new THREE.MeshBasicMaterial({ color: P.accent, toneMapped: false })); lane.rotation.x = -PI / 2; lane.position.set(0, 0.009, -2); lane.material.color.multiplyScalar(0.8); g.add(lane);   // a runner in the brand colour from the door to the hero
  const lane2 = new THREE.Mesh(new THREE.PlaneGeometry(3.0, 11.6), new THREE.MeshBasicMaterial({ color: P.carpet, toneMapped: false })); lane2.rotation.x = -PI / 2; lane2.position.set(0, 0.011, -2); g.add(lane2); }
  if (hq.details.includes("banners")) for (const [sd, sx, ry] of [["left", -1, PI / 2], ["right", 1, -PI / 2]] as [string, number, number][]) { const q = slot("detail_" + sd); bxm(g, 0.05, q.h, q.w, P.accent, sx * 7.9, q.v, q.u); if (name.length <= 4) wallText(g, name, q.w * 0.8, 0.5, P.dark, null, sx * 7.86, q.v, q.u, ry); }   // Dec 4: a cut-off name ("NIN") is partial text: whole name or none
  if (hq.details.includes("mural")) for (const [sd, sx, ry] of [["left", -1, PI / 2], ["right", 1, -PI / 2]] as [string, number, number][]) { const q = slot("detail_" + sd), mt = canvasTex(256, 360, (c) => { c.fillStyle = P.dark; c.fillRect(0, 0, 256, 360); for (let i = 0; i < 8; i++) { c.fillStyle = [P.accent, P.mid, P.light][i % 3]; c.fillRect(rr() * 200, rr() * 300, 30 + rr() * 60, 30 + rr() * 50); } }); const m = new THREE.Mesh(new THREE.PlaneGeometry(q.w, q.h), new THREE.MeshBasicMaterial({ map: mt, toneMapped: false })); m.position.set(sx * 7.93, q.v, q.u); m.rotation.y = ry; g.add(m); }
  void toonMat;
};
