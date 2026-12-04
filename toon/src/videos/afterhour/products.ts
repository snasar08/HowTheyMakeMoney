// Dec 4 (Nintendo): PRODUCT pieces for the BUILD room (the non-food twin of food.ts). Any product a line names (cards, a console, a handheld, a tablet console, game cartridges) is a real piece
// the hero HOLDS and shows on that line (act show_product). Generic shapes only: no look-alike hardware, brand colours only. pipeline/room_kits.PRODUCT_PARTS lists these names (a test keeps both equal).
import * as THREE from "three";
import { toonMat, outline } from "./common";

export const PRODUCTS = ["prod_deck", "prod_console", "prod_handheld", "prod_tablet", "prod_cartridge"] as const;
export type Product = (typeof PRODUCTS)[number];
export const isProduct = (n: string): n is Product => (PRODUCTS as readonly string[]).includes(n);

const part = (g: THREE.Object3D, geo: THREE.BufferGeometry, col: string, x: number, y: number, z: number, ink = 0.008) => { const m = new THREE.Mesh(geo, toonMat(col)); m.position.set(x, y, z); m.castShadow = true; if (ink) outline(m, ink); g.add(m); return m; };
const box = (g: THREE.Object3D, w: number, h: number, d: number, col: string, x: number, y: number, z: number, ink = 0.008) => part(g, new THREE.BoxGeometry(w, h, d), col, x, y, z, ink);
const cyl = (g: THREE.Object3D, r: number, h: number, col: string, x: number, y: number, z: number, ink = 0.006) => part(g, new THREE.CylinderGeometry(r, r, h, 14), col, x, y, z, ink);

/** the hand-held product, ~0.3 m, origin at its centre, front (screen / face) toward +z */
export const productItem = (kind: Product, accent = "#e60012", dark = "#2b2b30"): THREE.Group => {
  const g = new THREE.Group(); g.name = kind;
  if (kind === "prod_deck") {                                   // a deck of playing cards: a thick stack, the top card has a diamond back
    for (let i = 0; i < 6; i++) box(g, 0.2, 0.3, 0.012, i % 2 ? "#f4f1ea" : "#e8e4d8", 0.004 * i, 0.003 * i, -0.036 + i * 0.014, 0.004);
    box(g, 0.2, 0.3, 0.012, accent, 0.02, 0.015, 0.05, 0.005); const d = box(g, 0.08, 0.08, 0.014, "#ffffff", 0.02, 0.015, 0.058, 0); d.rotation.z = Math.PI / 4;
    const f = box(g, 0.2, 0.3, 0.012, "#ffffff", -0.03, -0.02, 0.07, 0.005); f.rotation.z = 0.25; box(f, 0.05, 0.05, 0.014, accent, 0, 0, 0, 0);   // a card fanned out
  } else if (kind === "prod_console") {                         // a box console: white body, brand stripe, cartridge slot, a controller beside it
    box(g, 0.3, 0.07, 0.2, "#f4f1ea", 0, 0, 0, 0.007); box(g, 0.3, 0.02, 0.202, accent, 0, 0.03, 0, 0); box(g, 0.14, 0.012, 0.02, "#15151a", -0.02, 0.0, 0.1, 0);
    cyl(g, 0.012, 0.012, "#15151a", 0.1, 0.0, 0.1, 0); box(g, 0.1, 0.03, 0.06, "#cfd3d8", 0.03, -0.01, 0.16, 0.005); box(g, 0.02, 0.004, 0.02, dark, -0.0, 0.01, 0.16, 0); cyl(g, 0.008, 0.01, accent, 0.05, 0.01, 0.16, 0);
  } else if (kind === "prod_handheld") {                        // a grey handheld: screen, cross pad, two round buttons
    box(g, 0.17, 0.27, 0.04, "#aeb3bb", 0, 0, 0, 0.007); box(g, 0.12, 0.1, 0.012, "#15151a", 0, 0.07, 0.022, 0); box(g, 0.1, 0.08, 0.013, "#9bb878", 0, 0.07, 0.024, 0);
    box(g, 0.05, 0.014, 0.012, dark, -0.04, -0.06, 0.024, 0); box(g, 0.014, 0.05, 0.012, dark, -0.04, -0.06, 0.024, 0); cyl(g, 0.014, 0.012, accent, 0.04, -0.05, 0.026, 0).rotation.x = Math.PI / 2; cyl(g, 0.014, 0.012, accent, 0.06, -0.075, 0.026, 0).rotation.x = Math.PI / 2;
  } else if (kind === "prod_tablet") {                          // a tablet with two side controllers (brand colours)
    box(g, 0.26, 0.15, 0.02, "#15151a", 0, 0, 0, 0.006); box(g, 0.235, 0.125, 0.022, "#6fd0ff", 0, 0, 0.002, 0);
    box(g, 0.05, 0.17, 0.03, accent, -0.157, 0, 0, 0.006); box(g, 0.05, 0.17, 0.03, dark, 0.157, 0, 0, 0.006); cyl(g, 0.012, 0.016, "#f4f1ea", -0.157, 0.04, 0.02, 0).rotation.x = Math.PI / 2; cyl(g, 0.012, 0.016, "#f4f1ea", 0.157, -0.04, 0.02, 0).rotation.x = Math.PI / 2;
  } else {                                                 // cartridge: a grey game cartridge with a label
    box(g, 0.12, 0.14, 0.022, "#9aa0a8", 0, 0, 0, 0.006); box(g, 0.09, 0.07, 0.024, accent, 0, 0.015, 0, 0); box(g, 0.08, 0.03, 0.022, "#5c626b", 0, -0.065, 0, 0);
  }
  return g;
};

/** the library piece: a small table with a tray and the product on it (~1.2 m wide), like foodStand */
export const productStand = (kind: Product, accent = "#e60012", dark = "#2b2b30"): THREE.Group => {
  const g = new THREE.Group();
  box(g, 1.2, 0.07, 0.7, "#f4efe6", 0, 0.9, 0, 0.02); for (const x of [-0.5, 0.5]) for (const z of [-0.28, 0.28]) box(g, 0.07, 0.88, 0.07, "#6b7280", x, 0.44, z, 0.012);
  box(g, 0.8, 0.03, 0.5, dark, 0, 0.955, 0, 0.012);
  const it = productItem(kind, accent, dark); it.position.set(0, 1.12, 0.02); it.scale.setScalar(1.5); g.add(it);
  return g;
};
