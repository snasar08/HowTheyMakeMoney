// Dec 4 (LEGO r23 + Costco): lines that NAME / MEAN something get a sign piece (name_sign, he hangs it and taps it); lines about theme parks get small park models on a table
// (theme_park, he places a ride, a castle, a coaster). Generic shapes only: the sign text is the brand name or the words the line says, in the brand colours.
import * as THREE from "three";
import { toonMat, outline, canvasTex } from "./common";

const part = (g: THREE.Object3D, geo: THREE.BufferGeometry, col: string, x: number, y: number, z: number, ink = 0.012) => { const m = new THREE.Mesh(geo, toonMat(col)); m.position.set(x, y, z); m.castShadow = true; if (ink) outline(m, ink); g.add(m); return m; };
const box = (g: THREE.Object3D, w: number, h: number, d: number, col: string, x: number, y: number, z: number, ink = 0.012) => part(g, new THREE.BoxGeometry(w, h, d), col, x, y, z, ink);

/** a big sign board (~2 x 0.95 m) with the words fitted to the board, in the brand colours */
export const nameSign = (text: string, dark = "#1c2a5e", accent = "#ffd500"): THREE.Group => {
  const g = new THREE.Group(), W = 1024, H = 480, words = String(text || "NAME").toUpperCase().slice(0, 40);
  box(g, 2.0, 0.95, 0.08, accent, 0, 0, 0, 0.02); box(g, 1.88, 0.83, 0.1, dark, 0, 0, 0, 0);
  const tex = canvasTex(W, H, (c) => {
    c.fillStyle = dark; c.fillRect(0, 0, W, H); c.fillStyle = accent; c.textAlign = "center"; c.textBaseline = "middle";
    const lines = words.length > 14 && words.includes(" ") ? [words.slice(0, words.lastIndexOf(" ", Math.ceil(words.length / 2) + 3) > 0 ? words.lastIndexOf(" ", Math.ceil(words.length / 2) + 3) : words.indexOf(" ")), ""] : [words, ""];
    lines[1] = words.slice(lines[0].length).trim(); lines[0] = lines[0].trim();
    const L = lines.filter(Boolean); let size = Math.floor(H / (L.length + 0.6));
    for (const l of L) { c.font = `900 ${size}px "Arial Black", Arial, sans-serif`; const w = c.measureText(l).width; if (w > W * 0.9) size = Math.floor((size * W * 0.9) / w); }
    c.font = `900 ${size}px "Arial Black", Arial, sans-serif`; L.forEach((l, i) => c.fillText(l, W / 2, H / 2 + (i - (L.length - 1) / 2) * size * 1.05));
  });
  const face = new THREE.Mesh(new THREE.PlaneGeometry(1.88, 0.83), new THREE.MeshBasicMaterial({ map: tex, toneMapped: false })); face.position.z = 0.056; g.add(face);
  for (const x of [-0.8, 0.8]) box(g, 0.03, 0.5, 0.03, "#222", x, 0.7, 0, 0);   // hanging cords
  return g;
};

/** three small theme-park models (a ferris wheel, a castle, a roller-coaster loop), each ~0.55 m, origin at the base centre */
export const parkModels = (accent = "#ffd500", dark = "#d01012"): THREE.Group[] => {
  const wheel = new THREE.Group(); part(wheel, new THREE.TorusGeometry(0.26, 0.025, 8, 24), accent, 0, 0.36, 0); for (const a of [0, 1, 2, 3]) { const s = box(wheel, 0.5, 0.015, 0.015, "#e8e8f0", 0, 0.36, 0, 0); s.rotation.z = a * Math.PI / 4; }
  for (let i = 0; i < 8; i++) { const a = i * Math.PI / 4; box(wheel, 0.07, 0.07, 0.07, i % 2 ? dark : "#2a7de0", Math.cos(a) * 0.26, 0.36 + Math.sin(a) * 0.26, 0.04, 0.006); }
  box(wheel, 0.05, 0.36, 0.05, "#59606e", -0.1, 0.18, 0, 0); box(wheel, 0.05, 0.36, 0.05, "#59606e", 0.1, 0.18, 0, 0); box(wheel, 0.4, 0.04, 0.2, "#59606e", 0, 0.02, 0);
  const castle = new THREE.Group(); box(castle, 0.5, 0.26, 0.3, "#e9d9b8", 0, 0.13, 0); for (const x of [-0.27, 0.27]) { box(castle, 0.14, 0.42, 0.14, "#e9d9b8", x, 0.21, 0); part(castle, new THREE.ConeGeometry(0.1, 0.2, 10), dark, x, 0.52, 0); }
  box(castle, 0.12, 0.2, 0.31, "#7a4a2a", 0, 0.1, 0.01, 0.006); part(castle, new THREE.ConeGeometry(0.12, 0.22, 10), accent, 0, 0.37, 0);
  const coaster = new THREE.Group(); part(coaster, new THREE.TorusGeometry(0.2, 0.025, 8, 24), dark, 0, 0.3, 0); box(coaster, 0.6, 0.03, 0.1, "#59606e", 0, 0.03, 0, 0); box(coaster, 0.04, 0.3, 0.04, "#59606e", -0.2, 0.15, 0, 0); box(coaster, 0.04, 0.3, 0.04, "#59606e", 0.2, 0.15, 0, 0); box(coaster, 0.1, 0.07, 0.07, accent, 0.0, 0.1, 0.06, 0.006);
  return [wheel, castle, coaster];
};
/** the library piece: a small table with the three park models standing on it */
/** three mini buildings (a warehouse with a roof + door, a store with an awning, a tower), for lines that count places (warehouses, stores) */
export const miniTownModels = (accent = "#ffd500", dark = "#d01012"): THREE.Group[] => {
  const mk = (w: number, h: number, d: number, roof: string, wall: string) => { const g = new THREE.Group(); box(g, w, h, d, wall, 0, h / 2, 0); box(g, w + 0.04, 0.05, d + 0.04, roof, 0, h + 0.02, 0); box(g, w * 0.3, h * 0.5, 0.02, "#59606e", 0, h * 0.25, d / 2 + 0.01, 0.006); return g; };
  const store = mk(0.4, 0.28, 0.3, accent, "#e9d9b8"); box(store, 0.4, 0.04, 0.12, dark, 0, 0.3, 0.2, 0.006);
  return [mk(0.55, 0.26, 0.38, dark, "#d9dde2"), store, mk(0.22, 0.5, 0.22, accent, "#9aa3b2")];
};
export const themeParkStand = (accent?: string, dark?: string, town = false): THREE.Group => {
  const g = new THREE.Group(); box(g, 1.7, 0.07, 0.8, "#f4efe6", 0, 0.9, 0, 0.02); for (const x of [-0.75, 0.75]) for (const z of [-0.3, 0.3]) box(g, 0.07, 0.88, 0.07, "#6b7280", x, 0.44, z, 0.012);
  box(g, 1.62, 0.02, 0.72, "#5fbf4a", 0, 0.945, 0, 0);   // a patch of grass
  (town ? miniTownModels(accent, dark) : parkModels(accent, dark)).forEach((m, i) => { m.position.set(-0.55 + i * 0.55, 0.95, 0); g.add(m); });
  return g;
};
