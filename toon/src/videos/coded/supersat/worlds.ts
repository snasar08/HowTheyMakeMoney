// Coded reel 303 "Super Saturday": 7 hand-made worlds, one per spoken line (shot list: shots.json next to this file).
// Helpers copied from the Potter cost reel (302). Every hero does a real action (no pose in more than 2 shots), named things pop as 3D things on their word.
import * as THREE from "three";
import { makeChar, type Char, type Look, type Pose, type Expr } from "../../afterhour/char";
import { toonMat, canvasTex } from "../../afterhour/common";
import { blk, cyl, sph, mesh, ground, textPlane, cashPile, skyDome, windowPane, parcel, type V3 } from "../ups/kit";

export type Ctx = { t: number; pop: (key: string, lead?: number) => number; at: (key: string) => number; dur: number };
export type Cam = { p: V3; l: V3; fov?: number };
export type Rel = { az: [number, number]; d: [number, number]; h: [number, number]; ly?: number; off?: V3; fov?: number; sx?: number };
export type Shot = { cam?: (u: number) => Cam; rel?: Rel; hero: string; act: string };
export type ScreenPop = { obj: THREE.Object3D; shots: number[]; ny: number; wNdc: number; nx?: number };
export type World = { screen: ScreenPop[]; name: string; root: THREE.Group; bg: string; shots: Shot[]; chars: Record<string, Char>; pose: Record<string, Pose>;
  tick: (c: Ctx) => void; signs: THREE.Object3D[]; tools: Record<string, THREE.Object3D[]>; ground: number; label: string };

/** shots per spoken line (the reel's shot table and pipeline/coded_reel.py read the same numbers from shots.json) */
export const SHOTS_PER_LINE = [3, 2, 2, 2, 3, 2, 2];

const lerp3 = (a: V3, b: V3, u: number): V3 => [a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u, a[2] + (b[2] - a[2]) * u];
const clamp01 = (x: number) => Math.max(0, Math.min(1, x));
const ease = (x: number) => { const u = clamp01(x); return u * u * (3 - 2 * u); };

function lights(root: THREE.Group, sun: V3, sunCol: string, sunI: number, sky: string, gnd: string, hemiI: number, span = 18) {
  root.add(new THREE.HemisphereLight(sky, gnd, hemiI * 1.1));
  const d = new THREE.DirectionalLight(sunCol, sunI); d.position.set(...sun); d.castShadow = true; d.shadow.mapSize.set(1024, 1024);
  const sc = d.shadow.camera as THREE.OrthographicCamera; sc.left = -span; sc.right = span; sc.top = span; sc.bottom = -span; sc.near = 1; sc.far = 80; d.shadow.bias = -0.0006;
  root.add(d, d.target, new THREE.AmbientLight("#ffffff", 0.55));
}
/** emissive strength of each skin (default 0.45), tuned from the rendered stills */
const SKIN_GLOW: Record<string, number> = { "#4a2a17": 0, "#6a3b25": 1.7, "#7a4a2e": 0.12, "#f1c9a5": 0.9 };
function actor(w: World, key: string, look: Look, pos: V3 = [0, 0, 0], yaw = 0, scale = 1): Char {
  const ch = makeChar(look); ch.root.position.set(...pos); ch.root.rotation.y = yaw; ch.root.scale.setScalar(scale);
  ch.root.traverse((o) => { const m = o as THREE.Mesh; if (m.isMesh) m.castShadow = true; });
  // Dec 18 (Dunesday): skin compensation. Ink + lights + tone map darkened every UPS skin by 45-60 luma; the skin material's own
  // emissive (its hex) is raised so the face renders near the hex the shot list declares (ci/coded_review.py skin_drift).
  if (look.skin) { const want = new THREE.Color(look.skin), k = SKIN_GLOW[look.skin] ?? 0.45;
    ch.root.traverse((o) => { const m = o as THREE.Mesh; const mt = m.material as THREE.MeshToonMaterial | undefined; if (m.isMesh && mt && mt.emissive && mt.emissive.getHex() === want.getHex()) mt.emissiveIntensity = k; }); }
  w.root.add(ch.root); w.chars[key] = ch; w.pose[key] = "stand";
  const blob = new THREE.Mesh(new THREE.CircleGeometry(0.55, 24), new THREE.MeshBasicMaterial({ color: "#1a1020", transparent: true, opacity: 0.3, depthWrite: false }));
  blob.rotation.x = -Math.PI / 2; blob.position.y = 0.02; blob.userData.noOcc = true; ch.root.add(blob);
  return ch;
}
const HEADS = new WeakMap<Char, THREE.Object3D>();
const headOf = (ch: Char) => { let h = HEADS.get(ch); if (!h) { ch.root.updateMatrixWorld(true); const c = ch.headFrame().c, v = new THREE.Vector3(); let best = 9;
  ch.root.traverse((o) => { if (!(o as THREE.Group).isGroup || o === ch.root) return; o.getWorldPosition(v); const d = v.distanceTo(c); if (d < best) { best = d; h = o; } }); HEADS.set(ch, h!); } return h!; };
const LOOK_UP: Partial<Record<Pose, number>> = { fistpump: 0.28, count: 0.34, type: 0.42, place: 0.16, pickup: 0.08, throw: 0.3 };
function act(w: World, key: string, t: number, pose: Pose, expr: Expr = "smile") { const ch = w.chars[key]; ch.set(t, pose, expr, false); w.pose[key] = pose; const up = LOOK_UP[pose]; if (up) headOf(ch).rotation.x -= up; }
const _a = new THREE.Vector3(), _b = new THREE.Vector3();
/** `obj` (origin at its bottom centre) between both hands */
function hold(root: THREE.Object3D, ch: Char, obj: THREE.Object3D, h: number, drop = 0.5) {
  ch.root.updateMatrixWorld(true); ch.hand("l").getWorldPosition(_a); ch.hand("r").getWorldPosition(_b); _a.add(_b).multiplyScalar(0.5);
  root.updateMatrixWorld(true); root.worldToLocal(_a); obj.position.set(_a.x, _a.y - h * drop, _a.z); obj.rotation.y = ch.root.rotation.y;
}
/** `obj` in one hand (its origin at the grip) */
function inHand(root: THREE.Object3D, ch: Char, obj: THREE.Object3D, side: "l" | "r" = "r", dy = 0) {
  ch.root.updateMatrixWorld(true); ch.hand(side).getWorldPosition(_a); root.updateMatrixWorld(true); root.worldToLocal(_a); obj.position.set(_a.x, _a.y + dy, _a.z); obj.rotation.y = ch.root.rotation.y;
}
/** the exact time of shot j's start (of n) in the line, frame for frame the same as Reel.tsx shotTable (a hero hidden at t < cut is gone on the cut frame) */
const cut = (c: Ctx, j: number, n: number) => Math.floor((Math.round(c.dur * 30) * j) / n) / 30;
const popTo = (o: THREE.Object3D, k: number, base = 1) => { o.visible = k > 0.003; o.scale.setScalar(Math.max(0.001, k) * base); };
const path = (a: V3, b: V3, t: number, speed: number) => { const L = Math.hypot(b[0] - a[0], b[2] - a[2]), u = Math.min(1, (t * speed) / L); return { p: lerp3(a, b, u), yaw: Math.atan2(b[0] - a[0], b[2] - a[2]), done: u >= 1 }; };
const newWorld = (name: string, bg: string, label: string): World => ({ screen: [], name, root: new THREE.Group(), bg, shots: [], chars: {}, pose: {}, tick: () => {}, signs: [], tools: {}, ground: 0, label });
const rnd = (seed: number) => { let s = seed; return () => { s = (s * 16807) % 2147483647; return s / 2147483647; }; };
const cash = (s = 1) => { const g = new THREE.Group(); g.add(blk(0.62 * s, 0.16 * s, 0.3 * s, "#6cc067", 0, 0.08 * s, 0, 0.01)); g.add(blk(0.14 * s, 0.17 * s, 0.31 * s, "#f2e6b8", 0, 0.08 * s, 0)); return g; };
/** a chasing marquee bulb row */
const confetti = (n: number, seed: number, cols = ["#ffd23f", "#ff5d73", "#5ad1ff", "#7cff8a", "#ffffff"]) => {
  const g = new THREE.Group(), r = rnd(seed), ps: { m: THREE.Mesh; v: V3; s: number }[] = [];
  for (let i = 0; i < n; i++) { const m = blk(0.09, 0.02, 0.06, toonMat(cols[i % cols.length], { emissive: cols[i % cols.length], emissiveIntensity: 0.3 })); m.castShadow = false; g.add(m); ps.push({ m, v: [(r() - 0.5) * 5, 4 + r() * 4, (r() - 0.5) * 3], s: r() * 6 }); }
  return { g, tick: (k: number) => { ps.forEach((p) => { const on = k > 0 && k < 3; p.m.visible = on; if (!on) return; p.m.position.set(p.v[0] * k, p.v[1] * k - 4.9 * k * k * 0.6, p.v[2] * k); p.m.rotation.set(k * 7 + p.s, k * 5, p.s); }); } };
};
/** a crowd member walking a loop between two points (never idle) */
const walker = (w: World, key: string, look: Look, a: V3, b: V3, speed: number, phase: number, pose: Pose = "walk") => {
  const ch = actor(w, key, look, a);
  return (t: number) => { const L = Math.hypot(b[0] - a[0], b[2] - a[2]), u = (((t * speed) / L + phase) % 1 + 1) % 1; ch.root.position.set(...lerp3(a, b, u)); ch.root.rotation.y = Math.atan2(b[0] - a[0], b[2] - a[2]); act(w, key, t + phase * 3, pose, "smile"); };
};
const FAN = (body: string, skin: string, hair: string, hat: Look["hat"] = "hair"): Look => ({ body, legs: "#2b3440", skin, hat, hair, hatColor: body });
const plainSign = (text: string, w: number, h: number, bg: string, fg: string, glow = false, border?: string) => textPlane(text, w, h, { bg, fg, glow, border, radius: 0.2 });
const bill = () => { const b = blk(0.36, 0.012, 0.18, "#8fbf7a"); b.castShadow = false; return b; };
/** a clapperboard: slate + a striped arm that claps (arm group rotation.z) */
const tag = (text: string, w: number, h: number, bg = "#ffd23f", fg = "#1a1a1a") => plainSign(text, w, h, bg, fg, false, fg);

// ---------------------------------------------------------------- props for this reel (Super Saturday)
/** a paper shopping bag with a rope handle (origin at its bottom centre) */
const bag = (col: string, s = 1) => { const g = new THREE.Group(); g.add(blk(0.32 * s, 0.38 * s, 0.15 * s, col, 0, 0.19 * s, 0, 0.01));
  const hd = mesh(new THREE.TorusGeometry(0.08 * s, 0.014 * s, 6, 12, Math.PI), toonMat("#222"), 0, 0.38 * s, 0); g.add(hd); return g; };
/** a wrapped gift: box + two ribbon bands + a bow */
const gift = (col: string, rib = "#ffffff", s = 1) => { const g = new THREE.Group(); g.add(blk(0.5 * s, 0.4 * s, 0.5 * s, col, 0, 0.2 * s, 0, 0.01), blk(0.52 * s, 0.42 * s, 0.08 * s, rib, 0, 0.2 * s, 0), blk(0.08 * s, 0.42 * s, 0.52 * s, rib, 0, 0.2 * s, 0), sph(0.08 * s, rib, 0, 0.44 * s, 0)); return g; };
/** a shopping cart (origin at its floor centre, handle toward -z) */
const cart = () => { const g = new THREE.Group(); g.add(blk(0.62, 0.42, 0.9, "#c8ccd4", 0, 0.72, 0, 0.01), blk(0.56, 0.05, 0.84, "#5d6470", 0, 0.52, 0));
  const hd = cyl(0.025, 0.025, 0.66, "#e0453a", 0, 1.0, -0.5, 8); hd.rotation.z = Math.PI / 2; g.add(hd);
  for (const [x, z] of [[-0.25, -0.35], [0.25, -0.35], [-0.25, 0.35], [0.25, 0.35]]) g.add(sph(0.06, "#222", x, 0.06, z), cyl(0.015, 0.015, 0.45, "#9aa0aa", x, 0.3, z, 6));
  g.add(gift("#ff5d73", "#ffd23f", 0.6).translateY(0.92), bag("#5ad1ff", 0.9).translateX(0.15).translateY(0.92).translateZ(0.25)); return g; };
/** a car: body, cabin with windows, four wheels (origin on the ground, nose toward +z) */
const car = (col: string, top = "#f4f6fa") => { const g = new THREE.Group(); g.add(blk(1.8, 0.6, 3.8, col, 0, 0.55, 0, 0.01), blk(1.6, 0.5, 2.0, top, 0, 1.1, -0.25, 0.01), blk(1.64, 0.34, 1.7, "#7fb8d8", 0, 1.12, -0.25));
  for (const [x, z] of [[-0.9, 1.2], [0.9, 1.2], [-0.9, -1.2], [0.9, -1.2]]) { const wl = cyl(0.34, 0.34, 0.22, "#1a1a1e", x, 0.34, z, 16); wl.rotation.z = Math.PI / 2; g.add(wl); }
  g.add(sph(0.12, toonMat("#fff6c8", { emissive: "#ffe9a0", emissiveIntensity: 1.2 }), -0.6, 0.6, 1.9), sph(0.12, toonMat("#fff6c8", { emissive: "#ffe9a0", emissiveIntensity: 1.2 }), 0.6, 0.6, 1.9)); return g; };
/** a big wall calendar page: a red band with `top`, a white page with `big` */
const calPage = (top: string, big: string, w: number, h: number, band = "#d62839") => {
  const tex = canvasTex(512, Math.round((512 * h) / w), (c) => { const H = c.canvas.height; c.fillStyle = "#ffffff"; c.beginPath(); c.roundRect(4, 4, 504, H - 8, 30); c.fill(); c.fillStyle = band; c.beginPath(); c.roundRect(4, 4, 504, H * 0.3, [30, 30, 0, 0]); c.fill();
    c.textAlign = "center"; c.textBaseline = "middle"; c.fillStyle = "#ffffff"; c.font = `900 ${H * 0.17}px "Arial Black", Arial, sans-serif`; c.fillText(top, 256, H * 0.16);
    c.fillStyle = "#1a1a1a"; let fs = H * 0.42; c.font = `900 ${fs}px "Arial Black", Arial, sans-serif`; const mw = c.measureText(big).width; if (mw > 460) { fs *= 460 / mw; c.font = `900 ${fs}px "Arial Black", Arial, sans-serif`; } c.fillText(big, 256, H * 0.66);
    c.strokeStyle = "#1a1a1a"; c.lineWidth = 8; c.beginPath(); c.roundRect(4, 4, 504, H - 8, 30); c.stroke(); });
  const m = new THREE.Mesh(new THREE.PlaneGeometry(w, h), toonMat("#ffffff", { map: tex, transparent: true })); m.userData.label = true; m.name = "sign"; m.userData.w0 = w; return m; };
const gold = () => toonMat("#f2b632", { emissive: "#c88a10", emissiveIntensity: 0.35 });
/** a gold trophy cup (origin at its base) */
const trophy = (s = 1) => { const g = new THREE.Group(), m = gold(); g.add(blk(0.3 * s, 0.1 * s, 0.3 * s, "#5a3a22", 0, 0.05 * s, 0), cyl(0.04 * s, 0.05 * s, 0.2 * s, m, 0, 0.2 * s, 0, 10), cyl(0.2 * s, 0.08 * s, 0.3 * s, m, 0, 0.45 * s, 0, 18));
  for (const x of [-1, 1]) { const hd = mesh(new THREE.TorusGeometry(0.08 * s, 0.02 * s, 6, 12), m, x * 0.21 * s, 0.47 * s, 0); hd.rotation.y = Math.PI / 2; g.add(hd); } return g; };
/** a hand tally counter: metal body, red button, a digit window (origin at its bottom) */
const clicker = () => { const g = new THREE.Group(); g.add(blk(0.14, 0.16, 0.07, "#c8ccd4", 0, 0.08, 0, 0.006), cyl(0.03, 0.03, 0.05, "#d62839", 0, 0.18, 0, 10), blk(0.1, 0.04, 0.01, "#1a1a1a", 0, 0.1, 0.037)); return g; };
/** a phone (origin at its bottom), screen glowing */
const phone = () => { const g = new THREE.Group(); g.add(blk(0.11, 0.2, 0.015, "#15151c", 0, 0.1, 0, 0.004)); const s = new THREE.Mesh(new THREE.PlaneGeometry(0.095, 0.17), new THREE.MeshBasicMaterial({ color: "#7fd4ff" })); s.position.set(0, 0.1, 0.009); g.add(s); return g; };
/** a giant phone screen pop: a shop page with a cart and a BUY button (centred) */
const bigPhone = () => { const g = new THREE.Group(); g.add(blk(1.0, 1.8, 0.08, "#15151c", 0, 0, 0, 0.01));
  const tex = canvasTex(256, 460, (c) => { c.fillStyle = "#eaf6ff"; c.fillRect(0, 0, 256, 460); c.fillStyle = "#2f8fd1"; c.fillRect(0, 0, 256, 70); c.fillStyle = "#ffffff"; c.font = '900 40px "Arial Black", Arial'; c.textAlign = "center"; c.fillText("SHOP", 128, 50);
    for (const [x, y, col] of [[30, 100, "#ff5d73"], [140, 100, "#ffd23f"], [30, 220, "#7cff8a"], [140, 220, "#b38cff"]] as [number, number, string][]) { c.fillStyle = col; c.fillRect(x, y, 86, 90); }
    c.fillStyle = "#ffb000"; c.beginPath(); c.roundRect(28, 350, 200, 70, 24); c.fill(); c.fillStyle = "#1a1a1a"; c.font = '900 42px "Arial Black", Arial'; c.fillText("BUY", 128, 400); });
  const s = new THREE.Mesh(new THREE.PlaneGeometry(0.9, 1.62), new THREE.MeshBasicMaterial({ map: tex })); s.position.z = 0.045; g.add(s); g.userData.w0 = 1.0; return g; };
/** a cardboard TV box with "TV" printed on it (origin at its bottom) */
const tvBox = () => { const g = new THREE.Group(); g.add(blk(0.95, 0.62, 0.22, "#c8955a", 0, 0.31, 0, 0.01)); const p = textPlane("TV", 0.6, 0.36, { bg: "#1a1a1a", fg: "#ffffff", radius: 0.15 }); p.position.set(0, 0.33, 0.115); g.add(p); return g; };
/** a box half wrapped in red paper with a ribbon on the wrapped half */
const halfGift = () => { const g = new THREE.Group(); g.add(blk(0.56, 0.42, 0.44, "#c8955a", 0, 0.21, 0, 0.01), blk(0.29, 0.43, 0.45, "#e0453a", 0.14, 0.21, 0), blk(0.06, 0.44, 0.46, "#ffd23f", 0.14, 0.21, 0)); return g; };
/** a snow field: flakes falling in a box (x0..x1, z0..z1) */
const snowfall = (n: number, seed: number, x0: number, x1: number, z0: number, z1: number, top = 6) => { const g = new THREE.Group(), r = rnd(seed), fl: { m: THREE.Mesh; p: number }[] = [];
  for (let i = 0; i < n; i++) { const m = sph(0.05, new THREE.MeshBasicMaterial({ color: "#ffffff" }), x0 + r() * (x1 - x0), 0, z0 + r() * (z1 - z0)); m.castShadow = false; m.userData.noOcc = true; g.add(m); fl.push({ m, p: r() }); }
  return { g, tick: (t: number) => fl.forEach((f) => { const u = (t * 0.22 + f.p) % 1; f.m.position.y = top - u * top; }) }; };
/** a string of blinking lights along x */
const lightString = (n: number, x0: number, x1: number, y: number, z: number) => { const g = new THREE.Group(), list: THREE.Mesh[] = [], cols = ["#ff3b3b", "#ffd23f", "#5ad1ff", "#7cff8a"];
  for (let i = 0; i < n; i++) { const col = cols[i % 4]; const l = sph(0.08, toonMat(col, { emissive: col, emissiveIntensity: 1.4 }), x0 + ((x1 - x0) * i) / (n - 1), y - 0.18 * Math.sin((i / (n - 1)) * Math.PI * 3) ** 2, z); l.castShadow = false; g.add(l); list.push(l); }
  return { g, tick: (t: number) => list.forEach((l, i) => { (l.material as THREE.MeshToonMaterial).emissiveIntensity = ((i + Math.floor(t * 5)) % 3) ? 1.6 : 0.1; }) }; };
const pop = (k: number) => (k <= 0 ? 0 : k >= 1 ? 1 : 1 + 2.2 * (k - 1) ** 3 + 1.2 * (k - 1) ** 2);
const popAt = (t: number, at: number) => pop(clamp01((t - at + 0.05) / 0.32));
const shopFront = (R: THREE.Group, x: number, z: number, w: number, wall: string, awn: string, name: string | null, signs: THREE.Object3D[]) => {
  R.add(blk(w, 4.2, 1.2, wall, x, 2.1, z));
  const win = windowPane(w * 0.62, 1.6, "#ffe9a8", "#ffffff"); win.position.set(x, 1.5, z + 0.62); R.add(win);
  for (let i = 0; i < 5; i++) R.add(blk(w / 5 - 0.02, 0.12, 0.9, i % 2 ? "#ffffff" : awn, x - w / 2 + w / 10 + (i * w) / 5, 2.75, z + 1.05));
  if (name) { const s = plainSign(name, Math.min(1.8, w * 0.7), 0.5, "#ffffff", awn, false, awn); s.position.set(x, 3.4, z + 0.62); R.add(s); signs.push(s); }
};

// ============================================================ 1. Mall entrance, morning: SUPER SATURDAY banner, doors slide, a crowd streams in
export function mall(): World {
  const w = newWorld("mall", "#8fc4ff", "174M");
  const R = w.root;
  R.add(skyDome("#6fb4ff", "#ffd9b0"));
  R.add(ground(80, 80, "#a7adb6"));
  for (let x = -12; x <= 12; x += 2) { const s = blk(0.12, 0.01, 3.2, "#ffffff", x, 0.006, 3); s.castShadow = false; R.add(s); }
  R.add(blk(9, 6.5, 2, "#efe3cf", 0, 3.25, -10), blk(9, 0.5, 2.2, "#d62839", 0, 6.6, -10));
  const doorsL = blk(1.2, 2.6, 0.08, toonMat("#9fd4e8", { emissive: "#6fb0c8", emissiveIntensity: 0.25 }), -0.6, 1.3, -8.95), doorsR = blk(1.2, 2.6, 0.08, toonMat("#9fd4e8", { emissive: "#6fb0c8", emissiveIntensity: 0.25 }), 0.6, 1.3, -8.95);
  R.add(blk(3.0, 3.0, 0.06, "#3a3f4a", 0, 1.5, -8.99), doorsL, doorsR);
  const banner = plainSign("SUPER\nSATURDAY", 3.2, 1.4, "#d62839", "#ffffff", false, "#ffd23f"); banner.position.set(0, 3.75, -8.9); R.add(banner); w.signs.push(banner);
  shopFront(R, -6.6, -9.4, 4.2, "#ffd6e0", "#e0453a", "TOYS", w.signs); shopFront(R, 6.6, -9.4, 4.2, "#d6f0ff", "#2f8fd1", "GIFTS", w.signs);
  const ls = lightString(26, -4.4, 4.4, 5.9, -8.9); R.add(ls.g);
  for (const x of [-3.2, 3.2]) { R.add(cyl(0.08, 0.08, 3.2, "#3a3f4a", x, 1.6, -6.5)); R.add(sph(0.35, toonMat("#ff5d73"), x, 3.5, -6.5), sph(0.3, toonMat("#ffd23f"), x + 0.35, 3.3, -6.4)); }
  // the crowd: shoppers streaming to the doors (Americans, plural)
  const crowd = [walker(w, "c1", FAN("#2f8fd1", "#c68642", "#111", "cap"), [-4.6, 0, -5.4], [-1.4, 0, -8.6], 2.0, 0.0), walker(w, "c2", FAN("#7cbf4a", "#f6d3b3", "#7a4a20"), [4.6, 0, -5.6], [1.3, 0, -8.6], 2.0, 0.35),
    walker(w, "c3", FAN("#b38cff", "#94582f", "#111"), [-4.2, 0, -7.2], [-0.8, 0, -8.7], 2.0, 0.6), walker(w, "c4", FAN("#ff9a3c", "#ffe0cc", "#c9893a"), [4.2, 0, -7.0], [0.8, 0, -8.7], 2.0, 0.15),
    walker(w, "c5", FAN("#e0453a", "#e0ac69", "#2a1a10"), [-3.4, 0, -6.2], [-0.3, 0, -8.7], 2.0, 0.8), walker(w, "c6", FAN("#3bd1b0", "#8d5524", "#111", "cap"), [3.4, 0, -6.4], [0.3, 0, -8.7], 2.0, 0.5)];
  crowd.push(walker(w, "c7", FAN("#ffd23f", "#a8683a", "#111", "cap"), [8.0, 0, -5.4], [2.0, 0, -8.4], 2.0, 0.1), walker(w, "c8", FAN("#d13b6f", "#f9d7c0", "#3a2412"), [7.2, 0, -4.4], [1.6, 0, -8.2], 2.0, 0.45),
    walker(w, "c9", FAN("#2f9a4a", "#e0ac69", "#111"), [8.4, 0, -6.6], [2.4, 0, -8.6], 2.0, 0.75), walker(w, "c10", FAN("#5ad1ff", "#6a3b25", "#111", "cap"), [6.6, 0, -3.6], [1.2, 0, -8.0], 2.0, 0.3));
  const cBags = crowd.map((_, i) => { const b = bag(["#ffd23f", "#ff5d73", "#5ad1ff", "#7cff8a", "#ffffff", "#b38cff"][i % 6]); R.add(b); return b; });
  // hero 1: Rio runs out of the mall toward the lens with two bags
  const rio = actor(w, "rio", { body: "#e0453a", legs: "#1b1b24", skin: "#8d5524", hat: "cap", hatColor: "#1e3a8a", hair: "#111" }, [0, 0, -7.5]);
  const rBag = bag("#ffd23f", 1.1); R.add(rBag);
  // hero 2: June walks past the shops unrolling her long shopping list
  const june = actor(w, "june", { body: "#2f9a6a", legs: "#2b3440", skin: "#ffe0cc", hat: "hair", hair: "#c9893a", glasses: "round" }, [-4.5, 0, -6.5]);
  const list = new THREE.Group(); const paper = blk(0.26, 1, 0.01, "#ffffff", 0, -0.5, 0); list.add(paper); const lines: THREE.Mesh[] = []; for (let i = 0; i < 9; i++) { const l = blk(0.18, 0.025, 0.012, "#2f4f8a", 0, -0.08 - i * 0.11, 0.006); list.add(l); lines.push(l); } R.add(list);
  // hero 3: Kit jumps under the banner with a small gift bag; a TODAY page pops on "today"
  const kit = actor(w, "kit", { body: "#ffb000", legs: "#2b3440", skin: "#e0ac69", hat: "hair", hair: "#1a1a1a" }, [1.6, 0, -3.4], -0.5, 0.85);
  const kBag = bag("#ff5d73", 0.7); R.add(kBag);
  const today = calPage("SAT", "TODAY", 1.2, 1.3); const todayG = new THREE.Group(); todayG.add(today); R.add(todayG); w.screen.push({ obj: todayG, shots: [2], ny: 0.12, wNdc: 0.5 });
  const conf = confetti(100, 4); R.add(conf.g);
  w.tools = { rio: [rBag], june: [list], kit: [kBag] };
  lights(R, [6, 14, 10], "#fff0dc", 1.9, "#d8ecff", "#5a5a60", 1.7, 22);
  w.shots = [
    { hero: "kit", act: "jump", rel: { az: [-60, -44], d: [8.4, 7.8], h: [1.0, 1.2], ly: 1.6, sx: 0.3 } },
    { hero: "june", act: "walk", rel: { az: [40, 58], d: [8.4, 7.8], h: [1.6, 1.8], ly: 1.7, sx: -0.3 } },
    { hero: "rio", act: "run", rel: { az: [-10, 6], d: [8.4, 7.6], h: [1.5, 1.9], ly: 2.0, sx: 0.3 } },
  ];
  w.tick = (c) => {
    const t = c.t, b1 = cut(c, 1, 3), b2 = cut(c, 2, 3);
    crowd.forEach((f, i) => { f(t); const ch = w.chars["c" + (i + 1)]; inHand(R, ch, cBags[i], "r", -0.42); });
    ls.tick(t);
    const dO = 0.5 + 0.5 * Math.sin(t * 4.2); doorsL.position.x = -0.6 - 0.95 * dO; doorsR.position.x = 0.6 + 0.95 * dO;
    const p = path([0.4, 0, -7.6], [0.2, 0, 1.4], Math.max(0, t - b2 + 0.1), 3.2); rio.root.position.set(...p.p); rio.root.rotation.y = p.yaw; act(w, "rio", t, "run", "grin"); inHand(R, rio, rBag, "r", -0.45);
    rio.root.visible = rBag.visible = t >= b2;
    const pj = path([-4.6, 0, -6.6], [-1.2, 0, 0.4], Math.max(0, t - b1 + 0.2), 2.0); june.root.position.set(...pj.p); june.root.rotation.y = pj.yaw; act(w, "june", t, "walk", "smile"); inHand(R, june, list, "r", 0.0);
    const un = 0.25 + 0.75 * ease((t - c.at("plan") + 0.1) / 0.7); paper.scale.y = un; paper.position.y = -0.5 * un; lines.forEach((l, i) => { l.visible = -0.08 - i * 0.11 > -un; });
    june.root.visible = list.visible = t >= b1 && t < b2;
    act(w, "kit", t, "jump", "laugh"); inHand(R, kit, kBag, "r", -0.3); kit.root.visible = kBag.visible = t < b1;
    popTo(todayG, t >= b2 ? popAt(t, Math.max(c.at("today"), b2)) * (1 + 0.05 * Math.sin(t * 8)) : 0);
    conf.g.position.set(0.6, 1.4, -6.0); conf.tick(t - Math.max(c.at("Super"), b2));
  };
  return w;
}

// ============================================================ 2. Winners' stage: a gold RECORD trophy, confetti; the small LAST YEAR pile vs this year's tower
export function record(): World {
  const w = newWorld("record", "#2a1f5a", "RECORD");
  const R = w.root;
  R.add(skyDome("#2a1f6a", "#b05ad8"));
  R.add(ground(60, 60, "#3a3360"));
  { const st = blk(14, 0.02, 6, "#5b4bd1", 0, 0.012, -5.5); st.castShadow = false; R.add(st); } R.add(blk(16, 7, 0.4, "#241a4a", 0, 3.5, -8.8));
  for (let x = -7; x <= 7; x += 1.4) R.add(blk(0.1, 7, 0.1, "#4a3a8a", x, 3.5, -8.55));
  // podium blocks 2-1-3
  R.add(blk(1.4, 0.9, 1.2, "#c0c4cc", -1.6, 0.95, -5.2), blk(1.4, 1.4, 1.2, "#f2b632", 0, 1.2, -5.2), blk(1.4, 0.6, 1.2, "#c8814a", 1.6, 0.8, -5.2));
  const spots: THREE.Mesh[] = []; for (const x of [-5, 5]) { const cone = mesh(new THREE.ConeGeometry(1.2, 6, 20, 1, true), new THREE.MeshBasicMaterial({ color: "#fff6c8", transparent: true, opacity: 0.16, depthWrite: false }), x, 3.5, -6.5); cone.userData.noOcc = true; R.add(cone); spots.push(cone); }
  const ls = lightString(30, -6.5, 6.5, 6.4, -8.5); R.add(ls.g);
  const conf = confetti(130, 7); R.add(conf.g); const conf2 = confetti(110, 17, ["#ffd23f", "#ffffff", "#ff5d73"]); R.add(conf2.g);
  // this year's tower of bags (grows) and LAST YEAR's smaller pile with its tag
  const tower = new THREE.Group(); tower.position.set(-2.2, 0, -4.0); R.add(tower); const tBags: THREE.Object3D[] = [];
  for (let k = 0; k < 14; k++) { const b = bag(["#ffd23f", "#ff5d73", "#5ad1ff", "#7cff8a"][k % 4], 1.6); b.position.set((k % 2) * 0.55 - 0.27, Math.floor(k / 2) * 0.6, (k % 3) * 0.05); b.rotation.y = (k % 3) * 0.3; tower.add(b); tBags.push(b); }
  const lastY = new THREE.Group(); R.add(lastY); for (let k = 0; k < 6; k++) { const b = bag("#6a6f7a", 1.6); b.position.set((k % 2) * 0.55 - 0.27, Math.floor(k / 2) * 0.6 - 1.1, 0); lastY.add(b); } lastY.userData.w0 = 1.6; w.screen.push({ obj: lastY, shots: [1], ny: -0.1, wNdc: 0.56 });
  const ly = tag("LAST YEAR\n159M", 1.6, 0.8); ly.position.set(0, 1.15, 0.2); lastY.add(ly); w.signs.push(ly);
  const dropB = bag("#ffd23f", 1.6); R.add(dropB);
  // hero 1: Ade walks up to the podium lifting the gold trophy
  const ade = actor(w, "ade", { body: "#1e4fa3", legs: "#1b1b24", skin: "#a8683a", hat: "hair", hair: "#111", beard: "goatee" }, [0, 0, -3.6]);
  const cup = trophy(1.0); R.add(cup);
  // hero 2: Tess clicks a tally counter beside the two piles
  const tess = actor(w, "tess", { body: "#d13b6f", legs: "#2b3440", skin: "#f6d3b3", hat: "cap", hatColor: "#1e3a8a", hair: "#7a4a20" }, [0.2, 0, -2.6], 0.55);
  const clk = clicker(); R.add(clk);
  const crowd = [walker(w, "r1", FAN("#ffb000", "#c68642", "#111", "cap"), [-6.5, 0, -6.9], [6.5, 0, -7.0], 1.9, 0.1), walker(w, "r2", FAN("#3bd18a", "#ffe0cc", "#c9893a"), [6.5, 0, -7.5], [-6.5, 0, -7.4], 1.9, 0.55),
    walker(w, "r3", FAN("#ff5d73", "#94582f", "#111"), [-6.5, 0, -8.0], [6.5, 0, -7.9], 1.9, 0.8)];
  w.tools = { ade: [cup], tess: [clk] };
  lights(R, [-4, 13, 10], "#fff0e0", 2.0, "#e0d8ff", "#3a3060", 1.8, 18);
  const pl = new THREE.PointLight("#ffe2c0", 18, 10, 1.5); pl.position.set(0, 3, -1.5); R.add(pl);
  w.shots = [
    { hero: "ade", act: "walk_up", rel: { az: [-16, 0], d: [8.4, 7.6], h: [1.5, 1.8], ly: 1.9, sx: -0.3 } },
    { hero: "tess", act: "count", rel: { az: [24, 40], d: [7.2, 6.8], h: [1.5, 1.4], ly: 1.5, sx: 0.3 } },
  ];
  w.tick = (c) => {
    const t = c.t, bt = cut(c, 1, 2); crowd.forEach((f) => f(t)); ls.tick(t);
    spots.forEach((s, i) => { s.rotation.z = Math.sin(t * 1.6 + i * 2) * 0.35; });
    const pa = path([0.2, 0, -4.2], [0.4, 0, 1.2], t, 1.9); ade.root.position.set(...pa.p); ade.root.rotation.y = pa.yaw; act(w, "ade", t, "walk_up", "laugh"); inHand(R, ade, cup, "r", -0.05);
    ade.root.visible = cup.visible = t < bt;
    conf.g.position.set(0, 2.2, -3.2); conf.tick(t - c.at("record") + 0.1);
    conf2.g.position.set(1.2, 1.6, -2.4); conf2.tick(t - c.at("record") - 1.1);
    act(w, "tess", t, "count", "grin"); hold(R, tess, clk, 0.05, 0.3); tess.root.visible = clk.visible = t >= bt;
    const nB = Math.min(tBags.length, 6 + Math.floor(Math.max(0, t - bt) / 0.3)); tBags.forEach((b, i) => { b.visible = i < nB; });
    tower.visible = t >= bt; const dU = ((t - bt) / 0.3) % 1; dropB.visible = t >= bt && nB < tBags.length; dropB.position.set(-2.2, Math.floor(nB / 2) * 0.6 + 2.4 * (1 - dU), -4.0); dropB.rotation.y = t * 3;
    popTo(lastY, t >= bt ? Math.max(0.0001, popAt(t, Math.max(c.at("159"), bt))) : 0);
  };
  return w;
}

// ============================================================ 3. Snowy town square: a giant tear-off calendar sheds pages, six day boxes pop to the Christmas tree
export function countdown(): World {
  const w = newWorld("countdown", "#5a7ab8", "WHY TODAY?");
  const R = w.root;
  R.add(skyDome("#4a6ab8", "#c8d8f0"));
  R.add(ground(80, 80, "#7d8aa3"));
  { const pr = rnd(41); for (let i = 0; i < 26; i++) { const d = new THREE.Mesh(new THREE.CircleGeometry(0.4 + pr() * 0.9, 18), toonMat("#f4f8ff")); d.rotation.x = -Math.PI / 2; d.position.set((pr() - 0.5) * 16, 0.008 + i * 0.0004, -9 + pr() * 11); d.userData.noOcc = true; R.add(d); } }
  for (let x = -8; x <= 8; x += 1.0) for (let z = -8; z <= 3; z += 1.0) if ((x + z) % 2 === 0) { const cb = blk(0.96, 0.01, 0.96, "#6f7b94", x, 0.004, z); cb.castShadow = false; R.add(cb); }
  R.add(blk(6, 7, 1.2, "#b8564a", 3.4, 3.5, -9), blk(6, 6, 1.2, "#4a7a5a", -3.6, 3, -9.4), blk(4, 8, 1.2, "#d8b070", 9, 4, -8.6));
  for (const [x, y] of [[1.6, 2], [5.2, 2], [1.6, 4.6], [-5, 2], [-2.2, 2], [-5, 4.4]]) { const wp = windowPane(1.0, 1.2, "#ffe9a8", "#ffffff"); wp.position.set(x, y, x > 0 ? -8.38 : -8.78); R.add(wp); }
  // the giant tear-off calendar on the red building
  const calBig = calPage("DEC", "19", 2.2, 2.4); calBig.position.set(3.4, 3.0, -8.36); R.add(calBig); w.signs.push(calBig);
  const pages: THREE.Mesh[] = []; for (let i = 0; i < 4; i++) { const pg = calPage("DEC", String(15 + i), 2.2, 2.4); R.add(pg); pages.push(pg); }
  // the Christmas tree (left) with lights that switch on at "Christmas"
  const treeG = new THREE.Group(); treeG.position.set(-2.6, 0, -6.2); R.add(treeG); treeG.add(cyl(0.2, 0.25, 0.6, "#6b4423", 0, 0.3, 0));
  for (const [y, r] of [[1.4, 1.8], [2.8, 1.4], [4.0, 1.0]] as [number, number][]) treeG.add(mesh(new THREE.ConeGeometry(r, 1.9, 18), toonMat("#2f8f4a"), 0, y, 0));
  const tStar = mesh(new THREE.OctahedronGeometry(0.34), toonMat("#ffd23f", { emissive: "#ffc300", emissiveIntensity: 1.2 }), 0, 5.2, 0); treeG.add(tStar);
  const tl: THREE.Mesh[] = []; const lr = rnd(3); for (let i = 0; i < 30; i++) { const y = 0.8 + lr() * 3.6, rr = 1.8 * (1 - (y - 0.4) / 4.6) + 0.05, a = lr() * Math.PI * 2; const col = ["#ff3b3b", "#ffd23f", "#5ad1ff", "#7cff8a"][i % 4]; const l = sph(0.09, toonMat(col, { emissive: col, emissiveIntensity: 0.0 }), Math.cos(a) * rr, y, Math.sin(a) * rr); treeG.add(l); tl.push(l); }
  // six day boxes (Sun..Fri) in a row toward the tree; the sixth is Christmas
  const days = ["SUN", "MON", "TUE", "WED", "THU", "XMAS"], dayB: THREE.Group[] = [], daysG = new THREE.Group(); R.add(daysG); daysG.userData.w0 = 2.5; w.screen.push({ obj: daysG, shots: [1], ny: 0.05, wNdc: 0.78 });
  const xTree = new THREE.Group(); xTree.add(cyl(0.08, 0.1, 0.25, "#6b4423", 0, -0.55, 0)); for (const [y, r] of [[-0.25, 0.55], [0.15, 0.42], [0.5, 0.3]] as [number, number][]) xTree.add(mesh(new THREE.ConeGeometry(r, 0.55, 16), toonMat("#2f8f4a"), 0, y, 0));
  xTree.add(mesh(new THREE.OctahedronGeometry(0.13), toonMat("#ffd23f", { emissive: "#ffc300", emissiveIntensity: 1.2 }), 0, 0.86, 0)); for (let k = 0; k < 8; k++) { const col = ["#ff3b3b", "#ffd23f", "#5ad1ff", "#7cff8a"][k % 4]; xTree.add(sph(0.05, toonMat(col, { emissive: col, emissiveIntensity: 1.4 }), Math.cos(k * 2.4) * (0.4 - k * 0.03), -0.3 + k * 0.1, 0.3)); }
  R.add(xTree); xTree.userData.w0 = 1.1; w.screen.push({ obj: xTree, shots: [0], ny: -0.24, wNdc: 0.42 });
  days.forEach((d, i) => { const g = new THREE.Group(); g.position.set(-0.85 + (i % 3) * 0.85, i < 3 ? 0.45 : -0.45, 0); const col = i === 5 ? "#d62839" : ["#5ad1ff", "#ffd23f", "#7cff8a", "#ff9a3c", "#b38cff"][i];
    g.add(blk(0.7, 0.7, 0.7, col, 0, 0, 0, 0.01)); const lab = textPlane(d, 0.62, 0.3, { bg: "#ffffff", fg: "#1a1a1a", radius: 0.2 }); lab.position.set(0, 0.07, 0.36); g.add(lab); daysG.add(g); dayB.push(g); });
  const sn = snowfall(70, 5, -7, 7, -8, 2); R.add(sn.g);
  const bigQ = new THREE.Group(); bigQ.add(textPlane("?", 1.1, 1.5, { bg: "#ffd23f", fg: "#1a1a1a", radius: 0.3, border: "#1a1a1a" })); R.add(bigQ); w.screen.push({ obj: bigQ, shots: [0], ny: 0.2, wNdc: 0.46 });
  // hero 1: Omar picks up a fallen calendar page
  const omar = actor(w, "omar", { body: "#2f6a4a", legs: "#1b1b24", skin: "#c68642", hat: "cap", hatColor: "#d62839", hair: "#111", glasses: "round" }, [1.4, 0, -4.6], 0.1);
  const oPage = calPage("DEC", "18", 0.5, 0.55); R.add(oPage);
  // hero 2: Lena places a wrapped box at the end of the row
  const lena = actor(w, "lena", { body: "#7a3bd1", legs: "#2b3440", skin: "#f9d7c0", hat: "hair", hair: "#3a2412" }, [-2.0, 0, -3.0], 0.5);
  const lBox = gift("#ffd23f", "#d62839", 0.7); R.add(lBox);
  const folk = [walker(w, "s1", FAN("#d62839", "#e0ac69", "#111", "cap"), [-7, 0, -6.8], [7, 0, -7.0], 1.9, 0.2), walker(w, "s2", FAN("#2f8fd1", "#94582f", "#111"), [7, 0, -6.2], [-7, 0, -6.4], 1.9, 0.6)];
  w.tools = { omar: [oPage], lena: [lBox] };
  lights(R, [5, 13, 10], "#fff6ec", 1.8, "#e0ecff", "#8a9ab0", 1.7, 18);
  w.shots = [
    { hero: "omar", act: "place", rel: { az: [-2, 14], d: [8.6, 8.0], h: [2.2, 2.4], ly: 1.3, sx: 0.3 } },
    { hero: "lena", act: "pickup", rel: { az: [22, 38], d: [7.6, 7.2], h: [1.0, 1.1], ly: 1.6, sx: -0.3 } },
  ];
  w.tick = (c) => {
    const t = c.t, bt = cut(c, 1, 2); folk.forEach((f) => f(t)); sn.tick(t);
    pages.forEach((pg, i) => { const u = ((t * 0.9 + i / 4) % 1); pg.position.set(3.4 - u * 1.6 + Math.sin(u * 9 + i) * 0.4, 3.0 - u * 2.9, -8.3 + u * 1.6); pg.rotation.set(-u * 1.2, Math.sin(u * 6 + i) * 0.8, u * 2 + i); pg.scale.setScalar(1 - 0.5 * u); });
    act(w, "omar", t, "place", "grin"); omar.root.userData.reachY = 1.0; inHand(R, omar, oPage, "r", -0.3); oPage.rotation.y = omar.root.rotation.y; omar.root.visible = oPage.visible = t < bt;
    popTo(bigQ, t < bt ? popAt(t, c.at("Why")) * (1 + 0.06 * Math.sin(t * 9)) : 0); bigQ.rotation.z = 0.12 * Math.sin(t * 4);
    act(w, "lena", t * 1.35, "pickup", "grin"); hold(R, lena, lBox, 0.28, 0.6); lena.root.visible = lBox.visible = t >= bt;
    const ts = c.at("six"); popTo(daysG, t >= bt && t > ts - 0.05 ? 1 : 0); dayB.forEach((g, i) => { g.scale.setScalar(Math.max(0.001, popAt(t, ts + i * 0.12))); g.rotation.y = 0.25 * Math.sin(t * 2 + i); });
    popTo(xTree, t < bt ? popAt(t, c.at("Christmas")) : 0); xTree.rotation.y = 0.3 * Math.sin(t * 2);
    const on = t > c.at("Christmas") - 0.05; tl.forEach((l, i) => { (l.material as THREE.MeshToonMaterial).emissiveIntensity = on ? (((i + Math.floor(t * 5)) % 3) ? 1.6 : 0.2) : 0; }); tStar.rotation.y = t * 2; tStar.scale.setScalar(on ? 1.3 : 0.8);
  };
  return w;
}

// ============================================================ 4. Wrapping room: the checklist is half ticked, a half-wrapped box, paper rolls out, DECEMBER pops
export function wrap(): World {
  const w = newWorld("wrap", "#c86a3a", "HALF DONE");
  const R = w.root;
  R.add(ground(40, 40, "#8a5a3a"));
  for (let x = -10; x <= 10; x += 0.8) { const s = blk(0.04, 0.012, 20, "#7a4a2e", x, 0.007, 0); s.castShadow = false; R.add(s); }
  R.add(blk(30, 9, 0.4, "#f0a050", 0, 4.5, -6.5), blk(0.4, 9, 20, "#2f4f9a", -7.5, 4.5, 0), blk(0.4, 9, 20, "#e89040", 7.5, 4.5, 0));
  for (let z = -5; z <= 3; z += 2) { R.add(blk(0.1, 0.12, 1.4, "#ffffff", -7.25, 1.6, z), blk(0.1, 0.12, 1.4, "#ffffff", -7.25, 2.6, z)); for (const y of [1.66, 2.66]) R.add(blk(0.4, 0.4, 0.4, ["#ffd23f", "#ff5d73", "#7cff8a"][(z + 5) % 3], -7.0, y + 0.2, z)); }
  { const wp = windowPane(1.6, 1.8, "#bcd8ff", "#ffffff"); wp.position.set(-7.28, 4.6, -1); wp.rotation.y = Math.PI / 2; R.add(wp); }
  // the giant checklist: 6 rows, the first 3 tick on "Half"
  const board = new THREE.Group(); board.position.set(-1.6, 2.2, -6.2); R.add(board); board.add(blk(2.4, 3.2, 0.08, "#ffffff", 0, 0, 0, 0.01)); const hd = plainSign("GIFT LIST", 2.0, 0.42, "#d62839", "#ffffff"); hd.position.set(0, 1.32, 0.05); board.add(hd); w.signs.push(hd);
  const ticks: THREE.Object3D[] = [];
  for (let i = 0; i < 6; i++) { const y = 0.8 - i * 0.42; board.add(blk(0.26, 0.26, 0.03, "#1a1a1a", -0.8, y, 0.05), blk(0.22, 0.22, 0.035, "#ffffff", -0.8, y, 0.055), blk(1.3, 0.07, 0.03, "#8a8f9a", 0.2, y, 0.05));
    if (i < 3) { const tk = new THREE.Group(); const a = blk(0.1, 0.04, 0.04, "#2f9a4a", -0.06, -0.03, 0); a.rotation.z = -0.8; const b = blk(0.24, 0.045, 0.04, "#2f9a4a", 0.05, 0.03, 0); b.rotation.z = 0.9; tk.add(a, b); tk.position.set(-0.8, y, 0.08); board.add(tk); ticks.push(tk); } }
  // half-wrapped pile on the table (right) + paper rolls
  const table = new THREE.Group(); table.position.set(2.4, 0, -4.4); R.add(table); table.add(blk(3.0, 0.1, 1.2, "#c9a46a", 0, 0.9, 0), blk(0.1, 0.9, 1.0, "#8a6a3a", -1.4, 0.45, 0), blk(0.1, 0.9, 1.0, "#8a6a3a", 1.4, 0.45, 0));
  [["#e0453a", -1.0], ["#c8955a", -0.4], ["#2f8fd1", 0.2], ["#c8955a", 0.8]].forEach(([col, x], i) => { const g = col === "#c8955a" ? (() => { const b = new THREE.Group(); b.add(blk(0.5, 0.4, 0.5, "#c8955a", 0, 0.2, 0, 0.01)); return b; })() : gift(col as string, "#ffd23f"); g.position.set(x as number, 0.95, (i % 2) * 0.1); table.add(g); });
  const rolls: THREE.Mesh[] = []; for (const [x, col] of [[-1.3, "#d62839"], [-1.1, "#2f9a4a"], [1.2, "#2f8fd1"]] as [number, string][]) { const r = cyl(0.08, 0.08, 1.0, col, x, 1.4, -0.3, 12); r.rotation.z = Math.PI / 2 - 0.2; table.add(r); rolls.push(r); }
  const bows: THREE.Mesh[] = []; for (let i = 0; i < 5; i++) { const b = sph(0.1, ["#ffd23f", "#ff5d73", "#5ad1ff", "#7cff8a", "#ffffff"][i], 0, 0, 0); R.add(b); bows.push(b); }
  const decG = new THREE.Group(); decG.add(calPage("EARLY", "DECEMBER", 1.5, 1.2, "#2f9a4a")); R.add(decG); w.screen.push({ obj: decG, shots: [1], ny: 0.15, wNdc: 0.52 });
  // hero 1: Nico carries a half-wrapped box toward the lens
  const nico = actor(w, "nico", { body: "#ffb000", legs: "#1b1b24", skin: "#94582f", hat: "hair", hair: "#111", glasses: "shades" }, [0, 0, -4.8]);
  const hg = halfGift(); R.add(hg);
  // hero 2: Ava walks with a paper roll that unrolls behind her
  const ava = actor(w, "ava", { body: "#2f8fd1", legs: "#2b3440", skin: "#e8bf94", hat: "cap", hatColor: "#d62839", hair: "#3a2412" }, [-3, 0, -4]);
  const roll = cyl(0.09, 0.09, 0.7, "#d62839", 0, 0, 0, 12); roll.rotation.z = Math.PI / 2; const rollG = new THREE.Group(); rollG.add(roll); R.add(rollG);
  const strip = blk(0.6, 0.012, 1, "#d62839", 0, 0.01, 0); strip.castShadow = false; R.add(strip);
  const helpers = [walker(w, "h1", FAN("#7cbf4a", "#ffe0cc", "#c9893a"), [-6.5, 0, -5.4], [6.5, 0, -5.6], 1.9, 0.3, "carry"), walker(w, "h2", FAN("#b38cff", "#6a3b25", "#111", "cap"), [6.5, 0, -3.0], [-6.5, 0, -2.8], 1.9, 0.7)];
  const hBox = gift("#7cff8a", "#d62839", 0.8); R.add(hBox);
  w.tools = { nico: [hg], ava: [rollG] };
  lights(R, [3, 12, 9], "#fff0dc", 1.8, "#ffe8d0", "#6a4030", 1.7, 14);
  w.shots = [
    { hero: "nico", act: "carry", rel: { az: [-8, 10], d: [8.4, 7.6], h: [1.5, 1.7], ly: 1.8, sx: 0.3 } },
    { hero: "ava", act: "walk", rel: { az: [44, 60], d: [8.4, 7.8], h: [1.6, 1.8], ly: 1.8, sx: -0.3 } },
  ];
  w.tick = (c) => {
    const t = c.t, bt = cut(c, 1, 2); helpers.forEach((f) => f(t)); hold(R, w.chars.h1, hBox, 0.32, 0.55);
    const tH = c.at("Half"); ticks.forEach((tk, i) => popTo(tk, popAt(t, tH + i * 0.22)));
    rolls.forEach((r, i) => { r.rotation.x = t * (2 + i); });
    bows.forEach((b, i) => { const u = ((t * 0.7 + i / 5) % 1); b.position.set(1.2 + 1.6 * (i / 5) - 0.8, 1.0 + Math.sin(u * Math.PI) * 1.6, -4.0 + u * 0.6); });
    const pn = path([0.2, 0, -5.0], [0.0, 0, 1.0], t, 1.9); nico.root.position.set(...pn.p); nico.root.rotation.y = pn.yaw; act(w, "nico", t, "carry", "shock"); hold(R, nico, hg, 0.42, 0.55);
    nico.root.visible = hg.visible = t < bt;
    const a0: V3 = [-3.6, 0, -4.8], pa = path(a0, [0.6, 0, -0.6], Math.max(0, t - bt + 0.2), 1.9); ava.root.position.set(...pa.p); ava.root.rotation.y = pa.yaw; act(w, "ava", t, "walk", "grin"); inHand(R, ava, rollG, "r", -0.05);
    const dx = pa.p[0] - a0[0], dz = pa.p[2] - a0[2], L = Math.max(0.01, Math.hypot(dx, dz)); strip.scale.z = L; strip.position.set(a0[0] + dx / 2, 0.012, a0[2] + dz / 2); strip.rotation.y = Math.atan2(dx, dz);
    ava.root.visible = rollG.visible = strip.visible = t >= bt;
    popTo(decG, t >= bt ? popAt(t, Math.max(c.at("December"), bt)) : 0);
  };
  return w;
}

// ============================================================ 5. Three places: a store (carry a TV box out), a doorstep (parcels arrive), a couch (tap the phone, parcels fly out)
export function shop(): World {
  const w = newWorld("shop", "#7fc8b8", "46%");
  const R = w.root;
  R.add(skyDome("#7fb8ff", "#e8f4ff"));
  R.add(ground(90, 60, "#b8bec8"));
  // A. the store (x -14): shelves, STORE sign, carts
  const A = -14; R.add(blk(10, 6, 0.4, "#2f8fd1", A, 3, -7.4)); const st = plainSign("STORE", 2.4, 0.7, "#ffffff", "#2f8fd1", false, "#2f8fd1"); st.position.set(A, 3.9, -7.15); R.add(st); w.signs.push(st);
  const shelfCols = ["#ff5d73", "#ffd23f", "#7cff8a", "#5ad1ff", "#b38cff"];
  for (const sx of [-2.0, 2.0]) { const sh = new THREE.Group(); sh.position.set(A + sx, 0, -6.6); R.add(sh); sh.add(blk(3.4, 2.6, 0.6, "#e8e8ee", 0, 1.3, 0, 0.01));
    for (let r = 0; r < 3; r++) { sh.add(blk(3.4, 0.06, 0.7, "#9aa0aa", 0, 0.3 + r * 0.8, 0.05)); for (let k = 0; k < 6; k++) sh.add(blk(0.42, 0.5, 0.4, shelfCols[(r + k + (sx > 0 ? 2 : 0)) % 5], -1.4 + k * 0.56, 0.58 + r * 0.8, 0.22, 0.01)); } }
  const carts = [cart(), cart()]; carts.forEach((c0) => R.add(c0));
  const shoppers = [walker(w, "a1", FAN("#ff9a3c", "#ffe0cc", "#7a4a20"), [A - 2.2, 0, -6], [A - 2.2, 0, 2], 1.9, 0.1), walker(w, "a2", FAN("#3bd18a", "#6a3b25", "#111", "cap"), [A + 2.2, 0, 2], [A + 2.2, 0, -6], 1.9, 0.5)];
  // B. the doorstep (x 0): house front, door, a delivery van
  R.add(blk(8, 5, 0.4, "#f4e2c8", 0, 2.5, -6.4), mesh(new THREE.ConeGeometry(5.6, 2.2, 4), toonMat("#8a3a3a"), 0, 6.1, -7.0));
  const door = blk(1.1, 2.2, 0.1, "#2f6a4a", 0.8, 1.1, -6.15); R.add(door); R.add(blk(2.6, 0.2, 1.4, "#d0c4b0", 0.8, 0.1, -5.5));
  const wreath = mesh(new THREE.TorusGeometry(0.22, 0.07, 8, 16), toonMat("#2f8f4a"), 0.8, 1.7, -6.06); R.add(wreath);
  const van = new THREE.Group(); van.add(blk(1.9, 1.9, 4.0, "#ffffff", 0, 1.2, 0, 0.01), blk(1.92, 0.5, 4.02, "#2f8fd1", 0, 0.7, 0)); for (const [x, z] of [[-0.95, 1.3], [0.95, 1.3], [-0.95, -1.3], [0.95, -1.3]]) { const wl = cyl(0.36, 0.36, 0.22, "#1a1a1e", x, 0.36, z, 16); wl.rotation.z = Math.PI / 2; van.add(wl); } van.rotation.y = Math.PI / 2; R.add(van);
  const drops: THREE.Object3D[] = []; for (let k = 0; k < 4; k++) { const p = parcel(0.45, 0.32, 0.36); R.add(p); drops.push(p); }
  const laptop = bigPhone(); R.add(laptop); w.screen.push({ obj: laptop, shots: [1], ny: 0.3, wNdc: 0.5 });
  const pie = new THREE.Group(); const disc = cyl(0.8, 0.8, 0.12, "#5ad1ff", 0, 0, 0, 32); disc.rotation.x = Math.PI / 2; pie.add(disc);
  const slice = mesh(new THREE.CylinderGeometry(0.82, 0.82, 0.16, 24, 1, false, 0, Math.PI / 2), toonMat("#ffd23f", { emissive: "#ffb000", emissiveIntensity: 0.3 })); slice.rotation.x = Math.PI / 2; slice.position.set(0.08, 0.08, 0.03); pie.add(slice);
  const p25 = textPlane("25%", 0.9, 0.42, { bg: "#1a1a1a", fg: "#ffd23f", radius: 0.3 }); p25.position.set(0, -1.05, 0.1); pie.add(p25); R.add(pie); w.screen.push({ obj: pie, shots: [1], ny: -0.14, wNdc: 0.46 });
  // C. the couch (x 14): living room wall, sofa, lamp; parcels fly out of a giant phone
  const C = 14; R.add(blk(10, 6, 0.4, "#f4e8b0", C, 3, -6.6), blk(10, 0.02, 6, "#5a3a2a", C, 0.012, -3.6));
  { const wp = windowPane(2.2, 1.6, "#ffe9a8", "#ffffff"); wp.position.set(C - 1.6, 2.6, -6.38); R.add(wp); for (const [x, col] of [[C + 1.0, "#ff5d73"], [C + 2.2, "#5ad1ff"]] as [number, string][]) R.add(blk(0.8, 0.6, 0.04, col, x, 2.8, -6.38)); }
  const sofa = new THREE.Group(); sofa.position.set(C - 1.2, 0, -5.4); R.add(sofa); sofa.add(blk(2.4, 0.45, 0.9, "#2f4f8a", 0, 0.25, 0, 0.01), blk(2.4, 0.6, 0.2, "#2f4f8a", 0, 0.7, -0.38), blk(0.2, 0.6, 0.9, "#2f4f8a", -1.2, 0.45, 0), blk(0.2, 0.6, 0.9, "#2f4f8a", 1.2, 0.45, 0));
  R.add(cyl(0.04, 0.04, 1.6, "#333", C + 2.4, 0.8, -5.6), cyl(0.3, 0.2, 0.4, "#ffe9a0", C + 2.4, 1.7, -5.6));
  const fly: THREE.Object3D[] = []; for (let k = 0; k < 6; k++) { const p = parcel(0.4, 0.3, 0.34, ["#c8955a", "#d8a56a"][k % 2]); R.add(p); fly.push(p); }
  const stack: THREE.Object3D[] = []; for (let k = 0; k < 8; k++) { const p = parcel(0.5, 0.36, 0.4); p.position.set(C + 1.6 + (k % 2) * 0.55, Math.floor(k / 2) * 0.37, -4.6); p.rotation.y = (k % 3) * 0.2; R.add(p); stack.push(p); }
  // heroes: Mo carries a TV box out of the store; Ivy picks up a parcel at her door; Sol taps his phone by the couch
  const mo = actor(w, "mo", { body: "#d62839", legs: "#1b1b24", skin: "#d9a066", hat: "cap", hatColor: "#1e3a8a", hair: "#111" }, [A, 0, -5]);
  const box = tvBox(); R.add(box);
  const ivy = actor(w, "ivy", { body: "#2f9a6a", legs: "#2b3440", skin: "#ffe0cc", hat: "hair", hair: "#e0b040" }, [0.8, 0, -4.6], 0.2);
  const iPar = parcel(0.5, 0.36, 0.4); R.add(iPar);
  const sol = actor(w, "sol", { body: "#ffb000", legs: "#2b3440", skin: "#8d5524", hat: "hair", hair: "#111", glasses: "round" }, [C - 0.4, 0, -3.6], -0.25);
  const ph = phone(); R.add(ph);
  const bigP = bigPhone(); R.add(bigP); w.screen.push({ obj: bigP, shots: [2], ny: 0.1, wNdc: 0.34 });
  w.tools = { mo: [box], ivy: [iPar], sol: [ph] };
  lights(R, [4, 14, 10], "#fff4e4", 1.9, "#e8f4ff", "#7a7a80", 1.7, 30);
  w.shots = [
    { hero: "mo", act: "carry", rel: { az: [-8, 8], d: [8.4, 7.6], h: [1.6, 1.8], ly: 1.8, sx: -0.3 } },
    { hero: "ivy", act: "pickup", rel: { az: [28, 44], d: [8.2, 7.6], h: [1.5, 1.7], ly: 1.5, sx: 0.3 } },
    { hero: "sol", act: "count", rel: { az: [-42, -26], d: [7.6, 7.0], h: [3.6, 3.2], ly: 1.0, sx: -0.3 } },
  ];
  w.tick = (c) => {
    const t = c.t, b1 = cut(c, 1, 3), b2 = cut(c, 2, 3);
    shoppers.forEach((f, i) => { f(t); const ch = w.chars["a" + (i + 1)]; const fw = new THREE.Vector3(Math.sin(ch.root.rotation.y), 0, Math.cos(ch.root.rotation.y)); carts[i].position.copy(ch.root.position).addScaledVector(fw, 0.75); carts[i].rotation.y = ch.root.rotation.y + Math.PI; });
    const pm = path([A + 0.2, 0, -5.6], [A, 0, 1.0], t, 1.9); mo.root.position.set(...pm.p); mo.root.rotation.y = pm.yaw; act(w, "mo", t, "carry", "effort"); hold(R, mo, box, 0.62, 0.55);
    mo.root.visible = box.visible = t < b1; carts.forEach((c0) => { c0.visible = t < b1; });
    popTo(st, 1); st.scale.setScalar(1 + 0.08 * popAt(t, c.at("stores")) * Math.max(0, 1 - (t - c.at("stores")) * 2));
    // the van pulls up and away; parcels hop onto the doorstep
    van.visible = false;
    drops.forEach((p, k) => { const u = clamp01((t - b1 - 0.2 - k * 0.3) / 0.4); p.visible = t >= b1 && t < b2 && u > 0; p.position.set(0.8 - 1.6 + k * 0.35 + 1.0 * u, 0.2 + Math.sin(u * Math.PI) * 1.0, -5.2 + (1 - u) * 1.2); p.rotation.y = k + u * 3; });
    act(w, "ivy", t * 1.35, "pickup", "grin"); hold(R, ivy, iPar, 0.36, 0.6); ivy.root.visible = iPar.visible = t >= b1 && t < b2;
    popTo(laptop, t >= b1 && t < b2 ? popAt(t, Math.max(c.at("online"), b1)) : 0);
    popTo(pie, t >= b1 && t < b2 ? popAt(t, Math.max(c.at("25"), b1)) : 0); pie.rotation.z = 0.08 * Math.sin(t * 3);
    act(w, "sol", t, "count", "grin"); hold(R, sol, ph, 0.05, 0.3); sol.root.visible = ph.visible = t >= b2;
    popTo(bigP, t >= b2 ? popAt(t, Math.max(c.at("tap"), b2)) : 0);
    fly.forEach((p, k) => { const u = ((t - b2) * 1.1 + k / 6) % 1; p.visible = t >= b2; p.position.set(C - 0.6 + u * 2.4, 1.6 + Math.sin(u * Math.PI) * 1.4, -3.6 - u * 1.0); p.rotation.set(u * 5, u * 3, 0); });
    const nS = Math.min(stack.length, 2 + Math.floor(Math.max(0, t - b2) / 0.3)); stack.forEach((p, i) => { p.visible = t >= b2 && i < nS; });
    door.rotation.y = 0; wreath.rotation.z = Math.sin(t * 3) * 0.1;
  };
  return w;
}

// ============================================================ 6. Santa's workshop (elves place toys on a belt, the months flip) vs a packed parking lot (one Saturday)
export function pole(): World {
  const w = newWorld("pole", "#9fc8e8", "SANTA");
  const R = w.root;
  R.add(skyDome("#7fb0e0", "#f0f6ff"));
  // A. the workshop (x -14): snow, red barn, SANTA'S WORKSHOP sign, belt of toys, a month calendar flipping
  const A = -14; R.add(ground(40, 40, "#f4f8ff", A, 0));
  R.add(blk(10, 6, 0.6, "#2f7a4a", A, 3, -7.4), blk(10, 0.4, 0.7, "#c0283a", A, 6.0, -7.4), mesh(new THREE.ConeGeometry(7.2, 2.4, 4), toonMat("#ffffff"), A, 7.2, -7.6));
  for (let x = -4.5; x <= 4.5; x += 0.9) R.add(blk(0.06, 6, 0.05, "#23603a", A + x, 3, -7.08));
  const ws = plainSign("SANTA'S\nWORKSHOP", 3.0, 1.2, "#ffffff", "#c0283a", false, "#2f8f4a"); ws.position.set(A, 3.2, -7.0); R.add(ws); w.signs.push(ws);
  for (const x of [-3.8, 3.8]) { R.add(cyl(0.12, 0.12, 3.2, "#ffffff", A + x, 1.6, -5.8)); for (let k = 0; k < 6; k++) { const s = cyl(0.125, 0.125, 0.18, "#d62839", A + x, 0.3 + k * 0.5, -5.8); s.rotation.z = 0.5; R.add(s); } }
  const belt = blk(5.0, 0.12, 0.8, "#3a3a44", A + 0.6, 0.85, -4.6); R.add(belt, blk(0.1, 0.85, 0.7, "#8a8f9a", A - 1.8, 0.42, -4.6), blk(0.1, 0.85, 0.7, "#8a8f9a", A + 3.0, 0.42, -4.6));
  const toys: THREE.Object3D[] = []; for (let k = 0; k < 6; k++) { const g = k % 3 === 0 ? gift("#ff5d73", "#ffd23f", 0.6) : k % 3 === 1 ? (() => { const b = new THREE.Group(); b.add(sph(0.2, "#c8814a", 0, 0.2, 0), sph(0.14, "#c8814a", 0, 0.48, 0), sph(0.05, "#c8814a", -0.1, 0.6, 0), sph(0.05, "#c8814a", 0.1, 0.6, 0)); return b; })() : (() => { const b = new THREE.Group(); b.add(blk(0.44, 0.16, 0.24, "#2f8fd1", 0, 0.14, 0, 0.01), blk(0.24, 0.12, 0.22, "#7fd4ff", -0.04, 0.27, 0)); return b; })(); R.add(g); toys.push(g); }
  const months = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"].map((m) => { const p = calPage("MONTH", m, 1.1, 1.1, "#2f8f4a"); p.position.set(A + 3.0, 2.4, -7.0); R.add(p); return p; });
  const snA = snowfall(50, 9, A - 6, A + 6, -7, 2); R.add(snA.g);
  const pip = actor(w, "pip", { body: "#2f9a4a", legs: "#c0283a", skin: "#f1c9a5", hat: "cap", hatColor: "#c0283a", hair: "#7a4a20" }, [A + 0.3, 0, -3.3], -0.68, 0.85);
  const pToy = gift("#ffd23f", "#2f8fd1", 0.55); R.add(pToy);
  const elves = [walker(w, "e1", { body: "#2f9a4a", legs: "#c0283a", skin: "#c68642", hat: "cap", hatColor: "#c0283a", hair: "#111" }, [A - 5, 0, -6.2], [A + 5, 0, -6.2], 1.9, 0.2, "carry"),
    walker(w, "e2", { body: "#2f9a4a", legs: "#c0283a", skin: "#6a3b25", hat: "cap", hatColor: "#ffffff", hair: "#111" }, [A + 5, 0, -5.6], [A - 5, 0, -5.6], 1.9, 0.6, "carry")];
  const eGifts = elves.map((_, i) => { const g = gift(i ? "#7cff8a" : "#ff5d73", "#ffffff", 0.7); R.add(g); return g; });
  // B. the parking lot (x 14): rows of cars, a mall behind, lines
  const B = 14; R.add(ground(40, 40, "#5a5f68", B, 0)); R.add(blk(14, 5, 0.6, "#4a3f6a", B, 2.5, -10), blk(14, 0.4, 0.8, "#d62839", B, 5.2, -10));
  for (let x = -6; x <= 6; x += 2.2) for (const z of [-6.5, -2.0]) { const l = blk(0.1, 0.01, 4.2, "#ffffff", B + x - 1.1, 0.006, z); l.castShadow = false; R.add(l); }
  const carCols = ["#d62839", "#2f8fd1", "#ffd23f", "#f4f6fa", "#2f9a4a", "#1a1a2a", "#ff9a3c", "#b38cff"];
  const cars: THREE.Group[] = []; let ci = 0; for (const x of [-6.6, -4.4, -2.2, 2.2, 4.4, 6.6]) for (const z of [-6.5, -2.0]) { if (x === 4.4 && z === -2.0) continue; const c0 = car(carCols[ci++ % carCols.length]); c0.position.set(B + x, 0, z); c0.rotation.y = z < -4 ? 0 : Math.PI; R.add(c0); cars.push(c0); }
  const backer = car("#3bd1b0"); R.add(backer);
  const satG = new THREE.Group(); satG.add(calPage("ONE", "SAT", 1.0, 1.1)); R.add(satG); w.screen.push({ obj: satG, shots: [1], ny: 0.16, wNdc: 0.36 });
  const rae = actor(w, "rae", { body: "#ff9a3c", legs: "#1b1b24", skin: "#c68642", hat: "hair", hair: "#2a1a10", beard: "stubble" }, [B, 0, -8]);
  const keys = new THREE.Group(); keys.add(mesh(new THREE.TorusGeometry(0.05, 0.012, 6, 12), toonMat("#c8ccd4")), blk(0.05, 0.12, 0.02, "#1a1a1a", 0, -0.1, 0)); R.add(keys);
  const lotWalk = [walker(w, "l1", FAN("#5ad1ff", "#ffe0cc", "#7a4a20"), [B - 6, 0, -9.0], [B + 6, 0, -9.1], 1.9, 0.3), walker(w, "l2", FAN("#ff5d73", "#94582f", "#111", "cap"), [B + 6, 0, -8.4], [B - 6, 0, -8.4], 1.9, 0.7)];
  w.tools = { pip: [pToy], rae: [keys] };
  lights(R, [2, 14, 10], "#fff6ec", 1.9, "#e8f0ff", "#7a7a88", 1.7, 32);
  w.shots = [
    { hero: "pip", act: "place", rel: { az: [-46, -32], d: [8.0, 7.4], h: [1.5, 1.7], ly: 1.4, sx: 0.18 } },
    { hero: "rae", act: "run", rel: { az: [-4, 8], d: [10.5, 6.8], h: [1.8, 1.7], ly: 1.9, sx: -0.3 } },
  ];
  w.tick = (c) => {
    const t = c.t, bt = cut(c, 1, 2); snA.tick(t);
    elves.forEach((f, i) => { f(t); hold(R, w.chars["e" + (i + 1)], eGifts[i], 0.28, 0.55); eGifts[i].visible = t < bt; });
    toys.forEach((g, k) => { const u = ((t * 0.45 + k / 6) % 1); g.position.set(A - 1.6 + u * 4.4, 0.91, -4.6); g.visible = t < bt; });
    const mi = Math.min(11, Math.floor(clamp01((t - c.at("get") + 0.1) / 0.8) * 11.99)); months.forEach((p, i) => { p.visible = i === mi; });
    act(w, "pip", t, "place", "grin"); pip.root.userData.reachY = 0.95; inHand(R, pip, pToy, "r", -0.3); pip.root.visible = pToy.visible = t < bt;
    lotWalk.forEach((f) => f(t));
    const pr = path([B + 0.2, 0, -8.6], [B + 0.0, 0, 1.4], Math.max(0, t - bt + 0.2), 3.2); rae.root.position.set(...pr.p); rae.root.rotation.y = pr.yaw; act(w, "rae", t, "run", "shock"); inHand(R, rae, keys, "r", -0.08);
    rae.root.visible = keys.visible = t >= bt;
    const bu = clamp01((t - bt - 0.3) / 1.4); backer.position.set(B + 4.4, 0, -2.0 + 2.6 * ease(bu)); backer.rotation.y = Math.PI + 0.5 * ease(bu); backer.visible = t >= bt;
    cars.forEach((c0, i) => { c0.position.y = (i % 3 === Math.floor(t * 3) % 3) ? 0.05 * Math.abs(Math.sin(t * 18)) : 0; });
    popTo(satG, t >= bt ? popAt(t, Math.max(c.at("Saturday"), bt)) : 0);
  };
  return w;
}

// ============================================================ 7. Downtown at dusk: the money mountain grows, a HOLIDAY FORECAST board, HAPPY SHOPPING and confetti
export function trillion(): World {
  const w = newWorld("trillion", "#2a1d4a", "$1 TRILLION");
  const R = w.root;
  R.add(skyDome("#24185a", "#ff8a5a"));
  R.add(ground(80, 80, "#4a4460"));
  const bld: [number, number, number, string][] = [[-7, 9, -12, "#3a3070"], [-3.5, 12, -13, "#4a3a8a"], [0.5, 8, -12.5, "#5a3a7a"], [4, 11, -13, "#3a4a8a"], [7.5, 7, -12, "#4a3070"]];
  for (const [x, h, z, col] of bld) { R.add(blk(3.2, h, 3, col, x, h / 2, z)); for (let y = 1.5; y < h - 1; y += 1.4) for (const dx of [-0.8, 0, 0.8]) R.add(sph(0.12, toonMat("#ffe9a0", { emissive: "#ffd070", emissiveIntensity: 1.0 }), x + dx, y, z + 1.52)); }
  const ls = lightString(30, -6, 6, 5.0, -8); R.add(ls.g); R.add(cyl(0.08, 0.08, 5, "#2a2a3a", -6, 2.5, -8), cyl(0.08, 0.08, 5, "#2a2a3a", 6, 2.5, -8));
  // the money mountain (grows on "trillion") with bills raining down on it
  const pile = cashPile(110, 13, 2.6, 2.4); const mount = new THREE.Group(); mount.add(pile.g); mount.position.set(2.6, 0, -5.4); R.add(mount);
  const rain: THREE.Object3D[] = []; const rp: V3[] = []; const rr = rnd(21); for (let i = 0; i < 40; i++) { const b = bill(); R.add(b); rain.push(b); rp.push([0.6 + rr() * 4.4, rr(), -7.4 + rr() * 3.6]); }
  // the forecast board (pops on "forecast")
  const fc = new THREE.Group(); const fTex = canvasTex(512, 400, (g) => { g.fillStyle = "#1e3a8a"; g.beginPath(); g.roundRect(6, 6, 500, 388, 40); g.fill(); g.fillStyle = "#ffffff"; g.textAlign = "center"; g.font = '900 54px "Arial Black", Arial'; g.fillText("HOLIDAY", 256, 70); g.fillText("FORECAST", 256, 130);
    g.fillStyle = "#ffd23f"; g.beginPath(); g.arc(170, 260, 70, 0, Math.PI * 2); g.fill(); for (let k = 0; k < 10; k++) { const a = (k / 10) * Math.PI * 2; g.fillRect(170 + Math.cos(a) * 95 - 8, 260 + Math.sin(a) * 95 - 8, 16, 16); }
    g.fillStyle = "#7cff8a"; g.font = '900 110px "Arial Black", Arial'; g.fillText("$$$", 360, 300); g.strokeStyle = "#ffffff"; g.lineWidth = 10; g.beginPath(); g.roundRect(6, 6, 500, 388, 40); g.stroke(); });
  const fBoard = new THREE.Mesh(new THREE.PlaneGeometry(1.5, 1.17), new THREE.MeshBasicMaterial({ map: fTex })); fc.add(fBoard); fc.userData.w0 = 1.5; R.add(fc); w.screen.push({ obj: fc, shots: [1], ny: 0.3, wNdc: 0.62 });
  const happy = plainSign("HAPPY\nSHOPPING!", 2.6, 1.2, "#ffd23f", "#d62839", false, "#d62839"); const happyG = new THREE.Group(); happyG.add(happy); R.add(happyG); w.screen.push({ obj: happyG, shots: [1], ny: -0.14, wNdc: 0.74 });
  const conf = confetti(140, 23); R.add(conf.g); const conf2 = confetti(120, 29, ["#ffd23f", "#ffffff", "#7cff8a"]); R.add(conf2.g);
  // hero 1: Ben jumps with a fan of bills as the mountain swells
  const ben = actor(w, "ben", { body: "#2f9a4a", legs: "#1b1b24", skin: "#e0ac69", hat: "fedora", hatColor: "#1a1a2a", hair: "#111" }, [0.2, 0, -2.6], 0.4);
  const fan = new THREE.Group(); for (let k = 0; k < 4; k++) { const b = blk(0.34, 0.012, 0.16, "#8fbf7a", 0, 0, 0); b.rotation.y = -0.5 + k * 0.33; b.position.x = k * 0.02; fan.add(b); } R.add(fan);
  // hero 2: Zoe fist-pumps with her gift bag as HAPPY SHOPPING pops
  const zoe = actor(w, "zoe", { body: "#d62839", legs: "#2b3440", skin: "#f6d3b3", hat: "hair", hair: "#1a1a1a", glasses: "shades" }, [-1.0, 0, -1.8], 0.2);
  const zBag = bag("#ffd23f", 0.75); R.add(zBag);
  const city = [walker(w, "t1", FAN("#5ad1ff", "#8d5524", "#111", "cap"), [-7, 0, -7.4], [7, 0, -7.6], 1.9, 0.2), walker(w, "t2", FAN("#ff9a3c", "#ffe0cc", "#c9893a"), [7, 0, -8.2], [-7, 0, -8.0], 1.9, 0.6)];
  const tBags = city.map((_, i) => { const b = bag(i ? "#ff5d73" : "#7cff8a", 0.9); R.add(b); return b; });
  w.tools = { ben: [fan], zoe: [zBag] };
  lights(R, [4, 12, 10], "#ffe6d0", 1.9, "#d8c8ff", "#3a3050", 1.7, 18);
  const pl = new THREE.PointLight("#ffe2c0", 16, 9, 1.5); pl.position.set(-0.4, 2.8, 1.0); R.add(pl);
  w.shots = [
    { hero: "ben", act: "jump", rel: { az: [-14, 4], d: [8.0, 7.4], h: [1.2, 1.4], ly: 2.2, sx: -0.34 } },
    { hero: "zoe", act: "walk_up", rel: { az: [24, 38], d: [7.0, 6.4], h: [1.4, 1.6], ly: 1.7, sx: 0.3 } },
  ];
  w.tick = (c) => {
    const t = c.t, bt = cut(c, 1, 2); ls.tick(t);
    city.forEach((f, i) => { f(t); const ch = w.chars["t" + (i + 1)]; inHand(R, ch, tBags[i], "r", -0.42); ch.root.visible = tBags[i].visible = t >= bt; });
    const g = 0.4 + 0.6 * ease((t - c.at("trillion") + 0.1) / 0.8); mount.scale.setScalar(g * (1 + 0.02 * Math.sin(t * 6)));
    const tT = c.at("trillion"); rain.forEach((b, i) => { const p = rp[i], u = (t - tT) * 0.4 + p[1]; b.visible = t > tT - 0.1 + p[1] * 0.3; b.position.set(p[0] + Math.sin(t * 2 + i) * 0.3, 6.5 - ((u * 6.5) % 6.5), p[2]); b.rotation.set(t * 3 + i, t * 2, i); });
    act(w, "ben", t, "jump", "laugh"); inHand(R, ben, fan, "r", -0.04); ben.root.visible = fan.visible = t < bt;
    popTo(fc, t >= bt ? popAt(t, Math.max(c.at("forecast"), bt)) * (1 + 0.04 * Math.sin(t * 6)) : 0);
    const pz = path([-1.4, 0, -4.4], [-0.6, 0, 1.2], Math.max(0, t - bt + 0.1), 1.9); zoe.root.position.set(...pz.p); zoe.root.rotation.y = pz.yaw; act(w, "zoe", t, "walk_up", "laugh"); inHand(R, zoe, zBag, "r", -0.05); zoe.root.visible = zBag.visible = t >= bt;
    popTo(happyG, t >= bt ? popAt(t, Math.max(c.at("Happy"), bt)) * (1 + 0.04 * Math.sin(t * 7)) : 0); happyG.rotation.z = 0.05 * Math.sin(t * 3);
    conf.g.position.set(-3.2, 0.8, -6.0); conf.tick(t - Math.max(c.at("Happy"), bt)); conf2.g.position.set(2.6, 0.8, -6.4); conf2.tick(t - Math.max(c.at("Happy"), bt) - 0.8);
  };
  return w;
}

export const WORLDS: (() => World)[] = [mall, record, countdown, wrap, shop, pole, trillion];
export const WORLD_NAMES = ["mall", "record", "countdown", "wrap", "shop", "pole", "trillion"];
