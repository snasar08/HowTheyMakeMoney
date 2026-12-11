// World + light (wlA, Dec 1): the "real 3D town" look of the reference Shorts. One street builder, two grades:
//   day   = saturated low-poly town, blue sky with clouds (ThatStickmanExplains)
//   night = navy/violet street, neon signs, warm gold shop windows, wet road streaks, volumetric lamp cones (Ricks Clips)
// Buildings and cars are the Kenney CC0 kits (models.ts, restyled to cel shading); the sky is a tone-mapped Poly Haven HDRI (CC0, public/models/polyhaven).
// Everything is deterministic. Models must be preloaded (WORLD_MODELS + loadWorldSky), a missing model is skipped, never fatal.
import * as THREE from "three";
import { staticFile } from "remotion";
import { toonMat, paintMat, canvasTex, seeded, outline } from "./common";
import { makeModelGroup, hasModel } from "./models";

export const WORLD_SETS = ["town", "street", "garage", "showroom"];
export const WORLD_MODELS = [
  "shop", "storefront", "cornershop", "minimall", "officeblock", "bankbuilding", "midrise", "tradehouse", "citybuilding", "plaza", "glassoffice", "towerblock", "bigstore",
  "skyscraper", "skyscraperb", "skyscraperc", "skyscraperd", "skyscrapere", "widebuildingb",
  "sedan", "taxi", "van", "suv", "hatchback", "sports_sedan", "delivery_truck", "police_car", "traffic_cone", "garbage_truck",
];

// ---------- sky (Poly Haven HDRI, tone-mapped to a 1k jpg) ----------
const SKY = new Map<string, THREE.Texture>();
export const loadWorldSky = (): Promise<void> => Promise.all(["day_sky", "night_sky"].map((n) =>
  new THREE.TextureLoader().loadAsync(staticFile(`models/polyhaven/${n}.jpg`)).then((t) => { t.colorSpace = THREE.SRGBColorSpace; t.mapping = THREE.EquirectangularReflectionMapping; SKY.set(n, t); })
    .catch((e) => console.warn("sky failed", n, String(e))))).then(() => undefined);

export const skyDome = (g: THREE.Group, night: boolean, ry = 0) => {
  const t = SKY.get(night ? "night_sky" : "day_sky");
  const mat = new THREE.MeshBasicMaterial({ map: t ?? null, color: night ? new THREE.Color("#7f6fff").multiplyScalar(1.15) : new THREE.Color("#ffffff"), side: THREE.BackSide, fog: false, depthWrite: false, toneMapped: false });
  if (!t) mat.color.set(night ? "#1a1240" : "#9fd0ff");
  const d = new THREE.Mesh(new THREE.SphereGeometry(190, 40, 20), mat);
  d.rotation.y = ry; d.renderOrder = -10; d.userData.noFly = true; d.castShadow = false; d.receiveShadow = false; g.add(d);
  return d;
};

// ---------- small helpers ----------
type V3 = [number, number, number];
const PI = Math.PI;
const bxm = (p: THREE.Object3D, w: number, h: number, d: number, mat: THREE.Material, x: number, y: number, z: number, ol = 0, cast = true) => {
  const m = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), mat); m.position.set(x, y, z); m.castShadow = cast; m.receiveShadow = true; if (ol) outline(m, ol); p.add(m); return m;
};
const cyl = (p: THREE.Object3D, rt: number, rb: number, h: number, mat: THREE.Material, x: number, y: number, z: number, ol = 0, seg = 12) => {
  const m = new THREE.Mesh(new THREE.CylinderGeometry(rt, rb, h, seg), mat); m.position.set(x, y, z); m.castShadow = true; m.receiveShadow = true; if (ol) outline(m, ol); p.add(m); return m;
};
const ball = (p: THREE.Object3D, r: number, mat: THREE.Material, x: number, y: number, z: number, ol = 0, seg = 14) => {
  const m = new THREE.Mesh(new THREE.SphereGeometry(r, seg, seg - 4), mat); m.position.set(x, y, z); m.castShadow = true; m.receiveShadow = true; if (ol) outline(m, ol); p.add(m); return m;
};
const flat = (p: THREE.Object3D, w: number, d: number, mat: THREE.Material, x: number, y: number, z: number) => {
  const m = new THREE.Mesh(new THREE.PlaneGeometry(w, d), mat); m.rotation.x = -PI / 2; m.position.set(x, y, z); m.receiveShadow = true; p.add(m); return m;
};
export const glowBox = (p: THREE.Object3D, w: number, h: number, d: number, color: string, x: number, y: number, z: number, k = 2.2) => {
  const m = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), new THREE.MeshBasicMaterial({ color: new THREE.Color(color).multiplyScalar(k), toneMapped: true })); m.position.set(x, y, z); m.userData.noFly = true; p.add(m); return m;
};
const rep = (t: THREE.Texture, x: number, y: number) => { t.wrapS = t.wrapT = THREE.RepeatWrapping; t.repeat.set(x, y); return t; };

/** place a library model so that it is `h` tall (or `l` long on its longer horizontal side); returns the group and its footprint */
export const place = (g: THREE.Object3D, name: string, x: number, z: number, ry: number, o: { h?: number; l?: number; y?: number } = {}) => {
  const m = hasModel(name) ? makeModelGroup(name) : null; if (!m) return null;
  const b = new THREE.Box3().setFromObject(m), s = b.getSize(new THREE.Vector3());
  const k = o.h ? o.h / Math.max(0.01, s.y) : (o.l ?? 1) / Math.max(0.01, s.x, s.z);
  m.scale.setScalar(k); m.position.set(x, o.y ?? 0, z); m.rotation.y = ry; m.userData.noFly = true; g.add(m);
  return { m, w: s.x * k, h: s.y * k, d: s.z * k };
};

const roadTex = (night: boolean) => canvasTex(256, 256, (c) => {
  c.fillStyle = night ? "#23243a" : "#4a4e5a"; c.fillRect(0, 0, 256, 256); const r = seeded(81);
  for (let i = 0; i < 900; i++) { c.fillStyle = r() < 0.5 ? (night ? "#2d2f48" : "#555a68") : (night ? "#1b1c2e" : "#3d414c"); c.fillRect(r() * 256, r() * 256, 2 + r() * 3, 2 + r() * 3); }
  c.strokeStyle = night ? "rgba(10,8,20,0.5)" : "rgba(30,30,40,0.4)"; c.lineWidth = 2; c.beginPath(); c.moveTo(0, 90); c.lineTo(90, 100); c.lineTo(130, 150); c.stroke();   // a patched crack
});
const walkTex = (night: boolean) => canvasTex(256, 256, (c) => {
  c.fillStyle = night ? "#46435e" : "#c9c4b8"; c.fillRect(0, 0, 256, 256); c.strokeStyle = night ? "#34324a" : "#a39e92"; c.lineWidth = 4;
  for (let i = 0; i <= 4; i++) { c.beginPath(); c.moveTo(0, i * 64); c.lineTo(256, i * 64); c.stroke(); c.beginPath(); c.moveTo(i * 64, 0); c.lineTo(i * 64, 256); c.stroke(); }
});
/** the lit shop windows of a ground floor: pane grid, warm light, a few shelf silhouettes */
const shopWinTex = (warm: string, seed: number, night: boolean) => canvasTex(256, 128, (c) => {
  const r = seeded(seed);
  c.fillStyle = night ? warm : "#9ad8f2"; c.fillRect(0, 0, 256, 128);
  const g = c.createLinearGradient(0, 0, 0, 128); g.addColorStop(0, night ? "rgba(255,255,255,0.35)" : "rgba(255,255,255,0.55)"); g.addColorStop(1, "rgba(0,0,0,0.25)"); c.fillStyle = g; c.fillRect(0, 0, 256, 128);
  for (let i = 0; i < 9; i++) { c.fillStyle = ["#e5233b", "#ffc21f", "#2a7de0", "#7cff6b", "#ff8ad0"][Math.floor(r() * 5)]; const w = 10 + r() * 22, h = 14 + r() * 30; c.fillRect(8 + i * 27 + r() * 4, 128 - h - 4, w, h); }
  c.fillStyle = night ? "rgba(40,20,10,0.55)" : "rgba(30,60,80,0.45)"; c.fillRect(0, 118, 256, 10);
  c.strokeStyle = "#2a2230"; c.lineWidth = 6; c.strokeRect(0, 0, 256, 128); c.beginPath(); c.moveTo(128, 0); c.lineTo(128, 128); c.stroke();
});
const winGridTex = (night: boolean, seed: number, tint: string) => canvasTex(128, 256, (c) => {
  const r = seeded(seed); c.fillStyle = tint; c.fillRect(0, 0, 128, 256);
  for (let j = 0; j < 8; j++) for (let i = 0; i < 4; i++) {
    const lit = night ? r() < 0.55 : r() < 0.2;
    c.fillStyle = night ? (lit ? ["#ffd36b", "#ffe9a8", "#ffb050", "#9fe8ff"][Math.floor(r() * 4)] : "#16142c") : (lit ? "#fff3b0" : "#6fb4dc");
    c.fillRect(8 + i * 30, 8 + j * 31, 20, 22);
  }
});

export const person = (g: THREE.Object3D, x: number, z: number, ry: number, shirt: string, skin: string, s = 1) => {   // faceless distant extra: bean body + round head
  const p = new THREE.Group(); p.position.set(x, 0, z); p.rotation.y = ry; p.scale.setScalar(s); p.userData.noFly = true;
  cyl(p, 0.1, 0.1, 0.6, toonMat("#2a2f4a"), 0, 0.3, 0, 0.012, 8);
  const body = cyl(p, 0.2, 0.17, 0.62, toonMat(shirt), 0, 0.92, 0, 0.014, 10); body.castShadow = false;
  ball(p, 0.17, toonMat(skin), 0, 1.4, 0, 0.014, 10);
  const sh = new THREE.Mesh(new THREE.CircleGeometry(0.3, 12), new THREE.MeshBasicMaterial({ color: "#000", transparent: true, opacity: 0.35, depthWrite: false })); sh.rotation.x = -PI / 2; sh.position.y = 0.02; p.add(sh);
  g.add(p); return p;
};

/** vertical wet-road reflection streak under a light (additive, fades out) */
let STREAK: THREE.CanvasTexture | null = null;
export const streak = (g: THREE.Object3D, x: number, z: number, color: string, len = 5, w = 0.9, op = 0.55) => {
  STREAK ??= canvasTex(32, 128, (c) => { const gr = c.createLinearGradient(0, 0, 0, 128); gr.addColorStop(0, "rgba(255,255,255,0.95)"); gr.addColorStop(0.5, "rgba(255,255,255,0.3)"); gr.addColorStop(1, "rgba(255,255,255,0)"); c.fillStyle = gr; c.fillRect(0, 0, 32, 128); const gx = c.createLinearGradient(0, 0, 32, 0); gx.addColorStop(0, "rgba(0,0,0,1)"); gx.addColorStop(0.5, "rgba(0,0,0,0)"); gx.addColorStop(1, "rgba(0,0,0,1)"); c.globalCompositeOperation = "destination-out"; c.fillStyle = gx; c.fillRect(0, 0, 32, 128); });
  const m = new THREE.Mesh(new THREE.PlaneGeometry(w, len), new THREE.MeshBasicMaterial({ map: STREAK, color, transparent: true, opacity: op, blending: THREE.AdditiveBlending, depthWrite: false, fog: false, toneMapped: false }));
  m.rotation.x = -PI / 2; m.position.set(x, 0.03, z - len / 2); m.renderOrder = 3; m.userData.noFly = true; m.userData.pool = true; g.add(m); return m;
};
/** soft light cone (volumetric look) from a lamp to the ground */
export const cone = (g: THREE.Object3D, x: number, y: number, z: number, color: string, h: number, r: number, op = 0.13) => {
  const m = new THREE.Mesh(new THREE.ConeGeometry(r, h, 20, 1, true), new THREE.MeshBasicMaterial({ color, transparent: true, opacity: op, blending: THREE.AdditiveBlending, depthWrite: false, side: THREE.DoubleSide, fog: false, toneMapped: false }));
  m.position.set(x, y - h / 2, z); m.userData.noFly = true; m.userData.pool = true; g.add(m); return m;
};

/** Dec 11 (L20, unnamed_big_object on every LIVE ending: the lamp pole and tree balls of the street were bare primitives in view of a swung camera): street furniture is a NAMED group, so the gate knows what it is */
const named = (g: THREE.Object3D, name: string) => { const n = new THREE.Group(); n.name = name; g.add(n); return n; };
export const lamp = (g0: THREE.Object3D, x: number, z: number, night: boolean, col = "#ffcf6b", h = 4.4) => {
  const g = named(g0, "street_lamp");
  const pole = toonMat("#2a2a36");
  cyl(g, 0.07, 0.1, h, pole, x, h / 2, z, 0.015, 8);
  const arm = Math.sign(-x) * 0.9; bxm(g, 0.9, 0.08, 0.08, pole, x + arm / 2, h, z, 0.01);
  const lx = x + arm;
  bxm(g, 0.5, 0.12, 0.3, toonMat("#1c1c26"), lx, h - 0.04, z, 0.01);
  glowBox(g, 0.36, 0.05, 0.2, night ? col : "#fff6d0", lx, h - 0.12, z, night ? 3 : 1.2);
  if (night) { cone(g0, lx, h - 0.15, z, col, h, 1.35, 0.09); streak(g0, lx, z + 1.5, col, 5.5, 1.1, 0.4); }
};
export const hydrant = (g0: THREE.Object3D, x: number, z: number) => { const g = named(g0, "fire_hydrant"); cyl(g, 0.14, 0.17, 0.6, toonMat("#e5233b"), x, 0.32, z, 0.02); ball(g, 0.15, toonMat("#e5233b"), x, 0.66, z, 0.02); };
export const bin = (g0: THREE.Object3D, x: number, z: number, c = "#4a8a6a") => { const g = named(g0, "street_bin"); cyl(g, 0.28, 0.24, 0.85, toonMat(c), x, 0.46, z, 0.02); cyl(g, 0.3, 0.3, 0.06, toonMat("#2c4a3a"), x, 0.9, z); };
export const tree = (g0: THREE.Object3D, x: number, z: number, s: number, night: boolean, seed: number) => {
  const g = named(g0, "tree"); const r = seeded(seed); cyl(g, 0.1 * s, 0.14 * s, 1.5 * s, toonMat("#6a4a30"), x, 0.75 * s, z, 0.02, 7);
  const cols = night ? ["#2a6a5a", "#2a8a6a", "#3a5aa0"] : ["#3fae4a", "#58c552", "#2f9a42"];
  for (let i = 0; i < 4; i++) ball(g, (0.62 - i * 0.07) * s, toonMat(cols[i % 3]), x + (r() - 0.5) * 0.5 * s, (1.8 + i * 0.4) * s, z + (r() - 0.5) * 0.4 * s, 0.025, 10);
};
const lights = (night: boolean) => {
  const L: THREE.Light[] = [];
  if (night) {
    L.push(new THREE.HemisphereLight("#8a8aff", "#2a2060", 1.5));
    const d = new THREE.DirectionalLight("#b8b8ff", 1.5); d.position.set(-5, 12, 6); d.castShadow = true; d.shadow.mapSize.set(2048, 2048);
    const c = d.shadow.camera; c.left = -10; c.right = 10; c.top = 10; c.bottom = -10; c.near = 1; c.far = 60; d.shadow.bias = -0.0006; d.shadow.normalBias = 0.03; d.shadow.radius = 4; L.push(d);
    ([["#ffcf6b", [-4.2, 4, 2]], ["#ffcf6b", [4.2, 4, -3.5]], ["#ffcf6b", [-4.2, 4, -9]], ["#ff4da6", [-5.5, 3, -3]], ["#37e0ff", [5.5, 3, -6]], ["#ffb060", [-5.2, 1.8, -12]]] as [string, V3][]).forEach(([c2, p]) => { const l = new THREE.PointLight(c2, 15, 12, 2); l.position.set(...p); L.push(l); });
  } else {
    L.push(new THREE.HemisphereLight("#c4e4ff", "#9a8a6a", 1.0));
    const d = new THREE.DirectionalLight("#fff0d0", 2.2); d.position.set(7, 14, 9); d.castShadow = true; d.shadow.mapSize.set(2048, 2048);
    const c = d.shadow.camera; c.left = -12; c.right = 12; c.top = 12; c.bottom = -12; c.near = 1; c.far = 70; d.shadow.bias = -0.0006; d.shadow.normalBias = 0.03; d.shadow.radius = 4; L.push(d);
  }
  return L;
};

export function buildTown(night: boolean): { root: THREE.Group; lights: THREE.Light[]; fog: THREE.Fog; bg: string; spots: Record<string, V3> } {
  const g = new THREE.Group();
  skyDome(g, night, night ? 0.6 : 3.4);
  // ground, road with lane lines, sidewalks and kerbs
  flat(g, 400, 400, toonMat(night ? "#1a1636" : "#7aa860"), 0, -0.02, -60);
  flat(g, 7.2, 120, paintMat("#ffffff", { map: rep(roadTex(night), 2.4, 20) }), 0, 0, -40);
  const line = toonMat(night ? "#e8e0b8" : "#fff6d8"), yel = toonMat("#ffc21f");
  for (let z = 8; z > -70; z -= 3.2) flat(g, 0.16, 1.7, line, 0, 0.012, z);
  for (const sx of [-1, 1]) { flat(g, 0.14, 120, yel, sx * 3.3, 0.011, -40); flat(g, 0.1, 120, line, sx * 3.0, 0.012, -40); }
  for (let i = 0; i < 8; i++) for (const sx of [-1, 1]) flat(g, 0.5, 2.6, line, sx * 0.0 + (i - 3.5) * 0.85, 0.013, -4.2);   // zebra crossing
  for (const sx of [-1, 1]) {
    bxm(g, 2.4, 0.22, 120, paintMat("#ffffff", { map: rep(walkTex(night), 1, 40) }), sx * 4.9, 0.11, -40, 0, false);
    bxm(g, 0.24, 0.26, 120, toonMat(night ? "#7d7a9c" : "#b8b4a8"), sx * 3.6, 0.13, -40, 0, false);
  }
  // buildings: Kenney commercial kit, both sides, varied heights, stepped back to a skyline
  const rc = seeded(82);
  const lowSeq = ["shop", "storefront", "cornershop", "minimall", "tradehouse", "bigstore", "shop", "bankbuilding"];
  const hiSeq = ["officeblock", "midrise", "citybuilding", "glassoffice", "towerblock", "plaza", "corporatehq", "skyscraper"];
  const signCols = ["#ff4d6d", "#37e0ff", "#ffd23a", "#7cff6b", "#ff8a1a", "#c77dff"];
  const awnCols = night ? ["#a02850", "#1a7a9a", "#a07a10", "#2a8a50"] : ["#e5233b", "#2a9df4", "#ffc21f", "#2fb85a", "#ff7a1a"];
  let signI = 0; const wallL = 5.6;
  for (const sx of [-1, 1]) {
    let z = 6 + (sx > 0 ? 1.5 : 0);
    for (let i = 0; i < 12; i++) {
      const hi = i % 3 === 2, name = (hi ? hiSeq : lowSeq)[(i * 3 + (sx > 0 ? 2 : 0)) % 8];
      const H = hi ? 11 + rc() * 8 : 5.6 + rc() * 3.2;
      const p = place(g, name, 0, 0, sx > 0 ? -PI / 2 : PI / 2, { h: H });
      let wdt = 5;
      if (p) { wdt = p.d; p.m.position.set(sx * (wallL + p.w / 2), 0, z - wdt / 2); p.m.userData.noFly = true; darken(p.m, night); }
      else { const tex = winGridTex(night, 90 + i + (sx > 0 ? 20 : 0), night ? "#2d2a52" : "#d8c8a8"); const mm = new THREE.MeshBasicMaterial({ map: rep(tex, 2, Math.round(H / 3)) }); const b = new THREE.Mesh(new THREE.BoxGeometry(4, H, wdt), mm); b.position.set(sx * (wallL + 2), H / 2, z - wdt / 2); g.add(b); outline(b, 0.04); }
      // ground-floor shop: lit window band, door, awning, glowing blade sign
      const front = sx * (wallL - 0.04), zc = z - wdt / 2, col = signCols[signI++ % signCols.length];
      if (!hi || i % 2 === 0) {
        const wm = new THREE.MeshBasicMaterial({ map: shopWinTex(night ? ["#ffc866", "#ffd9a0", "#ff9a5a"][i % 3] : "#9ad8f2", 300 + i + (sx > 0 ? 40 : 0), night), color: night ? new THREE.Color(1.25, 1.2, 1.1) : new THREE.Color(1, 1, 1) });
        const win = new THREE.Mesh(new THREE.PlaneGeometry(wdt * 0.62, 1.7), wm); win.rotation.y = sx > 0 ? -PI / 2 : PI / 2; win.position.set(front, 1.15, zc); win.userData.noFly = true; g.add(win);
        bxm(g, 0.14, 0.12, wdt * 0.66, toonMat("#25202e"), front + sx * 0.04, 0.26, zc, 0.01); bxm(g, 0.14, 0.1, wdt * 0.66, toonMat("#25202e"), front + sx * 0.04, 2.02, zc, 0.01);
        const awn = bxm(g, 0.9, 0.12, wdt * 0.72, toonMat(awnCols[i % awnCols.length]), front + sx * 0.46, 2.35, zc, 0.012); awn.rotation.z = -sx * 0.18;
        bxm(g, 0.05, 0.1, wdt * 0.72, toonMat("#fff"), front + sx * 0.88, 2.2, zc);
        glowBox(g, 0.14, 0.5, wdt * 0.55, col, front + sx * 0.12, 2.85, zc, night ? 2.6 : 1.0);   // shop name band
        if (night) { glowBox(g, 0.1, 1.1, 0.34, col, front + sx * 0.7, 3.5, z - 0.5 - (i % 2) * 0.4, 2.8); bxm(g, 0.7, 0.05, 0.05, toonMat("#222"), front + sx * 0.4, 4.08, z - 0.5 - (i % 2) * 0.4); streak(g, sx * 3.6, z - 0.5, col, 4.5, 1.4, 0.45); }
        else bxm(g, 0.1, 1.0, 0.34, toonMat(col), front + sx * 0.7, 3.5, z - 0.5 - (i % 2) * 0.4, 0.015);
      }
      z -= wdt + 0.15;
    }
  }
  // distant skyline: tall kit skyscrapers behind the end of the street, so the vanishing point is a city
  const sk = ["skyscraperd", "skyscraperb", "skyscraperc", "skyscrapere", "skyscrapera", "skyscraperd"];
  for (let i = 0; i < 9; i++) {
    const x = -34 + i * 8.5 + (rc() - 0.5) * 3, h = 26 + rc() * 22;
    const p = place(g, sk[i % sk.length] === "skyscrapera" ? "skyscraper" : sk[i % sk.length], x, -62 - rc() * 14, 0, { h });
    if (p) darken(p.m, night);
    if (!p) bxm(g, 6, h, 6, new THREE.MeshBasicMaterial({ map: rep(winGridTex(night, 200 + i, "#2d2a52"), 2, h / 3) }), x, h / 2, -62);
  }
  // parked + passing cars (Kenney car kit)
  const cars: [string, number, number, number][] = [["sedan", -2.35, -2.2, PI], ["taxi", 2.35, -8.5, 0], ["van", -2.35, -11.5, PI], ["suv", 2.35, -15, 0], ["hatchback", -2.35, -20, PI], ["delivery_truck", 2.35, -24.5, 0], ["sports_sedan", -1.6, -30, PI], ["police_car", 1.6, -36, 0], ["sedan", 2.35, 8, 0], ["taxi", -1.7, 7, PI]];
  cars.forEach(([n, x, z, ry], i) => {
    const big = n === "delivery_truck";
    const p = place(g, n, x, z, ry, { l: big ? 5.6 : 4.2 });
    if (p) {
      p.m.userData.noFly = true;
      const hl = ry === 0 ? -1 : 1;   // heading: ry 0 drives toward -z? headlights toward the heading
      void hl;
      if (night) { streak(g, x, z + (ry === 0 ? 2.2 : -2.2) * -1, ry === 0 ? "#ff2a2a" : "#fff0c0", 3.2, 1.2, 0.35); }
    } else { bxm(g, 1.8, 0.7, 4, toonMat(["#e5233b", "#ffd23a", "#2a9df4", "#7cff6b"][i % 4]), x, 0.55, z, 0.03); }
  });
  // street furniture
  for (let i = 0; i < 6; i++) for (const sx of [-1, 1]) lamp(g, sx * 3.75, 2.4 - i * 6.2 + (sx > 0 ? 2 : 0), night, night ? "#ffcf6b" : "#fff6d0");
  hydrant(g, -3.6, 2.8); hydrant(g, 3.7, -9.6); bin(g, -4.2, -1.2); bin(g, 4.4, -2.8, "#4a6a9a"); bin(g, -4.3, -13);
  for (const [x, z] of [[3.7, 3.4], [-3.7, -6.2], [3.7, -17.2], [-3.7, -27.2]] as [number, number][]) tree(g, x, z, 1.15, night, Math.round(z * 7 + 40));
  for (const z of [-14, -16.4, -18]) { const t = place(g, "traffic_cone", 1.0, z, 0, { h: 0.7 }); if (!t) cyl(g, 0.02, 0.2, 0.55, toonMat("#ff7a1a"), 1.0, 0.3, z, 0.015); }
  // traffic light, bus stop, power lines across the street (the overhead wires of the references)
  cyl(g, 0.06, 0.06, 4.6, toonMat("#222"), 3.6, 2.3, -7, 0.01, 8); bxm(g, 0.4, 1.2, 0.3, toonMat("#111"), 3.6, 4.7, -7, 0.01);
  for (const [i, c] of ["#ff2a2a", "#ffd23a", "#2aff6a"].entries()) glowBox(g, 0.26, 0.26, 0.06, c, 3.6, 5.05 - i * 0.36, -6.84, i === 0 ? 3 : 0.9);
  const wire = toonMat("#14121c");
  for (const z of [-3, -17, -32]) {
    for (const sx of [-1, 1]) { cyl(g, 0.1, 0.13, 8.5, toonMat("#4a3a2a"), sx * 5.0, 4.2, z, 0.02, 8); bxm(g, 0.1, 0.1, 1.5, toonMat("#4a3a2a"), sx * 5.0, 7.7, z); }
    for (const dy of [7.7, 7.35]) { const cab = bxm(g, 10.0, 0.04, 0.04, wire, 0, dy - 0.25, z + (dy < 7.5 ? 0.5 : -0.5), 0, false); cab.userData.noFly = true; }
  }
  // distant extras on the pavements (small, faceless, colour-coded)
  const shirts = ["#e5233b", "#2a9df4", "#ffc21f", "#7cff6b", "#c77dff", "#ff8a1a"], skins = ["#8d5a3a", "#d9a074", "#5e3a26", "#f0c8a0", "#a86f4a"];
  [[-4.7, -4.5, 1.6], [-4.4, -9.5, -1.6], [4.9, -6, 1.6], [4.6, -13, -1.6], [-4.9, -16.5, 1.6], [5.0, -21, -1.6], [-4.6, -25, -1.6], [4.7, -28, 1.6], [-4.5, 3.8, 1.6]].forEach(([x, z, ry], i) =>
    person(g, x, z + 0.12, ry, shirts[i % 6], skins[(i * 2) % 5], 0.9 + (i % 3) * 0.05));
  const spots: Record<string, V3> = { road: [0, 0, 0], curbL: [-4.6, 0.2, 0], curbR: [4.6, 0.2, 0], crosswalk: [0, 0, -4.2], shop: [-6, 3.2, -4] };
  return { root: g, lights: lights(night), fog: night ? new THREE.Fog("#2c2266", 22, 80) : new THREE.Fog("#cfe4f6", 40, 130), bg: night ? "#1a1240" : "#bcd8f0", spots };
}

let WINMAP: THREE.Texture | null = null;
/** emissive map from the kit palette: only the light-blue "window" swatches glow (the rest is black), so lit windows read on a dark facade */
const winMap = (src: THREE.Texture) => {
  if (WINMAP) return WINMAP;
  try {
    const im = src.image as CanvasImageSource & { width: number; height: number };
    const c = document.createElement("canvas"); c.width = im.width; c.height = im.height;
    const x = c.getContext("2d")!; x.fillStyle = "#000"; x.fillRect(0, 0, c.width, c.height);
    x.drawImage(im, Math.round(c.width * 0.625), Math.round(c.height * 0.25), Math.round(c.width * 0.125), Math.round(c.height * 0.25), Math.round(c.width * 0.625), Math.round(c.height * 0.25), Math.round(c.width * 0.125), Math.round(c.height * 0.25));
    const t = new THREE.CanvasTexture(c); t.flipY = src.flipY; t.colorSpace = src.colorSpace; t.magFilter = THREE.NearestFilter; t.minFilter = THREE.NearestFilter; t.generateMipmaps = false; WINMAP = t;
  } catch { WINMAP = src; }
  return WINMAP;
};
let TINT_I = 0;
const DAY_TINT = ["#ffe9c8", "#ffb89a", "#9fd4ff", "#ffd860", "#b4e890", "#e0a8ff", "#ff9a9a"];
const NIGHT_TINT = ["#9a92ff", "#7aa0ff", "#c07cf0", "#6fd0f0", "#a888ff"];
const NIGHT_WIN = ["#ffc866", "#ffd9a0", "#ffb050", "#9fe8ff", "#ffc866"];
/** per-building colour: day gets saturated pastel tints, night gets deep navy/violet with glowing windows. Clones the shared materials. */
export function darken(m: THREE.Object3D, night = true) {
  const i = TINT_I++;
  m.traverse((o) => {
    const me = o as THREE.Mesh; if (!me.isMesh) return;
    const ms = Array.isArray(me.material) ? me.material : [me.material];
    const out = ms.map((x) => {
      if ((x as THREE.MeshBasicMaterial).isMeshBasicMaterial) return x;
      const t = x.clone() as THREE.MeshToonMaterial;
      if (night) { t.color.set(NIGHT_TINT[i % 5]); if (t.map) { t.emissive.set(NIGHT_WIN[(i * 3) % 5]); t.emissiveMap = winMap(t.map); t.emissiveIntensity = 2.6; } }
      else t.color.set(DAY_TINT[i % DAY_TINT.length]);
      return t;
    });
    me.material = Array.isArray(me.material) ? out : out[0];
  });
}
