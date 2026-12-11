// Round 9 SCALE LADDER backdrops (python world_format.LADDER / assign_backdrops): every WORLD line stands in the setting that matches the size it talks about, with its OWN sky, horizon and ground colours:
//   room (wood floor, cream walls) -> street (grey asphalt, buildings) -> skyline (dusk orange) -> coast (sea blue + sand) -> fields (patchwork seen from above) -> orbit (black space, blue planet)
// A backdrop is a group centred on the pad: a sky dome + a ground disc just above the global ground + its own features. It hides the global sky / hills while its line is on screen. Nothing here is random per frame.
import * as THREE from "three";
import { seeded } from "./common";

const PI = Math.PI;
type Mat = THREE.Material;
const basic = (c: string, extra: Partial<THREE.MeshBasicMaterialParameters> = {}): Mat => new THREE.MeshBasicMaterial({ color: c, fog: false, ...extra });
const add = (g: THREE.Object3D, geo: THREE.BufferGeometry, m: Mat, x = 0, y = 0, z = 0) => { const o = new THREE.Mesh(geo, m); o.position.set(x, y, z); g.add(o); return o; };
const box = (g: THREE.Object3D, w: number, h: number, d: number, c: string, x: number, y: number, z: number) => add(g, new THREE.BoxGeometry(w, h, d), basic(c), x, y + h / 2, z);
const disc = (g: THREE.Object3D, r: number, c: string, y: number, x = 0, z = 0, r0 = 0) => { const o = add(g, r0 > 0 ? new THREE.RingGeometry(r0, r, 64) : new THREE.CircleGeometry(r, 64), basic(c), x, y, z); o.rotation.x = -PI / 2; return o; };

/** the sky: a dome of radius R round the pad, `hor` at the horizon rising to `top` */
const dome = (g: THREE.Object3D, top: string, hor: string, R = 560) => {
  const geo = new THREE.SphereGeometry(R, 24, 16), A = new THREE.Color(top), B = new THREE.Color(hor), p = geo.attributes.position, cs: number[] = [];
  for (let k = 0; k < p.count; k++) { const y = p.getY(k) / R, c = B.clone().lerp(A, Math.pow(Math.max(0, y), 0.6) * 1.1); cs.push(Math.min(1, c.r), Math.min(1, c.g), Math.min(1, c.b)); }
  geo.setAttribute("color", new THREE.Float32BufferAttribute(cs, 3));
  const o = add(g, geo, new THREE.MeshBasicMaterial({ vertexColors: true, side: THREE.BackSide, fog: false, depthWrite: false }));
  o.renderOrder = -9;
};

const room = (g: THREE.Group, rnd: () => number) => {
  dome(g, "#f4e4c4", "#ecd3a6");
  disc(g, 560, "#c48a52", -0.5);
  for (let k = -13; k <= 13; k++) { const o = add(g, new THREE.PlaneGeometry(0.7, 260), basic("#8a5a2b"), k * 10, -0.45, 0); o.rotation.x = -PI / 2; }      // wood planks
  for (let k = 0; k < 14; k++) { const o = add(g, new THREE.PlaneGeometry(22, 0.5), basic("#9a6a38"), (rnd() - 0.5) * 240, -0.44, (rnd() - 0.5) * 240); o.rotation.x = -PI / 2; }
  const wall = add(g, new THREE.CylinderGeometry(130, 130, 95, 40, 1, true), basic("#f0d9b0", { side: THREE.BackSide }), 0, 47, 0); void wall;
  add(g, new THREE.CylinderGeometry(129, 129, 5, 40, 1, true), basic("#fff7e8", { side: THREE.BackSide }), 0, 2.5, 0);
  const win = box(g, 46, 58, 1, "#bfe8ff", -60, 22, -126); win.position.z = -126; box(g, 50, 3, 1.4, "#fffaf0", -60, 20, -125.5); box(g, 50, 3, 1.4, "#fffaf0", -60, 80, -125.5); box(g, 3, 62, 1.4, "#fffaf0", -60, 20, -125.5); box(g, 3, 62, 1.4, "#fffaf0", -37, 20, -125.5); box(g, 3, 62, 1.4, "#fffaf0", -83, 20, -125.5);
  box(g, 34, 30, 28, "#d96a4f", 70, 0, -95); box(g, 26, 22, 22, "#4f87c9", 98, 0, -70); box(g, 70, 16, 40, "#7a5a40", 90, 0, 60); box(g, 60, 5, 36, "#8d6b4a", 92, 16, 60);      // toy chests and a table
  const ru = add(g, new THREE.CircleGeometry(40, 40), basic("#d44d5c"), -30, -0.4, 40); ru.rotation.x = -PI / 2; add(g, new THREE.RingGeometry(30, 36, 40), basic("#f6c453"), -30, -0.38, 40).rotation.x = -PI / 2;
};

const street = (g: THREE.Group, rnd: () => number) => {
  dome(g, "#6f8cb0", "#b8c9db");
  disc(g, 560, "#8e939f", -0.5);      // Dec 11 (vignette, switch shot 3: corners 67 vs centre 169): the old asphalt #5d616c rendered ~67 luma in a high camera's corners; the gate wants corners >= 85 (render ~0.7 of the colour's luma)
  box(g, 400, 0.06, 40, "#6d717c", 0, -0.46, 0);
  for (let k = -20; k <= 20; k++) box(g, 6, 0.08, 0.7, "#ffd23f", k * 12, -0.44, 0);      // lane dashes
  for (let k = 0; k < 10; k++) box(g, 1.6, 0.08, 18, "#f3f3f3", -60 + k * 3.2, -0.43, 0);      // crosswalk
  const cols = ["#8c8f99", "#a77b5a", "#6d7a8c", "#b5a48b", "#7b6a63", "#5f7fa0"];
  for (let k = 0; k < 34; k++) { const a = (k / 34) * PI * 2 + rnd() * 0.1, r = 200 + rnd() * 90, w = 26 + rnd() * 24, h = 45 + rnd() * 110, d = 24 + rnd() * 14, c = cols[Math.floor(rnd() * cols.length)], x = Math.cos(a) * r, z = Math.sin(a) * r;
    const b = box(g, w, h, d, c, x, 0, z); b.rotation.y = -a;
    for (let j = 0; j < Math.floor(h / 16); j++) { const wn = box(g, w * 0.8, 5, d + 0.4, "#ffe9a8", x, 8 + j * 16, z); wn.rotation.y = -a; } }
  for (let k = 0; k < 8; k++) { const a = rnd() * PI * 2, r = 130 + rnd() * 50; box(g, 1.2, 12, 1.2, "#4b3b2a", Math.cos(a) * r, 0, Math.sin(a) * r); add(g, new THREE.SphereGeometry(7, 12, 8), basic("#4f9a45"), Math.cos(a) * r, 15, Math.sin(a) * r); }      // street trees
};

const skyline = (g: THREE.Group, rnd: () => number) => {
  dome(g, "#b0589a", "#ffb35c");
  disc(g, 560, "#a98a9c", -0.5);
  add(g, new THREE.SphereGeometry(55, 24, 16), basic("#ffd08a"), -140, 60, -420);      // the low sun
  add(g, new THREE.SphereGeometry(85, 24, 16), basic("#ffb066", { transparent: true, opacity: 0.35, depthWrite: false }), -140, 60, -420);
  const cols = ["#5a4a80", "#66548f", "#4c3d72", "#74629e"], win: number[] = [];
  for (let k = 0; k < 46; k++) { const a = (k / 46) * PI * 2 + rnd() * 0.08, r = 210 + rnd() * 120, w = 26 + rnd() * 34, h = 70 + rnd() * 190, x = Math.cos(a) * r, z = Math.sin(a) * r;
    const b = box(g, w, h, w * 0.8, cols[k % 4], x, 0, z); b.rotation.y = -a;
    for (let j = 0; j < 14; j++) win.push(x + (rnd() - 0.5) * w * 0.9 * Math.sin(a), 6 + rnd() * (h - 10), z - (rnd() - 0.5) * w * 0.9 * Math.cos(a)); }
  const wg = new THREE.BufferGeometry(); wg.setAttribute("position", new THREE.Float32BufferAttribute(win, 3)); g.add(new THREE.Points(wg, new THREE.PointsMaterial({ color: "#ffd77a", size: 3, sizeAttenuation: false, fog: false })));
  for (let k = -8; k <= 8; k++) box(g, 3, 0.1, 400, "#9a7fa8", k * 40, -0.45, 0);      // avenue grid in the dusk
};

const coast = (g: THREE.Group, rnd: () => number) => {
  dome(g, "#18479a", "#6fb4ea");
  disc(g, 560, "#3cc0de", -0.55);
  disc(g, 150, "#7fe0ee", -0.5, 0, -60, 90);      // shallows
  disc(g, 78, "#fff0c0", -0.48);
  disc(g, 86, "#cdb27a", -0.47, 0, 0, 78); disc(g, 92, "#ffffff", -0.46, 0, 0, 86);      // wet sand + foam
  for (let k = 0; k < 14; k++) { const a = rnd() * PI * 2, r = 100 + rnd() * 300, w = disc(g, 3 + rnd() * 3, "#ffffff", -0.5, Math.cos(a) * r, Math.sin(a) * r, 1.8); void w; }
  cyl(g, 4, 7, 50, "#ffffff", -95, 0, -140); cyl(g, 4.2, 4.2, 8, "#d62d2d", -95, 34, -140); cyl(g, 1, 5, 6, "#ffd23f", -95, 51, -140);      // lighthouse
  for (let k = 0; k < 6; k++) { const x = -160 + k * 70, z = -230 - rnd() * 120; add(g, new THREE.ConeGeometry(7, 22, 3), basic("#ffffff"), x, 12, z); box(g, 14, 3, 5, "#8a5a2b", x, 0, z); }      // sailboats
  for (let k = 0; k < 7; k++) { const a = PI * 0.15 + (k / 7) * PI * 0.7, r = 52 + rnd() * 10, x = Math.cos(a) * r, z = Math.sin(a) * r; cyl(g, 0.9, 1.2, 12, "#8a5a2b", x, 0, z); add(g, new THREE.SphereGeometry(5, 10, 8), basic("#2f9e57"), x, 14, z); }      // palms
};
const cyl = (g: THREE.Object3D, rt: number, rb: number, h: number, c: string, x: number, y: number, z: number) => add(g, new THREE.CylinderGeometry(rt, rb, h, 14), basic(c), x, y + h / 2, z);

const fields = (g: THREE.Group, rnd: () => number) => {
  dome(g, "#4f86d4", "#a9cdf2");
  disc(g, 560, "#a8d868", -0.56);
  const cols = ["#f6f19a", "#5aa840", "#e4ef86", "#7ec24e", "#f3dc8e", "#4a9a3a", "#d0e890", "#9ad05a", "#d9b24a"], N = 30, S = 42, pos: number[] = [], col: number[] = [];
  for (let i = 0; i < N; i++) for (let j = 0; j < N; j++) {      // the patchwork: one coloured quad per field, a stripe direction per field
    const x0 = (i - N / 2) * S, z0 = (j - N / 2) * S, c = new THREE.Color(cols[Math.floor(rnd() * cols.length)]), sh = 0.92 + rnd() * 0.12, y = -0.5;
    c.multiplyScalar(sh); const qd = [[x0, z0], [x0 + S - 1.6, z0], [x0 + S - 1.6, z0 + S - 1.6], [x0, z0 + S - 1.6]];
    for (const k of [0, 1, 2, 0, 2, 3]) { pos.push(qd[k][0], y, qd[k][1]); col.push(c.r, c.g, c.b); } }
  const fg = new THREE.BufferGeometry(); fg.setAttribute("position", new THREE.Float32BufferAttribute(pos, 3)); fg.setAttribute("color", new THREE.Float32BufferAttribute(col, 3));
  add(g, fg, new THREE.MeshBasicMaterial({ vertexColors: true, side: THREE.DoubleSide, fog: false }));
  for (let k = -3; k <= 3; k++) { box(g, 1.4, 0.05, 1300, "#e6dfc8", k * 180, -0.47, 0); box(g, 1300, 0.05, 1.4, "#e6dfc8", 0, -0.47, k * 180); }      // farm tracks
  for (let k = 0; k < 14; k++) { const x = (rnd() - 0.5) * 700, z = (rnd() - 0.5) * 700; if (Math.hypot(x, z) < 40) continue; box(g, 14, 9, 11, "#b5382f", x, 0, z); add(g, new THREE.ConeGeometry(11, 6, 4), basic("#5a3a2a"), x, 12, z).rotation.y = PI / 4; }      // barns
  for (let k = 0; k < 40; k++) { const x = (rnd() - 0.5) * 900, z = (rnd() - 0.5) * 900; if (Math.hypot(x, z) < 40) continue; add(g, new THREE.SphereGeometry(4 + rnd() * 3, 8, 6), basic("#2f7d36"), x, 4, z); }      // trees
};

const orbit = (g: THREE.Group, rnd: () => number) => {
  dome(g, "#1c3f94", "#4a7fd6");
  const n = 600, pa = new Float32Array(n * 3); for (let k = 0; k < n; k++) { const a = rnd() * PI * 2, y = 0.05 + rnd() * 0.95, r = 520; pa[k * 3] = Math.cos(a) * Math.sqrt(1 - y * y) * r; pa[k * 3 + 1] = y * r; pa[k * 3 + 2] = Math.sin(a) * Math.sqrt(1 - y * y) * r; }
  const sg = new THREE.BufferGeometry(); sg.setAttribute("position", new THREE.BufferAttribute(pa, 3)); g.add(new THREE.Points(sg, new THREE.PointsMaterial({ color: "#ffffff", size: 3, sizeAttenuation: false, fog: false })));
  const R = 1500, pg = new THREE.SphereGeometry(R, 48, 32), pp = pg.attributes.position, cs: number[] = [], ocean = new THREE.Color("#2a72d8"), land = new THREE.Color("#3f9e4a"), cloud = new THREE.Color("#f4f8ff");
  for (let k = 0; k < pp.count; k++) { const x = pp.getX(k), y = pp.getY(k), z = pp.getZ(k), n1 = Math.sin(x * 0.011) * Math.sin(z * 0.013 + 1) + Math.sin(y * 0.009 + x * 0.004), n2 = Math.sin(x * 0.03 + 2) * Math.sin(z * 0.027) * Math.sin(y * 0.02 + 1);
    const near = Math.hypot(x, z) < 600, c = !near && n1 > 0.55 ? land.clone() : ocean.clone(); if (n2 > (near ? 0.5 : 0.35)) c.lerp(cloud, 0.8); cs.push(c.r, c.g, c.b); }
  pg.setAttribute("color", new THREE.Float32BufferAttribute(cs, 3));
  add(g, pg, new THREE.MeshBasicMaterial({ vertexColors: true, fog: false }), 0, -R - 0.45, 0);      // the planet the pad floats over (its top above the global ground): its curve is the horizon
  add(g, new THREE.SphereGeometry(R * 1.012, 40, 24), basic("#7cc4ff", { transparent: true, opacity: 0.28, side: THREE.BackSide, depthWrite: false }), 0, -R - 0.45, 0);
};

export const BACKDROPS: Record<string, (g: THREE.Group, rnd: () => number) => void> = { room, street, skyline, coast, fields, orbit };

/** a backdrop group (to be placed at the pad centre); hidden until its line is on screen */
export const makeBackdrop = (kind: string, seed: number): THREE.Group | null => {
  const f = BACKDROPS[kind]; if (!f) return null;
  const g = new THREE.Group(); f(g, seeded(seed)); g.visible = false;
  g.traverse((o) => { o.userData.noOcc = true; });
  return g;
};
