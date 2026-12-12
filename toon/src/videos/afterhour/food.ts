// Dec 3 (Costco round): FOOD pieces for the BUILD room. A line that names a food ("the $1.50 hot dog") gets a real piece: a little stand with a tray, the food
// and a drink, and the hero takes it and bites it (act eat_bite in acts/build.ts). Generic shapes only, no brand marks. pipeline/room_kits.FOOD_PARTS lists these names
// (a pipeline test checks both lists match), so a food noun with no entry here fails the plan lint with the missing part named.
import * as THREE from "three";
import { toonMat, outline } from "./common";

const PI2 = Math.PI / 2;
export const FOODS = ["hot_dog", "burger", "pizza", "ice_cream", "coffee", "donut", "chicken", "fries", "soda", "cake", "sandwich", "cookie", "taco", "burrito", "bowl"] as const;
export type Food = (typeof FOODS)[number];
export const isFood = (n: string): n is Food => (FOODS as readonly string[]).includes(n);

const part = (g: THREE.Object3D, geo: THREE.BufferGeometry, col: string, x: number, y: number, z: number, ink = 0.008) => {
  const m = new THREE.Mesh(geo, toonMat(col)); m.position.set(x, y, z); m.castShadow = true; if (ink) outline(m, ink); g.add(m); return m;
};
const cyl = (g: THREE.Object3D, rt: number, rb: number, h: number, col: string, x: number, y: number, z: number, ink = 0.008) => part(g, new THREE.CylinderGeometry(rt, rb, h, 18), col, x, y, z, ink);
const box = (g: THREE.Object3D, w: number, h: number, d: number, col: string, x: number, y: number, z: number, ink = 0.01) => part(g, new THREE.BoxGeometry(w, h, d), col, x, y, z, ink);
const ball = (g: THREE.Object3D, r: number, col: string, x: number, y: number, z: number) => part(g, new THREE.SphereGeometry(r, 14, 10), col, x, y, z);

/** the hand-held food, centred on its own origin (~0.3 m long). `chunk` is the end the hero bites off: hidden at the bite. */
export const foodItem = (kind: Food): { root: THREE.Group; chunk: THREE.Group } => {
  const root = new THREE.Group(), chunk = new THREE.Group(); root.add(chunk);
  if (kind === "hot_dog") {
    const mk = (g: THREE.Object3D, x: number, len: number) => {   // one stretch of bun + sausage + mustard
      part(g, new THREE.CapsuleGeometry(0.058, len, 6, 12), "#e0a85c", x, 0, 0).rotation.z = PI2;
      part(g, new THREE.CapsuleGeometry(0.036, len + 0.06, 6, 10), "#b5472f", x, 0.045, 0).rotation.z = PI2;
      for (let i = 0; i < 4; i++) box(g, 0.05, 0.012, 0.03, "#ffd23a", x - len / 2 + (i + 0.5) * (len / 4), 0.086, i % 2 ? 0.012 : -0.012, 0);
    };
    mk(root, -0.06, 0.2); mk(chunk, 0.14, 0.1);
  } else if (kind === "burger") {
    const mk = (g: THREE.Object3D, y0: number) => { cyl(g, 0.15, 0.15, 0.05, "#e0a85c", 0, y0, 0); cyl(g, 0.155, 0.155, 0.03, "#6b3a22", 0, y0 + 0.05, 0); cyl(g, 0.16, 0.16, 0.012, "#5fbf4a", 0, y0 + 0.075, 0); box(g, 0.28, 0.012, 0.28, "#ffc21f", 0, y0 + 0.09, 0, 0); part(g, new THREE.SphereGeometry(0.15, 16, 8, 0, PI2 * 4, 0, PI2), "#e0a85c", 0, y0 + 0.1, 0); };
    mk(root, -0.05); chunk.position.set(0.12, 0, 0); box(chunk, 0.08, 0.2, 0.3, "#e0a85c", 0.1, 0.0, 0);
  } else if (kind === "pizza") {
    const tri = new THREE.CylinderGeometry(0.2, 0.2, 0.03, 3); part(root, tri, "#f2b33a", 0, 0, 0).rotation.y = PI2; part(root, new THREE.CylinderGeometry(0.17, 0.17, 0.034, 3), "#e0452f", 0, 0.004, 0).rotation.y = PI2;
    for (const [x, z] of [[-0.02, 0.0], [0.07, 0.06], [0.07, -0.06]]) cyl(root, 0.035, 0.035, 0.04, "#8a2418", x, 0.012, z, 0.005);
    chunk.position.set(0.16, 0, 0); ball(chunk, 0.05, "#f2b33a", 0, 0, 0);
  } else if (kind === "ice_cream") {
    part(root, new THREE.ConeGeometry(0.07, 0.24, 14), "#d9a05b", 0, -0.12, 0).rotation.z = Math.PI;
    ball(root, 0.09, "#ffd6e4", 0, 0.03, 0); chunk.position.set(0, 0.12, 0); ball(chunk, 0.075, "#8a5a3a", 0, 0, 0);
  } else if (kind === "coffee") {
    cyl(root, 0.075, 0.055, 0.2, "#f4f1ea", 0, 0, 0); cyl(root, 0.082, 0.082, 0.025, "#3a2a22", 0, 0.1, 0); cyl(root, 0.08, 0.08, 0.07, "#8a5a36", 0, 0.0, 0);
    chunk.position.set(0, 0.13, 0); cyl(chunk, 0.01, 0.01, 0.06, "#ffffff", 0.03, 0, 0, 0);
  } else if (kind === "donut") {
    const t = part(root, new THREE.TorusGeometry(0.1, 0.05, 10, 20), "#e0a85c", 0, 0, 0); t.rotation.x = PI2; const ic = part(root, new THREE.TorusGeometry(0.1, 0.045, 10, 20), "#ff7fb5", 0, 0.012, 0); ic.rotation.x = PI2;
    chunk.position.set(0.1, 0.02, 0); ball(chunk, 0.045, "#ff7fb5", 0, 0.03, 0);
  } else if (kind === "fries") {
    cyl(root, 0.07, 0.05, 0.12, "#d3202f", 0, -0.06, 0); for (let i = 0; i < 9; i++) box(root, 0.02, 0.16, 0.02, "#f2c230", -0.06 + (i % 5) * 0.03, 0.05 + (i % 3) * 0.01, ((i * 7) % 5 - 2) * 0.012, 0.004);
    chunk.position.set(0.0, 0.14, 0); box(chunk, 0.04, 0.06, 0.02, "#f2c230", 0, 0, 0, 0.004);
  } else if (kind === "soda") {
    cyl(root, 0.075, 0.055, 0.22, "#d3202f", 0, 0, 0); cyl(root, 0.082, 0.082, 0.022, "#f4f4f4", 0, 0.12, 0); box(root, 0.014, 0.16, 0.014, "#ffffff", 0.02, 0.2, 0, 0); chunk.position.set(0.02, 0.26, 0); box(chunk, 0.014, 0.04, 0.014, "#ffffff", 0, 0, 0, 0);
  } else if (kind === "cake") {
    cyl(root, 0.16, 0.16, 0.08, "#f6d7a8", 0, -0.04, 0); cyl(root, 0.165, 0.165, 0.03, "#ff7fb5", 0, 0.02, 0); ball(root, 0.03, "#e5233b", 0, 0.07, 0); chunk.position.set(0.12, 0, 0); box(chunk, 0.1, 0.1, 0.12, "#ff7fb5", 0, 0, 0);
  } else if (kind === "sandwich") {
    // Dec 12 (B25, subway240 shot 4: edge_on_slab 44%, the layers of the scaled-up sandwich are flat bars from the side): every layer is thicker than 30% of its depth (the probe calls a box a slab under 25%)
    box(root, 0.3, 0.05, 0.16, "#e0a85c", 0, -0.055, 0); box(root, 0.3, 0.05, 0.17, "#5fbf4a", 0, -0.005, 0); box(root, 0.28, 0.05, 0.15, "#d9694a", 0, 0.035, 0); box(root, 0.3, 0.05, 0.16, "#e0a85c", 0, 0.075, 0);
    chunk.position.set(0.17, 0.01, 0); box(chunk, 0.08, 0.18, 0.15, "#e0a85c", 0, 0, 0);
  } else if (kind === "cookie") {
    cyl(root, 0.12, 0.12, 0.04, "#c98a4a", 0, 0, 0); for (const [x, z] of [[-0.04, 0.03], [0.05, -0.02], [0.0, -0.06], [0.06, 0.05]]) ball(root, 0.017, "#4a2a18", x, 0.025, z); chunk.position.set(0.12, 0, 0); ball(chunk, 0.05, "#c98a4a", 0, 0, 0);
  } else if (kind === "taco") {
    part(root, new THREE.CylinderGeometry(0.14, 0.14, 0.14, 16, 1, false, 0, Math.PI), "#e8c070", 0, 0, 0).rotation.z = PI2; box(root, 0.22, 0.03, 0.1, "#5fbf4a", 0, 0.04, 0); box(root, 0.16, 0.025, 0.07, "#d9694a", 0, 0.065, 0);
    chunk.position.set(0.14, 0, 0); ball(chunk, 0.05, "#e8c070", 0, 0, 0);
  } else if (kind === "burrito") {
    part(root, new THREE.CapsuleGeometry(0.06, 0.24, 6, 14), "#e8d3a2", 0, 0, 0).rotation.z = PI2;                 // the tortilla roll
    box(root, 0.3, 0.03, 0.1, "#f3efe4", 0, -0.045, 0, 0.004); cyl(root, 0.061, 0.061, 0.02, "#d8dcdf", 0.1, 0, 0).rotation.z = PI2;   // foil wrap band
    for (const [x, c] of [[-0.14, "#5fbf4a"], [-0.145, "#8a2418"], [-0.135, "#f4f1ea"]] as const) ball(root, 0.028, c, x, (x + 0.14) * 4, ((x * 100) % 3) * 0.012);   // filling peeking out of the open end
    chunk.position.set(0.15, 0, 0); ball(chunk, 0.055, "#e8d3a2", 0, 0, 0);
  } else if (kind === "bowl") {
    part(root, new THREE.SphereGeometry(0.14, 18, 10, 0, Math.PI * 2, PI2, PI2), "#f4f1ea", 0, 0.02, 0);          // the bowl
    cyl(root, 0.135, 0.135, 0.02, "#f4f1ea", 0, 0.03, 0); for (const [x, z, c] of [[-0.06, 0.03, "#f6f2e0"], [0.05, 0.05, "#6b3a22"], [0.0, -0.06, "#5fbf4a"], [0.07, -0.03, "#d9442f"], [-0.07, -0.05, "#f2c230"]] as const) cyl(root, 0.045, 0.045, 0.035, c, x, 0.05, z, 0.004);
    chunk.position.set(0.04, 0.09, 0); ball(chunk, 0.045, "#d9442f", 0, 0, 0);
  } else {
    ball(root, 0.14, "#b8742c", 0, 0, 0).scale.set(1.3, 0.9, 0.9); for (const z of [-0.12, 0.12]) { part(root, new THREE.CapsuleGeometry(0.03, 0.12, 4, 8), "#a8661f", 0.12, -0.04, z).rotation.z = 0.8; }
    chunk.position.set(0.14, 0.02, 0); ball(chunk, 0.06, "#c98a3e", 0, 0, 0);
  }
  return { root, chunk };
};

/** a drink cup with a lid and a straw (the "combo" side) */
export const drinkCup = (col = "#e5233b"): THREE.Group => { const g = new THREE.Group(); cyl(g, 0.07, 0.055, 0.2, col, 0, 0.1, 0); cyl(g, 0.075, 0.075, 0.02, "#f4f4f4", 0, 0.21, 0); box(g, 0.012, 0.14, 0.012, "#ffffff", 0.02, 0.28, 0, 0); return g; };

/** the library piece: a small food stand (table, tray, the food + a drink on the tray), ~1.2 m wide */
export const foodStand = (kind: Food): THREE.Group => {
  const g = new THREE.Group();
  box(g, 1.2, 0.07, 0.7, "#f4efe6", 0, 0.9, 0, 0.02); for (const x of [-0.5, 0.5]) for (const z of [-0.28, 0.28]) box(g, 0.07, 0.88, 0.07, "#6b7280", x, 0.44, z, 0.012);
  box(g, 0.8, 0.03, 0.5, "#d3202f", 0, 0.955, 0, 0.012);   // the tray
  const it = foodItem(kind); it.root.position.set(-0.12, 1.06, 0.02); it.root.scale.setScalar(1.35); g.add(it.root);
  const cup = drinkCup(kind === "coffee" ? "#7a4a22" : "#2a7de0"); cup.position.set(0.26, 0.97, 0); g.add(cup);
  box(g, 0.3, 0.05, 0.06, "#e5233b", 0, 1.35, -0.3, 0.01);   // little sign bar on a post
  return g;
};
