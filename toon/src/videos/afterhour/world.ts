// World look round 1 (Dec 1): the "real 3D world" for the sets other than the street. town.ts built the street; this file DRESSES the existing hand-built sets
// (sets.ts makeSet calls dressSet after BUILD): the flat painted sky / skyline planes go, a real tone-mapped HDRI sky dome + a skyline of Kenney city
// buildings (lit windows at night, pastel tints by day) stand behind the place, extras (faceless colour-coded people), parked cars, trees, street furniture
// and room props from the Kenney kits sit around it, so a move of the camera shows real parallax depth instead of a flat backdrop.
// Deterministic. Models must be preloaded (DRESS_MODELS via Ah.tsx); a missing model is skipped, never fatal.
import * as THREE from "three";
import { toonMat, seeded } from "./common";
import { place, tree, darken, glowBox, skyDome } from "./town";
import { addExtra } from "./crowd";
import { hasModel } from "./models";
import type { SetObj, SetName } from "./sets";

type V3 = [number, number, number];
const PI = Math.PI;

export const DRESS_MODELS = [
  "skyscraper", "skyscraperb", "skyscraperc", "skyscraperd", "skyscrapere", "midrise", "officeblock", "glassoffice", "towerblock", "citybuilding", "plaza", "bankbuilding",
  "shop", "storefront", "cornershop", "minimall", "bigstore", "tradehouse", "corporatehq", "widebuildingb",
  "sedan", "taxi", "van", "suv", "hatchback", "sports_sedan", "delivery_truck", "police_car", "luxury_suv", "traffic_cone", "tractor", "cargo_truck",
  "tree", "tall_tree", "autumn_tree", "autumn_tree_tall", "rock_a", "rock_b", "wood_fence", "wood_barrel", "wood_box", "wood_box_large", "tent", "canvas_tent", "log", "wood_pile", "signpost", "wood_hut",
  "bench", "pottedplant", "smallplant", "bookshelf", "desk", "officechair", "pcmonitor", "floorlamp", "sofa", "armchair", "coffeetable", "diningtable", "cupboard", "trashcan", "radio", "speaker", "flatscreen", "coatrack",
  "coffee_cup", "soda_can", "pizza_box", "takeout_box", "paper_bag", "wine_bottle", "cheeseburger", "donut", "baguette",
];

const SKY_NAMES = /sky|backdrop|grad/i;

/** the flat painted sky / skyline planes (wide vertical planes, 100+ m) are replaced by the real dome: hide them (never delete: other code may hold refs) */
export const hideFlatBackdrops = (root: THREE.Object3D, minW = 90): number => {
  let n = 0;
  root.traverse((o) => {
    const m = o as THREE.Mesh; if (!m.isMesh || !(m.geometry instanceof THREE.PlaneGeometry)) return;
    const w = m.geometry.parameters.width, h = m.geometry.parameters.height;
    if (w >= minW && h >= 40 && Math.abs(m.rotation.x) < 0.01 && m.position.y > 5) { m.visible = false; n++; }
  });
  return n;
};

/** a row of real city buildings (Kenney commercial kit) behind the place, x0..x1 across, at depth z, facing +z (toward the lens); `ry` turns the whole row (a window on a side wall) */
export const skyline = (g: THREE.Object3D, o: { night: boolean; x0: number; x1: number; z: number; hMin?: number; hMax?: number; seed?: number; row?: number; ry?: number; origin?: V3 }) => {
  const r = seeded(o.seed ?? 11), seq = ["skyscraperd", "midrise", "skyscraperb", "officeblock", "skyscraperc", "glassoffice", "skyscrapere", "towerblock", "citybuilding", "skyscraper"];
  const grp = new THREE.Group(); grp.userData.noFly = true;
  let x = o.x0 + r() * 2, i = 0;
  while (x < o.x1 && i < 40) {
    const name = seq[(i + Math.floor((o.seed ?? 11) / 3)) % seq.length], h = (o.hMin ?? 18) + r() * ((o.hMax ?? 46) - (o.hMin ?? 18));
    const p = place(grp, name, 0, 0, 0, { h });
    if (p) { p.m.position.set(x + p.w / 2, 0, o.z - r() * 7 * (o.row ?? 1)); darken(p.m, o.night); x += p.w + 0.6 + r() * 2.2; }
    else { const b = new THREE.Mesh(new THREE.BoxGeometry(6, h, 6), toonMat(o.night ? "#2a2a4a" : "#c8b8a8")); b.position.set(x + 3, h / 2, o.z); grp.add(b); x += 7; }
    i++;
  }
  if (o.origin) grp.position.set(...o.origin);
  grp.rotation.y = o.ry ?? 0; g.add(grp); return grp;
};

/** low pastel shops (2 rows, lit shop fronts by night) in front of the high skyline: a believable street-level block */
export const lowRow = (g: THREE.Object3D, o: { night: boolean; x0: number; x1: number; z: number; seed?: number; ry?: number; origin?: V3 }) => {
  const r = seeded(o.seed ?? 5), seq = ["shop", "storefront", "cornershop", "minimall", "tradehouse", "bigstore", "bankbuilding"];
  const grp = new THREE.Group(); grp.userData.noFly = true; let x = o.x0, i = 0;
  while (x < o.x1 && i < 30) {
    const p = place(grp, seq[(i * 3 + (o.seed ?? 5)) % seq.length], 0, 0, 0, { h: 5 + r() * 3.5 });
    if (!p) break;
    p.m.position.set(x + p.w / 2, 0, o.z - r() * 1.5); darken(p.m, o.night); x += p.w + 0.3 + r() * 0.8; i++;
  }
  if (o.origin) grp.position.set(...o.origin);
  grp.rotation.y = o.ry ?? 0; g.add(grp); return grp;
};

const SHIRTS = ["#e5233b", "#2a9df4", "#ffc21f", "#7cff6b", "#c77dff", "#ff8a1a", "#ffffff", "#2a2a3a"];
/** colour-coded background people at the given spots [x, z, yaw]: round-two upgrade, they are OUR characters (face, outline, realistic varied skin tones), see crowd.ts */
export const extras = (g: THREE.Object3D, spots: [number, number, number][], seed = 3, shirts: string[] = SHIRTS, y = 0, s = 1) => {
  const r = seeded(seed * 31 + 5);
  spots.forEach(([x, z, ry], i) => { addExtra(g, { x, z, ry, role: "athlete", r, body: shirts[(i + seed) % shirts.length], y, s: s * (0.94 + ((i * 7 + seed) % 5) * 0.03) }); });
};

/** parked cars [model, x, z, yaw, length] */
export const cars = (g: THREE.Object3D, list: [string, number, number, number, number?][]) => {
  for (const [n, x, z, ry, l] of list) place(g, n, x, z, ry, { l: l ?? (n === "delivery_truck" || n === "cargo_truck" ? 5.6 : 4.2) });
};

/** a ring of trees / rocks [model, x, z, height] */
export const scatter = (g: THREE.Object3D, list: [string, number, number, number, number?][]) => {
  for (const [n, x, z, h, ry] of list) place(g, n, x, z, ry ?? (x * 7 + z * 3) % 6.28, { h });
};

type Dress = (s: SetObj) => void;

/** the planes that are windows / a painted city: find a vertical plane near a position and hide it (the real skyline replaces it) */
const hidePlaneAt = (root: THREE.Object3D, x: number, y: number, z: number, tol = 0.6): boolean => {
  let hit = false;
  root.traverse((o) => { const m = o as THREE.Mesh; if (!m.isMesh || !(m.geometry instanceof THREE.PlaneGeometry) || hit) return;
    if (Math.abs(m.position.x - x) < tol && Math.abs(m.position.y - y) < tol && Math.abs(m.position.z - z) < tol) { m.visible = false; hit = true; } });
  return hit;
};

/** open-air sets: real sky dome + a city (or a tree line) behind the stands + extras */
const outdoor = (night: boolean, z: number, o: { low?: boolean; trees?: boolean; ry?: number; seed?: number; x0?: number; x1?: number; hMax?: number } = {}): Dress => (s) => {
  hideFlatBackdrops(s.root); skyDome(s.root, night, o.ry ?? (night ? 0.6 : 3.4));
  skyline(s.root, { night, x0: o.x0 ?? -80, x1: o.x1 ?? 90, z, seed: o.seed ?? 11, hMax: o.hMax ?? 46, row: 1.4 });
  skyline(s.root, { night, x0: (o.x0 ?? -80) + 6, x1: (o.x1 ?? 90), z: z + 14, seed: (o.seed ?? 11) + 5, hMin: 12, hMax: 26, row: 0.8 });
  if (o.low) lowRow(s.root, { night, x0: -70, x1: 80, z: z + 22, seed: o.seed ?? 5 });
  if (o.trees) { const r = seeded(77); for (let i = 0; i < 22; i++) place(s.root, i % 3 ? "tall_tree" : "tree", -46 + i * 4.4 + r() * 2, z + 30 + r() * 6, r() * 6, { h: 5 + r() * 4 }); }
};

/** a window wall on the -x side (boardroom): real buildings beyond the glass, rotated so their fronts face the room */
const sideWindow = (night: boolean, x: number, z0: number, z1: number, plane: V3): Dress => (s) => {
  hidePlaneAt(s.root, ...plane);
  skyDome(s.root, night, night ? 0.6 : 3.4);
  skyline(s.root, { night, x0: -z1 - 6, x1: -z0 + 6, z: x - 14, seed: 23, ry: PI / 2, hMin: 26, hMax: 56, row: 1.2 });
  skyline(s.root, { night, x0: -z1 - 14, x1: -z0 + 14, z: x - 38, seed: 29, ry: PI / 2, hMin: 34, hMax: 66, row: 1.2 });
};

/** a window wall at the back (office): real buildings + sky beyond the glass */
const backWindow = (night: boolean, plane: V3, z: number): Dress => (s) => {
  hidePlaneAt(s.root, ...plane);
  skyDome(s.root, night, night ? 0.6 : 2.1);
  skyline(s.root, { night, x0: -60, x1: 60, z, seed: 37, hMin: 16, hMax: 44, row: 1.2 });
  lowRow(s.root, { night, x0: -40, x1: 40, z: z + 9, seed: 9 });   // (z + 9: stays behind the office hall end)
};

const SIDE = ["#e5233b", "#ffffff", "#2a7de0", "#ffc21f", "#7b3fe4", "#2a2a3a"];

const DRESS: Partial<Record<SetName, Dress>> = {
  gridiron: (s) => {
    outdoor(true, -46, { seed: 12 })(s);
    // team staff, officials and photographers along the far sideline, small and in colour: depth + life behind the hero
    extras(s.root, Array.from({ length: 16 }, (_, i): [number, number, number] => [-5 + i * 1.45 + (i % 3) * 0.2, -14.55 - (i % 2) * 0.5, 0.1]), 5, ["#2a6df0", "#ffffff", "#2a6df0", "#2a2a3a", "#f2c230", "#ff4d4d"], 0, 0.78);
    extras(s.root, [[-7.2, -2, 1.6], [-7.6, 1.2, 1.5], [-7.0, -6, 1.7]], 2, ["#ffffff", "#2a2a3a"], 0, 0.78);
  },
  tennis: outdoor(false, -70, { seed: 31, low: false }),
  pitch: outdoor(true, -62, { seed: 41 }),
  diamond: outdoor(true, -66, { seed: 51 }),
  golf: outdoor(false, -90, { seed: 61, trees: true }),
  track: outdoor(true, -60, { seed: 71 }),
  beach: outdoor(false, -80, { seed: 81 }),
  office: backWindow(false, [0, 3.0, -9.8], -38),   // round 2: the deep hall (hall.ts) runs to z -23, the city stands beyond it
  stall: (s) => {
    outdoor(true, -36, { seed: 21, hMax: 40 })(s);
    lowRow(s.root, { night: true, x0: -40, x1: 40, z: -27, seed: 6 });
    extras(s.root, [[-9, -13, 0], [-6.5, -12, 0.3], [-3, -14, 0], [3.5, -13, 0], [7, -12.5, -0.3], [10, -14, 0]], 6, ["#c77dff", "#ffd23a", "#37e0ff", "#ff8ad0", "#ffffff"], 0, 0.9);
  },
  farm: (s) => {
    hideFlatBackdrops(s.root); skyDome(s.root, false, 1.4);
    const r = seeded(14);
    for (let i = 0; i < 18; i++) place(s.root, i % 3 ? "tall_tree" : "autumn_tree_tall", -40 + i * 4.6 + r() * 2, -24 - r() * 10, r() * 6, { h: 6 + r() * 4 });
    place(s.root, "tractor", 3.4, -9, 2.6, { l: 3.6 }); place(s.root, "wood_pile", -3.6, -6.5, 0.4, { h: 1.1 }); place(s.root, "wood_barrel", 4.6, -6, 0, { h: 0.9 });
    place(s.root, "signpost", -4.2, 0.5, 0.5, { h: 1.9 });
    extras(s.root, [[7, -14, 0.3], [-8, -16, -0.2]], 4, ["#e5233b", "#2a9df4"], 0, 0.9);
  },
  boardroom: sideWindow(true, -6.5, -15, 7, [-6.5, 3.2, -4]),
  court: (s) => {
    extras(s.root, [-7.9, -5.5, -3, -0.5, 2.5, 5.5].map((z, i): [number, number, number] => [-7.9, z, PI / 2 + (i % 2) * 0.2]), 1, SIDE, 0, 0.8);
    extras(s.root, [-6, -3, 0.5, 3.5].map((z, i): [number, number, number] => [7.9, z, -PI / 2]), 4, SIDE, 0, 0.8);
    extras(s.root, [[-6, -8.1, 0], [-4.4, -8.2, 0.2], [4.4, -8.2, -0.2], [6, -8.1, 0]], 3, ["#7b3fe4", "#ffc21f"], 0, 0.8);
  },
};
export const DRESSED_SETS = Object.keys(DRESS) as SetName[];
export const dressSet = (name: SetName, s: SetObj): void => { const f = DRESS[name]; if (f) { try { f(s); } catch (e) { console.warn("dress failed", name, String(e)); } } };
void glowBox; void tree; void hasModel;
