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
/** three mini buildings for lines that count places (stores, warehouses, restaurants): each takes the brand's hq KIND (store / cafe: awning + big window, warehouse: long hall + roll-up door, factory: chimney, office: tower),
 *  the brand colours on walls (dark) and roof + awning (accent), an entrance, and the brand name as plain text on a small badge plate (no logos). Wall / roof meshes carry userData.town so the probe can fail untinted (white) buildings. */
export const miniTownModels = (accent = "#ffd500", dark = "#d01012", kind = "store", name = ""): THREE.Group[] => {
  const tint = (m: THREE.Mesh) => { m.userData.town = true; return m; };
  const plate = (g: THREE.Group, w: number, y: number, z: number) => {   // the name on a small badge plate above the entrance
    const W = 256, H = 64, words = String(name || "").toUpperCase().slice(0, 14); if (!words) return;
    const tex = canvasTex(W, H, (c) => { c.fillStyle = dark; c.fillRect(0, 0, W, H); c.fillStyle = "#ffffff"; c.textAlign = "center"; c.textBaseline = "middle"; let size = 44; c.font = `900 ${size}px Arial, sans-serif`; const mw = c.measureText(words).width; if (mw > W * 0.9) size = Math.floor((size * W * 0.9) / mw); c.font = `900 ${size}px Arial, sans-serif`; c.fillText(words, W / 2, H / 2 + 2); });
    const m = new THREE.Mesh(new THREE.PlaneGeometry(w, w / 4), new THREE.MeshBasicMaterial({ map: tex, toneMapped: false })); m.position.set(0, y, z); g.add(m);
  };
  type Cfg = { w: number; h: number; d: number; awning?: boolean; windows?: boolean; roll?: boolean; chimney?: boolean; gable?: boolean; badge?: boolean };
  const mk = (c: Cfg) => {
    const g = new THREE.Group(), { w, h, d } = c, fz = d / 2;
    tint(box(g, w, h, d, accent, 0, h / 2, 0));                                              // brand-coloured walls (accent: they pop from the dark room walls)
    if (c.gable) { const r = part(g, new THREE.ConeGeometry(Math.hypot(w, d) * 0.56, h * 0.45, 4), dark, 0, h + h * 0.22, 0); r.rotation.y = Math.PI / 4; tint(r); } else { const rt = Math.max(0.05, 0.3 * Math.min(w, d)); tint(box(g, w + 0.04, rt, d + 0.04, dark, 0, h - 0.005 + rt / 2, 0)); }   // roof in the dark brand colour; Dec 12 (B25, ikea230 shot 14: edge_on_slab 53%, the roof of a model seen from table height): a roof is a slab to the probe when thinner than 25% of its depth, so it is 30% of the smaller footprint side (a chunky cartoon roof)
    const dw = c.roll ? w * 0.5 : w * 0.22; box(g, dw, c.roll ? h * 0.6 : h * 0.55, 0.02, c.roll ? accent : "#e8d9b0", c.roll ? 0 : (c.windows ? w * 0.28 : 0), (c.roll ? h * 0.6 : h * 0.55) / 2, fz + 0.011, 0.006);      // entrance / roll-up door
    if (c.windows) box(g, w * 0.42, h * 0.32, 0.02, "#bfe3f2", -w * 0.2, h * 0.45, fz + 0.011, 0.006);      // a big shop window
    if (c.awning) { for (let k = 0; k < 6; k++) tint(box(g, w / 6, 0.035, 0.13, k % 2 ? "#f6f1e6" : dark, -w / 2 + w / 12 + k * (w / 6), h * 0.66, fz + 0.07, 0.004)); }   // striped awning over the entrance
    if (c.chimney) { tint(box(g, 0.07, 0.22, 0.07, dark, w * 0.3, h + 0.13, 0)); box(g, 0.09, 0.03, 0.09, accent, w * 0.3, h + 0.25, 0, 0.004); }
    if (c.badge !== false) plate(g, Math.min(0.34, w * 0.85), h * (c.awning ? 0.86 : 0.8), fz + 0.013);
    return g;
  };
  const sets: Record<string, Cfg[]> = {
    store: [{ w: 0.56, h: 0.26, d: 0.34, awning: true, windows: true }, { w: 0.4, h: 0.3, d: 0.3, awning: true, gable: true }, { w: 0.3, h: 0.4, d: 0.28, windows: true }],
    warehouse: [{ w: 0.62, h: 0.24, d: 0.42, roll: true }, { w: 0.46, h: 0.28, d: 0.36, roll: true }, { w: 0.3, h: 0.4, d: 0.3, windows: true }],
    factory: [{ w: 0.5, h: 0.28, d: 0.36, chimney: true, roll: true }, { w: 0.4, h: 0.34, d: 0.3, chimney: true }, { w: 0.3, h: 0.22, d: 0.3, roll: true }],
    office: [{ w: 0.26, h: 0.52, d: 0.26, windows: true }, { w: 0.4, h: 0.32, d: 0.3, windows: true }, { w: 0.3, h: 0.22, d: 0.3, awning: true }],
    studio: [{ w: 0.5, h: 0.3, d: 0.36, windows: true, awning: true }, { w: 0.34, h: 0.4, d: 0.3, windows: true }, { w: 0.3, h: 0.24, d: 0.3, roll: true }],
  };
  return (sets[kind] ?? sets.store).map(mk);
};
export const themeParkStand = (accent?: string, dark?: string, town = false, kind?: string, name?: string): THREE.Group => {
  const g = new THREE.Group(); box(g, 1.7, 0.22, 0.8, "#f4efe6", 0, 0.825, 0, 0.02);      // Dec 12 (B23, ikea230 shot 14 / subway240 shot 19: edge_on_slab 53% / 37% on place_model): a 0.07 m top is a "thin slab" to the probe (thickness < 25% of its depth) and a flat bar from a low lens; 0.22 m is a table top, the surface stays at 0.935
   for (const x of [-0.75, 0.75]) for (const z of [-0.3, 0.3]) box(g, 0.07, 0.88, 0.07, "#6b7280", x, 0.44, z, 0.012);
  box(g, 1.62, 0.02, 0.72, "#5fbf4a", 0, 0.945, 0, 0).userData.noOcc = true;   // a patch of grass (a paper-thin patch ON the table top is no slab either: probe skips noOcc)
  (town ? miniTownModels(accent, dark, kind, name) : parkModels(accent, dark)).forEach((m, i) => { if (town) m.scale.setScalar(1.3); m.position.set(-0.6 + i * 0.6, 0.95, 0); g.add(m); });
  return g;
};
