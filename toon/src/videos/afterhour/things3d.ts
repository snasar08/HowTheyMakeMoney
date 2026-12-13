// Afterhour look: cel-shaded cartoon props ("things"). See SPEC.md. Deterministic, built from primitives, metres, base at y = 0.
import * as THREE from "three";
import { toonMat, metalMat, glowMat, canvasTex, seeded } from "./common";
import { hasModel, makeModelGroup, MODEL_SIZE } from "./models";
import { drawCard } from "./cards";

export type ThingName = "shoe" | "springshoe" | "chip" | "gpu" | "cash" | "cashstack" | "coins" | "goldbar" | "trophy" | "medal" | "crown" | "ring" | "car" | "sportscar" | "bus" | "truck" | "rocket" | "phone" | "laptop" | "tv" | "monitor" | "clock" | "books" | "letter" | "newspaper" | "briefcase" | "shovel" | "pickaxe" | "box" | "crate" | "basketball" | "football" | "soccerball" | "hoop" | "mic" | "headset" | "controller" | "burger" | "pizza" | "coffee" | "plant" | "robot" | "drone" | "satellite" | "globe" | "house" | "factory" | "stadium" | "plane" | "yacht" | "chart" | "arrowup" | "arrowdown" | "lightbulb" | "lock" | "key" | "heart" | "bomb" | "fire" | "camera" | "chatbot" | "glasses" | "dumbbell" | "hanger" | "dome" | "console" | "golfball" | "golfclub" | "horse" | "baseball" | "guitar" | "rollercoaster" | "noodlecup" | "legobrick" | "eiffeltower" | "giantshovel" | "icepop" | "tradingcard" | "sandwichcookie" | "slingshot" | "angrybird" | "greenpig" | "puck" | "hockeystick" | "slinky" | "watergun" | "puzzlecube" | "tumbler" | "fountain" | "bubblewrap" | "wallpaper_roll" | "shower_curtain" | "mailbox" | "cart" | "frisbee" | "rocketshoes" | "backpack";
export type Thing = { root: THREE.Group; size: number; tick?(t: number): void };

type M = string | THREE.Material;
type V3 = [number, number, number];
const PI = Math.PI;
const INKC = "#1b1b24";
let OW = 0.01; // outline width for the thing being built

const mt = (m: M) => (typeof m === "string" ? toonMat(m) : m);
const DBL = new Map<THREE.Material, THREE.Material>();
const dbl = (m: M) => { const b = mt(m); let d = DBL.get(b); if (!d) { d = b.clone(); d.side = THREE.DoubleSide; DBL.set(b, d); } return d; };
const INK = new THREE.MeshBasicMaterial({ color: "#151018", side: THREE.BackSide });

/** add geometry centred on itself (so the outline hull is symmetric) at the given pose */
const put = (g: THREE.Object3D, geo: THREE.BufferGeometry, m: M, x = 0, y = 0, z = 0, rot: V3 = [0, 0, 0], sc: V3 = [1, 1, 1], ol = true) => {
  geo.computeBoundingBox();
  const c = geo.boundingBox!.getCenter(new THREE.Vector3());
  geo.translate(-c.x, -c.y, -c.z);
  const e = new THREE.Euler(rot[0], rot[1], rot[2]);
  const off = c.multiply(new THREE.Vector3(sc[0], sc[1], sc[2])).applyEuler(e);
  const me = new THREE.Mesh(geo, mt(m));
  me.position.set(x + off.x, y + off.y, z + off.z); me.rotation.copy(e); me.scale.set(sc[0], sc[1], sc[2]);
  me.castShadow = true; me.receiveShadow = true;
  if (ol) {
    geo.computeBoundingSphere();
    const r = geo.boundingSphere!.radius || 1;
    const o = new THREE.Mesh(geo, INK); o.scale.setScalar(1 + OW / r); me.add(o);
  }
  g.add(me);
  return me;
};
const bx = (g: THREE.Object3D, w: number, h: number, d: number, m: M, x = 0, y = 0, z = 0, rot?: V3) => put(g, new THREE.BoxGeometry(w, h, d), m, x, y, z, rot);
const cy = (g: THREE.Object3D, rt: number, rb: number, h: number, m: M, x = 0, y = 0, z = 0, rot?: V3, seg = 20) => put(g, new THREE.CylinderGeometry(rt, rb, h, seg), m, x, y, z, rot);
const sp = (g: THREE.Object3D, r: number, m: M, x = 0, y = 0, z = 0, sc?: V3, seg = 20) => put(g, new THREE.SphereGeometry(r, seg, Math.max(8, seg - 4)), m, x, y, z, [0, 0, 0], sc);
const to = (g: THREE.Object3D, R: number, r: number, m: M, x = 0, y = 0, z = 0, rot?: V3, arc = PI * 2) => put(g, new THREE.TorusGeometry(R, r, 10, 28, arc), m, x, y, z, rot);
const cone = (g: THREE.Object3D, r: number, h: number, m: M, x = 0, y = 0, z = 0, rot?: V3, seg = 16) => put(g, new THREE.ConeGeometry(r, h, seg), m, x, y, z, rot);
const lathe = (g: THREE.Object3D, pts: [number, number][], m: M, x = 0, y = 0, z = 0, rot?: V3, seg = 24) => put(g, new THREE.LatheGeometry(pts.map((p) => new THREE.Vector2(p[0], p[1])), seg), dbl(m), x, y, z, rot);
const ext = (g: THREE.Object3D, pts: [number, number][], depth: number, m: M, x = 0, y = 0, z = 0, rot?: V3, bevel = 0, sc?: V3) => {
  const s = new THREE.Shape(pts.map((p) => new THREE.Vector2(p[0], p[1])));
  return put(g, new THREE.ExtrudeGeometry(s, { depth, bevelEnabled: bevel > 0, bevelThickness: bevel, bevelSize: bevel, bevelSegments: 2, curveSegments: 10 }), m, x, y, z, rot, sc);
};
const rrect = (w: number, h: number, r: number) => {
  const s = new THREE.Shape(); const x = -w / 2, y = -h / 2;
  s.moveTo(x + r, y); s.lineTo(x + w - r, y); s.quadraticCurveTo(x + w, y, x + w, y + r); s.lineTo(x + w, y + h - r); s.quadraticCurveTo(x + w, y + h, x + w - r, y + h);
  s.lineTo(x + r, y + h); s.quadraticCurveTo(x, y + h, x, y + h - r); s.lineTo(x, y + r); s.quadraticCurveTo(x, y, x + r, y); return s;
};
/** rounded box: width x, height y, depth z */
const rbx = (g: THREE.Object3D, w: number, h: number, d: number, r: number, m: M, x = 0, y = 0, z = 0, rot?: V3) =>
  put(g, new THREE.ExtrudeGeometry(rrect(w, h, r), { depth: d, bevelEnabled: false, curveSegments: 6 }).translate(0, 0, -d / 2), m, x, y, z, rot);

const screenMat = (tex: THREE.Texture, k = 1.25) => new THREE.MeshBasicMaterial({ map: tex, color: new THREE.Color(k, k, k), toneMapped: true });
const wrapText = (g: CanvasRenderingContext2D, text: string, maxW: number) => {
  const words = text.split(/\s+/); const lines: string[] = []; let cur = "";
  for (const w of words) { const t = cur ? cur + " " + w : w; if (g.measureText(t).width > maxW && cur) { lines.push(cur); cur = w; } else cur = t; }
  if (cur) lines.push(cur); return lines;
};
/** canvas with big wrapped text, fitted to the box */
const textTex = (text: string, w: number, h: number, bg: string, fg: string, bold = true, bgDraw?: (g: CanvasRenderingContext2D) => void) =>
  canvasTex(w, h, (g) => {
    g.fillStyle = bg; g.fillRect(0, 0, w, h); bgDraw?.(g);
    if (!text) return;
    let fs = h * 0.5; let lines: string[] = [];
    for (; fs > 10; fs -= 4) { g.font = `${bold ? "900" : "600"} ${fs}px Arial Black, Arial, sans-serif`; lines = wrapText(g, text, w * 0.86); if (lines.length * fs * 1.1 <= h * 0.86 && lines.every((l) => g.measureText(l).width <= w * 0.9)) break; }   // a single long word ("BREAKING") must fit too
    g.fillStyle = fg; g.textAlign = "center"; g.textBaseline = "middle";
    lines.forEach((l, i) => g.fillText(l, w / 2, h / 2 + (i - (lines.length - 1) / 2) * fs * 1.1));
  });
const plane = (g: THREE.Object3D, w: number, h: number, m: THREE.Material, x: number, y: number, z: number, rot: V3 = [0, 0, 0]) => {
  const me = new THREE.Mesh(new THREE.PlaneGeometry(w, h), m); me.position.set(x, y, z); me.rotation.set(rot[0], rot[1], rot[2]); g.add(me); return me;
};
const disc = (g: THREE.Object3D, r: number, m: THREE.Material, x: number, y: number, z: number) => { const me = new THREE.Mesh(new THREE.CircleGeometry(r, 32), m); me.position.set(x, y, z); g.add(me); return me; };
const flat = (tex: THREE.Texture, hex = "#ffffff") => new THREE.MeshBasicMaterial({ map: tex, color: hex });

type Built = { g: THREE.Group; tick?: (t: number) => void };
type Builder = (c: string | undefined, text: string | undefined) => Built;
const GOLD = () => metalMat("#ffc928", 0.3);
const wheel = (g: THREE.Object3D, r: number, w: number, x: number, y: number, z: number, hub = "#c8c8d0") => {
  cy(g, r, r, w, "#26262e", x, y, z, [0, 0, PI / 2], 20);
  cy(g, r * 0.55, r * 0.55, w + 0.02, hub, x + Math.sign(x) * 0.01, y, z, [0, 0, PI / 2], 14).userData.noline = 1;
};

const B: Record<ThingName, Builder> = {
  shoe: (c) => {
    const g = new THREE.Group(); const col = c ?? "#e53935";
    sp(g, 0.1, "#f4f4f4", 0, 0.02, 0.0, [0.52, 0.2, 1.5]);
    sp(g, 0.05, col, 0, 0.065, 0.085, [0.95, 0.8, 2.0]);
    sp(g, 0.05, col, 0, 0.075, 0.0, [1, 1.2, 1.7]);
    sp(g, 0.05, col, 0, 0.095, -0.06, [1, 1.45, 1.3]);
    sp(g, 0.04, "#f4f4f4", 0, 0.06, 0.12, [1, 0.75, 1.0]);
    to(g, 0.036, 0.01, "#fafafa", 0, 0.15, -0.06, [PI / 2 - 0.15, 0, 0]);
    cy(g, 0.034, 0.034, 0.004, "#2a2a30", 0, 0.148, -0.06, [-0.15, 0, 0], 14);
    bx(g, 0.05, 0.07, 0.012, "#f1f1f1", 0, 0.12, 0.0, [0.5, 0, 0]);
    for (let i = 0; i < 3; i++) bx(g, 0.07, 0.007, 0.012, "#ffffff", 0, 0.1 - i * 0.012, 0.035 + i * 0.026, [0.45, 0, 0]);
    // Nov 26: the curved side flash read as a swoosh logo (eyes check); now two plain straight stripes
    for (const s of [-1, 1]) for (const dz of [-0.03, 0.01]) bx(g, 0.006, 0.012, 0.05, "#ffffff", s * 0.056, 0.08, dz, [0, 0, 0]);
    return { g };
  },
  springshoe: (c) => {
    const g = new THREE.Group(); const sh = B.shoe(c ?? "#3fb950", undefined).g; sh.position.y = 0.17; g.add(sh);
    const pts: THREE.Vector3[] = []; for (let i = 0; i <= 80; i++) { const a = (i / 80) * PI * 2 * 4.5; pts.push(new THREE.Vector3(Math.cos(a) * 0.05, (i / 80) * 0.16 + 0.01, Math.sin(a) * 0.05)); }
    put(g, new THREE.TubeGeometry(new THREE.CatmullRomCurve3(pts), 160, 0.008, 6), metalMat("#b9bcc8", 0.3), 0, 0, -0.045);
    cy(g, 0.07, 0.07, 0.014, "#26262e", 0, 0.007, -0.045); bx(g, 0.1, 0.012, 0.3, "#26262e", 0, 0.162, 0.0);
    return { g };
  },
  chip: (c, text) => {
    const g = new THREE.Group(); const col = c ?? "#12805a";
    bx(g, 0.1, 0.012, 0.1, col, 0, 0.006, 0);
    for (let i = 0; i < 8; i++) for (const s of [-1, 1]) { const p = -0.0425 + i * 0.0121; bx(g, 0.014, 0.004, 0.005, GOLD(), s * 0.054, 0.006, p); bx(g, 0.005, 0.004, 0.014, GOLD(), p, 0.006, s * 0.054); }
    bx(g, 0.07, 0.01, 0.07, "#1d1d26", 0, 0.017, 0);
    plane(g, 0.062, 0.062, flat(textTex(text ?? "AI", 128, 128, "#14141c", "#55ffb0")), 0, 0.0225, 0, [-PI / 2, 0, 0]);
    for (let i = 0; i < 4; i++) bx(g, 0.012, 0.0016, 0.012, glowMat("#38ffa0", 2), -0.04 + (i % 2) * 0.011 + Math.floor(i / 2) * 0.07 - 0.0, 0.0125, -0.04 + Math.floor(i / 2) * 0.08);
    g.rotation.x = -0.9; const o = new THREE.Group(); o.add(g); return { g: o };
  },
  gpu: (c, text) => {
    const g = new THREE.Group(); const col = c ?? "#202028";
    bx(g, 0.3, 0.12, 0.045, col, 0, 0.07, 0);
    bx(g, 0.012, 0.13, 0.05, "#aab", -0.156, 0.07, 0.005);
    for (const x of [-0.07, 0.07]) {
      cy(g, 0.052, 0.052, 0.012, "#0e0e14", x, 0.07, 0.027, [PI / 2, 0, 0], 24);
      for (let i = 0; i < 7; i++) { const a = (i / 7) * PI * 2; bx(g, 0.02, 0.05, 0.006, "#444a58", x + Math.cos(a) * 0.026, 0.07 + Math.sin(a) * 0.026, 0.035, [0, 0, a - PI / 2 + 0.5]); }
      cy(g, 0.011, 0.011, 0.012, "#aab", x, 0.07, 0.04, [PI / 2, 0, 0], 12);
    }
    bx(g, 0.28, 0.006, 0.047, glowMat("#38ff7a", 2.2), 0, 0.123, 0.0);
    bx(g, 0.26, 0.04, 0.01, "#333", 0, 0.01, 0); bx(g, 0.2, 0.012, 0.006, GOLD(), 0.02, 0.0, 0.0);
    if (text) plane(g, 0.1, 0.02, flat(textTex(text, 256, 52, "#202028", "#38ff7a")), 0, 0.105, 0.0235);
    return { g };
  },
  cash: (c, text) => {
    const g = new THREE.Group();
    const tex = canvasTex(320, 140, (x) => {
      x.fillStyle = c ?? "#5fbf6a"; x.fillRect(0, 0, 320, 140); x.strokeStyle = "#1f6a34"; x.lineWidth = 7; x.strokeRect(10, 10, 300, 120);
      x.beginPath(); x.arc(160, 70, 46, 0, PI * 2); x.fillStyle = "#a6e3ac"; x.fill(); x.stroke();
      x.fillStyle = "#1f6a34"; x.font = "900 64px Arial Black, Arial"; x.textAlign = "center"; x.textBaseline = "middle"; x.fillText(text ?? "$", 160, 74);
      x.font = "900 30px Arial"; for (const [px, py] of [[44, 38], [276, 38], [44, 104], [276, 104]]) x.fillText(text && text.length === 1 ? text : "$", px, py);
    });
    bx(g, 0.156, 0.07, 0.003, "#3f9a55", 0, 0.035, 0);
    plane(g, 0.15, 0.065, flat(tex), 0, 0.035, 0.0017); plane(g, 0.15, 0.065, flat(tex), 0, 0.035, -0.0017, [0, PI, 0]);
    return { g };
  },
  cashstack: (c, text) => {
    const g = new THREE.Group();
    const tex = canvasTex(256, 128, (x) => {
      x.fillStyle = c ?? "#5fbf6a"; x.fillRect(0, 0, 256, 128); x.strokeStyle = "#1f6a34"; x.lineWidth = 6; x.strokeRect(8, 8, 240, 112);
      x.beginPath(); x.arc(128, 64, 34, 0, PI * 2); x.fillStyle = "#a6e3ac"; x.fill(); x.stroke(); x.fillStyle = "#1f6a34"; x.font = "900 48px Arial Black"; x.textAlign = "center"; x.textBaseline = "middle"; x.fillText(text ?? "$", 128, 68);
    });
    const side = toonMat("#d8e8d0"); const top = flat(tex);
    const brick = (x: number, y: number, z: number, ry: number) => {
      const m = put(g, new THREE.BoxGeometry(0.156, 0.04, 0.066), [side, side, top, side, side, side] as unknown as THREE.Material, x, y, z, [0, ry, 0]);
      const o = new THREE.Group(); o.position.set(x, y, z); o.rotation.y = ry; g.add(o);
      bx(o, 0.034, 0.043, 0.069, "#ffe14a", 0, 0, 0);
      return m;
    };
    for (const [x, z] of [[-0.09, -0.04], [0.09, -0.04], [-0.09, 0.04], [0.09, 0.04]]) brick(x * 0.0 + x * 0.55, 0.02, z * 0.75, 0);
    brick(-0.04, 0.062, 0, 0.1); brick(0.04, 0.062, 0.0, -0.1); brick(0, 0.104, 0, 0.3);
    return { g };
  },
  coins: (c, text) => {
    const g = new THREE.Group(); const n = 70; const geo = new THREE.CylinderGeometry(0.0125, 0.0125, 0.005, 16);
    const col = c ?? "#ffc928"; const mat = metalMat(col, 0.3);
    const im = new THREE.InstancedMesh(geo, mat, n); const io = new THREE.InstancedMesh(geo, INK, n);
    const r = seeded(77); const d = new THREE.Object3D(); const dummy = new THREE.Object3D();
    for (let i = 0; i < n; i++) {
      const a = r() * PI * 2; const rad = Math.sqrt(r()) * 0.07; const h = Math.max(0.0, 0.05 * (1 - rad / 0.075)) * (0.4 + r() * 0.7);
      d.position.set(Math.cos(a) * rad, 0.006 + h + i * 0.00005, Math.sin(a) * rad); d.rotation.set((r() - 0.5) * 0.9, r() * PI, (r() - 0.5) * 0.9); d.scale.set(1, 1, 1); d.updateMatrix(); im.setMatrixAt(i, d.matrix);
      dummy.position.copy(d.position); dummy.rotation.copy(d.rotation); dummy.scale.set(1.28, 2.2, 1.28); dummy.updateMatrix(); io.setMatrixAt(i, dummy.matrix);
    }
    im.castShadow = true; g.add(im, io);
    // hero coins standing at the front
    const tex = canvasTex(128, 128, (x) => { x.fillStyle = "#ffd84a"; x.fillRect(0, 0, 128, 128); x.fillStyle = "#b8860b"; x.font = "900 90px Arial Black"; x.textAlign = "center"; x.textBaseline = "middle"; x.fillText(text ?? "$", 64, 70); });
    for (const [x, z, a] of [[0.03, 0.09, 0.2], [-0.035, 0.1, -0.15]] as [number, number, number][]) {
      const k = new THREE.Group(); k.position.set(x, 0.035, z); k.rotation.set(0, a, 0); g.add(k);
      cy(k, 0.032, 0.032, 0.008, mat, 0, 0, 0, [PI / 2, 0, 0], 24); disc(k, 0.027, flat(tex), 0, 0, 0.0045);
    }
    return { g };
  },
  goldbar: () => {
    const g = new THREE.Group(); const m = GOLD();
    const bar = (x: number, y: number, z: number) => {
      const b = put(g, new THREE.CylinderGeometry(0.5, 0.65, 0.12, 4), m, x, y, z, [0, PI / 4, 0], [0.16, 1, 0.075]);
      void b;
      plane(g, 0.07, 0.028, flat(textTex("1KG 999", 128, 48, "#e6a800", "#7a4f00")), x, y + 0.0602, z, [-PI / 2, 0, 0]);
    };
    // frustum scale: base 0.21 x 0.1, top 0.16 x 0.075
    bar(-0.1, 0.06, 0); bar(0.1, 0.06, 0); bar(0, 0.18, 0);
    return { g };
  },
  trophy: (c) => {
    const g = new THREE.Group(); const m = metalMat(c ?? "#ffc928", 0.25);
    bx(g, 0.16, 0.04, 0.16, "#4a2f1d", 0, 0.02, 0); bx(g, 0.13, 0.03, 0.13, "#6b4328", 0, 0.055, 0);
    cy(g, 0.012, 0.025, 0.06, m, 0, 0.1, 0); sp(g, 0.03, m, 0, 0.135, 0, [1, 0.6, 1]);
    lathe(g, [[0, 0], [0.05, 0.02], [0.07, 0.08], [0.1, 0.15], [0.105, 0.2], [0.095, 0.2], [0.09, 0.15], [0.055, 0.08], [0, 0.03]], m, 0, 0.19, 0);
    for (const s of [-1, 1]) to(g, 0.045, 0.01, m, s * 0.11, 0.255, 0, [0, 0, s > 0 ? -PI / 2 : PI / 2], PI * 1.1);
    plane(g, 0.07, 0.025, flat(textTex("#1", 96, 40, "#6b4328", "#ffc928")), 0, 0.055, 0.067);
    return { g };
  },
  medal: (c) => {
    const g = new THREE.Group(); const m = metalMat(c ?? "#ffc928", 0.25);
    ext(g, [[0, 0], [0.035, 0], [0.055, 0.1], [0.02, 0.1]], 0.004, "#d92b3a", -0.03, 0.1, 0, [0, 0, 0], 0, [1, 1, 1]);
    ext(g, [[0, 0], [-0.035, 0], [-0.055, 0.1], [-0.02, 0.1]], 0.004, "#2b5bd9", 0.03, 0.1, 0);
    cy(g, 0.05, 0.05, 0.008, m, 0, 0.07, 0.0, [PI / 2, 0, 0], 28); to(g, 0.045, 0.006, m, 0, 0.07, 0.005);
    const sh = new THREE.Shape(); for (let i = 0; i < 10; i++) { const a = (i / 10) * PI * 2 + PI / 2; const r = i % 2 ? 0.015 : 0.034; const p = [Math.cos(a) * r, Math.sin(a) * r]; if (i) sh.lineTo(p[0], p[1]); else sh.moveTo(p[0], p[1]); }
    put(g, new THREE.ExtrudeGeometry(sh, { depth: 0.004, bevelEnabled: false }), "#fff2a8", 0, 0.07, 0.006);
    return { g };
  },
  crown: () => {
    const g = new THREE.Group(); const m = metalMat("#ffc928", 0.25);
    lathe(g, [[0.075, 0], [0.085, 0.03], [0.095, 0.06], [0.085, 0.06], [0.075, 0.03], [0.065, 0]], m, 0, 0.03, 0, undefined, 28);
    to(g, 0.077, 0.006, m, 0, 0.012, 0, [PI / 2, 0, 0]);
    for (let i = 0; i < 5; i++) {
      const a = (i / 5) * PI * 2; const x = Math.sin(a) * 0.088, z = Math.cos(a) * 0.088;
      cone(g, 0.018, 0.07, m, x, 0.098, z, [0, 0, 0], 4); sp(g, 0.011, m, x, 0.14, z, undefined, 10);
      sp(g, 0.011, i % 2 ? "#2b6bff" : "#ff2b3a", Math.sin(a) * 0.092, 0.05, Math.cos(a) * 0.092, undefined, 10).material = toonMat(i % 2 ? "#2b6bff" : "#ff2b3a", { emissive: i % 2 ? "#2b6bff" : "#ff2b3a", emissiveIntensity: 0.8 });
    }
    return { g };
  },
  ring: () => {
    const g = new THREE.Group(); const m = metalMat("#ffd24a", 0.2);
    to(g, 0.011, 0.0025, m, 0, 0.0135, 0, [0, 0, 0]);
    cone(g, 0.006, 0.006, m, 0, 0.0265, 0, [PI, 0, 0], 8);
    put(g, new THREE.OctahedronGeometry(0.0065), toonMat("#bff3ff", { emissive: "#7fe8ff", emissiveIntensity: 1.1 }), 0, 0.0325, 0, [0, 0, 0], [1, 1.1, 1]);
    return { g };
  },
  car: (c, text) => {
    const g = new THREE.Group(); const col = c ?? "#e53935";
    const W = 1.8;
    const side = (pts: [number, number][], w: number, m: M) => { const s = new THREE.Shape(pts.map((p) => new THREE.Vector2(p[0], p[1]))); const geo = new THREE.ExtrudeGeometry(s, { depth: w, bevelEnabled: true, bevelThickness: 0.05, bevelSize: 0.05, bevelSegments: 2 }); geo.translate(0, 0, -w / 2); geo.rotateY(-PI / 2); return put(g, geo, m); };
    side([[-2.05, 0.4], [-2.1, 0.85], [-1.4, 0.98], [-0.85, 1.4], [0.45, 1.4], [1.05, 0.98], [2.05, 0.82], [2.1, 0.45]], W - 0.1, col);
    const glassM = toonMat("#9fd8ff", { emissive: "#4ab4ff", emissiveIntensity: 0.5 });
    const gp: [number, number][] = [[-1.3, 1.0], [-0.8, 1.32], [0.4, 1.32], [0.93, 1.0]];
    side(gp, W + 0.0, glassM).scale.set(1, 1, 1);
    bx(g, 0.06, 0.4, 0.05, col, 0, 1.17, 0.5).position.x = 0; // pillars drawn as ext below
    for (const s of [-1, 1]) { bx(g, 0.07, 0.34, 0.06, col, s * 0.9, 1.15, -0.45); bx(g, 0.07, 0.34, 0.06, col, s * 0.9, 1.15, 0.5); }
    for (const [sx, sz] of [[-1, 1.35], [1, 1.35], [-1, -1.3], [1, -1.3]]) wheel(g, 0.38, 0.26, sx * 0.88, 0.38, sz);
    for (const s of [-1, 1]) { sp(g, 0.13, glowMat("#fff6c0", 2.2), s * 0.6, 0.72, 2.07, [1.2, 0.7, 0.4], 12); bx(g, 0.28, 0.1, 0.06, glowMat("#ff2020", 1.8), s * 0.62, 0.78, -2.1); }
    bx(g, 0.5, 0.14, 0.04, "#fafafa", 0, 0.5, 2.13); plane(g, 0.46, 0.1, flat(textTex(text ?? "CASH", 160, 36, "#fafafa", "#152a6b")), 0, 0.5, 2.16);
    bx(g, 1.9, 0.1, 0.06, "#2a2a32", 0, 0.42, 2.12);
    return { g };
  },
  sportscar: (c, text) => {
    const g = new THREE.Group(); const col = c ?? "#ffd400";
    const side = (pts: [number, number][], w: number, m: M) => { const s = new THREE.Shape(pts.map((p) => new THREE.Vector2(p[0], p[1]))); const geo = new THREE.ExtrudeGeometry(s, { depth: w, bevelEnabled: true, bevelThickness: 0.05, bevelSize: 0.05, bevelSegments: 2 }); geo.translate(0, 0, -w / 2); geo.rotateY(-PI / 2); return put(g, geo, m); };
    side([[-2.1, 0.35], [-2.15, 0.75], [-1.2, 0.85], [-0.4, 1.12], [0.4, 1.1], [0.75, 0.9], [2.1, 0.62], [2.2, 0.4]], 1.8, col);
    side([[-0.45, 0.88], [-0.3, 1.04], [0.35, 1.02], [0.62, 0.88]], 1.82, toonMat("#8fd0ff", { emissive: "#3aa5ff", emissiveIntensity: 0.6 }));
    bx(g, 0.1, 0.06, 0.5, "#16161c", 0, 0.9, -0.05).visible = false;
    bx(g, 1.9, 0.07, 0.4, "#16161c", 0, 1.02, -2.05); for (const s of [-1, 1]) bx(g, 0.07, 0.3, 0.32, "#16161c", s * 0.7, 0.88, -2.0);
    bx(g, 1.9, 0.1, 0.25, "#16161c", 0, 0.38, 2.15);
    bx(g, 0.07, 0.01, 2.3, "#15151c", 0, 1.13, 0.0).visible = false;
    for (const s of [-1, 1]) bx(g, 0.1, 0.012, 3.2, "#f6f6f6", s * 0.12, 1.12, -0.4).visible = false;
    for (const [sx, sz] of [[-1, 1.35], [1, 1.35], [-1, -1.35], [1, -1.35]]) wheel(g, 0.36, 0.3, sx * 0.9, 0.36, sz, "#ffd24a");
    for (const s of [-1, 1]) { bx(g, 0.4, 0.06, 0.1, glowMat("#fff6c0", 2.2), s * 0.6, 0.66, 2.2, [0.0, 0, 0.2 * s]); bx(g, 0.5, 0.06, 0.04, glowMat("#ff1010", 2), s * 0.5, 0.72, -2.2); }
    plane(g, 0.5, 0.11, flat(textTex(text ?? "FAST", 160, 36, "#fafafa", "#c0152a")), 0, 0.5, 2.28);
    return { g };
  },
  bus: (c, text) => {
    const g = new THREE.Group(); const col = c ?? "#ffcb1f";
    bx(g, 2.5, 2.3, 8, col, 0, 1.55, 0); bx(g, 2.5, 0.9, 1.6, col, 0, 0.95, 4.7);
    bx(g, 2.52, 0.12, 8.0, "#1d1d22", 0, 1.35, 0); bx(g, 2.52, 0.1, 8.0, "#1d1d22", 0, 2.0, 0).visible = false; bx(g, 2.52, 0.08, 9.6, "#1d1d22", 0, 0.7, 0.8);
    for (let i = 0; i < 8; i++) for (const s of [-1, 1]) bx(g, 0.05, 0.75, 0.8, glowMat("#a8e4ff", 1.1), s * 1.26, 2.1, -3.4 + i * 0.97);
    bx(g, 2.1, 0.85, 0.06, glowMat("#a8e4ff", 1.1), 0, 2.15, 4.02);
    plane(g, 2.2, 0.4, flat(textTex(text ?? "SCHOOL BUS", 512, 96, col, "#1b1b24")), 0, 2.88, 4.03);
    for (const s of [-1, 1]) { for (const z of [-2.8, 3.2]) wheel(g, 0.55, 0.4, s * 1.15, 0.55, z); sp(g, 0.18, glowMat("#fff6c0", 2.2), s * 0.8, 0.95, 5.5, [1, 1, 0.5], 10); }
    bx(g, 0.04, 0.5, 0.5, "#e11", 1.3, 1.7, 3.0).visible = false;
    return { g };
  },
  truck: (c, text) => {
    const g = new THREE.Group(); const col = c ?? "#2b6bff";
    bx(g, 2.5, 3.2, 5.6, "#f2f2f2", 0, 2.45, -1.6); bx(g, 2.54, 0.35, 5.6, col, 0, 1.05, -1.6);
    bx(g, 2.4, 2.1, 2.0, col, 0, 1.75, 3.0); bx(g, 2.4, 1.1, 1.0, col, 0, 1.15, 4.4);
    bx(g, 2.2, 0.9, 0.08, glowMat("#a8e4ff", 1.1), 0, 2.35, 4.02).rotation.x = -0.12;
    bx(g, 0.05, 0.8, 0.8, glowMat("#a8e4ff", 1.1), 1.22, 2.35, 3.4).position.x = 1.22; bx(g, 0.05, 0.8, 0.8, glowMat("#a8e4ff", 1.1), -1.22, 2.35, 3.4);
    bx(g, 2.5, 0.12, 9.5, "#222228", 0, 0.8, 0.5);
    const tex = textTex(text ?? "FAST CARGO", 512, 128, "#f2f2f2", col);
    for (const s of [-1, 1]) plane(g, 4.6, 1.5, flat(tex), s * 1.26, 2.6, -1.6, [0, s * PI / 2, 0]);
    for (const s of [-1, 1]) { for (const z of [-3.6, -2.4, 3.2]) wheel(g, 0.55, 0.4, s * 1.1, 0.55, z); sp(g, 0.18, glowMat("#fff6c0", 2.2), s * 0.8, 0.95, 4.9, [1, 1, 0.5], 10); }
    return { g };
  },
  rocket: (c) => {
    const g = new THREE.Group(); const body = c ?? "#f4f4f4"; const hot = "#e5262f";
    lathe(g, [[0, 0.6], [0.35, 0.6], [0.55, 0.9], [0.58, 1.4], [0.58, 2.3], [0.5, 2.7], [0.35, 3.05]], body, 0, 0.6, 0);
    lathe(g, [[0.35, 0], [0.22, 0.45], [0.1, 0.8], [0, 0.95]], hot, 0, 3.6, 0);
    lathe(g, [[0.58, 0], [0.58, 0.25]], hot, 0, 1.2, 0);
    to(g, 0.585, 0.05, hot, 0, 1.0, 0, [PI / 2, 0, 0]);
    to(g, 0.3, 0.07, "#8a97a8", 0, 2.3, 0.57, [0, 0, 0]); sp(g, 0.26, toonMat("#7fd6ff", { emissive: "#3aa5ff", emissiveIntensity: 0.8 }), 0, 2.3, 0.56, [1, 1, 0.5]);
    for (let i = 0; i < 4; i++) { const a = (i / 4) * PI * 2 + PI / 4; const f = new THREE.Group(); f.rotation.y = a; g.add(f); ext(f, [[0, 0], [0.7, -0.25], [0.7, 0.3], [0.3, 1.3], [0, 1.4]], 0.07, hot, 0.0, 0.7, 0, [0, 0, 0], 0).position.x = 0.7 + 0.1; }
    cy(g, 0.28, 0.36, 0.25, "#454a58", 0, 0.5, 0);
    const fl = new THREE.Group(); fl.userData.skip = 1; fl.position.y = 0.4; g.add(fl);
    const f1 = cone(fl, 0.27, 1.5, glowMat("#ff8a1f", 1.8), 0, -0.7, 0, [PI, 0, 0], 12); const f2 = cone(fl, 0.15, 1.0, glowMat("#fff0a0", 2.4), 0, -0.5, 0, [PI, 0, 0], 12);
    return { g, tick: (t) => { const k = 1 + 0.18 * Math.sin(t * 38) + 0.1 * Math.sin(t * 23); f1.scale.set(1 - (k - 1) * 0.4, k, 1 - (k - 1) * 0.4); f2.scale.set(1, 1 + 0.25 * Math.sin(t * 31 + 1), 1); } };
  },
  phone: (c, text) => {
    const g = new THREE.Group();
    rbx(g, 0.076, 0.156, 0.009, 0.012, c ?? "#14141c", 0, 0.08, 0);
    const tex = textTex(text ?? "", 256, 540, "#1e66ff", "#ffffff", true, (x) => { x.fillStyle = "#ff7a2a"; x.fillRect(0, 0, 256, 60); x.fillStyle = "#fff"; x.fillRect(20, 440, 216, 60); x.fillStyle = "#0b3fb0"; for (let i = 0; i < 4; i++) x.fillRect(18 + i * 60, 80, 48, 48); });
    plane(g, 0.07, 0.148, screenMat(tex, 1.3), 0, 0.08, 0.0052);
    bx(g, 0.02, 0.004, 0.002, "#050508", 0, 0.15, 0.0056);
    return { g };
  },
  laptop: (c, text) => {
    const g = new THREE.Group(); const col = c ?? "#c9ccd6";
    rbx(g, 0.34, 0.01, 0.23, 0.01, col, 0, 0.0, 0).rotation.x = 0; // placeholder flat (shape in XY so rotate)
    g.children[0].rotation.x = PI / 2; g.children[0].position.y = 0.008;
    const base = g.children[0] as THREE.Mesh; base.geometry = new THREE.BoxGeometry(0.34, 0.016, 0.23); base.rotation.x = 0; (base.children[0] as THREE.Mesh).geometry = base.geometry;
    plane(g, 0.3, 0.1, flat(canvasTex(300, 100, (x) => { x.fillStyle = "#2a2d38"; x.fillRect(0, 0, 300, 100); x.fillStyle = "#e8eaf2"; for (let r = 0; r < 4; r++) for (let k = 0; k < 14; k++) x.fillRect(6 + k * 21, 6 + r * 19, 17, 14); x.fillRect(60, 84, 180, 12); })), 0, 0.0165, 0.04, [-PI / 2, 0, 0]);
    const lid = new THREE.Group(); lid.position.set(0, 0.016, -0.115); lid.rotation.x = -0.28; g.add(lid);
    bx(lid, 0.34, 0.22, 0.01, col, 0, 0.11, 0);
    plane(lid, 0.31, 0.19, screenMat(textTex(text ?? "", 512, 310, "#1d5cff", "#fff", true, (x) => { x.fillStyle = "#13b36b"; x.fillRect(0, 0, 512, 36); }), 1.3), 0, 0.11, 0.0055);
    return { g };
  },
  tv: (c, text) => {
    const g = new THREE.Group(); const fr = c ?? "#14141c";
    bx(g, 1.25, 0.72, 0.05, fr, 0, 0.55, 0); plane(g, 1.2, 0.675, screenMat(textTex(text ?? "", 640, 360, "#1c2a55", "#fff", true, text ? (x) => { x.fillStyle = "#101828"; x.fillRect(0, 280, 640, 80); } : (x) => {
      // Nov 26 look audit (049 YouTube): a tv with no text used to say BREAKING (news) on every watch / video line; now a plain video player: play triangle + progress bar
      x.fillStyle = "#101828"; x.fillRect(0, 316, 640, 44); x.fillStyle = "#4a5578"; x.fillRect(24, 334, 592, 8); x.fillStyle = "#ffffff"; x.fillRect(24, 334, 210, 8);
      x.beginPath(); x.arc(320, 158, 84, 0, Math.PI * 2); x.fillStyle = "rgba(255,255,255,0.18)"; x.fill();
      x.beginPath(); x.moveTo(292, 112); x.lineTo(292, 204); x.lineTo(374, 158); x.closePath(); x.fillStyle = "#ffffff"; x.fill(); }), 1.25), 0, 0.55, 0.026);
    bx(g, 0.5, 0.03, 0.22, fr, 0, 0.015, 0); bx(g, 0.1, 0.17, 0.04, fr, 0, 0.12, -0.02);
    return { g };
  },
  monitor: (c, text) => {
    const g = new THREE.Group(); const fr = c ?? "#22222a";
    bx(g, 0.6, 0.36, 0.035, fr, 0, 0.3, 0); plane(g, 0.57, 0.33, screenMat(textTex(text ?? "", 512, 296, "#0f1b3a", "#35e08a", true, (x) => { x.strokeStyle = "#35e08a"; x.lineWidth = 6; x.beginPath(); x.moveTo(20, 270); x.lineTo(120, 200); x.lineTo(200, 230); x.lineTo(330, 120); x.lineTo(490, 40); x.stroke(); }), 1.3), 0, 0.3, 0.0185);
    cy(g, 0.03, 0.04, 0.12, "#33333c", 0, 0.1, -0.03); cy(g, 0.12, 0.12, 0.012, "#33333c", 0, 0.006, -0.02);
    return { g };
  },
  clock: (c) => {
    const g = new THREE.Group(); const col = c ?? "#e5262f";
    const face = new THREE.Group(); face.position.y = 0.1; g.add(face);
    cy(face, 0.085, 0.085, 0.05, col, 0, 0, 0, [PI / 2, 0, 0], 28);
    disc(face, 0.08, flat(canvasTex(256, 256, (x) => { x.fillStyle = "#fff8e8"; x.beginPath(); x.arc(128, 128, 128, 0, PI * 2); x.fill(); x.fillStyle = "#1b1b24"; for (let i = 0; i < 12; i++) { const a = (i / 12) * PI * 2; x.save(); x.translate(128 + Math.sin(a) * 100, 128 - Math.cos(a) * 100); x.rotate(a); x.fillRect(-5, -(i % 3 ? 8 : 16), 10, i % 3 ? 16 : 32); x.restore(); } })), 0, 0, 0.0255);
    const hh = bx(face, 0.012, 0.045, 0.004, "#1b1b24", 0, 0, 0.03); const mh = bx(face, 0.008, 0.062, 0.004, "#1b1b24", 0, 0, 0.034); const sh = bx(face, 0.004, 0.07, 0.003, "#e5262f", 0, 0, 0.038);
    const pv = (m: THREE.Mesh, len: number) => { m.geometry.translate(0, len / 2, 0); (m.children[0] as THREE.Mesh).geometry = m.geometry; };
    pv(hh, 0.045); pv(mh, 0.062); pv(sh, 0.07);
    for (const s of [-1, 1]) { sp(face, 0.03, "#ffc928", s * 0.055, 0.082, 0, [1, 0.7, 0.5], 12); cy(face, 0.006, 0.006, 0.07, "#454a58", s * 0.075, -0.08, -0.0, [0, 0, s * 0.35], 6); }
    return { g, tick: (t) => { sh.rotation.z = -t * PI * 2 / 6; mh.rotation.z = -t * PI * 2 / 60 * 5; hh.rotation.z = -t * PI * 2 / 720 * 5 + 0.8; face.rotation.z = Math.abs(Math.sin(t * 22)) > 0.97 ? 0.04 : 0; } };
  },
  books: (c) => {
    const g = new THREE.Group(); const cols = [c ?? "#c0392b", "#2b6bff", "#2ecc71", "#f1c40f"]; let y = 0;
    cols.forEach((col, i) => {
      const h = 0.032 + (i % 2) * 0.01; const w = 0.22 - i * 0.012, d = 0.16 - (i % 2) * 0.01; const o = (i % 2 ? 0.01 : -0.01); const k = new THREE.Group(); k.position.set(o, y, 0); k.rotation.y = (i - 1.5) * 0.12; g.add(k);
      bx(k, w, h, d, col, 0, h / 2, 0); bx(k, w - 0.012, h - 0.01, d + 0.004, "#fff3d0", 0.006, h / 2, 0.002); bx(k, 0.016, h + 0.002, d + 0.002, col, -w / 2 + 0.008, h / 2, 0);
      bx(k, 0.06, 0.004, 0.003, "#ffd24a", 0.0, h + 0.0005, -d / 2 + 0.01).visible = false; y += h;
    });
    return { g };
  },
  letter: (c) => {
    const g = new THREE.Group(); const e = new THREE.Group(); e.position.y = 0.06; e.rotation.x = -0.35; g.add(e);
    bx(e, 0.22, 0.12, 0.004, c ?? "#fff3d6", 0, 0, 0);
    ext(e, [[-0.11, 0.06], [0.11, 0.06], [0, -0.02]], 0.003, "#f4e2b4", 0, 0.012, 0.0035, [0, 0, 0]);
    sp(e, 0.016, "#d92b3a", 0, -0.0, 0.008, [1, 1, 0.4], 12);
    ext(e, [[-0.11, -0.06], [0, 0.02], [-0.11, 0.06]], 0.002, "#efd9a6", 0, 0, 0.002).visible = false;
    return { g };
  },
  newspaper: (c, text) => {
    const g = new THREE.Group();
    const tex = canvasTex(400, 560, (x) => {
      x.fillStyle = c ?? "#eceadf"; x.fillRect(0, 0, 400, 560); x.fillStyle = "#1b1b24"; x.textAlign = "center"; x.textBaseline = "middle"; x.font = "900 44px Georgia, serif"; x.fillText("THE DAILY", 200, 36); x.fillRect(16, 66, 368, 4);
      x.font = "900 54px Arial Black, Arial"; const lines = wrapText(x, (text ?? "BIG NEWS").toUpperCase(), 360); lines.slice(0, 3).forEach((l, i) => x.fillText(l, 200, 112 + i * 56));
      x.fillStyle = "#9aa3ad"; x.fillRect(20, 290, 170, 130); x.fillStyle = "#6c7683"; x.fillRect(30, 380, 150, 30); x.fillStyle = "#1b1b24";
      for (let i = 0; i < 12; i++) { x.fillRect(205, 292 + i * 12, 175, 5); x.fillRect(20, 435 + i * 10, 360, 4); }
    });
    const sheet = (rot: number, x: number) => { const k = new THREE.Group(); k.rotation.z = rot; k.position.set(x, 0.2, 0); g.add(k); bx(k, 0.285, 0.4, 0.004, "#eceadf", 0, 0, 0); plane(k, 0.28, 0.395, flat(tex), 0, 0, 0.0022); return k; };
    sheet(0.03, 0.0); sheet(-0.04, 0.0).position.z = -0.006;
    g.children[1].children[1].visible = false;
    return { g };
  },
  sandwichcookie: (c) => {   // Nov 26 (144): a plain dark chocolate sandwich cookie with white cream, no stamp or logo; the library cookie read as a beige disc
    const g = new THREE.Group(); const dark = c ?? "#2a1a14";
    cy(g, 0.1, 0.1, 0.022, dark, 0, 0.011, 0, undefined, 28); cy(g, 0.092, 0.092, 0.026, "#f6f1e4", 0, 0.035, 0, undefined, 28);
    cy(g, 0.1, 0.1, 0.022, dark, 0, 0.059, 0, undefined, 28);
    for (let i = 0; i < 12; i++) { const a = (i / 12) * PI * 2; bx(g, 0.012, 0.004, 0.012, "#1a0f0b", Math.cos(a) * 0.058, 0.0715, Math.sin(a) * 0.058, [0, -a, 0]); }
    for (let i = 0; i < 6; i++) { const a = (i / 6) * PI * 2 + 0.3; bx(g, 0.012, 0.004, 0.012, "#1a0f0b", Math.cos(a) * 0.026, 0.0715, Math.sin(a) * 0.026, [0, -a, 0]); }
    return { g };
  },
  tradingcard: (c) => {   // Nov 26 look audit (094 Pokemon): a collectible trading card (gold border, holo art with a bolt, name bar); generic art, no copied character
    const g = new THREE.Group(); const k = new THREE.Group(); k.position.y = 0.34; k.rotation.z = 0.1; g.add(k);
    bx(k, 0.46, 0.64, 0.012, c ?? "#f2c230", 0, 0, 0);
    const tex = canvasTex(300, 420, (x) => {
      x.fillStyle = "#f6d34a"; x.fillRect(0, 0, 300, 420);
      const gr = x.createLinearGradient(0, 70, 300, 330); gr.addColorStop(0, "#7a5cff"); gr.addColorStop(0.5, "#3ee0ff"); gr.addColorStop(1, "#ff7ad9"); x.fillStyle = gr; x.fillRect(22, 62, 256, 210);
      x.fillStyle = "#ffffff"; x.fillRect(22, 18, 256, 36); x.fillStyle = "#1b1b24"; x.font = "900 26px Arial Black, Arial"; x.textAlign = "center"; x.textBaseline = "middle"; x.fillText("RARE CARD", 150, 37);
      x.fillStyle = "#ffe14a"; x.strokeStyle = "#1b1b24"; x.lineWidth = 8; x.lineJoin = "round"; x.beginPath();
      [[170, 84], [112, 180], [150, 180], [120, 258], [196, 150], [156, 150]].forEach(([px, py], i) => (i ? x.lineTo(px, py) : x.moveTo(px, py))); x.closePath(); x.fill(); x.stroke();
      x.fillStyle = "#fffdf0"; x.fillRect(22, 290, 256, 100); x.fillStyle = "#9aa0ad"; for (let i = 0; i < 4; i++) x.fillRect(36, 304 + i * 20, i % 2 ? 150 : 220, 8);
      x.fillStyle = "#ff5a3c"; x.beginPath(); x.arc(250, 372, 12, 0, Math.PI * 2); x.fill();
    });
    plane(k, 0.42, 0.6, flat(tex), 0, 0, 0.0075);
    return { g };
  },
  briefcase: (c, text) => {
    const g = new THREE.Group(); const col = c ?? "#7a4a26";
    rbx(g, 0.44, 0.31, 0.12, 0.03, col, 0, 0.155, 0); bx(g, 0.43, 0.012, 0.125, "#3a2412", 0, 0.155, 0);
    to(g, 0.06, 0.012, "#3a2412", 0, 0.31, 0, [0, 0, 0], PI).position.y = 0.34;
    for (const s of [-1, 1]) { bx(g, 0.05, 0.035, 0.012, GOLD(), s * 0.12, 0.17, 0.062); bx(g, 0.04, 0.03, 0.014, "#3a2412", s * 0.17, 0.15, 0.0).visible = false; bx(g, 0.016, 0.05, 0.13, "#3a2412", s * 0.2, 0.31, 0).visible = false; }
    bx(g, 0.08, 0.06, 0.014, GOLD(), 0, 0.24, 0.062).visible = false;
    plane(g, 0.12, 0.04, flat(textTex(text ?? "CEO", 256, 86, "#ffffff", "#1b1b24")), 0.14, 0.07, 0.0615);
    return { g };
  },
  shovel: (c) => {
    const g = new THREE.Group();
    cy(g, 0.018, 0.018, 0.9, "#9a6a3a", 0, 0.65, 0, [0, 0, 0], 10);
    to(g, 0.05, 0.014, "#9a6a3a", 0, 1.12, 0, [0, 0, 0], PI * 1.0).rotation.set(0, PI / 2, 0);
    g.children[g.children.length - 1].position.set(0, 1.1, 0); g.children[g.children.length - 1].rotation.set(0, 0, PI);
    bx(g, 0.13, 0.03, 0.04, "#9a6a3a", 0, 1.13, 0).visible = false;
    ext(g, [[-0.1, 0.3], [0.1, 0.3], [0.12, 0.1], [0.0, -0.06], [-0.12, 0.1]], 0.012, metalMat(c ?? "#b9c2d0", 0.35), 0, 0.2, 0, [0, 0, 0], 0.004);
    cy(g, 0.025, 0.025, 0.1, metalMat("#8a93a0", 0.4), 0, 0.28, 0);
    return { g };
  },
  pickaxe: (c) => {
    const g = new THREE.Group();
    cy(g, 0.022, 0.018, 0.95, "#9a6a3a", 0, 0.475, 0, [0, 0, 0], 10);
    const hd = new THREE.Group(); hd.position.y = 0.93; g.add(hd);
    to(hd, 0.28, 0.03, metalMat(c ?? "#b9c2d0", 0.35), 0, -0.22, 0, [0, 0, 0], PI * 0.55).rotation.z = PI / 2 - PI * 0.275;
    for (const s of [-1, 1]) { const a = PI / 2 + s * PI * 0.275; cone(hd, 0.03, 0.12, metalMat("#b9c2d0", 0.35), Math.cos(a) * 0.28 + s * 0.0, Math.sin(a) * 0.28 - 0.22, 0, [0, 0, -s * (PI / 2 - 0.35) - (s > 0 ? 0 : 0)], 8); }
    bx(hd, 0.06, 0.06, 0.05, "#7a8494", 0, 0.0, 0);
    return { g };
  },
  box: (c, text) => {
    const g = new THREE.Group(); const col = c ?? "#c8975a";
    bx(g, 0.5, 0.36, 0.4, col, 0, 0.18, 0); bx(g, 0.07, 0.364, 0.404, "#e8d6a8", 0, 0.18, 0); bx(g, 0.07, 0.01, 0.42, "#e8d6a8", 0, 0.36, 0).visible = false;
    bx(g, 0.52, 0.01, 0.07, "#e8d6a8", 0, 0.366, 0).visible = false;
    plane(g, 0.16, 0.1, flat(textTex(text ?? "FRAGILE", 256, 160, "#fafafa", "#c0152a")), 0.14, 0.2, 0.201);
    plane(g, 0.1, 0.1, flat(textTex("THIS WAY UP", 128, 128, col, "#6b4a28")), -0.14, 0.12, 0.201);
    return { g };
  },
  crate: (c, text) => {
    const g = new THREE.Group(); const col = c ?? "#b07a3c"; const dk = "#7a4f24";
    bx(g, 0.6, 0.6, 0.6, dk, 0, 0.3, 0);
    for (let i = 0; i < 4; i++) { bx(g, 0.62, 0.12, 0.62, col, 0, 0.075 + i * 0.15, 0); }
    for (const x of [-0.26, 0.26]) for (const z of [-0.26, 0.26]) bx(g, 0.07, 0.64, 0.07, dk, x, 0.3, z);
    bx(g, 0.04, 0.78, 0.04, dk, 0, 0.3, 0.313, [0, 0, 0.0]).visible = false;
    bx(g, 0.03, 0.8, 0.02, "#6a431e", 0, 0.3, 0.32, [0, 0, 0.7]).scale.y = 0.95; bx(g, 0.03, 0.8, 0.02, "#6a431e", 0, 0.3, 0.32, [0, 0, -0.7]);
    plane(g, 0.3, 0.12, flat(textTex(text ?? "TOP SECRET", 256, 100, "#f1e2b5", "#c0152a")), 0, 0.3, 0.335);
    return { g };
  },
  basketball: (c) => {
    const g = new THREE.Group(); const r = 0.12; const o = c ?? "#f5802a"; sp(g, r, o, 0, r, 0, undefined, 24);
    const line = (R: number, x: number, rot: V3) => to(g, R, 0.0035, "#1b1b24", 0, r, 0, rot).position.x = x;
    to(g, r + 0.001, 0.0035, "#1b1b24", 0, r, 0, [0, 0, 0]).castShadow = false; to(g, r + 0.001, 0.0035, "#1b1b24", 0, r, 0, [0, PI / 2, 0]);
    const d = 0.075; const R2 = Math.sqrt(r * r - d * d);
    for (const s of [-1, 1]) { const t = to(g, R2 + 0.001, 0.0035, "#1b1b24", s * d, r, 0, [0, PI / 2, 0]); t.position.x = s * d; }
    void line; return { g };
  },
  // Nov 18: a real soccer ball (the "football" object is an American football; soccer Shorts showed the wrong ball)
  soccerball: (c) => {
    const g = new THREE.Group(); const r = 0.12; sp(g, r, c ?? "#f7f7f7", 0, r, 0, undefined, 28);
    const ph = (1 + Math.sqrt(5)) / 2; const v: V3[] = [];
    for (const a of [-1, 1]) for (const b of [-ph, ph]) { v.push([0, a, b]); v.push([a, b, 0]); v.push([b, 0, a]); }
    for (const [x, y, z] of v) {
      const n = Math.hypot(x, y, z); const k = (r * 1.004) / n;
      const p = put(g, new THREE.CircleGeometry(0.04, 5), "#1b1b24", x * k, r + y * k, z * k, [0, 0, 0], [1, 1, 1], false);
      p.lookAt(x * 10, r + y * 10, z * 10);
    }
    return { g };
  },
  // Nov 18: objects scripts kept asking for (chatbot, glasses, dumbbell, hanger, dome)
  chatbot: (c, text) => {
    const g = new THREE.Group(); const col = c ?? "#1d5cff";
    rbx(g, 0.5, 0.32, 0.06, 0.08, col, 0, 0.3, 0);
    ext(g, [[-0.04, 0], [0.06, 0], [-0.08, -0.1]], 0.06, col, -0.1, 0.12, -0.03);
    if (text) plane(g, 0.42, 0.24, screenMat(textTex(text, 420, 240, col, "#fff"), 1.2), 0, 0.3, 0.032);
    else for (const x of [-0.12, 0, 0.12]) sp(g, 0.035, "#ffffff", x, 0.3, 0.035, [1, 1, 0.4], 12);
    return { g };
  },
  glasses: (c) => {
    const g = new THREE.Group(); const col = c ?? "#1b1b24"; const y = 0.05;
    const lens = new THREE.MeshBasicMaterial({ color: "#9fd8ff", transparent: true, opacity: 0.55 });
    for (const s of [-1, 1]) { to(g, 0.045, 0.008, col, s * 0.058, y, 0); disc(g, 0.044, lens, s * 0.058, y, 0); bx(g, 0.008, 0.008, 0.14, col, s * 0.104, y + 0.01, -0.07); }
    to(g, 0.018, 0.006, col, 0, y + 0.012, 0, [0, 0, 0], PI);
    return { g };
  },
  dumbbell: (c) => {
    const g = new THREE.Group(); const col = c ?? "#2b2b34"; const y = 0.07;
    cy(g, 0.016, 0.016, 0.42, "#aab", 0, y, 0, [0, 0, PI / 2], 12);
    for (const s of [-1, 1]) { cy(g, 0.07, 0.07, 0.05, col, s * 0.13, y, 0, [0, 0, PI / 2]); cy(g, 0.055, 0.055, 0.04, col, s * 0.175, y, 0, [0, 0, PI / 2]); cy(g, 0.022, 0.022, 0.02, "#aab", s * 0.205, y, 0, [0, 0, PI / 2], 12); }
    return { g };
  },
  hanger: (c) => {
    const g = new THREE.Group(); const col = c ?? "#e5262f";
    to(g, 0.035, 0.006, "#aab", 0, 0.37, 0, [0, 0, -PI / 2], PI * 1.3);
    cy(g, 0.006, 0.006, 0.05, "#aab", 0, 0.315, 0, undefined, 8);
    for (const s of [-1, 1]) cy(g, 0.017, 0.017, 0.27, col, s * 0.115, 0.2, 0, [0, 0, s * 1.08], 10);
    cy(g, 0.014, 0.014, 0.46, col, 0, 0.055, 0, [0, 0, PI / 2], 10);
    return { g };
  },
  dome: (c) => {
    const g = new THREE.Group(); const col = c ?? "#e8ecf4";
    const h = new THREE.SphereGeometry(1, 28, 12, 0, PI * 2, 0, PI / 2); put(g, h, dbl(col), 0, 0.3, 0);
    cy(g, 1.04, 1.06, 0.3, "#8a93a0", 0, 0.15, 0, undefined, 28);
    for (let i = 0; i < 8; i++) to(g, 1.005, 0.012, "#5d6675", 0, 0.3, 0, [0, (i * PI) / 8, 0], PI);
    for (let i = 0; i < 10; i++) { const a = (i / 10) * PI * 2; bx(g, 0.14, 0.12, 0.02, glowMat("#fff6c0", 1.2), Math.sin(a) * 1.065, 0.16, Math.cos(a) * 1.065, [0, a, 0]); }
    return { g };
  },
  // Nov 21: a home game console (neutral grey/white box, disc slot, glowing light, vents) + one plain pad in front. No real console shape or logo.
  console: (c) => {
    const root = new THREE.Group(); const g = new THREE.Group(); g.rotation.set(0.5, -0.35, 0); root.add(g); const col = c ?? "#e6e9ef"; const dk = "#3a4050";
    rbx(g, 0.34, 0.075, 0.22, 0.02, col, -0.03, 0.075, -0.02);
    bx(g, 0.35, 0.02, 0.23, "#b9c0cc", -0.03, 0.01, -0.02);
    bx(g, 0.2, 0.008, 0.012, "#14161d", -0.03, 0.095, 0.094);                   // disc slot
    for (let i = 0; i < 4; i++) bx(g, 0.2, 0.004, 0.012, dk, -0.03, 0.118, -0.08 + i * 0.025);   // vents on top
    cy(g, 0.012, 0.012, 0.01, "#9aa3b5", -0.15, 0.1, 0.1, [PI / 2, 0, 0], 14);  // power button
    const led = bx(g, 0.05, 0.008, 0.008, glowMat("#38bdf8", 2.2), 0.07, 0.07, 0.1);
    // the pad: dark grey body so it contrasts, clear handles, two light sticks, four coloured buttons, a d-pad
    const o = new THREE.Group(); o.name = "pad"; o.position.set(0.12, 0.0, 0.2); o.rotation.y = -0.2; o.scale.setScalar(0.9); g.add(o);
    sp(o, 0.05, "#4b5163", 0, 0.03, 0, [1.35, 0.5, 0.85], 20);
    for (const s of [-1, 1]) { const h = sp(o, 0.034, "#2d313d", s * 0.068, 0.022, 0.034, [0.8, 0.62, 1.7], 14); h.rotation.y = s * 0.4; }
    for (const s of [-1, 1]) { cy(o, 0.014, 0.014, 0.016, "#d8dde8", s * 0.026, 0.062, 0.012, undefined, 14); }
    bx(o, 0.03, 0.012, 0.01, "#d8dde8", -0.05, 0.062, -0.018); bx(o, 0.01, 0.012, 0.03, "#d8dde8", -0.05, 0.062, -0.018);
    const bc = ["#22c55e", "#ef4444", "#3b82f6", "#facc15"]; [[0, 0.016], [0.016, 0], [-0.016, 0], [0, -0.016]].forEach((q, i) => cy(o, 0.009, 0.009, 0.012, bc[i], 0.052 + q[0], 0.062, -0.018 + q[1], undefined, 12));
    return { g: root, tick: (t) => { (led.material as THREE.MeshBasicMaterial).color.set("#38bdf8").multiplyScalar(1.4 + 0.9 * Math.sin(t * 3)); } };
  },
  // Nov 21: a white dimpled golf ball on a wooden tee
  golfball: (c) => {
    const g = new THREE.Group(); const col = c ?? "#fbfbfd"; const R = 0.05, y0 = 0.085;
    cone(g, 0.011, 0.045, "#e0a24a", 0, 0.0225, 0, [PI, 0, 0], 12);
    cy(g, 0.02, 0.014, 0.012, "#e0a24a", 0, 0.049, 0, undefined, 14);
    const b = new THREE.Group(); b.position.y = y0; g.add(b);
    sp(b, R, col, 0, 0, 0, undefined, 28);
    // flat, slightly darker dimple patches flush with the surface (no bumps): a few, spread over the front
    const N = 40, ga = PI * (3 - Math.sqrt(5)), zz = new THREE.Vector3(0, 0, 1), dm = toonMat("#cdd3de");
    for (let i = 0; i < N; i++) { const yy = 1 - (2 * (i + 0.5)) / N, rr = Math.sqrt(1 - yy * yy), th = i * ga;
      const n = new THREE.Vector3(Math.cos(th) * rr, yy, Math.sin(th) * rr); if (n.z < 0.05) continue;
      const m = new THREE.Mesh(new THREE.CircleGeometry(0.0058, 10), dm); m.position.copy(n).multiplyScalar(R * 1.003); m.quaternion.setFromUnitVectors(zz, n); b.add(m); }
    return { g, tick: (t) => { b.position.y = y0 + Math.sin(t * 2.2) * 0.003; } };
  },
  // Nov 21: a driver standing upright: steel shaft, black grip, chunky head
  golfclub: (c) => {
    const g = new THREE.Group(); const o = new THREE.Group(); o.rotation.z = 0.16; g.add(o); const head = c ?? "#2f6fdd";
    cy(o, 0.016, 0.016, 0.6, metalMat("#c9ced6", 0.3), 0, 0.38, 0, undefined, 12);
    cy(o, 0.026, 0.024, 0.2, "#17171c", 0, 0.7, 0, undefined, 14);
    cy(o, 0.02, 0.02, 0.06, "#aab3c0", 0, 0.09, 0, undefined, 12);
    sp(o, 0.068, head, 0.05, 0.05, 0, [1.4, 0.9, 1.2], 20);
    bx(o, 0.1, 0.012, 0.075, "#f4f4f6", 0.06, 0.092, 0);
    sp(o, 0.016, "#f4f4f6", 0.12, 0.05, 0.0, [0.4, 1.5, 1.5], 8);
    return { g, tick: (t) => { o.rotation.z = 0.16 + Math.sin(t * 1.8) * 0.05; } };
  },
  // Nov 21: a chunky brown racehorse standing side-on (head to +x): dark mane + tail, red saddle blanket, four legs with dark hooves
  horse: (c) => {
    const g = new THREE.Group(); const body = c ?? "#9a5a2c"; const dk = "#2a1a12";
    sp(g, 0.15, body, 0, 0.34, 0, [1.75, 0.95, 0.85], 24);                          // barrel
    sp(g, 0.1, body, -0.17, 0.35, 0, [1.0, 1.0, 0.95], 18);                         // rump
    for (const [x, z] of [[0.17, 0.06], [0.17, -0.06], [-0.19, 0.06], [-0.19, -0.06]]) {
      cy(g, 0.032, 0.024, 0.24, body, x, 0.15, z, undefined, 12);
      cy(g, 0.03, 0.03, 0.04, dk, x, 0.02, z, undefined, 12);                       // hoof
    }
    const nk = new THREE.Group(); nk.position.set(0.2, 0.42, 0); g.add(nk);
    cy(nk, 0.065, 0.1, 0.3, body, 0.07, 0.13, 0, [0, 0, -0.62], 14);               // neck leaning forward
    const hd = new THREE.Group(); hd.position.set(0.16, 0.27, 0); hd.rotation.z = -0.55; nk.add(hd);
    sp(hd, 0.07, body, 0.03, 0, 0, [1.55, 0.85, 0.85], 18);                         // long head
    sp(hd, 0.04, "#d9b99a", 0.12, -0.012, 0, [1.0, 0.9, 0.9], 14);                  // pale muzzle
    for (const z of [-0.035, 0.035]) cone(hd, 0.022, 0.07, body, -0.02, 0.085, z, undefined, 10);   // ears
    for (const z of [-1, 1]) { sp(hd, 0.017, "#ffffff", 0.05, 0.02, z * 0.055, undefined, 10); sp(hd, 0.009, "#111111", 0.057, 0.02, z * 0.066, undefined, 8); }
    for (let i = 0; i < 6; i++) { const sx = -0.1 + i * 0.045; bx(nk, 0.045, 0.085, 0.034, dk, 0.07 + Math.sin(0.62) * sx - Math.cos(0.62) * 0.085, 0.13 + Math.cos(0.62) * sx + Math.sin(0.62) * 0.085, 0, [0, 0, -0.62]); }   // mane along the back of the neck
    bx(nk, 0.05, 0.06, 0.034, dk, 0.2, 0.33, 0, [0, 0, -0.4]);                       // forelock
    bx(g, 0.2, 0.025, 0.2, "#d63a3a", 0.0, 0.47, 0);                                 // saddle blanket
    rbx(g, 0.13, 0.05, 0.17, 0.02, "#5a2d12", 0.0, 0.5, 0);                          // saddle
    const tail = new THREE.Group(); tail.position.set(-0.25, 0.42, 0); g.add(tail);
    cy(tail, 0.045, 0.02, 0.34, dk, -0.05, -0.14, 0, [0, 0, 0.3], 10);
    sp(tail, 0.04, dk, -0.1, -0.3, 0, [0.8, 1.7, 0.8], 10);
    return { g, tick: (t) => { tail.rotation.z = Math.sin(t * 3) * 0.18; nk.rotation.z = Math.sin(t * 1.6) * 0.04; g.position.y = Math.abs(Math.sin(t * 1.6)) * 0.004; } };
  },
  // Nov 21: an acoustic guitar standing upright, front to camera: orange-brown body (two bouts), black sound hole with a ring, bridge, long neck with frets, head with tuners, six strings
  guitar: (c) => {
    const g = new THREE.Group(); const o = new THREE.Group(); o.rotation.z = 0.14; o.position.y = 0.0; g.add(o);
    const wood = c ?? "#e08a2c", rim = "#7a3e14", dark = "#2a1a10";
    const R90: V3 = [PI / 2, 0, 0];
    cy(o, 0.185, 0.185, 0.1, rim, 0, 0.2, -0.003, R90, 32);                         // dark side wall (a touch thicker than the top)
    cy(o, 0.135, 0.135, 0.1, rim, 0, 0.44, -0.003, R90, 28);
    bx(o, 0.19, 0.12, 0.1, rim, 0, 0.32, -0.003);
    cy(o, 0.17, 0.17, 0.1, wood, 0, 0.2, 0.004, R90, 32);                           // lower bout (front face)
    cy(o, 0.122, 0.122, 0.1, wood, 0, 0.44, 0.004, R90, 28);                        // upper bout
    bx(o, 0.17, 0.13, 0.1, wood, 0, 0.32, 0.004);                                   // waist fill
    cy(o, 0.058, 0.058, 0.012, "#17100c", 0, 0.34, 0.056, R90, 24);                 // sound hole
    to(o, 0.062, 0.011, "#4a2a10", 0, 0.34, 0.058);                                 // rosette ring
    bx(o, 0.15, 0.04, 0.02, dark, 0, 0.1, 0.06);                                    // bridge
    bx(o, 0.11, 0.012, 0.024, "#f4efe0", 0, 0.118, 0.062);                          // bridge saddle
    bx(o, 0.052, 0.62, 0.03, "#6b3d1a", 0, 0.78, 0.0);                              // neck
    bx(o, 0.045, 0.6, 0.016, dark, 0, 0.78, 0.022);                                 // fretboard
    for (let i = 0; i < 7; i++) bx(o, 0.048, 0.006, 0.018, "#d8dde8", 0, 0.52 + i * 0.085, 0.03);   // frets
    sp(o, 0.011, "#f4efe0", 0.0, 0.58, 0.032, [1, 1, 0.6], 10);                     // fret dots
    sp(o, 0.011, "#f4efe0", 0.0, 0.75, 0.032, [1, 1, 0.6], 10);
    rbx(o, 0.085, 0.16, 0.03, 0.02, "#4a2a12", 0, 1.17, 0.0);                       // head
    for (const s of [-1, 1]) for (let i = 0; i < 3; i++) cy(o, 0.014, 0.014, 0.05, "#d8dde8", s * 0.062, 1.12 + i * 0.045, 0.0, [0, 0, PI / 2], 10);   // tuners
    const str = toonMat("#f4f4f8");
    for (let i = 0; i < 6; i++) put(o, new THREE.CylinderGeometry(0.0018, 0.0018, 1.0, 6), str, -0.0185 + i * 0.0074, 0.64, 0.038, [0, 0, 0], [1, 1, 1], false);   // strings
    return { g, tick: (t) => { o.rotation.z = 0.14 + Math.sin(t * 1.6) * 0.05; } };
  },
  // Nov 21: a small roller coaster: red track on a lift hill, a full loop, white rails, support columns, a yellow two-seat car rolling along the track
  rollercoaster: (c) => {
    const g = new THREE.Group(); const o = new THREE.Group(); o.position.x = -0.08; g.add(o); const col = c ?? "#e53a3a";
    const pts: THREE.Vector3[] = [];
    const add = (x: number, y: number, z: number) => pts.push(new THREE.Vector3(x, y, z));
    add(-0.95, 0.1, 0); add(-0.75, 0.12, 0); add(-0.55, 0.35, 0); add(-0.4, 0.7, 0); add(-0.3, 0.88, 0); add(-0.18, 0.7, 0); add(-0.08, 0.35, 0); add(0.1, 0.14, -0.08); add(0.3, 0.11, -0.08);
    const LX = 0.52, LY = 0.4, LR = 0.3;
    for (let i = 0; i <= 12; i++) { const th = -PI / 2 + (i / 12) * PI * 2; add(LX + LR * Math.cos(th), LY + LR * Math.sin(th), -0.08 + 0.16 * (i / 12)); }
    add(0.78, 0.12, 0.08); add(0.95, 0.1, 0.08); add(1.12, 0.1, 0.08);
    const curve = new THREE.CatmullRomCurve3(pts, false, "catmullrom", 0.5);
    put(o, new THREE.TubeGeometry(curve, 220, 0.026, 8, false), col, 0, 0, 0, [0, 0, 0], [1, 1, 1], true);               // spine
    const rail = toonMat("#f4f6fb");
    for (const dz of [-0.04, 0.04]) {
      const cv = new THREE.CatmullRomCurve3(pts.map((p) => new THREE.Vector3(p.x, p.y + 0.03, p.z + dz)), false, "catmullrom", 0.5);
      put(o, new THREE.TubeGeometry(cv, 220, 0.011, 6, false), rail, 0, 0, 0, [0, 0, 0], [1, 1, 1], false);
    }
    for (let i = 0; i <= 40; i++) {       // supports under the hill (and the lead-in), with a cross brace
      const t = 0.02 + (i / 40) * 0.2; const p = curve.getPoint(t);
      if (i % 3 === 0 && p.y > 0.2) { cy(o, 0.014, 0.014, p.y - 0.03, "#8a93a8", p.x, (p.y - 0.03) / 2, p.z, undefined, 8); bx(o, 0.07, 0.014, 0.014, "#8a93a8", p.x, p.y * 0.5, p.z); }
    }
    for (const dx of [-0.13, 0.13]) cy(o, 0.014, 0.014, LY - LR + 0.01, "#8a93a8", LX + dx, (LY - LR) / 2, 0, undefined, 8);   // under the loop
    bx(o, 1.3, 0.025, 0.12, "#6c748a", 0.08, 0.0125, 0.0);                                                                    // ground base
    cy(o, 0.008, 0.008, 0.2, "#d8dde8", -0.3, 1.0, 0, undefined, 6); bx(o, 0.11, 0.07, 0.01, "#ffcc29", -0.25, 1.05, 0);       // flag on the hill top
    const mk = () => {
      const car = new THREE.Group(); o.add(car);
      rbx(car, 0.17, 0.08, 0.11, 0.02, "#ffcc29", 0, 0.0, 0);
      bx(car, 0.04, 0.06, 0.12, "#e53a3a", 0.065, 0.0, 0);
      sp(car, 0.032, "#f2c9a0", -0.03, 0.075, 0, undefined, 12); sp(car, 0.032, "#f2c9a0", 0.03, 0.075, 0, undefined, 12);
      cy(car, 0.012, 0.012, 0.12, "#4b5163", 0.0, 0.03, 0.0, [PI / 2, 0, 0], 8);                                              // lap bar
      return car;
    };
    const cars = [mk(), mk()];
    const place = (car: THREE.Group, t: number) => {
      const u = Math.min(0.995, Math.max(0.005, t)); const p = curve.getPoint(u), tg = curve.getTangent(u);
      car.position.set(p.x, p.y + 0.085, p.z); car.rotation.set(0, 0, Math.atan2(tg.y, tg.x));
    };
    return { g, tick: (t) => { const u = 0.5 - 0.5 * Math.cos(t * 0.7); place(cars[0], 0.03 + u * 0.94); place(cars[1], 0.03 + u * 0.94 - 0.05); } };
  },
  // Nov 21: a foam cup of instant noodles: wide red-and-white cup, peeled-back lid flap, wavy yellow noodles, chopsticks, steam wisps that drift up
  noodlecup: (c) => {
    const g = new THREE.Group(); const col = c ?? "#e53a3a";
    cy(g, 0.17, 0.115, 0.26, "#f7f2e4", 0, 0.13, 0);                                   // cup body (white foam)
    cy(g, 0.1735, 0.1185, 0.11, col, 0, 0.13, 0);                                      // red band
    cy(g, 0.1745, 0.1745, 0.025, "#ffffff", 0, 0.267, 0);                              // rim
    cy(g, 0.15, 0.15, 0.02, "#ffcc29", 0, 0.255, 0);                                   // noodle mass
    for (let i = 0; i < 6; i++) { const a = i * 1.05; to(g, 0.045, 0.014, "#ffd54a", Math.cos(a) * 0.075, 0.28 + (i % 2) * 0.012, Math.sin(a) * 0.075, [PI / 2, 0, a]); }
    to(g, 0.06, 0.015, "#f2b81c", 0, 0.3, 0, [PI / 2, 0, 0.4]);
    const lid = new THREE.Group(); lid.position.set(0, 0.275, -0.17); lid.rotation.x = -1.25; g.add(lid);   // lid peeled back and standing up
    cy(lid, 0.172, 0.172, 0.012, "#e53a3a", 0, 0, 0.17, [0, 0, 0], 28); cy(lid, 0.1, 0.1, 0.014, "#ffffff", 0, 0.004, 0.17, [0, 0, 0], 24); bx(lid, 0.1, 0.014, 0.05, "#e53a3a", 0, 0.01, 0.33);
    for (const s of [-1, 1]) cy(g, 0.009, 0.009, 0.34, "#e0a96a", s * 0.04 + 0.04, 0.4, 0.04, [0.2, 0, -0.35 * s + 0.3], 8);   // chopsticks
    const wisps: THREE.Mesh[] = [];
    for (let i = 0; i < 3; i++) wisps.push(to(g, 0.05, 0.012, "#eaf6ff", -0.07 + i * 0.07, 0.45 + i * 0.03, 0.12, [0, 0, 0], PI * 1.5));
    return { g, tick: (t) => { wisps.forEach((w, i) => { const u = (t * 0.5 + i / 3) % 1; w.position.y = 0.36 + u * 0.22; w.scale.setScalar(0.7 + 0.5 * u); w.rotation.z = Math.sin(t * 2 + i) * 0.4; }); } };
  },
  // Nov 21: a chunky 2x4 toy brick (plain, no logo): red, eight round studs, a blue 2x2 brick on top and a small yellow brick beside it
  legobrick: (c) => {
    const g = new THREE.Group(); const col = c ?? "#e53a3a";
    const brick = (o: THREE.Group, nx: number, nz: number, m: string, x: number, y: number, z: number) => {
      const W = nx * 0.16, D = nz * 0.16, H = 0.19;
      bx(o, W, H, D, m, x, y + H / 2, z);
      for (let i = 0; i < nx; i++) for (let j = 0; j < nz; j++) cy(o, 0.045, 0.045, 0.05, m, x + (i - (nx - 1) / 2) * 0.16, y + H + 0.025, z + (j - (nz - 1) / 2) * 0.16, undefined, 18);
    };
    const main = new THREE.Group(); g.add(main);
    brick(main, 4, 2, col, 0, 0, 0);
    const top = new THREE.Group(); top.position.set(0.12, 0.19, 0); main.add(top); brick(top, 2, 2, "#2f6fe0", 0, 0, 0);
    const y = new THREE.Group(); y.position.set(-0.55, 0, 0.05); y.rotation.y = 0.5; g.add(y); brick(y, 2, 1, "#ffcc29", 0, 0, 0);
    main.rotation.y = -0.25;
    return { g, tick: (t) => { top.position.y = 0.19 + Math.max(0, Math.sin(t * 2)) * 0.02; } };
  },
  // Nov 21: a small Eiffel Tower built from stacked brick blocks: four legs on a base, arch beams, three platforms, narrowing shaft, spire
  eiffeltower: (c) => {
    const g = new THREE.Group(); const o = new THREE.Group(); g.add(o); const A = c ?? "#c9824a", B2 = "#e9a95f";
    bx(o, 0.62, 0.05, 0.62, "#8a93a8", 0, 0.025, 0);
    const lvl = (y: number, w: number, h: number, i: number) => bx(o, w, h, w, i % 2 ? B2 : A, 0, y + h / 2, 0);
    for (const sx of [-1, 1]) for (const sz of [-1, 1]) { bx(o, 0.1, 0.1, 0.1, A, sx * 0.22, 0.1, sz * 0.22); bx(o, 0.09, 0.1, 0.09, B2, sx * 0.19, 0.2, sz * 0.19); bx(o, 0.08, 0.1, 0.08, A, sx * 0.16, 0.3, sz * 0.16); }
    for (const s of [-1, 1]) { bx(o, 0.5, 0.045, 0.08, B2, 0, 0.255, s * 0.2); bx(o, 0.08, 0.045, 0.5, B2, s * 0.2, 0.255, 0); }
    bx(o, 0.42, 0.05, 0.42, "#e53a3a", 0, 0.385, 0);
    lvl(0.41, 0.2, 0.13, 0); lvl(0.54, 0.17, 0.12, 1);
    bx(o, 0.28, 0.04, 0.28, "#e53a3a", 0, 0.68, 0);
    lvl(0.7, 0.13, 0.12, 0); lvl(0.82, 0.1, 0.1, 1); lvl(0.92, 0.08, 0.1, 0);
    bx(o, 0.17, 0.035, 0.17, "#e53a3a", 0, 1.03, 0);
    lvl(1.05, 0.05, 0.08, 1); cone(o, 0.025, 0.2, "#d8dde8", 0, 1.23, 0, undefined, 8);
    return { g, tick: (t) => { o.rotation.y = Math.sin(t * 0.8) * 0.25; } };
  },
  // Nov 21: an ice pop on a wooden stick: rounded two-tone body (orange over red, with a lighter shine stripe), pale wood stick, a drip, tilted a little
  icepop: (c) => {
    const g = new THREE.Group(); const o = new THREE.Group(); o.rotation.z = 0.12; g.add(o); const top = c ?? "#ff9a2e";
    bx(o, 0.05, 0.28, 0.025, "#e8c48a", 0, 0.14, 0);                                   // stick
    rbx(o, 0.26, 0.42, 0.1, 0.09, "#e5262f", 0, 0.5, 0);                               // body (red)
    rbx(o, 0.26, 0.2, 0.104, 0.09, top, 0, 0.62, 0);                                   // orange top half
    bx(o, 0.255, 0.04, 0.106, "#ffd23a", 0, 0.535, 0);                                 // yellow band where the colours meet
    bx(o, 0.035, 0.26, 0.108, "#ffffff", -0.07, 0.5, 0);                               // shine stripe
    sp(o, 0.032, "#e5262f", 0.05, 0.255, 0.0, [1, 1.5, 0.8], 10);                      // drip
    return { g, tick: (t) => { o.rotation.z = 0.12 + Math.sin(t * 2.4) * 0.05; } };
  },
  // Nov 28: a wooden Y-shaped slingshot planted in a small stump, two rubber bands pulling back to a leather pouch with a grey stone; the band stretches and snaps forward
  slingshot: (c) => {
    const g = new THREE.Group(); const wood = c ?? "#a8672f", dark = "#7a4620";
    cy(g, 0.12, 0.14, 0.06, "#8a5a32", 0, 0.03, 0, undefined, 14);                                                   // stump
    cy(g, 0.034, 0.042, 0.3, wood, 0, 0.21, 0, [0, 0, 0], 10);                                                       // stem
    for (const s of [-1, 1]) {
      cy(g, 0.03, 0.036, 0.26, wood, s * 0.06, 0.48, 0, [0, 0, -s * 0.45], 10);                                     // fork arms
      sp(g, 0.034, dark, s * 0.113, 0.6, 0, undefined, 10);                                                          // arm tips
    }
    const tipL = new THREE.Vector3(-0.113, 0.6, 0), tipR = new THREE.Vector3(0.113, 0.6, 0);
    const bands = [tipL, tipR].map((tip) => { const b = new THREE.Group(); b.position.copy(tip); g.add(b); cy(b, 0.011, 0.011, 1, "#c8382c", 0, 0, 0.5, [PI / 2, 0, 0], 8); return b; });
    const pouch = new THREE.Group(); g.add(pouch);
    bx(pouch, 0.1, 0.07, 0.025, "#6b3a1e", 0, 0, 0); sp(pouch, 0.04, "#9aa0ac", 0, 0, 0.03, undefined, 12);
    const z = new THREE.Vector3(0, 0, 1);
    const set = (back: number) => {
      pouch.position.set(0, 0.6 - back * 0.25, -back);
      for (const b of bands) { const d = pouch.position.clone().sub(b.position); const L = d.length(); b.quaternion.setFromUnitVectors(z, d.normalize()); b.scale.set(1, 1, L); }
    };
    set(0.18);
    return { g, tick: (t) => { const u = (t * 0.6) % 1; set(u < 0.8 ? 0.04 + 0.2 * (u / 0.8) : 0.24 - 0.2 * Math.min(1, (u - 0.8) / 0.08)); } };
  },
  // Nov 28: a generic round yellow-orange cartoon bird (no copied character art): plump body, small wings, white eyes with two small separate brows, small orange-red beak, tiny tail; hops and squashes
  angrybird: (c) => {
    const g = new THREE.Group(); const o = new THREE.Group(); o.position.y = 0.17; g.add(o); const body = c ?? "#ffb52e";
    sp(o, 0.17, body, 0, 0, 0, [1, 0.96, 1], 26);                                                                     // body
    for (const s of [-1, 1]) {
      sp(o, 0.045, "#ffffff", s * 0.06, 0.05, 0.14, [1, 1.1, 0.5], 14);                                               // eye white
      sp(o, 0.018, "#151018", s * 0.054, 0.045, 0.162, undefined, 10);                                                // pupil
      bx(o, 0.055, 0.016, 0.02, "#7a4a12", s * 0.06, 0.112, 0.15, [0, 0, s * 0.18]);                                   // small brow
      sp(o, 0.06, "#e89a1c", s * 0.16, -0.02, 0, [0.5, 1, 1.3], 14);                                                   // wing
    }
    cone(o, 0.03, 0.07, "#e8590c", 0, -0.02, 0.19, [PI / 2, 0, 0], 12);                                                // beak
    cone(o, 0.03, 0.07, "#e89a1c", 0, -0.03, -0.18, [-PI / 2, 0, 0], 8);                                               // tiny tail
    return { g, tick: (t) => { const u = Math.abs(Math.sin(t * 2.6)); g.position.y = u * 0.07; o.scale.set(1 + (1 - u) * 0.05, 1 - (1 - u) * 0.07, 1 + (1 - u) * 0.05); o.rotation.y = Math.sin(t * 1.2) * 0.25; } };
  },
  // Nov 28: a round green cartoon pig face (generic): fat green ball, flat lighter snout with two nostrils, small floppy ears, big eyes, tiny brow; snorts and bobs
  greenpig: (c) => {
    const g = new THREE.Group(); const o = new THREE.Group(); o.position.y = 0.18; g.add(o); const grn = c ?? "#7ac943";
    sp(o, 0.18, grn, 0, 0, 0, [1.05, 0.95, 1], 26);                                                                   // head
    const snout = new THREE.Group(); snout.position.set(0, -0.025, 0.17); o.add(snout);
    cy(snout, 0.07, 0.07, 0.07, "#a5e063", 0, 0, 0, [PI / 2, 0, 0], 18);                                              // snout
    for (const s of [-1, 1]) cy(snout, 0.014, 0.014, 0.03, "#3f7a1f", s * 0.026, 0, 0.03, [PI / 2, 0, 0], 8);           // nostrils
    for (const s of [-1, 1]) {
      sp(o, 0.045, "#ffffff", s * 0.065, 0.06, 0.15, [1, 1.1, 0.5], 14);                                              // eye white
      sp(o, 0.018, "#151018", s * 0.06, 0.058, 0.172, undefined, 10);                                                 // pupil
      cone(o, 0.05, 0.085, "#5fae2c", s * 0.13, 0.15, 0.0, [0.2, 0, -s * 0.7], 10);                                    // ear
    }
    bx(o, 0.07, 0.016, 0.02, "#2f6a14", -0.06, 0.12, 0.165, [0, 0, -0.25]); bx(o, 0.07, 0.016, 0.02, "#2f6a14", 0.06, 0.12, 0.165, [0, 0, 0.25]);   // small brows
    return { g, tick: (t) => { o.position.y = 0.18 + Math.sin(t * 2.2) * 0.012; snout.scale.set(1 + Math.max(0, Math.sin(t * 4)) * 0.1, 1 + Math.max(0, Math.sin(t * 4)) * 0.1, 1); o.rotation.z = Math.sin(t * 1.3) * 0.06; } };
  },
  // Nov 28: a black ice hockey puck: thick black disc, lighter grey rim band and top face, a second puck leaning against it; the front one slowly spins
  puck: (c) => {
    const g = new THREE.Group(); const o = new THREE.Group(); g.add(o); const blk = c ?? "#1b1b22";
    cy(o, 0.11, 0.11, 0.06, blk, 0, 0.03, 0, [0, 0, 0], 28);                                                          // puck
    cy(o, 0.112, 0.112, 0.016, "#3b3f4c", 0, 0.03, 0, [0, 0, 0], 28);                                                 // rim band
    cy(o, 0.075, 0.075, 0.004, "#2c303b", 0, 0.062, 0, [0, 0, 0], 24);                                                // top face
    const p2 = new THREE.Group(); p2.position.set(0.17, 0.12, -0.05); p2.rotation.set(0, 0.4, -1.1); g.add(p2);        // second puck, tipped on its side
    cy(p2, 0.11, 0.11, 0.06, blk, 0, 0, 0, [0, 0, 0], 28); cy(p2, 0.112, 0.112, 0.016, "#3b3f4c", 0, 0, 0, [0, 0, 0], 28);
    return { g, tick: (t) => { o.rotation.y = t * 0.8; } };
  },
  // Nov 28: a plain hockey stick standing at a lean: long wooden shaft, white tape grip near the top, angled blade with white tape, a little sway
  hockeystick: (c) => {
    const g = new THREE.Group(); const o = new THREE.Group(); o.rotation.z = -0.2; g.add(o); const wood = c ?? "#d9a441";
    bx(o, 0.045, 0.95, 0.032, wood, 0, 0.5, 0);                                                                       // shaft
    bx(o, 0.05, 0.2, 0.038, "#f4f4f4", 0, 0.88, 0);                                                                   // grip tape
    bx(o, 0.3, 0.1, 0.034, wood, 0.13, 0.05, 0);                                                                      // blade
    bx(o, 0.22, 0.08, 0.04, "#f4f4f4", 0.15, 0.05, 0);                                                                // blade tape
    bx(o, 0.052, 0.04, 0.036, "#1b1b22", 0, 1.0, 0);                                                                  // butt end
    return { g, tick: (t) => { o.rotation.z = -0.2 + Math.sin(t * 1.6) * 0.03; } };
  },
  // Nov 28: a big 40 oz insulated tumbler (generic, no logo or text): tall pastel body narrowing toward the base, chunky side handle, flat lid with a straw and a steel rim; the whole cup wobbles a touch and the straw bobs
  tumbler: (c) => {
    const g = new THREE.Group(); const o = new THREE.Group(); g.add(o);
    const col = c ?? "#3fcf9e", dark = "#22906c", steel = "#cfd5de";
    cy(o, 0.225, 0.145, 0.9, col, 0, 0.45, 0, undefined, 28);                                                           // tapered body
    cy(o, 0.17, 0.155, 0.03, dark, 0, 0.03, 0, undefined, 24);                                                          // base ring
    bx(o, 0.03, 0.5, 0.012, "#c8fbe6", -0.15, 0.5, 0.17, [0, 0.55, -0.07]);                                              // shine
    to(o, 0.218, 0.017, steel, 0, 0.885, 0, [PI / 2, 0, 0]);                                                             // steel rim
    cy(o, 0.2, 0.208, 0.05, "#f4f6f8", 0, 0.915, 0, undefined, 28);                                                     // flat lid
    cy(o, 0.06, 0.06, 0.012, "#2a2c36", 0.08, 0.945, 0.03, undefined, 14);                                              // sip hole
    const hd = new THREE.Group(); hd.position.set(0.27, 0.55, 0); o.add(hd);
    to(hd, 0.17, 0.045, col, 0, 0, 0, [0, 0, 0], PI * 1.05);                                                             // chunky handle arc
    hd.rotation.z = -PI * 0.525;
    const straw = new THREE.Group(); straw.position.set(-0.07, 0.94, -0.02); o.add(straw);
    cy(straw, 0.026, 0.026, 0.46, "#ff6fa3", 0, 0.23, 0, undefined, 10);                                               // straw
    cy(straw, 0.03, 0.03, 0.05, "#ffd1e3", 0, 0.46, 0, undefined, 10);                                                 // straw tip
    straw.rotation.z = 0.12;
    return { g, tick: (t) => {
      o.rotation.z = Math.sin(t * 2.1) * 0.025; o.rotation.x = Math.sin(t * 1.7 + 1) * 0.015;
      straw.rotation.z = 0.12 + Math.sin(t * 3.2) * 0.05;
    } };
  },
  // Nov 28: a generic 3x3 twisting puzzle cube (no logo, no text): 27 black cubies with small gaps, bright stickers (white yellow red orange blue green) in a scrambled pattern, tilted to show three faces; the top layer slowly twists a quarter turn at a time
  puzzlecube: (c) => {
    const g = new THREE.Group(); const o = new THREE.Group(); o.position.set(0, 0.5, 0); o.rotation.set(0.5, -0.62, 0); g.add(o);
    const top = new THREE.Group(); o.add(top);
    const cols = ["#f4f4f4", "#ffd400", "#e5262b", "#ff7a1a", "#1769e0", "#18b04a"];
    const S = 0.3, st = 0.245, h = S / 2;
    const faces: { n: V3; r: V3 }[] = [
      { n: [1, 0, 0], r: [0, PI / 2, 0] }, { n: [-1, 0, 0], r: [0, PI / 2, 0] },
      { n: [0, 1, 0], r: [PI / 2, 0, 0] }, { n: [0, -1, 0], r: [PI / 2, 0, 0] },
      { n: [0, 0, 1], r: [0, 0, 0] }, { n: [0, 0, -1], r: [0, 0, 0] },
    ];
    for (let i = -1; i <= 1; i++) for (let j = -1; j <= 1; j++) for (let k = -1; k <= 1; k++) {
      if (i === 0 && j === 0 && k === 0) continue;
      const par = j === 1 ? top : o;
      const cb = new THREE.Group(); cb.position.set(i * S, j * S, k * S); par.add(cb);
      bx(cb, S * 0.96, S * 0.96, S * 0.96, "#17171d", 0, 0, 0);
      faces.forEach((f, fi) => {
        if ((f.n[0] && f.n[0] !== i) || (f.n[1] && f.n[1] !== j) || (f.n[2] && f.n[2] !== k)) return;
        const ci = (fi * 2 + (i + 1) * 3 + (j + 1) * 5 + (k + 1) * 7 + i * j + j * k * 2) % 6;
        const col = cols[(ci + 6) % 6];
        put(cb, new THREE.BoxGeometry(st, st, 0.014), col, f.n[0] * (h + 0.003), f.n[1] * (h + 0.003), f.n[2] * (h + 0.003), f.r, [1, 1, 1], false);
      });
    }
    return { g, tick: (t) => {
      const u = t * 0.45, n = Math.floor(u), f = u - n, e = f * f * (3 - 2 * f);
      top.rotation.y = (n + e) * PI / 2;
    } };
  },
  // Nov 28: a Slinky-style coil spring toy (generic): ~20 silver / blue-grey rings in an arch walking from a top step to the floor; the arch breathes and the coils ripple
  slinky: (c) => {
    const g = new THREE.Group(); const N = 20, A = 0.46, R = 0.12;
    const step = "#c8a46a", stepTop = "#e2c88f";
    bx(g, 0.9, 0.27, 0.4, step, -0.98, 0.135, 0); bx(g, 0.9, 0.03, 0.4, stepTop, -0.98, 0.285, 0);                      // top step
    bx(g, 1.2, 0.02, 0.4, step, 0.2, 0.01, 0);                                                                          // floor strip
    const arch = new THREE.Group(); arch.position.set(0, 0.255, 0); arch.rotation.z = -0.3; g.add(arch);
    const rings: THREE.Group[] = [];
    for (let i = 0; i < N; i++) {
      const rg = new THREE.Group(); arch.add(rg);
      to(rg, R, 0.014, i % 2 ? "#aebbd2" : "#d4d9e2", 0, 0, 0, [0, PI / 2, 0]);
      rings.push(rg);
    }
    const set = (t: number) => {
      const k = 1 + Math.sin(t * 2.2) * 0.04;
      for (let i = 0; i < N; i++) {
        const u = i / (N - 1), th = PI * (1 - u) + Math.sin(t * 2.2 + i * 0.5) * 0.015;
        rings[i].position.set(Math.cos(th) * A * k, Math.sin(th) * A * k * 1.05, 0);
        rings[i].rotation.z = th - PI / 2;
      }
      arch.rotation.z = -0.3 + Math.sin(t * 1.1) * 0.02;
    };
    set(0);
    return { g, tick: set };
  },
  // Nov 28: a generic chunky toy water blaster (no product design or logo): lime body, big blue water tank on top, yellow barrel with orange nozzle, orange pump grip under the barrel and trigger handle; a short arc of water drops flies from the nozzle
  watergun: (c) => {
    const g = new THREE.Group(); const o = new THREE.Group(); o.position.set(-0.5, 0, 0); g.add(o);
    const lime = c ?? "#7be31a", org = "#ff8a1f", yel = "#ffd21f", blue = "#4fc3ff";
    bx(o, 0.62, 0.15, 0.17, lime, 0, 0.3, 0);                                                                           // main body
    bx(o, 0.14, 0.2, 0.17, lime, -0.34, 0.31, 0);                                                                       // rear block
    cy(o, 0.125, 0.125, 0.5, blue, -0.02, 0.5, 0, [0, 0, PI / 2], 24);                                                  // water tank
    sp(o, 0.125, blue, -0.27, 0.5, 0, [0.6, 1, 1], 20); sp(o, 0.125, blue, 0.23, 0.5, 0, [0.6, 1, 1], 20);              // tank ends
    bx(o, 0.34, 0.035, 0.012, "#d6f3ff", -0.02, 0.56, 0.12);                                                            // tank shine
    cy(o, 0.05, 0.05, 0.05, yel, 0.0, 0.635, 0, undefined, 14);                                                         // fill cap
    cy(o, 0.04, 0.04, 0.42, yel, 0.5, 0.31, 0, [0, 0, PI / 2], 16);                                                     // barrel
    cy(o, 0.055, 0.048, 0.07, org, 0.74, 0.31, 0, [0, 0, PI / 2], 16);                                                  // nozzle
    cy(o, 0.014, 0.014, 0.3, "#b8bcc8", 0.42, 0.2, 0, [0, 0, PI / 2], 8);                                               // pump rod
    const pump = new THREE.Group(); pump.position.set(0.42, 0.17, 0); o.add(pump);
    cy(pump, 0.075, 0.075, 0.24, org, 0, 0, 0, [0, 0, PI / 2], 18);                                                     // pump grip
    for (const x of [-0.07, 0, 0.07]) to(pump, 0.077, 0.01, "#c4620f", x, 0, 0, [0, PI / 2, 0]);                        // grip ridges
    bx(o, 0.1, 0.26, 0.11, org, -0.27, 0.11, 0, [0, 0, 0.18]);                                                          // handle
    bx(o, 0.02, 0.09, 0.05, "#2b2b36", -0.18, 0.2, 0);                                                                  // trigger
    const drops: THREE.Mesh[] = [];
    for (let i = 0; i < 7; i++) drops.push(sp(o, 0.045, "#5ec8ff", 0, 0, 0, undefined, 10));
    return { g, tick: (t) => {
      pump.position.x = 0.42 + Math.sin(t * 3) * 0.05;
      for (let i = 0; i < drops.length; i++) {
        const u = (t * 0.9 + i / drops.length) % 1;
        drops[i].position.set(0.8 + u * 0.55, 0.31 - u * u * 0.2 + u * 0.03, 0);
        const sc = 0.5 + u * 0.7; drops[i].scale.set(sc * 1.3, sc, sc);
      }
    } };
  },
  // Dec 5 (v3): bubble wrap: a fat cyan ROLL lying across the back with a sheet unrolled down in front, 5x4 big round domed bubbles in a grid, a white shine dot on each, two bubbles pop (flatten) in turn
  bubblewrap: (c) => {
    const g = new THREE.Group(); const o = new THREE.Group(); g.add(o); o.rotation.y = -0.35; const col = c ?? "#18bff0", film = "#2fc4f2", shine = "#ffffff";
    const roll = new THREE.Group(); roll.position.set(0, 0.25, -0.3); o.add(roll);
    cy(roll, 0.25, 0.25, 0.9, col, 0, 0, 0, [0, 0, PI / 2], 28);
    cy(roll, 0.1, 0.1, 0.94, "#c6f4ff", 0, 0, 0, [0, 0, PI / 2], 16);                                     // hollow-looking core
    for (const x of [-0.46, 0.46]) { to(roll, 0.25, 0.02, film, x, 0, 0, [0, PI / 2, 0]); to(roll, 0.17, 0.014, "#2bb8e6", x, 0, 0, [0, PI / 2, 0]); }
    for (let i = 0; i < 6; i++) { const a = i / 6 * PI * 2 + 0.3; sp(roll, 0.05, film, -0.3 + (i % 3) * 0.3, Math.sin(a) * 0.27, Math.cos(a) * 0.27, [1, 1, 0.5], 10); }
    const sheet = new THREE.Group(); sheet.position.set(0, 0.34, -0.1); sheet.rotation.x = 0.32; o.add(sheet);
    bx(sheet, 0.98, 0.025, 0.86, col, 0, 0, 0.42);
    const bub: THREE.Mesh[] = [], hi: THREE.Mesh[] = [];
    for (let r = 0; r < 4; r++) for (let k = 0; k < 5; k++) {
      const x = -0.38 + k * 0.19, z = 0.12 + r * 0.2;
      bub.push(sp(sheet, 0.085, film, x, 0.045, z, [1, 0.7, 1], 14));
      hi.push(sp(sheet, 0.026, shine, x - 0.03, 0.1, z - 0.03, [1, 0.6, 1], 8));
    }
    const p1 = 7, p2 = 16;
    return { g, tick: (t) => {
      for (const [bi, ph] of [[p1, 0], [p2, 0.5]] as [number, number][]) {
        const u = (t * 0.7 + ph) % 1, k = Math.min(1, u / 0.35);                                           // squash fast, then reinflate
        const f = u < 0.35 ? 1 - k * 0.8 : 0.2 + (u - 0.35) / 0.65 * 0.8;
        bub[bi].scale.set(1 + (1 - f) * 0.15, 0.7 * f, 1 + (1 - f) * 0.15); hi[bi].visible = f > 0.5;
      }
    } };
  },
  // Dec 5 (v3): a plastic flying disc: bright orange-red saucer with a raised chunky rim, two white ring lines on top and a small raised centre; tilted and spinning
  frisbee: (c) => {
    const g = new THREE.Group(); const o = new THREE.Group(); g.add(o); o.position.y = 0.45; const col = c ?? "#ff5a1f";
    const tilt = new THREE.Group(); o.add(tilt); tilt.rotation.x = 0.35;
    const spin = new THREE.Group(); tilt.add(spin);
    cy(spin, 0.42, 0.34, 0.07, col, 0, 0, 0, undefined, 40);                                              // saucer
    sp(spin, 0.3, col, 0, 0.03, 0, [1, 0.25, 1], 30);                                                     // gentle dome on top
    to(spin, 0.4, 0.05, col, 0, -0.02, 0, [PI / 2, 0, 0]);                                                // raised rim
    to(spin, 0.17, 0.014, "#ffffff", 0, 0.062, 0, [PI / 2, 0, 0]);
    to(spin, 0.27, 0.014, "#ffffff", 0, 0.045, 0, [PI / 2, 0, 0]);
    to(spin, 0.34, 0.012, "#ffd21f", 0, 0.02, 0, [PI / 2, 0, 0]);
    return { g, tick: (t) => { spin.rotation.y = t * 5; tilt.rotation.x = 0.35 + Math.sin(t * 1.6) * 0.08; o.position.y = 0.45 + Math.sin(t * 2) * 0.04; } };
  },
  // Dec 5 (v2): wallpaper: a fat horizontal roll of cream paper with teal stripes and coral flowers, end circle showing the core and spiral, a long strip hanging down from it and curling onto the floor with the same pattern
  wallpaper_roll: (c) => {
    const g = new THREE.Group(); const o = new THREE.Group(); g.add(o); o.rotation.y = -0.6; const paper = c ?? "#fff1c9", teal = "#1f9aa8", coral = "#ff6f61";
    const roll = new THREE.Group(); roll.position.set(0, 0.78, 0); o.add(roll);
    cy(roll, 0.22, 0.22, 0.6, paper, 0, 0, 0, [PI / 2, 0, 0], 28);
    for (let i = 0; i < 12; i++) { const a = i / 12 * PI * 2; if (i % 2) bx(roll, 0.07, 0.012, 0.6, teal, Math.cos(a) * 0.222, Math.sin(a) * 0.222, 0, [0, 0, a + PI / 2]); }
    cy(roll, 0.07, 0.07, 0.66, "#8a5a32", 0, 0, 0, [PI / 2, 0, 0], 14);                                      // core pokes out
    for (const z of [0.31, -0.31]) { to(roll, 0.19, 0.012, teal, 0, 0, z); to(roll, 0.13, 0.012, coral, 0, 0, z); }
    bx(o, 0.012, 0.7, 0.58, paper, 0.23, 0.42, 0);                                                           // hanging strip
    bx(o, 0.38, 0.012, 0.58, paper, 0.42, 0.01, 0);                                                          // on the floor
    for (let i = 0; i < 5; i++) {
      bx(o, 0.014, 0.7, 0.06, teal, 0.232, 0.42, -0.22 + i * 0.11);
      for (const y of [0.18, 0.4, 0.62]) sp(o, 0.035, coral, 0.236, y, -0.165 + i * 0.11, [0.3, 1, 1], 8);
    }
    for (let i = 0; i < 5; i++) { bx(o, 0.38, 0.014, 0.06, teal, 0.42, 0.012, -0.22 + i * 0.11); }
    return { g, tick: (t) => { roll.rotation.z = Math.sin(t * 1.2) * 0.1; } };
  },
  // Dec 5: a shower curtain hung from a chrome rail on silver rings: pleated pale-blue curtain with white wave stripes and a few rubber-duck-yellow dots, hem folds, the curtain sways
  shower_curtain: (c) => {
    const g = new THREE.Group(); const o = new THREE.Group(); g.add(o); const col = c ?? "#8fd3f0";
    const cur = new THREE.Group(); cur.position.y = 1.1; o.add(cur);
    cy(o, 0.02, 0.02, 1.3, metalMat("#c9d0da", 0.3), 0, 1.5, 0, [0, 0, PI / 2], 10);                  // rail
    for (const s of [-1, 1]) { cy(o, 0.018, 0.018, 0.2, "#c9d0da", s * 0.65, 1.4, 0); }               // rail posts
    for (let i = 0; i < 8; i++) {                                                                      // pleats
      const x = -0.56 + i * 0.16, ph = i % 2 ? 0.02 : -0.02;
      bx(cur, 0.17, 0.78, 0.035, i % 2 ? col : "#a7e0f5", x, 0, ph);
      to(o, 0.045, 0.01, "#e5e9f0", x, 1.5, 0, [0, PI / 2, 0]);                                       // ring
    }
    for (let i = 0; i < 8; i++) { bx(cur, 0.15, 0.02, 0.04, "#ffffff", -0.56 + i * 0.16, 0.12, i % 2 ? 0.02 : -0.02); bx(cur, 0.15, 0.02, 0.04, "#ffffff", -0.56 + i * 0.16, -0.18, i % 2 ? 0.02 : -0.02); }
    for (let i = 0; i < 4; i++) sp(cur, 0.035, "#ffd21f", -0.4 + i * 0.27, -0.03, 0.04, [1, 1, 0.4], 8);
    bx(cur, 1.3, 0.04, 0.05, "#5ab6dd", 0, -0.4, 0);                                                    // hem
    return { g, tick: (t) => { cur.rotation.z = Math.sin(t * 1.4) * 0.015; cur.rotation.x = Math.sin(t * 1.1) * 0.03; } };
  },
  // Dec 5 (v2): a classic US curbside mailbox: navy box with flat bottom and a round domed top, a lighter door on the front with a gold latch, a red flag raised on the side, on a thin brown wooden post
  mailbox: (c) => {
    const g = new THREE.Group(); const o = new THREE.Group(); g.add(o); o.rotation.y = -0.55; const col = c ?? "#2c3e63", door = "#4a6aa8";
    bx(o, 0.07, 0.72, 0.07, "#6b4423", 0, 0.36, 0);                                                          // thin post
    bx(o, 0.5, 0.05, 0.1, "#6b4423", 0.1, 0.7, 0);                                                           // support arm
    bx(o, 0.72, 0.16, 0.3, col, 0.18, 0.8, 0);                                                               // flat-bottomed body
    put(o, new THREE.CylinderGeometry(0.15, 0.15, 0.72, 24, 1, false, 0, PI), col, 0.18, 0.88, 0, [0, 0, PI / 2]);   // domed top
    put(o, new THREE.CylinderGeometry(0.152, 0.152, 0.03, 24, 1, false, 0, PI), door, 0.555, 0.88, 0, [0, 0, PI / 2]);  // door dome
    bx(o, 0.03, 0.16, 0.3, door, 0.555, 0.8, 0);                                                             // door
    sp(o, 0.025, "#ffd21f", 0.58, 0.9, 0, undefined, 8);                                                     // latch
    const flag = new THREE.Group(); flag.position.set(0.0, 0.85, 0.17); o.add(flag);
    bx(flag, 0.03, 0.34, 0.025, "#e8242b", 0, 0.17, 0); bx(flag, 0.17, 0.1, 0.025, "#e8242b", 0.1, 0.3, 0);
    sp(o, 0.03, "#c9d0da", 0.0, 0.85, 0.16, undefined, 8);
    return { g, tick: (t) => { flag.rotation.z = Math.sin(t * 3) * 0.05; } };
  },
  // Nov 28: a chunky rocket with an open side hatch packed with bright plain sneakers (no logos); some poke out of the hatch, the flame flickers and the whole rocket bobs a touch
  rocketshoes: (c) => {
    const g = new THREE.Group(); const o = new THREE.Group(); g.add(o); const body = c ?? "#f4f4f4"; const hot = "#e5262f";
    lathe(o, [[0, 0.6], [0.35, 0.6], [0.55, 0.9], [0.58, 1.4], [0.58, 2.3], [0.5, 2.7], [0.35, 3.05]], body, 0, 0.6, 0);
    lathe(o, [[0.35, 0], [0.22, 0.45], [0.1, 0.8], [0, 0.95]], hot, 0, 3.6, 0);
    lathe(o, [[0.58, 0], [0.58, 0.25]], hot, 0, 1.0, 0);
    to(o, 0.585, 0.05, hot, 0, 0.9, 0, [PI / 2, 0, 0]);
    for (let i = 0; i < 4; i++) { const a = (i / 4) * PI * 2 + PI / 4 + PI / 2; const f = new THREE.Group(); f.rotation.y = a; o.add(f); ext(f, [[0, 0], [0.7, -0.25], [0.7, 0.3], [0.3, 1.3], [0, 1.4]], 0.07, hot, 0.0, 0.7, 0, [0, 0, 0], 0).position.x = 0.7 + 0.1; }
    cy(o, 0.28, 0.36, 0.25, "#454a58", 0, 0.5, 0);
    // big cargo bay: steel frame + dark panel, three chunky plain sneakers (side view) stacked inside, two more spilling out below, two tumbling out of the nose
    rbx(o, 1.1, 1.62, 0.16, 0.08, "#8a97a8", 0, 1.9, 0.56);
    rbx(o, 0.94, 1.46, 0.18, 0.06, "#2a2c3a", 0, 1.9, 0.58);
    const cols = ["#e01a24", "#f0b400", "#0a7fe0", "#1a9e45", "#e0309f", "#f06a00", "#7a3fe0"];
    const big = (col: string) => {                                                                          // one big sneaker, toe to +x, about 0.85 long
      const h = new THREE.Group();
      rbx(h, 0.86, 0.12, 0.34, 0.05, "#f4f4f4", 0, 0.06, 0);                                               // sole
      rbx(h, 0.4, 0.34, 0.32, 0.1, col, -0.2, 0.26, 0);                                                     // heel / ankle
      rbx(h, 0.5, 0.2, 0.32, 0.09, col, 0.15, 0.2, 0);                                                      // toe box
      sp(h, 0.17, "#ffffff", 0.34, 0.2, 0, [1.1, 0.8, 1.0], 14);                                            // toe cap
      bx(h, 0.2, 0.05, 0.3, "#ffffff", 0.0, 0.36, 0, [0, 0, -0.5]);                                         // tongue
      for (let i = 0; i < 3; i++) bx(h, 0.04, 0.03, 0.3, "#ffffff", 0.04 + i * 0.08, 0.3 - i * 0.03, 0, [0, 0, -0.5]);   // laces
      bx(h, 0.2, 0.06, 0.3, "#2a2c3a", -0.3, 0.43, 0);                                                      // dark collar
      bx(h, 0.6, 0.03, 0.01, "#ffffff", -0.02, 0.17, 0.165);                                                // side stripe
      return h;
    };
    const put1 = (i: number, x: number, y: number, z: number, ry: number, rz: number, sc = 1) => { const sh = big(cols[i % cols.length]); sh.scale.setScalar(sc); sh.position.set(x, y, z); sh.rotation.set(0, ry, rz); o.add(sh); return sh; };
    put1(0, -0.05, 1.3, 0.74, 0, 0.0); put1(1, 0.05, 1.68, 0.74, PI, 0.0); put1(2, -0.05, 2.06, 0.74, 0, 0.0); put1(4, 0.05, 2.44, 0.74, PI, 0.0);
    put1(5, -0.2, 0.95, 0.9, 0.5, -0.5); put1(6, 0.25, 0.85, 0.95, PI - 0.4, 0.3);                          // spilling out below the bay
    const fall: THREE.Object3D[] = [put1(1, 0.15, 3.0, 0.3, 0.6, 0.3, 0.7), put1(2, -0.2, 3.3, 0.2, -0.5, -0.4, 0.7)];   // tumbling out of the nose cone
    const fl = new THREE.Group(); fl.userData.skip = 1; fl.position.y = 0.4; o.add(fl);
    const f1 = cone(fl, 0.27, 1.5, glowMat("#ff8a1f", 1.8), 0, -0.7, 0, [PI, 0, 0], 12); const f2 = cone(fl, 0.15, 1.0, glowMat("#fff0a0", 2.4), 0, -0.5, 0, [PI, 0, 0], 12);
    return { g, tick: (t) => { const k = 1 + 0.18 * Math.sin(t * 38) + 0.1 * Math.sin(t * 23); f1.scale.set(1 - (k - 1) * 0.4, k, 1 - (k - 1) * 0.4); f2.scale.set(1, 1 + 0.25 * Math.sin(t * 31 + 1), 1); o.position.y = Math.sin(t * 2.4) * 0.03; o.rotation.z = Math.sin(t * 1.8) * 0.015; fall.forEach((f, i) => { const u = ((t * 0.5 + i * 0.5) % 1); f.position.set(0.15 - i * 0.35 + u * (i ? -0.5 : 0.6), 3.1 - u * 1.3, 0.3 + u * 0.6); f.rotation.set(u * 5, 0.6 - i, 0.3 + u * 6); }); } };
  },
  // Dec 12 (v3): a chunky school backpack three-quarter view: blue rounded body with a domed top, big navy front pocket with an arched gold zipper, orange top grab handle, orange shoulder straps looping out behind, side bottle pocket
  backpack: (c) => {
    const g = new THREE.Group(); const o = new THREE.Group(); g.add(o); o.rotation.y = -0.85; const col = c ?? "#1649b8", dark = "#0b2260", acc = "#e8740c", gold = "#ffc400";
    const body = new THREE.Group(); body.position.y = 0.04; o.add(body);
    rbx(body, 0.62, 0.62, 0.32, 0.1, col, 0, 0.34, 0);                                                      // main body
    sp(body, 0.31, col, 0, 0.62, 0, [1, 0.85, 0.52], 22);                                                   // domed top
    rbx(body, 0.52, 0.4, 0.15, 0.07, dark, 0, 0.23, 0.2);                                                   // big front pocket
    sp(body, 0.26, dark, 0, 0.43, 0.2, [1, 0.55, 0.3], 20);                                                 // pocket arch
    to(body, 0.2, 0.014, gold, 0, 0.45, 0.285, [0, 0, 0], PI);                                              // arched zipper
    bx(body, 0.4, 0.028, 0.02, gold, 0, 0.45, 0.285);                                                       // zipper base line
    sp(body, 0.04, gold, 0.2, 0.46, 0.3, [1, 1, 0.7], 8); to(body, 0.03, 0.01, gold, 0.2, 0.4, 0.3, [0, 0, 0]);   // pull + ring
    rbx(body, 0.13, 0.36, 0.14, 0.05, dark, -0.37, 0.22, 0.03);                                             // side bottle pocket
    sp(body, 0.06, "#7fd6ff", -0.37, 0.45, 0.03, [0.9, 1.5, 0.9], 10);                                      // bottle top peeking out
    to(body, 0.11, 0.035, acc, 0, 0.84, 0, [0, 0, 0], PI);                                                  // top grab handle
    bx(body, 0.07, 0.05, 0.07, acc, -0.11, 0.84, 0); bx(body, 0.07, 0.05, 0.07, acc, 0.11, 0.84, 0);
    for (const x of [-0.17, 0.17]) { const pts = [[x, 0.8, -0.1], [x, 0.88, -0.24], [x, 0.62, -0.38], [x, 0.25, -0.34], [x, 0.07, -0.2], [x, 0.05, -0.1]].map((a) => new THREE.Vector3(a[0], a[1], a[2])); put(body, new THREE.TubeGeometry(new THREE.CatmullRomCurve3(pts), 30, 0.032, 8), acc); }   // shoulder straps looping out the back
    bx(body, 0.5, 0.06, 0.3, dark, 0, 0.03, 0);                                                             // base
    return { g, tick: (t) => { body.position.y = 0.04 + Math.abs(Math.sin(t * 2.5)) * 0.03; body.rotation.z = Math.sin(t * 2.5) * 0.03; } };
  },
  // Dec 5: a chunky shopping cart: chrome wire basket (rails + bars) on a frame, four little wheels, a red handle bar with a child seat flap, a couple of boxed goods inside; the cart rolls a hair back and forth
  cart: (c) => {
    const g = new THREE.Group(); const o = new THREE.Group(); g.add(o); const wire = metalMat(c ?? "#c9d0da", 0.3), red = "#e8242b";
    const bk = new THREE.Group(); o.add(bk);
    bx(bk, 0.8, 0.03, 0.46, wire, 0.0, 0.3, 0);                                                          // basket floor
    for (let i = 0; i < 6; i++) bx(bk, 0.018, 0.02, 0.46, wire, -0.33 + i * 0.13, 0.32, 0);
    for (const y of [0.4, 0.5, 0.6]) { bx(bk, 0.9, 0.02, 0.02, wire, 0.0, y, 0.25, [0, 0, 0.0]); bx(bk, 0.9, 0.02, 0.02, wire, 0.0, y, -0.25); }
    for (const s of [-1, 1]) for (let i = 0; i < 5; i++) bx(bk, 0.015, 0.34, 0.015, wire, -0.4 + i * 0.2, 0.46, s * 0.25);
    bx(bk, 0.02, 0.3, 0.46, wire, 0.43, 0.46, 0); bx(bk, 0.02, 0.3, 0.46, wire, -0.43, 0.46, 0);
    bx(bk, 0.9, 0.025, 0.025, wire, 0.0, 0.64, 0.25);
    bx(o, 0.04, 0.5, 0.04, wire, -0.5, 0.58, 0.2, [0, 0, 0.35]); bx(o, 0.04, 0.5, 0.04, wire, -0.5, 0.58, -0.2, [0, 0, 0.35]);
    bx(o, 0.06, 0.06, 0.5, red, -0.58, 0.82, 0);                                                         // handle
    cy(o, 0.025, 0.025, 0.5, red, -0.58, 0.82, 0, [PI / 2, 0, 0], 10);
    bx(o, 0.7, 0.03, 0.03, "#8a93a0", 0.0, 0.2, 0.18); bx(o, 0.7, 0.03, 0.03, "#8a93a0", 0.0, 0.2, -0.18);   // lower frame
    const wh: THREE.Mesh[] = [];
    for (const [x, z] of [[-0.3, 0.2], [-0.3, -0.2], [0.35, 0.2], [0.35, -0.2]]) { wh.push(cy(o, 0.07, 0.07, 0.04, "#2b2b36", x, 0.09, z, [PI / 2, 0, 0], 14)); bx(o, 0.02, 0.1, 0.02, "#8a93a0", x, 0.17, z); }
    bx(bk, 0.22, 0.2, 0.22, "#d9a441", -0.15, 0.42, 0.05); bx(bk, 0.18, 0.26, 0.18, "#3aa86a", 0.18, 0.45, -0.06);   // goods
    o.position.y = 0.0;
    return { g, tick: (t) => { o.position.x = Math.sin(t * 1.5) * 0.03; wh.forEach((w) => { w.rotation.y = -t * 2; }); } };
  },
  // Nov 21: a house-tall shovel standing blade-down in a dirt pile: huge steel blade, long wooden shaft, D-handle, a tiny person for scale
  giantshovel: (c) => {
    const g = new THREE.Group(); const o = new THREE.Group(); g.add(o); o.rotation.z = -0.1;
    cone(g, 0.5, 0.28, "#8a5a32", 0, 0.14, 0.0, undefined, 18); sp(g, 0.18, "#9a6a3a", 0.36, 0.06, 0.2, [1.3, 0.5, 1], 10); sp(g, 0.14, "#7a4a28", -0.34, 0.05, 0.22, [1.2, 0.5, 1], 10);
    ext(o, [[-0.22, 0.5], [0.22, 0.5], [0.26, 0.15], [0.0, -0.08], [-0.26, 0.15]], 0.05, metalMat(c ?? "#b9c2d0", 0.35), 0, 0.1, -0.02, [0, 0, 0], 0.012);
    cy(o, 0.04, 0.04, 0.12, metalMat("#8a93a0", 0.4), 0, 0.67, 0);
    cy(o, 0.045, 0.045, 1.6, "#9a6a3a", 0, 1.45, 0, [0, 0, 0], 12);
    to(o, 0.1, 0.028, "#9a6a3a", 0, 2.35, 0, [0, 0, 0], PI * 1.0);
    bx(o, 0.2, 0.05, 0.05, "#9a6a3a", 0, 2.255, 0);
    return { g, tick: (t) => { o.rotation.z = -0.1 + Math.sin(t * 1.5) * 0.015; } };
  },
  // Nov 28: a generic big stone fountain: wide round basin of light stone with blue water, a three-tier central column, water arcs falling from tier to tier, a tall jet on top, gold coins glinting in the water (water bobs, arcs pulse, coins twinkle)
  fountain: (c) => {
    const g = new THREE.Group(); const o = new THREE.Group(); g.add(o); const stone = c ?? "#e6dfcc", dark = "#c9c0a8", wat = toonMat("#1f9fe8", { emissive: "#1f9fe8", emissiveIntensity: 0.55 }), watL = toonMat("#6fd0ff", { emissive: "#6fd0ff", emissiveIntensity: 0.5 }), gold = toonMat("#ffc425", { emissive: "#ffb000", emissiveIntensity: 0.6 });
    cy(o, 0.78, 0.82, 0.1, dark, 0, 0.05, 0, [0, 0, 0], 40);                                  // foot step
    cy(o, 0.7, 0.72, 0.26, stone, 0, 0.23, 0, [0, 0, 0], 40);                                 // basin wall
    to(o, 0.7, 0.05, stone, 0, 0.37, 0, [PI / 2, 0, 0]);                                      // rim
    const water1 = cy(o, 0.66, 0.66, 0.03, wat, 0, 0.395, 0, [0, 0, 0], 40);                    // basin water
    for (let i = 0; i < 12; i++) {                                                            // coins on the basin floor
      const a = i * 2.4, r = 0.34 + (i % 3) * 0.1; const cn = cy(o, 0.07, 0.07, 0.016, gold, Math.cos(a) * r, 0.418, Math.sin(a) * r, [0.15 * (i % 3), 0, 0.1 * (i % 4)], 14); cn.name = "coin";
    }
    cy(o, 0.13, 0.17, 0.3, stone, 0, 0.5, 0, [0, 0, 0], 20);                                  // column low
    cy(o, 0.42, 0.3, 0.07, stone, 0, 0.68, 0, [0, 0, 0], 32); to(o, 0.42, 0.03, stone, 0, 0.72, 0, [PI / 2, 0, 0]);   // tier 1 bowl
    const water2 = cy(o, 0.38, 0.38, 0.02, wat, 0, 0.715, 0, [0, 0, 0], 32);
    cy(o, 0.08, 0.1, 0.34, stone, 0, 0.88, 0, [0, 0, 0], 16);                                 // column mid
    cy(o, 0.24, 0.17, 0.06, stone, 0, 1.05, 0, [0, 0, 0], 28); to(o, 0.24, 0.025, stone, 0, 1.085, 0, [PI / 2, 0, 0]); // tier 2 bowl
    const water3 = cy(o, 0.21, 0.21, 0.02, wat, 0, 1.08, 0, [0, 0, 0], 28);
    cy(o, 0.05, 0.07, 0.2, stone, 0, 1.19, 0, [0, 0, 0], 14); sp(o, 0.07, stone, 0, 1.32, 0, undefined, 14);   // finial
    const jet = cy(o, 0.018, 0.03, 0.34, watL, 0, 1.5, 0, [0, 0, 0], 10);                     // top jet
    const drop = sp(o, 0.045, watL, 0, 1.69, 0, undefined, 10);
    const arcs = new THREE.Group(); o.add(arcs);                                              // water arcs from the top bowl and from tier 1 down into the water below
    for (let i = 0; i < 6; i++) { const a = new THREE.Group(); a.rotation.y = i * PI / 3; arcs.add(a); to(a, 0.1, 0.017, watL, 0.12, 1.1, 0, [0, 0, 0], PI); }
    const arcs2 = new THREE.Group(); o.add(arcs2);
    for (let i = 0; i < 8; i++) { const a = new THREE.Group(); a.rotation.y = i * PI / 4 + 0.2; arcs2.add(a); to(a, 0.1, 0.017, watL, 0.31, 0.76, 0, [0, 0, 0], PI); }
    const coins: THREE.Object3D[] = []; o.traverse((m) => { if (m.name === "coin") coins.push(m); });
    return { g, tick: (t) => {
      water1.position.y = 0.395 + Math.sin(t * 2.4) * 0.008; water2.position.y = 0.715 + Math.sin(t * 2.9 + 1) * 0.006; water3.position.y = 1.08 + Math.sin(t * 3.4 + 2) * 0.005;
      jet.scale.y = 1 + Math.sin(t * 5) * 0.08; drop.position.y = 1.69 + Math.sin(t * 5) * 0.03;
      arcs.scale.setScalar(1 + Math.sin(t * 4) * 0.04); arcs2.scale.setScalar(1 + Math.sin(t * 4 + 1.5) * 0.04);
      coins.forEach((m, i) => { const k = 1 + Math.max(0, Math.sin(t * 3 + i * 1.3)) * 0.35; m.scale.set(k, 1, k); });
    } };
  },
  // Nov 21: a white baseball with two red stitched seams
  baseball: (c) => {
    const g = new THREE.Group(); const R = 0.075; const o = new THREE.Group(); o.position.y = R + 0.01; o.rotation.set(0.55, 0.5, 0.25); g.add(o);
    sp(o, R, c ?? "#fbfaf5", 0, 0, 0, undefined, 28);
    // the seam is the classic two-lobed curve that lies on the ball (x = a cos t + b cos 3t, y = a sin t - b sin 3t, z = 2 sqrt(ab) sin 2t, a + b = 1)
    const A = 0.72, Bq = 1 - A, K = 2 * Math.sqrt(A * Bq), S = R * 1.006;
    const P = (t: number) => new THREE.Vector3(A * Math.cos(t) + Bq * Math.cos(3 * t), A * Math.sin(t) - Bq * Math.sin(3 * t), K * Math.sin(2 * t)).multiplyScalar(S);
    const pts: THREE.Vector3[] = []; for (let i = 0; i < 64; i++) pts.push(P((i / 64) * PI * 2));
    const tube = new THREE.Mesh(new THREE.TubeGeometry(new THREE.CatmullRomCurve3(pts, true), 96, 0.0042, 6, true), toonMat("#d3262f")); tube.castShadow = false; o.add(tube);
    const stm = toonMat("#d3262f");
    for (let i = 0; i < 44; i++) {          // short stitches across the seam
      const t = (i / 44) * PI * 2, p = P(t), T = P(t + 0.01).sub(P(t - 0.01)).normalize(), n = p.clone().normalize(), q = new THREE.Vector3().crossVectors(T, n).normalize();
      const m = new THREE.Mesh(new THREE.BoxGeometry(0.02, 0.003, 0.0035), stm); m.position.copy(p); m.quaternion.setFromRotationMatrix(new THREE.Matrix4().makeBasis(q, n, T)); m.castShadow = false; o.add(m);
    }
    return { g, tick: (t) => { o.rotation.y = 0.5 + Math.sin(t * 1.4) * 0.3; g.position.y = Math.sin(t * 2.2) * 0.004; } };
  },
  // Nov 18: prolate spheroid with pointed tips, long axis = x (profile to camera), laces on top, two stripes near the tips
  football: (c) => {
    const g = new THREE.Group(); const o = new THREE.Group(); o.position.y = 0.105; o.rotation.set(0, 0.3, 0.13); g.add(o);
    const L = 0.175, R = 0.1, W = "#fafafa";
    const rad = (t: number) => R * Math.pow(Math.max(0, 1 - Math.pow(Math.abs(t), 1.8)), 0.62);
    const pts: [number, number][] = []; for (let i = 0; i <= 24; i++) { const t = -1 + i / 12; pts.push([Math.max(0.0005, rad(t)), t * L]); }
    lathe(o, pts, c ?? "#8a4b22", 0, 0, 0, [0, 0, PI / 2], 24);
    for (const s of [-1, 1]) { const t = 0.62, rr = rad(t); const r = to(o, rr * 1.004, 0.007, W, s * t * L, 0, 0, [0, PI / 2, 0]); r.castShadow = false; }
    const top = (x: number) => rad(x / L) + 0.0015;
    for (let i = 0; i < 6; i++) { const x = -0.055 + i * 0.022; bx(o, 0.007, 0.007, 0.05, W, x, top(x), 0); }
    bx(o, 0.14, 0.007, 0.008, W, 0, top(0) + 0.002, 0);
    return { g };
  },
  hoop: () => {
    const g = new THREE.Group();
    cy(g, 0.07, 0.09, 3.6, "#454a58", 0, 1.8, -1.2, [0, 0, 0], 12); bx(g, 0.1, 0.1, 1.2, "#454a58", 0, 3.4, -0.6);
    bx(g, 1.8, 1.05, 0.06, "#f4f4f4", 0, 3.45, 0); to(g, 0.3, 0.02, "#c0152a", 0, 3.35, 0.002, [0, 0, 0]).visible = false;
    plane(g, 0.6, 0.45, flat(canvasTex(64, 48, (x) => { x.fillStyle = "#f4f4f4"; x.fillRect(0, 0, 64, 48); x.strokeStyle = "#c0152a"; x.lineWidth = 6; x.strokeRect(3, 3, 58, 42); })), 0, 3.35, 0.032);
    to(g, 0.23, 0.02, "#ff5a1f", 0, 3.05, 0.3, [PI / 2, 0, 0]); bx(g, 0.06, 0.04, 0.1, "#ff5a1f", 0, 3.05, 0.05);
    const net = new THREE.Mesh(new THREE.CylinderGeometry(0.23, 0.13, 0.4, 12, 3, true), new THREE.MeshBasicMaterial({ color: "#ffffff", wireframe: true })); net.position.set(0, 2.85, 0.3); g.add(net);
    cy(g, 0.3, 0.3, 0.12, "#2a2a32", 0, 0.06, -1.2);
    return { g };
  },
  mic: (c) => {
    const g = new THREE.Group(); const col = c ?? "#2b2b34";
    cy(g, 0.07, 0.08, 0.02, "#2a2a32", 0, 0.01, 0); cy(g, 0.008, 0.008, 0.28, "#aab", 0, 0.16, 0, undefined, 8);
    cy(g, 0.016, 0.014, 0.12, col, 0, 0.36, 0.0);
    sp(g, 0.04, "#aab", 0, 0.45, 0, [1, 1.1, 1], 16); to(g, 0.04, 0.006, "#ffc928", 0, 0.41, 0, [PI / 2, 0, 0]);
    const grid = canvasTex(64, 64, (x) => { x.fillStyle = "#8a93a0"; x.fillRect(0, 0, 64, 64); x.fillStyle = "#454a58"; for (let i = 0; i < 8; i++) for (let k = 0; k < 8; k++) x.fillRect(i * 8 + 2, k * 8 + 2, 4, 4); });
    sp(g, 0.0405, flat(grid), 0, 0.455, 0, [1, 1.1, 1], 16).material = toonMat("#8a93a0", { map: grid });
    return { g };
  },
  headset: (c) => {
    const g = new THREE.Group(); const col = c ?? "#2b2b34";
    to(g, 0.1, 0.012, col, 0, 0.12, 0, [0, 0, 0], PI).rotation.z = 0;
    for (const s of [-1, 1]) { cy(g, 0.05, 0.05, 0.04, col, s * 0.105, 0.12, 0, [0, 0, PI / 2], 20); cy(g, 0.036, 0.036, 0.012, glowMat("#38ffa0", 1.8), s * 0.128, 0.12, 0, [0, 0, PI / 2], 16); }
    to(g, 0.1, 0.012, "#4a4a54", 0, 0.22, 0, [0, 0, 0], 0.01).visible = false;
    to(g, 0.06, 0.006, col, -0.05, 0.075, 0.05, [PI / 2, 0.4, 0.3], PI * 0.7);
    sp(g, 0.014, col, -0.075, 0.04, 0.095, undefined, 10);
    return { g };
  },
  controller: (c) => {
    // Nov 17 (Sam: "doesn't really look like a controller"): the old one was navy, tilted away and read as a dark blob.
    // Now: light body facing the camera, darker grips, big coloured face buttons, two thumbsticks, a white d-pad.
    const g = new THREE.Group(); const o = new THREE.Group(); o.rotation.x = 1.15; g.add(o); const col = c ?? "#eef1f6", grip = "#9aa3b5";
    sp(o, 0.05, col, 0, 0, 0, [1.4, 0.42, 0.78], 20);
    for (const s of [-1, 1]) sp(o, 0.036, grip, s * 0.06, -0.012, 0.026, [0.72, 0.6, 1.5], 14).rotation.y = s * 0.35;
    bx(o, 0.032, 0.012, 0.011, "#2a3040", -0.043, 0.02, -0.006); bx(o, 0.011, 0.012, 0.032, "#2a3040", -0.043, 0.02, -0.006);
    const bc = ["#22c55e", "#ef4444", "#3b82f6", "#facc15"]; [[0, 0.016], [0.016, 0], [-0.016, 0], [0, -0.016]].forEach((p, i) => cy(o, 0.009, 0.009, 0.012, bc[i], 0.045 + p[0], 0.02, -0.006 + p[1], undefined, 12));
    for (const [x, z] of [[-0.02, 0.018], [0.02, 0.018]]) { cy(o, 0.014, 0.014, 0.008, "#2a3040", x, 0.018, z, undefined, 14); cy(o, 0.009, 0.009, 0.012, "#4b5568", x, 0.024, z, undefined, 12); }
    cy(o, 0.006, 0.006, 0.006, glowMat("#38bdf8", 2), 0, 0.022, -0.014, undefined, 8);
    return { g };
  },
  burger: (c) => {
    const g = new THREE.Group(); const bun = c ?? "#e3a04a";
    put(g, new THREE.SphereGeometry(0.05, 20, 12, 0, PI * 2, 0, PI / 2), bun, 0, 0.0, 0, [0, 0, 0], [1.1, 0.85, 1.1]).position.y = 0.0;
    g.children[0].position.y = 0.0 + 0.0; const bot = g.children[0]; bot.rotation.x = PI; bot.scale.set(1.1, 0.35, 1.1); bot.position.y = 0.008;
    cy(g, 0.054, 0.054, 0.016, "#5a2e18", 0, 0.028, 0, undefined, 20);
    to(g, 0.056, 0.007, "#58c24a", 0, 0.04, 0, [PI / 2, 0, 0]); cy(g, 0.052, 0.052, 0.01, "#e33b2e", 0, 0.047, 0).visible = true;
    bx(g, 0.1, 0.005, 0.1, "#ffcf2b", 0, 0.056, 0, [0.0, PI / 4, 0]); cy(g, 0.054, 0.054, 0.014, "#5a2e18", 0, 0.067, 0, undefined, 20);
    put(g, new THREE.SphereGeometry(0.052, 20, 14, 0, PI * 2, 0, PI / 2), bun, 0, 0.074, 0, [0, 0, 0], [1.08, 0.95, 1.08]);
    const r = seeded(5); for (let i = 0; i < 9; i++) { const a = r() * PI * 2; const rr = 0.012 + r() * 0.03; const y = 0.074 + Math.sqrt(Math.max(0, 0.05 * 0.05 - rr * rr)) * 0.93; sp(g, 0.004, "#fff3cf", Math.cos(a) * rr * 1.08, y, Math.sin(a) * rr * 1.08, [1, 0.6, 1.5], 6); }
    return { g };
  },
  pizza: (c) => {
    const g = new THREE.Group(); const crust = c ?? "#f0b04a";
    const tilt = new THREE.Group(); tilt.rotation.set(1.05, 0, 0); g.add(tilt);
    const gapH = 0.45; // half-angle of the missing slice (rad), slice points toward local +z
    const pie = (r: number, h: number, a0: number, len: number) => new THREE.CylinderGeometry(r, r, h, 48, 1, false, a0, len);
    const arcAt = (grp: THREE.Group, R: number, tube: number, a0: number, len: number, m: M, y: number) => {
      const sub = new THREE.Group(); sub.rotation.y = -a0; sub.position.y = y; grp.add(sub);
      return put(sub, new THREE.TorusGeometry(R, tube, 12, 40, len), m, 0, 0, 0, [PI / 2, 0, 0], [1, 1, 0.8]);
    };
    const fullLen = PI * 2 - gapH * 2;
    // main pie (gap centred on +z)
    put(tilt, pie(0.2, 0.03, gapH, fullLen), "#e8a340", 0, 0.015, 0);
    put(tilt, pie(0.18, 0.014, gapH, fullLen), "#d92b1c", 0, 0.036, 0, undefined, undefined, false);
    put(tilt, pie(0.155, 0.016, gapH, fullLen), "#ffc82e", 0, 0.047, 0, undefined, undefined, false);
    arcAt(tilt, 0.19, 0.032, PI / 2 + gapH, fullLen, crust, 0.036);
    // melted cheese drips over the sauce edge
    const dr = seeded(7);
    for (let i = 0; i < 9; i++) {
      const th = gapH + 0.25 + (i / 8) * (fullLen - 0.5); const L = 0.03 + dr() * 0.03;
      const rr = 0.16 + L * 0.3; const s = sp(tilt, 0.022, "#ffd23a", Math.sin(th) * rr, 0.044, Math.cos(th) * rr, [0.8, 0.45, 1.3 + dr()], 10); s.rotation.y = th;
    }
    // pepperoni (raised discs)
    const pp: [number, number][] = [[-0.07, -0.07], [0.07, -0.09], [0.0, 0.0], [-0.115, 0.03], [0.12, 0.01], [-0.04, 0.095], [0.09, 0.09], [0.0, -0.13]];
    for (const [x, z] of pp) {
      if (Math.abs(Math.atan2(x, z)) < gapH + 0.2 && z > 0) continue;
      cy(tilt, 0.036, 0.036, 0.018, "#b3201c", x, 0.062, z, undefined, 20); cy(tilt, 0.026, 0.026, 0.006, "#df4538", x, 0.074, z, undefined, 16).children[0].visible = false;
    }
    // green basil bits
    for (const [x, z, a] of [[-0.03, 0.05, 0.6], [0.11, -0.04, 2.1], [-0.1, -0.1, 1.2]]) sp(tilt, 0.016, "#2fa84f", x, 0.058, z, [1.5, 0.35, 0.8], 8).rotation.y = a;
    // the pulled-out slice
    const sl = new THREE.Group(); sl.position.set(0, 0.012, 0.2); tilt.add(sl);
    put(sl, pie(0.2, 0.03, -gapH * 0.92, gapH * 1.84), "#e8a340", 0, 0.015, 0);
    put(sl, pie(0.18, 0.014, -gapH * 0.92, gapH * 1.84), "#d92b1c", 0, 0.036, 0, undefined, undefined, false);
    put(sl, pie(0.155, 0.016, -gapH * 0.92, gapH * 1.84), "#ffc82e", 0, 0.047, 0, undefined, undefined, false);
    arcAt(sl, 0.19, 0.032, PI / 2 - gapH * 0.92, gapH * 1.84, crust, 0.036);
    cy(sl, 0.032, 0.032, 0.018, "#b3201c", 0, 0.062, 0.095, undefined, 20); cy(sl, 0.022, 0.022, 0.006, "#df4538", 0, 0.074, 0.095, undefined, 16).children[0].visible = false;
    // cheese strings between slice and pie
    const strings: THREE.Mesh[] = [];
    for (const [x, z0, len, w] of [[0.0, 0.0, 0.2, 0.012], [0.045, 0.06, 0.15, 0.01], [-0.05, 0.06, 0.15, 0.01], [0.085, 0.1, 0.1, 0.008], [-0.09, 0.1, 0.1, 0.008]] as [number, number, number, number][]) {
      strings.push(cy(tilt, w, w, len, "#ffd23a", x, 0.052 - len * 0.02, z0 + len / 2 + 0.015, [PI / 2, 0, 0], 8));
    }
    return { g, tick: (t) => { tilt.rotation.z = Math.sin(t * 1.6) * 0.07; tilt.rotation.y = Math.sin(t * 1.1) * 0.12; sl.position.z = 0.2 + Math.sin(t * 2.1) * 0.012; strings.forEach((s) => { s.scale.set(1 - 0.05 * Math.sin(t * 2.1), 1, 1 - 0.05 * Math.sin(t * 2.1)); }); } };
  },
  coffee: (c) => {
    const g = new THREE.Group(); const col = c ?? "#fafafa";
    lathe(g, [[0, 0], [0.035, 0], [0.045, 0.01], [0.05, 0.09], [0.048, 0.1], [0.042, 0.098], [0.04, 0.012], [0, 0.012]], col, 0, 0, 0);
    cy(g, 0.044, 0.044, 0.004, "#5a2e18", 0, 0.088, 0, undefined, 20);
    to(g, 0.028, 0.007, col, 0.062, 0.055, 0, [0, 0, 0], PI * 1.2).rotation.z = -PI / 2 - 0.6;
    g.children[g.children.length - 1].position.set(0.068, 0.055, 0); g.children[g.children.length - 1].rotation.set(0, 0, -PI * 0.6);
    const st: THREE.Mesh[] = []; for (let i = 0; i < 4; i++) { const s = sp(g, 0.012, toonMat("#ffffff", { transparent: true }), 0, 0.13, 0, undefined, 8); s.children[0].visible = false; st.push(s); }
    return { g, tick: (t) => st.forEach((s, i) => { const k = (t * 0.5 + i / 4) % 1; s.position.set(Math.sin(k * 9 + i * 2) * 0.012, 0.11 + k * 0.1, 0); s.scale.setScalar(1 - k * 0.7); }) };
  },
  plant: (c) => {
    const g = new THREE.Group(); const col = c ?? "#2fb36b"; const r = seeded(31); const lv: THREE.Mesh[] = [];
    lathe(g, [[0, 0], [0.09, 0], [0.13, 0.22], [0.14, 0.24], [0.12, 0.24], [0.1, 0.22], [0, 0.22]], "#d9694a", 0, 0, 0);
    cy(g, 0.12, 0.12, 0.02, "#4a2f1d", 0, 0.22, 0);
    for (let i = 0; i < 9; i++) { const a = (i / 9) * PI * 2 + r(); const tilt = 0.35 + r() * 0.6; const L = 0.22 + r() * 0.18;
      const k = new THREE.Group(); k.position.set(0, 0.23, 0); k.rotation.set(0, a, 0); g.add(k); const k2 = new THREE.Group(); k2.rotation.z = tilt; k.add(k2);
      const m = sp(k2, 0.06, i % 3 ? col : "#1f9a58", 0, L / 2 + 0.03, 0, [0.55, L / 0.12, 0.12], 12); lv.push(m as THREE.Mesh); void m; }
    return { g, tick: (t) => g.children.forEach((k, i) => { if (i > 1) k.rotation.x = Math.sin(t * 1.4 + i) * 0.04; }) };
  },
  robot: (c, text) => {
    const g = new THREE.Group(); const col = c ?? "#4aa8ff"; const bd = new THREE.Group(); g.add(bd);
    rbx(bd, 0.5, 0.5, 0.36, 0.09, col, 0, 0.7, 0); bx(bd, 0.3, 0.2, 0.02, "#12182a", 0, 0.7, 0.19);
    plane(bd, 0.26, 0.16, screenMat(textTex(text ?? "BOT", 128, 80, "#12182a", "#38ffa0"), 1.3), 0, 0.7, 0.2);
    const hd = new THREE.Group(); hd.position.y = 1.2; bd.add(hd);
    rbx(hd, 0.46, 0.34, 0.34, 0.1, "#e8edf5", 0, 0, 0); bx(hd, 0.36, 0.17, 0.02, "#12182a", 0, 0.0, 0.175);
    for (const s of [-1, 1]) { sp(hd, 0.04, glowMat("#38e8ff", 2.2), s * 0.08, 0.0, 0.19, [1, 1, 0.4], 12); cy(hd, 0.04, 0.04, 0.06, col, s * 0.25, 0, 0, [0, 0, PI / 2], 12); }
    cy(hd, 0.01, 0.01, 0.14, "#454a58", 0, 0.2, 0, undefined, 8); const ant = sp(hd, 0.03, glowMat("#ff5a5a", 2), 0, 0.29, 0, undefined, 10);
    for (const s of [-1, 1]) { cy(bd, 0.04, 0.04, 0.4, "#e8edf5", s * 0.34, 0.68, 0, [0, 0, s * 0.25]); sp(bd, 0.065, col, s * 0.4, 0.46, 0, undefined, 12); cy(bd, 0.05, 0.05, 0.3, "#454a58", s * 0.15, 0.3, 0); bx(bd, 0.16, 0.06, 0.26, col, s * 0.15, 0.09, 0.04); }
    return { g, tick: (t) => { bd.position.y = Math.sin(t * 3) * 0.015; hd.rotation.y = Math.sin(t * 1.2) * 0.25; (ant.material as THREE.Material) && (ant.scale.setScalar(1 + 0.2 * Math.sin(t * 8))); } };
  },
  drone: (c) => {
    const g = new THREE.Group(); const col = c ?? "#f2f5fa"; const hv = new THREE.Group(); hv.position.y = 0.2; g.add(hv);
    const props: THREE.Group[] = []; const leds: THREE.Mesh[] = [];
    const frame = "#2e3342", pod = "#ff7a1a";
    // body shell + top cap
    sp(hv, 0.1, col, 0, 0.0, 0, [1, 0.5, 1.15], 24);
    sp(hv, 0.06, "#2e3342", 0, 0.034, -0.005, [1, 0.5, 1.1], 16);
    // X frame: two crossing arms
    for (const a of [PI / 4, -PI / 4]) bx(hv, 0.036, 0.024, 0.62, frame, 0, 0.0, 0, [0, a, 0]);
    // motor pods, props, LEDs at the four arm ends
    const R = 0.2193;
    for (const [sx, sz] of [[-1, 1], [1, 1], [-1, -1], [1, -1]]) {
      const x = sx * R, z = sz * R; const front = sz > 0;
      cy(hv, 0.045, 0.04, 0.06, pod, x, 0.03, z, undefined, 16); cy(hv, 0.03, 0.03, 0.012, "#16161c", x, 0.07, z, undefined, 12);
      const p = new THREE.Group(); p.position.set(x, 0.085, z); hv.add(p); props.push(p);
      bx(p, 0.3, 0.008, 0.038, front ? "#ffffff" : "#ffe14a", 0, 0, 0);
      cy(p, 0.012, 0.012, 0.016, "#16161c", 0, 0.008, 0, undefined, 8);
      const disc = new THREE.Mesh(new THREE.CylinderGeometry(0.17, 0.17, 0.004, 24), new THREE.MeshBasicMaterial({ color: "#cfe9ff", transparent: true, opacity: 0.22, depthWrite: false }));
      disc.position.set(x, 0.087, z); hv.add(disc);
      leds.push(sp(hv, 0.018, glowMat(front ? "#38ff6a" : "#ff2a2a", 2.6), x, -0.012, z + sz * 0.03, undefined, 10));
    }
    // landing skids
    for (const s of [-1, 1]) { bx(hv, 0.02, 0.1, 0.02, frame, s * 0.07, -0.06, 0.0); bx(hv, 0.026, 0.02, 0.26, frame, s * 0.07, -0.115, 0.0); }
    // camera gimbal underneath
    cy(hv, 0.012, 0.012, 0.04, frame, 0, -0.04, 0.07, undefined, 8);
    const gim = new THREE.Group(); gim.position.set(0, -0.085, 0.075); hv.add(gim);
    sp(gim, 0.04, "#16161c", 0, 0, 0, undefined, 16); cy(gim, 0.022, 0.022, 0.03, "#2e3342", 0, 0, 0.035, [PI / 2, 0, 0], 14);
    sp(gim, 0.017, glowMat("#38b8ff", 2.2), 0, 0, 0.052, [1, 1, 0.5], 10);
    return { g, tick: (t) => {
      hv.position.y = 0.2 + Math.sin(t * 2.4) * 0.025; hv.rotation.z = Math.sin(t * 1.3) * 0.07; hv.rotation.x = 0.22 + Math.sin(t * 1.7 + 1) * 0.05; hv.rotation.y = 0.5 + Math.sin(t * 0.9) * 0.15;
      props.forEach((p, i) => (p.rotation.y = t * 22 * (i === 0 || i === 3 ? 1 : -1))); gim.rotation.x = Math.sin(t * 1.5) * 0.15;
      leds.forEach((l, i) => l.scale.setScalar(0.85 + 0.35 * Math.max(0, Math.sin(t * 6 + i * 1.5))));
    } };
  },
  satellite: (c) => {
    const g = new THREE.Group(); const s = new THREE.Group(); s.position.y = 0.6; s.rotation.set(0.3, 0.5, 0); g.add(s);
    bx(s, 0.7, 0.7, 0.8, "#e0b830", 0, 0, 0); bx(s, 0.72, 0.2, 0.82, "#c9a020", 0, 0.1, 0); bx(s, 0.5, 0.1, 0.1, c ?? "#2b6bff", 0, 0.2, 0.41).visible = false;
    cy(s, 0.04, 0.04, 0.7, "#8a93a0", 0, 0, 0, [0, 0, PI / 2], 8);
    const pan = canvasTex(256, 128, (x) => { x.fillStyle = c ?? "#1f4fd8"; x.fillRect(0, 0, 256, 128); x.strokeStyle = "#9fc4ff"; x.lineWidth = 3; for (let i = 0; i <= 8; i++) { x.beginPath(); x.moveTo(i * 32, 0); x.lineTo(i * 32, 128); x.stroke(); } for (let i = 0; i <= 4; i++) { x.beginPath(); x.moveTo(0, i * 32); x.lineTo(256, i * 32); x.stroke(); } });
    for (const sg of [-1, 1]) { bx(s, 1.5, 0.04, 0.8, toonMat("#ffffff", { map: pan }), sg * 1.55, 0, 0); bx(s, 0.5, 0.05, 0.05, "#8a93a0", sg * 0.5, 0, 0).visible = false; }
    cone(s, 0.35, 0.18, "#f4f4f4", 0, 0.1, 0.62, [PI / 2, 0, 0], 20).scale.set(1, 1, 1); cy(s, 0.012, 0.012, 0.35, "#454a58", 0, 0.5, 0.0, undefined, 6); sp(s, 0.03, glowMat("#ff5a5a", 2), 0, 0.7, 0, undefined, 8);
    return { g, tick: (t) => { s.rotation.y = 0.5 + t * 0.25; s.position.y = 0.6 + Math.sin(t * 1.1) * 0.03; } };
  },
  globe: (c) => {
    const g = new THREE.Group(); const r = seeded(9);
    const tex = canvasTex(512, 256, (x) => {
      x.fillStyle = c ?? "#2a82e8"; x.fillRect(0, 0, 512, 256); x.fillStyle = "#3dbb5a";
      const blobs: [number, number, number, number][] = [[110, 90, 60, 40], [150, 170, 30, 55], [260, 80, 30, 25], [290, 150, 38, 50], [370, 80, 70, 35], [430, 175, 28, 20], [60, 60, 25, 18]];
      for (const [cx, cyy, rx, ry] of blobs) { x.beginPath(); x.ellipse(cx, cyy, rx, ry, r() - 0.5, 0, PI * 2); x.fill(); }
      x.fillStyle = "#fff"; x.fillRect(0, 0, 512, 14); x.fillRect(0, 242, 512, 14);
    });
    cy(g, 0.1, 0.12, 0.02, "#4a2f1d", 0, 0.01, 0); cy(g, 0.012, 0.016, 0.1, GOLD(), 0, 0.07, 0, undefined, 10);
    const tilt = new THREE.Group(); tilt.position.y = 0.25; tilt.rotation.z = 0.41; g.add(tilt); const sph = new THREE.Group(); tilt.add(sph);
    sp(sph, 0.17, toonMat("#ffffff", { map: tex }), 0, 0, 0, undefined, 28);
    to(g, 0.2, 0.008, GOLD(), 0, 0.25, 0, [0, 0, 0]); to(g, 0.2, 0.008, GOLD(), 0, 0.25, 0, [0, PI / 2, 0]).visible = false;
    return { g, tick: (t) => { sph.rotation.y = t * 0.6; } };
  },
  house: (c, text) => {
    const g = new THREE.Group(); const col = c ?? "#f4e3c4";
    bx(g, 9, 4.2, 6.5, col, 0, 2.1, 0);
    ext(g, [[-5.2, 0], [5.2, 0], [0, 3.0]], 7.4, "#c0392b", 0, 4.2, 0, [0, 0, 0], 0.12).position.z = 0;
    g.children[g.children.length - 1].position.y = 4.2 + 1.5; g.children[g.children.length - 1].position.z = 0;
    bx(g, 1.1, 2.4, 0.15, "#7a4a26", 0, 1.2, 3.3); sp(g, 0.08, GOLD(), 0.35, 1.1, 3.4, undefined, 8);
    for (const x of [-3, 3]) { bx(g, 1.4, 1.4, 0.16, "#fafafa", x, 2.4, 3.28); bx(g, 1.2, 1.2, 0.18, glowMat("#ffd978", 1.4), x, 2.4, 3.3); bx(g, 0.1, 1.2, 0.2, "#fafafa", x, 2.4, 3.32); bx(g, 1.2, 0.1, 0.2, "#fafafa", x, 2.4, 3.32); }
    bx(g, 0.9, 2.2, 0.9, "#a0522d", 2.8, 6.2, -1.5); bx(g, 1.1, 0.2, 1.1, "#7a3a1d", 2.8, 7.3, -1.5);
    if (text) plane(g, 2.4, 0.6, flat(textTex(text, 256, 64, "#fafafa", "#1b1b24")), 0, 3.6, 3.27);
    return { g };
  },
  factory: (c, text) => {
    const g = new THREE.Group(); const col = c ?? "#b0462f";
    bx(g, 22, 7, 12, col, 0, 3.5, 0);
    for (let i = 0; i < 4; i++) ext(g, [[0, 0], [5, 0], [0, 3.2]], 12.4, "#8a93a0", -10.8 + i * 5.4, 7, -6.2, [0, 0, 0], 0);
    for (let i = 0; i < 6; i++) bx(g, 2.4, 1.6, 0.1, glowMat("#ffd978", 1.3), -8.5 + i * 3.4, 4.5, 6.05);
    bx(g, 4.5, 4, 0.2, "#454a58", 0, 2, 6.05); if (text) plane(g, 7, 1.4, flat(textTex(text, 512, 100, col, "#fafafa")), 0, 5.6, 6.06).visible = true;
    const sm: THREE.Mesh[] = [];
    for (const x of [-7, -3.5]) { cy(g, 0.9, 1.3, 11, "#c9ccd6", x, 12.5, -3, undefined, 16); to(g, 1.0, 0.15, "#c0392b", x, 16.5, -3, [PI / 2, 0, 0]); for (let k = 0; k < 4; k++) sm.push(sp(g, 1.1, toonMat("#6e7380"), x, 19, -3, undefined, 10) as THREE.Mesh); }
    return { g, tick: (t) => sm.forEach((m, i) => { const k = (t * 0.25 + (i % 4) / 4) % 1; m.position.set(m.position.x, 18.5 + k * 9, -3 + k * 2); m.scale.setScalar(0.5 + k * 1.6); }) };
  },
  stadium: () => {
    const g = new THREE.Group();
    const crowd = canvasTex(256, 64, (x) => { x.fillStyle = "#3a3f5a"; x.fillRect(0, 0, 256, 64); const r = seeded(4); for (let i = 0; i < 600; i++) { x.fillStyle = ["#e5262f", "#ffd24a", "#f4f4f4", "#2b6bff", "#2ecc71"][Math.floor(r() * 5)]; x.fillRect(r() * 256, r() * 64, 3, 3); } });
    crowd.wrapS = crowd.wrapT = THREE.RepeatWrapping; crowd.repeat.set(6, 1);
    const bowl = new THREE.Group(); bowl.scale.set(1.35, 1, 1); g.add(bowl);
    lathe(bowl, [[40, 4], [54, 24], [58, 24], [64, 18], [62, 0], [40, 0]].reverse() as [number, number][], toonMat("#9aa3b5", { map: crowd }), 0, 0, 0, undefined, 40);
    lathe(bowl, [[66, 0], [66, 18], [64, 18], [62, 0]], "#d8dce6", 0, 0, 0, undefined, 40);
    cy(bowl, 40, 40, 0.3, "#2f9e44", 0, 0.15, 0, undefined, 40);
    const fld = canvasTex(256, 128, (x) => { x.fillStyle = "#2f9e44"; x.fillRect(0, 0, 256, 128); x.fillStyle = "#36ad4c"; for (let i = 0; i < 8; i++) if (i % 2) x.fillRect(i * 32, 0, 32, 128); x.strokeStyle = "#fff"; x.lineWidth = 3; x.strokeRect(6, 6, 244, 116); x.beginPath(); x.moveTo(128, 6); x.lineTo(128, 122); x.stroke(); x.beginPath(); x.arc(128, 64, 22, 0, PI * 2); x.stroke(); });
    plane(g, 80, 50, flat(fld), 0, 0.32, 0, [-PI / 2, 0, 0]);
    for (const [x, z] of [[-60, -40], [60, -40], [-60, 40], [60, 40]]) { cy(g, 0.8, 1.2, 30, "#454a58", x, 15, z, undefined, 8); bx(g, 7, 3, 1.2, glowMat("#fff6c0", 2), x, 31, z, [0, 0, 0]); }
    return { g };
  },
  plane: (c) => {
    const g = new THREE.Group(); const col = c ?? "#f4f4f4";
    lathe(g, [[0, -19], [1.4, -17.5], [2.8, -14], [3, -10], [3, 12], [2.4, 17], [0.9, 19.5], [0.5, 20]], col, 0, 0, 0, [PI / 2, 0, 0], 24);
    lathe(g, [[2.3, 0], [3.02, 1.5], [3.02, 3], [2.2, 6]], "#1f56c7", 0, 0, 0, [PI / 2, 0, 0]).visible = false;
    for (const s of [-1, 1]) {
      ext(g, [[0, 0], [15, -6], [15, -3.5], [0, 5]], 0.4, "#dfe3ea", s * 0.0, 0, 0, [0, 0, 0], 0).visible = false;
      const wg = ext(g, s > 0 ? [[0, 0], [16, 5], [16, 7], [0, 6]] : [[0, 0], [-16, 5], [-16, 7], [0, 6]], 0.35, "#dfe3ea", s * 8, 0, 0.0, [-PI / 2, 0, 0], 0); wg.position.set(s * 9.2, -1.2, 0.5);
      ext(g, s > 0 ? [[0, 0], [5, 3], [5, 4.2], [0, 3.4]] : [[0, 0], [-5, 3], [-5, 4.2], [0, 3.4]], 0.3, "#dfe3ea", s * 3, 1.5, -15.5, [-PI / 2, 0, 0], 0);
      cy(g, 0.9, 0.8, 3.2, "#8a93a0", s * 6.3, -2.2, 1, [PI / 2, 0, 0], 16); cy(g, 0.6, 0.6, 0.2, "#2a2a32", s * 6.3, -2.2, 2.7, [PI / 2, 0, 0], 12);
    }
    ext(g, [[0, 0], [0.3, 0], [1.2, 5], [3.2, 5], [0, 0.0]], 0.35, "#1f56c7", 0, 3, -14.5, [0, -PI / 2, 0], 0).visible = false;
    ext(g, [[0, 0], [5.5, 0], [1.2, 6.5], [-0.6, 6.5]], 0.35, "#1f56c7", -0.175, 2.2, -16.5, [0, PI / 2, 0], 0).rotation.set(0, PI / 2, 0);
    const win = new THREE.InstancedMesh(new THREE.BoxGeometry(0.12, 0.45, 0.35), glowMat("#9fd6ff", 1.0), 24); const d = new THREE.Object3D();
    for (let i = 0; i < 24; i++) { for (const s of [-1, 1]) { d.position.set(s * 3.0, 1.0, 6.5 - i * 0.55 - (s > 0 ? 0 : 0)); d.updateMatrix(); win.setMatrixAt(i, d.matrix); } }
    g.add(win);
    return { g };
  },
  yacht: (c, text) => {
    const g = new THREE.Group(); const col = c ?? "#f4f4f4";
    const hull = ext(g, [[-3, -9], [3, -9], [3.4, 6], [0, 15], [-3.4, 6]].map((p) => [p[0], -p[1]] as [number, number]), 2.2, col, 0, 0, 0, [-PI / 2, 0, 0], 0.1); hull.position.set(0, 1.1, 0); hull.rotation.x = PI / 2; hull.rotation.y = 0;
    hull.geometry.dispose(); hull.geometry = (() => { const s = new THREE.Shape([[-3, -9], [3, -9], [3.4, 6], [0, 15], [-3.4, 6]].map((p) => new THREE.Vector2(p[0], p[1]))); const ge = new THREE.ExtrudeGeometry(s, { depth: 2.2, bevelEnabled: true, bevelThickness: 0.1, bevelSize: 0.1, bevelSegments: 2 }); ge.rotateX(-PI / 2); ge.computeBoundingBox(); const c2 = ge.boundingBox!.getCenter(new THREE.Vector3()); ge.translate(-c2.x, -c2.y, -c2.z); return ge; })();
    (hull.children[0] as THREE.Mesh).geometry = hull.geometry; hull.position.set(0, 1.1, 3); hull.rotation.set(0, 0, 0);
    bx(g, 6.9, 0.4, 0.2, "#1f56c7", 0, 1.4, 0).visible = false;
    bx(g, 5.6, 0.1, 17, "#8b5a2b", 0, 2.25, 0).visible = false;
    bx(g, 5, 1.6, 8, col, 0, 3.1, -1.5); bx(g, 5.02, 0.55, 5.8, glowMat("#8fd0ff", 1.0), 0, 3.4, -1.0); bx(g, 4, 1.4, 4.5, col, 0, 4.6, -2.0); bx(g, 4.02, 0.5, 3.2, glowMat("#8fd0ff", 1.0), 0, 4.8, -1.3);
    cy(g, 0.12, 0.12, 4, "#c9ccd6", 0, 7.1, -2.5, undefined, 8); bx(g, 0.1, 0.1, 1.8, "#c9ccd6", 0, 7.6, -2.5).visible = false;
    for (const s of [-1, 1]) bx(g, 0.1, 0.4, 14, "#1f56c7", s * 3.15, 1.35, 3.8).visible = false;
    if (text) plane(g, 5, 0.9, flat(textTex(text, 512, 92, col, "#1f56c7")), 3.36, 1.7, 1, [0, PI / 2, 0]);
    return { g };
  },
  chart: (c, text) => {
    const g = new THREE.Group(); const bar = c ?? "#2ecc71";
    bx(g, 1.3, 0.95, 0.04, "#f6f6f2", 0, 0.55, -0.05);
    plane(g, 1.2, 0.2, flat(textTex(text ?? "REVENUE", 512, 90, "#f6f6f2", "#1b1b24")), 0, 0.92, -0.026);
    const grid = canvasTex(256, 128, (x) => { x.fillStyle = "#f6f6f2"; x.fillRect(0, 0, 256, 128); x.strokeStyle = "#d6d6cf"; x.lineWidth = 2; for (let i = 1; i < 5; i++) { x.beginPath(); x.moveTo(0, i * 25); x.lineTo(256, i * 25); x.stroke(); } });
    plane(g, 1.2, 0.6, flat(grid), 0, 0.5, -0.027);
    for (let i = 0; i < 6; i++) { const h = 0.12 + i * 0.09 + (i % 2) * 0.03; bx(g, 0.13, h, 0.12, i === 5 ? "#ffc928" : bar, -0.45 + i * 0.18, 0.2 + h / 2, 0.03); }
    ext(g, [[0, 0], [0.12, 0.12], [0.04, 0.12], [0.04, 0.3], [-0.04, 0.3], [-0.04, 0.12], [-0.12, 0.12]], 0.05, toonMat("#ffc928", { emissive: "#ffc928", emissiveIntensity: 0.6 }), 0.45, 0.95, 0.0, [0, 0, -0.75], 0.01).visible = true;
    for (const x of [-0.5, 0.5]) cy(g, 0.02, 0.02, 0.2, "#454a58", x, 0.1, -0.05, undefined, 6);
    return { g };
  },
  arrowup: (c) => arrow(c ?? "#2ecc71", 1),
  arrowdown: (c) => arrow(c ?? "#e5262f", -1),
  lightbulb: (c) => {
    const g = new THREE.Group(); const col = c ?? "#ffe14a";
    sp(g, 0.06, toonMat(col, { emissive: col, emissiveIntensity: 1.2 }), 0, 0.145, 0, undefined, 24);
    cy(g, 0.035, 0.045, 0.05, toonMat(col, { emissive: col, emissiveIntensity: 1.2 }), 0, 0.088, 0, undefined, 16);
    for (let i = 0; i < 3; i++) cy(g, 0.032, 0.032, 0.012, "#aab", 0, 0.055 - i * 0.015, 0, undefined, 14); cy(g, 0.012, 0.012, 0.012, "#2a2a32", 0, 0.01, 0, undefined, 8);
    to(g, 0.02, 0.003, "#a8741a", 0, 0.14, 0, [0, 0, 0], PI).visible = false;
    const rays: THREE.Mesh[] = []; for (let i = 0; i < 7; i++) { const a = -PI * 0.15 + (i / 6) * PI * 1.3; const m = bx(g, 0.012, 0.035, 0.012, glowMat(col, 1.6), Math.cos(a) * 0.1, 0.145 + Math.sin(a) * 0.1, 0, [0, 0, a - PI / 2]); rays.push(m); }
    return { g, tick: (t) => rays.forEach((m, i) => m.scale.setScalar(1 + 0.3 * Math.sin(t * 6 + i))) };
  },
  lock: (c) => {
    const g = new THREE.Group(); const m = metalMat(c ?? "#ffc928", 0.3);
    to(g, 0.035, 0.01, "#b9c2d0", 0, 0.1, 0, [0, 0, 0], PI);
    for (const s of [-1, 1]) cy(g, 0.01, 0.01, 0.03, "#b9c2d0", s * 0.035, 0.085, 0, undefined, 8);
    rbx(g, 0.1, 0.08, 0.04, 0.012, m, 0, 0.04, 0);
    cy(g, 0.009, 0.009, 0.006, "#1b1b24", 0, 0.05, 0.0225, [PI / 2, 0, 0], 10); bx(g, 0.008, 0.02, 0.006, "#1b1b24", 0, 0.036, 0.0225);
    return { g };
  },
  key: (c) => {
    const g = new THREE.Group(); const m = metalMat(c ?? "#ffc928", 0.3);
    to(g, 0.025, 0.008, m, 0, 0.115, 0, [0, 0, 0]); cy(g, 0.007, 0.007, 0.1, m, 0, 0.045, 0, undefined, 8);
    for (const [y, w] of [[0.03, 0.03], [0.012, 0.022], [0.048, 0.02]]) bx(g, w, 0.012, 0.008, m, w / 2, y, 0);
    return { g };
  },
  heart: (c) => {
    const g = new THREE.Group(); const col = c ?? "#e5262f"; const s = new THREE.Shape();
    s.moveTo(0, -0.14); s.bezierCurveTo(-0.22, 0.0, -0.17, 0.14, -0.08, 0.14); s.bezierCurveTo(-0.03, 0.14, 0, 0.1, 0, 0.07); s.bezierCurveTo(0, 0.1, 0.03, 0.14, 0.08, 0.14); s.bezierCurveTo(0.17, 0.14, 0.22, 0.0, 0, -0.14);
    const h = put(g, new THREE.ExtrudeGeometry(s, { depth: 0.08, bevelEnabled: true, bevelThickness: 0.04, bevelSize: 0.03, bevelSegments: 4, curveSegments: 16 }), toonMat(col, { emissive: col, emissiveIntensity: 0.25 }), 0, 0.15, 0);
    sp(g, 0.025, "#ffffff", -0.085, 0.24, 0.085, [1, 1.6, 0.5], 8).rotation.z = 0.5; void h;
    return { g, tick: (t) => { const k = 1 + 0.07 * Math.max(0, Math.sin(t * 7)); g.scale.setScalar(k); } };
  },
  bomb: (c) => {
    const g = new THREE.Group();
    sp(g, 0.12, c ?? "#23232b", 0, 0.12, 0, undefined, 24); cy(g, 0.035, 0.04, 0.04, "#8a93a0", 0, 0.255, 0, undefined, 12);
    const pts = [new THREE.Vector3(0, 0.27, 0), new THREE.Vector3(0.03, 0.32, 0), new THREE.Vector3(0.0, 0.36, 0), new THREE.Vector3(0.04, 0.4, 0)];
    put(g, new THREE.TubeGeometry(new THREE.CatmullRomCurve3(pts), 16, 0.007, 6), "#c9a15a", 0, 0, 0);
    sp(g, 0.035, "#ffffff", -0.05, 0.17, 0.09, [0.5, 1.2, 0.4], 8).rotation.z = 0.4;
    const sparks = new THREE.Group(); sparks.position.set(0.04, 0.4, 0); g.add(sparks); const a = sp(sparks, 0.025, glowMat("#ffd24a", 2.4), 0, 0, 0, undefined, 8); const b = sp(sparks, 0.015, glowMat("#ff6a1f", 2.4), 0.01, 0.015, 0, undefined, 8);
    return { g, tick: (t) => { a.scale.setScalar(1 + 0.4 * Math.sin(t * 30)); b.position.set(Math.sin(t * 23) * 0.03, 0.01 + Math.abs(Math.sin(t * 17)) * 0.04, Math.cos(t * 19) * 0.03); } };
  },
  fire: (c) => {
    const g = new THREE.Group(); const outer = c ?? "#ff2e0a";
    // stones ring
    const sr = seeded(3); for (let i = 0; i < 8; i++) { const a = (i / 8) * PI * 2 + 0.2; sp(g, 0.06, i % 2 ? "#8a93a0" : "#a7afbb", Math.cos(a) * 0.3, 0.035, Math.sin(a) * 0.3, [1.2, 0.7, 1 + sr() * 0.3], 10); }
    // log pile
    const log = (a: number, y: number, len: number, col: string) => {
      const k = new THREE.Group(); k.rotation.y = a; k.position.y = y; g.add(k);
      cy(k, 0.05, 0.05, len, col, 0, 0, 0, [0, 0, PI / 2], 12);
      for (const s of [-1, 1]) cy(k, 0.04, 0.04, 0.012, "#e6b57a", s * len / 2, 0, 0, [0, 0, PI / 2], 12);
    };
    log(0.55, 0.05, 0.46, "#7a4a28"); log(-0.55, 0.05, 0.46, "#6b3f22"); log(1.57, 0.14, 0.4, "#85522c");
    // flames: teardrop lathes in three layers, each on a pivot at its base
    const drop = (h: number, w: number): [number, number][] => { const o: [number, number][] = [[0, 0]]; for (let i = 1; i <= 14; i++) { const s = i / 14; o.push([w * Math.pow(Math.sin(PI * Math.pow(s, 0.72)), 0.85), s * h]); } o[14][0] = 0.002; return o; };
    type F = { piv: THREE.Group; ph: number; sp: number; amp: number };
    const fl: F[] = [];
    const defs: [number, number, number, number][] = [[0, 0, 0.78, 0.2], [-0.14, 0.02, 0.5, 0.14], [0.15, -0.02, 0.56, 0.15], [-0.07, 0.07, 0.34, 0.1], [0.08, 0.08, 0.3, 0.1]];
    defs.forEach(([x, z, h, w], i) => {
      const layers: [string, number, number, number, boolean][] = [[outer, 1, 1, 0, true], ["#ff9a1a", 0.8, 0.72, 0.035, false], ["#ffe45c", 0.5, 0.45, 0.07, false]];
      const piv = new THREE.Group(); piv.position.set(x, 0.12, z); g.add(piv);
      layers.forEach(([colr, hk, wk, zo, ol], li) => put(piv, new THREE.LatheGeometry(drop(h * hk, w * wk).map((p) => new THREE.Vector2(p[0], p[1])), 20), dbl(glowMat(colr, li === 0 ? 1.7 : li === 1 ? 1.9 : 2.2)), 0, 0, zo, [0, 0, 0], [1, 1, 0.55 + li * 0.1], ol));
      fl.push({ piv, ph: i * 1.9, sp: 9 + i * 2.1, amp: 0.1 + (i === 0 ? 0 : 0.04) });
    });
    // embers
    const em: THREE.Mesh[] = []; for (let i = 0; i < 7; i++) em.push(sp(g, 0.014, glowMat("#ffc23a", 2.6), 0, 0.5, 0, undefined, 6));
    return { g, tick: (t) => {
      fl.forEach((f, i) => { const k = 1 + 0.13 * Math.sin(t * f.sp + f.ph) + 0.06 * Math.sin(t * 2.3 * f.sp + f.ph * 2); f.piv.scale.set(1 - (k - 1) * 0.6, k, 1 - (k - 1) * 0.6); f.piv.rotation.z = Math.sin(t * (4 + i) + f.ph) * f.amp; f.piv.rotation.x = Math.cos(t * (3 + i * 0.7) + f.ph) * 0.05; });
      em.forEach((e, i) => { const k = (t * 0.7 + i / 7) % 1; e.position.set(Math.sin(k * 7 + i * 2.3) * 0.14, 0.45 + k * 0.6, Math.cos(k * 5 + i) * 0.06); e.scale.setScalar(Math.max(0.05, 1 - k)); });
    } };
  },
  camera: (c) => {
    const g = new THREE.Group(); const col = c ?? "#26262e";
    rbx(g, 0.15, 0.1, 0.08, 0.015, col, 0, 0.05, 0); bx(g, 0.05, 0.03, 0.05, col, -0.03, 0.115, 0.0); bx(g, 0.04, 0.012, 0.02, "#dde", 0.04, 0.106, 0, [0, 0, 0]);
    cy(g, 0.048, 0.05, 0.05, "#14141a", 0, 0.055, 0.065, [PI / 2, 0, 0], 24); cy(g, 0.036, 0.036, 0.03, "#2a2a32", 0, 0.055, 0.1, [PI / 2, 0, 0], 20);
    sp(g, 0.034, toonMat("#3a6bd8", { emissive: "#3a6bd8", emissiveIntensity: 1.0 }), 0, 0.055, 0.112, [1, 1, 0.5], 16); sp(g, 0.012, "#ffffff", -0.012, 0.067, 0.12, [1, 1, 0.4], 6);
    cy(g, 0.012, 0.012, 0.012, "#e5262f", 0.055, 0.108, 0.0, undefined, 8); bx(g, 0.03, 0.03, 0.005, glowMat("#fff6c0", 1.5), -0.05, 0.08, 0.042);
    bx(g, 0.026, 0.07, 0.06, "#14141a", 0.07, 0.05, 0.0).visible = false;
    return { g };
  },
};

function arrow(col: string, dir: 1 | -1): Built {
  const g = new THREE.Group();
  const m = ext(g, [[0, 0.5], [0.52, -0.05], [0.2, -0.05], [0.2, -0.5], [-0.2, -0.5], [-0.2, -0.05], [-0.52, -0.05]], 0.2, toonMat(col, { emissive: col, emissiveIntensity: 0.7 }), 0, 0.55, 0, [0, 0, dir > 0 ? 0 : PI], 0.05);
  const gl = new THREE.Group(); g.add(gl); void gl;
  return { g, tick: (t) => { const k = 1 + 0.06 * Math.sin(t * 5); m.scale.set(k, k, 1); m.position.y = 0.55 + dir * Math.sin(t * 3) * 0.04; } };
}

// rough sizes help pick outline widths before the object exists
const OLW = (n: ThingName): number => {
  const big: Partial<Record<ThingName, number>> = { house: 0.14, factory: 0.3, stadium: 0.9, plane: 0.25, yacht: 0.18, bus: 0.07, truck: 0.07, car: 0.04, sportscar: 0.04, rocket: 0.04, rocketshoes: 0.012, hoop: 0.03, shovel: 0.012, pickaxe: 0.012, tv: 0.012, satellite: 0.02, robot: 0.018, arrowup: 0.025, arrowdown: 0.025, chart: 0.012, fire: 0.01, pizza: 0.006, drone: 0.006, crate: 0.012, box: 0.01, giantshovel: 0.03, eiffeltower: 0.008, noodlecup: 0.004, dome: 0.03, chatbot: 0.006, fountain: 0.012 };
  return big[n] ?? 0.0035;
};

/** a clean white sign card with the word, for things that exist nowhere (code-built or model library) */
const wordSign = (word: string): Thing => {
  const g = new THREE.Group(), W = 1100, H = 700, w = 0.9, h = (w * H) / W;
  const tex = drawCard({ text: word.toUpperCase().slice(0, 18), kind: "white", fg: "#1b1b24" }, W, H);
  const m = new THREE.Mesh(new THREE.PlaneGeometry(w, h), new THREE.MeshBasicMaterial({ map: tex, transparent: true, toneMapped: false, side: THREE.DoubleSide }));
  m.position.y = h / 2; g.add(m);
  const root = new THREE.Group(); root.add(g);
  return { root, size: w };  // size = width, so `fit` is the sign's width
};

export const isCodeThing = (name: string) => Object.prototype.hasOwnProperty.call(B, name);

/** code-built things win; then the CC0 model library (models.ts, must be preloaded); else a word sign. size = height
 *  for code-built things, longest side for library models */
export const makeThing = (name: string, opts: { color?: string; text?: string; flat?: boolean } = {}): Thing => {
  if (!isCodeThing(name)) {
    if (hasModel(name)) {
      const m = makeModelGroup(name);
      if (m) { const root = new THREE.Group(); root.add(m); return { root, size: MODEL_SIZE }; }
    }
    return wordSign(name.replace(/[_-]+/g, " "));
  }
  OW = OLW(name as ThingName);
  const b = B[name as ThingName](opts.color, opts.text);
  const root = new THREE.Group(); root.add(b.g);
  const box = new THREE.Box3(); const tmp = new THREE.Box3();
  b.g.updateMatrixWorld(true);
  b.g.traverse((o) => {
    const me = o as THREE.Mesh; if (!me.isMesh || (me.parent as THREE.Mesh)?.isMesh) return;
    let p: THREE.Object3D | null = me; let skip = false; while (p) { if (p.userData.skip) skip = true; p = p.parent; }
    if (skip || !me.visible) return;
    me.geometry.computeBoundingBox(); tmp.copy(me.geometry.boundingBox!).applyMatrix4(me.matrixWorld); box.union(tmp);
  });
  if (box.isEmpty()) box.set(new THREE.Vector3(), new THREE.Vector3(0, 0.1, 0));
  const size0 = Math.max(0.01, box.max.y - box.min.y);
  if (opts.flat && b.g.children.length === 1 && (b.g.children[0] as THREE.Group).isGroup) {
    // Dec 11 w18 (switch w17 sheet: stacked consoles each carried the display tilt (0.5 rad, yaw -0.35) = a zig-zag of copies at angles): a STACKED copy lies flat and square (one wrapper group = the display tilt: zeroed), grounded again; `size` stays the tilted height so the copy keeps its scale
    b.g.children[0].rotation.set(0, 0, 0); b.g.updateMatrixWorld(true); box.makeEmpty();
    b.g.traverse((o) => { const me = o as THREE.Mesh; if (!me.isMesh || (me.parent as THREE.Mesh)?.isMesh) return; let p: THREE.Object3D | null = me; let skip = false; while (p) { if (p.userData.skip) skip = true; p = p.parent; } if (skip || !me.visible) return; me.geometry.computeBoundingBox(); tmp.copy(me.geometry.boundingBox!).applyMatrix4(me.matrixWorld); box.union(tmp); });
    if (box.isEmpty()) box.set(new THREE.Vector3(), new THREE.Vector3(0, 0.1, 0));
    b.g.position.y -= box.min.y;
    return { root, size: size0, tick: b.tick };
  }
  b.g.position.y -= box.min.y;
  return { root, size: size0, tick: b.tick };
};
