// Dec 3 style 3 WORLD (pipeline/world_format.py): every line is a literal picture at world scale, in the COMPANY'S OWN dressed world,
// joined by ONE continuous camera track. The whole Short is a single scene (cached per script): one pad ("island") per line along a route,
// each with the line's set-piece (earth, rings of the story's prop, a prop mountain, a prop line, a question mark, a big thing, a sign),
// the company HQ behind it (brand colours + name as plain text, products as decor) and a small hero who DOES something. The camera is a
// pure function of the absolute frame: push / orbit / pullout / fly around the piece, then a smooth transit to the next pad.
import * as THREE from "three";
import { toonMat, glowMat, seeded, canvasTex } from "./common";
import { makeThing, isCodeThing } from "./things3d";
import { makeChar } from "./char";
import type { Char, Look } from "./char";
import type { Pov3, CamOut } from "./pov3d";

type V3 = [number, number, number];
export type WLine = { a: number; n: number; move: string; pic: string; label: string; word: string };
export type WTheme = { sky: string[]; pad: string; rim: string; cols: string[]; tod: string; stars: boolean; deco: string[]; prop: string; decor?: string[]; text: string; walls?: string[]; hq: string; shape?: number; center?: string; details?: string[]; extra?: string[]; land: string[]; sun: string; seed: number };
export type WorldFull = { theme: WTheme; lines: WLine[]; look: Look };

const PI = Math.PI;
const clamp = (x: number, a = 0, b = 1) => Math.max(a, Math.min(b, x));
const sm = (x: number) => { x = clamp(x); return x * x * (3 - 2 * x); };
const lerp = (a: number, b: number, k: number) => a + (b - a) * k;
const pop = (x: number) => (x <= 0 ? 0.001 : x >= 1 ? 1 : 1 + 2.2 * (x - 1) ** 3 + 1.2 * (x - 1) ** 2);
const T = toonMat;
const HERO_K = 3.3;                  // the hero is small next to the piece but readable
const SPACING = 52, PAD_R = 17;

const ms = (p: THREE.Object3D, g: THREE.BufferGeometry, m: THREE.Material, x = 0, y = 0, z = 0) => { const o = new THREE.Mesh(g, m); o.position.set(x, y, z); p.add(o); return o; };
const bx = (p: THREE.Object3D, w: number, h: number, d: number, m: THREE.Material, x = 0, y = 0, z = 0) => ms(p, new THREE.BoxGeometry(w, h, d), m, x, y, z);
const cy = (p: THREE.Object3D, rt: number, rb: number, h: number, m: THREE.Material, x = 0, y = 0, z = 0, seg = 20) => ms(p, new THREE.CylinderGeometry(rt, rb, h, seg), m, x, y, z);
const sp = (p: THREE.Object3D, r: number, m: THREE.Material, x = 0, y = 0, z = 0) => ms(p, new THREE.SphereGeometry(r, 20, 14), m, x, y, z);

const dim = (c: string, k: number) => "#" + new THREE.Color(c).multiplyScalar(k).getHexString();
const lum = (c: string) => { const o = new THREE.Color(c); return 0.3 * o.r + 0.59 * o.g + 0.11 * o.b; };

/** plain text on a board (the company name only, never a logo) */
const textPlane = (text: string, w: number, h: number, bg: string | null, fg: string, edge?: string): THREE.Mesh => {
  const W = 512, H = Math.round(512 * h / w);
  const tex = canvasTex(W, H, (g) => {
    if (bg) { g.fillStyle = bg; g.fillRect(0, 0, W, H); if (edge) { g.strokeStyle = edge; g.lineWidth = 12; g.strokeRect(8, 8, W - 16, H - 16); } }
    g.fillStyle = fg; g.textAlign = "center"; g.textBaseline = "middle";
    let fs = H * 0.62; g.font = `900 ${fs}px Arial Black, Arial, sans-serif`;
    while (g.measureText(text).width > W * 0.9 && fs > 10) { fs *= 0.92; g.font = `900 ${fs}px Arial Black, Arial, sans-serif`; }
    g.lineWidth = fs * 0.12; g.strokeStyle = "#0b0b10"; if (!bg) g.strokeText(text, W / 2, H / 2 + fs * 0.04);
    g.fillText(text, W / 2, H / 2 + fs * 0.04);
  });
  const m = new THREE.Mesh(new THREE.PlaneGeometry(w, h), new THREE.MeshBasicMaterial({ map: tex, transparent: !bg, toneMapped: false, depthWrite: !!bg }));
  m.renderOrder = bg ? 1 : 20; return m;
};

// ------------------------------------------------------------------ the story's props (generic shapes, theme colours)
type PropFn = (cols: string[], k: number) => THREE.Group;
const PROPS: Record<string, PropFn> = {
  can: (c, k) => { const g = new THREE.Group(); cy(g, 0.36, 0.36, 1.1, T(c[k % c.length] === "#ffffff" ? "#c9ced6" : c[(k) % c.length]), 0, 0.55, 0, 14); cy(g, 0.37, 0.37, 0.32, T(c[(k + 2) % c.length]), 0, 0.6, 0, 14); cy(g, 0.3, 0.36, 0.08, T("#d7dbe2"), 0, 1.12, 0, 14); return g; },
  donut: (c, k) => { const g = new THREE.Group(); const a = ms(g, new THREE.TorusGeometry(0.5, 0.22, 10, 18), T("#d9a066"), 0, 0.3, 0); a.rotation.x = PI / 2; const b = ms(g, new THREE.TorusGeometry(0.5, 0.2, 10, 18), T(c[k % c.length]), 0, 0.4, 0); b.rotation.x = PI / 2; return g; },
  brick: (c, k) => { const g = new THREE.Group(); const col = T(c[k % c.length]); bx(g, 1.1, 0.6, 0.7, col, 0, 0.3, 0); cy(g, 0.14, 0.14, 0.14, col, -0.28, 0.67, 0, 8); cy(g, 0.14, 0.14, 0.14, col, 0.28, 0.67, 0, 8); return g; },
  candy: (c, k) => { const g = new THREE.Group(); const m = sp(g, 0.42, T(c[k % c.length]), 0, 0.3, 0); m.scale.y = 0.62; return g; },
  cookie: () => { const g = new THREE.Group(); cy(g, 0.55, 0.55, 0.14, T("#2a1a14"), 0, 0.1, 0, 20); cy(g, 0.5, 0.5, 0.1, T("#fff4e0"), 0, 0.24, 0, 20); cy(g, 0.55, 0.55, 0.14, T("#2a1a14"), 0, 0.38, 0, 20); return g; },
  coin: (c, k) => { const g = new THREE.Group(); cy(g, 0.5, 0.5, 0.12, T(c[k % c.length]), 0, 0.5, 0, 22).rotation.x = PI / 2; return g; },
  card: (c, k) => { const g = new THREE.Group(); bx(g, 0.9, 1.25, 0.06, T(c[k % c.length]), 0, 0.65, 0); bx(g, 0.9, 0.18, 0.07, T(c[(k + 1) % c.length]), 0, 0.9, 0); return g; },
  box: (c, k) => { const g = new THREE.Group(); bx(g, 1, 0.8, 0.9, T("#c9a36b"), 0, 0.4, 0); bx(g, 1.02, 0.12, 0.25, T(c[k % c.length]), 0, 0.82, 0); return g; },
  gpu: (c) => { const g = new THREE.Group(); bx(g, 1.5, 0.12, 0.7, T("#14161a"), 0, 0.35, 0); bx(g, 1.3, 0.3, 0.6, T("#23262c"), 0, 0.55, 0); for (const x of [-0.35, 0.35]) cy(g, 0.22, 0.22, 0.08, glowMat(c[0], 1.6), x, 0.72, 0, 16); return g; },
};
const unit = (name: string, cols: string[], k: number, h = 1.2): THREE.Group => {
  if (PROPS[name]) return PROPS[name](cols, k);
  if (isCodeThing(name)) { const th = makeThing(name), g = new THREE.Group(), s = h / th.size; th.root.scale.setScalar(s); g.add(th.root); return g; }
  return PROPS.box(cols, k);
};

// ------------------------------------------------------------------ the company's HQ, behind the pad (brand colours + plain-text name + products)
const winTex = (bg: string, lit: string, dark: string) => canvasTex(128, 256, (g) => { g.fillStyle = bg; g.fillRect(0, 0, 128, 256); const r = seeded(bg.charCodeAt(2) + 11); for (let y = 8; y < 250; y += 24) for (let x = 8; x < 120; x += 28) { g.fillStyle = r() < 0.55 ? lit : dark; g.fillRect(x, y, 18, 14); } });
/** the main building body: its SHAPE (tower / round tower / stepped / sawtooth hall) comes from the company name, so two companies never share a silhouette */
const massing = (g: THREE.Group, shape: number, w: number, h: number, d: number, m: THREE.Material, roof: THREE.Material) => {
  if (shape === 1) { cy(g, w * 0.42, w * 0.45, h, m, 0, h / 2, 0, 28); cy(g, w * 0.46, w * 0.46, 0.8, roof, 0, h + 0.4, 0, 28); }
  else if (shape === 2) { for (let k = 0; k < 3; k++) { const f = 1 - k * 0.26; bx(g, w * f, h / 3, d * f, m, 0, h / 6 + k * h / 3, 0); bx(g, w * f + 0.6, 0.5, d * f + 0.6, roof, 0, (k + 1) * h / 3, 0); } }
  else if (shape === 3) { bx(g, w * 1.15, h * 0.55, d, m, 0, h * 0.275, 0); for (let k = 0; k < 4; k++) { const wd = ms(g, new THREE.ConeGeometry(d * 0.62, w * 0.28, 3), roof, -w * 0.4 + k * w * 0.27, h * 0.55 + 1.6, 0); wd.rotation.set(PI / 2, 0, PI / 2); wd.scale.set(1, 1, 0.7); } }
  else { bx(g, w, h, d, m, 0, h / 2, 0); bx(g, w + 0.6, 0.8, d + 0.6, roof, 0, h + 0.4, 0); }
};
/** real HQ details named by the script's brand block */
const hqDetail = (g: THREE.Group, name: string, th: WTheme, x: number, rnd: () => number) => {
  const c = th.cols, hi = c[2] ?? c[0], z = 13.5;
  switch (name) {
    case "jars": for (let k = 0; k < 3; k++) { cy(g, 1.5, 1.5, 3.2, new THREE.MeshToonMaterial({ color: "#dff4ff", transparent: true, opacity: 0.45 }), x + k * 3.6, 1.6, z, 16); for (let q = 0; q < 14; q++) sp(g, 0.5, T(c[(q + k) % c.length]), x + k * 3.6 + (rnd() - 0.5) * 1.6, 0.6 + rnd() * 2, z + (rnd() - 0.5) * 1.6); } break;
    case "sorter": { bx(g, 4, 5, 3, T("#d7dbe2"), x, 3.5, z); for (let k = 0; k < Math.min(6, c.length); k++) { bx(g, 0.9, 1.4, 1.2, T(c[k]), x - 2.2 + k * 0.9, 0.7, z + 2.2); bx(g, 0.35, 2.4, 0.35, T(c[k]), x - 2.2 + k * 0.9, 2.2, z + 1.6).rotation.x = 0.5; } break; }
    case "conveyor": { bx(g, 14, 0.5, 1.6, T("#3a3f4a"), x, 1, z); for (let k = 0; k < 6; k++) { const p = unit(th.prop, c, k, 1.1); p.position.set(x - 5.5 + k * 2.2, 1.25, z); g.add(p); } break; }
    case "screens": for (let k = 0; k < 2; k++) { const t = textPlane(k ? th.text : (th.walls ?? [th.text])[0], 5.5, 3.1, dim(c[0], 0.3), hi, hi); t.position.set(x + k * 6.3, 3.6, z + 0.2); g.add(t); cy(g, 0.15, 0.15, 3, T("#222"), x + k * 6.3, 1.5, z - 0.1, 6); } break;
    case "racks": for (let k = 0; k < 4; k++) { bx(g, 1.8, 5, 1.8, T("#101216"), x + k * 2.2, 2.5, z); bx(g, 0.25, 4, 0.1, glowMat(c[k % c.length], 1.6), x + k * 2.2, 2.5, z + 0.95); } break;
    case "helipad": { cy(g, 4, 4, 0.3, T("#3a3f4a"), x, 0.2, z, 24); cy(g, 3.2, 3.2, 0.34, glowMat(hi, 0.9), x, 0.22, z, 24); const h = textPlane("H", 3, 3, null, "#ffffff"); h.rotation.x = -PI / 2; h.position.set(x, 0.5, z); g.add(h); break; }
    case "flag": { cy(g, 0.12, 0.12, 9, T("#c9ced6"), x, 4.5, z, 6); bx(g, 4, 2.4, 0.1, T(c[0]), x + 2, 8, z); bx(g, 4, 0.8, 0.12, T(hi), x + 2, 8, z); break; }
    case "antenna": { cy(g, 0.15, 0.4, 14, T("#9aa3b0"), x, 7, z, 6); sp(g, 0.5, glowMat("#ff3b3b", 1.6), x, 14.2, z); break; }
    case "trophy": { const p = unit("trophy", c, 0, 3.2); p.position.set(x, 0.6, z); g.add(p); break; }
    default: { const p = unit(name, c, 0, 2.6); p.position.set(x, 0.1, z); g.add(p); }
  }
};
const hqBuild = (kind: string, th: WTheme, i: number, rnd: () => number): THREE.Group => {
  const g = new THREE.Group(), c = th.cols, main = c[0], alt = c[1] ?? c[0], hi = c[2] ?? c[0];
  const dark = lum(main) < 0.35 ? main : dim(main, 0.35), wall = lum(main) < 0.35 ? dim(main, 1.6) : main;
  const wt = (th.walls ?? [th.text])[i % (th.walls ?? [th.text]).length] || th.text;
  const sign = (w: number, h: number, x: number, y: number, z: number) => {
    const s = textPlane(wt, w, h, dark, lum(hi) > 0.25 ? hi : "#ffffff", hi); s.position.set(x, y, z); g.add(s);
  };
  const screens = (n: number, x0: number, y: number, z: number, w: number) => { for (let k = 0; k < n; k++) { const t = textPlane(k % 2 ? th.text : (th.walls ?? [th.text])[k % (th.walls ?? [th.text]).length], w, w * 0.56, dark, hi, hi); t.position.set(x0 + k * (w + 1.2), y, z); g.add(t); } };
  switch (kind) {
    case "lab": {   // low black hall, glowing screens with the name, server racks, big GPUs on plinths
      massing(g, th.shape ?? 0, 34, 9, 12, T(dark), glowMat(hi, 1.5)); bx(g, 34.2, 0.35, 12.2, glowMat(hi, 1.4), 0, 0.3, 0);
      screens(3, -11, 5.6, 6.15, 8.5); sign(18, 4.4, 0, 12.2, 5.5);
      for (let k = 0; k < 5; k++) { bx(g, 2.4, 6, 2.4, T("#101216"), -17 + k * 2.9, 3, 9.5); bx(g, 0.3, 4.8, 0.1, glowMat(k % 2 ? alt : hi, 1.6), -17 + k * 2.9, 3, 10.75); }
      break; }
    case "factory": {  // sheds, chimneys, a conveyor with the products riding it
      massing(g, th.shape ?? 0, 30, 9, 12, T(wall), T(alt)); for (const x of [-10, 4]) cy(g, 1.6, 2, 15, T(hi), x, 11, -2);
      sign(18, 4.4, 0, 6.3, 6.15);
      bx(g, 32, 0.6, 2.2, T("#3a3f4a"), 0, 1.2, 8); for (let k = 0; k < 9; k++) { const p = unit(th.prop, c, k, 1.4); p.position.set(-14 + k * 3.5, 1.5, 8); g.add(p); }
      break; }
    case "studio": {   // stage box, big screen with the name, spot lights
      bx(g, 30, 12, 12, T(dark), 0, 6, 0); bx(g, 26, 8, 0.4, glowMat(dim(hi, 0.55), 1.2), 0, 6.5, 6.2);
      sign(20, 5, 0, 7, 6.5); for (const x of [-12, -4, 4, 12]) { cy(g, 0.3, 0.3, 4, T("#222"), x, 14, 5); ms(g, new THREE.ConeGeometry(1.1, 2, 10), glowMat(c[(i + x) & 1 ? 1 : 0], 1.8), x, 11.8, 5.5).rotation.x = PI; }
      break; }
    case "store": {    // flat shop front, striped awning in brand colours, sign
      bx(g, 28, 10, 12, T(wall), 0, 5, 0); bx(g, 28, 2.4, 3, T(alt), 0, 8.8, 6.4);
      for (let k = 0; k < 14; k++) bx(g, 2, 1.8, 3.2, T(k % 2 ? hi : main), -13 + k * 2, 7.2, 7.2);
      bx(g, 18, 5, 0.3, glowMat(dim(alt, 0.5), 1), 0, 3.5, 6.1); sign(17, 3.8, 0, 10.6, 6.3);
      break; }
    default: {         // office: glass tower with the name across it, lobby
      const h = 26 + rnd() * 8, tx = winTex(wall, lum(hi) > 0.3 ? hi : "#ffe9a0", dim(wall, 0.6)); tx.wrapS = tx.wrapT = THREE.RepeatWrapping; tx.repeat.set(3, 3);
      massing(g, th.shape ?? 0, 18, h, 12, new THREE.MeshToonMaterial({ map: tx }), T(hi));
      bx(g, 12, 6, 10, T(alt === "#ffffff" ? dim(wall, 0.8) : alt), 14, 3, 1); sign(15, 3.8, 0, h * 0.62, 6.15);
      bx(g, 8, 2, 0.4, T(hi), 14, 6.8, 6.2); }
  }
  // the decor the story's props make (products as decor on plinths, never logos)
  const rr = seeded(th.seed + 5 + i);
  (th.details ?? th.extra ?? []).slice(0, 3).forEach((d, k) => hqDetail(g, d, th, -16 + k * 11 + (th.shape ?? 0) * 1.5, rr));   // 2-3 real HQ details
  if (th.center) { const p = unit(th.center, c, 0, 8); p.scale.multiplyScalar(1); p.position.set(((th.shape ?? 0) % 2 ? -1 : 1) * 13, 0, 10); cy(g, 2.6, 3, 1, T(dim(alt, 0.5)), p.position.x, 0.5, 10); p.position.y = 1; g.add(p); }   // the unique centrepiece
  (th.decor ?? [th.prop]).slice(0, 3).forEach((nm, k) => {
    const p = unit(nm, c, k, 3.4); p.position.set(-14 + k * 28 / 2, 1.2, 12); cy(g, 1.4, 1.6, 1.2, T(dim(alt, 0.6)), p.position.x, 0.6, 12);
    p.position.y = 1.2; g.add(p);
  });
  return g;
};

// ------------------------------------------------------------------ set-pieces (local origin = pad centre, y up); each returns {g, R, ch, hero, tick}
type Piece = { g: THREE.Group; R: number; ch: number; heroAt: (t: number, p: THREE.Group) => { pos: V3; face: number; pose: string }; tick?: (t: number) => void };
const earthMesh = (R: number, seed: number) => {
  const geo = new THREE.IcosahedronGeometry(R, 4), pos = geo.attributes.position, col: number[] = [], r = seeded(seed), ph = [r() * 6, r() * 6, r() * 6];
  const sea = new THREE.Color("#1f6fe0"), land = new THREE.Color("#3fae49"), ice = new THREE.Color("#f4fbff");
  for (let i = 0; i < pos.count; i++) {
    const x = pos.getX(i) / R, y = pos.getY(i) / R, z = pos.getZ(i) / R, n = Math.sin(x * 3.1 + ph[0]) * Math.sin(y * 2.7 + ph[1]) + Math.sin(z * 3.7 + ph[2]) * 0.6;
    const c = Math.abs(y) > 0.9 ? ice : n > 0.25 ? land : sea; col.push(c.r, c.g, c.b);
  }
  geo.setAttribute("color", new THREE.Float32BufferAttribute(col, 3));
  const m = new THREE.Mesh(geo, new THREE.MeshToonMaterial({ vertexColors: true })); return m;
};
const ringOf = (name: string, th: WTheme, Rr: number, N: number, tilt: number, size: number, k0: number) => {
  const g = new THREE.Group(), pr = new THREE.Group(); g.add(pr);
  for (let k = 0; k < N; k++) { const p = unit(name, th.cols, k + k0, 1.2); const a = (k / N) * PI * 2; p.position.set(Math.cos(a) * Rr, 0, Math.sin(a) * Rr); p.rotation.y = -a; p.scale.setScalar(size); pr.add(p); }
  g.rotation.x = tilt; return { g, pr };
};
const makePiece = (key: string, th: WTheme, i: number, label: string, word: string): Piece => {
  const rnd = seeded(th.seed + i * 31 + 7), g = new THREE.Group(), pr = th.prop;
  const upright = (h: number, f: number) => ({ pos: [0, 0, 0] as V3, face: f, pose: "stand" }); void upright;
  if (key === "earth" || key === "ringearth") {
    const R = 7, cyH = R + 3; const e = earthMesh(R, th.seed + i); e.position.y = cyH; g.add(e);
    cy(g, 0.8, 1.6, 3, T(dim(th.cols[0], 0.5)), 0, 1.5, 0);          // a little stand
    const atm = sp(g, R * 1.08, new THREE.MeshBasicMaterial({ color: "#7fd4ff", transparent: true, opacity: 0.18, depthWrite: false }), 0, cyH, 0); void atm;
    if (key === "earth") {   // a yellow measuring tape round the equator, the hero walks the pad circle
      const tape = ms(g, new THREE.TorusGeometry(R * 1.02, 0.18, 8, 64), glowMat("#ffd23f", 1.3), 0, cyH, 0); tape.rotation.x = PI / 2;
      return { g, R, ch: cyH, heroAt: (t) => { const a = t * 0.55; return { pos: [Math.cos(a) * R * 1.6, 0, Math.sin(a) * R * 1.6], face: -a + PI, pose: "walk" }; } };
    }
    const nr = clamp(parseInt(String(label).replace(/\D/g, "")) || 3, 2, 4), rings: THREE.Group[] = [];
    for (let r = 0; r < nr; r++) { const rr = ringOf(pr, th, R * (1.5 + r * 0.22), 46 + r * 8, (r - (nr - 1) / 2) * 0.5 + 0.35, 1.0, r); rr.g.position.y = cyH; g.add(rr.g); rings.push(rr.pr); }
    return { g, R: R * 1.6, ch: cyH, heroAt: (t) => { const a = PI / 2 + Math.sin(t * 0.5) * 0.9, Rr = R * 1.5, tl = 0.35 - 0.25 * (nr - 1) / 2 * 0; void tl; const y = cyH + Math.sin(a) * Rr * Math.sin(0.35 - (nr - 1) * 0.25); return { pos: [Math.cos(a) * Rr, y + 0.5, Math.sin(a) * Rr * Math.cos(0.35 - (nr - 1) * 0.25)], face: -a + PI, pose: "run" }; },
      tick: (t) => rings.forEach((p, k) => { p.rotation.y = t * 0.25 * (k % 2 ? -1 : 1) + k; }) };
  }
  if (key === "pile") {
    const N = 170, R = 8; for (let k = 0; k < N; k++) { const h = Math.pow(rnd(), 0.8), r0 = (1 - h) * R * (0.55 + rnd() * 0.5), a = rnd() * PI * 2, p = unit(pr, th.cols, k, 1.2); p.position.set(Math.cos(a) * r0, h * R * 0.95, Math.sin(a) * r0); p.rotation.set(rnd() * 3, rnd() * 6, rnd() * 3); p.scale.setScalar(1.7); g.add(p); }
    const fl: THREE.Group[] = []; for (let k = 0; k < 4; k++) { const p = unit(pr, th.cols, k, 1.2); p.scale.setScalar(1.7); g.add(p); fl.push(p); }
    const hx = R * 1.5, hz = R * 0.6;
    return { g, R: R * 1.2, ch: R * 0.45, heroAt: (t) => ({ pos: [hx, 0, hz], face: -PI / 2 - 0.4, pose: "throw" }),
      tick: (t) => fl.forEach((p, k) => { const u = (t * 0.9 + k / 4) % 1; p.position.set(lerp(hx, 0, u), 3.2 + Math.sin(u * PI) * 7 + (1 - u) * 0, lerp(hz, 0, u)); p.rotation.set(u * 9, u * 7, 0); }) };
  }
  if (key === "line") {
    for (let k = 0; k < 44; k++) { const p = unit(pr, th.cols, k, 1.2); p.scale.setScalar(2.2); p.position.set(-60 + k * 2.8, 0.2, 0); p.rotation.y = 0.3 * Math.sin(k); g.add(p); }
    return { g, R: 12, ch: 3, heroAt: (t) => { const u = (t * 0.22) % 2, x = u < 1 ? lerp(-11, 11, sm(u)) : lerp(11, -11, sm(u - 1)); return { pos: [x, 0, 4.5], face: u < 1 ? PI / 2 : -PI / 2, pose: "walk" }; } };
  }
  if (key === "stack") {
    const H = 34; for (let k = 0; k < 28; k++) { const p = unit(pr, th.cols, k, 1.2); p.scale.setScalar(2.4); p.position.set(Math.sin(k * 2) * 0.3, 0.6 + k * 1.25, 0); p.rotation.y = k * 0.5; g.add(p); }
    return { g, R: 11, ch: 12, heroAt: (t) => ({ pos: [6, 0, 5], face: -0.9, pose: ((t * 1.4) | 0) % 2 ? "cheer" : "point" }) };
  }
  if (key === "question") {
    const mat = glowMat(th.cols[1] ?? th.cols[0], 1.3), a = ms(g, new THREE.TorusGeometry(3.2, 0.9, 12, 28, PI * 1.4), mat, 0, 11.5, 0); a.rotation.z = PI * 0.15;
    cy(g, 0.9, 0.9, 3, mat, 0.2, 6.2, 0, 14); sp(g, 1.1, mat, 0.2, 2.2, 0);
    return { g, R: 9, ch: 8, heroAt: (t) => ({ pos: [5.5, 0, 4.5], face: -0.7, pose: ((t * 0.9) | 0) % 2 ? "think" : "shrug" }) };
  }
  if (key.startsWith("thing:")) {
    const nm = key.slice(6), th2 = makeThing(nm), s = 14 / th2.size; th2.root.scale.setScalar(s); g.add(th2.root);
    return { g, R: 11, ch: 6, heroAt: (t) => { const u = (t * 0.3) % 2, x = u < 1 ? lerp(-9, 9, sm(u)) : lerp(9, -9, sm(u - 1)); return { pos: [x, 0, 9], face: u < 1 ? PI / 2 : -PI / 2, pose: "walk" }; }, tick: (t) => th2.tick?.(t) };
  }
  // generic: a big sign board with the word
  const post = (x: number) => cy(g, 0.35, 0.35, 9, T("#3a3f4a"), x, 4.5, 0); post(-6); post(6);
  const s = textPlane((word || th.text).toUpperCase().slice(0, 18), 16, 6, th.cols[0], th.cols[2] ?? "#fff", th.cols[1] ?? "#fff"); s.position.set(0, 9, 0.3); g.add(s);
  return { g, R: 11, ch: 7, heroAt: (t) => { const u = (t * 0.3) % 2, x = u < 1 ? lerp(-8, 8, sm(u)) : lerp(8, -8, sm(u - 1)); return { pos: [x, 0, 5], face: u < 1 ? PI / 2 : -PI / 2, pose: "walk" }; } };
};

// ------------------------------------------------------------------ scenery per theme
const scatter = (th: WTheme, rnd: () => number): THREE.Group => {
  const g = new THREE.Group(), c = th.cols;
  for (let k = 0; k < 9; k++) {
    const a = (k / 9) * PI * 2 + rnd() * 0.4, r = PAD_R * (0.72 + rnd() * 0.2), kind = th.deco[k % th.deco.length], x = Math.cos(a) * r, z = Math.sin(a) * r, col = c[k % c.length];
    if ((z < -4 && Math.abs(x) < 15) || z > 5) continue;                  // the HQ stands there
    if (kind === "lollipops") { cy(g, 0.15, 0.15, 5, T("#fff4e0"), x, 2.5, z, 6); cy(g, 1.5, 1.5, 0.4, T(col), x, 5.3, z, 18).rotation.x = PI / 2; }
    else if (kind === "cones") ms(g, new THREE.ConeGeometry(1.4, 4.5, 8), T(col), x, 2.2, z);
    else if (kind === "neon") { const h = 5 + rnd() * 8; bx(g, 0.9, h, 0.9, T(dim(col, 0.4)), x, h / 2, z); bx(g, 0.35, h, 0.35, glowMat(col, 1.5), x, h / 2, z + 0.5); }
    else if (kind === "crystals") ms(g, new THREE.OctahedronGeometry(1.4 + rnd()), glowMat(col, 1.2), x, 2.4, z).scale.y = 2;
    else if (kind === "buildings") bx(g, 3, 4 + rnd() * 6, 3, T(dim(col, 0.9)), x, 3, z);
    else if (kind === "trees") { cy(g, 0.3, 0.4, 2, T("#7a4a2a"), x, 1, z, 6); sp(g, 1.7, T("#2fae4f"), x, 3.4, z); }
  }
  return g;
};

// ------------------------------------------------------------------ the world
type Core = { root: THREE.Group; lights: THREE.Light[]; bg: string; fog: THREE.Fog; camAt: (f: number) => CamOut; tickAt: (f: number, cam: THREE.Vector3) => void };
const CORES = new Map<number, Core>();
const centre = (i: number): V3 => [(i % 2 ? 1 : -1) * (i % 3 === 0 ? 8 : 15), Math.sin(i * 1.3) * 5, -i * SPACING];

const makeCore = (w: WorldFull): Core => {
  const th = w.theme, root = new THREE.Group(), rnd = seeded(th.seed), L = w.lines;
  const hor = th.sky[1], top = th.sky[0];
  // sky dome (vertex gradient) + stars + clouds
  const sky = new THREE.SphereGeometry(900, 24, 16), cs: number[] = [], A = new THREE.Color(top), B = new THREE.Color(hor), p0 = sky.attributes.position;
  for (let k = 0; k < p0.count; k++) { const y = p0.getY(k) / 900, c = B.clone().lerp(A, clamp(Math.pow(Math.max(0, y), 0.7) * 1.15)); cs.push(c.r, c.g, c.b); }
  sky.setAttribute("color", new THREE.Float32BufferAttribute(cs, 3));
  const dome = new THREE.Mesh(sky, new THREE.MeshBasicMaterial({ vertexColors: true, side: THREE.BackSide, fog: false, depthWrite: false })); dome.renderOrder = -10; root.add(dome);
  if (th.stars || th.tod !== "day") { const n = 420, pa = new Float32Array(n * 3); for (let k = 0; k < n; k++) { const a = rnd() * PI * 2, y = 0.15 + rnd() * 0.85, r = 850; pa[k * 3] = Math.cos(a) * Math.sqrt(1 - y * y) * r; pa[k * 3 + 1] = y * r; pa[k * 3 + 2] = Math.sin(a) * Math.sqrt(1 - y * y) * r; }
    const gg = new THREE.BufferGeometry(); gg.setAttribute("position", new THREE.BufferAttribute(pa, 3)); const st = new THREE.Points(gg, new THREE.PointsMaterial({ color: "#ffffff", size: 4, sizeAttenuation: false, fog: false })); root.add(st); }
  const night = th.tod === "night";
  const stations: { c: V3; grp: THREE.Group; piece: Piece; hero: Char; label?: THREE.Mesh; t0: number }[] = [];
  L.forEach((ln, i) => {
    const c = centre(i), grp = new THREE.Group(); grp.position.set(...c); root.add(grp);
    const padTop = new THREE.Color(th.pad);
    cy(grp, PAD_R, PAD_R * 0.96, 1, new THREE.MeshToonMaterial({ color: padTop }), 0, -0.5, 0, 40);
    const rim = ms(grp, new THREE.TorusGeometry(PAD_R, 0.35, 8, 60), glowMat(th.rim, night ? 1.8 : 1.1), 0, 0, 0); rim.rotation.x = PI / 2;
    ms(grp, new THREE.ConeGeometry(PAD_R * 0.96, 11, 24), T(dim(th.pad, 0.45)), 0, -6.5, 0).rotation.x = PI;
    const r2 = seeded(th.seed + i * 13);
    const kinds = th.hq === "lab" ? ["lab", "office"] : th.hq === "factory" ? ["factory", "store"] : th.hq === "studio" ? ["studio", "office"] : th.hq === "store" ? ["store", "factory"] : ["office", "lab"];
    const hq = hqBuild(kinds[i % 2 === 0 || i % 3 === 0 ? 0 : 1], th, i, r2); hq.position.set(i % 2 ? 3 : -3, 0, -14.5); hq.scale.setScalar(0.92); grp.add(hq);
    grp.add(scatter(th, r2));
    const piece = makePiece(ln.pic, th, i, ln.label, ln.word); grp.add(piece.g);
    const hero = makeChar(w.look); hero.root.scale.setScalar(HERO_K); grp.add(hero.root);
    let label: THREE.Mesh | undefined;
    if (ln.label) { label = textPlane(ln.label, 15, 5, null, th.cols.find((c) => lum(c) > 0.55) ?? "#ffd23f"); label.position.set(0, piece.ch + piece.R * 0.62, piece.R * 0.6); grp.add(label); }
    stations.push({ c, grp, piece, hero, label, t0: ln.a - 20 });
  });
  // landmarks the lines name, far off the route
  th.land.slice(0, 3).forEach((nm, k) => { try { const t = makeThing(nm), s = (30 + rnd() * 12) / t.size; t.root.scale.setScalar(s); t.root.position.set((k % 2 ? 1 : -1) * (95 + rnd() * 30), -4, -SPACING * (k * 1.6 + 1.2)); root.add(t.root); } catch { /* unknown name: skip */ } });
  for (let k = 0; k < 16; k++) { const c = sp(root, 4 + rnd() * 4, new THREE.MeshBasicMaterial({ color: night ? dim(hor, 0.9) : "#ffffff", transparent: true, opacity: night ? 0.25 : 0.85, fog: false }), (rnd() - 0.5) * 340, 20 + rnd() * 40, -rnd() * SPACING * (L.length + 1) - 30); c.scale.set(2.2, 0.7, 1.2); }
  const lights: THREE.Light[] = [new THREE.HemisphereLight(night ? "#8f9ee0" : "#ffffff", night ? "#1a1840" : "#c9d6ea", night ? 1.5 : 1.6), (() => { const d = new THREE.DirectionalLight(th.sun, night ? 1.4 : 2.4); d.position.set(30, 60, 40); return d; })()];

  // ---- camera: a pure function of the absolute frame
  const R_of = (i: number) => Math.max(8, stations[i].piece.R), K = (i: number): V3 => { const c = stations[i].c; return [c[0], c[1] + stations[i].piece.ch * 0.55, c[2]]; };
  const pose = (i: number, t: number): { from: V3; look: V3 } => {
    const mv = L[i].move, R = R_of(i), k = K(i), e = sm(t);
    const at = (dx: number, dy: number, dz: number): V3 => [k[0] + dx, k[1] + dy, k[2] + dz];
    switch (mv) {
      case "orbit": { const a = lerp(-0.9, 0.8, t) + (i % 2 ? PI * 0.06 : 0), d = R * 3.4; return { from: at(Math.sin(a) * d, R * 0.3, Math.cos(a) * d), look: at(0, 0, 0) }; }
      case "pullout": { const d = lerp(2.2, 5.2, e) * R, h = lerp(0.1, 1.0, e) * R; return { from: at(Math.sin(0.4) * d, h, Math.cos(0.4) * d), look: at(0, -R * 0.05, 0) }; }
      case "fly": return { from: at(lerp(-2.6, 2.6, t) * R, lerp(0.15, 0.55, e) * R, 2.9 * R), look: at(lerp(-0.7, 0.7, t) * R * 0.5, 0, 0) };
      default: { const d = lerp(5.0, 2.9, e) * R; return { from: at(lerp(-0.7, 0.15, e) * R, lerp(0.5, 0.15, e) * R, d), look: at(0, -R * 0.05, 0) }; }   // push
    }
  };
  const trackAt = (f: number): { from: V3; look: V3 } => {
    let i = 0; while (i + 1 < L.length && f >= L[i + 1].a) i++;
    const ln = L[i], t = clamp((f - ln.a) / Math.max(1, ln.n));
    const T0 = Math.min(26, ln.n * 0.45), tt = (f - (ln.a + ln.n - T0)) / T0;
    if (i + 1 < L.length && tt > 0) { const A = pose(i, 1), B = pose(i + 1, 0), e = sm(tt); return { from: A.from.map((v, q) => lerp(v, B.from[q], e)) as V3, look: A.look.map((v, q) => lerp(v, B.look[q], e)) as V3 }; }
    return pose(i, t);
  };
  const camAt = (f: number): CamOut => { const p = trackAt(f); return { from: p.from, look: p.look, blur: 2 }; };
  const pos = new THREE.Vector3();
  const tickAt = (f: number, cam: THREE.Vector3) => {
    const t = f / 30; dome.position.copy(cam);
    stations.forEach((s, i) => {
      const k = pop((f - s.t0) / 14); s.grp.scale.setScalar(Math.max(0.001, k)); s.grp.visible = f >= s.t0 - 1;
      s.piece.tick?.(t + i * 1.7);
      const h = s.piece.heroAt(t + i * 0.9, s.grp); s.hero.root.position.set(...h.pos); s.hero.root.rotation.y = h.face;
      s.hero.set(t * 1, h.pose as never, ((t * 0.7) | 0) % 2 ? "grin" : "smile");
      if (s.label) { pos.copy(cam); s.grp.worldToLocal(pos); s.label.lookAt(pos.x, s.label.position.y, pos.z); const lp = pop((f - (L[i].a + 4)) / 10); s.label.scale.setScalar(Math.max(0.001, lp)); }
    });
  };
  return { root, lights, bg: hor, fog: new THREE.Fog(hor, 160, 520), camAt, tickAt };
};

export const buildWorld = (w: WorldFull, a: number, n: number): Pov3 => {
  let core = CORES.get(w.theme.seed); if (!core) { core = makeCore(w); CORES.set(w.theme.seed, core); }
  const c = core, fr = (u: number) => a + u * Math.max(1, n - 1);
  return { root: c.root, lights: c.lights, bg: c.bg, fog: c.fog, cam: (u) => c.camAt(fr(u)), tick: (u, cam) => c.tickAt(fr(u), cam) };
};
