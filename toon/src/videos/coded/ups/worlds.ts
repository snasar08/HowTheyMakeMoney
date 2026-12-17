// The UPS reel's 9 hand-made worlds, one per spoken line (shot list: reports/coded-reel-pilot.md).
// Each world is its own place in its own colours; the hero of every shot does the real action of the line; anything a line names pops in on its word.
// Layout rule learnt from the render gates: a work surface never stands between the lens and the hero (it runs away from the lens beside him).
import * as THREE from "three";
import { makeChar, type Char, type Look, type Pose, type Expr } from "../../afterhour/char";
import { toonMat } from "../../afterhour/common";
import { BROWN, BROWN_D, GOLD, CREAM, blk, cyl, sph, mesh, ground, parcel, textPlane, badge, conveyor, tree, house, windowPane, bicycle, cargoPlane, van, cashPile, skyDome, type V3 } from "./kit";

export type Ctx = { t: number; /** 0..1 (overshoot) pop of the thing named by `key`, starting on its word */ pop: (key: string, lead?: number) => number; /** seconds (line time) when the word starting with `key` is said */ at: (key: string) => number; dur: number };
export type Cam = { p: V3; l: V3; fov?: number };
/** a camera that follows the hero: azimuth (deg, 0 = +z) a0 -> a1, distance d0 -> d1, lens height h0 -> h1, aimed at the hero's chest (+ an offset toward the thing he works on) */
export type Rel = { az: [number, number]; d: [number, number]; h: [number, number]; ly?: number; off?: V3; fov?: number; /** where the hero sits across the frame (NDC x: -0.3 = left third, +0.3 = right third) */ sx?: number };
export type Shot = { cam?: (u: number) => Cam; rel?: Rel; hero: string; act: string };
/** a named thing that pops beside the hero: placed by the reel in the empty part of the frame (opposite the hero) at the hero's distance, facing the lens */
export type ScreenPop = { obj: THREE.Object3D; shots: number[]; ny: number; wNdc: number; nx?: number };
export type World = { screen: ScreenPop[]; name: string; root: THREE.Group; bg: string; fog?: { c: string; near: number; far: number }; shots: Shot[]; chars: Record<string, Char>; pose: Record<string, Pose>;
  tick: (c: Ctx) => void; signs: THREE.Object3D[]; tools: Record<string, THREE.Object3D[]>; ground: number; label: string };

const lerp3 = (a: V3, b: V3, u: number): V3 => [a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u, a[2] + (b[2] - a[2]) * u];
/** a camera move: from (p0, look l0) to (p1, look l1) */
const move = (p0: V3, p1: V3, l0: V3, l1: V3 = l0, fov = 40) => (u: number): Cam => ({ p: lerp3(p0, p1, u), l: lerp3(l0, l1, u), fov });
/** orbit around a point: azimuth a0 -> a1 (deg, 0 = +z), radius r0 -> r1, height h0 -> h1 */
const orbit = (c: V3, a0: number, a1: number, r0: number, r1: number, h0: number, h1: number, lookY = 1.1, fov = 40) => (u: number): Cam => {
  const a = ((a0 + (a1 - a0) * u) * Math.PI) / 180, r = r0 + (r1 - r0) * u;
  return { p: [c[0] + Math.sin(a) * r, h0 + (h1 - h0) * u, c[2] + Math.cos(a) * r], l: [c[0], lookY, c[2]], fov };
};

function lights(root: THREE.Group, sun: V3, sunCol: string, sunI: number, sky: string, gnd: string, hemiI: number, span = 18) {
  const h = new THREE.HemisphereLight(sky, gnd, hemiI * 1.1); root.add(h);
  const d = new THREE.DirectionalLight(sunCol, sunI); d.position.set(...sun); d.castShadow = true; d.shadow.mapSize.set(1024, 1024);
  const sc = d.shadow.camera as THREE.OrthographicCamera; sc.left = -span; sc.right = span; sc.top = span; sc.bottom = -span; sc.near = 1; sc.far = 80; d.shadow.bias = -0.0006;
  root.add(d, d.target);
  const amb = new THREE.AmbientLight("#ffffff", 0.55); root.add(amb);
}

type Actor = { ch: Char; key: string };
function actor(w: World, key: string, look: Look, pos: V3 = [0, 0, 0], yaw = 0, scale = 1): Char {
  const ch = makeChar(look); ch.root.position.set(...pos); ch.root.rotation.y = yaw; ch.root.scale.setScalar(scale);
  ch.root.traverse((o) => { const m = o as THREE.Mesh; if (m.isMesh) { m.castShadow = true; } });
  w.root.add(ch.root); w.chars[key] = ch; w.pose[key] = "stand";
  // contact shadow blob
  const blob = new THREE.Mesh(new THREE.CircleGeometry(0.55, 24), new THREE.MeshBasicMaterial({ color: "#1a1020", transparent: true, opacity: 0.3, depthWrite: false }));
  blob.rotation.x = -Math.PI / 2; blob.position.y = 0.02; blob.userData.noOcc = true; ch.root.add(blob);
  return ch;
}
const HEADS = new WeakMap<Char, THREE.Object3D>();
const headOf = (ch: Char) => { let h = HEADS.get(ch); if (!h) { ch.root.updateMatrixWorld(true); const c = ch.headFrame().c, v = new THREE.Vector3(); let best = 9;
  ch.root.traverse((o) => { if (!(o as THREE.Group).isGroup || o === ch.root) return; o.getWorldPosition(v); const d = v.distanceTo(c); if (d < best) { best = d; h = o; } }); HEADS.set(ch, h!); } return h!; };
const LOOK_UP: Partial<Record<Pose, number>> = { count: 0.34, type: 0.42, place: 0.16, pickup: 0.08 };
function act(w: World, key: string, t: number, pose: Pose, expr: Expr = "smile") { const ch = w.chars[key]; ch.set(t, pose, expr, false); w.pose[key] = pose; const up = LOOK_UP[pose]; if (up) headOf(ch).rotation.x -= up; }
const _a = new THREE.Vector3(), _b = new THREE.Vector3();
/** put `obj` (origin at its bottom centre) between the two hands of `ch`, in `root` space */
function hold(root: THREE.Object3D, ch: Char, obj: THREE.Object3D, h: number, drop = 0.5) {
  ch.root.updateMatrixWorld(true); ch.hand("l").getWorldPosition(_a); ch.hand("r").getWorldPosition(_b); _a.add(_b).multiplyScalar(0.5);
  root.updateMatrixWorld(true); root.worldToLocal(_a); obj.position.set(_a.x, _a.y - h * drop, _a.z); obj.rotation.y = ch.root.rotation.y;
}
const popTo = (o: THREE.Object3D, k: number, base = 1) => { o.visible = k > 0.003; o.scale.setScalar(Math.max(0.001, k) * base); };
/** walk along a line: returns position at time t (speed m/s), facing yaw toward travel */
const path = (a: V3, b: V3, t: number, speed: number) => { const L = Math.hypot(b[0] - a[0], b[2] - a[2]), u = Math.min(1, (t * speed) / L); return { p: lerp3(a, b, u), yaw: Math.atan2(b[0] - a[0], b[2] - a[2]), done: u >= 1 }; };

const newWorld = (name: string, bg: string, label: string): World => ({ screen: [], name, root: new THREE.Group(), bg, shots: [], chars: {}, pose: {}, tick: () => {}, signs: [], tools: {}, ground: 0, label });

const UNIFORM: Look = { body: BROWN, jacket: "#5a3420", legs: "#4a2c1a", hat: "cap", hatColor: BROWN_D, shirt: GOLD };

// ============================================================ 1. Worldport hub, Louisville: belts everywhere, the 416,000 board
export function worldport(): World {
  const w = newWorld("worldport", "#dfe6ee", "416,000 / HOUR");
  const R = w.root;
  R.add(ground(70, 70, "#cfd4db"));
  R.add(blk(44, 16, 0.6, "#9fb3cc", 0, 8, -24), blk(0.6, 16, 50, "#a9bbd2", -20, 8, -2), blk(0.6, 16, 50, "#a9bbd2", 20, 8, -2));
  for (let z = -22; z < 10; z += 4) R.add(blk(40, 0.35, 0.35, "#8d939e", 0, 11, z));
  for (let x = -16; x <= 16; x += 8) for (let z = -20; z < 6; z += 8) R.add(blk(1.6, 0.12, 0.5, toonMat("#fffbe8", { emissive: "#fffbe8", emissiveIntensity: 1.2 }), x, 10.6, z));
  // floor stripes (lanes)
  for (const x of [-1.4, 1.4]) { const s = blk(0.12, 0.02, 30, "#ffcc33", x, 0.011, -8); s.castShadow = false; R.add(s); }
  const belts: { tick: (t: number) => void }[] = [], movers: { o: THREE.Object3D; f: (t: number) => void }[] = [];
  // two raised cross belts and two floor belts beside the aisle
  const mk = (len: number, pos: V3, rotY: number, h: number, speed: number, n: number, seed: number) => {
    const c = conveyor(len, 1.0, h); c.g.position.set(...pos); c.g.rotation.y = rotY; R.add(c.g); belts.push(c);
    for (let i = 0; i < n; i++) {
      const tints = ["#c8955a", "#b9844c", "#d6a868", "#a87442"], s2 = 0.75 + ((i * 7 + seed) % 5) * 0.08;
      const p = parcel(0.55 * s2, 0.38 * s2, 0.45 * s2, tints[(i + seed) % 4]); c.g.add(p);
      movers.push({ o: p, f: (t) => { const z = (((i / n) * len + t * speed) % len) - len / 2; p.position.set(0, h + 0.04, z); } });
    }
  };
  mk(36, [0, 0, -9], Math.PI / 2, 3.4, 1.4, 22, 1);
  mk(36, [0, 0, -14], Math.PI / 2, 5.2, -1.2, 22, 3);
  mk(12, [3.2, 0, -7.5], 0, 0.85, 1.1, 7, 5);
  mk(12, [-3.2, 0, -7.5], 0, 0.85, -1.0, 7, 2);
  for (const z of [-9, -14]) for (let x = -16; x <= 16; x += 8) R.add(cyl(0.1, 0.1, z === -9 ? 3.4 : 5.2, "#7c828c", x, (z === -9 ? 3.4 : 5.2) / 2, z - 0.7));
  // the board: 416,000 an hour (pops on its word)
  const board = new THREE.Group(); board.position.set(0, 7.6, -23.6); R.add(board);
  const bt = textPlane("416,000", 11, 3.4, { bg: BROWN_D, fg: GOLD, border: GOLD, sub: "PACKAGES AN HOUR", glow: true }); board.add(bt); w.signs.push(bt);
  const pop0 = textPlane("416,000", 2.4, 1.0, { bg: BROWN_D, fg: GOLD, border: GOLD, sub: "PACKAGES AN HOUR" }); R.add(pop0); w.signs.push(pop0); w.screen.push({ obj: pop0, shots: [1], ny: 0.42, wNdc: 0.95 });
  const top = textPlane("WORLDPORT  ·  LOUISVILLE, KY", 12, 1.2, { bg: "#ffffff", fg: BROWN_D, radius: 0.3 }); top.position.set(0, 12.6, -23.6); R.add(top); w.signs.push(top);
  // the hero: Dee, a sorter
  const dee = actor(w, "dee", { ...UNIFORM, skin: "#a8683a", hat: "hair", hair: "#1b120c" }, [0, 0, -4]);
  const box1 = parcel(0.6, 0.42, 0.48); R.add(box1);
  const dolly = new THREE.Group(); dolly.position.set(0.55, 0, -0.1); dolly.rotation.y = 0.15; R.add(dolly);
  dolly.add(blk(1.3, 0.1, 0.9, "#f2c230", 0, 0.16, 0)); for (const [x, z] of [[-0.55, -0.35], [0.55, -0.35], [-0.55, 0.35], [0.55, 0.35]]) dolly.add(cyl(0.07, 0.07, 0.06, "#222", x, 0.06, z));
  w.tools.dee = [box1, dolly];
  // a second sorter in the back pushes a cart of parcels (busy, never idle)
  const kai = actor(w, "kai", { ...UNIFORM, skin: "#e8b98d", hair: "#3b2416" }, [-6, 0, -11], Math.PI / 2);
  const kbox = parcel(0.55, 0.4, 0.45, "#b9844c"); R.add(kbox);
  lights(R, [8, 18, 10], "#fff6e6", 2.2, "#ffffff", "#c2c8d0", 1.6, 24);
  w.shots = [
    { hero: "dee", act: "carry", rel: { az: [-30, -18], d: [8.6, 7.9], h: [1.1, 1.3], ly: 1.9, sx: -0.3 } },
    { hero: "dee", act: "pickup", rel: { az: [40, 50], d: [6.6, 6.0], h: [0.7, 0.7], ly: 2.1, sx: 0.3 } },
  ];
  w.tick = (c) => {
    const t = c.t; belts.forEach((b) => b.tick(t)); movers.forEach((m) => m.f(t));
    const half = c.dur / 2;
    if (t < half) {
      const pth = path([0, 0, -4.4], [0.0, 0, 1.0], t, 0.85); dee.root.position.set(...pth.p); dee.root.rotation.y = 0;
      act(w, "dee", t, "carry", "grin"); hold(R, dee, box1, 0.42);
    } else {
      // she sorts: lifts the next parcel off a low dolly
      dee.root.position.set(0.4, 0, -1.0); dee.root.rotation.y = 0.15;
      act(w, "dee", t * 1.3, "pickup", "smile"); hold(R, dee, box1, 0.42, 0.5);
    }
    const kp = path([-9, 0, -11.2], [9, 0, -11.2], (t % 9), 1.1); kai.root.position.set(...kp.p); kai.root.rotation.y = kp.yaw; act(w, "kai", t, "carry", "smile"); hold(R, kai, kbox, 0.4);
    popTo(board, c.pop("416")); popTo(pop0, c.pop("416"));
  };
  return w;
}

// ============================================================ 2. Seattle basement, 1907: brick, lamp, a $100 loan on the desk
export function basement(): World {
  const w = newWorld("basement", "#f3dcc0", "$100 LOAN · 1907");
  const R = w.root;
  R.add(ground(16, 16, "#a8743f"));
  for (let x = -6; x <= 6; x += 0.5) { const pl = blk(0.02, 0.012, 16, "#8c5c2e", x, 0.006, 0); pl.castShadow = false; R.add(pl); }
  R.add(blk(14, 5, 0.4, "#c27a5c", 0, 2.5, -4.2), blk(0.4, 5, 12, "#c98a6a", -5.5, 2.5, 0), blk(0.4, 5, 12, "#c98a6a", 5.5, 2.5, 0));
  // mortar lines on the back wall
  for (let y = 0.3; y < 5; y += 0.3) { const m = blk(14, 0.03, 0.02, "#e8c7ad", 0, y, -3.99); m.castShadow = false; R.add(m); }
  R.add(blk(14, 0.3, 12, "#6e4526", 0, 5.1, 0));
  // high basement window with daylight
  const win = windowPane(1.8, 0.7, "#dff2ff", "#7a5233"); win.position.set(1.5, 4.0, -3.95); R.add(win);
  // desk + chair-less standing desk, lamp, parcels tied with string on shelves
  const desk = new THREE.Group(); desk.position.set(-0.95, 0, -0.2); R.add(desk);
  desk.add(blk(1.1, 0.08, 2.4, "#7b4a22", 0, 1.05, 0, 0.01)); for (const [x, z] of [[-0.48, -1.1], [0.48, -1.1], [-0.48, 1.1], [0.48, 1.1]]) desk.add(blk(0.08, 1.05, 0.08, "#5e3818", x, 0.52, z));
  const lamp = new THREE.Group(); lamp.position.set(-0.2, 1.09, -0.8); desk.add(lamp); lamp.add(cyl(0.12, 0.16, 0.08, "#b8892f"), cyl(0.03, 0.03, 0.35, "#b8892f", 0, 0.2, 0), sph(0.13, toonMat("#ffe7a3", { emissive: "#ffd36a", emissiveIntensity: 1.6 }), 0, 0.45, 0));
  const lampL = new THREE.PointLight("#ffd79a", 14, 8, 1.6); lampL.position.set(-1.1, 1.9, -1.0); R.add(lampL);
  const shelf = new THREE.Group(); shelf.position.set(2.6, 0, -3.6); R.add(shelf);
  for (const y of [0.9, 1.8, 2.7]) { shelf.add(blk(2.6, 0.08, 0.6, "#7b4a22", 0, y, 0)); for (let k = 0; k < 4; k++) { const p = parcel(0.45, 0.32, 0.4, k % 2 ? "#c9a06a" : "#b8894e"); p.position.set(-0.95 + k * 0.62, y + 0.04, 0); shelf.add(p); } }
  // the $100 bills (pop on "100") and the 1907 wall calendar (pops on "1907")
  const bills = new THREE.Group(); bills.position.set(-0.95, 1.1, 0.35); R.add(bills);
  for (let k = 0; k < 5; k++) { const b = blk(0.42, 0.012, 0.2, "#8fbf7a", 0.02 * k, k * 0.014, 0.03 * k); bills.add(b); }
  const billTag = textPlane("$100", 0.9, 0.45, { bg: "#e9f6df", fg: "#1f5a2c", border: "#1f5a2c" }); R.add(billTag); w.signs.push(billTag); w.screen.push({ obj: billTag, shots: [1], ny: 0.18, wNdc: 0.95 });
  const cal = textPlane("1907", 1.1, 1.3, { bg: "#fbf3e2", fg: "#7a1f1f", border: "#7a1f1f", sub: "SEATTLE" }); cal.position.set(-4.3, 2.3, -3.95); R.add(cal); w.signs.push(cal);
  const ups = badge("UPS", BROWN_D, GOLD, 1.1); ups.position.set(1.0, 2.75, -3.9); R.add(ups); w.signs.push(ups.children[0]);
  // Jim, 19, counting the loan
  const jim = actor(w, "jim", { body: "#3d4250", jacket: "#3d4250", legs: "#2e313b", skin: "#f1c9a5", hat: "hair", hair: "#5a3a22", tie: "#8c2323", shirt: "#f4efe6" }, [0.15, 0, 0.45], -0.25);
  const held = blk(0.4, 0.02, 0.2, "#8fbf7a"); R.add(held); w.tools.jim = [held, bills];
  lights(R, [3, 9, 6], "#fff0d8", 1.4, "#fff4e0", "#9a6a46", 1.9, 10);
  w.shots = [
    { hero: "jim", act: "count", rel: { az: [-34, -22], d: [8.1, 7.3], h: [1.6, 1.8], ly: 1.35, sx: -0.3 } },
    { hero: "jim", act: "count", rel: { az: [14, 26], d: [7.4, 6.8], h: [2.8, 2.6], ly: 1.2, sx: 0.3 } },
  ];
  w.tick = (c) => {
    const t = c.t; act(w, "jim", t, "count", "grin");
    jim.hand("r").getWorldPosition(_a); R.worldToLocal(_a); held.position.copy(_a); held.position.y -= 0.03;
    popTo(bills, Math.min(1, c.pop("100") * 1.0 + 0.0)); popTo(billTag, c.pop("100")); popTo(cal, c.pop("1907")); popTo(ups, c.pop("UPS"));
  };
  return w;
}

// ============================================================ 3. Seattle street, 1907: wooden fronts, a bicycle messenger
export function seattle1907(): World {
  const w = newWorld("seattle1907", "#bfe0f5", "JIM CASEY, 19");
  const R = w.root;
  R.add(skyDome("#7fc4ef", "#e7f2f7"));
  R.add(ground(80, 80, "#c9ad7e"));
  const walk = blk(60, 0.18, 3, "#9a6b3c", 0, 0.09, -5); R.add(walk);
  for (let x = -30; x < 30; x += 0.7) R.add(blk(0.04, 0.19, 3, "#7f5630", x, 0.1, -5));
  const fronts = [["#e9dcc0", "#7a4a2a"], ["#6f8f6a", "#f1e4c8"], ["#b4483a", "#f2e6cc"], ["#d9c690", "#5b3a22"], ["#7e94ad", "#f3e9d2"], ["#c9a26b", "#4d3220"]];
  fronts.forEach(([wall, trim], i) => {
    const x = -15 + i * 6, h = 5.5 + (i % 3) * 1.2, g = new THREE.Group(); g.position.set(x, 0, -9); R.add(g);
    g.add(blk(5.6, h, 4, wall, 0, h / 2, 0), blk(5.9, 0.4, 4.3, trim, 0, h + 0.2, 0));
    for (const wx of [-1.6, 0, 1.6]) { const wp = windowPane(0.9, 1.2, "#cfe6f3", trim); wp.position.set(wx, h - 1.6, 2.03); g.add(wp); }
    g.add(blk(1.2, 2.2, 0.1, trim, -1.7, 1.1, 2.02));
    const awn = blk(3.4, 0.12, 1.2, i % 2 ? "#d64b3c" : "#2f6d8f", 0.8, 2.9, 2.5); awn.rotation.x = 0.25; g.add(awn);
  });
  const sign = textPlane("MESSENGERS", 4.2, 0.9, { bg: "#f6ecd2", fg: "#5b3a22", border: "#5b3a22" }); sign.position.set(-3, 4.3, -6.95); R.add(sign); w.signs.push(sign);
  // hills and water far away
  for (let i = 0; i < 6; i++) { const hl = mesh(new THREE.SphereGeometry(14, 16, 10), toonMat(i % 2 ? "#6da27a" : "#5d946c"), -40 + i * 16, -6, -60); hl.scale.set(1.4, 0.8, 0.6); R.add(hl); }
  const water = blk(140, 0.05, 20, "#5fa9d6", 0, 0.01, -48); water.castShadow = false; R.add(water);
  // streetcar rails
  for (const z of [1.4, 2.4]) R.add(blk(60, 0.05, 0.1, "#6b6b6b", 0, 0.03, z));
  // lamp posts
  for (let x = -14; x <= 14; x += 7) { R.add(cyl(0.07, 0.09, 3.6, "#2c2c2c", x, 1.8, -3.6)); R.add(sph(0.22, toonMat("#fff2c4", { emissive: "#ffe08a", emissiveIntensity: 0.6 }), x, 3.7, -3.6)); }
  // messenger on a bicycle (shot 1) and Jim loading a parcel into the basket (shot 2)
  const bike = bicycle("#1f3c63"); R.add(bike.g);
  const rider = actor(w, "rider", { body: "#2e5a87", legs: "#3b3b3b", skin: "#b07240", hat: "cap", hatColor: "#2e5a87" }, [0, 0, 0]);
  const jim = actor(w, "jim", { body: "#3d4250", jacket: "#3d4250", legs: "#2e313b", skin: "#f1c9a5", hat: "fedora", hatColor: "#2b2b2b", tie: "#8c2323", shirt: "#f4efe6" }, [0, 0, 0]);
  const pk = parcel(0.4, 0.28, 0.34, "#c9a06a"); R.add(pk);
  const bike2 = bicycle("#7a2b2b"); R.add(bike2.g);
  const rider2 = actor(w, "rider2", { body: "#6b4c8a", legs: "#3b3b3b", skin: "#e0ac69", hat: "cap", hatColor: "#6b4c8a" }, [0, 0, 0]);
  const nameTag = textPlane("JIM CASEY, 19", 2.3, 0.6, { bg: GOLD, fg: BROWN_D }); R.add(nameTag); w.signs.push(nameTag); w.screen.push({ obj: nameTag, shots: [0, 1], ny: 0.22, wNdc: 0.95 });
  w.tools.rider = [bike.g]; w.tools.jim = [pk];
  lights(R, [-10, 16, 12], "#fff4dc", 2.0, "#e8f4ff", "#b49a70", 1.5, 26);
  w.shots = [
    { hero: "jim", act: "place", rel: { az: [-8, 6], d: [8.0, 7.4], h: [1.2, 1.3], ly: 1.6, sx: 0.0 } },
    { hero: "rider", act: "ride", rel: { az: [52, 38], d: [10.4, 9.8], h: [0.9, 1.0], ly: 1.9, sx: 0.25 } },
  ];
  const SEAT = 0.62;   // seat height matching the toon "sit" hip
  w.tick = (c) => {
    const t = c.t, half = c.dur / 2;
    bike.tick(t); bike2.tick(t * 0.8);
    // Jim stands beside the parked bike and sets the parcel into its basket
    if (t < half) {
      bike.g.position.set(1.05, 0, -0.1); bike.g.rotation.y = 1.1; bike.g.scale.setScalar(0.75);
      rider.root.position.set(0.95, 0, -0.4); rider.root.rotation.y = 0.3; act(w, "rider", t, "phone", "smile"); rider.root.visible = false;
      jim.root.visible = true; jim.root.position.set(0.15, 0, 0.35); jim.root.rotation.y = 0.45; jim.root.userData.reachY = 0.7;
      act(w, "jim", t, "place", "grin"); hold(R, jim, pk, 0.28, 0.4);
    } else {
      // the messenger rides past the shop fronts
      const x = -3.2 + (t - half) * 2.4; bike.g.scale.setScalar(0.75); bike.g.position.set(x, 0, 0.4); bike.g.rotation.y = 0.0;
      rider.root.visible = true; rider.root.position.set(x - 0.12, 0, 0.4); rider.root.rotation.y = Math.PI / 2 - 0.55; act(w, "rider", t * 1.2, "sit", "grin");
      jim.root.visible = false; pk.position.set(x + 0.5, SEAT + 0.07, 0.4);
    }
    // a second messenger always crosses in the back (nobody stands around)
    const x2 = 9 - ((t * 2.0) % 18); bike2.g.position.set(x2, 0, -2.4); bike2.g.rotation.y = Math.PI; bike2.g.scale.setScalar(0.75); rider2.root.position.set(x2 + 0.1, 0, -2.4); rider2.root.rotation.y = -Math.PI / 2; act(w, "rider2", t, "sit", "smile");
    popTo(nameTag, c.pop("Jim"));
  };
  return w;
}

// ============================================================ 4. A UPS store today: a scale, size / weight / speed tags
export function store(): World {
  const w = newWorld("store", "#fff7ea", "SIZE · WEIGHT · SPEED");
  const R = w.root;
  R.add(ground(20, 20, "#a88d6a"));
  for (let x = -9; x <= 9; x += 1.2) for (let z = -9; z <= 9; z += 1.2) if ((Math.round(x / 1.2) + Math.round(z / 1.2)) % 2 === 0) { const tl = blk(1.18, 0.01, 1.18, "#977b58", x, 0.006, z); tl.castShadow = false; R.add(tl); }
  R.add(blk(16, 5, 0.3, "#e0bf86", 0, 2.5, -4.5), blk(7, 5, 0.32, BROWN, -2.6, 2.5, -4.45), blk(0.3, 5, 12, "#d9b77d", -6.5, 2.5, 0), blk(0.3, 5, 12, "#d9b77d", 6.5, 2.5, 0));
  const ups = badge("UPS", BROWN_D, GOLD, 1.3); ups.position.set(-1.9, 2.3, -4.25); R.add(ups); w.signs.push(ups.children[0]);
  // shelves of boxes on the right wall
  for (const y of [0.6, 1.5, 2.4]) { R.add(blk(0.6, 0.08, 7, "#c9b79c", 6.0, y, -0.5)); for (let k = 0; k < 6; k++) { const p = parcel(0.45, 0.4, 0.5, ["#c8955a", "#d6a868", "#b9844c"][k % 3]); p.rotation.y = Math.PI / 2; p.position.set(6.0, y + 0.04, -3.3 + k * 1.1); R.add(p); } }
  // packing table that runs away from the lens on the clerk's right, with the scale at its front end
  const table = new THREE.Group(); table.position.set(1.15, 0, -1.6); R.add(table);
  table.add(blk(1.0, 0.1, 3.2, GOLD, 0, 1.0, 0, 0.01), blk(0.9, 0.95, 3.0, BROWN, 0, 0.48, 0));
  const scale = new THREE.Group(); scale.position.set(0.45, 0, 0.35); R.add(scale);
  scale.add(blk(0.7, 0.08, 0.6, "#c9ccd2", 0, 0.04, 0, 0.01), blk(0.62, 0.02, 0.52, "#e9ebef", 0, 0.09, 0));
  scale.add(cyl(0.035, 0.035, 0.9, "#9aa0a8", 0.38, 0.5, -0.25)); const scr = textPlane("WEIGHT", 0.5, 0.2, { bg: "#16263a", fg: "#7ff0b0", glow: true, radius: 0.1 }); scr.position.set(0.38, 1.0, -0.2); scale.add(scr);
  const box1 = parcel(0.62, 0.46, 0.5); R.add(box1);
  // the three tags: each pops on its word, stacked beside the table (never over her face)
  const tags = [textPlane("SIZE", 1.3, 0.48, { bg: GOLD, fg: BROWN_D }), textPlane("WEIGHT", 1.5, 0.48, { bg: "#ffffff", fg: BROWN_D, border: BROWN_D }), textPlane("SPEED", 1.4, 0.48, { bg: BROWN_D, fg: GOLD })];
  tags.forEach((g, i) => { R.add(g); w.signs.push(g); w.screen.push({ obj: g, shots: [0, 1], ny: 0.5 - i * 0.15, wNdc: 0.5, nx: undefined }); });
  // tape measure ring around the box (SIZE)
  const tape = mesh(new THREE.TorusGeometry(0.48, 0.02, 6, 40), toonMat("#ffd23a")); R.add(tape);
  const clerk = actor(w, "mei", { ...UNIFORM, skin: "#e3b98c", hat: "hair", hair: "#141414", glasses: "round" }, [0.45, 0, -0.3], 0.0);
  w.tools.mei = [box1, scale];
  // a customer waits with a parcel? No: he tapes his own box at the side counter (busy)
  const cust = actor(w, "cust", { body: "#3f7f5f", legs: "#2b3440", skin: "#5c3a21", hat: "cap", hatColor: "#c33b3b" }, [-2.4, 0, -2.2], 0.4);
  const cbox = parcel(0.5, 0.36, 0.42, "#d6a868"); R.add(cbox);
  lights(R, [4, 10, 8], "#fffaf0", 1.6, "#ffffff", "#d8cfc2", 1.8, 12);
  w.shots = [
    { hero: "mei", act: "place", rel: { az: [-6, 8], d: [7.6, 7.0], h: [1.9, 1.8], ly: 1.2, sx: 0.32 } },
    { hero: "mei", act: "place", rel: { az: [-40, -28], d: [7.2, 6.6], h: [1.4, 1.5], ly: 1.4, sx: -0.3 } },
  ];
  w.tick = (c) => {
    const t = c.t; mei(t);
    function mei(tt: number) { clerk.root.userData.reachY = 0.42; act(w, "mei", tt, "place", "smile"); hold(R, clerk, box1, 0.46, 0.4); }
    act(w, "cust", t, "pickup", "smile"); hold(R, cust, cbox, 0.36, 0.45);
    const ks = c.pop("size"), kw = c.pop("weight"), kv = c.pop("speed");
    popTo(tags[0], ks); popTo(tags[1], kw); popTo(tags[2], kv);
    tape.position.copy(box1.position); tape.position.y += 0.23; tape.rotation.set(Math.PI / 2, 0, 0); tape.visible = ks > 0.01 && kw < 0.5; tape.scale.setScalar(Math.max(0.01, ks));
    scr.visible = kw > 0.01;
  };
  return w;
}

// ============================================================ 5. Louisville apron at first light: the plane, 155 miles of belts, take-off
export function apron(): World {
  const w = newWorld("apron", "#ffd9b0", "155 MILES OF BELTS");
  const R = w.root;
  R.add(skyDome("#4f86cf", "#ffc890", 170));
  R.add(ground(140, 140, "#6c6f75"));
  for (let x = -40; x < 40; x += 6) R.add(blk(3, 0.02, 0.25, "#f7f2e6", x, 0.012, 9));
  const sun = sph(5, new THREE.MeshBasicMaterial({ color: "#ffd27a", fog: false }), -30, -2, -120); sun.userData.noOcc = true; R.add(sun);
  // the hub building with its name
  const hub = new THREE.Group(); hub.position.set(-42, 0, -26); hub.rotation.y = 0.7; R.add(hub);
  hub.add(blk(60, 9, 10, "#e7e3dc", 0, 4.5, 0), blk(60, 1, 10.4, BROWN, 0, 9.4, 0));
  const hubSign = textPlane("WORLDPORT", 16, 2.6, { bg: BROWN_D, fg: GOLD, radius: 0.12 }); hubSign.visible = false;
  // a tangle of belts rising into the building, carrying parcels (the 155 miles)
  const movers: ((t: number) => void)[] = [];
  for (let k = 0; k < 4; k++) {
    const c = conveyor(22, 1.0, 1.2 + k * 1.3); c.g.position.set(-9 + k * 2.4, 0, -18); c.g.rotation.x = -0.06; R.add(c.g); movers.push(c.tick);
    for (let i = 0; i < 8; i++) { const p = parcel(0.55, 0.38, 0.45, ["#c8955a", "#b9844c", "#d6a868"][(i + k) % 3]); c.g.add(p); movers.push((t) => { p.position.set(0, 1.24 + k * 1.3, ((i / 8) * 22 + t * 1.6) % 22 - 11); }); }
    for (let z = -26; z < -8; z += 4) R.add(cyl(0.09, 0.09, 1.2 + k * 1.3, "#7c828c", -9 + k * 2.4, (1.2 + k * 1.3) / 2, z));
  }
  const miles = textPlane("155 MILES", 6.5, 1.6, { bg: GOLD, fg: BROWN_D, sub: "OF BELTS" }); miles.position.set(-5.5, 5.2, -22); R.add(miles); w.signs.push(miles); w.screen.push({ obj: miles, shots: [1], ny: 0.22, wNdc: 0.95 });
  const cityTag = textPlane("LOUISVILLE", 5, 1.1, { bg: "#ffffff", fg: BROWN_D, border: BROWN_D }); R.add(cityTag); w.signs.push(cityTag); w.screen.push({ obj: cityTag, shots: [0], ny: 0.25, wNdc: 0.95 });
  // the parked plane (shot 1) and the one taking off (shot 3)
  const plane = cargoPlane("UPS"); plane.position.set(17, 0, -30); plane.rotation.y = -0.52; R.add(plane);
  const flyer = cargoPlane("UPS"); flyer.scale.setScalar(0.9); R.add(flyer);
  // a cargo loader + a dolly of parcels by the plane
  const loader = new THREE.Group(); loader.position.set(10.5, 0, -10.5); loader.rotation.y = -0.5; R.add(loader);
  loader.add(blk(3, 0.7, 2, "#f2c230", 0, 0.5, 0, 0.02), blk(2.6, 0.12, 1.8, "#8d939e", 0, 1.9, 0)); for (const x of [-1, 1]) loader.add(blk(0.12, 1.4, 0.12, "#555", x, 1.2, 0.8), blk(0.12, 1.4, 0.12, "#555", x, 1.2, -0.8));
  const pal = blk(1.3, 0.3, 1.0, "#8d939e", -4.1, 0.15, -5.0); R.add(pal); const pb = parcel(0.6, 0.38, 0.5, "#b9844c"); pb.position.set(-4.1, 0.3, -5.1); R.add(pb);
  const sam = actor(w, "sam", { body: "#f4c430", legs: BROWN, skin: "#94582f", hat: "hair", hair: "#141010" }, [0, 0, 0]);
  const box1 = parcel(0.6, 0.42, 0.48); R.add(box1); w.tools.sam = [box1, pal];
  lights(R, [-20, 22, 14], "#ffe8c8", 2.3, "#cfe3ff", "#c9b9a5", 1.5, 30);
  w.shots = [
    { hero: "sam", act: "carry", rel: { az: [-36, -24], d: [8.4, 7.8], h: [1.0, 1.2], ly: 2.0, sx: 0.3 } },
    { hero: "sam", act: "place", rel: { az: [10, 22], d: [7.4, 6.8], h: [1.7, 1.6], ly: 1.4, sx: 0.22 } },
    { hero: "sam", act: "carry", rel: { az: [56, 64], d: [8.6, 8.2], h: [1.2, 1.1], ly: 2.0, sx: 0.32 } },
  ];
  w.tick = (c) => {
    const t = c.t, d = c.dur, s1 = d / 3, s2 = (2 * d) / 3;
    movers.forEach((f) => f(t));
    if (t < s1) {          // he carries a parcel off the plane, the plane lands behind
      const p = path([1.6, 0, -4.0], [0.4, 0, 0.6], t, 0.9); sam.root.position.set(...p.p); sam.root.rotation.y = p.yaw; act(w, "sam", t, "carry", "grin"); hold(R, sam, box1, 0.42);
      // the plane coming in to land, across the sky behind him (70 m out along the lens line, gliding down)
      flyer.visible = true; const u = t / s1, hp = sam.root.position, cx = hp.x + 30, cz = hp.z - 53; flyer.scale.setScalar(0.55);
      flyer.position.set(cx + 0.86 * (-16 + 22 * u), 15 - 6 * u, cz + 0.49 * (-16 + 22 * u)); flyer.rotation.set(0, -0.52, -0.07);
    } else if (t < s2) {   // he loads it onto the belts that climb into the hub
      sam.root.position.set(-4.2, 0, -5.8); sam.root.rotation.y = 0.1; sam.root.userData.reachY = 0.72; act(w, "sam", t, "place", "smile"); hold(R, sam, box1, 0.42, 0.35);
      flyer.visible = false;
    } else {               // the next one goes on, and the plane takes off before the sun is up
      const p = path([-0.6, 0, -4.4], [0.6, 0, -1.2], t - s2, 0.9); sam.root.position.set(...p.p); sam.root.rotation.y = p.yaw; act(w, "sam", t, "carry", "grin"); hold(R, sam, box1, 0.42);
      flyer.visible = true; flyer.scale.setScalar(0.9); const u = (t - s2) / Math.max(0.1, d - s2), hp = sam.root.position;      // across the sky behind him (the lens looks from his front-right)
      flyer.position.set(hp.x - 34 + 0.5 * (-22 + 44 * u), 3 + 16 * u * u, hp.z - 20 - 0.87 * (-22 + 44 * u)); flyer.rotation.set(0, 1.05, 0.1 + 0.12 * u);
    }
    sun.position.y = -2 + 6 * Math.min(1, t / d);
    popTo(miles, c.pop("155")); popTo(cityTag, c.pop("Louisville")); 
  };
  return w;
}

// ============================================================ 6. Snowy street in December: the van, a porch, the holiday fee
export function december(): World {
  const w = newWorld("december", "#dfeefa", "UP TO $2.05 A BOX");
  const R = w.root;
  R.add(skyDome("#3f7fcf", "#cfe4f5"));
  R.add(ground(90, 90, "#f4f8fb"));
  R.add(blk(60, 0.04, 6, "#9aa3ad", 0, 0.02, 6));                 // the plowed street
  for (let x = -28; x < 28; x += 5) R.add(blk(2.2, 0.01, 0.18, "#e9ecef", x, 0.045, 6));
  const cols = [["#d9e4ec", "#8c3b3b"], ["#2f4a5e", "#c8102e"], ["#c9e0cf", "#6b3b2b"], ["#f3e7a8", "#4a4a5a"]];
  cols.forEach(([wall, door], i) => {
    const g = house(6.5, 3.6, 6, wall, "#555", true); g.position.set(-12 + i * 9, 0, -6); R.add(g);
    const dr = blk(1.1, 2.1, 0.1, door, 0.0, 1.05, 3.02); g.add(dr);
    const wr = mesh(new THREE.TorusGeometry(0.32, 0.09, 8, 20), toonMat("#2f7a46"), 0, 2.4, 3.1); g.add(wr); g.add(sph(0.07, "#c8102e", 0, 2.1, 3.15));
    for (const wx of [-2, 2]) { const wp = windowPane(1.1, 1.0, "#ffe7a3", "#ffffff"); wp.position.set(wx, 2.0, 3.02); g.add(wp); }
    for (let k = 0; k < 14; k++) g.add(sph(0.06, toonMat(["#ff4d4d", "#ffd23a", "#4dd2ff", "#7dff7a"][k % 4], { emissive: ["#ff4d4d", "#ffd23a", "#4dd2ff", "#7dff7a"][k % 4], emissiveIntensity: 0.9 }), -3.1 + k * 0.48, 3.5, 3.05));
    g.add(blk(2.2, 0.25, 1.2, "#e3e3e3", 0, 0.12, 3.6));
  });
  for (let i = 0; i < 9; i++) { if (i === 4) continue; const tr = tree("pine", 0.9 + (i % 3) * 0.2, true); tr.position.set(-20 + i * 5.3, 0, -1.6 - (i % 2) * 14); R.add(tr); }
  const v = van("UPS"); v.position.set(-7.2, 0, 5.2); R.add(v);
  const ana = actor(w, "ana", { ...UNIFORM, skin: "#c28a46", hat: "hair", hair: "#2a1a10" }, [0, 0, 0]);
  const box1 = parcel(0.6, 0.44, 0.48); R.add(box1); w.tools.ana = [box1];
  const fee = textPlane("+$2.05", 1.6, 0.7, { bg: GOLD, fg: BROWN_D, border: BROWN_D }); R.add(fee); w.signs.push(fee); w.screen.push({ obj: fee, shots: [1], ny: 0.2, wNdc: 0.88 });
  const dec = textPlane("DECEMBER", 2.6, 0.7, { bg: "#c8102e", fg: "#ffffff" }); R.add(dec); w.signs.push(dec); w.screen.push({ obj: dec, shots: [0], ny: 0.25, wNdc: 0.95 });
  // a neighbour shovels snow (busy, never idle)
  const nb = actor(w, "nb", { body: "#2f6d8f", legs: "#33363d", skin: "#f0c8a0", hat: "cap", hatColor: "#c8102e" }, [6.5, 0, -1.4], -0.5);
  lights(R, [12, 18, 14], "#fffaf2", 1.9, "#e6f2ff", "#ffffff", 1.4, 26);
  w.shots = [
    { hero: "ana", act: "carry", rel: { az: [104, 116], d: [6.8, 6.2], h: [0.8, 0.8], ly: 2.0, sx: -0.28 } },
    { hero: "ana", act: "place", rel: { az: [36, 46], d: [8.4, 8.0], h: [1.7, 1.6], ly: 1.4, sx: 0.3 } },
  ];
  w.tick = (c) => {
    const t = c.t, half = c.dur / 2;
    if (t < half) { const p = path([-9.6, 0, 1.7], [-3.4, 0, 1.2], t, 1.75); ana.root.position.set(...p.p); ana.root.rotation.y = p.yaw; act(w, "ana", t * 1.5, "carry", "grin"); hold(R, ana, box1, 0.44); }
    else { ana.root.position.set(-3.0, 0, -1.75); ana.root.rotation.y = 0.15; ana.root.userData.reachY = 0.3; act(w, "ana", t, "place", "smile"); hold(R, ana, box1, 0.44, 0.35); }
    act(w, "nb", t, "dig", "smile");
    popTo(fee, c.pop("two"));
    popTo(dec, c.pop("December"));
  };
  return w;
}

// ============================================================ 7. North Pole gag: Santa loads for free; the UPS kiosk rings up
export function northPole(): World {
  const w = newWorld("northpole", "#e8f2fb", "SANTA: $0");
  const R = w.root;
  R.add(skyDome("#9ec9ef", "#f2f7fb"));
  R.add(ground(80, 80, "#f6f9fc"));
  // red workshop with gold trim, candy pole, sleigh with gifts
  const shop = house(9, 4.2, 6, "#c8323a", "#555", true); shop.position.set(-3, 0, -9); R.add(shop);
  shop.add(blk(9.2, 0.3, 6.2, "#f4c430", 0, 4.25, 0));
  for (const wx of [-2.6, 2.6]) { const wp = windowPane(1.4, 1.2, "#ffe7a3", "#f4c430"); wp.position.set(wx, 2.2, 3.02); shop.add(wp); }
  const pole = new THREE.Group(); pole.position.set(3.4, 0, -4.6); R.add(pole);
  for (let k = 0; k < 10; k++) pole.add(cyl(0.18, 0.18, 0.4, k % 2 ? "#ffffff" : "#d4202c", 0, 0.2 + k * 0.4, 0, 14));
  pole.add(sph(0.3, "#f4c430", 0, 4.2, 0));
  const np = textPlane("NORTH POLE", 2.6, 0.6, { bg: "#ffffff", fg: "#c8102e", border: "#c8102e" }); np.position.set(3.4, 3.1, -4.35); R.add(np); w.signs.push(np);
  const sleigh = new THREE.Group(); sleigh.position.set(1.6, 0, -2.4); sleigh.rotation.y = -0.2; R.add(sleigh);
  sleigh.add(blk(1.3, 0.75, 2.6, "#c8102e", 0, 0.75, 0, 0.02), blk(1.35, 0.12, 2.7, "#f4c430", 0, 1.14, 0), blk(0.08, 0.08, 3.0, "#f4c430", -0.55, 0.12, 0), blk(0.08, 0.08, 3.0, "#f4c430", 0.55, 0.12, 0));
  for (const z of [-1, 0, 1]) sleigh.add(blk(0.06, 0.3, 0.06, "#f4c430", -0.55, 0.3, z), blk(0.06, 0.3, 0.06, "#f4c430", 0.55, 0.3, z));
  const gifts: THREE.Object3D[] = [];
  [["#2f9a5a", "#ffd23a"], ["#3b6fd8", "#ffffff"], ["#d84ba8", "#ffd23a"], ["#f4c430", "#c8102e"]].forEach(([b, r], k) => { const g = new THREE.Group(); g.add(blk(0.5, 0.45, 0.5, b, 0, 0.22, 0, 0.01), blk(0.52, 0.47, 0.1, r, 0, 0.22, 0), blk(0.1, 0.47, 0.52, r, 0, 0.22, 0)); g.position.set(((k % 2) - 0.5) * 0.55, 1.2, -0.8 + k * 0.45); sleigh.add(g); gifts.push(g); });
  const gift = new THREE.Group(); gift.add(blk(0.5, 0.45, 0.5, "#2f9a5a", 0, 0.22, 0, 0.01), blk(0.52, 0.47, 0.1, "#ffd23a", 0, 0.22, 0), blk(0.1, 0.47, 0.52, "#ffd23a", 0, 0.22, 0)); R.add(gift);
  const free = textPlane("FREE", 1.5, 0.62, { bg: "#ffffff", fg: "#c8102e", border: "#c8102e", sub: "$0" }); R.add(free); w.signs.push(free); w.screen.push({ obj: free, shots: [0], ny: 0.2, wNdc: 0.80 });
  const deck = blk(1.5, 0.22, 1.3, "#9a6b3c", 0.15, 0.11, 0.25); R.add(deck);
  const santa = actor(w, "santa", { body: "#c8102e", legs: "#c8102e", skin: "#f3c6a5", hat: "cap", hatColor: "#c8102e", beard: "full", beardCol: "#ffffff", hair: "#ffffff" }, [0, 0, 0]);
  w.tools.santa = [gift, sleigh, deck];
  // the UPS kiosk next door: a register that rings
  const kiosk = new THREE.Group(); kiosk.position.set(-3.4, 0, 0.6); R.add(kiosk);
  kiosk.add(blk(2.2, 1.0, 1.0, BROWN, 0, 0.5, 0, 0.02), blk(2.3, 0.08, 1.1, GOLD, 0, 1.04, 0), blk(0.08, 2.4, 0.08, "#5b3a22", -1.05, 2.2, -0.45), blk(0.08, 2.4, 0.08, "#5b3a22", 1.05, 2.2, -0.45), blk(2.4, 0.3, 1.2, GOLD, 0, 3.4, -0.2));
  const kb = badge("UPS", BROWN_D, GOLD, 0.8); kb.position.set(0, 2.75, -0.48); kiosk.add(kb); w.signs.push(kb.children[0]);
  const reg = new THREE.Group(); reg.position.set(0.0, 0.92, 1.42); kiosk.add(reg); kiosk.add(cyl(0.05, 0.05, 0.92, "#5b3a22", 0.0, 0.46, 1.42)); reg.add(blk(0.55, 0.25, 0.4, "#2b2b30", 0, 0.12, 0, 0.01), blk(0.5, 0.25, 0.06, "#c9ccd2", 0, 0.35, -0.15));
  const coins: THREE.Mesh[] = []; for (let k = 0; k < 10; k++) { const cn = cyl(0.12, 0.12, 0.03, toonMat(GOLD, { emissive: GOLD, emissiveIntensity: 0.4 }), 0, 0, 0, 14); R.add(cn); coins.push(cn); }
  const ching = textPlane("CHA-CHING!", 2.4, 0.66, { bg: GOLD, fg: BROWN_D }); R.add(ching); w.signs.push(ching); w.screen.push({ obj: ching, shots: [1], ny: 0.24, wNdc: 0.95 });
  const clerk = actor(w, "joe", { ...UNIFORM, skin: "#cba56f", hat: "hair", hair: "#3a2a1a" }, [-3.4, 0, 1.05], 0.0);
  const jbox = parcel(0.55, 0.4, 0.45); R.add(jbox); w.tools.joe = [jbox, reg];
  lights(R, [10, 16, 14], "#fffaf2", 1.9, "#e6f2ff", "#ffffff", 1.4, 22);
  w.shots = [
    { hero: "santa", act: "pickup", rel: { az: [62, 72], d: [7.6, 7.0], h: [2.5, 2.3], ly: 1.6, sx: 0.15 } },
    { hero: "joe", act: "carry", rel: { az: [-16, -6], d: [8.2, 7.6], h: [0.7, 0.75], ly: 2.4, sx: 0.25 } },
  ];
  const tNo = (c: Ctx) => c.at("UPS");
  w.tick = (c) => {
    const t = c.t;
    santa.root.position.set(0.15, 0.22, 0.1); santa.root.rotation.y = 0.6; act(w, "santa", t, "pickup", "laugh"); hold(R, santa, gift, 0.45, 0.5);
    { const p = path([-6.6, 0, -1.4], [-5.4, 0, 1.9], Math.max(0, t - tNo(c) + 0.9), 1.0); clerk.root.position.set(...p.p); clerk.root.rotation.y = p.yaw; act(w, "joe", t, "carry", "grin"); hold(R, clerk, jbox, 0.4); }
    popTo(free, c.pop("free"));
    const t0 = tNo(c), k = Math.max(0, t - t0 - 0.25);
    coins.forEach((cn, i) => { const a = i * 0.63, s = Math.min(1.4, k * (1.6 + (i % 3) * 0.3)); cn.visible = k > 0 && k < 2.2; cn.position.set(-2.9 + Math.cos(a) * s * 0.6, 2.2 + s * 1.2 - s * s * 0.45, 0.95 + Math.sin(a) * s * 0.35); cn.rotation.set(k * 6 + i, 0, k * 3); });
    popTo(ching, c.pop("UPS", -0.1));
  };
  return w;
}

// ============================================================ 8. Rooftop of the head office: 23 million a day, the $88.7 billion pile
export function rooftop(): World {
  const w = newWorld("rooftop", "#cfe6f7", "$88.7 BILLION");
  const R = w.root;
  R.add(skyDome("#6fb2ea", "#e6f2fa"));
  R.add(ground(36, 36, "#5d6470"));
  for (let x = -14; x <= 14; x += 3.2) for (const z of [-14, -10.5]) { const sp = blk(2.8, 0.08, 2.2, toonMat("#1f3b73", { emissive: "#2a4f9a", emissiveIntensity: 0.15 }), x, 0.55, z); sp.rotation.x = -0.35; R.add(sp, blk(0.1, 0.5, 0.1, "#9aa0a8", x, 0.25, z)); }
  for (let x = -16; x <= 16; x += 2) R.add(blk(0.05, 0.012, 36, "#4c525c", x, 0.006, 0));
  // skyline below the roof edge
  for (let i = 0; i < 26; i++) { const h = 8 + ((i * 37) % 17), x = -60 + i * 4.8, z = -40 - ((i * 13) % 20); R.add(blk(3.8, h, 3.8, ["#a7bfd6", "#c8d4df", "#9fb2c6", "#d7dee6"][i % 4], x, h / 2 - 12, z)); }
  R.add(blk(36, 0.6, 0.4, "#e9edf2", 0, 0.5, -18), blk(0.4, 0.6, 36, "#e9edf2", -18, 0.5, 0), blk(0.4, 0.6, 36, "#e9edf2", 18, 0.5, 0));
  // the pile of money (grows on "88.7") and the parcel chute (23 million a day)
  const pile = cashPile(140, 7); pile.g.position.set(-3.6, 0, -5.4); pile.g.scale.setScalar(1.25); R.add(pile.g);
  const chute = conveyor(14, 1.0, 1.0); chute.g.position.set(6.8, 0, -6); R.add(chute.g);
  const flow: ((t: number) => void)[] = []; for (let i = 0; i < 10; i++) { const p = parcel(0.55, 0.38, 0.45, ["#c8955a", "#b9844c", "#d6a868"][i % 3]); chute.g.add(p); flow.push((t) => p.position.set(0, 1.04, ((i / 10) * 14 + t * 2.2) % 14 - 7)); }
  const day = textPlane("23 MILLION", 5.2, 1.5, { bg: BROWN_D, fg: GOLD, sub: "PACKAGES A DAY", glow: true }); R.add(day); w.signs.push(day); w.screen.push({ obj: day, shots: [0], ny: 0.22, wNdc: 0.95 });
  const big = textPlane("$88.7 BILLION", 6.4, 1.5, { bg: GOLD, fg: BROWN_D, sub: "IN 2025" }); R.add(big); w.signs.push(big); w.screen.push({ obj: big, shots: [1], ny: 0.24, wNdc: 0.95 });
  const exec = actor(w, "ruth", { body: "#22324a", jacket: "#2a3c58", legs: "#1c2636", skin: "#8d5524", hat: "hair", hair: "#121212", tie: GOLD, glasses: "round", shirt: "#ffffff" }, [0, 0, 0]);
  const brick = blk(0.62, 0.16, 0.3, "#5fae5a", 0, 0, 0, 0.01); R.add(brick);
  const cpal = new THREE.Group(); cpal.position.set(-0.6, 0, -0.85); R.add(cpal); cpal.add(blk(1.2, 0.12, 0.9, "#b08a5a", 0, 0.06, 0)); for (let k = 0; k < 6; k++) cpal.add(blk(0.62, 0.16, 0.3, "#5fae5a", (k % 2 - 0.5) * 0.64, 0.2, (Math.floor(k / 2) - 1) * 0.3, 0.01));
  w.tools.ruth = [brick, cpal];
  lights(R, [14, 20, 12], "#fff8ec", 2.0, "#e6f2ff", "#c9ccd2", 1.4, 22);
  w.shots = [
    { hero: "ruth", act: "carry", rel: { az: [-40, -52], d: [7.6, 7.0], h: [0.7, 0.8], ly: 2.1, sx: -0.3 } },
    { hero: "ruth", act: "pickup", rel: { az: [-2, 8], d: [7.6, 7.0], h: [3.9, 3.6], ly: 1.0, sx: 0.3 } },
  ];
  w.tick = (c) => {
    const t = c.t, half = c.dur / 2;
    chute.tick(t); flow.forEach((f) => f(t));
    if (t < half) { const p = path([4.4, 0, -2.3], [1.0, 0, -0.6], t, 1.25); exec.root.position.set(...p.p); exec.root.rotation.y = -1.1; act(w, "ruth", t * 1.5, "carry", "grin"); hold(R, exec, brick, 0.16, 0.5); }
    else { exec.root.position.set(-0.6, 0, -1.4); exec.root.rotation.y = -0.2; act(w, "ruth", t * 1.3, "pickup", "grin"); hold(R, exec, brick, 0.16, 0.5); }
    const kp = c.pop("88"); pile.g.scale.setScalar(1.25 * (0.55 + 0.45 * Math.min(1.1, kp))); pile.items.forEach((o, i) => { o.visible = i < 30 + Math.floor(Math.min(1, kp) * (pile.items.length - 30)); });
    popTo(big, kp); popTo(day, c.pop("23"));
  };
  return w;
}

// ============================================================ 9. Your front door: the knock, the box, the coin that flies to the pile
export function frontDoor(): World {
  const w = newWorld("frontdoor", "#ffe6c4", "KNOCK = $");
  const R = w.root;
  R.add(skyDome("#89bdf0", "#ffe2bc"));
  R.add(ground(90, 90, "#9cc77a"));
  const porch = blk(6, 0.3, 3.2, "#b98c5f", 0, 0.15, 0.2); R.add(porch);
  for (let x = -2.8; x <= 2.8; x += 0.4) R.add(blk(0.03, 0.31, 3.2, "#a57a50", x, 0.16, 0.2));
  const home = new THREE.Group(); home.position.set(0, 0, -1.6); R.add(home);
  home.add(blk(9, 4.2, 0.4, "#f3e2c7", 0, 2.1, 0), blk(9.6, 0.35, 1.0, "#6a4c3b", 0, 4.4, 0.3));
  const door = new THREE.Group(); door.position.set(-0.55, 0.3, 0.22); home.add(door);
  const dpanel = blk(1.1, 2.2, 0.08, "#2f6d8f", 0.55, 1.1, 0, 0.01); door.add(dpanel); door.add(sph(0.06, "#f4c430", 1.0, 1.05, 0.06));
  home.add(blk(1.3, 2.4, 0.06, "#4a3424", 0, 1.4, 0.18));
  for (const wx of [-2.8, 2.8]) { const wp = windowPane(1.3, 1.1, "#ffe7a3", "#ffffff"); wp.position.set(wx, 2.2, 0.22); home.add(wp); }
  home.add(blk(2.6, 0.02, 1.4, "#b33b3b", 0, 0.31, 0.95));
  for (let i = 0; i < 4; i++) { const tr = tree("round", 1 + (i % 2) * 0.3); tr.position.set(-14 + i * 5.6, 0, -9 - (i % 2) * 4); R.add(tr); }
  // the pile from the head office, far away over the roofs (the callback)
  const far = cashPile(90, 11); far.g.position.set(66, -1, -9); far.g.scale.setScalar(8); R.add(far.g);
  const farTag = textPlane("THE PILE", 9, 2.6, { bg: GOLD, fg: BROWN_D }); farTag.position.set(66, 19, -9); farTag.lookAt(0, 19, 2); R.add(farTag); w.signs.push(farTag);
  const kid = actor(w, "kid", { body: "#3aa0d8", legs: "#2b3440", skin: "#d9a066", hat: "hair", hair: "#2a1a10" }, [0, 0.3, 0.55], 0, 0.9);
  const box1 = parcel(0.62, 0.44, 0.5); R.add(box1); w.tools.kid = [box1];
  const coin = cyl(0.22, 0.22, 0.05, toonMat(GOLD, { emissive: GOLD, emissiveIntensity: 0.5 }), 0, 0, 0, 20); R.add(coin);
  const knock = textPlane("KNOCK KNOCK", 2.6, 0.62, { bg: "#ffffff", fg: BROWN_D, border: BROWN_D }); R.add(knock); w.signs.push(knock); w.screen.push({ obj: knock, shots: [0], ny: 0.2, wNdc: 0.95 });
  w.ground = 0.3;
  lights(R, [-12, 14, 16], "#ffe9c8", 2.1, "#d8ecff", "#b9d79a", 1.5, 22);
  w.shots = [
    { hero: "kid", act: "pickup", rel: { az: [-28, -14], d: [6.0, 5.4], h: [1.3, 1.2], ly: 1.5, sx: -0.3 } },
    { hero: "kid", act: "carry", rel: { az: [-62, -74], d: [6.4, 6.8], h: [0.9, 0.8], ly: 1.9, sx: -0.28 } },
  ];
  w.tick = (c) => {
    const t = c.t, half = c.dur * 0.5;
    door.rotation.y = -Math.min(1.2, Math.max(0, (t - 0.1) * 2.2));
    if (t < half) { kid.root.position.set(0, 0.3, 0.55); kid.root.rotation.y = 0; act(w, "kid", t * 1.25, "pickup", "grin"); hold(R, kid, box1, 0.44, 0.45); coin.visible = false; }
    else { const p = path([0.2, 0.3, 0.5], [-2.7, 0.3, 1.5], t - half, 1.2); kid.root.position.set(...p.p); kid.root.rotation.y = p.yaw; act(w, "kid", t * 1.6, "carry", "laugh"); hold(R, kid, box1, 0.44);
      const u = Math.min(1, (t - half) / Math.max(0.3, c.dur - half - 0.2)); coin.visible = u < 0.995;
      coin.position.set(box1.position.x + (66 - box1.position.x) * u * u, box1.position.y + 0.6 + 14 * Math.sin(u * Math.PI * 0.62), box1.position.z + (-8 - box1.position.z) * u * u); coin.rotation.set(t * 8, t * 3, 0); }
    popTo(knock, c.pop("knock")); popTo(farTag, c.pop("pile"));
  };
  return w;
}

export const WORLDS = [worldport, basement, seattle1907, store, apron, december, northPole, rooftop, frontDoor];
export { CREAM };
