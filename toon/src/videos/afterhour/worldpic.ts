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
export type WLine = { tilt?: boolean; /** camera-side distance of the hero from the pad centre (python PIECE_HO) */ ho?: number; a: number; n: number; move: string; pic: string; label: string; word: string; R: number; ch: number; verb: string; variant: number; /** label height in the frame (quality-gate autofix moves it off a sign) */ ly?: number };
export type WTheme = { /** sky body: the Moon, a sun or stars only */ body?: string; /** lighting lift added by the face-brightness gate autofix */ lift?: number; sky: string[]; pad: string; rim: string; cols: string[]; tod: string; stars: boolean; deco: string[]; prop: string; decor?: string[]; text: string; walls?: string[]; hq: string; shape?: number; center?: string; details?: string[]; extra?: string[]; land: string[]; sun: string; seed: number };
export type WorldFull = { theme: WTheme; lines: WLine[]; look: Look; track: number[][]; step: number };

const PI = Math.PI;
const clamp = (x: number, a = 0, b = 1) => Math.max(a, Math.min(b, x));
const sm = (x: number) => { x = clamp(x); return x * x * (3 - 2 * x); };
const lerp = (a: number, b: number, k: number) => a + (b - a) * k;
const pop = (x: number) => (x <= 0 ? 0.001 : x >= 1 ? 1 : 1 + 2.2 * (x - 1) ** 3 + 1.2 * (x - 1) ** 2);
const T = toonMat;
const HERO_K = 2.9;                  // the hero is small next to the piece but readable
const SPACING = 44, PAD_R = 13;
const MOON_BEARING = 0.68, SKY_R = 690;   // the sky Moon / sun sit at this camera heading (radians from -z toward -x; tilt lines push with yaw 0.8 -> 0.56) and 25 degrees up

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

/** BADGE (Sam Dec 3: no real or look-alike logos): the brand's colours + a GENERIC symbol (star / bolt / hexagon / diamond / ring / triangle, picked from the name) + the name as plain text */
const SYMS = ["star", "bolt", "hex", "diamond", "ring", "triangle"];
const badgePlane = (text: string, w: number, h: number, bg: string, fg: string, edge: string, seed: number): THREE.Mesh => {
  const W = 512, H = Math.round(512 * h / w), sym = SYMS[seed % SYMS.length];
  const tex = canvasTex(W, H, (g) => {
    g.fillStyle = bg; g.fillRect(0, 0, W, H); g.strokeStyle = edge; g.lineWidth = 12; g.strokeRect(8, 8, W - 16, H - 16);
    const cx = H * 0.5, cyy = H / 2, r = H * 0.3; g.fillStyle = edge; g.beginPath();
    if (sym === "star") for (let k = 0; k < 10; k++) { const a = -PI / 2 + k * PI / 5, rr = k % 2 ? r * 0.45 : r; g.lineTo(cx + Math.cos(a) * rr, cyy + Math.sin(a) * rr); }
    else if (sym === "bolt") { g.moveTo(cx + r * 0.2, cyy - r); g.lineTo(cx - r * 0.5, cyy + r * 0.1); g.lineTo(cx, cyy + r * 0.1); g.lineTo(cx - r * 0.2, cyy + r); g.lineTo(cx + r * 0.55, cyy - r * 0.2); g.lineTo(cx + r * 0.05, cyy - r * 0.2); }
    else if (sym === "hex") for (let k = 0; k < 6; k++) { const a = k * PI / 3; g.lineTo(cx + Math.cos(a) * r, cyy + Math.sin(a) * r); }
    else if (sym === "diamond") { g.moveTo(cx, cyy - r); g.lineTo(cx + r * 0.75, cyy); g.lineTo(cx, cyy + r); g.lineTo(cx - r * 0.75, cyy); }
    else if (sym === "ring") { g.arc(cx, cyy, r, 0, PI * 2); g.arc(cx, cyy, r * 0.55, 0, PI * 2, true); }
    else { g.moveTo(cx, cyy - r); g.lineTo(cx + r, cyy + r * 0.8); g.lineTo(cx - r, cyy + r * 0.8); }
    g.closePath(); g.fill("evenodd");
    g.fillStyle = fg; g.textAlign = "center"; g.textBaseline = "middle";
    let fs = H * 0.5; g.font = `900 ${fs}px Arial Black, Arial, sans-serif`;
    const maxW = W - H * 1.15; while (g.measureText(text).width > maxW && fs > 10) { fs *= 0.92; g.font = `900 ${fs}px Arial Black, Arial, sans-serif`; }
    g.fillText(text, H + (W - H) / 2 - H * 0.08, H / 2 + fs * 0.04);
  });
  const m = new THREE.Mesh(new THREE.PlaneGeometry(w, h), new THREE.MeshBasicMaterial({ map: tex, toneMapped: false })); m.renderOrder = 1; m.userData.sign = true; return m;
};

// ------------------------------------------------------------------ the story's props (generic shapes, theme colours)
type PropFn = (cols: string[], k: number) => THREE.Group;
const PROPS: Record<string, PropFn> = {
  can: (c) => { const g = new THREE.Group(), body = c[0] === "#ffffff" ? (c[1] ?? "#c9ced6") : c[0], band = c.find((x) => x !== body && lum(x) > 0.5) ?? "#ffffff";   // round 3: reads as a CAN: body + label band, shoulder, silver lid with a rim ring, bottom rim
    cy(g, 0.36, 0.36, 1.1, T(body), 0, 0.58, 0, 16); cy(g, 0.365, 0.365, 0.26, T(band), 0, 0.58, 0, 16); cy(g, 0.3, 0.36, 0.1, T("#d7dbe2"), 0, 1.18, 0, 16); cy(g, 0.3, 0.3, 0.03, T("#eef1f5"), 0, 1.24, 0, 16);
    ms(g, new THREE.TorusGeometry(0.3, 0.04, 6, 16), T("#aeb4bd"), 0, 1.245, 0).rotation.x = PI / 2; cy(g, 0.33, 0.36, 0.06, T("#aeb4bd"), 0, 0.03, 0, 16); return g; },
  donut: (c, k) => { const g = new THREE.Group(); const a = ms(g, new THREE.TorusGeometry(0.5, 0.22, 10, 18), T("#d9a066"), 0, 0.3, 0); a.rotation.x = PI / 2; const b = ms(g, new THREE.TorusGeometry(0.5, 0.2, 10, 18), T(c[k % c.length]), 0, 0.4, 0); b.rotation.x = PI / 2; return g; },
  brick: (c, k) => { const g = new THREE.Group(); const col = T(c[k % c.length]); bx(g, 1.1, 0.6, 0.7, col, 0, 0.3, 0); cy(g, 0.14, 0.14, 0.14, col, -0.28, 0.67, 0, 8); cy(g, 0.14, 0.14, 0.14, col, 0.28, 0.67, 0, 8); return g; },
  candy: (c, k) => { const g = new THREE.Group(); const m = sp(g, 0.42, T(c[k % c.length]), 0, 0.3, 0); m.scale.y = 0.62; return g; },
  cookie: () => { const g = new THREE.Group(); cy(g, 0.55, 0.55, 0.14, T("#2a1a14"), 0, 0.1, 0, 20); cy(g, 0.5, 0.5, 0.1, T("#fff4e0"), 0, 0.24, 0, 20); cy(g, 0.55, 0.55, 0.14, T("#2a1a14"), 0, 0.38, 0, 20); return g; },
  coin: (c, k) => { const g = new THREE.Group(); cy(g, 0.5, 0.5, 0.12, T(c[k % c.length]), 0, 0.5, 0, 22).rotation.x = PI / 2; return g; },
  card: (c, k) => { const g = new THREE.Group(); bx(g, 0.9, 1.25, 0.06, T(c[k % c.length]), 0, 0.65, 0); bx(g, 0.9, 0.18, 0.07, T(c[(k + 1) % c.length]), 0, 0.9, 0); return g; },
  box: (c, k) => { const g = new THREE.Group(); bx(g, 1, 0.8, 0.9, T("#c9a36b"), 0, 0.4, 0); bx(g, 1.02, 0.12, 0.25, T(c[k % c.length]), 0, 0.82, 0); return g; },
  handheld: (c, k) => { const g = new THREE.Group(), a = c[k % c.length], b = c[(k + 1) % c.length], br = (x: string) => (lum(x) < 0.18 ? "#e8e8f0" : x); bx(g, 1.15, 0.7, 0.12, T("#1d2026"), 0, 0.5, 0); bx(g, 1.0, 0.56, 0.02, glowMat("#9fdcff", 0.8), 0, 0.5, 0.07); bx(g, 0.26, 0.7, 0.12, T(br(a)), -0.7, 0.5, 0); bx(g, 0.26, 0.7, 0.12, T(br(b)), 0.7, 0.5, 0); return g; },
  gpu: (c) => { const g = new THREE.Group(); bx(g, 1.5, 0.12, 0.7, T("#14161a"), 0, 0.35, 0); bx(g, 1.3, 0.3, 0.6, T("#23262c"), 0, 0.55, 0); for (const x of [-0.35, 0.35]) cy(g, 0.22, 0.22, 0.08, glowMat(c[0], 1.6), x, 0.72, 0, 16); return g; },
};
const unit = (name: string, cols: string[], k: number, h = 1.2): THREE.Group => {
  if (PROPS[name]) return PROPS[name](cols, k);
  if (isCodeThing(name)) { const th = makeThing(name), g = new THREE.Group(), s = h / th.size; th.root.scale.setScalar(s); g.add(th.root); return g; }
  throw new Error("WORLD: missing library part '" + name + "' (no generic box: add a procedural part, see content/ROUTINE.md)");   // round 3: never a stand-in prop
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
    case "screens": for (let k = 0; k < 2; k++) { const t = badgePlane(k ? th.text : (th.walls ?? [th.text])[0], 5.5, 3.1, dim(c[0], 0.3), hi, hi, th.seed >> 2); t.position.set(x + k * 6.3, 3.6, z + 0.2); g.add(t); cy(g, 0.15, 0.15, 3, T("#222"), x + k * 6.3, 1.5, z - 0.1, 6); } break;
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
    const s = badgePlane(wt, w, h, dark, lum(hi) > 0.25 ? hi : "#ffffff", hi, th.seed >> 2); s.position.set(x, y, z); g.add(s);
  };
  const screens = (n: number, x0: number, y: number, z: number, w: number) => { for (let k = 0; k < n; k++) { const t = badgePlane(k % 2 ? th.text : (th.walls ?? [th.text])[k % (th.walls ?? [th.text]).length], w, w * 0.56, dark, hi, hi, th.seed >> 2); t.position.set(x0 + k * (w + 1.2), y, z); g.add(t); } };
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
  if (th.center) { const p = unit(th.center, c, 0, 8); p.scale.multiplyScalar(PROPS[th.center] ? 6 : 1); p.position.set(((th.shape ?? 0) % 2 ? -1 : 1) * 13, 0, 10); cy(g, 2.6, 3, 1, T(dim(alt, 0.5)), p.position.x, 0.5, 10); p.position.y = 1; g.add(p); }   // the unique centrepiece
  (th.decor ?? [th.prop]).slice(0, 3).forEach((nm, k) => {
    const p = unit(nm, c, k, 3.4); p.position.set(-14 + k * 28 / 2, 1.2, 12); cy(g, 1.4, 1.6, 1.2, T(dim(alt, 0.6)), p.position.x, 0.6, 12);
    p.position.y = 1.2; g.add(p);
  });
  return g;
};

// ------------------------------------------------------------------ set-pieces (local origin = pad centre, y up). Sizes match pipeline/world_format.py PIECES (camera radius R, focus height ch).
// Each piece gives the hero's VERB on it (heroAt) and what comes INTO the place (tick: a truck rolls in, cans pour onto the pile, a belt runs, things drop in).
type Hero = { pos: V3; face: number; pose: string; expr?: string };
/** round 3: the hero stands CAMERA-SIDE of the piece: `phi` = the camera's azimuth round the pad, `ho` = how far from the pad centre (python PIECE_HO), so he is always in the frame, 13+ m from the lens (never a huge head) */
type Piece = { g: THREE.Group; heroAt: (t: number, tl: number, phi: number, ho: number) => Hero; tick?: (t: number, tl: number, hp: V3, phi: number) => void };
const at = (a: number, r: number, y = 0): V3 => [Math.sin(a) * r, y, Math.cos(a) * r];
const tri = (u: number) => { const q = u % 2; return q < 1 ? q : 2 - q; };
const earthMesh = (R: number, seed: number) => {
  const geo = new THREE.IcosahedronGeometry(R, 4), pos = geo.attributes.position, col: number[] = [], r = seeded(seed), ph = [r() * 6, r() * 6, r() * 6];
  const sea = new THREE.Color("#1f6fe0"), land = new THREE.Color("#3fae49"), ice = new THREE.Color("#f4fbff");
  for (let i = 0; i < pos.count; i++) {
    const x = pos.getX(i) / R, y = pos.getY(i) / R, z = pos.getZ(i) / R, n = Math.sin(x * 3.1 + ph[0]) * Math.sin(y * 2.7 + ph[1]) + Math.sin(z * 3.7 + ph[2]) * 0.6;
    const c = Math.abs(y) > 0.9 ? ice : n > 0.25 ? land : sea; col.push(c.r, c.g, c.b);
  }
  geo.setAttribute("color", new THREE.Float32BufferAttribute(col, 3));
  return new THREE.Mesh(geo, new THREE.MeshToonMaterial({ vertexColors: true }));
};
const VEHICLES = new Set(["truck", "car", "bus", "plane", "yacht", "sportscar", "rocket"]);
const ringOf = (name: string, th: WTheme, Rr: number, N: number, size: number, k0: number) => {
  const g = new THREE.Group(), pr = new THREE.Group(); g.add(pr);
  for (let k = 0; k < N; k++) { const p = unit(name, th.cols, k + k0, 1.2), a = (k / N) * PI * 2; p.position.set(Math.cos(a) * Rr, 0, Math.sin(a) * Rr); p.rotation.y = -a; p.scale.setScalar(size); pr.add(p); }
  return { g, pr };
};
/** a truck that rolls in from the side to `x1` over its first 2 s and then stays; returns its group */
const truckIn = (g: THREE.Group, x1: number, z: number) => { const t = makeThing("truck"), k = 7 / t.size, o = new THREE.Group(); t.root.scale.setScalar(k); o.add(t.root); o.position.set(x1 - 40, 0, z); o.rotation.y = PI / 2;   // round 3: parked on the HQ side (-x): the camera swings out on +x, so it never passes through the truck
  g.add(o); return { o, x1, th: t }; };
// ---- the PARTS registry (round 3): every named thing has a part AND a matching act. No part = the plan fails (pipeline/world_format.py PART_ACTS mirrors this table; a test keeps both equal).
// Library things (things3d.ts) come with a generic act per family; procedural parts are built here, each tested with stills + the render probe.
const PART_ACTS: Record<string, string> = {"rocket":"ride","plane":"ride","yacht":"ride","car":"ride","truck":"ride","bus":"ride","satellite":"tour","factory":"tour","stadium":"tour","house":"tour","eiffeltower":"tour","rollercoaster":"tour","fountain":"tour","horse":"tour","tv":"use","robot":"use","chart":"use","console":"use","controller":"use","phone":"use","laptop":"use","clock":"use","chip":"use","gpu":"use","pizza":"eat","burger":"eat","trophy":"show","crown":"show","goldbar":"show","handheld":"play","moon":"hop","mountain":"tour"};
const ACT_POSE: Record<string, string> = { ride: "cheer", tour: "point", use: "type", eat: "eat", show: "cheer", play: "type", hop: "jump" };
const actHero = (act: string, t: number, phi: number, ho: number): Hero => { const u = tri(t * 0.3), a = phi + (u - 0.5) * 0.7; return { pos: at(a, ho), face: a + (u < 0.5 ? 0.45 : -0.45), pose: ACT_POSE[act] }; };
type Proc = (th: WTheme, i: number, ln: WLine) => Piece;
/** a handheld console: a tablet on a stand with two coloured side controllers that slide on at the start of the line; the hero plays it */
const handheld: Proc = (th) => {
  const g = new THREE.Group(), c1 = th.cols[0], c2 = th.cols[1] ?? th.cols[0], bright = (c: string) => (lum(c) < 0.18 ? "#e8e8f0" : c);
  const body = new THREE.Group(); body.rotation.x = -0.1; g.add(body);
  bx(body, 6.4, 3.8, 0.5, T("#1d2026"), 0, 4.4, 0);
  const sc = canvasTex(256, 144, (q) => { const gr = q.createLinearGradient(0, 0, 0, 144); gr.addColorStop(0, "#7fd4ff"); gr.addColorStop(1, "#e8f6ff"); q.fillStyle = gr; q.fillRect(0, 0, 256, 144); q.fillStyle = "#3fae49"; q.fillRect(0, 104, 256, 40); q.fillStyle = bright(c1); q.fillRect(40, 70, 22, 34); q.fillStyle = bright(c2); q.fillRect(170, 80, 30, 24); q.fillStyle = "#ffffff"; for (let k = 0; k < 3; k++) q.fillRect(30 + k * 70, 22 + k * 8, 46, 12); });
  ms(body, new THREE.PlaneGeometry(5.9, 3.3), new THREE.MeshBasicMaterial({ map: sc, toneMapped: false }), 0, 4.4, 0.27);
  bx(g, 5, 0.35, 2.6, T("#2b2f37"), 0, 0.18, -0.9); bx(g, 0.5, 3.4, 0.3, T("#2b2f37"), 0, 1.9, -0.7).rotation.x = 0.28;
  const con = (c: string, sg: number) => { const o = new THREE.Group(); bx(o, 1.45, 3.8, 0.5, T(bright(c)), 0, 0, 0); cy(o, 0.38, 0.38, 0.22, T("#15171b"), 0, sg < 0 ? 0.8 : -0.9, 0.34, 14).rotation.x = PI / 2; for (let k = 0; k < 4; k++) { const a = k * PI / 2; cy(o, 0.17, 0.17, 0.14, T("#f4f4f4"), Math.cos(a) * 0.38, (sg < 0 ? -0.8 : 0.8) + Math.sin(a) * 0.38, 0.32, 10).rotation.x = PI / 2; } o.position.y = 4.4; body.add(o); return o; };
  const L = con(c1, -1), R = con(c2, 1);
  return { g, heroAt: (t, tl, phi, ho) => { const a = phi + (tri(t * 0.3) - 0.5) * 0.5; return { pos: at(a, ho), face: a + 0.35, pose: "type" }; },
    tick: (t, tl, hp, phi) => { g.rotation.y = phi * 0.7; const u = sm((tl - 0.2) / 1.2); L.position.x = -(3.95 + 15 * (1 - u)); R.position.x = 3.95 + 15 * (1 - u); L.position.y = 4.4 + (1 - u) * 3 * Math.sin(t * 5); R.position.y = 4.4 + (1 - u) * 3 * Math.cos(t * 5); L.rotation.z = (1 - u) * 0.6; R.rotation.z = -(1 - u) * 0.6; } };
};
/** the Moon: a grey cratered ball; the hero bounds across the foreground in low gravity while the delivery (the story's prop) drifts down onto it */
const moonPart: Proc = (th) => {
  const g = new THREE.Group(), pr = th.prop, fl: THREE.Group[] = []; for (let k = 0; k < 7; k++) { const p = unit(pr, th.cols, 0, 1.2); p.scale.setScalar(1.6); g.add(p); fl.push(p); }
  const bx0 = -Math.sin(MOON_BEARING), bz0 = -Math.cos(MOON_BEARING);   // the delivery streams up toward the Moon in the SKY (worldpic: skyBody), the camera tilts up to it
  return { g, heroAt: (t, tl, phi, ho) => { const a = phi + Math.sin(t * 0.5) * 0.35; return { pos: at(a, ho, Math.abs(Math.sin(t * 2.4)) * 3.2), face: a + 0.4, pose: "jump" }; },
    tick: (t, tl) => fl.forEach((p, k) => { const u = (tl * 0.35 + k / 7) % 1, d = u * 140; p.position.set(bx0 * d * 0.55, 3 + u * 95 + Math.sin(u * 6 + k) * 2, bz0 * d * 0.55); p.rotation.set(u * 9, u * 7, 0); p.scale.setScalar(1.6 * (1 - u * 0.5)); p.visible = tl > 0.2; }) };
};
/** a snow-capped mountain (28 m) with the story's own prop stacked beside it, taller than the peak (the distance a line measures: "higher than Mount Everest") */
const mountainPart: Proc = (th) => {
  const g = new THREE.Group(), pr = th.prop, NSM = 15, STM = 2.75;
  cy(g, 0.2, 11, 26, T("#8a7b70"), -7, 13, -9, 7); cy(g, 0.1, 4.4, 8.6, T("#fbfbff"), -7, 21.7, -9, 7); cy(g, 0.2, 7, 14, T("#7a6c62"), -19, 7, -12, 6);
  for (let k = 0; k < NSM; k++) { const p = unit(pr, th.cols, 0, 1.2); p.scale.setScalar(2.0); p.position.set(7 + Math.sin(k * 1.7) * 0.2, 0.3 + k * STM, -12); p.rotation.set(0, k * 0.5, Math.sin(k * 1.3) * 0.05); g.add(p); }
  return { g, heroAt: (t, tl, phi, ho) => actHero("tour", t, phi, ho), tick: () => {} };
};
const PROC: Record<string, Proc> = { handheld, moon: moonPart, mountain: mountainPart };

const makePiece = (key: string, th: WTheme, i: number, ln: WLine): Piece => {
  const rnd = seeded(th.seed + i * 31 + 7), g = new THREE.Group(), pr = th.prop, base = key.split(":")[0];
  if (base === "earth" || base === "ringearth") {
    const Re = 5, cyH = ln.ch, e = earthMesh(Re, th.seed + i * 5); e.position.y = cyH; g.add(e);
    cy(g, 0.8, 1.6, cyH - Re + 0.3, T(dim(th.cols[0], 0.5)), 0, (cyH - Re) / 2, 0);
    sp(g, Re * 1.08, new THREE.MeshBasicMaterial({ color: "#7fd4ff", transparent: true, opacity: 0.16, depthWrite: false }), 0, cyH, 0);
    if (base === "earth") {   // the hero unrolls a yellow measuring tape round the planet: a tape runs from his hand to the equator, a ring grows behind him
      const tapeMat = glowMat("#ffd23f", 1.3), ring = ms(g, new THREE.TorusGeometry(Re * 1.03, 0.16, 8, 72, PI * 2), tapeMat, 0, cyH, 0); ring.rotation.x = PI / 2;
      const line = cy(g, 0.1, 0.1, 1, tapeMat, 0, 0, 0, 6);
      return { g, heroAt: (t, tl, phi, ho) => { const a = phi + Math.sin(t * 0.6) * 0.28; return { pos: at(a, ho), face: a + 0.45, pose: "run" }; },
        tick: (t, tl, hp) => { const a = Math.atan2(hp[0], hp[2]), hx = hp[0], hz = hp[2], ex = Math.sin(a) * Re * 1.03, ez = Math.cos(a) * Re * 1.03, hy = 2.5, ey = cyH, dx = ex - hx, dy = ey - hy, dz = ez - hz, L = Math.hypot(dx, dy, dz);
          line.position.set((ex + hx) / 2, (ey + hy) / 2, (ez + hz) / 2); line.scale.y = L; line.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), new THREE.Vector3(dx, dy, dz).normalize()); } };
    }
    const nr = ln.variant >= 4 ? 4 : 1, rings: THREE.Group[] = [], tilts: number[] = [];
    for (let r = 0; r < nr; r++) { const tl = nr === 1 ? 0.3 : (r - 1.5) * 0.5 + 0.3, rr = ringOf(pr, th, Re * (1.5 + r * 0.2), 40 + r * 8, 0.95, r); rr.g.rotation.x = tl; rr.g.position.y = cyH; g.add(rr.g); rings.push(rr.pr); tilts.push(tl); }
    return { g, heroAt: (t, tl, phi, ho) => { const a = phi + Math.sin(t * 0.5) * 0.28; return { pos: at(a, ho, 0.4), face: a + 0.45, pose: "run" }; },
      tick: (t) => rings.forEach((p, k) => { p.rotation.y = t * 0.25 * (k % 2 ? -1 : 1) + k; }) };
  }
  if (base === "pile") {
    const N = 120, R = 5.5; for (let k = 0; k < N; k++) { const h = Math.pow(rnd(), 0.8), r0 = (1 - h) * R * (0.55 + rnd() * 0.5), a = rnd() * PI * 2, p = unit(pr, th.cols, k, 1.2); p.position.set(Math.cos(a) * r0, h * R * 0.9, Math.sin(a) * r0); p.rotation.set(rnd() * 3, rnd() * 6, rnd() * 3); p.scale.setScalar(1.35); g.add(p); }
    const tk = truckIn(g, -9, 6), fl: THREE.Group[] = []; for (let k = 0; k < 4; k++) { const p = unit(pr, th.cols, k, 1.2); p.scale.setScalar(1.35); g.add(p); fl.push(p); }
    return { g, heroAt: (t, tl, phi) => { const u = tri(t * 0.25), a = phi + (u - 0.5) * 0.5, r = lerp(4.6, 1.9, u); return { pos: at(a, r, 0.4 + 4.2 * (1 - r / 4.7)), face: a + 0.45, pose: "run" }; },   // up the camera-side slope, feet never above ~3.3 m so the head stays in the frame
      tick: (t, tl) => { tk.o.position.x = tk.x1 - 40 * (1 - sm(tl / 1.8)); fl.forEach((p, k) => { const u = (t * 0.9 + k / 4) % 1, from = new THREE.Vector3(tk.o.position.x, 5, 6); p.position.set(lerp(from.x, 0, u), 5 + Math.sin(u * PI) * 5 - u * 2, lerp(6, 0, u)); p.rotation.set(u * 9, u * 7, 0); p.visible = tl > 1.8; }); } };
  }
  if (base === "line") {   // a conveyor of the story's prop runs in from far away; the hero rides it and keeps pace
    const belt = bx(g, 120, 0.5, 3.4, T("#3a3f4a"), 0, 0.25, 0), items: THREE.Group[] = []; void belt;
    for (let k = 0; k < 40; k++) { const p = unit(pr, th.cols, k, 1.2); p.scale.setScalar(1.7); p.position.set(-60 + k * 3, 0.5, 0); g.add(p); items.push(p); }
    return { g, heroAt: (t, tl, phi) => ({ pos: [0, 0.5, 0.2], face: PI / 2 - 0.5 + Math.min(0.5, phi * 0.3), pose: "run" }), tick: (t) => items.forEach((p, k) => { const x = ((((-60 + k * 3 + t * 5) + 60) % 120) + 120) % 120 - 60; p.position.x = x; p.rotation.y = t * 0.5 + k; }) };
  }
  if (base === "stack") {
    const NS = 15, STEP = 2.75, H = NS * STEP;   // cans (2.5 m tall each) with a gap, a slight wobble, and the whole stack curving up toward the Moon
    for (let k = 0; k < NS; k++) { const p = unit(pr, th.cols, 0, 1.2), q = k / NS; p.scale.setScalar(2.0); p.position.set(Math.sin(k * 1.7) * 0.2 - q * q * 16, 0.3 + k * STEP, -q * q * 6); p.rotation.set(Math.sin(k * 2.3) * 0.05, k * 0.5, Math.sin(k * 1.3) * 0.06 + q * 0.18); g.add(p); }
    const fl: THREE.Group[] = []; for (let k = 0; k < 3; k++) { const p = unit(pr, th.cols, 0, 1.2); p.scale.setScalar(2.0); g.add(p); fl.push(p); }
    return { g, heroAt: (t, tl, phi, ho) => { const u = tri(t * 0.2), a = phi + (u - 0.5) * 0.6; return { pos: at(a, 3.9, 0.3 + u * 4.5), face: a + 0.45, pose: "run" }; },
      tick: (t, tl) => fl.forEach((p, k) => { const u = (t * 0.5 + k / 3) % 1; p.position.set(-0.9 - 16, lerp(H + 22, H + 1.4, u), -6); p.rotation.y = t * 3; p.visible = tl > 0.5; }) };
  }
  if (base === "thing" || base === "moon") {
    const nm = base === "moon" ? "moon" : key.slice(6), act = PART_ACTS[nm];
    if (!act) throw new Error("WORLD: missing library part '" + nm + "' (no generic prop or act: add a procedural part + act, see content/ROUTINE.md)");
    if (PROC[nm]) return PROC[nm](th, i, ln);
    const t2 = makeThing(nm), s = 9 / t2.size, o = new THREE.Group(); t2.root.scale.setScalar(s); o.add(t2.root); g.add(o); const veh = act === "ride";
    return { g, heroAt: (t, tl, phi, ho) => actHero(act, t, phi, ho),   // the hero waves it in from the camera side (never rides off-screen with it)
      tick: (t, tl) => { t2.tick?.(t); const k = sm(tl / 1.6); if (veh) { o.position.set(lerp(45, 0, k), 0, 0); o.rotation.y = -PI / 2; } else { const d = clamp(tl / 1.1); o.position.y = (1 - d) * 30 * (1 - d) + Math.abs(Math.sin(d * PI * 2)) * (1 - d) * 2; } } };
  }
  throw new Error("WORLD: missing set-piece '" + key + "' (no generic sign: the plan lint lists missing parts)");
};

// ------------------------------------------------------------------ scenery per theme
const scatter = (th: WTheme, rnd: () => number): THREE.Group => {
  const g = new THREE.Group(), c = th.cols;
  for (let k = 0; k < 9; k++) {
    const a = (k / 9) * PI * 2 + rnd() * 0.4, r = PAD_R * (0.72 + rnd() * 0.2), kind = th.deco[k % th.deco.length], x = Math.cos(a) * r, z = Math.sin(a) * r, col = c[k % c.length];
    if ((z < -4 && Math.abs(x) < 15) || z > -2) continue;                  // the HQ stands there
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
type Core = { root: THREE.Group; lights: THREE.Light[]; bg: string; fog: THREE.Fog; camAt: (f: number) => CamOut; tickAt: (f: number, cam: THREE.Vector3) => void; probeAt: (f: number) => WProbe; fitSigns: (cam: THREE.Camera) => void };
export type WProbe = { line: number; hero?: Char; pose: string; poseAt: (frame: number) => void; label?: THREE.Object3D; signs: THREE.Object3D[] };
const CORES = new Map<number, Core>();
const centre = (i: number): V3 => [0, Math.sin(i * 1.3) * 5, -i * SPACING];   // same route as world_format.centre

const makeCore = (w: WorldFull): Core => {
  const th = w.theme, root = new THREE.Group(), rnd = seeded(th.seed), L = w.lines;
  const hor = th.sky[1], top = th.sky[0];
  const sky = new THREE.SphereGeometry(900, 24, 16), cs: number[] = [], A = new THREE.Color(top), B = new THREE.Color(hor), p0 = sky.attributes.position;
  for (let k = 0; k < p0.count; k++) { const y = p0.getY(k) / 900, c = B.clone().lerp(A, clamp(Math.pow(Math.max(0, y), 0.7) * 1.15)); cs.push(c.r, c.g, c.b); }
  sky.setAttribute("color", new THREE.Float32BufferAttribute(cs, 3));
  const dome = new THREE.Mesh(sky, new THREE.MeshBasicMaterial({ vertexColors: true, side: THREE.BackSide, fog: false, depthWrite: false })); dome.renderOrder = -10; root.add(dome);
  if (th.stars || th.tod !== "day") { const n = 420, pa = new Float32Array(n * 3); for (let k = 0; k < n; k++) { const a = rnd() * PI * 2, y = 0.15 + rnd() * 0.85, r = 850; pa[k * 3] = Math.cos(a) * Math.sqrt(1 - y * y) * r; pa[k * 3 + 1] = y * r; pa[k * 3 + 2] = Math.sin(a) * Math.sqrt(1 - y * y) * r; }
    const gg = new THREE.BufferGeometry(); gg.setAttribute("position", new THREE.BufferAttribute(pa, 3)); root.add(new THREE.Points(gg, new THREE.PointsMaterial({ color: "#ffffff", size: 4, sizeAttenuation: false, fog: false }))); }
  { const bearing = MOON_BEARING, ex = -Math.sin(bearing) * SKY_R, ez = -Math.cos(bearing) * SKY_R, ey = SKY_R * 0.47;   // a real sky: the Moon (grey, shaded, far away) for a moon topic, a sun with a halo by day
    if (th.body === "moon") {
      const geo = new THREE.IcosahedronGeometry(105, 4), pos = geo.attributes.position, col: number[] = [], lo = new THREE.Color("#7c7c86"), hi = new THREE.Color("#d9d6cc"), ld = new THREE.Vector3(0.7, 0.45, 0.55).normalize(), nv = new THREE.Vector3();
      for (let k = 0; k < pos.count; k++) { nv.set(pos.getX(k), pos.getY(k), pos.getZ(k)).normalize(); const x = nv.x * 105, y = nv.y * 105, z = nv.z * 105, n = 0.5 + 0.5 * Math.sin(x * 0.11 + 1) * Math.sin(y * 0.13 + 2) * Math.sin(z * 0.12 + 3), cr = Math.max(0, Math.sin(x * 0.31) * Math.sin(y * 0.29 + 1) * Math.sin(z * 0.33 + 2) - 0.55) * 1.6, sh = 0.32 + 0.68 * clamp(nv.dot(ld) * 0.6 + 0.55), c = lo.clone().lerp(hi, 0.3 + 0.7 * n).multiplyScalar(sh * (1 - cr * 0.5)); col.push(c.r, c.g, c.b); }
      geo.setAttribute("color", new THREE.Float32BufferAttribute(col, 3));
      const mo = new THREE.Mesh(geo, new THREE.MeshBasicMaterial({ vertexColors: true, fog: false })); mo.position.set(ex, ey, ez); dome.add(mo);
      const halo = new THREE.Mesh(new THREE.SphereGeometry(128, 20, 14), new THREE.MeshBasicMaterial({ color: "#c9d6ff", transparent: true, opacity: 0.12, fog: false, depthWrite: false })); halo.position.copy(mo.position); dome.add(halo);
    } else if (th.body === "sun") {
      const sun = new THREE.Mesh(new THREE.SphereGeometry(48, 20, 14), new THREE.MeshBasicMaterial({ color: "#fff3b0", fog: false })); sun.position.set(ex, ey, ez); dome.add(sun);
      const halo = new THREE.Mesh(new THREE.SphereGeometry(95, 20, 14), new THREE.MeshBasicMaterial({ color: "#ffe9a0", transparent: true, opacity: 0.22, fog: false, depthWrite: false })); halo.position.copy(sun.position); dome.add(halo);
    } }
  const night = th.tod === "night";
  const stations: { grp: THREE.Group; piece: Piece; hero: Char; t0: number }[] = [];
  L.forEach((ln, i) => {
    const c = centre(i), grp = new THREE.Group(); grp.position.set(...c); root.add(grp);
    cy(grp, PAD_R, PAD_R * 0.96, 1, new THREE.MeshToonMaterial({ color: new THREE.Color(th.pad) }), 0, -0.5, 0, 40);
    ms(grp, new THREE.TorusGeometry(PAD_R, 0.35, 8, 60), glowMat(th.rim, night ? 1.8 : 1.1), 0, 0, 0).rotation.x = PI / 2;
    ms(grp, new THREE.ConeGeometry(PAD_R * 0.96, 11, 24), T(dim(th.pad, 0.45)), 0, -6.5, 0).rotation.x = PI;
    const r2 = seeded(th.seed + i * 13);
    const kinds = th.hq === "lab" ? ["lab", "office"] : th.hq === "factory" ? ["factory", "store"] : th.hq === "studio" ? ["studio", "office"] : th.hq === "store" ? ["store", "factory"] : ["office", "lab"];
    const hq = hqBuild(kinds[i % 2 === 0 || i % 3 === 0 ? 0 : 1], th, i, r2); hq.position.set(-15, 0, -10); hq.rotation.y = 0.35; hq.scale.setScalar(0.85); grp.add(hq);
    grp.add(scatter(th, r2));
    const piece = makePiece(ln.pic, th, i, ln); grp.add(piece.g);
    const hero = makeChar(w.look); hero.root.scale.setScalar(HERO_K); grp.add(hero.root);
    { const fill = new THREE.PointLight("#fff2e0", 55 * (1 + (th.lift ?? 0) * 4), 13, 2); fill.position.set(0.3, 1.5, 1.5); hero.root.add(fill); }   // round 3: a face fill that lights ONLY the hero (the scene stays un-blown; the face gate's lift scales this)
    stations.push({ grp, piece, hero, t0: ln.a - 44 });
  });
  th.land.slice(0, 3).forEach((nm, k) => { try { const t = makeThing(nm), s = (30 + rnd() * 12) / t.size; t.root.scale.setScalar(s); t.root.position.set((k % 2 ? 1 : -1) * (80 + rnd() * 30), -4, -SPACING * (k * 1.6 + 1.2)); root.add(t.root); } catch { /* unknown name: skip */ } });
  for (let k = 0; k < 16; k++) { const c = sp(root, 4 + rnd() * 4, new THREE.MeshBasicMaterial({ color: night ? dim(hor, 0.9) : "#ffffff", transparent: true, opacity: night ? 0.25 : 0.85, fog: false }), (rnd() - 0.5) * 340, 20 + rnd() * 40, -rnd() * SPACING * (L.length + 1) - 30); c.scale.set(2.2, 0.7, 1.2); }
  // round 3 LIGHTING: faces must read. A brand-palette ambient FLOOR (a pale tint of the brand's main colour, never below 0.9) plus a KEY light that follows the camera and aims at the active hero, so no scene is ever too dark for a face
  const floorCol = "#" + new THREE.Color(th.cols[0] ?? "#ffffff").lerp(new THREE.Color("#ffffff"), 0.75).getHexString();
  const lift = 1 + (th.lift ?? 0), key = new THREE.DirectionalLight("#fff6ea", (night ? 2.2 : 1.7) * lift); root.add(key.target);
  const lights: THREE.Light[] = [new THREE.HemisphereLight(night ? "#a9b6f0" : "#ffffff", night ? "#3a3870" : "#c9d6ea", night ? 1.9 : 1.6), new THREE.AmbientLight(floorCol, (night ? 1.1 : 0.9) * lift), (() => { const d = new THREE.DirectionalLight(th.sun, night ? 1.4 : 2.4); d.position.set(30, 60, 40); return d; })(), key];
  // ONE label at a time, on the screen (never clipped, never two): fitted inside the frame's safe area in front of the camera
  const labels = L.map((ln) => { if (!ln.label) return undefined; const m = textPlane(ln.label, 5.4, 1.5, null, th.cols.find((c) => lum(c) > 0.6) ?? "#ffd23f"); m.userData.label = true; m.visible = false; m.material.depthTest = false; m.renderOrder = 40; root.add(m); return m; });
  // ---- camera: the sampled track from pipeline/world_format.camera_track (the plan check ran on the very same numbers)
  const tr = w.track, st = w.step;
  const trackAt = (f: number): { from: V3; look: V3 } => {
    const k = clamp(f / st, 0, tr.length - 1.001), i = Math.floor(k), a = tr[i], b = tr[i + 1] ?? a, q = k - i;
    return { from: [lerp(a[1], b[1], q), lerp(a[2], b[2], q), lerp(a[3], b[3], q)], look: [lerp(a[4], b[4], q), lerp(a[5], b[5], q), lerp(a[6], b[6], q)] };
  };
  // ---- the fixed layout (one step, no loop): caption band = top 14% of the frame, subtitle band = bottom 12%; the hero lives in the safe zone between them,
  // fills 45% of its height (camera distance from the hero box by the fov maths), is centred in it, and the camera side alternates between the shots of a line
  const DCAM = 4.9 / (2 * 0.333 * Math.tan((22 * PI) / 180)), OFFS = [0, 0.55, -0.55, 0.4];
  const camAt = (f: number): CamOut => {
    const p = trackAt(f); let best = 0, bw = -1;
    L.forEach((ln, i) => { const T0 = Math.min(16, ln.n * 0.3), nx = i + 1 < L.length ? L[i + 1].a : 1e9, wv = sm((f - (ln.a - 30)) / 10) * (1 - sm((f - (nx - T0)) / (T0 * 0.6))); if (wv > bw) { bw = wv; best = i; } });
    const w = sm(bw); if (w < 0.01) return { from: p.from, look: p.look, blur: 1 };
    const ln = L[best], c = stations[best].grp.position, tl = Math.max(0, (f - ln.a) / 30), np = Math.max(1, Math.round(ln.n / 54)), j = clamp(Math.floor(((f - ln.a) / ln.n) * np), 0, np - 1);
    const phi = Math.atan2(p.from[0] - c.x, p.from[2] - c.z) + OFFS[j % 4], h = stations[best].piece.heroAt(tl + 0.8 + best * 0.3, tl, phi, ln.ho ?? 6);
    const H: V3 = [c.x + h.pos[0], c.y + h.pos[1] + 2.45, c.z + h.pos[2]], d = DCAM * (j % 2 ? 0.94 : 1), dy = ln.tilt ? 0.02 : clamp((p.from[1] - H[1]) / d, -0.05, 0.26), cs = Math.sqrt(1 - dy * dy);
    const sd = [0, 1.24, -1.24, 1.24][j % 4], sx = Math.cos(phi) * sd, sz = -Math.sin(phi) * sd;   // the hero alternates sides of the frame between the shots of a line
    const from: V3 = [H[0] + Math.sin(phi) * d * cs, H[1] + dy * d, H[2] + Math.cos(phi) * d * cs], look: V3 = [H[0] + sx, H[1] + (ln.tilt ? 0.15 * d : 0), H[2] + sz];
    return { from: [lerp(p.from[0], from[0], w), lerp(p.from[1], from[1], w), lerp(p.from[2], from[2], w)], look: [lerp(p.look[0], look[0], w), lerp(p.look[1], look[1], w), lerp(p.look[2], look[2], w)], blur: 1 };
  };
  const pos = new THREE.Vector3(), dir = new THREE.Vector3(), lastCam = new THREE.Vector3();
  let fitF = 0;
  const tickAt = (f: number, cam: THREE.Vector3) => {
    fitF = f;
    const t = f / 30; dome.position.copy(cam);
    let cur = 0; while (cur + 1 < L.length && f >= L[cur + 1].a) cur++;
    { const hp = stations[cur].hero.root.getWorldPosition(new THREE.Vector3()); key.target.position.set(hp.x, hp.y + 2.5, hp.z); key.position.set(cam.x + 5, cam.y + 7, cam.z + 3); }
    stations.forEach((s, i) => {
      s.grp.scale.setScalar(Math.max(0.001, pop((f - s.t0) / 14))); s.grp.visible = f >= s.t0 - 1;
      const tl = Math.max(0, (f - L[i].a) / 30);
      const phi = Math.atan2(cam.x - s.grp.position.x, cam.z - s.grp.position.z), h = s.piece.heroAt(tl + 0.8 + i * 0.3, tl, phi, L[i].ho ?? 6); s.hero.root.position.set(...h.pos); s.hero.root.rotation.y = h.face;
      s.piece.tick?.(t + i * 1.7, tl, h.pos, phi);
      { const T0 = Math.min(16, L[i].n * 0.3), nx = i + 1 < L.length ? L[i + 1].a : 1e9, vin = sm((f - (L[i].a - 30)) / 10), vout = 1 - sm((f - (nx - T0)) / (T0 * 0.6)); s.hero.root.scale.setScalar(Math.max(0.001, HERO_K * vin * vout)); }   // the hero leaves with the camera and the next one is already there
      s.hero.set(t, h.pose as never, ((t * 0.7) | 0) % 2 ? "grin" : "smile");
    });
    labels.forEach((m, i) => {
      if (!m) return;
      m.visible = i === cur && f >= L[i].a - 2;                // one label per number, only while its line plays
      if (!m.visible) return;
      const p = camAt(f), D = 14, halfH = D * Math.tan((44 / 2) * PI / 180), ly = halfH * (L[i].ly ?? 0.83);
      dir.set(p.look[0] - p.from[0], p.look[1] - p.from[1], p.look[2] - p.from[2]).normalize();
      pos.set(p.from[0] + dir.x * D, p.from[1] + dir.y * D + ly, p.from[2] + dir.z * D);
      m.position.copy(pos); m.lookAt(p.from[0], p.from[1] + ly, p.from[2]);
      m.scale.setScalar(Math.max(0.001, 0.46 * pop((f - L[i].a) / 10)));
    });
  };
  const signList: THREE.Object3D[] = []; root.traverse((o) => { if (o.userData.sign) signList.push(o); });
  const fitBox = new THREE.Box3(), fitV = new THREE.Vector3();
  /** a sign / badge only PARTLY inside the frame would show a clipped word (COC, OCA-COLA): hide it at draw time; fully in or fully out stays */
  const fitSigns = (cam: THREE.Camera) => {
    cam.updateMatrixWorld(true); (cam as THREE.PerspectiveCamera).updateProjectionMatrix(); root.updateMatrixWorld(true);
    // the active hero's head rectangle (top 38% of his screen box): a sign behind it is hidden (never a sign over the head)
    let hd: number[] | null = null; { let cur = 0; while (cur + 1 < L.length && fitF >= L[cur + 1].a) cur++; const hs = (stations[cur + 1] && stations[cur + 1].hero.root.scale.x > stations[cur].hero.root.scale.x) ? stations[cur + 1] : stations[cur];
      if (hs.hero.root.scale.x > HERO_K * 0.3) { const hb = new THREE.Box3().setFromObject(hs.hero.root); let x0 = 9, x1 = -9, y0 = 9, y1 = -9; for (const x of [hb.min.x, hb.max.x]) for (const y of [hb.min.y, hb.max.y]) for (const z of [hb.min.z, hb.max.z]) { fitV.set(x, y, z).project(cam); x0 = Math.min(x0, fitV.x); x1 = Math.max(x1, fitV.x); y0 = Math.min(y0, fitV.y); y1 = Math.max(y1, fitV.y); } const w_ = x1 - x0, h_ = y1 - y0; hd = [x0 + 0.2 * w_, y1 - 0.38 * h_, x1 - 0.2 * w_, y1]; } }
    let lr: number[] | null = null; { let cur = 0; while (cur + 1 < L.length && fitF >= L[cur + 1].a) cur++; const lm = labels[cur]; if (lm && lm.visible) { const lb = new THREE.Box3().setFromObject(lm); let x0 = 9, x1 = -9, y0 = 9, y1 = -9; for (const x of [lb.min.x, lb.max.x]) for (const y of [lb.min.y, lb.max.y]) for (const z of [lb.min.z, lb.max.z]) { fitV.set(x, y, z).project(cam); x0 = Math.min(x0, fitV.x); x1 = Math.max(x1, fitV.x); y0 = Math.min(y0, fitV.y); y1 = Math.max(y1, fitV.y); } lr = [x0, y0, x1, y1]; } }
    for (const s of signList) {
      s.visible = true; fitBox.setFromObject(s); if (fitBox.isEmpty()) continue;
      let x0 = 9, x1 = -9, y0 = 9, y1 = -9, front = true;
      for (const x of [fitBox.min.x, fitBox.max.x]) for (const y of [fitBox.min.y, fitBox.max.y]) for (const z of [fitBox.min.z, fitBox.max.z]) { fitV.set(x, y, z).project(cam); if (fitV.z > 1) front = false; x0 = Math.min(x0, fitV.x); x1 = Math.max(x1, fitV.x); y0 = Math.min(y0, fitV.y); y1 = Math.max(y1, fitV.y); }
      const hit = front && x1 > -1 && x0 < 1 && y1 > -1 && y0 < 1, ins = x0 >= -1 && x1 <= 1 && y0 >= -1 && y1 <= 1;
      if (hit && !ins) s.visible = false;
      else if (hit && lr && Math.min(x1, lr[2]) - Math.max(x0, lr[0]) > 0 && Math.min(y1, lr[3]) - Math.max(y0, lr[1]) > 0) s.visible = false;   // a sign behind the caption band is hidden
      else if (hit && hd) { const ox = Math.min(x1, hd[2]) - Math.max(x0, hd[0]), oy = Math.min(y1, hd[3]) - Math.max(y0, hd[1]); if (ox > 0 && oy > 0 && ox * oy > 0.08 * (x1 - x0) * (y1 - y0)) s.visible = false; }
    }
  };
  const probeAt = (f: number): WProbe => {   // the render probe (probe.ts) measures the REAL active hero, its label and every sign / badge of the world
    let cur = 0; while (cur + 1 < L.length && f >= L[cur + 1].a) cur++;
    const s = (stations[cur + 1] && stations[cur + 1].hero.root.scale.x > stations[cur].hero.root.scale.x) ? stations[cur + 1] : stations[cur], signs: THREE.Object3D[] = []; root.traverse((o) => { if (o.userData.sign) signs.push(o); });
    return { line: cur, hero: s.hero.root.scale.x > HERO_K * 0.3 ? s.hero : undefined, pose: "stand", label: labels[cur] ?? undefined, signs,
      poseAt: (fr2) => tickAt(fr2, lastCam) };   // takes an ABSOLUTE frame (Ah.tsx maps the probe's shot-time to it)
  };
  return { root, lights, bg: hor, fog: new THREE.Fog(hor, 160, 520), camAt, tickAt: (f, c) => { lastCam.copy(c); tickAt(f, c); }, probeAt, fitSigns };
};

export const buildWorld = (w: WorldFull, a: number, n: number): Pov3 => {
  let core = CORES.get(w.theme.seed); if (!core) { core = makeCore(w); CORES.set(w.theme.seed, core); }
  const c = core, fr = (u: number) => a + u * Math.max(1, n - 1);
  return { root: c.root, lights: c.lights, bg: c.bg, fog: c.fog, cam: (u) => c.camAt(fr(u)), tick: (u, cam) => c.tickAt(fr(u), cam), probe: (u) => c.probeAt(fr(u)), fit: (cam) => c.fitSigns(cam) };
};
