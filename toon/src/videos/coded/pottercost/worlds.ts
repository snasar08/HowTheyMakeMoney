// Coded reel 302 "Potter cost": 7 hand-made worlds, one per spoken line (shot list: shots.json next to this file).
// Every hero does a real action (no pose in more than 2 shots), everything a line names pops in as a 3D thing on its word.
// Brand names only as plain lettering (no logos, posters, characters or costumes from the books or films).
import * as THREE from "three";
import { makeChar, type Char, type Look, type Pose, type Expr } from "../../afterhour/char";
import { toonMat, canvasTex } from "../../afterhour/common";
import { blk, cyl, sph, mesh, ground, textPlane, cashPile, skyDome, windowPane, type V3 } from "../ups/kit";

export type Ctx = { t: number; pop: (key: string, lead?: number) => number; at: (key: string) => number; dur: number };
export type Cam = { p: V3; l: V3; fov?: number };
export type Rel = { az: [number, number]; d: [number, number]; h: [number, number]; ly?: number; off?: V3; fov?: number; sx?: number };
export type Shot = { cam?: (u: number) => Cam; rel?: Rel; hero: string; act: string };
export type ScreenPop = { obj: THREE.Object3D; shots: number[]; ny: number; wNdc: number; nx?: number };
export type World = { screen: ScreenPop[]; name: string; root: THREE.Group; bg: string; shots: Shot[]; chars: Record<string, Char>; pose: Record<string, Pose>;
  tick: (c: Ctx) => void; signs: THREE.Object3D[]; tools: Record<string, THREE.Object3D[]>; ground: number; label: string };

/** shots per spoken line (the reel's shot table and pipeline/coded_reel.py read the same numbers from shots.json) */
export const SHOTS_PER_LINE = [3, 2, 2, 3, 2, 3, 2];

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

// ---------------------------------------------------------------- shared props for this reel
/** a cinema ticket: a coloured slip with a stub line and the film name in plain letters */
const ticket = (name: string, bg: string, fg: string, w = 0.34) => {
  const g = new THREE.Group();
  const tex = canvasTex(512, 256, (c) => { c.fillStyle = bg; c.beginPath(); c.roundRect(6, 6, 500, 244, 30); c.fill(); c.strokeStyle = fg; c.setLineDash([14, 10]); c.lineWidth = 8; c.beginPath(); c.moveTo(380, 16); c.lineTo(380, 240); c.stroke();
    c.setLineDash([]); c.fillStyle = fg; c.textAlign = "center"; c.textBaseline = "middle"; c.font = `900 ${name.length > 6 ? 58 : 80}px "Arial Black", Arial, sans-serif`; c.fillText(name, 190, 110); c.font = "700 40px Arial, sans-serif"; c.fillText("ADMIT ONE", 190, 190); });
  const m = new THREE.Mesh(new THREE.BoxGeometry(w, w * 0.5, 0.012), [toonMat(bg), toonMat(bg), toonMat(bg), toonMat(bg), toonMat("#ffffff", { map: tex }), toonMat("#ffffff", { map: tex })]);
  m.position.y = w * 0.25; m.castShadow = true; g.add(m); return g;
};
/** a film reel: two discs with holes, a hub and the title on the side */
const filmReel = (r: number, col: string, name?: string) => {
  const g = new THREE.Group();
  for (const z of [-r * 0.12, r * 0.12]) { const d = cyl(r, r, r * 0.04, col, 0, 0, z, 32); d.rotation.x = Math.PI / 2; g.add(d); for (let k = 0; k < 5; k++) { const a = (k / 5) * Math.PI * 2; const ho = cyl(r * 0.2, r * 0.2, r * 0.05, "#1a1a22", Math.cos(a) * r * 0.55, Math.sin(a) * r * 0.55, z, 16); ho.rotation.x = Math.PI / 2; g.add(ho); } }
  const film = cyl(r * 0.8, r * 0.8, r * 0.22, "#2b2420", 0, 0, 0, 32); film.rotation.x = Math.PI / 2; g.add(film);
  const hub = cyl(r * 0.16, r * 0.16, r * 0.3, "#d8d8d8", 0, 0, 0, 16); hub.rotation.x = Math.PI / 2; g.add(hub);
  if (name) { const t = textPlane(name, r * 1.3, r * 0.42, { bg: "#ffffff", fg: "#1a1a1a", radius: 0.3 }); t.position.set(0, -r * 0.05, r * 0.14); g.add(t); }
  return g;
};
/** a cash brick (banded stack of bills) */
const cash = (s = 1) => { const g = new THREE.Group(); g.add(blk(0.62 * s, 0.16 * s, 0.3 * s, "#6cc067", 0, 0.08 * s, 0, 0.01)); g.add(blk(0.14 * s, 0.17 * s, 0.31 * s, "#f2e6b8", 0, 0.08 * s, 0)); return g; };
/** a chasing marquee bulb row */
const bulbs = (n: number, w: number, y: number, z: number, col = "#ffe7a0") => {
  const g = new THREE.Group(), list: THREE.Mesh[] = [];
  for (let i = 0; i < n; i++) { const b = sph(0.09, toonMat(col, { emissive: col, emissiveIntensity: 1.4 }), -w / 2 + (i * w) / (n - 1), y, z); g.add(b); list.push(b); }
  return { g, tick: (t: number) => list.forEach((b, i) => { const on = ((i + Math.floor(t * 8)) % 3) !== 0; (b.material as THREE.MeshToonMaterial).emissiveIntensity = on ? 1.6 : 0.1; }) };
};
/** confetti burst: pieces fly up from `at` when k > 0 (k = seconds since the burst) */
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


// ---------------------------------------------------------------- props for this reel
/** a night-sky picture with a generic castle silhouette (towers, cone roofs, lit windows): what the show's screens show */
let CT: THREE.Texture | null = null;
const castleTex = () => (CT ??= canvasTex(512, 320, (g) => {
  const gr = g.createLinearGradient(0, 0, 0, 320); gr.addColorStop(0, "#4a5fc8"); gr.addColorStop(1, "#e7a2d8"); g.fillStyle = gr; g.fillRect(0, 0, 512, 320);
  g.fillStyle = "#fff6c8"; g.beginPath(); g.arc(410, 70, 34, 0, Math.PI * 2); g.fill();
  const r = rnd(5); for (let i = 0; i < 40; i++) { g.fillRect(r() * 512, r() * 180, 2, 2); }
  g.fillStyle = "#3a3270"; g.fillRect(0, 260, 512, 60);
  const tower = (x: number, w: number, h: number) => { g.fillRect(x - w / 2, 300 - h, w, h); g.beginPath(); g.moveTo(x - w / 2 - 8, 300 - h); g.lineTo(x, 300 - h - w * 1.3); g.lineTo(x + w / 2 + 8, 300 - h); g.fill(); };
  g.fillRect(120, 200, 280, 100); tower(130, 40, 150); tower(220, 50, 190); tower(320, 46, 170); tower(395, 36, 130);
  g.fillStyle = "#ffd76a"; for (const [x, y] of [[214, 150], [228, 150], [314, 170], [140, 200], [200, 240], [260, 240], [330, 230], [390, 210]]) g.fillRect(x, y, 7, 11);
}));
/** a flat TV: dark bezel and the castle picture (on = 0..1 brightens it) */
const tv = (w: number) => {
  const g = new THREE.Group(), h = w * 0.6;
  g.add(blk(w + 0.12, h + 0.12, 0.1, "#15151c", 0, h / 2 + 0.06, 0, 0.01));
  const scr = new THREE.Mesh(new THREE.PlaneGeometry(w, h), new THREE.MeshBasicMaterial({ map: castleTex(), color: "#222233" })); scr.position.set(0, h / 2 + 0.06, 0.056); g.add(scr);
  g.userData.scr = scr; g.userData.w0 = w + 0.12; return g;
};
const tvOn = (g: THREE.Object3D, k: number) => { const m = (g.userData.scr as THREE.Mesh).material as THREE.MeshBasicMaterial; m.color.setScalar(0.04 + 0.96 * clamp01(k)); };
const bill = () => { const b = blk(0.36, 0.012, 0.18, "#8fbf7a"); b.castShadow = false; return b; };
/** a clapperboard: slate + a striped arm that claps (arm group rotation.z) */
const clapper = (s = 1) => {
  const g = new THREE.Group(); g.add(blk(1.0 * s, 0.72 * s, 0.06 * s, "#1c1c22", 0, 0.36 * s, 0, 0.01));
  const stripes = canvasTex(256, 48, (c) => { for (let i = 0; i < 8; i++) { c.fillStyle = i % 2 ? "#ffffff" : "#1c1c22"; c.beginPath(); c.moveTo(i * 36, 0); c.lineTo(i * 36 + 30, 0); c.lineTo(i * 36 + 12, 48); c.lineTo(i * 36 - 18, 48); c.fill(); } });
  const arm = new THREE.Group(); arm.position.set(-0.5 * s, 0.74 * s, 0); g.add(arm);
  const a = new THREE.Mesh(new THREE.BoxGeometry(1.0 * s, 0.14 * s, 0.07 * s), toonMat("#ffffff", { map: stripes })); a.position.set(0.5 * s, 0.07 * s, 0); arm.add(a);
  const lines = canvasTex(256, 180, (c) => { c.fillStyle = "#1c1c22"; c.fillRect(0, 0, 256, 180); c.strokeStyle = "#ffffff"; c.lineWidth = 4; for (const y of [60, 120]) { c.beginPath(); c.moveTo(10, y); c.lineTo(246, y); c.stroke(); } c.beginPath(); c.moveTo(128, 60); c.lineTo(128, 180); c.stroke(); });
  const face = new THREE.Mesh(new THREE.PlaneGeometry(0.96 * s, 0.6 * s), toonMat("#ffffff", { map: lines })); face.position.set(0, 0.34 * s, 0.032 * s); g.add(face);
  g.userData.arm = arm; return g;
};
const clap = (g: THREE.Object3D, t: number, at: number[]) => { let k = 0.5; for (const a of at) { const d = t - a; if (d > -0.35 && d < 0) k = Math.min(k, 0.5 * (-d / 0.35)); if (d >= 0 && d < 0.08) k = 0; } (g.userData.arm as THREE.Object3D).rotation.z = k; };
/** a wizard hat (generic purple cone with gold stars) */
const wizHat = () => { const g = new THREE.Group(); const brim = cyl(0.5, 0.5, 0.04, "#4b2a8a", 0, 0, 0, 24); const cone = mesh(new THREE.ConeGeometry(0.34, 0.8, 20), toonMat("#5b34a8"), 0, 0.42, 0); cone.rotation.z = 0.18; g.add(brim, cone);
  for (const [x, y] of [[0.12, 0.3], [-0.1, 0.52], [0.05, 0.12]]) g.add(sph(0.045, toonMat("#ffd23f", { emissive: "#ffb300", emissiveIntensity: 0.6 }), x, y, 0.22)); return g; };
const broom = () => { const g = new THREE.Group(); const st = cyl(0.03, 0.03, 1.8, "#8a5a2b", 0, 0, 0, 10); st.rotation.z = Math.PI / 2; g.add(st); const br = mesh(new THREE.ConeGeometry(0.2, 0.55, 14), toonMat("#d9a545"), -1.1, 0, 0); br.rotation.z = -Math.PI / 2; g.add(br); return g; };
/** sparkles: little glowing stars that twinkle along a trail */
const sparkles = (n: number, seed: number, col = "#ffe27a") => { const g = new THREE.Group(), r = rnd(seed), ps: { m: THREE.Mesh; o: V3; s: number }[] = [];
  for (let i = 0; i < n; i++) { const m = sph(0.07, new THREE.MeshBasicMaterial({ color: col }), 0, 0, 0); m.castShadow = false; m.userData.noOcc = true; g.add(m); ps.push({ m, o: [(r() - 0.5) * 2.4, (r() - 0.5) * 1.6, (r() - 0.5) * 0.8], s: r() }); }
  return { g, tick: (t: number) => ps.forEach((p) => { const ph = (t * 1.6 + p.s) % 1; p.m.position.set(p.o[0] - ph * 1.2, p.o[1] + Math.sin(ph * 6 + p.s * 9) * 0.15, p.o[2]); p.m.scale.setScalar(0.4 + 1.4 * Math.sin(ph * Math.PI)); }) }; };
const stoneMat = (c: string) => toonMat(c);
const tag = (text: string, w: number, h: number, bg = "#ffd23f", fg = "#1a1a1a") => plainSign(text, w, h, bg, fg, false, fg);

// ============================================================ 1. Studio backlot at dusk: the HARRY POTTER stage door, money rains, a clapperboard claps, a TV shows the castle
export function backlot(): World {
  const w = newWorld("backlot", "#1d1840", "$25M");
  const R = w.root;
  R.add(skyDome("#2a1f6a", "#ff9a6a"));
  R.add(ground(80, 80, "#3d3f52"));
  for (let z = -6; z <= 6; z += 3) { const s = blk(0.25, 0.01, 1.4, "#e8d36a", -4.5, 0.006, z); s.castShadow = false; R.add(s); }
  // the sound stage: a big beige hangar with a roller door and the show name in plain letters
  R.add(blk(16, 9, 4, "#cdb48a", 0, 4.5, -10.5));
  for (let x = -7; x <= 7; x += 1) R.add(blk(0.08, 9, 0.1, "#b49a70", x, 4.5, -8.45));
  const door = blk(3.6, 3.2, 0.12, "#7d6a52", 0, 1.6, -8.35); R.add(door);
  const name = plainSign("HARRY\nPOTTER", 3.0, 1.4, "#1a1230", "#ffd23f", true, "#ffd23f"); name.position.set(0, 4.3, -8.25); R.add(name); w.signs.push(name);
  const lamps: THREE.Mesh[] = []; for (let i = 0; i < 9; i++) { const l = sph(0.11, toonMat("#ffe7a0", { emissive: "#ffe7a0", emissiveIntensity: 1.4 }), -2 + i * 0.5, 3.45, -8.2); R.add(l); lamps.push(l); }
  // more stages down the lot (left and right), a trailer and light stands
  R.add(blk(10, 7, 6, "#a99bd0", -13, 3.5, -6), blk(10, 7, 6, "#2f8f8a", 13, 3.5, -6), blk(0.3, 7, 30, "#2a7f7a", 9, 3.5, 0));
  const trailer = new THREE.Group(); trailer.position.set(-5.2, 0, -4.5); trailer.rotation.y = 0.5; R.add(trailer); trailer.add(blk(3.2, 1.8, 1.6, "#eef0f4", 0, 1.2, 0, 0.01), blk(0.9, 1.3, 0.05, "#5d6b88", 0.6, 1.05, 0.82));
  for (const x of [-0.6, 0.9]) { trailer.add(cyl(0.3, 0.3, 0.2, "#222", x, 0.3, 0.8)); }
  // money rain from "25" on, all through the line
  const rain: THREE.Object3D[] = []; const rr = rnd(11); const rainP: V3[] = [];
  for (let i = 0; i < 46; i++) { const b = bill(); R.add(b); rain.push(b); rainP.push([(rr() - 0.5) * 8, rr(), -8 + rr() * 6.2]); }
  // the clapperboard on a stand, left of the door: claps on "25", "episode" and "show"
  const clap1 = clapper(1.3); clap1.position.set(-2.6, 1.6, -5.6); clap1.rotation.y = 0.3; R.add(clap1); R.add(cyl(0.05, 0.05, 1.6, "#333", -2.6, 0.8, -5.62));
  // hero 1: Kai runs out of the stage toward the lens with a megaphone
  const kai = actor(w, "kai", { body: "#2b7bd1", legs: "#1b1b24", skin: "#8d5524", hat: "cap", hatColor: "#c8102e", hair: "#111" }, [0, 0, -6]);
  const mega = new THREE.Group(); const cone = mesh(new THREE.CylinderGeometry(0.16, 0.06, 0.4, 16, 1, true), toonMat("#ff6b35"), 0, 0, 0.2); cone.rotation.x = Math.PI / 2; mega.add(cone, cyl(0.03, 0.03, 0.18, "#333", 0, -0.1, 0.05)); R.add(mega);
  // hero 2: Ana carries a film camera across the lot
  const ana = actor(w, "ana", { body: "#2f8f6a", legs: "#2b3440", skin: "#ffe0cc", hat: "hair", hair: "#c9893a", glasses: "shades" }, [-3.5, 0, -4]);
  const camR = new THREE.Group(); camR.add(blk(0.5, 0.36, 0.3, "#202028", 0, 0.18, 0, 0.01)); const lens = cyl(0.1, 0.12, 0.26, "#111", 0, 0.2, 0.26, 16); lens.rotation.x = Math.PI / 2; camR.add(lens);
  for (const z of [-0.08, 0.14]) { const r0 = filmReel(0.13, "#b8bcc6"); r0.rotation.y = Math.PI / 2; r0.position.set(0, 0.5, z); camR.add(r0); } R.add(camR);
  // hero 3: Lu jumps beside the giant TV that lights up with the castle on "Harry"
  const lu = actor(w, "lu", { body: "#d1793b", legs: "#2b3440", skin: "#e0ac69", hat: "hair", hair: "#1a1a1a" }, [1.6, 0, -0.6], -1.0);
  const ltk = new THREE.Group(); ltk.add(blk(0.24, 0.32, 0.02, "#ffffff", 0, 0.16, 0)); ltk.add(blk(0.2, 0.03, 0.025, "#333", 0, 0.24, 0), blk(0.2, 0.03, 0.025, "#333", 0, 0.16, 0)); R.add(ltk);   // a script page
  const bigTv = tv(1.6); w.screen.push({ obj: bigTv, shots: [2], ny: 0.1, wNdc: 0.9 });
  R.add(bigTv);
  const crew = [walker(w, "w1", FAN("#d1b03b", "#c68642", "#111", "cap"), [-7, 0, -7], [6, 0, -7.4], 1.9, 0.0), walker(w, "w2", FAN("#8a3bd1", "#f6d3b3", "#7a4a20"), [7.5, 0, -6.6], [2.6, 0, -6.2], 1.9, 0.4),
    walker(w, "w3", FAN("#3bd18a", "#6a3b25", "#111"), [5, 0, -3], [2, 0, -7.6], 1.9, 0.2)];
  w.tools = { kai: [mega], ana: [camR], lu: [ltk, bigTv] };
  lights(R, [6, 14, 10], "#fff0dc", 1.8, "#c8c4ff", "#40384a", 1.6, 22);
  const doorL = new THREE.PointLight("#ffe2c0", 22, 14, 1.5); doorL.position.set(0.3, 2.6, -4.6); R.add(doorL);
  w.shots = [
    { hero: "kai", act: "run", rel: { az: [-8, 8], d: [8.4, 7.6], h: [1.5, 1.9], ly: 2.3, sx: 0.0 } },
    { hero: "ana", act: "carry", rel: { az: [48, 66], d: [8.0, 7.2], h: [1.6, 1.8], ly: 1.9, sx: -0.34 } },
    { hero: "lu", act: "jump", rel: { az: [-74, -60], d: [8.4, 7.8], h: [0.9, 1.1], ly: 2.3, sx: 0.34 } },
  ];
  w.tick = (c) => {
    const t = c.t, b1 = cut(c, 1, 3), b2 = cut(c, 2, 3); crew.forEach((f) => f(t));
    lamps.forEach((l, i) => { (l.material as THREE.MeshToonMaterial).emissiveIntensity = ((i + Math.floor(t * 7)) % 3) ? 1.6 : 0.1; });
    const t25 = c.at("25"); rain.forEach((b, i) => { const p = rainP[i], u = (t - t25) * 0.35 + p[1]; b.visible = t > t25 - 0.05 + p[1] * 0.3; const y = 7.5 - ((u * 7.5) % 7.5); b.position.set(p[0] + Math.sin(t * 2 + i) * 0.3, y, p[2]); b.rotation.set(t * 3 + i, t * 2, i); });
    clap(clap1, t, [t25, c.at("episode"), c.at("show")]);
    const p = path([0.6, 0, -7.0], [0.3, 0, 1.4], t, 3.2); kai.root.position.set(...p.p); kai.root.rotation.y = p.yaw; act(w, "kai", t, "run", "grin"); inHand(R, kai, mega, "r", -0.02);
    kai.root.visible = mega.visible = t < b1;
    const pa = path([-3.8, 0, -4.4], [1.8, 0, -1.6], Math.max(0, t - b1 + 0.2), 2.0); ana.root.position.set(...pa.p); ana.root.rotation.y = pa.yaw; act(w, "ana", t, "carry", "grin"); hold(R, ana, camR, 0.5, 0.55);
    ana.root.visible = camR.visible = t >= b1 && t < b2;
    act(w, "lu", t, "jump", "laugh"); inHand(R, lu, ltk, "r", -0.05); lu.root.visible = ltk.visible = t >= b2;
    const kt = clamp01((t - Math.max(c.at("Harry"), b2) + 0.05) / 0.32); popTo(bigTv, kt > 0 ? 1 + 2.2 * (kt - 1) ** 3 + 1.2 * (kt - 1) ** 2 : 0); tvOn(bigTv, (t - Math.max(c.at("Harry"), b2) - 0.25) / 0.4);
    door.position.y = 1.6 + 2.6 * ease(t / 0.8);
  };
  return w;
}

// ============================================================ 2. Stone hall: a giant balance scale (POTTER sinks, THRONES rises), a golden throne, the $15M stack
export function thrones(): World {
  const w = newWorld("thrones", "#2a2238", "VS THRONES");
  const R = w.root;
  R.add(ground(40, 40, "#6b6470"));
  for (let x = -12; x <= 12; x += 1.5) for (let z = -10; z <= 6; z += 1.5) if (((x + z) / 1.5) % 2 === 0) { const tl = blk(1.48, 0.01, 1.48, "#7a7380", x, 0.006, z); tl.castShadow = false; R.add(tl); }
  R.add(blk(30, 12, 0.6, stoneMat("#4f4658"), 0, 6, -9));
  for (const x of [-6, -2, 2, 6]) { R.add(blk(0.9, 12, 0.9, stoneMat("#5d5368"), x * 1.6, 6, -8.4)); }
  for (const x of [-4.8, 4.8]) { const wp = windowPane(1.4, 3.0, "#9ec8ff", "#3a3244"); wp.position.set(x, 5.2, -8.65); R.add(wp); }
  const banners: THREE.Object3D[] = []; for (const [x, col] of [[-3.2, "#a3192e"], [3.2, "#1e4fa3"]] as [number, string][]) { const b = blk(1.0, 2.6, 0.04, col, x, 6.0, -8.6); R.add(b); banners.push(b); }
  const torches: THREE.Mesh[] = []; for (const x of [-6.6, -1.6, 1.6, 6.6]) { R.add(cyl(0.06, 0.1, 0.6, "#3a2a1a", x, 3.2, -8.5)); const fl = mesh(new THREE.ConeGeometry(0.16, 0.42, 10), toonMat("#ffb347", { emissive: "#ff8a1f", emissiveIntensity: 1.4 }), x, 3.7, -8.5); R.add(fl); torches.push(fl); }
  const tL = new THREE.PointLight("#ffb060", 18, 16, 1.5); tL.position.set(0, 4, -6.5); R.add(tL); const boL = new THREE.PointLight("#ffe2c0", 24, 6, 1.5); boL.position.set(-2.2, 2.4, -1.6); R.add(boL);
  // the golden throne (right, at the back) under the show name in plain letters
  const throne = new THREE.Group(); throne.position.set(2.8, 0, -6.4); R.add(throne);
  const gold = toonMat("#e6b23a", { emissive: "#b07a10", emissiveIntensity: 0.25 });
  throne.add(blk(1.8, 0.5, 1.2, "#7a1f2e", 0, 0.25, 0), blk(1.4, 0.3, 1.0, gold, 0, 0.65, 0.05), blk(1.5, 2.8, 0.25, gold, 0, 1.9, -0.45), blk(0.25, 0.9, 1.0, gold, -0.75, 1.0, 0.05), blk(0.25, 0.9, 1.0, gold, 0.75, 1.0, 0.05));
  for (const x of [-0.6, 0, 0.6]) throne.add(mesh(new THREE.ConeGeometry(0.14, 0.5, 8), gold, x, 3.55, -0.45));
  const gotSign = plainSign("GAME OF\nTHRONES", 2.4, 1.0, "#1a1420", "#e6b23a", false, "#e6b23a"); gotSign.position.set(-0.9, 2.7, -5.2); gotSign.rotation.y = 0.15; R.add(cyl(0.05, 0.05, 2.2, "#c9a227", -0.9, 1.1, -5.25)); R.add(gotSign); w.signs.push(gotSign);
  // the giant balance scale (left): beam on a post, two pans on chains
  const scale = new THREE.Group(); scale.position.set(-1.6, 0, -4.2); R.add(scale);
  scale.add(cyl(0.6, 0.8, 0.3, "#3a3244", 0, 0.15, 0), cyl(0.09, 0.12, 2.5, "#c9a227", 0, 1.4, 0));
  const beam = new THREE.Group(); beam.position.set(0, 2.6, 0); scale.add(beam); beam.add(blk(3.6, 0.14, 0.14, "#c9a227", 0, 0, 0), sph(0.18, "#c9a227", 0, 0, 0));
  const pans: THREE.Group[] = []; const panNames = ["POTTER", "THRONES"];
  for (const s of [-1, 1]) { const pan = new THREE.Group(); scale.add(pan); for (const a of [0, 2.1, 4.2]) { const ch = cyl(0.015, 0.015, 1.6, "#888", Math.cos(a) * 0.45, 0.8, Math.sin(a) * 0.45, 6); ch.rotation.z = Math.cos(a) * 0.27; ch.rotation.x = -Math.sin(a) * 0.27; pan.add(ch); }
    pan.add(cyl(0.62, 0.5, 0.12, "#c9a227", 0, 0, 0, 24)); const lab = tag(panNames[(s + 1) / 2], 1.0, 0.3, s < 0 ? "#ffd23f" : "#ffffff"); lab.position.set(0, -0.12, 0.66); pan.add(lab); w.signs.push(lab); pans.push(pan); }
  const potStack: THREE.Object3D[] = []; for (let k = 0; k < 8; k++) { const cb = cash(0.75); cb.position.set((k % 2) * 0.5 - 0.25, 0.06 + Math.floor(k / 2) * 0.13, 0); pans[0].add(cb); potStack.push(cb); }
  const thrStack: THREE.Object3D[] = []; for (let k = 0; k < 4; k++) { const cb = cash(0.75); cb.position.set((k % 2) * 0.5 - 0.25, 0.06 + Math.floor(k / 2) * 0.13, 0); pans[1].add(cb); thrStack.push(cb); }
  // hero 1: Bo stacks cash bricks into the POTTER pan from behind the scale
  const bo = actor(w, "bo", { body: "#c8102e", legs: "#1b1b24", skin: "#6a3b25", hat: "hair", hair: "#111", glasses: "round" }, [-2.45, 0, -3.9], 0.2);
  const boBrick = cash(0.75); R.add(boBrick);
  // hero 2: Ida walks from the throne toward the lens with a crown on a cushion; the $15M stack pops beside her
  const ida = actor(w, "ida", { body: "#1e4fa3", legs: "#2b3440", skin: "#f9d7c0", hat: "hair", hair: "#3a2412" }, [2.6, 0, -5]);
  const cushion = new THREE.Group(); cushion.add(blk(0.5, 0.1, 0.4, "#a3192e", 0, 0.05, 0, 0.01)); const cr = new THREE.Group(); cr.position.set(0, 0.1, 0); cushion.add(cr);
  cr.add(cyl(0.14, 0.14, 0.1, gold, 0, 0.05, 0, 16)); for (let k = 0; k < 5; k++) { const a = (k / 5) * Math.PI * 2; cr.add(mesh(new THREE.ConeGeometry(0.035, 0.1, 6), gold, Math.cos(a) * 0.13, 0.14, Math.sin(a) * 0.13)); } R.add(cushion);
  const st15 = new THREE.Group(); for (let k = 0; k < 6; k++) { const cb = cash(1); cb.position.set((k % 2) * 0.64 - 0.32, Math.floor(k / 2) * 0.17, 0); st15.add(cb); } const t15 = tag("$15M", 1.3, 0.5); t15.position.set(0, 0.9, 0.2); st15.add(t15);
  R.add(st15); w.screen.push({ obj: st15, shots: [1], ny: -0.3, wNdc: 0.62, nx: -0.52 });
  const guards = [walker(w, "g1", FAN("#5a5a6a", "#e0ac69", "#111", "cap"), [-7, 0, -7.2], [7, 0, -7.4], 1.9, 0.1), walker(w, "g2", FAN("#7a4a8a", "#94582f", "#111"), [7, 0, -6.8], [-7, 0, -6.9], 1.9, 0.55)];
  w.tools = { bo: [boBrick, pans[0]], ida: [cushion] };
  lights(R, [-5, 13, 10], "#ffe6c8", 1.9, "#d8c8ff", "#3a3040", 1.6, 18);
  w.shots = [
    { hero: "bo", act: "place", rel: { az: [6, 26], d: [7.2, 6.6], h: [1.8, 2.1], ly: 1.9, sx: -0.34 } },
    { hero: "ida", act: "walk", rel: { az: [-14, 4], d: [8.4, 7.6], h: [1.4, 1.6], ly: 2.0, sx: 0.34 } },
  ];
  w.tick = (c) => {
    const t = c.t, bt = cut(c, 1, 2); guards.forEach((f) => f(t));
    torches.forEach((f, i) => f.scale.set(1, 0.85 + 0.25 * Math.abs(Math.sin(t * 9 + i * 2)), 1));
    banners.forEach((b, i) => { b.rotation.y = Math.sin(t * 1.5 + i) * 0.08; });
    // Bo lands a brick every 0.4 s: the POTTER pan fills and sinks, THRONES rises
    act(w, "bo", t, "place", "grin"); bo.root.userData.reachY = 1.0; inHand(R, bo, boBrick, "r", -0.3);
    const nP = Math.min(potStack.length, 2 + Math.floor(t / 0.36)); potStack.forEach((b, i) => { b.visible = i < nP; });
    const tilt = -0.32 * ease((nP - 2) / (potStack.length - 2)) + 0.04 * Math.sin(t * 5) * Math.max(0, 1 - t / 3); beam.rotation.z = -tilt;
    pans.forEach((pan, i) => { const s = i ? 1 : -1, x = Math.cos(tilt) * 1.75 * s, y = 2.6 + Math.sin(-tilt) * 1.75 * s; pan.position.set(x, y - 1.6, 0); });
    bo.root.visible = boBrick.visible = scale.visible = t < bt;
    const pi = path([2.4, 0, -5.4], [1.0, 0, 0.8], Math.max(0, t - bt + 0.3), 1.9); ida.root.position.set(...pi.p); ida.root.rotation.y = pi.yaw; act(w, "ida", t, "walk", "smug"); hold(R, ida, cushion, 0.1, 0.4);
    ida.root.visible = cushion.visible = t >= bt;
    const k15 = clamp01((t - Math.max(c.at("15"), bt) + 0.05) / 0.32); popTo(st15, k15 > 0 ? 1 + 2.2 * (k15 - 1) ** 3 + 1.2 * (k15 - 1) ** 2 : 0);
    st15.rotation.z = 0.05 * Math.sin(t * 3);
  };
  return w;
}

// ============================================================ 3. Edit vault: 8 screens light up one by one, a money mountain grows past $200M
export function vault(): World {
  const w = newWorld("vault", "#3f7f8f", "8 EPISODES");
  const R = w.root;
  R.add(ground(40, 40, "#5f9aa3"));
  R.add(blk(30, 10, 0.4, "#4f97a6", 0, 5, -6.4), blk(0.4, 10, 20, "#4a8d9b", -8, 5, 0), blk(0.4, 10, 20, "#4a8d9b", 8, 5, 0));
  for (let x = -7; x <= 7; x += 1.4) R.add(blk(0.05, 10, 0.05, "#6fb2bf", x, 5, -6.15));
  // the wall of 8 screens (2 rows of 4)
  const screens: THREE.Object3D[] = [];
  for (let k = 0; k < 8; k++) { const s = tv(1.0); s.position.set(-1.65 + (k % 4) * 1.1, k < 4 ? 2.95 : 2.1, -6.1); R.add(s); screens.push(s); }
  // edit desk with keyboard + film strips
  const desk = new THREE.Group(); desk.position.set(-1.2, 0, -1.0); R.add(desk); desk.add(blk(1.6, 0.08, 0.7, "#c9a46a", 0, 0.82, 0), blk(0.08, 0.8, 0.6, "#8a6a3a", -0.7, 0.4, 0), blk(0.08, 0.8, 0.6, "#8a6a3a", 0.7, 0.4, 0));
  // the money mountain (right): grows on "200", with its tag on a post
  const pile = cashPile(70, 9, 1.8, 1.5); const mount = new THREE.Group(); mount.add(pile.g); R.add(mount); pile.g.rotation.x = 0.35;
  const t200 = tag("$200M+", 2.6, 0.85); t200.position.set(0, 2.3, 0.4); mount.add(t200); w.signs.push(t200); mount.userData.w0 = 3.8;
  w.screen.push({ obj: mount, shots: [1], ny: -0.3, wNdc: 0.8 });
  const coins: THREE.Object3D[] = []; for (let k = 0; k < 6; k++) { const cn = cyl(0.12, 0.12, 0.04, toonMat("#ffc93c", { emissive: "#ffb300", emissiveIntensity: 0.3 }), 0, 0, 0, 14); R.add(cn); coins.push(cn); }
  // hero 1: Raf counts the episode money at the desk while the screens light
  const raf = actor(w, "raf", { body: "#ffb000", legs: "#1b1b24", skin: "#c68642", hat: "hair", hair: "#111", glasses: "round" }, [-1.2, 0, -1.6], 0.1);
  const rcash = new THREE.Group(); for (let k = 0; k < 4; k++) rcash.add(blk(0.36, 0.012, 0.18, "#8fbf7a", 0, k * 0.014, 0)); R.add(rcash);
  // hero 2: Meg heaves a sack of coins; coins arc onto the mountain
  const meg = actor(w, "meg", { body: "#d13b6f", legs: "#2b3440", skin: "#f6d3b3", hat: "cap", hatColor: "#1e4fa3", hair: "#7a4a20" }, [0.9, 0, -1.4], 0.45);
  const sack = new THREE.Group(); sack.add(sph(0.26, "#b88a4a", 0, 0.24, 0), cyl(0.07, 0.12, 0.12, "#8a6a3a", 0, 0.5, 0)); const sd = tag("$", 0.18, 0.18, "#ffd23f"); sd.position.set(0, 0.26, 0.26); sack.add(sd); R.add(sack);
  const editor = walker(w, "e1", FAN("#3bd18a", "#a8683a", "#111"), [-6.5, 0, -4.6], [6.5, 0, -4.8], 1.9, 0.3);
  w.tools = { raf: [rcash, desk], meg: [sack] };
  lights(R, [3, 12, 9], "#e8f6ff", 2.2, "#dff4ff", "#5a8a90", 2.1, 16);
  const scrL = new THREE.PointLight("#9fb8ff", 10, 10, 1.6); scrL.position.set(0, 2.6, -4.5); R.add(scrL);
  w.shots = [
    { hero: "raf", act: "count", rel: { az: [-18, -4], d: [7.6, 6.8], h: [1.8, 1.6], ly: 2.1, sx: -0.34 } },
    { hero: "meg", act: "pickup", rel: { az: [14, 32], d: [8.2, 7.6], h: [1.4, 1.6], ly: 1.6, sx: 0.3 } },
  ];
  w.tick = (c) => {
    const t = c.t, bt = cut(c, 1, 2); editor(t);
    const t8 = c.at("Eight"); screens.forEach((s, k) => { const kk = clamp01((t - t8 - k * 0.16) / 0.18); tvOn(s, kk); s.scale.setScalar(1 + 0.12 * Math.sin(Math.PI * kk)); });
    act(w, "raf", t, "count", "grin"); hold(R, raf, rcash, 0.0, 0.0); raf.root.visible = rcash.visible = desk.visible = t < bt;
    act(w, "meg", t * 1.35, "pickup", "grin"); hold(R, meg, sack, 0.5, 0.6); meg.root.visible = sack.visible = t >= bt;
    const g = 0.45 + 0.55 * ease((t - c.at("200") + 0.1) / 0.6) + 0.02 * Math.sin(t * 6); popTo(mount, t >= bt ? Math.max(0.3, g) : 0); pile.g.scale.setScalar(1); t200.visible = t > c.at("200") - 0.05;
    coins.forEach((cn, k) => { const u = ((t * 0.9 + k / 6) % 1); cn.visible = t >= bt; cn.position.set(1.1 + u * 1.5, 1.2 + Math.sin(u * Math.PI) * 1.4 + 0.3 * u, -1.4 - u * 2.0); cn.rotation.set(u * 9, u * 4, 0); });
  };
  return w;
}

// ============================================================ 4. The castle set: a crane lifts a tower roof, builders, seven banners pop on "seven"
export function castle(): World {
  const w = newWorld("castle", "#9fd3ff", "WHY?");
  const R = w.root;
  R.add(skyDome("#5fb4ff", "#e8f6ff"));
  R.add(ground(90, 90, "#c7b48f"));
  const stone = "#a8a2b0", stoneD = "#8f8999";
  const cs = new THREE.Group(); cs.position.set(0, 0, -11); R.add(cs);
  cs.add(blk(9, 4.2, 1.2, stone, 0, 2.1, 0, 0.02));
  for (let x = -4; x <= 4; x += 0.9) cs.add(blk(0.5, 0.6, 1.2, stone, x, 4.5, 0));
  cs.add(blk(2.0, 3.0, 0.2, "#5a3a22", 0, 1.5, 0.62));
  const towers: THREE.Object3D[] = [];
  for (const [x, h] of [[-4.8, 6], [4.8, 5.5], [0, 7.5]] as [number, number][]) { const tw = cyl(1.2, 1.3, h, stoneD, x, h / 2, 0.2, 20); cs.add(tw); const rf = new THREE.Group(); rf.position.set(x, h, 0.2); const cone = mesh(new THREE.ConeGeometry(1.55, 3.2, 20), toonMat("#3d5a9a"), 0, 1.6, 0); rf.add(cone); cs.add(rf); towers.push(rf);
    for (const y of [h * 0.5, h * 0.75]) { const wp = windowPane(0.5, 0.8, "#ffe9a8", "#5a5260"); wp.position.set(x, y, 1.45); cs.add(wp); } }
  // scaffolding on the right half of the wall
  for (let x = 1.2; x <= 3.8; x += 1.3) { cs.add(cyl(0.05, 0.05, 4.6, "#c0c0c8", x, 2.3, 1.0, 8)); } for (const y of [1.4, 2.8, 4.2]) { cs.add(blk(2.8, 0.06, 0.06, "#c0c0c8", 2.5, y, 1.0)); cs.add(blk(2.8, 0.05, 0.5, "#b88a4a", 2.5, y + 0.05, 1.2)); }
  // the crane (left) with its hook carrying the middle tower's roof: it lifts it into place on "built"
  const crane = new THREE.Group(); crane.position.set(-6.5, 0, -10.8); R.add(crane);
  crane.add(blk(0.5, 12.5, 0.5, "#ffb000", 0, 6.25, 0), blk(10, 0.4, 0.4, "#ffb000", 3.5, 12.5, 0), blk(1.2, 1.0, 1.2, "#ff8a00", -1.0, 12.3, 0));
  const cable = cyl(0.025, 0.025, 1, "#333", 0, 0, 0, 6); crane.add(cable);
  // seven banners on the wall top: they pop one by one on "seven"
  const bcols = ["#c8102e", "#1e7a3a", "#1e4fa3", "#e6b23a", "#7a3bd1", "#ff6b35", "#2fb5a8"]; const banners: THREE.Object3D[] = [];
  const bRow = new THREE.Group(); R.add(bRow); bRow.userData.w0 = 8.2; w.screen.push({ obj: bRow, shots: [2], ny: 0.26, wNdc: 1.2 });
  bcols.forEach((col, i) => { const b = new THREE.Group(); b.position.set(-3.6 + i * 1.2, 0, 0); b.add(blk(0.8, 1.6, 0.05, col, 0, 0, 0), mesh(new THREE.ConeGeometry(0.4, 0.4, 3), toonMat(col), 0, -0.95, 0)); b.add(blk(0.9, 0.06, 0.06, "#5a3a22", 0, 0.82, 0)); bRow.add(b); banners.push(b); });
  // stacks of planks and stone blocks on the lot
  const planks = new THREE.Group(); planks.position.set(-3.2, 0, -3.5); R.add(planks); for (let k = 0; k < 5; k++) planks.add(blk(2.4, 0.08, 0.3, "#c8955a", 0, 0.05 + k * 0.09, (k % 2) * 0.05));
  const blocks: THREE.Object3D[] = []; const wallLow = new THREE.Group(); wallLow.position.set(1.8, 0, -2.6); R.add(wallLow);
  for (let k = 0; k < 6; k++) { const b = blk(0.6, 0.36, 0.4, stone, (k % 3) * 0.62 - 0.62, 0.18 + Math.floor(k / 3) * 0.37, 0, 0.01); wallLow.add(b); blocks.push(b); }
  const qm = textPlane("?", 1.0, 1.3, { bg: "#ffd23f", fg: "#1a1a1a", radius: 0.3, border: "#1a1a1a" }); const qg = new THREE.Group(); qg.add(qm); R.add(qg); w.screen.push({ obj: qg, shots: [0], ny: 0.3, wNdc: 0.32 });
  // hero 1: Tom walks in with a blueprint roll, looking up at the castle
  const tom = actor(w, "tom", { body: "#ff6b35", legs: "#2b3440", skin: "#a8683a", hat: "hardhat", hatColor: "#ffd23f" }, [0, 0, -6]);
  const roll = new THREE.Group(); const rc = cyl(0.06, 0.06, 0.7, "#7ab8ff", 0, 0, 0, 12); rc.rotation.z = Math.PI / 2; roll.add(rc); R.add(roll);
  // hero 2: Zara carries a long plank across the lot
  const zara = actor(w, "zara", { body: "#3b6fd1", legs: "#2b3440", skin: "#94582f", hat: "hardhat", hatColor: "#ffffff", hair: "#111" }, [-4, 0, -4]);
  const plank = blk(2.0, 0.08, 0.3, "#c8955a", 0, 0.04, 0, 0.01); const plankG = new THREE.Group(); plankG.add(plank); R.add(plankG);
  // hero 3: Ole sets a stone block on the low wall
  const ole = actor(w, "ole", { body: "#2f8f6a", legs: "#2b3440", skin: "#ffe0cc", hat: "hardhat", hatColor: "#ff6b35", beard: "full", beardCol: "#c9893a" }, [1.8, 0, -3.3], -0.4);
  const oBlock = blk(0.5, 0.3, 0.34, stone, 0, 0.15, 0, 0.01); const oBlockG = new THREE.Group(); oBlockG.add(oBlock); R.add(oBlockG);
  const builders = [walker(w, "b1", FAN("#ffd23f", "#d9a066", "#111", "hardhat"), [-8, 0, -8.6], [8, 0, -8.8], 1.9, 0.1), walker(w, "b2", FAN("#c8102e", "#f9d7c0", "#111", "hardhat"), [8, 0, -8.2], [-8, 0, -8.0], 1.9, 0.6)];
  w.tools = { tom: [roll], zara: [plankG], ole: [oBlockG, wallLow] };
  lights(R, [-8, 16, 12], "#fff6e6", 2.0, "#eaf6ff", "#a08a6a", 1.6, 24);
  w.shots = [
    { hero: "tom", act: "walk_up", rel: { az: [-6, 10], d: [8.6, 7.8], h: [1.4, 1.6], ly: 2.0, sx: 0.34 } },
    { hero: "zara", act: "carry", rel: { az: [30, 42], d: [9.0, 8.0], h: [1.8, 2.0], ly: 1.9, sx: -0.22 } },
    { hero: "ole", act: "place", rel: { az: [-44, -30], d: [8.4, 9.4], h: [1.6, 1.9], ly: 1.9, sx: 0.34 } },
  ];
  w.tick = (c) => {
    const t = c.t, b1 = cut(c, 1, 3), b2 = cut(c, 2, 3); builders.forEach((f) => f(t));
    const kq = clamp01((t - c.at("Why") + 0.05) / 0.32); popTo(qg, kq > 0 ? (1 + 2.2 * (kq - 1) ** 3 + 1.2 * (kq - 1) ** 2) * (1 + 0.08 * Math.sin(t * 8)) : 0); qg.rotation.z = 0.15 * Math.sin(t * 5);
    const pt = path([0.4, 0, -6.4], [-0.2, 0, 0.6], t, 1.9); tom.root.position.set(...pt.p); tom.root.rotation.y = pt.yaw; act(w, "tom", t, "walk_up", "shock"); inHand(R, tom, roll, "r", 0.0);
    tom.root.visible = roll.visible = t < b1;
    // the crane lifts the middle roof from the ground up onto its tower on "built"
    const kb = ease((t - c.at("built") + 0.6) / 1.4), mid = towers[2], top: V3 = [0, 7.5, 0.2];
    mid.position.set(top[0] + 0.25 * Math.sin(t * 2) * (1 - kb), 9.0 - 1.5 * kb, top[2]); mid.rotation.y = t * 0.6 * (1 - kb);
    const len = Math.max(0.2, 12.5 - (mid.position.y + 3.2)); cable.scale.y = len; cable.position.set(6.5 + mid.position.x, 12.5 - len / 2, 0.2);
    const pz = path([-1.2, 0, -7.0], [0.9, 0, 0.6], Math.max(0, t - b1 + 0.2), 2.0); zara.root.position.set(...pz.p); zara.root.rotation.y = pz.yaw; act(w, "zara", t, "carry", "grin"); hold(R, zara, plankG, 0.08, 0.6);
    zara.root.visible = plankG.visible = t >= b1 && t < b2;
    act(w, "ole", t, "place", "grin"); ole.root.userData.reachY = 0.9; inHand(R, ole, oBlockG, "r", -0.34); ole.root.visible = oBlockG.visible = wallLow.visible = t >= b2;
    const nb = Math.min(blocks.length, 3 + Math.floor(Math.max(0, t - b2) / 0.45)); blocks.forEach((b, i) => { b.visible = i < nb; });
    const t7 = c.at("seven"); popTo(bRow, t >= Math.max(t7, b2) - 0.05 ? 1 : 0); banners.forEach((b, i) => { const k = clamp01((t - Math.max(t7, b2) - i * 0.1 + 0.05) / 0.3); popTo(b, k > 0 ? 1 + 2.2 * (k - 1) ** 3 + 1.2 * (k - 1) ** 2 : 0); b.rotation.y = 0.1 * Math.sin(t * 2 + i); });
  };
  return w;
}

// ============================================================ 5. Studio office: SEASON TWO order gets stamped in front of an empty screening room; a cost chart dives
export function office(): World {
  const w = newWorld("office", "#2f4f7a", "SEASON 2");
  const R = w.root;
  R.add(ground(40, 40, "#8a5a3a"));
  for (let x = -12; x <= 12; x += 0.8) { const s = blk(0.04, 0.01, 40, "#7a4e30", x, 0.006, 0); s.castShadow = false; R.add(s); }
  R.add(blk(30, 9, 0.4, "#2f4f7a", 0, 4.5, -8), blk(0.4, 9, 20, "#2a4670", -9, 4.5, 0), blk(0.4, 9, 20, "#2a4670", 9, 4.5, 0));
  for (let x = -8; x <= 8; x += 2) R.add(blk(0.12, 9, 0.05, "#3d6394", x, 4.5, -7.78));
  // the empty screening room behind glass (left): dark screen, rows of empty red seats
  const room = new THREE.Group(); room.position.set(-1.6, 0, -6.4); R.add(room);
  const darkScr = tv(2.6); darkScr.position.set(0, 1.6, -1.2); room.add(darkScr);
  for (let r = 0; r < 2; r++) for (let k = 0; k < 5; k++) { const seat = new THREE.Group(); seat.position.set(-1.6 + k * 0.8, 0, 0.2 + r * 0.9); seat.add(blk(0.6, 0.4, 0.5, "#a3192e", 0, 0.35, 0), blk(0.6, 0.7, 0.12, "#a3192e", 0, 0.75, -0.22)); room.add(seat); }
  const cob = textPlane("0 VIEWERS", 1.5, 0.42, { bg: "#1a1a1a", fg: "#ffffff", radius: 0.2 }); cob.position.set(-1.6, 2.5, -7.48); R.add(cob); w.signs.push(cob);
  // the cost chart (right): four bars, each lower than the one before, and a big red arrow that dives on "less"
  const chart = new THREE.Group(); chart.position.set(4.6, 0, -6.4); chart.rotation.y = -0.55; R.add(chart);
  chart.add(blk(3.4, 3.2, 0.1, "#ffffff", 0, 2.4, -0.1, 0.01));
  const bars: THREE.Object3D[] = []; [2.2, 1.5, 1.1, 0.8].forEach((h, i) => { const b = blk(0.55, h, 0.12, ["#c8102e", "#e6b23a", "#2f8f6a", "#1e4fa3"][i], -1.1 + i * 0.73, 0.95 + h / 2, 0.0); b.userData.h = h; chart.add(b); bars.push(b); });
  const arrow = new THREE.Group(); arrow.add(blk(0.24, 1.4, 0.14, "#e01e3c", 0, 0.7, 0), mesh(new THREE.ConeGeometry(0.42, 0.6, 3), toonMat("#e01e3c"), 0, -0.25, 0)); (arrow.children[1] as THREE.Mesh).rotation.z = Math.PI; R.add(arrow);
  w.screen.push({ obj: arrow, shots: [1], ny: 0.12, wNdc: 0.32 });
  // the stamp (big, red) that slams APPROVED on "ordered"
  const stampG = new THREE.Group(); const stp = plainSign("APPROVED", 1.8, 0.6, "#ffffff", "#e01e3c", false, "#e01e3c"); stampG.add(stp); stampG.rotation.z = -0.18; R.add(stampG);
  w.screen.push({ obj: stampG, shots: [0], ny: 0.3, wNdc: 0.9 });
  // hero 1: Nia walks the season-two order in with both hands
  const nia = actor(w, "nia", { body: "#1f1f2a", jacket: "#1f1f2a", legs: "#1b1b24", skin: "#d9a066", hat: "hair", hair: "#111", shirt: "#ffd23f" }, [0, 0, -4]);
  const order = new THREE.Group(); const op = plainSign("ORDER:\nSEASON TWO", 0.6, 0.42, "#ffffff", "#1a1a1a", false, "#1a1a1a"); op.position.y = 0.21; order.add(op); R.add(order);
  // hero 2: Dev runs past the chart with a calculator
  const dev = actor(w, "dev", { body: "#2fb5a8", legs: "#2b3440", skin: "#e8bf94", hat: "cap", hatColor: "#c8102e", hair: "#3a2412" }, [2, 0, -4]);
  const calc = new THREE.Group(); calc.add(blk(0.18, 0.26, 0.04, "#333", 0, 0, 0)); const cs2 = blk(0.14, 0.07, 0.01, "#9fe0a0", 0, 0.08, 0.022); calc.add(cs2); R.add(calc);
  const staff = walker(w, "s1", FAN("#7a3bd1", "#4a2a17", "#111"), [-7, 0, -4.6], [7, 0, -4.8], 1.9, 0.2);
  w.tools = { nia: [order], dev: [calc] };
  lights(R, [4, 12, 9], "#fff4e0", 1.9, "#ffe8cc", "#6a4a3a", 1.6, 16);
  w.shots = [
    { hero: "nia", act: "walk", rel: { az: [-12, 6], d: [7.6, 6.8], h: [1.5, 1.7], ly: 2.0, sx: 0.0 } },
    { hero: "dev", act: "run", rel: { az: [-44, -30], d: [8.0, 7.2], h: [1.6, 1.9], ly: 2.2, sx: -0.34 } },
  ];
  w.tick = (c) => {
    const t = c.t, bt = cut(c, 1, 2); staff(t);
    const pn = path([-0.6, 0, -5.2], [0.4, 0, 1.0], t, 1.9); nia.root.position.set(...pn.p); nia.root.rotation.y = pn.yaw; act(w, "nia", t, "walk", "grin"); inHand(R, nia, order, "r", -0.1);
    nia.root.visible = order.visible = t < bt;
    const ko = (t - c.at("ordered") + 0.05) / 0.22, kk = ko <= 0 ? 0 : ko >= 1 ? 1 : 1 + 2.2 * (ko - 1) ** 3 + 1.2 * (ko - 1) ** 2; popTo(stampG, ko > 0 ? (2.2 - 1.2 * clamp01(ko)) * kk : 0);
    darkScr.rotation.y = 0.0; cob.scale.setScalar(1 + 0.06 * Math.sin(t * 6));
    const pd = path([4.4, 0, -4.6], [0.4, 0, 1.4], Math.max(0, t - bt + 0.3), 3.0); dev.root.position.set(...pd.p); dev.root.rotation.y = pd.yaw; act(w, "dev", t, "run", "laugh"); inHand(R, dev, calc, "r", 0.0);
    dev.root.visible = calc.visible = t >= bt;
    bars.forEach((b, i) => { const k = clamp01((t - bt - i * 0.18) / 0.3); const h = b.userData.h as number; b.scale.y = Math.max(0.02, k); b.position.y = 0.95 + (h * Math.max(0.02, k)) / 2; });
    const kl = ease((t - Math.max(c.at("less"), bt) + 0.05) / 0.4); popTo(arrow, t > Math.max(c.at("less"), bt) - 0.05 ? 1 : 0); arrow.rotation.z = 0.5 - 0.5 * kl;
  };
  return w;
}

// ============================================================ 6. On screen: a wizard flies a broom past a castle. Off screen: the castle is plywood, the broom is on a rig, paychecks fly
export function magic(): World {
  const w = newWorld("magic", "#6a78d8", "ON SCREEN");
  const R = w.root;
  R.add(ground(50, 50, "#8a86a8"));
  // the painted flat (front = night sky + castle; back = plywood with braces)
  const flat = new THREE.Group(); flat.position.set(0, 0, -4.5); R.add(flat);
  const front = new THREE.Mesh(new THREE.PlaneGeometry(9, 6), new THREE.MeshBasicMaterial({ map: castleTex() })); front.position.set(0, 3, 0.06); flat.add(front);
  flat.add(blk(9.2, 6.1, 0.1, "#b5793e", 0, 3, 0));
  for (const x of [-3.6, -1.2, 1.2, 3.6]) { const br = blk(0.12, 6.4, 0.12, "#9a6a3a", x, 3.0, -1.4); br.rotation.x = -0.45; flat.add(br); flat.add(blk(0.12, 6, 0.12, "#9a6a3a", x, 3, -0.12)); }
  flat.add(blk(9, 0.12, 0.12, "#9a6a3a", 0, 2, -0.12), blk(9, 0.12, 0.12, "#9a6a3a", 0, 4.2, -0.12));
  // behind the flat: green screen wall, light stands, paint cans, a stack of planks
  R.add(blk(0.2, 7, 14, "#45e060", 7, 3.5, -6)); R.add(blk(0.2, 7, 14, "#45e060", -9, 3.5, -6));
  for (const x of [-6.5]) { R.add(cyl(0.05, 0.05, 3, "#333", x, 1.5, -6.0)); const hd = blk(0.6, 0.5, 0.4, "#222", x, 3.1, -6.0); hd.rotation.x = -0.4; R.add(hd); }
  const cans: THREE.Object3D[] = []; [["#e01e3c", -2.2], ["#1e4fa3", -1.6], ["#ffd23f", -1.0]].forEach(([col, x]) => { const cn = new THREE.Group(); cn.position.set(x as number, 0, -6.6); cn.add(cyl(0.2, 0.2, 0.34, "#c0c0c8", 0, 0.17, 0, 14), cyl(0.205, 0.205, 0.06, col as string, 0, 0.32, 0, 14)); R.add(cn); cans.push(cn); });
  for (let k = 0; k < 4; k++) R.add(blk(2.2, 0.08, 0.3, "#c8955a", -0.6, 0.05 + k * 0.09, -7.6));
  // stars + moon in the sky beyond (the "on screen" view looks into a dark sky)
  const stars: THREE.Mesh[] = []; const sr = rnd(4); for (let i = 0; i < 30; i++) { const s = sph(0.05, new THREE.MeshBasicMaterial({ color: "#fff6c8" }), (sr() - 0.5) * 12, 3 + sr() * 5, 4 + sr() * 3); s.userData.noOcc = true; R.add(s); stars.push(s); }
  // hero 1: Wren (wizard hat, purple robe) jumps on a broom in front of the castle, sparkles trail
  const wren = actor(w, "wren", { body: "#5b34a8", legs: "#3a2a6a", skin: "#f1c9a5", hat: "none", hair: "#7a4a20", beard: "full", beardCol: "#e8e8e8" }, [0, 0, -2.6], 0.0);
  const hat = wizHat(); R.add(hat); wren.showHat(false);
  const brm = broom(); R.add(brm);
  const wand = new THREE.Group(); const wst = cyl(0.018, 0.025, 0.45, "#5a3a22", 0, 0.2, 0, 8); wand.add(wst, sph(0.05, toonMat("#fff6c8", { emissive: "#ffe27a", emissiveIntensity: 1.5 }), 0, 0.44, 0)); R.add(wand);
  const spk = sparkles(26, 3); R.add(spk.g);
  // the rig arm that holds the broom (only matters from behind)
  const rig = new THREE.Group(); R.add(rig); rig.add(cyl(0.05, 0.05, 2.6, "#888", 0, 1.3, 0, 8), blk(0.6, 0.1, 0.6, "#555", 0, 0.05, 0));
  // hero 2: Jo, the paymaster behind the flat, counts paychecks; envelopes fly to the crew
  const jo = actor(w, "jo", { body: "#ffb000", legs: "#1b1b24", skin: "#8d5524", hat: "fedora", hatColor: "#333", hair: "#111", glasses: "round" }, [3.4, 0, -9.0], -2.1);
  const pay = new THREE.Group(); for (let k = 0; k < 4; k++) pay.add(blk(0.32, 0.012, 0.16, "#ffffff", 0, k * 0.014, 0)); R.add(pay);
  const env: THREE.Object3D[] = []; for (let k = 0; k < 6; k++) { const e = new THREE.Group(); e.add(blk(0.34, 0.02, 0.2, "#f4ead8", 0, 0, 0)); const s = tag("$", 0.12, 0.12, "#2f8f6a", "#ffffff"); s.rotation.x = -Math.PI / 2; s.position.y = 0.012; e.add(s); R.add(e); env.push(e); }
  const crew = [walker(w, "k1", FAN("#2b3440", "#e0ac69", "#111", "cap"), [6.3, 0, -11.0], [6.4, 0, -14.0], 1.9, 0.1), walker(w, "k2", FAN("#c8102e", "#ffe0cc", "#a0522d"), [6.2, 0, -14.4], [6.3, 0, -11.4], 1.9, 0.5)];
  // hero 2: Pia walks along the plywood braces with a dripping paint can and a brush
  const pia = actor(w, "pia", { body: "#ffffff", legs: "#3a5a9a", skin: "#c68642", hat: "cap", hatColor: "#e01e3c", hair: "#111" }, [-3, 0, -5.2]);
  const pcan = new THREE.Group(); pcan.add(cyl(0.16, 0.16, 0.26, "#c0c0c8", 0, -0.14, 0, 14), cyl(0.165, 0.165, 0.05, "#e01e3c", 0, -0.02, 0, 14), cyl(0.012, 0.012, 0.3, "#555", 0, 0.08, 0, 6)); R.add(pcan);
  const drip: THREE.Mesh[] = []; for (let k = 0; k < 4; k++) { const d = sph(0.035, "#e01e3c", 0, 0, 0); d.castShadow = false; R.add(d); drip.push(d); }
  w.tools = { wren: [wand, brm], pia: [pcan], jo: [pay] };
  lights(R, [3, 12, 10], "#e6ecff", 2.2, "#d0d6ff", "#6a6a8a", 2.0, 18);
  const moon = new THREE.PointLight("#c8d0ff", 14, 14, 1.4); moon.position.set(-2, 4, 1); R.add(moon);
  w.shots = [
    { hero: "wren", act: "jump", rel: { az: [-10, 10], d: [7.2, 6.4], h: [1.4, 1.6], ly: 1.8, sx: 0.0 } },
    { hero: "pia", act: "walk_up", rel: { az: [156, 170], d: [8.0, 7.2], h: [1.7, 1.9], ly: 2.0, sx: -0.34 } },
    { hero: "jo", act: "count", rel: { az: [-132, -116], d: [7.0, 6.4], h: [1.2, 1.4], ly: 1.7, sx: -0.32 } },
  ];
  w.tick = (c) => {
    const t = c.t, b1 = cut(c, 1, 3), bt = cut(c, 2, 3); crew.forEach((f) => f(t)); spk.tick(t);
    const pp = path([-3.0, 0, -5.4], [-2.0, 0, -8.9], Math.max(0, t - b1 + 0.2), 1.9); pia.root.position.set(...pp.p); pia.root.rotation.y = pp.yaw; act(w, "pia", t, "walk_up", "grin"); inHand(R, pia, pcan, "r", 0.0);
    pia.root.visible = pcan.visible = t >= b1 && t < bt; drip.forEach((d, k) => { const u = ((t * 1.5 + k / 4) % 1); d.visible = pia.root.visible; d.position.set(pcan.position.x, pcan.position.y - 0.3 - u * 0.9, pcan.position.z); });
    stars.forEach((s, i) => s.scale.setScalar(0.6 + 0.6 * Math.abs(Math.sin(t * 3 + i))));
    act(w, "wren", t, "jump", "laugh"); wren.root.visible = hat.visible = brm.visible = spk.g.visible = t < b1 + 0.0 || t >= b1; wren.root.position.x = Math.sin(t * 1.4) * 0.5;
    wren.root.updateMatrixWorld(true); const hc = wren.headFrame().c; R.worldToLocal(_b.copy(hc)); hat.position.set(_b.x, _b.y + 0.3, _b.z);
    inHand(R, wren, wand, "r", -0.05); wand.rotation.z = -0.5 + 0.4 * Math.sin(t * 7);
    brm.position.set(_b.x + 0.15, _b.y - 1.0, _b.z + 0.12); brm.rotation.set(0, 0, 0.12 + 0.05 * Math.sin(t * 6));
    spk.g.position.set(brm.position.x - 1.3, brm.position.y + 0.1, brm.position.z);
    rig.visible = false;
    act(w, "jo", t, "count", "grin"); hold(R, jo, pay, 0.0, 0.0); jo.root.visible = pay.visible = t >= bt;
    env.forEach((e, k) => { const u = ((t * 0.8 + k / 6) % 1); e.visible = t >= bt; const s = k % 2 ? 1 : -1; e.position.set(3.2 + s * u * 2.6, 1.3 + Math.sin(u * Math.PI) * 1.3, -9.0 + u * 0.6); e.rotation.set(u * 6, u * 4 + k, u * 2); });
    cans.forEach((cn, i) => { cn.rotation.y = t * (0.5 + i * 0.2); });
  };
  return w;
}

// ============================================================ 7. Christmas Day living room: snow outside, the tree blinks, the TV lights the castle, two episodes pop, a giant "?"
export function christmas(): World {
  const w = newWorld("christmas", "#3a2030", "CHRISTMAS");
  const R = w.root;
  R.add(ground(40, 40, "#7a4a3a"));
  const rug = blk(4.2, 0.02, 3.0, "#2f6a4a", 0, 0.012, -0.8); rug.castShadow = false; R.add(rug);
  R.add(blk(30, 9, 0.4, "#b8323e", 0, 4.5, -6), blk(0.4, 9, 20, "#a82c38", -7, 4.5, 0), blk(0.4, 9, 20, "#a82c38", 7, 4.5, 0));
  for (let x = -6; x <= 6; x += 0.6) R.add(blk(0.08, 9, 0.02, "#a82c38", x, 4.5, -5.78));
  // the window with snow falling outside
  const win = windowPane(2.4, 1.8, "#bcd8ff", "#ffffff"); win.position.set(2.6, 2.7, -5.75); R.add(win);
  const snow: THREE.Mesh[] = []; const sr = rnd(8); for (let i = 0; i < 40; i++) { const s = sph(0.04, new THREE.MeshBasicMaterial({ color: "#ffffff" }), 1.5 + sr() * 2.2, 0, -5.68); s.userData.noOcc = true; s.userData.p = sr(); R.add(s); snow.push(s); }
  // the tree (left) with blinking lights and a star
  const treeG = new THREE.Group(); treeG.position.set(-2.8, 0, -4.2); R.add(treeG);
  treeG.add(cyl(0.12, 0.15, 0.4, "#6b4423", 0, 0.2, 0));
  for (const [y, r] of [[0.9, 1.2], [1.8, 0.95], [2.6, 0.7]] as [number, number][]) treeG.add(mesh(new THREE.ConeGeometry(r, 1.3, 18), toonMat("#2f8f4a"), 0, y, 0));
  const star = mesh(new THREE.OctahedronGeometry(0.22), toonMat("#ffd23f", { emissive: "#ffc300", emissiveIntensity: 1.2 }), 0, 3.4, 0); treeG.add(star);
  const tlights: THREE.Mesh[] = []; const lr = rnd(2); for (let i = 0; i < 22; i++) { const y = 0.5 + lr() * 2.5, rr = 1.2 * (1 - (y - 0.3) / 3.1) + 0.02, a = lr() * Math.PI * 2; const col = ["#ff3b3b", "#ffd23f", "#5ad1ff", "#7cff8a"][i % 4]; const l = sph(0.06, toonMat(col, { emissive: col, emissiveIntensity: 1.4 }), Math.cos(a) * rr, y, Math.sin(a) * rr); treeG.add(l); tlights.push(l); }
  // the TV on a low stand (centre back) and the sofa
  const stand = blk(2.2, 0.5, 0.5, "#5a3a22", -0.2, 0.25, -5.2); R.add(stand);
  const bigTv = tv(2.0); bigTv.position.set(-0.2, 0.5, -5.2); R.add(bigTv);
  const sofa = new THREE.Group(); sofa.position.set(2.8, 0, -2.4); sofa.rotation.y = -0.9; R.add(sofa); sofa.add(blk(2.0, 0.45, 0.9, "#2f4f8a", 0, 0.25, 0, 0.01), blk(2.0, 0.6, 0.2, "#2f4f8a", 0, 0.7, -0.38), blk(0.2, 0.6, 0.9, "#2f4f8a", -1.0, 0.45, 0), blk(0.2, 0.6, 0.9, "#2f4f8a", 1.0, 0.45, 0));
  // gifts under the tree
  const gifts: THREE.Object3D[] = []; [["#ffd23f", -2.2, -3.4], ["#5ad1ff", -3.4, -3.3], ["#ff5d73", -2.8, -3.0]].forEach(([col, x, z]) => { const g = new THREE.Group(); g.position.set(x as number, 0, z as number); g.add(blk(0.5, 0.4, 0.5, col as string, 0, 0.2, 0, 0.01), blk(0.52, 0.42, 0.08, "#ffffff", 0, 0.2, 0), blk(0.08, 0.42, 0.52, "#ffffff", 0, 0.2, 0)); R.add(g); gifts.push(g); });
  // the two episodes: two clapperboards that pop out of the TV on "two"
  const ep1 = clapper(0.7), ep2 = clapper(0.7); R.add(ep1, ep2);
  const bigQ = new THREE.Group(); const qq = textPlane("?", 1.2, 1.6, { bg: "#ffd23f", fg: "#1a1a1a", radius: 0.3, border: "#1a1a1a" }); bigQ.add(qq); R.add(bigQ); w.screen.push({ obj: bigQ, shots: [1], ny: 0.28, wNdc: 0.4 });
  const priceT = new THREE.Group(); const pt = plainSign("$25M\nEACH?", 1.3, 0.9, "#ffd23f", "#1a1a1a", false, "#1a1a1a"); priceT.add(pt); priceT.add(cyl(0.02, 0.02, 0.5, "#1a1a1a", 0, 0.65, 0, 6)); R.add(priceT); w.signs.push(pt);
  w.screen.push({ obj: priceT, shots: [1], ny: -0.18, wNdc: 0.5 });
  const conf = confetti(110, 12, ["#ffffff", "#ffd23f", "#ff3b3b", "#7cff8a"]); R.add(conf.g); const conf2 = confetti(110, 31, ["#ffd23f", "#ffffff", "#5ad1ff"]); R.add(conf2.g);
  // hero: Mila (kid) picks up her gift, then fist-pumps holding it as the show starts
  const mila = actor(w, "mila", { body: "#e01e3c", legs: "#2b3440", skin: "#e0ac69", hat: "hair", hair: "#2a1a10" }, [0.6, 0, -1.2], 0.15, 0.85);
  const gift = new THREE.Group(); gift.add(blk(0.42, 0.34, 0.42, "#7cff8a", 0, 0.17, 0, 0.01), blk(0.44, 0.36, 0.06, "#e01e3c", 0, 0.17, 0), blk(0.06, 0.36, 0.44, "#e01e3c", 0, 0.17, 0), sph(0.08, "#e01e3c", 0, 0.38, 0)); R.add(gift);
  const fam = walker(w, "d1", FAN("#2f6a4a", "#6a3b25", "#111"), [2.2, 0, -4.4], [6, 0, -4.5], 1.9, 0.3);
  w.tools = { mila: [gift] };
  lights(R, [3, 11, 9], "#fff0dc", 1.8, "#ffe0e8", "#6a3a3a", 1.7, 14);
  const fire = new THREE.PointLight("#ffb060", 12, 12, 1.5); fire.position.set(-2, 2.5, -2); R.add(fire);
  w.shots = [
    { hero: "mila", act: "pickup", rel: { az: [-4, 14], d: [7.2, 6.4], h: [1.3, 1.4], ly: 1.6, sx: -0.22 } },
    { hero: "mila", act: "fistpump", rel: { az: [32, 44], d: [5.2, 6.2], h: [1.4, 1.6], ly: 1.4, sx: 0.34 } },
  ];
  w.tick = (c) => {
    const t = c.t, bt = cut(c, 1, 2); fam(t);
    tlights.forEach((l, i) => { (l.material as THREE.MeshToonMaterial).emissiveIntensity = ((i + Math.floor(t * 4)) % 3) ? 1.6 : 0.15; }); star.rotation.y = t * 2;
    snow.forEach((s) => { const u = (t * 0.25 + (s.userData.p as number)) % 1; s.position.y = 3.5 - u * 1.6; });
    if (t < bt) { act(w, "mila", t * 1.35, "pickup", "grin"); hold(R, mila, gift, 0.34, 0.6); }
    else { act(w, "mila", (t - bt) * 1.8, "fistpump", "laugh"); inHand(R, mila, gift, "r", -0.1); }
    tvOn(bigTv, (t - c.at("drop") + 0.3) / 0.4);
    const t2 = c.at("two"); [ep1, ep2].forEach((e, i) => { const k = clamp01((t - t2 - i * 0.18) / 0.5); e.visible = k > 0; e.position.set(-0.2 + (i ? 1 : -1) * 0.7 * ease(k), 1.6 + 1.5 * ease(k), -4.9 + 0.8 * ease(k)); e.scale.setScalar(0.4 + 0.6 * ease(k)); e.rotation.z = (i ? -1 : 1) * 0.2; clap(e, t, [t2 + 0.5 + i * 0.18, t2 + 1.4 + i * 0.18]); });
    const kq = clamp01((t - Math.max(bt, c.at("Worth")) + 0.05) / 0.32); popTo(bigQ, kq > 0 ? (1 + 2.2 * (kq - 1) ** 3 + 1.2 * (kq - 1) ** 2) * (1 + 0.06 * Math.sin(t * 9)) : 0); bigQ.rotation.z = 0.12 * Math.sin(t * 4);
    const ke = clamp01((t - Math.max(c.at("each"), bt) + 0.05) / 0.32); popTo(priceT, ke > 0 ? (1 + 2.2 * (ke - 1) ** 3 + 1.2 * (ke - 1) ** 2) : 0);
    conf.g.position.set(0.6, 0.6, -0.6); conf.tick(t - c.at("25")); conf2.g.position.set(0.0, 0.4, -0.2); conf2.tick(t - c.at("each"));
  };
  return w;
}

export const WORLDS: (() => World)[] = [backlot, thrones, vault, castle, office, magic, christmas];
export const WORLD_NAMES = ["backlot", "thrones", "vault", "castle", "office", "magic", "christmas"];
