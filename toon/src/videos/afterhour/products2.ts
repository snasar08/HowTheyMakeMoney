// Dec 12 (B21): three MORE product pieces for the BUILD room: a car, a phone, a shoe (a line that names "cars" / "phones" / "sneakers" had no piece to hold, lint refused the script). Same rules as products.ts: generic low-poly shapes in the
// brand's colours (accent / dark), NO look-alike logos (a plain round badge + the shape says what it is). They live in their own file so products.ts + insertrig.ts stay byte-identical (pipeline/insert_fit.json is keyed on their hash);
// productsAll.ts is what the rest of the code imports. pipeline/room_kits.PRODUCT_PARTS lists these names too (a test keeps both equal).
import * as THREE from "three";
import { toonMat, outline } from "./common";

export const PRODUCTS2 = ["prod_car", "prod_phone", "prod_shoe"] as const;
export type Product2 = (typeof PRODUCTS2)[number];
export const isProduct2 = (n: string): n is Product2 => (PRODUCTS2 as readonly string[]).includes(n);

const part = (g: THREE.Object3D, geo: THREE.BufferGeometry, col: string, x: number, y: number, z: number, ink = 0.008) => { const m = new THREE.Mesh(geo, toonMat(col)); m.position.set(x, y, z); m.castShadow = true; if (ink) outline(m, ink); g.add(m); return m; };
const box = (g: THREE.Object3D, w: number, h: number, d: number, col: string, x: number, y: number, z: number, ink = 0.008) => part(g, new THREE.BoxGeometry(w, h, d), col, x, y, z, ink);
const cyl = (g: THREE.Object3D, r: number, h: number, col: string, x: number, y: number, z: number, ink = 0.006) => part(g, new THREE.CylinderGeometry(r, r, h, 14), col, x, y, z, ink);

/** the hand-held product, ~0.3 m, origin at its centre, side / face toward +z. Named parts are animated by useProduct2() */
export const productItem2 = (kind: Product2, accent = "#e60012", dark = "#2b2b30"): THREE.Group => {
  const g = new THREE.Group(); g.name = kind;
  if (kind === "prod_car") {                               // a low-poly car seen from the side: brand-coloured body, pale glass cabin, 4 dark wheels with light hubs, a plain round badge on the door (no logo)
    const body = new THREE.Group(); body.name = "body"; g.add(body);
    box(body, 0.32, 0.07, 0.15, accent, 0, -0.02, 0, 0.007); box(body, 0.17, 0.06, 0.14, accent, -0.015, 0.045, 0, 0.007); box(body, 0.15, 0.045, 0.145, "#bfe6f5", -0.015, 0.047, 0, 0.004);
    box(body, 0.018, 0.02, 0.15, "#ffd84a", 0.162, -0.012, 0, 0); box(body, 0.018, 0.02, 0.15, "#d3202f", -0.162, -0.012, 0, 0); box(body, 0.34, 0.012, 0.16, dark, 0, -0.058, 0, 0);
    cyl(body, 0.017, 0.006, "#ffffff", 0.0, -0.02, 0.078, 0).rotation.x = Math.PI / 2;
    for (const [i, x] of [-0.1, 0.1].entries()) for (const [j, z] of [-0.08, 0.08].entries()) {
      const w = new THREE.Group(); w.name = "wheel" + (i * 2 + j); w.position.set(x, -0.055, z); g.add(w);
      const tire = cyl(w, 0.042, 0.03, "#15151a", 0, 0, 0, 0.005); tire.rotation.x = Math.PI / 2; const hub = cyl(w, 0.022, 0.032, "#e8e8ee", 0, 0, 0, 0); hub.rotation.x = Math.PI / 2; box(w, 0.04, 0.008, 0.034, "#7a7f8a", 0, 0, 0, 0);
    }
  } else if (kind === "prod_phone") {                      // a slab phone: dark body, bright screen with a header bar and a grid of coloured app tiles, a round camera dot; brand-coloured edge strip
    box(g, 0.125, 0.25, 0.018, dark, 0, 0, 0, 0.006); box(g, 0.012, 0.25, 0.02, accent, 0.0685, 0, 0, 0.004);
    const sc = box(g, 0.108, 0.222, 0.02, "#e9f3ff", 0, 0, 0.002, 0); sc.name = "screen"; box(sc, 0.1, 0.03, 0.003, accent, 0, 0.09, 0.0, 0);
    const cols = [accent, "#2fae5f", "#f2b01e", "#3b82f6", "#a24bd6", "#ff7a3d", "#14b8c4", "#e0457b"];
    for (let i = 0; i < 8; i++) { const t = box(sc, 0.03, 0.03, 0.003, cols[i], -0.032 + (i % 3) * 0.032, 0.03 - Math.floor(i / 3) * 0.036, 0.0, 0); t.name = "tile" + i; }
    cyl(g, 0.006, 0.006, "#15151a", 0, 0.115, 0.012, 0).rotation.x = Math.PI / 2; box(g, 0.04, 0.004, 0.003, "#15151a", 0, -0.105, 0.012, 0);
  } else {                                                 // prod_shoe: a low-poly sneaker side view: white sole, brand-coloured upper (taller at the heel), dark toe cap and heel tab, light tongue, three plain lace bars, a round badge dot (no logo)
    const up = new THREE.Group(); up.name = "upper"; g.add(up);
    box(g, 0.31, 0.035, 0.12, "#f4f1ea", 0, -0.05, 0, 0.007); box(up, 0.14, 0.09, 0.115, accent, -0.065, 0.0, 0, 0.007); box(up, 0.17, 0.05, 0.115, accent, 0.05, -0.01, 0, 0.007);
    box(up, 0.06, 0.05, 0.118, dark, 0.1, -0.012, 0, 0.005); box(up, 0.03, 0.09, 0.118, dark, -0.125, 0.0, 0, 0.004); box(up, 0.07, 0.04, 0.09, "#fbfaf4", -0.0, 0.045, 0, 0.004);
    for (let i = 0; i < 3; i++) box(up, 0.012, 0.012, 0.126, "#ffffff", 0.0 + i * 0.03, 0.028 + (i === 0 ? 0.0 : -0.004 * i), 0, 0);
    cyl(up, 0.014, 0.004, "#ffffff", -0.06, 0.0, 0.06, 0).rotation.x = Math.PI / 2;
  }
  return g;
};

/** the hero USES the product in a readable move (s runs 0..1..0): the car is pushed along (wheels spin), the phone is swiped (screen tiles shift, the thumb slides), the shoe is turned and its heel lifted. Returns where his working hand goes (item units) */
export const useProduct2 = (g: THREE.Group, kind: Product2, t: number, s = 0, sd = 1): THREE.Vector3 => {
  const by = (n: string) => g.getObjectByName(n);
  if (kind === "prod_car") {
    for (let i = 0; i < 4; i++) { const w = by("wheel" + i); if (w) w.rotation.z = -t * 9; }
    const b = by("body"); if (b) b.position.y = 0.006 * Math.sin(t * 14);
    return new THREE.Vector3(sd * (0.13 * (s - 0.5)), 0.085 + 0.01 * Math.sin(t * 14), 0.05);
  }
  if (kind === "prod_phone") {
    for (let i = 0; i < 8; i++) { const q = by("tile" + i); if (q) q.position.y = 0.03 - Math.floor(i / 3) * 0.036 + 0.02 * (s - 0.5); }
    const sc = by("screen") as THREE.Mesh | undefined; if (sc) (sc.material as THREE.MeshBasicMaterial).color?.setHSL(0.58, 0.9, 0.9 - 0.06 * s);
    return new THREE.Vector3(sd * 0.01, -0.08 + 0.15 * s, 0.03);
  }
  const u = by("upper"); if (u) { u.rotation.z = 0.16 * (s - 0.5); u.position.y = 0.01 * s; }
  return new THREE.Vector3(sd * (0.05 + 0.03 * s), 0.07 + 0.05 * s, 0.07);
};

/** the library piece: a small table with a tray and the product on it (~1.2 m wide), like productStand in products.ts */
export const productStand2 = (kind: Product2, accent = "#e60012", dark = "#2b2b30"): THREE.Group => {
  const g = new THREE.Group();
  box(g, 1.2, 0.07, 0.7, "#f4efe6", 0, 0.9, 0, 0.02); for (const x of [-0.5, 0.5]) for (const z of [-0.28, 0.28]) box(g, 0.07, 0.88, 0.07, "#6b7280", x, 0.44, z, 0.012);
  box(g, 0.8, 0.03, 0.5, dark, 0, 0.955, 0, 0.012);
  const it = productItem2(kind, accent, dark); it.position.set(0, 1.12, 0.02); it.scale.setScalar(1.5); g.add(it);
  return g;
};
