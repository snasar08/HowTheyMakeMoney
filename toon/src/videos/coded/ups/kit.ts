// Coded reel kit (UPS pilot): small builders the 9 hand-made worlds share. Everything here is plain three.js primitives + canvas text;
// brand marks are a colour badge with a generic symbol and the name as plain text (never a look-alike logo).
import * as THREE from "three";
import { toonMat, glowMat, canvasTex, outline } from "../../afterhour/common";

export type V3 = [number, number, number];
export const BROWN = "#4a2a17", BROWN_D = "#351c15", GOLD = "#ffb500", CREAM = "#f4ead8";

export const mesh = (g: THREE.BufferGeometry, m: THREE.Material, x = 0, y = 0, z = 0, ink = 0) => {
  const o = new THREE.Mesh(g, m); o.position.set(x, y, z); o.castShadow = true; o.receiveShadow = true;
  if (ink) outline(o, ink);
  return o;
};
export const blk = (w: number, h: number, d: number, c: string | THREE.Material, x = 0, y = 0, z = 0, ink = 0) =>
  mesh(new THREE.BoxGeometry(w, h, d), typeof c === "string" ? toonMat(c) : c, x, y, z, ink);
export const cyl = (r0: number, r1: number, h: number, c: string | THREE.Material, x = 0, y = 0, z = 0, seg = 18) =>
  mesh(new THREE.CylinderGeometry(r0, r1, h, seg), typeof c === "string" ? toonMat(c) : c, x, y, z);
export const sph = (r: number, c: string | THREE.Material, x = 0, y = 0, z = 0) => mesh(new THREE.SphereGeometry(r, 18, 14), typeof c === "string" ? toonMat(c) : c, x, y, z);

/** ground plane */
export const ground = (w: number, d: number, c: string, x = 0, z = 0) => { const g = blk(w, 0.1, d, c, x, -0.05, z); g.castShadow = false; return g; };

/** a cardboard parcel: kraft box with a tape stripe and a white label */
const LABEL_TEX = () => canvasTex(128, 96, (g) => { g.fillStyle = "#fff"; g.fillRect(0, 0, 128, 96); g.fillStyle = "#222"; for (let i = 0; i < 5; i++) g.fillRect(10, 12 + i * 15, 60 + ((i * 37) % 40), 6); g.fillRect(84, 52, 32, 32); });
let LT: THREE.Texture | null = null;
export const parcel = (w = 0.5, h = 0.36, d = 0.4, tint = "#c8955a") => {
  const g = new THREE.Group();
  g.add(blk(w, h, d, tint, 0, h / 2, 0, 0.012));
  g.add(blk(w + 0.004, 0.05, d * 0.18, "#b07a40", 0, h, 0));          // tape over the lid
  LT ??= LABEL_TEX();
  const lab = new THREE.Mesh(new THREE.PlaneGeometry(w * 0.42, h * 0.42), toonMat("#ffffff", { map: LT }));
  lab.position.set(w * 0.18, h * 0.55, d / 2 + 0.003); g.add(lab);
  return g;
};

/** text drawn on a plane (signs, tags, boards) */
export const textPlane = (text: string, w: number, h: number, opt: { bg?: string; fg?: string; font?: string; border?: string; sub?: string; radius?: number; glow?: boolean } = {}) => {
  const W = 1024, H = Math.max(64, Math.round((1024 * h) / w));
  const tex = canvasTex(W, H, (g) => {
    const r = (opt.radius ?? 0.18) * H;
    g.fillStyle = opt.bg ?? "#ffffff"; g.beginPath(); g.roundRect(4, 4, W - 8, H - 8, r); g.fill();
    if (opt.border) { g.lineWidth = Math.max(8, H * 0.06); g.strokeStyle = opt.border; g.stroke(); }
    g.fillStyle = opt.fg ?? "#111"; g.textAlign = "center"; g.textBaseline = "middle";
    const lines = text.split("\n"); const subH = opt.sub ? 0.26 : 0;
    let fs = (H * (1 - subH) * 0.7) / lines.length;
    g.font = `900 ${fs}px ${opt.font ?? '"Arial Black", Arial, sans-serif'}`;
    const widest = Math.max(...lines.map((l) => g.measureText(l).width));
    if (widest > W * 0.88) { fs *= (W * 0.88) / widest; g.font = `900 ${fs}px ${opt.font ?? '"Arial Black", Arial, sans-serif'}`; }
    lines.forEach((l, i) => g.fillText(l, W / 2, (H * (1 - subH)) * ((i + 0.5) / lines.length) + 4));
    if (opt.sub) { g.font = `700 ${H * 0.17}px Arial, sans-serif`; g.fillText(opt.sub, W / 2, H * (1 - subH / 2) - 6); }
  });
  const m = new THREE.Mesh(new THREE.PlaneGeometry(w, h), opt.glow ? new THREE.MeshBasicMaterial({ map: tex, transparent: true }) : toonMat("#ffffff", { map: tex, transparent: true }));
  m.userData.label = true; m.name = "sign"; m.userData.w0 = w;
  return m;
};

/** brand badge: rounded colour plate + a generic parcel symbol + the name in plain letters (no logo shapes) */
export const badge = (name: string, bg: string, fg: string, size = 1) => {
  const tex = canvasTex(512, 512, (g) => {
    g.fillStyle = bg; g.beginPath(); g.roundRect(8, 8, 496, 496, 90); g.fill();
    g.lineWidth = 18; g.strokeStyle = fg; g.stroke();
    // generic parcel symbol: a square box with a cross strap
    g.strokeStyle = fg; g.lineWidth = 16; g.strokeRect(186, 84, 140, 120); g.beginPath(); g.moveTo(256, 84); g.lineTo(256, 204); g.moveTo(186, 130); g.lineTo(326, 130); g.stroke();
    g.fillStyle = fg; g.textAlign = "center"; g.textBaseline = "middle"; g.font = `900 ${name.length > 4 ? 120 : 190}px "Arial Black", Arial, sans-serif`;
    g.fillText(name, 256, 350);
  });
  const grp = new THREE.Group();
  const plate = new THREE.Mesh(new THREE.BoxGeometry(size, size, 0.08), [toonMat(bg), toonMat(bg), toonMat(bg), toonMat(bg), toonMat("#ffffff", { map: tex }), toonMat(bg)]);
  plate.castShadow = true; plate.name = "sign"; plate.userData.label = true; grp.add(plate); grp.userData.w0 = size;
  return grp;
};

/** a straight conveyor: frame + moving belt texture + rollers; returns the group and a tick that scrolls the belt */
export const conveyor = (len: number, w = 0.9, h = 0.85, belt = "#2b2b30", frame = GOLD) => {
  const g = new THREE.Group();
  const tex = canvasTex(64, 512, (c) => { c.fillStyle = belt; c.fillRect(0, 0, 64, 512); c.fillStyle = "rgba(255,255,255,0.10)"; for (let i = 0; i < 16; i++) c.fillRect(0, i * 32, 64, 5); });
  tex.wrapT = THREE.RepeatWrapping; tex.repeat.set(1, len / 2);
  const top = new THREE.Mesh(new THREE.BoxGeometry(w, 0.08, len), [toonMat(belt), toonMat(belt), toonMat("#ffffff", { map: tex }), toonMat(belt), toonMat(belt), toonMat(belt)]);
  top.position.y = h; top.receiveShadow = true; g.add(top);
  g.add(blk(0.08, 0.16, len, frame, -w / 2 - 0.04, h + 0.02, 0), blk(0.08, 0.16, len, frame, w / 2 + 0.04, h + 0.02, 0));
  for (let z = -len / 2 + 0.4; z < len / 2; z += 1.6) { g.add(blk(0.07, h, 0.07, "#6d6f78", -w / 2, h / 2, z), blk(0.07, h, 0.07, "#6d6f78", w / 2, h / 2, z)); }
  return { g, tick: (t: number) => { tex.offset.y = -t * 0.9; } };
};

/** a simple tree (pine or round) */
export const tree = (kind: "pine" | "round", s = 1, snow = false) => {
  const g = new THREE.Group();
  g.add(cyl(0.12 * s, 0.16 * s, 0.9 * s, "#6b4423", 0, 0.45 * s, 0, 8));
  if (kind === "pine") for (let i = 0; i < 3; i++) { const c = mesh(new THREE.ConeGeometry((1.0 - i * 0.25) * s, 1.1 * s, 10), toonMat(snow && i === 2 ? "#eef4f8" : "#2f7a46"), 0, (1.1 + i * 0.6) * s, 0); g.add(c); if (snow) g.add(mesh(new THREE.ConeGeometry((0.72 - i * 0.2) * s, 0.4 * s, 10), toonMat("#f4f8fb"), 0, (1.5 + i * 0.6) * s, 0)); }
  else g.add(sph(0.85 * s, "#3f9a4f", 0, 1.5 * s, 0));
  return g;
};

/** a house front block with a pitched roof */
export const house = (w: number, h: number, d: number, wall: string, roof: string, snow = false) => {
  const g = new THREE.Group();
  g.add(blk(w, h, d, wall, 0, h / 2, 0));
  const r = mesh(new THREE.CylinderGeometry(0.01, (w / 2) * 1.18, d * 1.1, 4, 1), toonMat(snow ? "#f2f6fa" : roof), 0, h + w * 0.28, 0);
  r.rotation.set(Math.PI / 2, Math.PI / 4, 0); r.scale.set(1, 1, 0.62); r.rotation.order = "YXZ";
  const roofM = blk(w * 1.12, 0.16, d * 1.12, snow ? "#f2f6fa" : roof, 0, h + 0.08, 0); g.add(roofM);
  const tri = new THREE.Shape(); tri.moveTo(-w * 0.56, 0); tri.lineTo(w * 0.56, 0); tri.lineTo(0, w * 0.42); tri.lineTo(-w * 0.56, 0);
  const pr = mesh(new THREE.ExtrudeGeometry(tri, { depth: d * 1.1, bevelEnabled: false }), toonMat(snow ? "#f2f6fa" : roof), 0, h + 0.16, -d * 0.55); g.add(pr);
  return g;
};

/** window with a lit pane */
export const windowPane = (w: number, h: number, lit = "#ffe9a8", frame = "#ffffff") => {
  const g = new THREE.Group(); g.add(blk(w + 0.12, h + 0.12, 0.06, frame, 0, 0, 0)); g.add(blk(w, h, 0.07, toonMat(lit, { emissive: lit, emissiveIntensity: 0.35 }), 0, 0, 0.01));
  g.add(blk(0.05, h, 0.08, frame, 0, 0, 0.02), blk(w, 0.05, 0.08, frame, 0, 0, 0.02)); return g;
};

/** a bicycle facing +x (wheels spin with t) */
export const bicycle = (frame = "#1f2a44") => {
  const g = new THREE.Group(), wheels: THREE.Object3D[] = [];
  for (const x of [-0.55, 0.55]) {
    const w = new THREE.Group(); w.position.set(x, 0.36, 0);
    const tire = mesh(new THREE.TorusGeometry(0.34, 0.035, 8, 28), toonMat("#1a1a1a")); w.add(tire);
    for (let k = 0; k < 4; k++) { const sp = blk(0.66, 0.015, 0.015, "#bdbdbd"); sp.rotation.z = (k * Math.PI) / 4; w.add(sp); }
    g.add(w); wheels.push(w);
  }
  const bar = (x0: number, y0: number, x1: number, y1: number) => { const L = Math.hypot(x1 - x0, y1 - y0), b = blk(L, 0.05, 0.05, frame, (x0 + x1) / 2, (y0 + y1) / 2, 0); b.rotation.z = Math.atan2(y1 - y0, x1 - x0); g.add(b); };
  bar(-0.55, 0.36, -0.05, 0.36); bar(-0.05, 0.36, 0.42, 0.86); bar(-0.55, 0.36, -0.15, 0.86); bar(-0.15, 0.86, 0.42, 0.86); bar(0.42, 0.86, 0.55, 0.36); bar(-0.05, 0.36, -0.15, 0.86);
  const seat = blk(0.26, 0.06, 0.14, "#3a2416", -0.17, 0.92, 0); seat.name = "seat"; g.add(seat);
  g.add(blk(0.06, 0.06, 0.5, "#2a2a2a", 0.45, 1.0, 0));
  const basket = blk(0.32, 0.2, 0.34, "#a8773f", 0.66, 0.86, 0); g.add(basket);
  return { g, basket, tick: (t: number) => wheels.forEach((w) => { w.rotation.z = -t * 9; }) };
};

/** a cargo plane facing +x (brown body, gold belly stripe, plain lettering on the side) */
export const cargoPlane = (name = "UPS") => {
  const g = new THREE.Group();
  const body = mesh(new THREE.CylinderGeometry(1.1, 1.1, 14, 24), toonMat(BROWN), 0, 2.2, 0); body.rotation.z = Math.PI / 2; g.add(body);
  const nose = mesh(new THREE.SphereGeometry(1.1, 24, 16), toonMat(BROWN), 7, 2.2, 0); nose.scale.set(1.6, 1, 1); g.add(nose);
  const tailc = mesh(new THREE.ConeGeometry(1.1, 4, 24), toonMat(BROWN), -9, 2.6, 0); tailc.rotation.z = Math.PI / 2; g.add(tailc);
  g.add(blk(14, 0.35, 0.02, GOLD, 0, 1.55, 1.1), blk(14, 0.35, 0.02, GOLD, 0, 1.55, -1.1));
  const wing = blk(3.2, 0.18, 17, "#d9d4cc", 0.5, 1.7, 0); g.add(wing);
  for (const z of [-4.2, 4.2]) { const e = cyl(0.55, 0.55, 2.0, "#c9c4bc", 1.6, 1.15, z); e.rotation.z = Math.PI / 2; g.add(e); }
  const fin = blk(2.6, 3.2, 0.18, BROWN, -9.6, 4.6, 0); fin.rotation.z = -0.35; g.add(fin);
  g.add(blk(1.6, 0.14, 5.5, "#d9d4cc", -9.8, 2.9, 0));
  const cock = blk(0.7, 0.35, 1.6, "#2b3b52", 7.9, 2.75, 0); g.add(cock);
  for (const s of [1, -1]) { const t = textPlane(name, 3.2, 1.2, { bg: "rgba(0,0,0,0)", fg: GOLD, radius: 0 }); t.position.set(2.5, 2.6, s * 1.12); if (s < 0) t.rotation.y = Math.PI; g.add(t); }
  for (const x of [5.4, -0.6]) { g.add(cyl(0.06, 0.06, 1.0, "#555", x, 0.75, 0)); const wh = cyl(0.32, 0.32, 0.5, "#1a1a1a", x, 0.32, 0); wh.rotation.x = Math.PI / 2; g.add(wh); }
  return g;
};

/** a delivery van facing +x (brown, gold lettering) */
export const van = (name = "UPS") => {
  const g = new THREE.Group();
  g.add(blk(4.2, 2.3, 2.1, BROWN, 0, 1.55, 0, 0.02));
  g.add(blk(1.3, 1.3, 2.0, BROWN, 2.6, 1.05, 0, 0.02));
  g.add(blk(0.05, 0.8, 1.7, toonMat("#9fc4e0", { emissive: "#9fc4e0", emissiveIntensity: 0.2 }), 3.26, 1.35, 0));
  for (const [x, z] of [[-1.3, 1.05], [-1.3, -1.05], [2.4, 1.05], [2.4, -1.05]] as [number, number][]) { const w = cyl(0.45, 0.45, 0.32, "#1b1b1b", x, 0.45, z); w.rotation.x = Math.PI / 2; g.add(w); }
  for (const s of [1, -1]) { const t = textPlane(name, 2.0, 0.8, { bg: "rgba(0,0,0,0)", fg: GOLD, radius: 0 }); t.position.set(-0.2, 1.9, s * 1.06); if (s < 0) t.rotation.y = Math.PI; g.add(t); }
  g.add(blk(0.1, 0.25, 2.2, "#222", 3.3, 0.55, 0));
  return g;
};

/** a mound of money: a green mound with cash bricks and gold coins on its surface; `items` can be revealed one by one */
export const cashPile = (n = 80, seed = 3, R0 = 2.6, H = 1.9) => {
  const g = new THREE.Group(), items: THREE.Object3D[] = [];
  const mound = mesh(new THREE.ConeGeometry(R0, H, 28, 1), toonMat("#4f9a4c"), 0, H / 2, 0); mound.scale.set(1, 1, 0.8); g.add(mound);
  let s = seed; const r = () => { s = (s * 16807) % 2147483647; return s / 2147483647; };
  for (let i = 0; i < n; i++) {
    const ang = r() * Math.PI * 2, rad = R0 * Math.sqrt(r()) * 0.98, y = H * (1 - rad / R0);
    const o = i % 4 === 3 ? cyl(0.22, 0.22, 0.06, toonMat(GOLD, { emissive: GOLD, emissiveIntensity: 0.25 }), 0, 0, 0, 16) : blk(0.62, 0.16, 0.3, "#6cc067", 0, 0, 0, 0.01);
    o.position.set(Math.cos(ang) * rad, y + 0.06, Math.sin(ang) * rad * 0.8); o.rotation.set((r() - 0.5) * 0.5, r() * 3, (r() - 0.5) * 0.5);
    g.add(o); items.push(o);
  }
  return { g, items, mound };
};

/** sky dome colour gradient */
export const skyDome = (top: string, bottom: string, r = 160) => {
  const tex = canvasTex(4, 256, (g) => { const gr = g.createLinearGradient(0, 0, 0, 256); gr.addColorStop(0, top); gr.addColorStop(0.62, bottom); gr.addColorStop(1, bottom); g.fillStyle = gr; g.fillRect(0, 0, 4, 256); });
  const m = new THREE.Mesh(new THREE.SphereGeometry(r, 24, 16), new THREE.MeshBasicMaterial({ map: tex, side: THREE.BackSide, fog: false, depthWrite: false }));
  m.userData.noOcc = true; m.userData.bill = true; m.renderOrder = -10;
  return m;
};

export const glow = glowMat;
