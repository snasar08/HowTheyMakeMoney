// Coded reel 301 "Dunesday": 7 hand-made worlds, one per spoken line (shot list: shots.json next to this file).
// Every hero does a real action (no pose in more than 2 shots), everything a line names pops in as a 3D thing on its word.
// Brand names only as plain lettering (no posters, logos or characters from either film).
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
export const SHOTS_PER_LINE = [3, 2, 2, 3, 2, 2, 2];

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
const SKIN_GLOW: Record<string, number> = { "#4a2a17": 0, "#6a3b25": 0.35, "#7a4a2e": 0.12, "#f1c9a5": 0.9 };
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
const LOOK_UP: Partial<Record<Pose, number>> = { count: 0.34, type: 0.42, place: 0.16, pickup: 0.08, throw: 0.3 };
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

// ============================================================ 1. Premiere night: AVENGERS: DOOMSDAY marquee, a cash tower grows to the record, a trophy
export function premiere(): World {
  const w = newWorld("premiere", "#141a3a", "$400M");
  const R = w.root;
  R.add(skyDome("#343a80", "#6a5aab"));
  R.add(ground(80, 80, "#44465e"));
  const walkway = blk(30, 0.06, 7, "#4a4b5c", 0, 0.03, -3.5); walkway.castShadow = false; R.add(walkway);
  const carpet = blk(2.2, 0.04, 9, "#c8102e", 0, 0.07, -2.5); carpet.castShadow = false; R.add(carpet);
  for (const x of [-1.5, 1.5]) for (let z = -6.4; z <= -3.5; z += 1.45) { R.add(cyl(0.05, 0.08, 0.95, "#d8b04a", x, 0.48, z)); R.add(sph(0.08, "#d8b04a", x, 0.98, z)); }
  // the cinema: low marquee so its name sits inside the frame (a sign the frame edge cuts is hidden by the reel)
  R.add(blk(20, 10, 3, "#3a2d66", 0, 5, -9.5));
  R.add(blk(4.4, 2.9, 0.2, toonMat("#ffd98a", { emissive: "#ffcf6a", emissiveIntensity: 0.8 }), 0, 1.45, -7.95));
  const mq = new THREE.Group(); mq.position.set(0, 4.0, -7.2); R.add(mq);
  mq.add(blk(4.4, 2.2, 1.4, "#7a0f1f", 0, 0, 0, 0.02));
  const mqText = plainSign("AVENGERS:\nDOOMSDAY", 3.8, 1.7, "#1a0b10", "#ffd23f", true); mqText.position.set(0, 0, 0.72); mq.add(mqText); w.signs.push(mqText);
  const b1 = bulbs(11, 4.1, 0.98, 0.75), b2 = bulbs(11, 4.1, -0.98, 0.75); mq.add(b1.g, b2.g);
  const beams: THREE.Mesh[] = [];
  for (const x of [-12, 12]) { const bm = new THREE.Mesh(new THREE.ConeGeometry(1.4, 30, 20, 1, true), new THREE.MeshBasicMaterial({ color: "#cfe3ff", transparent: true, opacity: 0.16, depthWrite: false, side: THREE.DoubleSide })); bm.userData.noOcc = true; bm.position.set(x, 15, -14); R.add(bm); beams.push(bm); }
  // the $400M cash tower right of the doors: it shoots up on "400" (said in the first second) and keeps climbing
  const tower = new THREE.Group(); tower.position.set(3.4, 0, -5.6); R.add(tower);
  const bricks: THREE.Object3D[] = [];
  for (let row = 0; row < 22; row++) for (let k = 0; k < 4; k++) { const c = cash(1); c.position.set((k % 2) * 0.64 - 0.32, row * 0.17, Math.floor(k / 2) * 0.32 - 0.16); tower.add(c); bricks.push(c); }
  const trophy = new THREE.Group(); R.add(trophy);
  const gold = toonMat("#ffc93c", { emissive: "#ffb300", emissiveIntensity: 0.35 });
  trophy.add(cyl(0.5, 0.6, 0.3, "#3a2a10", 0, 0.15, 0), cyl(0.12, 0.2, 0.6, gold, 0, 0.6, 0), mesh(new THREE.CylinderGeometry(0.7, 0.25, 1.0, 24), gold, 0, 1.4, 0));
  for (const s of [-1, 1]) { const hd = mesh(new THREE.TorusGeometry(0.28, 0.06, 8, 20, Math.PI), gold, s * 0.72, 1.45, 0); hd.rotation.z = s > 0 ? -Math.PI / 2 : Math.PI / 2; trophy.add(hd); }
  const rec = plainSign("RECORD", 1.2, 0.36, "#1a0b10", "#ffd23f"); rec.position.set(0, 0.62, 0.62); trophy.add(rec);
  w.screen.push({ obj: trophy, shots: [2], ny: 0.12, wNdc: 0.5 });
  const conf = confetti(60, 7); R.add(conf.g);
  // press photographers' flashbulbs pop along the carpet all through the line (a premiere is never still)
  const flashes: THREE.Mesh[] = []; const fr0 = rnd(21);
  for (let i = 0; i < 12; i++) { const side = i % 2 ? 1 : -1; const f = sph(0.16, new THREE.MeshBasicMaterial({ color: "#ffffff" }), side * (2.3 + fr0() * 1.6), 1.2 + fr0() * 1.6, -5.5 + fr0() * 5.0); f.castShadow = false; f.userData.noOcc = true; R.add(f); flashes.push(f); }
  // hero 1: Ava carries a crate of film reels down the carpet toward the lens
  const ava = actor(w, "ava", { body: "#7a0f1f", jacket: "#7a0f1f", legs: "#1b1b24", skin: "#ffe0cc", hat: "hair", hair: "#c9893a", shirt: "#ffffff", tie: "#ffd23f" }, [0, 0, 2]);
  const crate = new THREE.Group(); crate.add(blk(0.7, 0.36, 0.42, "#8a5a2b", 0, 0.18, 0, 0.01)); for (let k = 0; k < 3; k++) { const r0 = filmReel(0.16, "#b8bcc6"); r0.position.set(-0.22 + k * 0.22, 0.42, 0); crate.add(r0); } R.add(crate);
  // hero 2: Kofi counts the ticket cash at a podium in front of the tower; tickets fly out low to his left
  const kofi = actor(w, "kofi", { body: "#1f2a5a", jacket: "#1f2a5a", legs: "#1b1b24", skin: "#8d5524", hat: "cap", hatColor: "#c8102e", shirt: "#ffffff" }, [2.2, 0, -2.6], -0.25);
  const podium = new THREE.Group(); podium.position.set(2.05, 0, -2.0); podium.rotation.y = -0.25; R.add(podium);
  podium.add(blk(0.5, 0.78, 0.36, "#7a0f1f", 0, 0.39, 0, 0.01), blk(0.6, 0.05, 0.44, "#ffd23f", 0, 0.8, 0), blk(0.3, 0.16, 0.22, "#1e1e28", 0.12, 0.9, -0.05));
  const kcash = new THREE.Group(); for (let k = 0; k < 4; k++) kcash.add(blk(0.36, 0.012, 0.18, "#8fbf7a", 0, k * 0.014, 0)); R.add(kcash);
  const flying: THREE.Object3D[] = []; for (let k = 0; k < 4; k++) { const tk = ticket("DOOMSDAY", "#ffd23f", "#7a0f1f", 0.3); R.add(tk); flying.push(tk); }
  // hero 3: Lena, a fan, jumps for joy with her ticket
  const lena = actor(w, "lena", FAN("#2f8f6a", "#e0ac69", "#2a1a10"), [1.0, 0, -1.2], -0.9);
  const ltk = ticket("DOOMSDAY", "#ffd23f", "#7a0f1f", 0.32); R.add(ltk);
  const fans = [walker(w, "f1", FAN("#3b6fd1", "#8d5524", "#111"), [-9, 0, -4.5], [-1, 0, -6.6], 1.1, 0.0), walker(w, "f2", FAN("#d1793b", "#f6d3b3", "#7a4a20"), [-9, 0, -5.4], [-1, 0, -6.8], 1.1, 0.35),
    walker(w, "f3", FAN("#8a3bd1", "#c68642", "#1a1a1a", "cap"), [-7, 0, -3.6], [-0.6, 0, -6.7], 1.0, 0.15), walker(w, "f4", FAN("#d13b6f", "#f9d7c0", "#3a2412"), [-8, 0, -4.0], [-0.8, 0, -6.9], 1.0, 0.6)];
  w.tools = { ava: [crate], kofi: [kcash, podium], lena: [ltk] };
  lights(R, [6, 14, 10], "#fff2dc", 1.7, "#b8c4ff", "#3a3050", 1.5, 22);
  const mqL = new THREE.PointLight("#ffd27a", 16, 16, 1.5); mqL.position.set(0, 3.2, -5); R.add(mqL);
  w.shots = [
    { hero: "ava", act: "carry", rel: { az: [-10, 12], d: [11.0, 9.6], h: [1.6, 1.9], ly: 2.2, sx: -0.2 } },
    { hero: "kofi", act: "count", rel: { az: [-48, -28], d: [7.4, 6.6], h: [2.0, 1.8], ly: 1.9, sx: -0.28 } },
    { hero: "lena", act: "jump", rel: { az: [-76, -60], d: [8.2, 7.4], h: [0.7, 0.9], ly: 2.0, sx: 0.3 } },
  ];
  w.tick = (c) => {
    const t = c.t, b1t = c.dur / 3, b2t = (2 * c.dur) / 3; b1.tick(t); b2.tick(t + 0.2); fans.forEach((f) => f(t));
    beams.forEach((bm, i) => { bm.rotation.z = Math.sin(t * 0.9 + i * 2) * 0.45; bm.rotation.x = 0.15 + Math.cos(t * 0.7 + i) * 0.12; });
    const p = path([-1.2, 0, -5.2], [0.4, 0, 1.6], t, 1.9); ava.root.position.set(...p.p); ava.root.rotation.y = p.yaw; act(w, "ava", t, "carry", "grin"); hold(R, ava, crate, 0.5, 0.55);
    ava.root.visible = crate.visible = t < b1t;
    act(w, "kofi", t, "count", "grin"); hold(R, kofi, kcash, 0.0, 0.0); kofi.root.visible = podium.visible = kcash.visible = t >= b1t - 0.04 && t < b2t;
    flying.forEach((tk, k) => { const u = ((t * 0.8 + k / 4) % 1); tk.visible = kofi.root.visible; tk.position.set(1.7 - u * 2.4, 1.0 + u * 1.0 - u * u * 0.9, -2.0 + u * 0.8); tk.rotation.set(u * 5, u * 7 + k, u * 3); });
    // the tower: 40% on "400", full by the end of the line
    flashes.forEach((f, i) => { const ph = ((t * 2.9 + i * 0.37) % 1); f.visible = ph < 0.12; f.scale.setScalar(1 + 2.5 * ph); });
    // the tower: 40% on "400", then row after row lands until Kofi's shot ends (a beat in every second of it)
    const k0 = clamp01((t - c.at("400")) / 0.9), k1 = clamp01((t - c.at("400") - 0.9) / Math.max(0.5, b2t - c.at("400") - 0.9)); const n = Math.floor((0.4 * ease(k0) + 0.6 * k1) * bricks.length);
    bricks.forEach((b, i) => { b.visible = i < n; });
    lena.root.position.set(1.0, 0, -1.2); lena.root.visible = ltk.visible = t >= b2t - 0.04; act(w, "lena", t, "jump", "laugh"); inHand(R, lena, ltk, "r", -0.05);
    popTo(trophy, c.pop("biggest")); conf.g.position.set(1.0, 2.6, -1.0); conf.tick(t - c.at("biggest"));
  };
  return w;
}

// ============================================================ 2. Same day: the Dune cinema (sand pours), a giant calendar flips, the DUNESDAY neon spells out
export function twin(): World {
  const w = newWorld("twin", "#ffb38a", "SAME DAY");
  const R = w.root;
  R.add(skyDome("#ff8a5c", "#ffd9a8"));
  R.add(ground(80, 80, "#d9c2a0"));
  for (let x = -14; x <= 14; x += 2) for (let z = -8; z <= 6; z += 2) if (((x + z) / 2) % 2 === 0) { const tl = blk(1.98, 0.01, 1.98, "#cdb38e", x, 0.006, z); tl.castShadow = false; R.add(tl); }
  // the Dune cinema straight ahead of Max's run (sand walls, sand pouring from its marquee)
  const left = new THREE.Group(); left.position.set(-3.0, 0, -8.5); R.add(left);
  left.add(blk(9, 8, 3, "#d9a35b", 0, 4, 0)); left.add(blk(2.6, 2.8, 0.2, toonMat("#fff0c8", { emissive: "#ffe0a0", emissiveIntensity: 0.6 }), 0, 1.4, 1.52));
  const doorL = blk(1.3, 2.7, 0.12, "#8a5a2b", -0.65, 1.35, 1.62), doorR = blk(1.3, 2.7, 0.12, "#8a5a2b", 0.65, 1.35, 1.62); left.add(doorL, doorR);
  const puff: THREE.Mesh[] = []; const pr0 = rnd(9); for (let i = 0; i < 14; i++) { const s = sph(0.22 + pr0() * 0.2, "#f0c27a", 0, 0, 0); s.castShadow = false; left.add(s); puff.push(s); }
  const dn = plainSign("DUNE:\nPART THREE", 3.4, 1.4, "#4a2c12", "#ffcf7a", true); dn.position.set(0, 3.7, 1.6); left.add(dn); w.signs.push(dn);
  const sand: THREE.Mesh[] = []; const sr = rnd(3); for (let i = 0; i < 60; i++) { const s = sph(0.06, "#e8b86a", (sr() - 0.5) * 6, 0, 1.9 + sr() * 0.4); s.castShadow = false; left.add(s); sand.push(s); }
  // the Doomsday cinema to the right (the one from line 1)
  const right = new THREE.Group(); right.position.set(7.5, 0, -8.5); R.add(right);
  right.add(blk(9, 8, 3, "#3b1f6b", 0, 4, 0));
  const dd = plainSign("AVENGERS:\nDOOMSDAY", 4.2, 1.6, "#12081f", "#c9a8ff", true); dd.position.set(0, 3.7, 1.6); right.add(dd); w.signs.push(dd);
  const rb = bulbs(16, 6.8, 5.35, 1.62, "#e9dcff"); right.add(rb.g);
  // the giant calendar in front of the Dune doors: its page flips on "Same"
  const cal = new THREE.Group(); cal.position.set(-4.75, 0, -6.9); R.add(cal);
  const calBack = plainSign("DEC 18", 1.0, 0.8, "#ffffff", "#c8102e", false, "#c8102e"); calBack.position.set(0, 1.9, 0.05); cal.add(calBack); w.signs.push(calBack);
  const page = new THREE.Group(); page.position.set(0, 2.3, 0.1); cal.add(page);
  const pg = plainSign("DEC 17", 1.0, 0.8, "#f4f4f4", "#333333", false, "#999"); pg.position.set(0, -0.4, 0); page.add(pg);
  // the DUNESDAY neon over the plaza (letters light one by one on "Dunesday")
  const neon = new THREE.Group(); neon.position.set(-2.9, 3.4, -5.0); neon.rotation.y = 0.56; R.add(neon);
  const neonS = plainSign("DUNESDAY", 3.0, 0.8, "#1a1030", "#ffcf7a", true, "#d2b0ff"); neon.add(neonS); w.signs.push(neonS);
  // hero 1: Max runs toward the lens from the Dune doors with two tickets
  const max = actor(w, "max", FAN("#ff6b35", "#c68642", "#1a1a1a", "cap"), [-4, 0, -2]);
  const tickets2 = new THREE.Group(); const ta = ticket("DUNE", "#ffcf7a", "#4a2c12", 0.3), tb = ticket("DOOMSDAY", "#c9a8ff", "#12081f", 0.3); tb.position.set(0.05, 0.06, 0.02); tickets2.add(ta, tb); R.add(tickets2);
  // hero 2: Zoe jumps under the neon with a pennant
  const zoe = actor(w, "zoe", { body: "#2fb5a8", legs: "#2b3440", skin: "#f9d7c0", hat: "hair", hair: "#1a1a1a", glasses: "round" }, [-0.6, 0, -1.6], 0.2);
  const pen = new THREE.Group(); pen.add(cyl(0.02, 0.02, 0.7, "#ddd", 0, 0.35, 0)); const fl = blk(0.02, 0.28, 0.5, "#ffcf7a", 0, 0.55, 0.25); pen.add(fl); R.add(pen);
  // fans: a queue into each cinema
  const fans = [walker(w, "q1", FAN("#3b6fd1", "#8d5524", "#111"), [-9, 0, -3.8], [-3.6, 0, -6.8], 1.2, 0.0), walker(w, "q2", FAN("#e0c341", "#ffe0cc", "#a0522d"), [-9.5, 0, -4.6], [-3.0, 0, -6.9], 1.2, 0.45),
    walker(w, "q3", FAN("#d13b6f", "#6a3b25", "#111", "cap"), [4, 0, -3.6], [7.2, 0, -6.8], 1.2, 0.2), walker(w, "q4", FAN("#5bd13b", "#e8bf94", "#4a2a17"), [3.4, 0, -4.4], [7.8, 0, -6.9], 1.2, 0.7),
    walker(w, "q5", FAN("#8a3bd1", "#d9a066", "#2a1a10"), [-8, 0, -3.0], [-2.4, 0, -6.8], 1.3, 0.5)];
  w.tools = { max: [tickets2], zoe: [pen] };
  lights(R, [-8, 14, 12], "#fff0dc", 2.0, "#ffe8d0", "#b08a6a", 1.5, 22);
  w.shots = [
    { hero: "max", act: "run", rel: { az: [-8, 8], d: [9.6, 8.6], h: [1.6, 1.9], ly: 2.4, sx: 0.0 } },
    { hero: "zoe", act: "jump", rel: { az: [24, 38], d: [9.0, 8.4], h: [1.0, 1.2], ly: 2.3, sx: 0.24 } },
  ];
  w.tick = (c) => {
    const t = c.t, bt = c.dur / 2; rb.tick(t); fans.forEach((f) => f(t));
    sand.forEach((s, i) => { const u = ((t * 0.8 + i / 60) % 1); s.position.y = 3.2 - u * 3.4; });
    const mp = path([-3.0, 0, -6.4], [-3.0, 0, -0.2], t, 3.0); max.root.position.set(...mp.p); max.root.rotation.y = mp.yaw; act(w, "max", t, "run", "grin"); inHand(R, max, tickets2, "r", -0.05);
    max.root.visible = tickets2.visible = t < bt;
    act(w, "zoe", t * 1.1, "jump", "laugh"); inHand(R, zoe, pen, "r", -0.1); zoe.root.visible = pen.visible = t >= bt - 0.04;
    const ko = ease((t - c.at("opens") + 0.1) / 0.5); doorL.position.x = -0.65 - 1.1 * ko; doorR.position.x = 0.65 + 1.1 * ko;
    puff.forEach((p, i) => { const u = (t - c.at("Dune") + i * 0.04) / 1.2; p.visible = u > 0 && u < 1; const a = (i / 14) * Math.PI * 2; p.position.set(Math.cos(a) * 2.4 * u, 1.2 + Math.sin(a) * 1.4 * u + 0.6 * u, 2.0 + 1.2 * u); p.scale.setScalar(1 - 0.6 * u); });
    cal.visible = t < bt;
    const fk = ease((t - c.at("Same")) / 0.45); page.rotation.x = -fk * Math.PI * 0.95; pg.visible = fk < 0.55;
    const kn = c.pop("Dunesday"); popTo(neon, kn > 0.003 ? kn * (1 + 0.06 * Math.sin(t * 30) * Math.max(0, 1 - (t - c.at("Dunesday")))) : 0);
  };
  return w;
}

// ============================================================ 3. IMAX: the giant screen shows the desert; the map's screens all go sand; the Doomsday courier meets a closed gate
const duneTex = () => canvasTex(1024, 512, (g) => { const gr = g.createLinearGradient(0, 0, 0, 512); gr.addColorStop(0, "#ffb86b"); gr.addColorStop(0.55, "#ffe2b0"); gr.addColorStop(1, "#ffe2b0"); g.fillStyle = gr; g.fillRect(0, 0, 1024, 512);
  g.fillStyle = "#fff5d6"; g.beginPath(); g.arc(760, 150, 60, 0, Math.PI * 2); g.fill();
  const dune = (y: number, c: string, a: number) => { g.fillStyle = c; g.beginPath(); g.moveTo(0, 512); for (let x = 0; x <= 1024; x += 16) g.lineTo(x, y + Math.sin(x / 140 + a) * 40 + Math.sin(x / 47 + a) * 12); g.lineTo(1024, 512); g.fill(); };
  dune(300, "#e9a75a", 0); dune(360, "#d58a3e", 2); dune(430, "#b96f2c", 4); });
export function imax(): World {
  const w = newWorld("imax", "#0c1426", "IMAX");
  const R = w.root;
  R.add(ground(40, 40, "#4a5a8a"));
  R.add(blk(44, 16, 0.4, "#33427a", 0, 8, -14.5), blk(0.4, 16, 40, "#3a4a86", -13, 8, 0), blk(0.4, 16, 40, "#3a4a86", 13, 8, 0));
  // the giant curved screen
  const tex = duneTex();
  const scr = new THREE.Mesh(new THREE.CylinderGeometry(20, 20, 10, 48, 1, true, -0.5, 1.0), new THREE.MeshBasicMaterial({ map: tex, side: THREE.BackSide }));
  scr.position.set(0, 7, 6); scr.rotation.y = Math.PI; R.add(scr);
  const imaxTag = plainSign("IMAX", 2.6, 0.9, "#0a2a6b", "#ffffff"); imaxTag.position.set(0, 12.8, -13.6); R.add(imaxTag); w.signs.push(imaxTag);
  // seat rows behind the hero
  for (let r = 0; r < 5; r++) for (const k of [-11, -10, -9, -8, -7, 7, 8, 9, 10, 11]) { const sg = new THREE.Group(); sg.position.set(k * 0.9, r * 0.45, -3 + r * 1.3); sg.add(blk(0.75, 0.5, 0.6, "#3a4a8a", 0, 0.25, 0), blk(0.75, 0.8, 0.12, "#3a4a8a", 0, 0.7, 0.3)); R.add(sg); }
  // the map of America on an easel: screens pop up across it on "every"
  const map = new THREE.Group(); R.add(map);
  const us = new THREE.Shape(); [[-2.2, 0.6], [-1.6, 1.0], [0.6, 1.05], [1.6, 0.9], [2.1, 1.1], [2.3, 0.5], [1.6, 0.0], [1.2, -0.7], [0.4, -0.5], [-0.4, -0.9], [-1.4, -0.5], [-2.2, -0.2]].forEach(([x, y], i) => (i ? us.lineTo(x, y) : us.moveTo(x, y)));
  const usM = mesh(new THREE.ExtrudeGeometry(us, { depth: 0.12, bevelEnabled: false }), toonMat("#4f9a7a"), 0, 0, 0); map.add(usM);
  const pins: THREE.Object3D[] = []; [[-1.7, 0.3], [-0.9, 0.6], [0.1, 0.2], [0.9, 0.6], [1.7, 0.6], [-0.6, -0.4], [0.7, -0.3], [1.4, 0.1]].forEach(([x, y]) => { const s = new THREE.Group(); s.position.set(x, y, 0.14); const sc = new THREE.Mesh(new THREE.PlaneGeometry(0.5, 0.3), new THREE.MeshBasicMaterial({ map: tex })); s.add(blk(0.56, 0.36, 0.04, "#111", 0, 0, -0.02), sc); map.add(s); pins.push(s); });
  w.screen.push({ obj: map, shots: [0], ny: 0.38, wNdc: 0.62 }); map.userData.w0 = 4.6;
  // hero 1: Raj lifts the DUNE reel off a cart onto the projector
  const raj = actor(w, "raj", { body: "#24324f", legs: "#1b1b24", skin: "#94582f", hat: "hair", hair: "#111", glasses: "round", shirt: "#f4efe6" }, [-1.2, 0, -4.0], 0.3);
  const reel = filmReel(0.42, "#c9ced8", "DUNE"); R.add(reel);
  const cart = new THREE.Group(); cart.position.set(-2.3, 0, -3.6); R.add(cart); cart.add(blk(0.9, 0.5, 0.6, "#5a6378", 0, 0.45, 0)); for (const [x, z] of [[-0.35, -0.25], [0.35, -0.25], [-0.35, 0.25], [0.35, 0.25]]) cart.add(cyl(0.08, 0.08, 0.06, "#111", x, 0.08, z));
  const proj = new THREE.Group(); proj.position.set(-3.6, 0, -5.4); R.add(proj); proj.add(blk(0.9, 1.2, 1.4, "#3c4250", 0, 0.6, 0), blk(0.5, 0.5, 0.7, "#2a2e38", 0, 1.45, 0.2)); const lens = cyl(0.18, 0.22, 0.4, toonMat("#cfe8ff", { emissive: "#cfe8ff", emissiveIntensity: 1.5 }), 0, 1.45, -0.6); lens.rotation.x = Math.PI / 2; proj.add(lens);
  const beam = new THREE.Mesh(new THREE.ConeGeometry(2.6, 14, 20, 1, true), new THREE.MeshBasicMaterial({ color: "#fff2d0", transparent: true, opacity: 0.09, depthWrite: false, side: THREE.DoubleSide })); beam.userData.noOcc = true; beam.rotation.x = Math.PI / 2; beam.position.set(-3.6, 2.6, -7.4); beam.visible = false; R.add(beam);
  // hero 2: Kim walks the DOOMSDAY film case to the IMAX door; the shutter slams on "none"
  const kim = actor(w, "kim", { body: "#3b1f6b", legs: "#1b1b24", skin: "#f6d3b3", hat: "cap", hatColor: "#c9a8ff", hair: "#7a4a20" }, [5.5, 0, -6]);
  const caseO = new THREE.Group(); caseO.add(blk(0.6, 0.42, 0.16, "#2a1450", 0, -0.24, 0, 0.01)); const ct = plainSign("DOOMSDAY", 0.56, 0.14, "#c9a8ff", "#12081f"); ct.position.set(0, -0.22, 0.09); caseO.add(ct); R.add(caseO);
  const door = new THREE.Group(); door.position.set(5.6, 0, -10.4); R.add(door); door.add(blk(3.4, 3.4, 0.4, "#c8102e", 0, 1.7, 0)); const dt = plainSign("IMAX:\nDUNE ONLY", 1.8, 0.7, "#ffcf7a", "#4a2c12"); dt.position.set(0, 2.85, 0.25); door.add(dt); w.signs.push(dt);
  const shutter = blk(2.6, 2.4, 0.1, "#4a3350", 0, 1.2, 0.3); door.add(shutter);
  const xo = new THREE.Group(); for (const s of [1, -1]) { const b = blk(1.4, 0.26, 0.1, toonMat("#ff2d3d", { emissive: "#ff2d3d", emissiveIntensity: 0.5 })); b.rotation.z = s * 0.785; xo.add(b); } xo.position.set(5.6, 1.7, -10.0); R.add(xo);
  // usher in the back sweeps the aisle (busy)
  const sweep = walker(w, "sw", FAN("#c8102e", "#d9a066", "#111"), [-9, 0, -9.5], [2, 0, -9.5], 1.0, 0.2);
  // Dune fans stream into the IMAX door until the shutter drops
  const dfans = [actor(w, "d1", FAN("#d9a35b", "#8d5524", "#111")), actor(w, "d2", FAN("#e0c341", "#ffe0cc", "#7a4a20", "cap")), actor(w, "d3", FAN("#b07a3a", "#c68642", "#111"))];
  w.tools = { raj: [reel, cart], kim: [caseO] };
  lights(R, [4, 12, 10], "#fff4e6", 2.1, "#c9d6ff", "#5a6890", 2.0, 18);
  const hall = new THREE.PointLight("#ffe2b8", 40, 26, 1.2); hall.position.set(0, 7, -4); R.add(hall);
  w.shots = [
    { hero: "raj", act: "pickup", rel: { az: [4, 28], d: [7.4, 6.6], h: [0.8, 1.3], ly: 1.9, sx: -0.28 } },
    { hero: "kim", act: "walk", rel: { az: [-36, -18], d: [9.2, 8.4], h: [3.0, 2.7], ly: 2.0, sx: 0.2 } },
  ];
  w.tick = (c) => {
    const t = c.t; sweep(t);
    act(w, "raj", t * 1.35, "pickup", "grin"); hold(R, raj, reel, 0.5, 1.0); reel.rotation.y = 0.35 + Math.PI / 2; reel.rotation.z = t * 2;
    const ke = c.at("every"); popTo(map, c.pop("every", 0.15)); pins.forEach((p, i) => popTo(p, clamp01((t - ke - 0.25 - i * 0.12) / 0.25)));
    const kt0 = c.dur / 2, kp = path([5.4, 0, -8.6], [4.6, 0, -2.0], Math.max(0, t - kt0), 1.8); kim.root.position.set(...kp.p); kim.root.rotation.y = kp.yaw; act(w, "kim", t, "walk", t > c.at("none") ? "shock" : "smile"); inHand(R, kim, caseO, "r", 0.02);
    kim.root.visible = caseO.visible = t >= kt0 - 0.04; raj.root.visible = reel.visible = t < kt0;
    const tn = c.at("none") - 0.35;
    dfans.forEach((ch, i) => { const u = (t - kt0 + i * 0.55) / 1.6; ch.root.visible = t >= kt0 - 0.04 && u > 0 && u < 1 && t < tn; const pth = path([7.6 + i * 0.4, 0, -5.4 - i * 0.3], [5.6, 0, -10.0], Math.max(0, u) * 1.6, 3.4); ch.root.position.set(...pth.p); ch.root.rotation.y = pth.yaw; act(w, `d${i + 1}`, t, "walk", "smile"); });
    const kn = ease((t - c.at("none") + 0.35) / 0.3); shutter.position.y = 1.2 + 2.4 * (1 - kn); popTo(xo, c.pop("none"));
  };
  return w;
}

// ============================================================ 4. The desert film set: a $270M pile, the $700M break-even goal
export function desert(): World {
  const w = newWorld("desert", "#ffcf8a", "$270M");
  const R = w.root;
  R.add(skyDome("#ff9e4a", "#ffe6b8"));
  R.add(ground(120, 120, "#e8b46a"));
  const dr = rnd(11); for (let i = 0; i < 14; i++) { const d = mesh(new THREE.SphereGeometry(6 + dr() * 6, 18, 10), toonMat(i % 2 ? "#e0a659" : "#d39550"), (dr() - 0.5) * 90, -3.5, -18 - dr() * 40); d.scale.set(1.6, 0.6, 1); R.add(d); }
  const sun = sph(4, toonMat("#fff2c0", { emissive: "#fff2c0", emissiveIntensity: 1.2 }), 22, 18, -70); R.add(sun);
  // film gear: camera on a tripod, a big light, a director's chair
  const camG = new THREE.Group(); camG.position.set(3.4, 0, -0.6); camG.rotation.y = -0.6; R.add(camG);
  for (let k = 0; k < 3; k++) { const lg = cyl(0.03, 0.03, 1.7, "#333", Math.cos((k * 2 * Math.PI) / 3) * 0.3, 0.8, Math.sin((k * 2 * Math.PI) / 3) * 0.3); lg.rotation.z = Math.cos((k * 2 * Math.PI) / 3) * 0.2; camG.add(lg); }
  camG.add(blk(0.5, 0.5, 0.9, "#22252d", 0, 1.85, 0)); const cl = cyl(0.16, 0.2, 0.4, "#111", 0, 1.85, 0.6); cl.rotation.x = Math.PI / 2; camG.add(cl); const camReel = filmReel(0.22, "#555"); camReel.position.set(0, 2.25, -0.1); camReel.rotation.y = Math.PI / 2; camG.add(camReel);
  const lamp = new THREE.Group(); lamp.position.set(3.8, 0, -3.4); R.add(lamp); lamp.add(cyl(0.05, 0.05, 2.6, "#333", 0, 1.3, 0)); const lh = cyl(0.5, 0.4, 0.5, toonMat("#fff6d8", { emissive: "#fff6d8", emissiveIntensity: 1 }), 0, 2.7, 0.1); lh.rotation.x = 1.2; lamp.add(lh);
  const chair = new THREE.Group(); chair.position.set(5.8, 0, -1.4); R.add(chair); chair.add(blk(0.6, 0.06, 0.5, "#222", 0, 0.7, 0), blk(0.6, 0.5, 0.05, "#222", 0, 1.0, -0.25)); const dirT = plainSign("DIRECTOR", 0.56, 0.16, "#222", "#ffffff"); dirT.position.set(0, 1.0, -0.22); chair.add(dirT);
  for (const [x, z] of [[-0.28, -0.22], [0.28, -0.22], [-0.28, 0.22], [0.28, 0.22]]) chair.add(blk(0.04, 0.7, 0.04, "#6b4423", x, 0.35, z));
  // the $270M money pile (grows on "270")
  const pile = cashPile(90, 5, 2.2, 1.7); pile.g.position.set(1.9, 0, -2.4); R.add(pile.g);
  const coins: THREE.Mesh[] = []; for (let k = 0; k < 5; k++) { const cn = cyl(0.16, 0.16, 0.05, toonMat("#ffc93c", { emissive: "#ffb300", emissiveIntensity: 0.3 }), 0, 0, 0, 14); R.add(cn); coins.push(cn); }
  // the break-even goal: a tall pole with a $700M flag; the cash tower Ines builds is far below it
  const goal = new THREE.Group(); goal.position.set(7.6, 0, -4.6); goal.rotation.y = -0.98; R.add(goal);
  goal.add(cyl(0.08, 0.08, 4.6, "#ffffff", 0, 2.3, 0));
  const flag = plainSign("$700M", 2.2, 1.0, "#c8102e", "#ffffff", false, "#ffffff"); flag.position.set(1.15, 4.1, 0); goal.add(flag); w.signs.push(flag);
  const be = plainSign("BREAK EVEN", 2.0, 0.42, "#ffffff", "#c8102e"); be.position.set(1.05, 3.3, 0); goal.add(be); w.signs.push(be);
  const towerB = new THREE.Group(); towerB.position.set(-1.05, 0, -3.6); R.add(towerB);
  const tb: THREE.Object3D[] = []; for (let row = 0; row < 14; row++) for (let k = 0; k < 2; k++) { const c0 = cash(1); c0.position.set(0, row * 0.17, k * 0.32 - 0.16); towerB.add(c0); tb.push(c0); }
  // hero 1: Omar shovels coins onto the pile
  const omar = actor(w, "omar", { body: "#2f6d8f", legs: "#3b3b3b", skin: "#6a3b25", hat: "hardhat", hatColor: "#ffd23f", shirt: "#ffffff" }, [-0.2, 0, -0.4], 0.5);
  const scoop = new THREE.Group(); scoop.add(mesh(new THREE.SphereGeometry(0.26, 14, 10), toonMat("#c9a36a"), 0, 0.22, 0)); const sTag = plainSign("$", 0.2, 0.2, "#2f7a46", "#ffffff"); sTag.position.set(0, 0.24, 0.26); scoop.add(sTag); R.add(scoop);
  // hero 2: Ines stacks bricks on the tower toward the far-away goal
  const ines = actor(w, "ines", { body: "#c8102e", legs: "#2b3440", skin: "#e8bf94", hat: "hair", hair: "#3b2416" }, [-0.2, 0, -3.4], -1.3);
  const brick = cash(1); R.add(brick);
  // hero 3: Ben, the producer, counts the budget beside the camera
  const ben = actor(w, "ben", { body: "#4a4f5c", jacket: "#4a4f5c", legs: "#2e313b", skin: "#ffe0cc", hat: "fedora", hatColor: "#2b2b2b", shirt: "#ffffff", tie: "#c8102e" }, [4.4, 0, 0.7], -0.7);
  const bills = new THREE.Group(); for (let k = 0; k < 4; k++) bills.add(blk(0.36, 0.012, 0.18, "#8fbf7a", 0, k * 0.014, 0)); R.add(bills);
  // a crew member pushes the camera dolly in the back (busy)
  const crew = walker(w, "crew", FAN("#3a3a3a", "#c68642", "#111", "cap"), [-10, 0, -8], [6, 0, -8], 0.9, 0.1);
  w.tools = { omar: [scoop, pile.g], ines: [brick, towerB], ben: [bills] };
  lights(R, [10, 16, 8], "#fff0d4", 2.2, "#fff0e0", "#c8935a", 1.5, 22);
  w.shots = [
    { hero: "omar", act: "pickup", rel: { az: [6, 30], d: [7.8, 6.8], h: [1.4, 1.8], ly: 1.6, sx: -0.28 } },
    { hero: "ines", act: "place", rel: { az: [-60, -84], d: [8.2, 7.4], h: [0.6, 1.0], ly: 2.4, sx: 0.3 } },
    { hero: "ben", act: "count", rel: { az: [-30, -52], d: [7.6, 6.8], h: [1.6, 1.4], ly: 1.9, sx: 0.32 } },
  ];
  w.tick = (c) => {
    const t = c.t; crew(t); camReel.rotation.x = t * 3;
    act(w, "omar", t * 1.4, "pickup", "grin"); hold(R, omar, scoop, 0.44, 0.5); omar.root.visible = scoop.visible = t < c.dur / 3 + 0.2;
    const k270 = clamp01((t - c.at("270") + 0.1) / 0.9); pile.g.scale.setScalar(0.25 + 0.75 * ease(k270)); pile.g.visible = true;
    coins.forEach((cn, i) => { const u = ((t * 1.1 + i / 5) % 1); cn.position.set(-0.4 + u * 2.0, 1.4 + u * 1.8 - u * u * 2.6, -1.6 + u * 0.4); cn.rotation.set(u * 9, u * 4, 0); });
    act(w, "ines", t, "place", "focus"); ines.root.userData.reachY = 1.35; const bk = ((t * 7) / (Math.PI * 2)) % 1; inHand(R, ines, brick, "r", -0.1);
    const rows = 4 + Math.floor(clamp01((t - c.at("needs")) / 2.5) * 10); tb.forEach((b, i) => { b.visible = Math.floor(i / 2) < rows; });
    void bk;
    act(w, "ben", t, "count", "smug"); hold(R, ben, bills, 0.0, 0.0);
    popTo(goal, c.pop("700"));
  };
  return w;
}

// ============================================================ 5. The split: a giant ticket tears in half (theater / studio truck); ads go up across town
export function split(): World {
  const w = newWorld("split", "#bfe8e4", "HALF");
  const R = w.root;
  R.add(skyDome("#7fd6e6", "#e6fbf6"));
  R.add(ground(80, 80, "#9fb0a8"));
  const road = blk(80, 0.04, 6, "#4a4f55", 0, 0.02, 3.5); road.castShadow = false; R.add(road);
  for (let x = -38; x < 40; x += 4) { const ln = blk(2, 0.01, 0.15, "#f6f0d0", x, 0.045, 3.5); ln.castShadow = false; R.add(ln); }
  // the THEATER kiosk (left) and the STUDIO truck (right), close enough to share the frame with Sofia
  const kiosk = new THREE.Group(); kiosk.position.set(-1.6, 0, -4.0); kiosk.rotation.y = 0.3; R.add(kiosk);
  kiosk.add(blk(1.8, 2.0, 1.4, "#e85d3a", 0, 1.0, 0, 0.02), blk(2.0, 0.25, 1.6, "#ffd23f", 0, 2.12, 0));
  const kt = plainSign("THEATER", 1.7, 0.45, "#ffffff", "#e85d3a"); kt.position.set(0, 1.65, 0.72); kiosk.add(kt); w.signs.push(kt);
  const slot = blk(1.0, 0.12, 0.1, "#1a1a1a", 0, 1.15, 0.72); kiosk.add(slot);
  const truck = new THREE.Group(); truck.position.set(2.0, 0, -4.6); truck.rotation.y = -0.25; truck.scale.setScalar(0.7); R.add(truck);
  truck.add(blk(3.0, 2.2, 2.0, "#2b3a67", 0, 1.5, 0, 0.02), blk(1.0, 1.4, 1.9, "#2b3a67", 2.0, 1.1, 0, 0.02));
  const st = plainSign("STUDIO", 2.4, 0.7, "#ffd23f", "#2b3a67"); st.position.set(-0.1, 1.8, 1.02); truck.add(st); w.signs.push(st);
  for (const [x, z] of [[-1.0, 1.0], [-1.0, -1.0], [2.0, 1.0], [2.0, -1.0]] as [number, number][]) { const wh = cyl(0.42, 0.42, 0.3, "#1b1b1b", x, 0.42, z); wh.rotation.x = Math.PI / 2; truck.add(wh); }
  // the giant ticket over Sofia's head: two halves that tear apart on "half" (left half to the theater, right half to the studio)
  const halfL = new THREE.Group(), halfR = new THREE.Group(); R.add(halfL, halfR);
  const mkHalf = (g: THREE.Group, txt: string, side: number) => { const tex = canvasTex(256, 256, (c) => { c.fillStyle = "#ffd23f"; c.fillRect(0, 0, 256, 256); c.fillStyle = "#c8102e"; c.textAlign = "center"; c.textBaseline = "middle"; c.font = "900 70px Arial Black, Arial"; c.fillText(txt, 128, 128); c.strokeStyle = "#c8102e"; c.setLineDash([12, 8]); c.lineWidth = 8; c.beginPath(); c.moveTo(side < 0 ? 250 : 6, 0); c.lineTo(side < 0 ? 250 : 6, 256); c.stroke(); });
    const m = new THREE.Mesh(new THREE.BoxGeometry(1.2, 1.2, 0.03), [toonMat("#ffd23f"), toonMat("#ffd23f"), toonMat("#ffd23f"), toonMat("#ffd23f"), toonMat("#ffffff", { map: tex }), toonMat("#ffffff", { map: tex })]); m.position.x = side * 0.6; g.add(m); };
  mkHalf(halfL, "50%", -1); mkHalf(halfR, "50%", 1);
  // ads across town: billboards behind the street pop up on "ads"; a bus with an ad drives behind them
  const boards: THREE.Object3D[] = [];
  [["DUNE: PART THREE", "#4a2c12", "#ffcf7a", -1.9, -11], ["AVENGERS: DOOMSDAY", "#12081f", "#c9a8ff", 1.9, -12.0], ["DUNE: PART THREE", "#4a2c12", "#ffcf7a", 5.6, -13], ["AVENGERS: DOOMSDAY", "#12081f", "#c9a8ff", -5.6, -13]].forEach(([tx, bg, fg, x, z]) => {
    const b = new THREE.Group(); b.position.set(x as number, 0, z as number); R.add(b); b.add(cyl(0.12, 0.12, 2.6, "#555", 0, 1.3, 0)); const p = plainSign((tx as string).replace(": ", ":\n"), 3.0, 1.5, bg as string, fg as string, false, "#ffffff"); p.position.set(0, 3.4, 0.1); b.add(p, blk(3.2, 1.7, 0.15, "#333", 0, 3.4, -0.05)); boards.push(b); });
  for (let i = 0; i < 5; i++) { const h = 7 + (i % 3) * 3; const bd = blk(5, h, 5, ["#d9c8a8", "#a8c8d9", "#c8a8d9", "#d9a8a8", "#a8d9b4"][i], -18 + i * 9, h / 2, -22); R.add(bd); }
  const bus = new THREE.Group(); R.add(bus); bus.add(blk(6, 2.4, 2.2, "#f2f2f2", 0, 1.5, 0, 0.02)); for (const x of [-2, 2]) for (const z of [1.1, -1.1]) { const wh = cyl(0.45, 0.45, 0.3, "#1b1b1b", x, 0.45, z); wh.rotation.x = Math.PI / 2; bus.add(wh); }
  const busAd = plainSign("NOW SHOWING", 4, 0.9, "#c8102e", "#ffffff"); busAd.position.set(0, 1.7, 1.12); bus.add(busAd); w.signs.push(busAd);
  // hero 1: Sofia throws (the halves leave her hands on "half")
  const stub = ticket("TICKET", "#ffd23f", "#c8102e", 0.42); R.add(stub);
  const sofia = actor(w, "sofia", { body: "#e85d3a", legs: "#2b3440", skin: "#d9a066", hat: "hair", hair: "#1a1a1a", shirt: "#ffffff" }, [0.3, 0, 0.2], 0.1);
  // hero 2: Leo runs toward the lens with a poster roll as the billboards go up behind him
  const leo = actor(w, "leo", { body: "#f2b705", legs: "#2b3440", skin: "#8d5524", hat: "hardhat", hatColor: "#ff7a00" }, [0, 0, -7], 0);
  const roll = new THREE.Group(); const rl = cyl(0.1, 0.1, 0.7, "#f4efe6", 0, 0, 0); rl.rotation.z = Math.PI / 2; roll.add(rl); R.add(roll);
  w.tools = { sofia: [stub, halfR, halfL], leo: [roll] };
  lights(R, [6, 16, 10], "#fffaf0", 2.0, "#e8fbff", "#8aa094", 1.6, 24);
  w.shots = [
    { hero: "sofia", act: "walk", rel: { az: [-12, 8], d: [10.4, 9.6], h: [2.6, 2.4], ly: 1.9, sx: 0.0 } },
    { hero: "leo", act: "run", rel: { az: [40, 24], d: [8.4, 7.6], h: [2.2, 2.0], ly: 1.7, sx: 0.22 } },
  ];
  w.tick = (c) => {
    const t = c.t, bt = c.dur / 2;
    const sp = path([0.3, 0, -2.6], [0.3, 0, 0.9], t, 1.9); sofia.root.position.set(...sp.p); sofia.root.rotation.y = sp.yaw; act(w, "sofia", t, "walk", "grin"); inHand(R, sofia, stub, "r", -0.1); sofia.root.visible = stub.visible = t < bt;
    const th = c.at("half"), kh = ease((t - th) / 0.7);
    // the halves hang over her head, tear on "half", then fly: left into the theater's slot, right into the truck
    const top: V3 = [sp.p[0], 3.0, sp.p[2]];
    if (t < th) { halfL.position.set(top[0] - 0.02, top[1], top[2]); halfR.position.set(top[0] + 0.02, top[1], top[2]); halfL.rotation.set(0, 0, 0); halfR.rotation.set(0, 0, 0); halfL.scale.setScalar(1); halfR.scale.setScalar(1); }
    else {
      const kL: V3 = [-1.4, 1.2, -3.2], kR: V3 = [1.8, 1.6, -3.8];
      const pl = lerp3([top[0] - 0.3, top[1], top[2]], kL, kh), pr = lerp3([top[0] + 0.3, top[1], top[2]], kR, kh);
      halfL.position.set(pl[0], pl[1] + Math.sin(kh * Math.PI) * 0.9, pl[2]); halfR.position.set(pr[0], pr[1] + Math.sin(kh * Math.PI) * 0.9, pr[2]);
      halfL.rotation.set(0, 0, kh * 1.2); halfR.rotation.set(0, 0, -kh * 1.2); halfL.scale.setScalar(1 - 0.6 * kh); halfR.scale.setScalar(1 - 0.6 * kh);
      halfL.visible = halfR.visible = kh < 0.999 && t < bt;
    }
    truck.position.x = 2.0 + Math.max(0, t - th - 0.9) * 1.5;
    kiosk.visible = truck.visible = t < bt;
    const lp = path([-0.6, 0, -8.0], [0.6, 0, -2.0], Math.max(0, t - bt), 3.2); leo.root.position.set(...lp.p); leo.root.rotation.y = lp.yaw; act(w, "leo", t, "run", "grin"); inHand(R, leo, roll, "r", 0.0);
    leo.root.visible = roll.visible = t >= bt - 0.04;
    boards.forEach((b, i) => popTo(b, clamp01((t - c.at("ads") - i * 0.15) / 0.3)));
    bus.position.set(-14 + ((t * 4) % 30), 0, -16.5);
  };
  return w;
}

// ============================================================ 6. Two movies fight, the theater wins: two crowds stream in, cash pours into the till, a crown drops
export function lobby(): World {
  const w = newWorld("lobby", "#2b1e3a", "2 MOVIES");
  const R = w.root;
  R.add(ground(40, 40, "#b0505f"));
  for (let x = -12; x <= 12; x += 1.5) { const s = blk(0.06, 0.01, 40, "#c26674", x, 0.006, 0); s.castShadow = false; R.add(s); }
  R.add(blk(26, 8, 0.4, "#7a5ab0", 0, 4, -8), blk(0.4, 8, 20, "#6e50a4", -10, 4, 0), blk(0.4, 8, 20, "#6e50a4", 10, 4, 0));
  for (let x = -8; x <= 8; x += 4) R.add(blk(1.6, 0.1, 0.6, toonMat("#fff1c4", { emissive: "#fff1c4", emissiveIntensity: 1.2 }), x, 7.8, -3));
  // two doors: DUNE (left) and DOOMSDAY (right) with arrows
  const dL = new THREE.Group(); dL.position.set(-1.6, 0, -7.7); R.add(dL); dL.add(blk(2.0, 3.4, 0.2, toonMat("#ffe0a8", { emissive: "#ffd08a", emissiveIntensity: 0.5 }), 0, 2, 0)); const sL = plainSign("DUNE", 1.6, 0.6, "#4a2c12", "#ffcf7a", true); sL.position.set(0, 3.9, 0.15); dL.add(sL); w.signs.push(sL);
  const dR = new THREE.Group(); dR.position.set(1.6, 0, -7.7); R.add(dR); dR.add(blk(2.0, 3.4, 0.2, toonMat("#e4d6ff", { emissive: "#cdb8ff", emissiveIntensity: 0.5 }), 0, 2, 0)); const sR = plainSign("DOOMSDAY", 1.6, 0.6, "#12081f", "#c9a8ff", true); sR.position.set(0, 3.9, 0.15); dR.add(sR); w.signs.push(sR);
  // the concession counter / till in the middle
  const counter = new THREE.Group(); counter.position.set(4.75, 0, -1.0); R.add(counter);
  counter.add(blk(0.7, 1.0, 0.45, "#c8102e", 0, 0.5, 0, 0.01), blk(0.8, 0.06, 0.55, "#ffd23f", 0, 1.03, 0));
  const register = new THREE.Group(); register.position.set(0, 1.06, -0.05); counter.add(register); register.add(blk(0.5, 0.32, 0.45, "#1e1e28", 0, 0.16, 0)); const scrn = plainSign("$$$", 0.4, 0.2, "#0b2a14", "#7cff8a", true); scrn.position.set(0, 0.42, 0.1); scrn.rotation.x = -0.4; register.add(scrn);
  // cash streams: bills fly in from both doors to the counter
  const streams: THREE.Object3D[] = []; for (let k = 0; k < 10; k++) { const b = blk(0.36, 0.012, 0.18, "#8fbf7a"); b.castShadow = false; R.add(b); streams.push(b); }
  // crown for the winner (drops on "wins")
  const crown = new THREE.Group(); R.add(crown); const gold = toonMat("#ffc93c", { emissive: "#ffb300", emissiveIntensity: 0.4 });
  crown.add(cyl(0.2, 0.2, 0.14, gold, 0, 0.07, 0, 20)); for (let k = 0; k < 5; k++) { const a = (k / 5) * Math.PI * 2; const sp = mesh(new THREE.ConeGeometry(0.05, 0.16, 6), gold, Math.cos(a) * 0.18, 0.2, Math.sin(a) * 0.18); crown.add(sp); }
  // hero 1: Mia (manager) carries the cash box across the lobby between the two crowds
  const mia = actor(w, "mia", { body: "#1f1f2a", jacket: "#1f1f2a", legs: "#1b1b24", skin: "#a8683a", hat: "hair", hair: "#0c0c0c", shirt: "#ffd23f" }, [-2, 0, 0.6]);
  const box = new THREE.Group(); box.add(blk(0.6, 0.34, 0.4, "#2f7a46", 0, 0.17, 0, 0.01)); const bt = plainSign("$", 0.22, 0.22, "#ffd23f", "#2f7a46"); bt.position.set(0, 0.2, 0.21); box.add(bt); R.add(box);
  // hero 2: Theo rings up sales at the register as both crowds pour in
  const theo = actor(w, "theo", { body: "#c8102e", legs: "#1b1b24", skin: "#f9d7c0", hat: "cap", hatColor: "#ffd23f", hair: "#a0522d" }, [4.75, 0, -1.65], 0.0);
  const crowd = [walker(w, "c1", FAN("#e0a040", "#8d5524", "#111"), [-5, 0, -1], [-1.8, 0, -7.4], 1.3, 0.0), walker(w, "c2", FAN("#d9b45a", "#f6d3b3", "#5a3a22"), [-6, 0, -2], [-1.4, 0, -7.4], 1.3, 0.5), walker(w, "c3", FAN("#b07a3a", "#c68642", "#111", "cap"), [-4.5, 0, 0], [-2.0, 0, -7.4], 1.3, 0.25),
    walker(w, "c4", FAN("#8a5bd1", "#4a2a17", "#111"), [2.6, 0, -3.0], [1.8, 0, -7.4], 1.3, 0.1), walker(w, "c5", FAN("#6b3bd1", "#e8bf94", "#2a1a10"), [3.2, 0, -3.6], [1.4, 0, -7.4], 1.3, 0.6), walker(w, "c6", FAN("#a07bff", "#ffe0cc", "#c9893a", "cap"), [2.2, 0, -2.6], [2.0, 0, -7.4], 1.3, 0.35)];
  const tbill = blk(0.36, 0.012, 0.18, "#8fbf7a"); R.add(tbill);
  w.tools = { mia: [box], theo: [tbill, register] };
  lights(R, [3, 12, 8], "#fff0e0", 2.2, "#ffe8f6", "#8a4a5a", 2.1, 16);
  w.shots = [
    { hero: "mia", act: "carry", rel: { az: [-10, 8], d: [9.6, 9.0], h: [1.4, 1.6], ly: 2.3, sx: 0.0 } },
    { hero: "theo", act: "place", rel: { az: [22, 40], d: [8.2, 7.6], h: [2.4, 2.2], ly: 1.5, sx: -0.16 } },
  ];
  w.tick = (c) => {
    const t = c.t; crowd.forEach((f) => f(t));
    const p = path([-0.2, 0, -5.4], [0.6, 0, 0.6], t, 2.2); mia.root.position.set(...p.p); mia.root.rotation.y = p.yaw; mia.root.visible = box.visible = t < c.dur / 2; act(w, "mia", t, "carry", "grin"); hold(R, mia, box, 0.34, 0.5);
    act(w, "theo", t, "place", "laugh"); theo.root.userData.reachY = 1.1; inHand(R, theo, tbill, "r", -0.02);
    streams.forEach((b, i) => { const u = ((t * 0.7 + i / 10) % 1), s = i % 2 ? 1 : -1; b.position.set(s * 1.6 * (1 - u) + 4.75 * u, 2.2 + Math.sin(u * Math.PI) * 2.2 - 1.0 * u, -6.5 * (1 - u) + -1.0 * u); b.rotation.set(u * 8, u * 5 + i, u * 3); });
    // the crown drops onto Theo's cap on "wins"
    const kw = ease((t - c.at("wins") + 0.1) / 0.45); theo.root.updateMatrixWorld(true); const hc = theo.headFrame().c; R.worldToLocal(_b.copy(hc));
    crown.visible = t > c.at("wins") - 0.1; theo.root.visible = counter.visible = t >= c.dur / 2 - 0.04; crown.position.set(_b.x, _b.y + 0.32 + 2.5 * (1 - kw), _b.z); crown.rotation.y = t * 1.5;
  };
  return w;
}

// ============================================================ 7. Sunday: the scoreboard spins question marks, the sun comes up; a kid picks a ticket
export function sunday(): World {
  const w = newWorld("sunday", "#bfe3ff", "SUNDAY");
  const R = w.root;
  R.add(skyDome("#5fb4ff", "#fff1d0"));
  R.add(ground(80, 80, "#7cc36a"));
  const plaza = blk(20, 0.04, 14, "#e9e1d0", 0, 0.02, -2); plaza.castShadow = false; R.add(plaza);
  const sun = sph(2.4, toonMat("#ffe27a", { emissive: "#ffd24a", emissiveIntensity: 1.1 }), 3.5, 0, -26); R.add(sun);
  for (let i = 0; i < 6; i++) { const t0 = new THREE.Group(); t0.position.set(-14 + i * 5.5, 0, -14); t0.add(cyl(0.15, 0.2, 1.2, "#6b4423", 0, 0.6, 0), sph(1.1, "#3f9a4f", 0, 1.9, 0)); R.add(t0); }
  // the scoreboard: DUNE vs DOOMSDAY, each with a spinning "?" drum
  const sb = new THREE.Group(); sb.position.set(0, 0, -7); R.add(sb);
  sb.add(blk(0.3, 1.8, 0.3, "#444", -2.6, 0.9, 0), blk(0.3, 1.8, 0.3, "#444", 2.6, 0.9, 0), blk(6.0, 3.2, 0.4, "#15151f", 0, 3.3, 0, 0.02));
  const hL = plainSign("DUNE", 2.3, 0.6, "#4a2c12", "#ffcf7a"); hL.position.set(-1.4, 4.4, 0.22); sb.add(hL); w.signs.push(hL);
  const hR = plainSign("DOOMSDAY", 2.3, 0.6, "#12081f", "#c9a8ff"); hR.position.set(1.4, 4.4, 0.22); sb.add(hR); w.signs.push(hR);
  const drums: THREE.Object3D[] = [];
  for (const x of [-1.4, 1.4]) { const d = new THREE.Group(); d.position.set(x, 3.35, 0.24); sb.add(d); const q = textPlane("?", 2.0, 1.3, { bg: "#0b0b12", fg: "#ffd23f", glow: true, radius: 0.1 }); d.add(q); drums.push(d); }
  const sbBulbs = bulbs(16, 5.7, 4.95, 0.25, "#ffffff"); sb.add(sbBulbs.g);
  // a calendar sign that turns to SUNDAY
  const cal = new THREE.Group(); cal.position.set(0, 2.05, -6.75); R.add(cal);
  const calT = plainSign("SUNDAY", 1.8, 0.5, "#ffffff", "#c8102e", false, "#c8102e"); cal.add(calT); w.signs.push(calT);
  // two giant tickets that pop either side on "Dune or Doomsday?"
  const bigL = ticket("DUNE", "#ffcf7a", "#4a2c12", 1.5), bigR = ticket("DOOMSDAY", "#c9a8ff", "#12081f", 1.5); R.add(bigL, bigR);
  // the hero: Noah walks in holding both tickets, then dances, holding them up
  const noah = actor(w, "noah", { body: "#3b6fd1", legs: "#2b3440", skin: "#f1c9a5", hat: "cap", hatColor: "#ff5d73", hair: "#5a3a22" }, [0, 0, 1], 0, 0.85);
  const two = new THREE.Group(); const ta = ticket("DUNE", "#ffcf7a", "#4a2c12", 0.3), tb = ticket("DOOMSDAY", "#c9a8ff", "#12081f", 0.3); tb.position.set(0.06, 0.07, 0.02); two.add(ta, tb); R.add(two);
  const fam = [walker(w, "p1", FAN("#d1793b", "#6a3b25", "#111"), [-12, 0, -1], [12, 0, -1.5], 1.0, 0.2), walker(w, "p2", FAN("#2fb5a8", "#ffe0cc", "#c9893a"), [12, 0, -2.6], [-12, 0, -2.2], 1.1, 0.6)];
  w.tools = { noah: [two] };
  lights(R, [-6, 14, 12], "#fff6e6", 2.0, "#eaf6ff", "#8ab070", 1.6, 22);
  w.shots = [
    { hero: "noah", act: "walk_up", rel: { az: [-26, -12], d: [9.2, 8.4], h: [2.2, 2.4], ly: 2.3, sx: -0.22 } },
    { hero: "noah", act: "fistpump", rel: { az: [16, 28], d: [7.4, 9.2], h: [0.6, 0.8], ly: 2.1, sx: 0.0 } },
  ];
  w.tick = (c) => {
    const t = c.t, half = c.dur / 2; sbBulbs.tick(t); fam.forEach((f) => f(t));
    sun.position.y = -1 + 7 * ease((t - c.at("Sunday") + 0.2) / 1.6);
    drums.forEach((d, i) => { d.scale.y = Math.max(0.05, Math.abs(Math.cos(t * (3.2 + i * 0.9)))); });
    cal.rotation.x = Math.PI * 2 * ease((t - c.at("Sunday")) / 0.6);
    if (t < half) { const p = path([0.9, 0, -4.4], [-0.6, 0, 0.4], t, 1.9); noah.root.position.set(...p.p); noah.root.rotation.y = p.yaw; act(w, "noah", t, "walk_up", "grin"); inHand(R, noah, two, "r", -0.05); }
    else { noah.root.position.set(-0.6, 0, 0.4); noah.root.rotation.y = 0.05; act(w, "noah", t - half, "fistpump", "laugh"); inHand(R, noah, two, "r", 0.0); }
    // the giant tickets pop on their words, but never before the cut into the last shot (a big pop inside a shot reads as a flash cut)
    const popAt = (key: string) => { const t0 = Math.max(c.at(key), half); return clamp01((t - t0 + 0.05) / 0.32); };
    const pk = (x: number) => (x <= 0 ? 0 : x >= 1 ? 1 : 1 + 2.2 * (x - 1) ** 3 + 1.2 * (x - 1) ** 2);
    popTo(bigL, pk(popAt("Dune"))); popTo(bigR, pk(popAt("Doomsday"))); bigL.position.set(-1.6, 2.5 + 0.1 * Math.sin(t * 4), -0.8); bigR.position.set(0.8, 2.5 + 0.1 * Math.sin(t * 4 + 1), -0.8);
    bigL.rotation.set(0, 0.15 + 0.1 * Math.sin(t * 3), 0.1); bigR.rotation.set(0, -0.15 - 0.1 * Math.sin(t * 3), -0.1);
  };
  return w;
}

export const WORLDS: (() => World)[] = [premiere, twin, imax, desert, split, lobby, sunday];
export const WORLD_NAMES = ["premiere", "twin", "imax", "desert", "split", "lobby", "sunday"];
