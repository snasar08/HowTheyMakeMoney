// Dec 3 style 3 WORLD (pipeline/world_format.py): every line is a literal picture at world scale, in the COMPANY'S OWN dressed world,
// joined by ONE continuous camera track. The whole Short is a single scene (cached per script): one pad ("island") per line along a route,
// each with the line's set-piece (earth, rings of the story's prop, a prop mountain, a prop line, a question mark, a big thing, a sign),
// the company HQ behind it (brand colours + name as plain text, products as decor) and a small hero who DOES something. The camera is a
// pure function of the absolute frame: push / orbit / pullout / fly around the piece, then a smooth transit to the next pad.
import * as THREE from "three";
import { toonMat, glowMat, seeded, canvasTex } from "./common";
import { makeThing, isCodeThing } from "./things3d";
import { makeChar } from "./char";
import type { Char, Look } from "./char";
import type { Pov3, CamOut } from "./pov3d";
import { capLayout } from "./worldcap";
import { makeBackdrop } from "./worldbd";

type V3 = [number, number, number];
export type WLine = { /** Dec 12 w36: the story prop the picture word names (python world_lines); the orbit view's line is a row of it */ named?: string; tilt?: boolean; /** plan-time act phase (s): added to the hero's act clock so the shots of the line cut onto his WORK, not onto the walk back (pipeline/world_plan.py) */ ph?: number; /** camera-side distance of the hero from the pad centre (python PIECE_HO) */ ho?: number; a: number; n: number; move: string; pic: string; label: string; word: string; R: number; ch: number; verb: string; variant: number; /** label height (unused: the caption is a 2D overlay now) */ ly?: number; /** the camera azimuth round the pad of this line's first shot: the hero's act and every shot of the line are framed from it */ phiL?: number; /** the line measures a distance: a thing gets a measuring tower beside it */ meas?: boolean; /** wide-shot distance factor (quality-gate autofix) */ wk?: number; /** round 6 scale_order: this line's distance divided by the previous distance line's (python world_lines); the piece shows the earlier quantity as a reference next to it, in proportion */ qratio?: number; /** round 7: this line's distance in metres, its camera scale class (hand / human / far / orbit), far = a tower of 1-100 km stands beside a labelled Everest; the earlier number's text label (+ its name: EVEREST) */ qv?: number; cls?: string; far?: boolean; qlabel?: string; qname?: string; /** Dec 13 w61 (Sam: Shorts must be FUN): the line's GAG act: topple (bricks tumble off the tower toward him) / buried (copies rain into a heap behind him) / overflow (the vehicle is too small, copies spill over its sides); python world_lines passes the script's "gag" */ gag?: string; /** round 9 scale ladder: this line's backdrop (python assign_backdrops: room / street / skyline / coast / fields / orbit, "" = the global sky) */ bd?: string };
export type WPart = { a: number; n: number; line: number; kind: "wide" | "act" | "insert"; off: number; side: number; /** round 8 composition of an act shot (python world_parts): background / camera height / hero position in the frame / size class */ comp?: { bg: string; h: string; pos: string; size: string }; /** Dec 17 (pf8): an insert's own framing levers, so a close-up that looks like an earlier shot can be told apart: camera distance multiplier and elevation (fraction of the distance) */ ik?: number; ie?: number; /** Dec 17 (pf8): a wide shot's own distance multiplier on top of its line's wk (a wide that looks like an earlier shot is framed nearer / further) */ wk?: number };
export type WTheme = { /** sky body: the Moon, a sun or stars only */ body?: string; /** lighting lift added by the face-brightness gate autofix */ lift?: number; sky: string[]; pad: string; rim: string; cols: string[]; tod: string; stars: boolean; deco: string[]; prop: string; decor?: string[]; text: string; walls?: string[]; hq: string; shape?: number; center?: string; details?: string[]; extra?: string[]; land: string[]; sun: string; seed: number };
export type WorldFull = { theme: WTheme; lines: WLine[]; look: Look; track: number[][]; step: number; parts: WPart[] };

const PI = Math.PI;
const clamp = (x: number, a = 0, b = 1) => Math.max(a, Math.min(b, x));
const sm = (x: number) => { x = clamp(x); return x * x * (3 - 2 * x); };
const lerp = (a: number, b: number, k: number) => a + (b - a) * k;
const pop = (x: number) => (x <= 0 ? 0.001 : x >= 1 ? 1 : 1 + 2.2 * (x - 1) ** 3 + 1.2 * (x - 1) ** 2);
const T = toonMat;
const HERO_K = 2.9;                  // the hero is small next to the piece but readable
const SPACING = 44, PAD_R = 13;
let skyMoon: THREE.Object3D | undefined;      // the sky dome's Moon mesh (set by makeWorld's sky): the Moon line's payoff box includes it
const MOON_BEARING = 0.68, SKY_R = 690, MOON_ELEV = Math.atan(0.47);   // MOON_ELEV: elevation (rad, 25 degrees) of the Moon's centre above the horizon (sky placement ey = 0.47 SKY_R) and the lean of the tower beam that climbs to it   // the sky Moon / sun sit at this camera heading (radians from -z toward -x; tilt lines push with yaw 0.8 -> 0.56) and 25 degrees up

const ms = (p: THREE.Object3D, g: THREE.BufferGeometry, m: THREE.Material, x = 0, y = 0, z = 0) => { const o = new THREE.Mesh(g, m); o.position.set(x, y, z); p.add(o); return o; };
const bx = (p: THREE.Object3D, w: number, h: number, d: number, m: THREE.Material, x = 0, y = 0, z = 0) => ms(p, new THREE.BoxGeometry(w, h, d), m, x, y, z);
const cy = (p: THREE.Object3D, rt: number, rb: number, h: number, m: THREE.Material, x = 0, y = 0, z = 0, seg = 20) => ms(p, new THREE.CylinderGeometry(rt, rb, h, seg), m, x, y, z);
const sp = (p: THREE.Object3D, r: number, m: THREE.Material, x = 0, y = 0, z = 0) => ms(p, new THREE.SphereGeometry(r, 20, 14), m, x, y, z);

const dim = (c: string, k: number) => "#" + new THREE.Color(c).multiplyScalar(k).getHexString();
const lum = (c: string) => { const o = new THREE.Color(c); return 0.3 * o.r + 0.59 * o.g + 0.11 * o.b; };

/** plain text on a board (the company name only, never a logo) */
const textPlane = (text: string, w: number, h: number, bg: string | null, fg: string, edge?: string): THREE.Mesh => {
  const W = 512, H = Math.round(512 * h / w);
  const tex = canvasTex(W, H, (g) => {
    if (bg) { g.fillStyle = bg; g.fillRect(0, 0, W, H); if (edge) { g.strokeStyle = edge; g.lineWidth = 12; g.strokeRect(8, 8, W - 16, H - 16); } }
    g.fillStyle = fg; g.textAlign = "center"; g.textBaseline = "middle";
    let fs = H * 0.62; g.font = `900 ${fs}px Arial Black, Arial, sans-serif`;
    while (g.measureText(text).width > W * 0.9 && fs > 10) { fs *= 0.92; g.font = `900 ${fs}px Arial Black, Arial, sans-serif`; }
    g.lineWidth = fs * 0.12; g.strokeStyle = "#0b0b10"; if (!bg) g.strokeText(text, W / 2, H / 2 + fs * 0.04);
    g.fillText(text, W / 2, H / 2 + fs * 0.04);
  });
  const m = new THREE.Mesh(new THREE.PlaneGeometry(w, h), new THREE.MeshBasicMaterial({ map: tex, transparent: !bg, toneMapped: false, depthWrite: !!bg }));
  m.renderOrder = bg ? 1 : 20; return m;
};

/** BADGE (Sam Dec 3: no real or look-alike logos): the brand's colours + a GENERIC symbol (star / bolt / hexagon / diamond / ring / triangle, picked from the name) + the name as plain text */
const SYMS = ["star", "bolt", "hex", "diamond", "ring", "triangle"];
const badgePlane = (text: string, w: number, h: number, bg: string, fg: string, edge: string, seed: number): THREE.Mesh => {
  const W = 512, H = Math.round(512 * h / w), sym = SYMS[seed % SYMS.length];
  const tex = canvasTex(W, H, (g) => {
    g.fillStyle = bg; g.fillRect(0, 0, W, H); g.strokeStyle = edge; g.lineWidth = 12; g.strokeRect(8, 8, W - 16, H - 16);
    const cx = H * 0.5, cyy = H / 2, r = H * 0.3; g.fillStyle = edge; g.beginPath();
    if (sym === "star") for (let k = 0; k < 10; k++) { const a = -PI / 2 + k * PI / 5, rr = k % 2 ? r * 0.45 : r; g.lineTo(cx + Math.cos(a) * rr, cyy + Math.sin(a) * rr); }
    else if (sym === "bolt") { g.moveTo(cx + r * 0.2, cyy - r); g.lineTo(cx - r * 0.5, cyy + r * 0.1); g.lineTo(cx, cyy + r * 0.1); g.lineTo(cx - r * 0.2, cyy + r); g.lineTo(cx + r * 0.55, cyy - r * 0.2); g.lineTo(cx + r * 0.05, cyy - r * 0.2); }
    else if (sym === "hex") for (let k = 0; k < 6; k++) { const a = k * PI / 3; g.lineTo(cx + Math.cos(a) * r, cyy + Math.sin(a) * r); }
    else if (sym === "diamond") { g.moveTo(cx, cyy - r); g.lineTo(cx + r * 0.75, cyy); g.lineTo(cx, cyy + r); g.lineTo(cx - r * 0.75, cyy); }
    else if (sym === "ring") { g.arc(cx, cyy, r, 0, PI * 2); g.arc(cx, cyy, r * 0.55, 0, PI * 2, true); }
    else { g.moveTo(cx, cyy - r); g.lineTo(cx + r, cyy + r * 0.8); g.lineTo(cx - r, cyy + r * 0.8); }
    g.closePath(); g.fill("evenodd");
    g.fillStyle = fg; g.textAlign = "center"; g.textBaseline = "middle";
    let fs = H * 0.5; g.font = `900 ${fs}px Arial Black, Arial, sans-serif`;
    const maxW = W - H * 1.15; while (g.measureText(text).width > maxW && fs > 10) { fs *= 0.92; g.font = `900 ${fs}px Arial Black, Arial, sans-serif`; }
    g.fillText(text, H + (W - H) / 2 - H * 0.08, H / 2 + fs * 0.04);
  });
  const m = new THREE.Mesh(new THREE.PlaneGeometry(w, h), new THREE.MeshBasicMaterial({ map: tex, toneMapped: false })); m.renderOrder = 1; m.userData.sign = true; return m;
};

// ------------------------------------------------------------------ the story's props (generic shapes, theme colours)
type PropFn = (cols: string[], k: number) => THREE.Group;
const PROPS: Record<string, PropFn> = {
  can: (c) => { const g = new THREE.Group(), body = c[0] === "#ffffff" ? (c[1] ?? "#c9ced6") : c[0], band = c.find((x) => x !== body && lum(x) > 0.5) ?? "#ffffff";   // round 3: reads as a CAN: body + label band, shoulder, silver lid with a rim ring, bottom rim
    cy(g, 0.36, 0.36, 1.1, T(body), 0, 0.58, 0, 16); cy(g, 0.365, 0.365, 0.26, T(band), 0, 0.58, 0, 16); cy(g, 0.3, 0.36, 0.1, T("#d7dbe2"), 0, 1.18, 0, 16); cy(g, 0.3, 0.3, 0.03, T("#eef1f5"), 0, 1.24, 0, 16);
    ms(g, new THREE.TorusGeometry(0.3, 0.04, 6, 16), T("#aeb4bd"), 0, 1.245, 0).rotation.x = PI / 2; cy(g, 0.33, 0.36, 0.06, T("#aeb4bd"), 0, 0.03, 0, 16); return g; },
  donut: (c, k) => { const g = new THREE.Group(); const a = ms(g, new THREE.TorusGeometry(0.5, 0.22, 10, 18), T("#d9a066"), 0, 0.3, 0); a.rotation.x = PI / 2; const b = ms(g, new THREE.TorusGeometry(0.5, 0.2, 10, 18), T(c[k % c.length]), 0, 0.4, 0); b.rotation.x = PI / 2; return g; },
  brick: (c, k) => { const g = new THREE.Group(); const col = T(c[k % c.length]); bx(g, 1.1, 0.6, 0.7, col, 0, 0.3, 0); cy(g, 0.14, 0.14, 0.14, col, -0.28, 0.67, 0, 8); cy(g, 0.14, 0.14, 0.14, col, 0.28, 0.67, 0, 8); return g; },
  candy: (c, k) => { const g = new THREE.Group(); const m = sp(g, 0.42, T(c[k % c.length]), 0, 0.3, 0); m.scale.y = 0.62; return g; },
  // Dec 12 w40: a chocolate KISS-style drop (silver foil TEARDROP: wide flat base, round shoulder, pointed peak, plus a small white paper plume standing on the tip, brand-colour stripe on it): shape + colours only, no logo; ~0.86 tall, base 0.7 wide
  kiss: (c, k) => { const g = new THREE.Group(), foil = c.find((x) => x.toLowerCase() !== "#ffffff" && lum(x) > 0.5 && lum(x) < 0.9) ?? "#c9ced6", ink = c.find((x) => lum(x) < 0.3) ?? "#5c2e1a";
    const prof = [[0, 0], [0.36, 0], [0.4, 0.06], [0.38, 0.16], [0.3, 0.28], [0.19, 0.42], [0.1, 0.54], [0.05, 0.62], [0, 0.67]].map(([x, y]) => new THREE.Vector2(x, y));
    ms(g, new THREE.LatheGeometry(prof, 18), T(dim(foil, 0.2)), 0, 0, 0); cy(g, 0.41, 0.41, 0.05, T(ink), 0, 0.025, 0, 18);
    bx(g, 0.03, 0.26, 0.2, T("#f4f0e6"), 0, 0.78, 0).rotation.z = 0.12; bx(g, 0.034, 0.05, 0.14, T(ink), 0.005, 0.8, 0).rotation.z = 0.12; return g; },
  cookie: () => { const g = new THREE.Group(); cy(g, 0.55, 0.55, 0.14, T("#2a1a14"), 0, 0.1, 0, 20); cy(g, 0.5, 0.5, 0.1, T("#fff4e0"), 0, 0.24, 0, 20); cy(g, 0.55, 0.55, 0.14, T("#2a1a14"), 0, 0.38, 0, 20); return g; },
  coin: (c, k) => { const g = new THREE.Group(); cy(g, 0.5, 0.5, 0.12, T(c[k % c.length]), 0, 0.5, 0, 22).rotation.x = PI / 2; return g; },
  card: (c, k) => { const g = new THREE.Group(); bx(g, 0.9, 1.25, 0.06, T(c[k % c.length]), 0, 0.65, 0); bx(g, 0.9, 0.18, 0.07, T(c[(k + 1) % c.length]), 0, 0.9, 0); return g; },
  box: (c, k) => { const g = new THREE.Group(); bx(g, 1, 0.8, 0.9, T("#c9a36b"), 0, 0.4, 0); bx(g, 1.02, 0.12, 0.25, T(c[k % c.length]), 0, 0.82, 0); return g; },
  // Dec 12 w36: a real low-poly CRAYON (brand colour wax body, paper wrap band, cone tip), upright 1.0 tall (the orbit view lays a row of them side by side)
  crayon: (c, k) => { const g = new THREE.Group(), cs = c.filter((x) => x.toLowerCase() !== "#ffffff"), col = (cs.length ? cs : c)[k % (cs.length ? cs.length : c.length)];
    cy(g, 0.17, 0.17, 0.72, T(col), 0, 0.36, 0, 8); cy(g, 0.185, 0.185, 0.3, T("#f4ead2"), 0, 0.38, 0, 8); cy(g, 0.186, 0.186, 0.05, T(dim(col, 0.7)), 0, 0.5, 0, 8); cy(g, 0.186, 0.186, 0.05, T(dim(col, 0.7)), 0, 0.26, 0, 8);
    cy(g, 0.03, 0.17, 0.28, T(col), 0, 0.86, 0, 8); return g; },
  // Dec 12 w36: a generic ketchup-style BOTTLE (body in the brand colour, pale label band with a plain colour badge disc, shoulder, neck, cap): shape + colours only, no logo
  bottle: (c, k) => { const g = new THREE.Group(), body = c[k % c.length] === "#ffffff" ? c[0] : c[k % c.length], pale = c.find((x) => x !== body && lum(x) > 0.7) ?? "#f4f0e6", acc = c.find((x) => x !== body && x !== pale && lum(x) <= 0.7) ?? "#2e7d32";
    cy(g, 0.3, 0.3, 0.72, T(body), 0, 0.36, 0, 12); cy(g, 0.308, 0.308, 0.3, T(pale), 0, 0.36, 0, 12); cy(g, 0.12, 0.12, 0.02, T(acc), 0, 0.36, 0.31, 12).rotation.x = PI / 2;
    cy(g, 0.13, 0.3, 0.26, T(body), 0, 0.85, 0, 12); cy(g, 0.13, 0.13, 0.12, T(body), 0, 1.04, 0, 10); cy(g, 0.17, 0.17, 0.14, T(acc), 0, 1.17, 0, 10); return g; },
  // Dec 12 w39: a low-poly SNEAKER (white rubber sole + toe cap, brand colour upper, tongue, laces, heel tab), toe toward +x, ~1.0 long: shape + colours only, no logo
  sneaker: (c, k) => { const g = new THREE.Group(), cs = c.filter((x) => x.toLowerCase() !== "#ffffff"), col = (cs.length ? cs : ["#d62828"])[k % (cs.length || 1)], acc = (cs.length > 1 ? cs[(k + 1) % cs.length] : "#1d2026");
    bx(g, 1.0, 0.12, 0.38, T("#f4f0e6"), 0, 0.06, 0); bx(g, 0.34, 0.2, 0.4, T("#f4f0e6"), 0.33, 0.16, 0); bx(g, 0.62, 0.3, 0.34, T(col), -0.12, 0.27, 0); bx(g, 0.34, 0.22, 0.34, T(col), 0.3, 0.23, 0);
    bx(g, 0.2, 0.44, 0.3, T(col), -0.36, 0.34, 0); bx(g, 0.2, 0.3, 0.26, T(acc), 0.02, 0.5, 0); bx(g, 0.26, 0.04, 0.3, T("#ffffff"), 0.12, 0.44, 0); bx(g, 0.04, 0.2, 0.2, T(acc), -0.47, 0.34, 0); return g; },
  // Dec 12 w39: a chunky low-poly TOY CAR (brand colour body, glass cabin, 4 wheels with hubs), nose toward +x, ~1.0 long
  toycar: (c, k) => { const g = new THREE.Group(), cs = c.filter((x) => x.toLowerCase() !== "#ffffff"), col = (cs.length ? cs : ["#e63946"])[k % (cs.length || 1)];
    bx(g, 1.0, 0.22, 0.46, T(col), 0, 0.26, 0); bx(g, 0.52, 0.2, 0.4, glowMat("#bfe6ff", 0.5), -0.06, 0.46, 0); bx(g, 0.5, 0.05, 0.42, T(dim(col, 0.8)), 0.1, 0.38, 0);
    for (const x of [-0.3, 0.3]) for (const z of [-0.25, 0.25]) { cy(g, 0.13, 0.13, 0.1, T("#1d2026"), x, 0.14, z, 10).rotation.x = PI / 2; cy(g, 0.06, 0.06, 0.12, T("#c9ced6"), x, 0.14, z, 8).rotation.x = PI / 2; }
    return g; },
  handheld: (c, k) => { const g = new THREE.Group(), a = c[k % c.length], b = c[(k + 1) % c.length], br = (x: string) => (lum(x) < 0.18 ? "#e8e8f0" : x); bx(g, 1.15, 0.7, 0.12, T("#1d2026"), 0, 0.5, 0); bx(g, 1.0, 0.56, 0.02, glowMat("#9fdcff", 0.8), 0, 0.5, 0.07); bx(g, 0.26, 0.7, 0.12, T(br(a)), -0.7, 0.5, 0); bx(g, 0.26, 0.7, 0.12, T(br(b)), 0.7, 0.5, 0); return g; },
  gpu: (c) => { const g = new THREE.Group(); bx(g, 1.5, 0.12, 0.7, T("#14161a"), 0, 0.35, 0); bx(g, 1.3, 0.3, 0.6, T("#23262c"), 0, 0.55, 0); for (const x of [-0.35, 0.35]) cy(g, 0.22, 0.22, 0.08, glowMat(c[0], 1.6), x, 0.72, 0, 16); return g; },
};
const unit = (name: string, cols: string[], k: number, h = 1.2, flat = false): THREE.Group => {
  if (PROPS[name]) return PROPS[name](cols, k);
  if (isCodeThing(name)) {
    const th = makeThing(name, { flat }), g = new THREE.Group(), s = h / th.size;
    // Dec 11 (w15, owner: loose controllers on the floor round his feet, switch / console copies): a copy of the story's prop is the console ALONE - the thing's loose pad (named "pad" in things3d) is the floor litter (it lay beside every copy). Dropped before the scale is measured
    const pads: THREE.Object3D[] = []; th.root.traverse((o) => { if (o.name === "pad") pads.push(o); }); pads.forEach((o) => o.parent?.remove(o));
    th.root.scale.setScalar(s); g.add(th.root); return g;
  }
  throw new Error("WORLD: missing library part '" + name + "' (no generic box: add a procedural part, see content/ROUTINE.md)");   // round 3: never a stand-in prop
};

// ------------------------------------------------------------------ the company's HQ, behind the pad (brand colours + plain-text name + products)
const winTex = (bg: string, lit: string, dark: string) => canvasTex(128, 256, (g) => { g.fillStyle = bg; g.fillRect(0, 0, 128, 256); const r = seeded(bg.charCodeAt(2) + 11); for (let y = 8; y < 250; y += 24) for (let x = 8; x < 120; x += 28) { g.fillStyle = r() < 0.55 ? lit : dark; g.fillRect(x, y, 18, 14); } });
/** the main building body: its SHAPE (tower / round tower / stepped / sawtooth hall) comes from the company name, so two companies never share a silhouette */
const massing = (g: THREE.Group, shape: number, w: number, h: number, d: number, m: THREE.Material, roof: THREE.Material) => {
  if (shape === 1) { cy(g, w * 0.42, w * 0.45, h, m, 0, h / 2, 0, 28); cy(g, w * 0.46, w * 0.46, 0.8, roof, 0, h + 0.4, 0, 28); }
  else if (shape === 2) { for (let k = 0; k < 3; k++) { const f = 1 - k * 0.26; bx(g, w * f, h / 3, d * f, m, 0, h / 6 + k * h / 3, 0); bx(g, w * f + 0.6, 0.5, d * f + 0.6, roof, 0, (k + 1) * h / 3, 0); } }
  else if (shape === 3) { bx(g, w * 1.15, h * 0.55, d, m, 0, h * 0.275, 0); for (let k = 0; k < 4; k++) { const wd = ms(g, new THREE.ConeGeometry(d * 0.62, w * 0.28, 3), roof, -w * 0.4 + k * w * 0.27, h * 0.55 + 1.6, 0); wd.rotation.set(PI / 2, 0, PI / 2); wd.scale.set(1, 1, 0.7); } }
  else { bx(g, w, h, d, m, 0, h / 2, 0); bx(g, w + 0.6, 0.8, d + 0.6, roof, 0, h + 0.4, 0); }
};
/** real HQ details named by the script's brand block */
const hqDetail = (g: THREE.Group, name: string, th: WTheme, x: number, rnd: () => number) => {
  const c = th.cols, hi = c[2] ?? c[0], z = 13.5;
  switch (name) {
    case "jars": for (let k = 0; k < 3; k++) { cy(g, 1.5, 1.5, 3.2, new THREE.MeshToonMaterial({ color: "#dff4ff", transparent: true, opacity: 0.45 }), x + k * 3.6, 1.6, z, 16); for (let q = 0; q < 14; q++) sp(g, 0.5, T(c[(q + k) % c.length]), x + k * 3.6 + (rnd() - 0.5) * 1.6, 0.6 + rnd() * 2, z + (rnd() - 0.5) * 1.6); } break;
    case "sorter": { bx(g, 4, 5, 3, T("#d7dbe2"), x, 3.5, z); for (let k = 0; k < Math.min(6, c.length); k++) { bx(g, 0.9, 1.4, 1.2, T(c[k]), x - 2.2 + k * 0.9, 0.7, z + 2.2); bx(g, 0.35, 2.4, 0.35, T(c[k]), x - 2.2 + k * 0.9, 2.2, z + 1.6).rotation.x = 0.5; } break; }
    case "conveyor": { bx(g, 14, 0.5, 1.6, T("#3a3f4a"), x, 1, z); for (let k = 0; k < 6; k++) { const p = unit(th.prop, c, k, 1.1); p.position.set(x - 5.5 + k * 2.2, 1.25, z); g.add(p); } break; }
    case "screens": for (let k = 0; k < 2; k++) { const t = badgePlane(k ? th.text : (th.walls ?? [th.text])[0], 5.5, 3.1, dim(c[0], 0.3), hi, hi, th.seed >> 2); t.position.set(x + k * 6.3, 3.6, z + 0.2); g.add(t); cy(g, 0.15, 0.15, 3, T("#222"), x + k * 6.3, 1.5, z - 0.1, 6); } break;
    case "racks": for (let k = 0; k < 4; k++) { bx(g, 1.8, 5, 1.8, T("#101216"), x + k * 2.2, 2.5, z); bx(g, 0.25, 4, 0.1, glowMat(c[k % c.length], 1.6), x + k * 2.2, 2.5, z + 0.95); } break;
    case "helipad": { cy(g, 4, 4, 0.3, T("#3a3f4a"), x, 0.2, z, 24); cy(g, 3.2, 3.2, 0.34, glowMat(hi, 0.9), x, 0.22, z, 24); const h = textPlane("H", 3, 3, null, "#ffffff"); h.rotation.x = -PI / 2; h.position.set(x, 0.5, z); g.add(h); break; }
    case "flag": { cy(g, 0.12, 0.12, 9, T("#c9ced6"), x, 4.5, z, 6); bx(g, 4, 2.4, 0.1, T(c[0]), x + 2, 8, z); bx(g, 4, 0.8, 0.12, T(hi), x + 2, 8, z); break; }
    case "antenna": { cy(g, 0.15, 0.4, 14, T("#9aa3b0"), x, 7, z, 6); sp(g, 0.5, glowMat("#ff3b3b", 1.6), x, 14.2, z); break; }
    case "trophy": { const p = unit("trophy", c, 0, 3.2); p.position.set(x, 0.6, z); g.add(p); break; }
    default: { const p = unit(name, c, 0, 2.6); p.position.set(x, 0.1, z); g.add(p); }
  }
};
const hqBuild = (kind: string, th: WTheme, i: number, rnd: () => number): THREE.Group => {
  const g = new THREE.Group(), c = th.cols, main = c[0], alt = c[1] ?? c[0], hi = c[2] ?? c[0];
  const dark = lum(main) < 0.35 ? main : dim(main, 0.35), wall = lum(main) < 0.35 ? dim(main, 1.6) : main;
  const wt = (th.walls ?? [th.text])[i % (th.walls ?? [th.text]).length] || th.text;
  const sign = (w: number, h: number, x: number, y: number, z: number) => {
    const s = badgePlane(wt, w, h, dark, lum(hi) > 0.25 ? hi : "#ffffff", hi, th.seed >> 2); s.position.set(x, y, z); g.add(s);
  };
  const screens = (n: number, x0: number, y: number, z: number, w: number) => { for (let k = 0; k < n; k++) { const t = badgePlane(k % 2 ? th.text : (th.walls ?? [th.text])[k % (th.walls ?? [th.text]).length], w, w * 0.56, dark, hi, hi, th.seed >> 2); t.position.set(x0 + k * (w + 1.2), y, z); g.add(t); } };
  switch (kind) {
    case "lab": {   // low black hall, glowing screens with the name, server racks, big GPUs on plinths
      massing(g, th.shape ?? 0, 34, 9, 12, T(dark), glowMat(hi, 1.5)); bx(g, 34.2, 0.35, 12.2, glowMat(hi, 1.4), 0, 0.3, 0);
      screens(3, -11, 5.6, 6.15, 8.5); sign(18, 4.4, 0, 12.2, 5.5);
      for (let k = 0; k < 5; k++) { bx(g, 2.4, 6, 2.4, T("#101216"), -17 + k * 2.9, 3, 9.5); bx(g, 0.3, 4.8, 0.1, glowMat(k % 2 ? alt : hi, 1.6), -17 + k * 2.9, 3, 10.75); }
      break; }
    case "factory": {  // sheds, chimneys, a conveyor with the products riding it
      massing(g, th.shape ?? 0, 30, 9, 12, T(wall), T(alt)); for (const x of [-10, 4]) cy(g, 1.6, 2, 15, T(hi), x, 11, -2);
      sign(18, 4.4, 0, 6.3, 6.15);
      bx(g, 32, 0.6, 2.2, T("#3a3f4a"), 0, 1.2, 8); for (let k = 0; k < 9; k++) { const p = unit(th.prop, c, k, 1.4); p.position.set(-14 + k * 3.5, 1.5, 8); g.add(p); }
      break; }
    case "studio": {   // stage box, big screen with the name, spot lights
      bx(g, 30, 12, 12, T(dark), 0, 6, 0); bx(g, 26, 8, 0.4, glowMat(dim(hi, 0.55), 1.2), 0, 6.5, 6.2);
      sign(20, 5, 0, 7, 6.5); for (const x of [-12, -4, 4, 12]) { cy(g, 0.3, 0.3, 4, T("#222"), x, 14, 5); ms(g, new THREE.ConeGeometry(1.1, 2, 10), glowMat(c[(i + x) & 1 ? 1 : 0], 1.8), x, 11.8, 5.5).rotation.x = PI; }
      break; }
    case "store": {    // flat shop front, striped awning in brand colours, sign
      bx(g, 28, 10, 12, T(wall), 0, 5, 0); bx(g, 28, 2.4, 3, T(alt), 0, 8.8, 6.4);
      for (let k = 0; k < 14; k++) bx(g, 2, 1.8, 3.2, T(k % 2 ? hi : main), -13 + k * 2, 7.2, 7.2);
      bx(g, 18, 5, 0.3, glowMat(dim(alt, 0.5), 1), 0, 3.5, 6.1); sign(17, 3.8, 0, 10.6, 6.3);
      break; }
    default: {         // office: glass tower with the name across it, lobby
      const h = 26 + rnd() * 8, tx = winTex(wall, lum(hi) > 0.3 ? hi : "#ffe9a0", dim(wall, 0.6)); tx.wrapS = tx.wrapT = THREE.RepeatWrapping; tx.repeat.set(3, 3);
      massing(g, th.shape ?? 0, 18, h, 12, new THREE.MeshToonMaterial({ map: tx }), T(hi));
      bx(g, 12, 6, 10, T(alt === "#ffffff" ? dim(wall, 0.8) : alt), 14, 3, 1); sign(15, 3.8, 0, h * 0.62, 6.15);
      bx(g, 8, 2, 0.4, T(hi), 14, 6.8, 6.2); }
  }
  // the decor the story's props make (products as decor on plinths, never logos)
  const rr = seeded(th.seed + 5 + i);
  (th.details ?? th.extra ?? []).slice(0, 3).forEach((d, k) => hqDetail(g, d, th, -16 + k * 11 + (th.shape ?? 0) * 1.5, rr));   // 2-3 real HQ details
  if (th.center) { const p = unit(th.center, c, 0, 8); p.scale.multiplyScalar(PROPS[th.center] ? 6 : 1); p.position.set(((th.shape ?? 0) % 2 ? -1 : 1) * 13, 0, 10); cy(g, 2.6, 3, 1, T(dim(alt, 0.5)), p.position.x, 0.5, 10); p.position.y = 1; g.add(p); }   // the unique centrepiece
  (th.decor ?? [th.prop]).slice(0, 3).forEach((nm, k) => {
    const p = unit(nm, c, k, 3.4); p.position.set(-14 + k * 28 / 2, 1.2, 12); cy(g, 1.4, 1.6, 1.2, T(dim(alt, 0.6)), p.position.x, 0.6, 12);
    p.position.y = 1.2; g.add(p);
  });
  return g;
};

// ------------------------------------------------------------------ set-pieces (local origin = pad centre, y up). Camera + hero frame of every line: phiL.
// ---- Dec 7: every piece has a WIDE box (the whole compared thing + the hero), an INSERT detail point and an ACT the hero really performs
type Hero = { pos: V3; face: number; pose: string; expr?: string; /** he holds the story's prop in both hands (scale 0..1) */ held?: number; /** Dec 11 w25: the hand height (hero units above the floor) of the work he is doing: the place pose reaches down / up to it (char.ts) */ reach?: number };
type Piece = { /** Dec 12 w38: the Moon line aims its tower beam at the sky Moon, whose heading (rad) the camera of every Moon shot sets (the sky dome travels with the camera and turns with it) */ aimTo?: (heading: number) => void; /** round 10: objects the hands work with (the gate's presenting / hand contact) */ tools?: THREE.Object3D[]; /** round 10: runs after the hero is posed this frame (a reel / a tape follows his real hand) */ post?: (hero: Char, grp: THREE.Group) => void; /** round 6 scale_order: the object that IS this line's distance (h = its height in scene units, w = half width, at = pad-local base, ref = the earlier quantity drawn beside it in proportion) */ q?: { obj: THREE.Object3D; h: number; w: number; at: V3; ref?: THREE.Object3D; /** round 7: the small text label next to the earlier quantity (gate reference_visible) */ lab?: THREE.Object3D }; /** round 7 (hands_empty): the SMALL object the hands hold in the line's insert shot (visible only then); the insert frames it and the forearms grip its sides */ grip?: THREE.Group; g: THREE.Group; heroAt: (t: number, tl: number, phi: number, ho: number, tr?: number) => Hero; tick?: (t: number, tl: number, hp: V3, phi: number) => void;
  wide: { c: V3; hw: number; hh: number; /** camera elevation as a fraction of the distance (default 0.08): a landscape thing seen from higher up fills more of a portrait frame */ el?: number; /** frame the box of the named objects (piece.main) itself, not the hand-tuned c / hw / hh: the named thing fills the frame (gate payoff_small) */ fit?: boolean }; detail: { c: V3; d: number }; /** the objects that ARE the named thing (the probe's payoff box) */ main: THREE.Object3D[]; /** the objects the INSERT (detail) shot is about, when that is only a part of the named thing (the mini stack being built) */ dmain?: THREE.Object3D[]; act: string };
const at = (a: number, r: number, y = 0): V3 => [Math.sin(a) * r, y, Math.cos(a) * r];
const tri = (u: number) => { const q = u % 2; return q < 1 ? q : 2 - q; };
/** pad-local point from the line's camera frame: u = screen-right, v = toward the camera */
const F = (phi: number, u: number, v: number, y = 0): V3 => [Math.cos(phi) * u + Math.sin(phi) * v, y, -Math.sin(phi) * u + Math.cos(phi) * v];
const lerpA = (a: number, b: number, k: number) => a + Math.atan2(Math.sin(b - a), Math.cos(b - a)) * k;
const faceDir = (dx: number, dz: number, phi: number) => lerpA(Math.atan2(dx, dz), phi, 0.3);
const HELD_K = 1.8;

const earthMesh = (R: number, seed: number) => {
  const geo = new THREE.IcosahedronGeometry(R, 4), pos = geo.attributes.position, col: number[] = [], r = seeded(seed), ph = [r() * 6, r() * 6, r() * 6];
  const sea = new THREE.Color("#1f6fe0"), land = new THREE.Color("#3fae49"), ice = new THREE.Color("#f4fbff");
  for (let i = 0; i < pos.count; i++) {
    const x = pos.getX(i) / R, y = pos.getY(i) / R, z = pos.getZ(i) / R, n = Math.sin(x * 3.1 + ph[0]) * Math.sin(y * 2.7 + ph[1]) + Math.sin(z * 3.7 + ph[2]) * 0.6;
    const c = Math.abs(y) > 0.9 ? ice : n > 0.25 ? land : sea; col.push(c.r, c.g, c.b);
  }
  geo.setAttribute("color", new THREE.Float32BufferAttribute(col, 3));
  return new THREE.Mesh(geo, new THREE.MeshToonMaterial({ vertexColors: true }));
};
const VEHICLES = new Set(["truck", "car", "bus", "plane", "yacht", "sportscar", "rocket"]);
const ringOf = (name: string, th: WTheme, Rr: number, N: number, size: number, k0: number) => {
  const g = new THREE.Group(), pr = new THREE.Group(); g.add(pr);
  for (let k = 0; k < N; k++) { const p = unit(name, th.cols, k + k0, 1.2), a = (k / N) * PI * 2; p.position.set(Math.cos(a) * Rr, 0, Math.sin(a) * Rr); p.rotation.y = -a; p.scale.setScalar(size); pr.add(p); }
  return { g, pr };
};
/** a truck that rolls in from the side to `x1` over its first 2 s and then stays; returns its group */
const truckIn = (g: THREE.Group, x1: number, z: number) => { const t = makeThing("truck"), k = 7 / t.size, o = new THREE.Group(); t.root.scale.setScalar(k); o.add(t.root); o.position.set(x1 - 40, 0, z); o.rotation.y = PI / 2;   // round 3: parked on the HQ side (-x): the camera swings out on +x, so it never passes through the truck
  g.add(o); return { o, x1, th: t }; };

// ---- the PARTS registry (round 3): every named thing has a part AND a matching act (python PART_ACTS mirrors this table; a test keeps both equal).
const PART_ACTS: Record<string, string> = {"rocket":"ride","plane":"ride","yacht":"ride","car":"ride","truck":"ride","bus":"ride","satellite":"tour","factory":"tour","stadium":"tour","house":"tour","eiffeltower":"tour","rollercoaster":"tour","fountain":"tour","horse":"tour","tv":"use","robot":"use","chart":"use","console":"use","controller":"use","phone":"use","laptop":"use","clock":"use","chip":"use","gpu":"use","pizza":"eat","burger":"eat","trophy":"show","crown":"show","goldbar":"show","handheld":"play","moon":"stack","mountain":"tour"};
const ACT_POSE: Record<string, string> = { ride: "walk_up", tour: "walk_up", use: "type", eat: "eat", show: "walk_up", play: "type", stack: "walk_up" };   // round 6: never the arm-out "presenting" pose (gate pose_idle / arms_out): he walks toward the thing looking UP at it
/** walks to and fro along the screen-lateral axis in front of the piece, pointing at it with the arm on the piece's side (never stands, never arms spread) */
const patrol = (phi: number, ho: number, A: number, t: number, w = 0.55): Hero => {
  const u = A * Math.sin(w * t), dk = Math.max(-1, Math.min(1, Math.cos(w * t) * 3));
  return { pos: F(phi, u, ho), face: phi + dk * (PI / 2 - 0.45), pose: "walk_up" };
};
/** the same along an arc round the pad centre (a globe / a ring) */
const arcWalk = (phi: number, ho: number, A: number, t: number, w = 0.6): Hero => {
  const a = phi + A * Math.sin(w * t), dk = Math.max(-1, Math.min(1, Math.cos(w * t) * 3));
  return { pos: at(a, ho), face: a + dk * (PI / 2 - 0.45), pose: "walk_up" };
};
/** round 11 (Sam's eye check of lego12, the ending): measuring is WORK, never a stroll facing the lens with a reel: he unrolls the tape along the arc (walking, face along the path), drives the peg at the end of the run (place), walks back, drives it again (T = 5.4 s) */
const measureWalk = (phi: number, ho: number, A: number, t: number, T = 5.4): Hero => {
  const u = t - Math.floor(t / T) * T, k1 = sm(u / 1.8), k2 = sm((u - 2.7) / 1.8);
  let a: number, dir: number, pose: string;
  if (u < 1.8) { a = phi - A + 2 * A * k1; dir = 1; pose = "carry"; }
  else if (u < 2.7) { a = phi + A; dir = 1; pose = "place"; }
  else if (u < 4.5) { a = phi + A - 2 * A * k2; dir = -1; pose = "carry"; }
  else { a = phi - A; dir = -1; pose = "place"; }
  return { pos: at(a, ho), face: a + dir * (PI / 2 - 0.45), pose };
};
const actHero = (act: string, t: number, phi: number, ho: number): Hero => {
  const pose = ACT_POSE[act];
  if (pose === "jump") { const a = phi + Math.sin(t * 0.5) * 0.35; return { pos: at(a, ho, Math.abs(Math.sin(t * 2.4)) * 3.2), face: a + 0.4, pose }; }
  if (pose === "walk_up") return patrol(phi, ho, 6.5, t);
  const u = tri(t * 0.3), a = phi + (u - 0.5) * 0.7; return { pos: at(a, ho), face: a + (u < 0.5 ? 0.45 : -0.45), pose };
};
/** pick up a brick at A, carry it to B, put it down, walk back (T seconds). pickup -> carry -> place -> walk; `placed` flips at the moment the brick is set down */
/** Dec 12 w41 (cloud 48999635472: converse 13 / hotwheels 14 hero_idle, oreo 11 ending_presenting; the LAST line is 3.7-5.2 s and its judged frames (25% / 60% / end of every shot) span more than the 2.05 s of a 3.5 s cycle that is work (carry + place, u 0.8-2.85; the pickup bends him over a hidden pair of hands, the walk back has none)):
 *  CYC_X = extra seconds the cycle spends WORKING AT THE TOWER (set only by the last-line phase search below, 0 for every other line): he squares the piece on the tower top (the place pose, hands tamping) before he sets it down, so the work part of the cycle is longer and the empty walk back / the pickup stay as short as they were */
let CYC_X = 0;
const carryCycle = (t: number, A: V3, B: V3, phi: number, T = 3.5) => {
  const X = CYC_X, Xc = 0, TT = T + X;      // the carry keeps its pace (a slowed carry swung his hands < 0.15 hero units / 0.6 s: crayola w41 test); the whole extra goes to the work at the tower
  // Dec 11 (w16, cloud 48814139806: presenting 3 left; the only hands-empty stretch of a cycle is the walk back, and a 0.8 s walk was 57% of the probe's 1.4 s window): pickup 0-0.9, carry 0.9-1.9, place 1.9-2.9 (hands on the tower; the copy is set down at 2.5),
  // walk back 2.9-3.5 (0.6 s: under 40% of any 1.4 s window, and the first / last part of it is still within reach of the tower / crate). He turns back toward the supply during the walk back (2.9-3.3), Dec 11 w19: not before it (redbull / mms w18: at 2.65-2.9 he still reached at the tower with his face already turned away: presenting, hands 0.6-0.7 from the tool)
  const c = Math.floor(t / TT), u = t - c * TT, dx = B[0] - A[0], dz = B[2] - A[2];
  const dk = -1 + 2 * sm((u - 0.7) / 0.3) - 2 * sm((u - 2.9 - X) / 0.4), fa = faceDir(dx, dz, phi), fb = faceDir(-dx, -dz, phi);
  const dk6 = dk * 0.6, face = dk6 > 0 ? lerpA(phi, fa, dk6) : lerpA(phi, fb, -dk6);      // Dec 11 w18 (switch w17 sheet: walking away shows the back of his head): he turns only 60% of the way to his direction of travel, a 3/4 to the lens at the most, so a walk / carry never turns his face off the lens
  let pos: V3, pose: string, held = 0;
  if (u < 0.9) { pos = A; pose = "pickup"; held = sm((u - 0.5) / 0.4); }
  else if (u < 1.9 + Xc) { const k = sm((u - 0.9) / (1.0 + Xc)); pos = [lerp(A[0], B[0], k), A[1], lerp(A[2], B[2], k)]; pose = "carry"; held = 1; }
  else if (u < 2.9 + X) { pos = B; pose = "place"; held = u < 2.5 + X ? 1 : 0; }
  else { const k = sm((u - 2.9 - X) / 0.6); pos = [lerp(B[0], A[0], k), A[1], lerp(B[2], A[2], k)]; pose = "walk"; }
  return { hero: { pos, face, pose, held } as Hero, c, u, placed: u >= 2.5 + X };
};
/** Dec 11 w25 (mms / redbull w24: presenting 5 + 2, hero_idle 4 at every phase of the plan search; place gaps 0.27-0.68, a pickup / carry gap up to 0.7 hero units): the supply crate and the tower stand where his HANDS land, not where his feet are.
 *  He faces 60% of the way to his path, so his arms reach ~1.8 m along that heading (measured: place 1.6-2.8 m, pickup 1.8 m): the crate / tower go there (lateral AND toward the lens), and the place pose is given the tower's top as its hand height */
const SPOT_PLACE = 2.1, SPOT_PICK = 1.8;
const workSpots = (A: V3, B: V3, phi: number): { S: V3; K: V3 } => { const fp = carryCycle(2.2, A, B, phi).hero.face, fk = carryCycle(0.4, A, B, phi).hero.face;
  return { S: [A[0] + Math.sin(fk) * SPOT_PICK, 0, A[2] + Math.cos(fk) * SPOT_PICK], K: [B[0] + Math.sin(fp) * SPOT_PLACE, 0, B[2] + Math.cos(fp) * SPOT_PLACE] }; };
/** Dec 11 w26 (mms w25 shots 8 / 12 + switch 0: face_cut + head_edge at the place / pickup frame, head circle at x 0.78-0.87 +-0.28: the lens followed his ROOT, but a bent hero's head leans out of it): how far (world units, along his facing) the HEAD is in front of his root
 *  in each pose. Measured with a node harness on the real rig (headFrame): upright carry 0.3, pickup 1.8-2.6, place 2.2-2.7 with a low tower (reach <= 0.6), 1.4-1.8 at reach 0.9, 0.6-0.9 at 1.2+ */
const leanFwd = (h: Hero): number => (h.pose === "pickup" ? 2.2 : h.pose === "place" ? (h.reach === undefined ? 0.7 : 0.5 + 2.2 * clamp((1.25 - h.reach) / 0.7, 0, 1)) : 0.3);
/** the hero of a cycle moment with the hand height of the tower's top while he places (n copies stand on it BEFORE his own is set down) */
/** Dec 12 w41: the cycle phase s0 (seconds added to the line time) that puts every judged moment of a line inside the work part of a cycle stretched by X: tg = the later gate frames (u 0.8 .. 2.85 + X), te = the shots' end windows (u 0.4 .. 2.95 + X); bv = the smallest margin (s) of all of them.
 *  tlE (the last line only) adds the tie-breaks "the reel's final frame is the set-down" and "as little pickup as possible" */
const alignCycle = (tg: number[], te: number[], tlE: number | null, X: number, TC = 3.5, placeOnly = false) => {
  // Dec 12 w48 (skittles w47 f627: ending_presenting at a CARRY in a wide side view, limb 0.059 < 0.15: the carry's hands are not seen there, and END_POSES stays {place, pickup}): placeOnly = the LAST line's later gate frames must stand in the PLACE phase (u 1.9 .. 2.85 + X, hands on the tower), not in the carry
  const TX = TC + X, wrapX = (v: number) => ((v % TX) + TX) % TX, scX = (u: number) => placeOnly ? Math.min(u - 1.9, 2.85 + X - u) : Math.min(u - 0.8, 2.85 + X - u); let bs = 0, bv = -1e9;
  for (let c = 0; c < Math.ceil(TX / 0.05); c++) { const s0 = c * 0.05; let v = 1e9, pk = 0; for (const t of tg) { const u = wrapX(s0 + t); v = Math.min(v, scX(u)); if (u < 1.0) pk++; } for (const t of te) { const u = wrapX(s0 + t); v = Math.min(v, Math.min(u - 0.4, 2.95 + X - u)); }
    if (tlE !== null) v += 0.05 * Math.max(-1, Math.min(0.3, scX(wrapX(s0 + tlE)))) - 0.03 * pk - 0.02 * Math.abs(wrapX(s0 + tlE) - (2.4 + X)); if (v > bv) { bs = s0; bv = v; } }
  return { bs, bv, X };
};
const withReach = (cy: ReturnType<typeof carryCycle>, nTower: number, mh: number): Hero => (cy.hero.pose === "place" ? { ...cy.hero, reach: (0.05 + nTower * mh + 0.15) / HERO_K } : cy.hero);
/** round 10 (Sam's eye check of lego9: a hero who stands / patrols with free hands is a presenter): he WORKS on the story's prop: picks a brick off a heap, carries it, sets it on a growing stack, walks back.
 *  uA / uB = screen-lateral stand points (pickup / place), v = toward the camera; the heap is within reach of the pickup, the stack within reach of the place; `last` is the cycle state of the hero's own clock (the stack grows when HE sets a brick down) */
/** Dec 11 (w13, owner taste: CLUTTER, dozens of copies flying / strewn / piled in front of him): a compact heap = HEAP_N copies in a tight cluster (footprint <= ~1.4 wide, top under his shoulder line, never a strewn spread), and a growing stack that never rises past his shoulders (STACK_TOP) */
const STACK_TOP = 3.4;
/** Dec 11 (w14, owner taste: loose copies strewn on the floor round his feet in almost every shot = a MESS): there is NO heap and no loose copy on the floor. He picks from a low supply crate (ONE copy sitting squarely on it) and delivers to ONE neat tower (workStack's minis) */
const heapAt = (pr: string, th: WTheme, k0: number, sc: number) => {
  const crate = new THREE.Group(), p = unit(pr, th.cols, k0, 1.2, true); p.scale.setScalar(sc); const bb = new THREE.Box3().setFromObject(p), w = bb.max.x - bb.min.x, d = bb.max.z - bb.min.z, ch = 0.55;
  bx(crate, Math.min(3.2, w + 0.5), ch, Math.min(2.4, d + 0.5), T(dim(th.cols[0] ?? "#8899aa", 0.6)), 0, ch / 2, 0); p.position.set(0, ch - bb.min.y, 0); p.rotation.y = 0; crate.add(p);
  return crate;
};
const workStack = (g: THREE.Group, th: WTheme, phi: number, uA: number, uB: number, v: number) => workStackAt(g, th, phi, F(phi, uA, v), F(phi, uB, v));
/** the same with explicit stand points (A = pickup, B = place); the crate and the tower stand where his hands land */
const workStackAt = (g: THREE.Group, th: WTheme, phi: number, A: V3, B: V3) => {
  const { S, K } = workSpots(A, B, phi), heap = new THREE.Group(), minis: THREE.Group[] = [], mh = propH(th.prop, th.cols) * HELD_K, maxN = Math.max(1, Math.floor(STACK_TOP / mh));
  heap.position.set(S[0], 0, S[2]); g.add(heap); heapAt(th.prop, th, 2, 1.3).children.slice().forEach((c) => heap.add(c));
  for (let k = 0; k < Math.min(4, maxN + 1); k++) { const p = unit(th.prop, th.cols, k + 5, 1.2, true); p.scale.setScalar(HELD_K); p.position.set(K[0], 0.05 + k * mh, K[2]); p.rotation.set(0, phi, 0); g.add(p); minis.push(p); }
  let last = carryCycle(0, A, B, phi);
  return { heroAt: (t: number): Hero => { last = carryCycle(t, A, B, phi); return withReach(last, Math.min(maxN, 1 + (last.c % 3)), mh); }, tick: () => { const n = Math.min(maxN, 1 + (last.c % 3) + (last.placed ? 1 : 0)); minis.forEach((p, k) => { p.visible = k < n; }); }, tools: [heap, ...minis] as THREE.Object3D[] };
};
/** Dec 12 w37 (crayola w36 sheet, the distance lines: he stood holding a reel / a box with a tape, then jumped arms-out): a DISTANCE is laid out in the story's own prop, end to end. He picks a copy off the supply crate, carries it and lays it at the START of a row that runs along the ground
 *  to the pad's edge (the copies already laid lie lengthwise, touching); the copy in his hands goes down at that end (it shows from the moment it is set down). The row is the line's picture (it runs off to the side of the frame), his hands are on a copy at every phase (pickup / carry / place) like every other work piece */
const workRowAt = (g: THREE.Group, th: WTheme, phi: number, A: V3, B: V3) => {
  const { S, K } = workSpots(A, B, phi), heap = new THREE.Group(), near: THREE.Group[] = [], mh = propH(th.prop, th.cols) * HELD_K, pitch = mh * 1.06, U = F(phi, 1, 0), NEAR = 1;
  heap.position.set(S[0], 0, S[2]); g.add(heap); heapAt(th.prop, th, 2, 1.3).children.slice().forEach((c) => heap.add(c));
  const lie = (p: THREE.Group, x: number, z: number) => { p.scale.setScalar(HELD_K); p.rotation.set(0, phi, PI / 2); p.position.set(0, 0, 0); p.updateMatrixWorld(true); const bb = new THREE.Box3().setFromObject(p), c = bb.getCenter(new THREE.Vector3()); p.position.set(x - c.x, 0.05 - bb.min.y, z - c.z); g.add(p); };
  for (let k = 0; k < 14; k++) {
    const x = K[0] + U[0] * k * pitch, z = K[2] + U[2] * k * pitch; if (Math.hypot(x, z) > PAD_R - 1.2) break;      // the row ends at the pad's edge (nothing hangs in the air)
    const p = unit(th.prop, th.cols, k + 5, 1.2, true); lie(p, x, z); if (k < NEAR) near.push(p);
  }
  let last = carryCycle(0, A, B, phi);
  return { heroAt: (t: number): Hero => { last = carryCycle(t, A, B, phi); return withReach(last, 0, mh); }, tick: () => { near.forEach((p) => { p.visible = last.placed; }); }, tools: [heap, ...near] as THREE.Object3D[] };
};
const PROP_H: Record<string, number> = { brick: 0.6, can: 1.3, donut: 0.62, candy: 0.27, kiss: 0.72, cookie: 0.5, coin: 1.0, card: 1.25, box: 0.84, gpu: 0.8, crayon: 1.0, bottle: 1.24, sneaker: 0.55, toycar: 0.5 };
/** Dec 11 w18: the layer height of a STACKED copy (scale 1): the table value, else the measured height of the flat copy (a console is ~0.6, not 1.0: no gaps / overlaps in a column) */
const _phc: Record<string, number> = {};
const propH = (pr: string, cols: string[]): number => { if (PROP_H[pr] !== undefined) return PROP_H[pr]; if (_phc[pr] === undefined) { const bb = new THREE.Box3().setFromObject(unit(pr, cols, 0, 1.2, true)); _phc[pr] = Math.max(0.15, bb.max.y - bb.min.y); } return _phc[pr]; };
/** Dec 11 w17 (switch w16 sheet: the console tower was a leaning zig-zag, every layer yawed k*0.5 and shifted): a NEAT straight column, all layers on one axis and one yaw (only the moon's tower leans, on purpose). A straight tower of the story's prop (touching layers), `Ht` metres high; returns the group + its real top */
const towerOf = (th: WTheme, Ht: number, lean = false): { g: THREE.Group; top: number } => {
  const g = new THREE.Group(), sc = 2.0, step = propH(th.prop, th.cols) * sc, NS = Math.max(4, Math.round(Ht / step));
  // Dec 12 w38 (crayola w37 sheet, "384,400 KM": the leaning tower was a thin line leaving the top of the frame, nothing it climbed toward): a LEANING tower is ONE straight beam of the story's prop along the group's +Y axis; the piece aims the group at the sky Moon (moonPart.aim: the Moon is ONE world point, so every pad sees it at its own heading / elevation), so seen from the Moon's side it climbs to the Moon
  for (let k = 0; k < NS; k++) { const p = unit(th.prop, th.cols, k, 1.2, true); p.scale.setScalar(sc); p.position.set(0, 0.05 + k * step, 0); p.rotation.set(0, lean ? (k % 3) * 0.4 : 0, 0); g.add(p); }
  return { g, top: NS * step };
};
/** a thin flag on a pole at (x, y, z): marks the top of a thing so two tops can be compared */
const flagAt = (g: THREE.Group, x: number, y: number, z: number, col: string) => { cy(g, 0.08, 0.08, 3.2, T("#f4f4f4"), x, y + 1.6, z, 6); bx(g, 1.8, 1.0, 0.08, T(col), x + 0.95, y + 2.7, z); };
/** a level line (glowing, thin): the height of the SMALLER thing carried over to the taller one */
const levelLine = (g: THREE.Group, x0: number, x1: number, y: number, z: number, col: string) => { cy(g, 0.07, 0.07, Math.abs(x1 - x0), glowMat(col, 1.3), (x0 + x1) / 2, y, z, 6).rotation.z = PI / 2; };
/** round 6 scale_order: the story's prop as a tower of exactly `h` scene units (one scaled prop below ~2.4: a speck) */
const refTower = (th: WTheme, h: number): THREE.Group => {
  if (h >= 2.4) return towerOf(th, h).g;
  const g = new THREE.Group(), p = unit(th.prop, th.cols, 0, 1.2, true); p.scale.setScalar(h / propH(th.prop, th.cols)); g.add(p); return g;
};
/** round 7 reference_visible: a small label board standing beside / over an object ("9.6 MM", "EVEREST 8.8 KM"), turned to the camera every frame (userData.bill) */
const OTR_TILT = 0.66;      // Dec 11: the orbit view's tower line leans 38 degrees up from the horizon (a taller box for a portrait frame)
const refLabel = (g: THREE.Group, text: string, x: number, y: number, z: number, h: number): THREE.Mesh => {
  const w = Math.max(h * 2.2, h * 0.62 * text.length * 0.62), m = textPlane(text, w, h, "#fff6d8", "#14161c", "#14161c"); m.position.set(x, y, z); m.name = "reflabel"; m.userData.bill = true; m.userData.noOcc = true; g.add(m); return m;
};
/** a rounded mountain of exactly `h` scene units (grey-brown with a snow cap): Everest next to a taller tower */
const everest = (h: number): THREE.Group => { const g = new THREE.Group(); cy(g, 0.3, h * 0.36, h, T("#7d6a5c"), 0, h / 2, 0, 7); cy(g, 0.2, h * 0.36 * 0.42, h * 0.3, T("#ffffff"), 0, h * 0.85, 0, 7); return g; };
type Proc = (th: WTheme, i: number, ln: WLine) => Piece;
/** a handheld console: a tablet on a stand with two coloured side controllers that slide on at the start of the line; the hero plays it */
const handheld: Proc = (th) => {
  const g = new THREE.Group(), c1 = th.cols[0], c2 = th.cols[1] ?? th.cols[0], bright = (c: string) => (lum(c) < 0.18 ? "#e8e8f0" : c);
  const body = new THREE.Group(); body.rotation.x = -0.1; g.add(body);
  bx(body, 6.4, 3.8, 0.5, T("#1d2026"), 0, 4.4, 0);
  const sc = canvasTex(256, 144, (q) => { const gr = q.createLinearGradient(0, 0, 0, 144); gr.addColorStop(0, "#7fd4ff"); gr.addColorStop(1, "#e8f6ff"); q.fillStyle = gr; q.fillRect(0, 0, 256, 144); q.fillStyle = "#3fae49"; q.fillRect(0, 104, 256, 40); q.fillStyle = bright(c1); q.fillRect(40, 70, 22, 34); q.fillStyle = bright(c2); q.fillRect(170, 80, 30, 24); q.fillStyle = "#ffffff"; for (let k = 0; k < 3; k++) q.fillRect(30 + k * 70, 22 + k * 8, 46, 12); });
  ms(body, new THREE.PlaneGeometry(5.9, 3.3), new THREE.MeshBasicMaterial({ map: sc, toneMapped: false }), 0, 4.4, 0.27);
  bx(g, 5, 0.35, 2.6, T("#2b2f37"), 0, 0.18, -0.9); bx(g, 0.5, 3.4, 0.3, T("#2b2f37"), 0, 1.9, -0.7).rotation.x = 0.28;
  const con = (c: string, sg: number) => { const o = new THREE.Group(); bx(o, 1.45, 3.8, 0.5, T(bright(c)), 0, 0, 0); cy(o, 0.38, 0.38, 0.22, T("#15171b"), 0, sg < 0 ? 0.8 : -0.9, 0.34, 14).rotation.x = PI / 2; for (let k = 0; k < 4; k++) { const a = k * PI / 2; cy(o, 0.17, 0.17, 0.14, T("#f4f4f4"), Math.cos(a) * 0.38, (sg < 0 ? -0.8 : 0.8) + Math.sin(a) * 0.38, 0.32, 10).rotation.x = PI / 2; } o.position.y = 4.4; body.add(o); return o; };
  const L = con(c1, -1), R = con(c2, 1);
  return { g, act: "play", main: [g], wide: { c: [0, 4.5, 0], hw: 7, hh: 6.5 }, detail: { c: [0, 4.4, 0], d: 11 }, heroAt: (t, tl, phi, ho) => { const a = phi + (tri(t * 0.3) - 0.5) * 0.5; return { pos: at(a, ho), face: a + 0.35, pose: "play_pad" as Hero["pose"], held: 1 }; },      // Dec 11 (w8, switch shots 8 / 9: presenting 75-100%, hero_idle): the console stands 6 m behind him, his hands held nothing. He holds the story's prop (a console) between his hands (worldpic puts it there: held) and steers it
          // Dec 11 (switch handheld line: hero_idle at every act phase, the "type" pose moves his hands < 0.15): he holds the console and steers it, see char.ts play_pad
    tick: (t, tl, hp, phi) => { g.rotation.y = phi * 0.7; body.rotation.z = Math.sin(t * 3.6) * 0.22;      // the console tilts left / right like a wheel with the hands that hold it (char.ts play_pad uses the same sin(t * 3.6): a steering swing of 1.75 s, so every 0.6 s window moves the hands >= 0.2)
      const u = sm(tl / 0.3); L.position.x = -(3.95 + 6 * (1 - u)); R.position.x = 3.95 + 6 * (1 - u);      // Dec 11 (payoff_cropped, switch shot 8): controllers settle in 0.3 s from 6 m, before the first gate frame
       L.position.y = 4.4 + (1 - u) * 3 * Math.sin(t * 5); R.position.y = 4.4 + (1 - u) * 3 * Math.cos(t * 5); L.rotation.z = (1 - u) * 0.6; R.rotation.z = -(1 - u) * 0.6; } };
};
/** the Moon: a grey cratered ball; the hero bounds across the foreground in low gravity while the delivery (the story's prop) drifts down onto it */
/** the Moon: a grey cratered ball; the hero bounds across the foreground in low gravity while the delivery (the story's prop) drifts down onto it */
const moonPart: Proc = (th, _i, ln) => {
  const g = new THREE.Group(), pr = th.prop, fl: THREE.Group[] = []; for (let k = 0; k < 4; k++) { const p = unit(pr, th.cols, 0, 1.2); p.scale.setScalar(1.6); g.add(p); fl.push(p); }
  const bx0 = -Math.sin(MOON_BEARING), bz0 = -Math.cos(MOON_BEARING);   // the delivery streams up toward the Moon in the SKY (worldpic: skyBody), the camera tilts up to it
  // Dec 12 w37 (crayola w36 sheet, "384,400 KM to the Moon": he jumped arms-out, head under the caption, the Moon a smudge): the distance is a TOWER of the story's prop climbing from the pad toward the Moon (leaning that way, the camera tilts up to it) and he BUILDS it:
  // picks a copy off the supply crate, carries it and sets it on the tower's foot (workStack), never a jump / bound. Finishing act (last line of the Short): the tower is complete and he sets the last copy on it
  // Dec 12 w38 (crayola w37 sheet: no readable Moon, a thin tower line): the tower's foot stands right behind his stack (away from the lens, along the Moon's heading) and the beam climbs at the Moon's elevation toward it (towerOf lean); the insert looks at his stack's foot
  const phL = ln.phiL ?? 0.8, hoL = clamp(ln.ho ?? 6, 5.2, 7), A0 = F(phL, -3.4, hoL), B0 = F(phL, 0.8, hoL), { K } = workSpots(A0, B0, phL);
  const tw = towerOf(th, 80, true); g.add(tw.g);
  const aimTo = (hd: number) => { const dir = new THREE.Vector3(-Math.sin(hd) * Math.cos(MOON_ELEV), Math.sin(MOON_ELEV), -Math.cos(hd) * Math.cos(MOON_ELEV));
    tw.g.position.set(K[0] - Math.sin(hd) * 1.8, 0, K[2] - Math.cos(hd) * 1.8); tw.g.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), dir); tw.g.updateMatrixWorld(true); };
  aimTo(MOON_BEARING);
  const ws = workStackAt(g, th, phL, A0, B0);
  return { g, aimTo, act: "stack", main: [tw.g, ...(skyMoon ? [skyMoon] : [])], wide: { c: [0, 14, -6], hw: 22, hh: 26 }, detail: { c: [K[0], 3, K[2]], d: 12 }, heroAt: (t) => ws.heroAt(t), tools: ws.tools,
    tick: (t, tl) => { ws.tick(); fl.forEach((p, k) => { const u = (tl * 0.35 + k / 4) % 1, d = u * 140; p.position.set(bx0 * d * 0.55, 14 + u * 95 + Math.sin(u * 6 + k) * 2, bz0 * d * 0.55); p.rotation.set(u * 9, u * 7, 0); p.scale.setScalar(1.6 * (1 - u * 0.5)); p.visible = tl > 0.2; }); } };
};
/** a snow-capped mountain (28 m) with the story's own prop stacked beside it, taller than the peak (the distance a line measures: "higher than Mount Everest") */
/** a snow-capped mountain (26 m, whole peak visible, flag on the summit) with a tower of the story's own prop beside it, taller than the peak: the level line from the summit shows who wins */
const mountainPart: Proc = (th, _i, ln) => {
  const g = new THREE.Group(), mt = new THREE.Group(); g.add(mt);
  cy(mt, 0.3, 11, 26, T("#7d6a5c"), -7, 13, -9, 7); cy(mt, 0.2, 7.2, 14, T("#6b5a4e"), -17, 7, -11, 6); cy(mt, 0.2, 6, 11, T("#8d7a6a"), 3, 5.5, -14, 6);
  cy(mt, 0.1, 4.6, 8.8, T("#ffffff"), -7, 21.6, -9, 7); flagAt(mt, -7, 26, -9, "#e63946");
  const rh = ln.qratio ? clamp(29.2 / ln.qratio, 1.3, 29.2 * 60) : 48, tw = refTower(th, rh); tw.position.set(7, 0, -9); g.add(tw); if (rh > 8) flagAt(g, 7, rh, -9, "#ffd23f");   // round 6: the earlier distance (the previous number line) stands beside the peak in true proportion
  levelLine(g, -7, 7, 26, -10.5, "#ffd23f");
  const lab = ln.qlabel ? refLabel(g, ln.qlabel, 7, Math.min(rh, 60) + 3.4, -9, 3.0) : undefined;      // round 7: the earlier number's text label stands over its tower
  const ws = workStack(g, th, ln.phiL ?? 0.8, -4, 0.8, 5.2);      // round 10: he piles the story's prop at the foot of the peak (hands on the brick), never patrols with empty hands
  return { g, act: "patrol", main: [mt, tw], q: { obj: mt, h: 29.2, w: 11, at: [-7, 0, -9], ref: tw, lab }, wide: { c: [-3, Math.max(21, rh / 2), -6], hw: 14, hh: Math.max(23, rh / 2 + 3) }, detail: { c: [-7, 26, -9], d: 26 }, heroAt: (t) => ws.heroAt(t), tick: () => ws.tick(), tools: ws.tools };
};
const PROC: Record<string, Proc> = { handheld, moon: moonPart, mountain: mountainPart };

/** Dec 13 w61 GAG acts (Sam: fun, not just facts): copies of the story's prop fall as a pure function of the line clock (tl): a ballistic drop from a spawn point, one bounce, then they lie where they land. They land BEHIND / BESIDE the hero (the piece side, never between him and the lens), his work is untouched.
 *  topple: they tumble off the top of the tower; buried: they rain from above into a growing heap behind him; overflow: they spill over the sides of the (too small) vehicle. */
const gagFx = (p: Piece, ln: WLine, th: WTheme, i: number): void => {
  const kind = ln.gag!, phi = ln.phiL ?? 0.8, rnd = seeded(th.seed + i * 53 + 11), N = kind === "buried" ? 16 : 12, T = Math.max(2, ln.n / 30), ho = ln.ho ?? 6;
  const th0 = Math.min(0.9, T * 0.18), span = Math.max(1, T * 0.55), items: { o: THREE.Group; t0: number; s: V3; e: V3; y0: number }[] = [];
  const top = p.q?.h ?? 9, qa = p.q?.at ?? [0, 0, 0];
  for (let k = 0; k < N; k++) {
    const o = unit(th.prop, th.cols, k + 3, 1.2); o.scale.setScalar(HELD_K * (kind === "overflow" ? 1.1 : 1)); o.visible = false; p.g.add(o);
    const t0 = th0 + (k / N) * span + rnd() * 0.12, a = rnd() * 6.28, r = 1.2 + rnd() * 2.6;
    let s: V3, e: V3, y0: number;
    if (kind === "topple") { s = [qa[0], 0, qa[2]]; y0 = Math.max(4, Math.min(top, 14)) * (0.7 + rnd() * 0.3); e = F(phi, -2.5 + rnd() * 5, 0.6 + rnd() * Math.max(0.5, ho - 3.4)); }
    else if (kind === "overflow") { s = [(rnd() - 0.5) * 4, 0, (rnd() - 0.5) * 2]; y0 = 3.4; e = F(phi, (rnd() < 0.5 ? -1 : 1) * (4 + rnd() * 3), -1.5 + rnd() * 3); }
    else { s = F(phi, Math.cos(a) * 2.4, ho - 3.2 + Math.sin(a) * 0.8); y0 = 9 + rnd() * 3; e = F(phi, Math.cos(a) * r * 1.2, Math.max(0.2, ho - 3.0 - Math.abs(Math.sin(a)) * r)); }
    items.push({ o, t0, s, e, y0 });
  }
  const prev = p.tick, DUR = 0.75;
  p.tick = (t, tl, hp, ph) => {
    prev?.(t, tl, hp, ph);
    for (const it of items) {
      const u = (tl - it.t0) / DUR; it.o.visible = u >= 0;
      if (u < 0) continue;
      const q = clamp(u), fall = Math.sqrt(Math.max(0, 1 - q * q)), bounce = u > 1 ? Math.abs(Math.sin((u - 1) * 6)) * 0.55 * Math.exp(-(u - 1) * 2.4) : 0;
      it.o.position.set(lerp(it.s[0], it.e[0], q), 0.45 + (q < 1 ? it.y0 * fall * fall : bounce), lerp(it.s[2], it.e[2], q));
      it.o.rotation.set(q * 5 + it.t0, q * 4, q * 3);
    }
  };
};
/** round 6 scale_order: when the line's distance follows an earlier number line, the earlier quantity stands next to this one at its TRUE ratio (a speck beside a bigger number, a taller tower beside a smaller one) */
const makePiece = (key: string, th: WTheme, i: number, ln: WLine): Piece => {
  const p = makePiece0(key, th, i, ln);
  if (ln.gag) gagFx(p, ln, th, i);
  if (p.q && ln.qratio && !p.q.ref) {
    const phi = ln.phiL ?? 0.8, h = clamp(p.q.h / ln.qratio, 1.3, p.q.h * 60), r = refTower(th, h), u = F(phi, -(p.q.w + 2.6), 0.6);
    r.position.set(p.q.at[0] + u[0], p.q.at[1], p.q.at[2] + u[2]); p.g.add(r); p.q.ref = r;
    if (ln.qlabel) p.q.lab = refLabel(p.g, ((ln.qname ? ln.qname + " " : "") + ln.qlabel).trim(), r.position.x, r.position.y + h + Math.max(1.6, p.q.h * 0.05), r.position.z, Math.max(1.4, p.q.h * 0.05));
  }
  return p;
};
const makePiece0 = (key: string, th: WTheme, i: number, ln: WLine): Piece => {
  const rnd = seeded(th.seed + i * 31 + 7), g = new THREE.Group(), pr = th.prop, base = key.split(":")[0], phi = ln.phiL ?? 0.8;
  if (base === "earth" || base === "ringearth") {
    const orb = ln.cls === "orbit" && base === "earth" && !!ln.qv;      // round 7 scale class "orbit": a big globe (its curve fills the frame) with the tower line standing on it and the earlier object a labelled dot
    const Re = orb ? 7 : 5, cyH = orb ? Re + 6.5 : ln.ch, e = earthMesh(Re, th.seed + i * 5); e.position.y = cyH; g.add(e);
    cy(g, 0.8, 1.6, cyH - Re + 0.3, T(dim(th.cols[0], 0.5)), 0, (cyH - Re) / 2, 0);
    sp(g, Re * 1.08, new THREE.MeshBasicMaterial({ color: "#7fd4ff", transparent: true, opacity: 0.16, depthWrite: false }), 0, cyH, 0);
    let wide = { c: [0, cyH - 0.4, 3] as V3, hw: 7.6, hh: 7.2 };      // Dec 11 w16 (payoff_small 18% at hw 8.4 / hh 8.0): the planet fills ~22% to start with, the hero reads at ~19%      // Dec 11 (payoff_small, redbull shots 0 / 13: 11-16% at the old 11 x 10.5 half-box): the wide frames the planet and the hero's arc closer; the planner's dolly goes on from here
    const detail = { c: [0, cyH, 0] as V3, d: base === "earth" ? 22 : 30 };
    let oq: Piece["q"], omain: THREE.Object3D[] = [e];
    if (orb) {   // the line is to scale on the globe (tower height / Earth radius = distance / 6,371 km), standing on the globe's RIGHT limb and reaching out sideways (a view from orbit: the horizon curves, the line sticks out into space); the earlier object is a dot of fixed size (its true size would be under a pixel), named by its label
      const Ht = clamp(ln.qv! / 6.371e6 * Re, 0.5, Re * 3), tl = new THREE.Group(), nS = Math.max(4, Math.round(Ht / 0.6)), U = F(phi, 1, 0), Cm = F(phi, 0, 1);
      const named = (ln as any).named as string | undefined;      // Dec 12 w36 (every shot shows what the line says): when the picture word names the story's prop ("row of crayons"), the line is a ROW OF THAT PROP lying side by side across the line's width (same 2 x Ht envelope as the plain line)
      if (named && PROPS[named]) {
        const bb = new THREE.Box3().setFromObject(PROPS[named](th.cols, 0)), len = bb.max.y - bb.min.y, dia = Math.max(bb.max.x - bb.min.x, bb.max.z - bb.min.z), us = 2.0 / len, dd = dia * us, cy0 = (bb.min.y + bb.max.y) / 2, nU = Math.max(2, Math.floor(Ht / (dd * 0.9)));
        for (let k = 0; k < nU; k++) { const p = PROPS[named](th.cols, k); p.scale.setScalar(us); p.rotation.set(0, (k % 2) * PI, PI / 2); p.position.set(cy0 * us * ((k % 2) ? -1 : 1), Ht > dd ? dd / 2 + (Ht - dd) * (nU > 1 ? k / (nU - 1) : 0.5) : Ht / 2, 0); tl.add(p); }
      } else
      for (let k = 0; k < nS; k++) cy(tl, 1.0, 1.0, Ht / nS, glowMat(th.cols[k % 2 ? 1 : 0] ?? "#e63946", 1.4), 0, (k + 0.5) * Ht / nS, 0, 8);      // round 8: thick + emissive so the line reads at orbit scale
      // Dec 11 (payoff_small, redbull shot 11 / switch shot 11: earth + a sideways tower box is 35 x 14 m = a 0.4 landscape box, 16% of a 9:16 frame at best): the tower line leans up OTR_TILT from the limb (a rocket-like line reaching out into space), the box is ~0.6 tall and fits 25%+
      const cT = Math.cos(OTR_TILT), sT = Math.sin(OTR_TILT);
      tl.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), new THREE.Vector3(U[0] * cT, sT, U[2] * cT)); tl.position.set(U[0] * Re, cyH, U[2] * Re); g.add(tl);
      const th0 = 0.3, dp = new THREE.Group(); sp(dp, 0.42, glowMat("#ff3b3b", 1.3), 0, 0, 0);
      // Dec 11 (scale_order, redbull shot 11: 40,075 km after 922,000 km): when the EARLIER number is the bigger one a fixed-size dot cannot look bigger than this line. The earlier object is a labelled pole standing from the dot, about twice as tall on screen as this line (the gate asks for 1.5x: direction, not true ratio)
      if (ln.qratio && ln.qratio < 1 / 1.5) { const Hp = Math.min(40, 2.8 * (Ht * sT + 1.5)); cy(dp, 0.35, 0.35, Hp, glowMat("#ff3b3b", 1.3), 0, Hp / 2, 0, 8); }      // the dot sits on the globe a little round toward the camera, under the line's root
      dp.position.set((U[0] * Math.cos(th0) + Cm[0] * Math.sin(th0)) * Re * 1.01, cyH + 0.9, (U[2] * Math.cos(th0) + Cm[2] * Math.sin(th0)) * Re * 1.01); g.add(dp);
      const lp = F(phi, 0.6, 0.6, 1.9), lab = ln.qlabel ? refLabel(g, ((ln.qname ? ln.qname + " " : "") + ln.qlabel).trim(), dp.position.x + lp[0], dp.position.y + lp[1], dp.position.z + lp[2], 1.15) : undefined;
      const wc = F(phi, Ht / 2, 3, cyH + 0.5);
      wide = { c: [wc[0], wc[1], wc[2]] as V3, hw: Re + Ht / 2 + 3.2, hh: Re + 1.2 }; omain = [e, tl]; if (ln.label) omain.push(refLabel(g, ln.label, U[0] * (Re + Ht * 0.5 * cT), cyH + Ht * 0.5 * sT + 2.4, U[2] * (Re + Ht * 0.5 * cT), 1.5)); oq = { obj: tl, h: Ht, w: 0.2, at: [0, 0, 0], ref: dp, lab };
    }
    if (orb) {   // Dec 12 w37 (crayola w36: he stood holding a reel with a tape): the orbit view's tower line IS the distance; he lays the story's prop end to end along the ground (workRowAt) toward it, hands on a copy at every phase
      const wsO = workRowAt(g, th, phi, F(phi, -3.2, clamp(ln.ho ?? 6, 5.2, 7)), F(phi, 0.6, clamp(ln.ho ?? 6, 5.2, 7)));
      return { g, act: "lay_row", main: omain, q: oq ?? { obj: e, h: 2 * Re, w: Re, at: [0, 0, 0] }, wide, detail, tools: wsO.tools, heroAt: (t) => wsO.heroAt(t), tick: () => wsO.tick() };
    }
    const nr = ln.variant >= 4 ? 2 : 1, rings: THREE.Group[] = [], tilts: number[] = [];
    for (let r = 0; r < nr; r++) { const tl = nr === 1 ? 0.3 : (r - 1.5) * 0.5 + 0.3, rr = ringOf(pr, th, Re * (1.5 + r * 0.2), 26 + r * 4, 1.25, r); rr.g.rotation.x = tl; rr.g.position.y = cyH; g.add(rr.g); rings.push(rr.pr); tilts.push(tl); }
    // Dec 11 (w8, cloud 48752237604: redbull ringearth lines presenting + back_view + head_edge at every act phase, 6 work-rule fails a phase, the planner burnt its 30% time budget on them): the arc stroll (walk_up pose, hands on nothing, face
    // swinging with the arc) is no work. He works the ring's story prop like every other piece: picks a can off a heap beside the planet, carries it and stacks it (workStack: pickup / carry / place), a short 3.8 m path so the wide frames it
    const ws = base === "earth" ? workRowAt(g, th, phi, F(phi, -3.2, clamp(ln.ho ?? 6, 5.2, 7)), F(phi, 0.6, clamp(ln.ho ?? 6, 5.2, 7))) : workStack(g, th, phi, -3.2, 0.6, clamp(ln.ho ?? 6, 5.2, 7));      // Dec 12 w37: a globe line = he lays the prop end to end (the ring of copies round the globe is that row grown); the ring line keeps the stack
    return { g, act: "walk_ring", main: [e], wide, detail, heroAt: (t) => ws.heroAt(t), tools: ws.tools,
      tick: (t) => { ws.tick(); rings.forEach((p, k) => { p.rotation.y = t * 0.25 * (k % 2 ? -1 : 1) + k; }); } };
  }
  if (base === "pile") {
    // Dec 11 (payoff_small, redbull shot 4 / mms shot 0 / switch shot 15: the pile wide filled 11-15% of the portrait frame): a wide, flat heap (11 x 7 m) is a landscape box in a 9:16 frame, and the camera must also hold the hero's carry path beside it,
    // so no distance gets it to 20% of the frame. A PORTRAIT heap (a steep mound ~9 x 11) has the frame's own aspect: the same camera fits it ~1.5x bigger.
    // Dec 11 (w14, owner: "2.8 MILLION" was a huge heap burying the truck and his body): a big number reads through a TIDY scale device: a tall neat block of copies in straight rows and columns on a pallet (a warehouse wall), standing clear of the truck and of his path. Portrait, so the wide still fits it
    const heap = new THREE.Group(); g.add(heap);
    { const p0 = unit(pr, th.cols, 0, 1.2, true), sc0 = 1.6; p0.scale.setScalar(sc0); const bb = new THREE.Box3().setFromObject(p0), w1 = Math.max(0.3, bb.max.x - bb.min.x), h1 = Math.max(0.2, bb.max.y - bb.min.y), d1 = Math.max(0.3, bb.max.z - bb.min.z);
      const rows = clamp(Math.round(9 / h1), 4, 14), cols = clamp(Math.round(5.6 / w1), 2, 7), deep = d1 < 1.8 ? 2 : 1;
      bx(heap, cols * w1 + 0.6, 0.35, deep * d1 + 0.6, T(dim(th.cols[0] ?? "#8899aa", 0.55)), 0, 0.175, 0);
      for (let r = 0; r < rows; r++) for (let c = 0; c < cols; c++) for (let e = 0; e < deep; e++) { const p = unit(pr, th.cols, r * 7 + c * 3 + e, 1.2, true); p.scale.setScalar(sc0); p.position.set((c - (cols - 1) / 2) * w1, 0.35 - bb.min.y + r * h1, (e - (deep - 1) / 2) * d1); heap.add(p); }
      heap.position.set(0, 0, 0.8); }
    // Dec 11 (w15, cloud 48806308318: switch pile wide "unsolvable: presenting" at all 112 compositions, mms shot 1 body_covered 17% by the truck bed + head_edge): the w14 block stood INSIDE the truck's footprint (x -3.1..3.1 against the truck's x -14.5..2.2, z -0.7..3.7) and his stands at z 3.8 / 4.2 lay ~1.5 m from its front face, so his hands were on nothing
    // for the whole carry (every probed frame faces the lens >= 0.69: only hands on a tool are work), and the truck bed hid his legs from a camera behind it. Now the truck parks clear of the block (1.2 m left of it), and BOTH stands are at the block's front face (hands on the copies), 0.6 of the half-width either side of the middle
    const hb = new THREE.Box3().setFromObject(heap), hw = (hb.max.x - hb.min.x) / 2, zf = hb.max.z + 0.3;      // Dec 11 w21 (cloud 48866694459 redbull shots 5 / 6 + mms: hands 0.27-0.30 hero units from the block at pickup / place, presenting): he turns 60% toward his path, so the arms reach ~54 deg off the block face and 0.5 m stood 0.2 m too far; 0.3 m puts the hands on the copies
    const tk = truckIn(g, -(hw + 10.4), 1.5); tk.o.position.x = tk.x1;
    const A: V3 = [hw * 0.3, 0, zf], B: V3 = [-hw * 0.3, 0, zf + 0.05];      // round 10: both on the ground (gate unsupported)
    // Dec 11 w25 (redbull w24 shot 6, load_truck place gap 0.57; harness: pickup 0.4 / place 0.7-0.85 at two of four camera azimuths): the wall is in the PAD's frame, so at most azimuths his heading (60% toward his path, off the lens) swings his hands AWAY from the wall
    // face. He works a low supply crate and a neat tower like every other piece (workStackAt: they stand where his hands land); the wall stays the big scale device behind him
    const ws = workStackAt(g, th, phi, A, B);
    return { g, act: "load_truck", main: [heap], tools: [heap, ...ws.tools], wide: { c: [-1, 4.5, 5], hw: 9.5, hh: 7.5, el: 0.5, fit: true }, detail: { c: [0, 4, zf], d: 20 }, heroAt: (t) => ws.heroAt(t), tick: () => ws.tick() };
  }
  if (base === "line") {   // a short finite conveyor of the story's prop (both ends in view); the hero walks along it pointing at the row
    const BL = 28, NI = 10, SP = BL / NI, items: THREE.Group[] = [], row = new THREE.Group(); g.add(row);
    const lat = (u: number): V3 => F(phi, u, 0);
    const belt = bx(row, BL + 2, 0.5, 3.4, T("#3a3f4a"), 0, 0.25, 0); belt.rotation.y = phi;
    for (let k = 0; k < NI; k++) { const p = unit(pr, th.cols, k, 1.2); p.scale.setScalar(1.7); p.rotation.y = phi; row.add(p); items.push(p); }
    const qb = { g: refTower(th, 1.2), top: 1.2 }; { const u0 = F(phi, 16.6, 0); qb.g.position.set(u0[0], 0.5, u0[2]); const lp = bx(row, 3.2, 0.5, 3.4, T("#3a3f4a"), 0, 0.25, 0); lp.position.set(u0[0], 0.25, u0[2]); lp.rotation.y = phi; } g.add(qb.g);      // Dec 11 w16 (redbull sheet: loose cans on the floor round him): the ONE measured brick stands on a landing table that continues the belt, never on the bare floor   // round 6: ONE brick at the end of the row is the measured height
    const grip = new THREE.Group(), gi = unit(pr, th.cols, 0, 1.2); grip.add(gi); grip.visible = false; g.add(grip);      // round 7 hands_empty: the insert shows ONE item of the row held in both hands (a hand close-up), the only forearm insert of the line
    { const bb = new THREE.Box3().setFromObject(gi), w0 = Math.max(bb.max.x - bb.min.x, bb.max.z - bb.min.z, 0.01); gi.scale.setScalar(3.4 / w0); grip.position.set(0, 6 - 0.25 * Math.tan(22 * PI / 180) * 3.4 * 6.5, 3); }      // the forearm rig's hands reach up to 0.4 half-frame-heights below the detail point: the held object hangs 0.25 below it, between them
    const gw = 3.4, ws = workStack(g, th, phi, -3.0, 0.6, 4.8);      // Dec 11 w16 (mms shot 7: face_cut + head_edge + hero_off_frame at all 108 compositions): a 7.5 m work path at hero 35-38% of the frame cannot fit a 9:16 act frame; 4.6 m like the ring / clock / pile lines; Dec 11 w19 (mms w18 shots 7 / 8: head_edge + face_cut at both ends of the path at hero 36%): 3.6 m
    return { g, act: "walk_row", main: [row], grip, dmain: [grip], q: { obj: qb.g, h: qb.top, w: 1.8, at: [qb.g.position.x, 0, qb.g.position.z] }, wide: { c: [0, 1.5, 2], hw: 16.5, hh: 3.5 }, detail: { c: [0, 6, 3], d: gw * 6.5 },
      heroAt: (t) => ws.heroAt(t), tools: ws.tools,
      tick: (t) => { ws.tick(); items.forEach((p, k) => { const x = ((((-BL / 2 + k * SP + t * 2.2) + BL / 2) % BL) + BL) % BL - BL / 2, e = Math.min(1, (BL / 2 - Math.abs(x)) / 2.5), q = lat(x); p.position.set(q[0], 0.5, q[2]); p.scale.setScalar(Math.max(0.001, 1.7 * e)); }); } };      // round 10: he takes a brick off the heap and stacks it at the end of the row
  }
  if (base === "stack") {
    const tw = towerOf(th, th.body === "moon" ? 42 : 30, th.body === "moon"); g.add(tw.g); flagAt(g, 0, tw.top, 0, "#ffd23f");      // Dec 13 w61 (w60: wide_unreadable, hero 10% on a 42 m stack): a TALLER-FIT wide: the tower is 30 m (a portrait frame holds it with the hero at ~12%+), the wide is fitted to its real box + his path (fit), not the fixed 11 m half-width
    let wideS = { c: [0, tw.top / 2, 2] as V3, hw: 11, hh: tw.top / 2 + 3 };
    if (ln.far && ln.qv) {   // round 7 scale class "far": the tower seen from far away with Everest (true ratio, text label) standing beside it
      const eh = clamp(tw.top * 8848 / ln.qv, 3, tw.top * 0.95), ev = everest(eh), E = F(phi, 4 + eh * 0.42, -4); ev.position.set(E[0], 0, E[2]); g.add(ev);
      refLabel(g, "EVEREST 8.8 KM", E[0], eh + 2.6, E[2], 2.6); const cc = F(phi, 4, 2, tw.top / 2);
      wideS = { c: [cc[0], cc[1], cc[2]] as V3, hw: 4 + eh * 0.9 + 6, hh: tw.top / 2 + 4 };
    }
    // Dec 11 w17 (switch w16 sheet: copies spinning down the tower = clutter): no falling copies, the tower is built by his hands only
    const A = F(phi, -3.6, 4.8), B = F(phi, 1.0, 4.8), { S, K } = workSpots(A, B, phi), heap = new THREE.Group(); heap.position.set(S[0], 0, S[2]); g.add(heap);
    heapAt(pr, th, 2, 1.4).children.slice().forEach((c) => heap.add(c));
    const mini: THREE.Group[] = [], mh = propH(pr, th.cols) * HELD_K, maxN = Math.max(1, Math.floor(STACK_TOP / mh));
    for (let k = 0; k < Math.min(4, maxN + 1); k++) { const p = unit(pr, th.cols, k + 5, 1.2, true); p.scale.setScalar(HELD_K); p.position.set(K[0], 0.05 + k * mh, K[2]); p.rotation.set(0, phi, 0); g.add(p); mini.push(p); }
    let last = carryCycle(0, A, B, phi);
    return { g, act: "stack_bricks", main: [tw.g], q: { obj: tw.g, h: tw.top, w: 1.8, at: [0, 0, 0] }, dmain: [...mini, heap], wide: { ...wideS, fit: true }, detail: { c: [K[0], 2.5, K[2]], d: 15 },
      tools: [...mini, heap],
      heroAt: (t) => { last = carryCycle(t, A, B, phi); return withReach(last, Math.min(maxN, 2 + (last.c % 3)), mh); },      // round 10: every class (the far wide too) stacks bricks with his hands on them, never patrols
      tick: (t) => { const n = Math.min(maxN, 2 + (last.c % 3) + (last.placed ? 1 : 0)); mini.forEach((p, k) => { p.visible = k < n; }); } };
  }
  if (base === "thing" || base === "moon") {
    const nm = base === "moon" ? "moon" : key.slice(6), act = PART_ACTS[nm];
    if (!act) throw new Error("WORLD: missing library part '" + nm + "' (no generic prop or act: add a procedural part + act, see content/ROUTINE.md)");
    if (PROC[nm]) return PROC[nm](th, i, ln);
    const t2 = makeThing(nm), s = 9 / t2.size, o = new THREE.Group(); t2.root.scale.setScalar(s); o.add(t2.root); g.add(o); const veh = act === "ride";
    const main: THREE.Object3D[] = [o]; let wide = { c: [0, 5, 0] as V3, hw: 10, hh: 7 }, q: Piece["q"];
    if (ln.meas) {   // a distance line: a tower of the story's prop three times as high beside the thing, with a level line from the thing's top: it measures something
      const tw = towerOf(th, 27); tw.g.position.set(9, 0, 0); g.add(tw.g); main.push(tw.g); flagAt(g, 9, tw.top, 0, "#ffd23f"); levelLine(g, 0, 9, 9.2, 0, "#ffd23f"); wide = { c: [4, 14, 0] as V3, hw: 12, hh: 16 }; q = { obj: tw.g, h: tw.top, w: 1.8, at: [9, 0, 0] };
    }
    // Dec 10 (mms truck: the library truck is 21 m long, 9 / size made it 2.3x the box the stand point assumed, so he stood INSIDE / behind it: body_covered + face_covered at every composition): he stands clear of the thing's real footprint on the camera side (its extent along the camera azimuth + 2.4 m, at most 11 m: the pad is 13 m)
    o.updateMatrixWorld(true); const fb = (() => { if (veh) { o.position.set(0, 0, 0); o.rotation.y = -PI / 2; } o.updateMatrixWorld(true); return new THREE.Box3().setFromObject(o); })();
    let fext = 0; for (const X of [fb.min.x, fb.max.x]) for (const Z of [fb.min.z, fb.max.z]) fext = Math.max(fext, X * Math.sin(phi) + Z * Math.cos(phi));
    const stand = clamp(Math.max(5.2, ln.ho ?? 6, fext + 2.4), 5.2, 11);
    if (!ln.meas) wide = { ...wide, fit: true } as typeof wide;      // the wide is fitted to the thing's real box (a 21 m truck was cut by the fixed 10 m half-width)
    const ws = ACT_POSE[act] === "walk_up" || ACT_POSE[act] === "type" ? workStack(g, th, phi, -4.4, 1.0, stand) : null;      // Dec 11 (w5): a 5.4 m work path (was 7 m) beside the thing: the wide fits the thing + his whole path + head width, and a 7 m path made the clock wide small (mms: payoff_small / head_edge at every distance);      // Dec 10: a use / play act (clock, console) works the story's prop at the thing too: the bare "type" pose faced the lens with empty hands (mms: hero_idle + presenting on the clock line). round 10: a tour / ride / show act = he works the story's prop beside the named thing (hands on it), never patrols
    return { g, act, main, q, wide, detail: { c: [0, 5, 0], d: 20 }, heroAt: ws ? (t) => ws.heroAt(t) : (t, tl, ph, ho) => actHero(act, t, phi, ho), tools: ws?.tools,
      tick: (t) => { ws?.tick(); t2.tick?.(t); if (veh) { o.position.set(0, 0, 0); o.rotation.y = -PI / 2; } else o.position.y = Math.abs(Math.sin(t * 1.6)) * 0.6; } };
  }
  throw new Error("WORLD: missing set-piece '" + key + "' (no generic sign: the plan lint lists missing parts)");
};

// ------------------------------------------------------------------ scenery per theme
const scatter = (th: WTheme, rnd: () => number): THREE.Group => {
  const g = new THREE.Group(), c = th.cols;
  for (let k = 0; k < 9; k++) {
    const a = (k / 9) * PI * 2 + rnd() * 0.4, r = PAD_R * (0.72 + rnd() * 0.2), kind = th.deco[k % th.deco.length], x = Math.cos(a) * r, z = Math.sin(a) * r, col = c[k % c.length];
    if ((z < -4 && Math.abs(x) < 15) || z > -2) continue;                  // the HQ stands there
    if (kind === "lollipops") { cy(g, 0.15, 0.15, 5, T("#fff4e0"), x, 2.5, z, 6); cy(g, 1.5, 1.5, 0.4, T(col), x, 5.3, z, 18).rotation.x = PI / 2; }
    else if (kind === "cones") ms(g, new THREE.ConeGeometry(1.4, 4.5, 8), T(col), x, 2.2, z);
    else if (kind === "neon") { const h = 5 + rnd() * 8; bx(g, 0.9, h, 0.9, T(dim(col, 0.4)), x, h / 2, z); bx(g, 0.35, h, 0.35, glowMat(col, 1.5), x, h / 2, z + 0.5); }
    else if (kind === "crystals") ms(g, new THREE.OctahedronGeometry(1.4 + rnd()), glowMat(col, 1.2), x, 2.4, z).scale.y = 2;
    else if (kind === "buildings") bx(g, 3, 4 + rnd() * 6, 3, T(dim(col, 0.9)), x, 3, z);
    else if (kind === "trees") { cy(g, 0.3, 0.4, 2, T("#7a4a2a"), x, 1, z, 6); sp(g, 1.7, T("#2fae4f"), x, 3.4, z); }
  }
  return g;
};

// ------------------------------------------------------------------ the world
type Core = { root: THREE.Group; lights: THREE.Light[]; bg: string; fog: THREE.Fog; camAt: (f: number) => CamOut; setComp: (i: number, comp: WPart["comp"]) => void; setPhase: (line: number, ph: number) => void; setWk: (line: number, wk: number) => void; setOff: (i: number, off: number) => void; tickAt: (f: number, cam: THREE.Vector3) => void; probeAt: (f: number) => WProbe; fitSigns: (cam: THREE.Camera) => void };
export type WProbe = { q?: { obj: THREE.Object3D; ref?: THREE.Object3D; ratio?: number }; line: number; hero?: Char; pose: string; poseAt: (frame: number) => void; kind: string; act: string; yaw: number; label: string; held: boolean; payoff: THREE.Object3D[]; signs: THREE.Object3D[]; /** round 10: the hands' work objects (presenting gate) + the pad's ground height (unsupported gate) */ tools: THREE.Object3D[]; ground: number };
const CORES = new Map<number, Core>();
const centre = (i: number): V3 => [0, 0, -i * SPACING];   // same route as world_format.centre

const makeCore = (w: WorldFull): Core => {
  const th = w.theme, root = new THREE.Group(), rnd = seeded(th.seed), L = w.lines;
  const hor = th.sky[1], top = th.sky[0];
  const sky = new THREE.SphereGeometry(900, 24, 16), cs: number[] = [], A = new THREE.Color(top), B = new THREE.Color(hor), p0 = sky.attributes.position;
  for (let k = 0; k < p0.count; k++) { const y = p0.getY(k) / 900, c = B.clone().lerp(A, clamp(Math.pow(Math.max(0, y), 0.7) * 1.15)); cs.push(c.r, c.g, c.b); }
  sky.setAttribute("color", new THREE.Float32BufferAttribute(cs, 3));
  const dome = new THREE.Mesh(sky, new THREE.MeshBasicMaterial({ vertexColors: true, side: THREE.BackSide, fog: false, depthWrite: false })); dome.renderOrder = -10; dome.userData.gsky = true; root.add(dome);
  if (th.stars || th.tod !== "day") { const n = 420, pa = new Float32Array(n * 3); for (let k = 0; k < n; k++) { const a = rnd() * PI * 2, y = 0.15 + rnd() * 0.85, r = 850; pa[k * 3] = Math.cos(a) * Math.sqrt(1 - y * y) * r; pa[k * 3 + 1] = y * r; pa[k * 3 + 2] = Math.sin(a) * Math.sqrt(1 - y * y) * r; }
    const gg = new THREE.BufferGeometry(); gg.setAttribute("position", new THREE.BufferAttribute(pa, 3)); root.add(new THREE.Points(gg, new THREE.PointsMaterial({ color: "#ffffff", size: 4, sizeAttenuation: false, fog: false }))); }
  { const bearing = MOON_BEARING, ex = -Math.sin(bearing) * SKY_R, ez = -Math.cos(bearing) * SKY_R, ey = SKY_R * 0.47;   // a real sky: the Moon (grey, shaded, far away) for a moon topic, a sun with a halo by day
    if (th.body === "moon") {
      const geo = new THREE.IcosahedronGeometry(105, 4), pos = geo.attributes.position, col: number[] = [], lo = new THREE.Color("#7c7c86"), hi = new THREE.Color("#d9d6cc"), ld = new THREE.Vector3(0.7, 0.45, 0.55).normalize(), nv = new THREE.Vector3();
      for (let k = 0; k < pos.count; k++) { nv.set(pos.getX(k), pos.getY(k), pos.getZ(k)).normalize(); const x = nv.x * 105, y = nv.y * 105, z = nv.z * 105, n = 0.5 + 0.5 * Math.sin(x * 0.11 + 1) * Math.sin(y * 0.13 + 2) * Math.sin(z * 0.12 + 3), cr = Math.max(0, Math.sin(x * 0.31) * Math.sin(y * 0.29 + 1) * Math.sin(z * 0.33 + 2) - 0.55) * 1.6, sh = 0.32 + 0.68 * clamp(nv.dot(ld) * 0.6 + 0.55), c = lo.clone().lerp(hi, 0.3 + 0.7 * n).multiplyScalar(sh * (1 - cr * 0.5)); col.push(c.r, c.g, c.b); }
      geo.setAttribute("color", new THREE.Float32BufferAttribute(col, 3));
      const mo = new THREE.Mesh(geo, new THREE.MeshBasicMaterial({ vertexColors: true, fog: false })); mo.position.set(ex, ey, ez); dome.add(mo);
      { const pxy = new THREE.Mesh(new THREE.SphereGeometry(62, 8, 6), new THREE.MeshBasicMaterial({ colorWrite: false, depthWrite: false, fog: false })); pxy.position.copy(mo.position); dome.add(pxy); skyMoon = pxy; }      // Dec 12 w38: an invisible sphere the size of the Moon's disc: the Moon line's payoff box (a mesh's AABB, so the cratered icosphere's own box would be ~25% too wide)
      const halo = new THREE.Mesh(new THREE.SphereGeometry(128, 20, 14), new THREE.MeshBasicMaterial({ color: "#c9d6ff", transparent: true, opacity: 0.12, fog: false, depthWrite: false })); halo.position.copy(mo.position); dome.add(halo);
    } else if (th.body === "sun") {
      const sun = new THREE.Mesh(new THREE.SphereGeometry(48, 20, 14), new THREE.MeshBasicMaterial({ color: "#fff3b0", fog: false })); sun.position.set(ex, ey, ez); dome.add(sun);
      const halo = new THREE.Mesh(new THREE.SphereGeometry(95, 20, 14), new THREE.MeshBasicMaterial({ color: "#ffe9a0", transparent: true, opacity: 0.22, fog: false, depthWrite: false })); halo.position.copy(sun.position); dome.add(halo);
    } }
  const night = th.tod === "night";
  // ---- a real lit world: a ground plane to the horizon, hazy hills in the distance (the sky dome, sun and clouds above), pads are plazas ON the ground
  { const gcol = th.tod === "night" ? "#5368a0" : th.tod === "dusk" ? "#b99a72" : "#86c466", gm = new THREE.MeshToonMaterial({ color: gcol });
    const gr = ms(root, new THREE.CircleGeometry(1400, 48), gm, 0, -0.62, -SPACING * 2); gr.rotation.x = -PI / 2; gr.userData.noOcc = true; gr.userData.gsky = true;
    const hz = new THREE.Color(hor), gc = new THREE.Color(gcol), hr = seeded(th.seed + 77);
    for (let k = 0; k < 26; k++) { const a = (k / 26) * PI * 2 + hr() * 0.2, r = 520 + hr() * 220, h = 40 + hr() * 90, col = "#" + gc.clone().lerp(hz, 0.45 + hr() * 0.2).multiplyScalar(0.9).getHexString();
      const m = ms(root, new THREE.ConeGeometry(70 + hr() * 90, h, 7), new THREE.MeshBasicMaterial({ color: col }), Math.cos(a) * r, h / 2 - 1, -SPACING * 2 + Math.sin(a) * r); m.userData.noOcc = true; m.userData.gsky = true; } }
  // the azimuth of the track camera at the middle of each line's first shot: the hero's act and every shot of the line are framed from it
  const trk = (f: number) => { const k = clamp(f / w.step, 0, w.track.length - 1.001), i = Math.floor(k), a = w.track[i], b = w.track[i + 1] ?? a, q = k - i; return [lerp(a[1], b[1], q), lerp(a[3], b[3], q)]; };
  L.forEach((ln, i) => { const c = centre(i), q = trk(ln.a + Math.min(ln.n * 0.4, 30)); ln.phiL = Math.atan2(q[0] - c[0], q[1] - c[2]); });
  const stations: { grp: THREE.Group; piece: Piece; hero: Char; t0: number; carry: THREE.Group; pose?: string; /** the HQ building + the scatter: scenery that turns with him in the act sides */ deco?: THREE.Object3D[] }[] = [];
  const bills: THREE.Object3D[] = [];
  L.forEach((ln, i) => {
    const c = centre(i), grp = new THREE.Group(); grp.position.set(...c); root.add(grp);
    cy(grp, PAD_R, PAD_R, 0.6, new THREE.MeshToonMaterial({ color: new THREE.Color(th.pad) }), 0, -0.3, 0, 40);
    ms(grp, new THREE.TorusGeometry(PAD_R, 0.35, 8, 60), glowMat(th.rim, night ? 1.8 : 1.1), 0, 0, 0).rotation.x = PI / 2;
    const r2 = seeded(th.seed + i * 13);
    const kinds = th.hq === "lab" ? ["lab", "office"] : th.hq === "factory" ? ["factory", "store"] : th.hq === "studio" ? ["studio", "office"] : th.hq === "store" ? ["store", "factory"] : ["office", "lab"];
    const hq = hqBuild(kinds[i % 2 === 0 || i % 3 === 0 ? 0 : 1], th, i, r2); hq.position.set(-15, 0, -10); hq.rotation.y = 0.35; hq.scale.setScalar(0.85); grp.add(hq);
    const scat = scatter(th, r2); grp.add(scat);
    const piece = makePiece(ln.pic, th, i, ln); grp.add(piece.g);
    const hero = makeChar(w.look); hero.root.scale.setScalar(HERO_K); grp.add(hero.root);
    { const fill = new THREE.PointLight("#fff2e0", 55 * (1 + (th.lift ?? 0) * 4), 13, 2); fill.position.set(0.3, 1.5, 1.5); hero.root.add(fill); }   // round 3: a face fill that lights ONLY the hero (the scene stays un-blown; the face gate's lift scales this)
    const carry = unit(th.prop, th.cols, 0, 1.2); carry.scale.setScalar(HELD_K); carry.visible = false; grp.add(carry);
    stations.push({ grp, piece, hero, t0: ln.a - 44, carry, deco: [hq] });
  });
  // Dec 11 w26 (mms w25 shot 13 / redbull shot 15: ending_presenting, the reel's last frame was a carry with the hands still on the piece, facing the lens): the LAST line's work cycle is timed so that its final frame is the moment the piece is set down (cycle 3.5 s: place 1.9-2.9, the set-down at 2.5; u = 2.4), whatever
  // the plan's act phase: a hero who ends a reel works (hands on the tower), he never ends it walking with the piece. Only for pieces that run the pickup / carry / place cycle
  { const li = L.length - 1, ps = w.parts.filter((q) => q.line === li), pc = stations[li]?.piece;
    if (pc && ps.length) {
      const tlE = (Math.max(...ps.map((q) => q.a + q.n)) - 1 - L[li].a) / 30, h0 = pc.heroAt, TC = 3.5;
      let cyc = false; for (let k = 0; k < 14; k++) if (h0(k * 0.25, k * 0.25, L[li].phiL ?? 0.8, L[li].ho ?? 6).pose === "place") cyc = true;
      h0(0, 0, L[li].phiL ?? 0.8, L[li].ho ?? 6);
      // Dec 11 w27 (cloud 48914348481: ending_presenting on all 3 reels although the LAST frame was the set-down): the gate judges the LATER gate frame of every shot of the last line (quality_gates.gate_fracs: >= 0.9 s into the shot; the 25% frame too when past 0.65 s), not the last frame,
      // and that frame sat in the carry. The cycle phase is searched so that every judged frame of the last line stands inside u 0.8-2.85 (pickup's end, carry, place: never the empty-handed walk back, whose 1.4 s window fails presenting), as far from both edges as possible;
      // the final frame then prefers the set-down (u = 2.4) as a tie-break. The phase depends only on the line time (never on the composition's own offset), so every candidate sees the same hero
      const tg: number[] = [], te: number[] = [];
      for (const q of ps) { if (q.kind === "insert") continue; const n = q.n, f2a = Math.max(Math.floor(n * 0.6), Math.ceil(0.73 * 30)), f2 = f2a > n - 1 ? Math.floor(n * 0.6) : f2a, f1 = Math.min(Math.floor(n * 0.25), Math.max(0, f2 - 1));
        tg.push((q.a + f2 - L[li].a) / 30); if (f1 / 30 > 0.6) tg.push((q.a + f1 - L[li].a) / 30);
        if ((n - 1) / 30 - f2 / 30 > 0.25) te.push((q.a + n - 1 - L[li].a) / 30); }      // Dec 11 w28: the probe judges the shot's END window too (limb / idle = the worse of the two): its end moment stands in work, never the walk back (u 0.4-2.95)
      // Dec 12 w41 (cloud 48999635472: converse 13 / hotwheels 14 hero_idle, oreo 11 ending_presenting): a last line of 3.7-5.2 s has judged moments 2.6-3.5 s apart, a 3.5 s cycle has 2.05 s of work: no phase fits them all (the best phase left a frame in the pickup or the walk back). The phase search first runs on the plain cycle (CYC_X 0, nothing changes for a line it solves);
      // a line it cannot solve (some judged moment outside the work part, bv < 0) lengthens the work part (CYC_X: squaring the piece on the tower before the set-down) by 0.25 s steps up to 2.5 s, the first that puts every judged moment inside it with a 0.15 s margin (else the best)
      const search = (X: number, po = false) => alignCycle(tg, te, tlE, X, TC, po);
      let best = search(0); if (best.bv < 0) { for (let X = 0.25; X <= 2.5 + 1e-9; X += 0.25) { const r = search(X); if (r.bv > best.bv) best = r; if (r.bv >= 0.15) { best = r; break; } } }
      // Dec 13 w57 (jellybelly w56 run 49104356192: a 6.4 s ring line, judged moments 5.4 s apart, the place window of a cycle with X <= 2.5 is 3.45 s: shot 14 ending_presenting at the carry, the plain phase won): the place-only search may stretch the squaring up to the judged span (+0.3 s margin), at most 6 s
      const span = tg.concat(te).length ? Math.max(...tg, ...te) - Math.min(...tg, ...te) : 0, XP = Math.min(6, Math.max(2.5, Math.ceil((span + 0.3 - 0.95) / 0.25) * 0.25));
      { let pb = search(0, true); if (pb.bv < 0.1) for (let X = 0.25; X <= XP + 1e-9; X += 0.25) { const r = search(X, true); if (r.bv > pb.bv) pb = r; if (r.bv >= 0.1) break; }
        if (pb.bv >= 0.1) best = pb; }      // w48: the place-only phase wins whenever one puts every judged frame inside the set-down with a 0.1 s margin (else the plain phase above)
      const bs = best.bs, cx = best.X, TX = TC + cx;
      if (cyc) pc.heroAt = (t, tl, phi, ho) => { CYC_X = cx; try { return h0(t + ((((bs + tl - t) % TX) + TX) % TX), tl, phi, ho); } finally { CYC_X = 0; } };
    } }
  // Dec 12 w41 (cloud 48999635472 crayola: shot 4 presenting + hero_small + similar_shot at a pickup, shots 2-4 of a 4.8 s line judged 3.8 s apart, a plain cycle has 2.05 s of work): the planner marks a line that no plain act phase solves with ph >= 10 (world_plan STRETCH_PH, X = ph - 10 s of extra work at the tower);
  // the renderer then runs that line's cycle stretched and aligned like the last line's (alignCycle: every judged moment inside the work part). ph is read at CALL time: the planner's candidates set it per measurement. A line with ph < 10 is untouched
  for (let li = 0; li < L.length - 1; li++) {
    const ps = w.parts.filter((q) => q.line === li && q.kind !== "insert"), pc = stations[li]?.piece; if (!pc || !ps.length) continue;
    const h0 = pc.heroAt; let cyc = false; for (let k = 0; k < 14; k++) if (h0(k * 0.25, k * 0.25, L[li].phiL ?? 0.8, L[li].ho ?? 6).pose === "place") cyc = true;
    h0(0, 0, L[li].phiL ?? 0.8, L[li].ho ?? 6); if (!cyc) continue;
    const tg: number[] = [], te: number[] = [];
    for (const q of ps) { const n = q.n, f2a = Math.max(Math.floor(n * 0.6), Math.ceil(0.73 * 30)), f2 = f2a > n - 1 ? Math.floor(n * 0.6) : f2a, f1 = Math.min(Math.floor(n * 0.25), Math.max(0, f2 - 1));
      tg.push((q.a + f2 - L[li].a) / 30); if (f1 / 30 > 0.6) tg.push((q.a + f1 - L[li].a) / 30);
      if ((n - 1) / 30 - f2 / 30 > 0.25) te.push((q.a + n - 1 - L[li].a) / 30); }
    const cache = new Map<number, number>();
    pc.heroAt = (t, tl, phi, ho) => { const phx = L[li].ph ?? 0; if (phx < 10) return h0(t, tl, phi, ho);
      const X = Math.min(2.5, Math.max(0, phx - 10)); let bs = cache.get(X); if (bs === undefined) { bs = alignCycle(tg, te, null, X).bs; cache.set(X, bs); }
      CYC_X = X; try { return h0(bs + tl, tl, phi, ho); } finally { CYC_X = 0; } };
  }
  // Dec 17 ACT SIDES (pf6; spam 12-14 / barbie 13-15 / bigmac 14-17 / billy 14: similar_shot on the 3rd / 4th act of a 3-4 act line; the camera stays on the front half of the hero, and his facing barely changes during a line, so three acts >= 25 deg apart did not fit in ~50 deg):
  // from the 3rd act of a line on, he WORKS FROM ANOTHER SIDE of the thing: his stand points, the supply crate and the tower (the piece's tools) turn round the pad centre by +100 deg (3rd act), -100 deg (4th act), 0 (5th), the named thing itself stays: the cut between acts hides the step round it, he keeps his work cycle (never idle),
  // his facing turns with the work spot so the front window of the camera turns too (real yaw separation), and the thing is seen from another side. R depends only on the part the line time falls in (rotAt); heroAt carries it, setRig turns the tools
  const ACT_ROT = [0, 0, 1.75, -1.75], Y_AX = new THREE.Vector3(0, 1, 0);
  const rotAt: ((tl: number) => number)[] = L.map(() => () => 0), rigR: number[] = L.map(() => 0);
  const rigs: { o: THREE.Object3D; p: THREE.Vector3; q: THREE.Quaternion }[][] = L.map(() => []);
  for (let li = 0; li < L.length; li++) {
    const pc = stations[li]?.piece, acts = w.parts.filter((q) => q.line === li && q.kind === "act").sort((a, b) => a.a - b.a), lp = w.parts.filter((q) => q.line === li);
    // the tools and the scenery that stands round the work (the parked truck, a wall, the HQ building and the decor of the pad) turn with him, so what stood beside him stands beside him from the new side too (pf6 spam 14: the truck, left in place, came between the turned lens and him, 100% covered); only the named thing (pc.main, unless he works at it) stays
    const objs = pc ? [...new Set([...(pc.tools ?? []), ...pc.g.children.filter((o) => !pc.main.includes(o))])].filter((o) => o.parent === pc.g).concat(stations[li].deco ?? []) : [];
    if (!pc || acts.length < 3 || !objs.length) continue;
    rigs[li] = objs.map((o) => ({ o, p: o.position.clone(), q: o.quaternion.clone() }));
    const h0 = pc.heroAt;
    // Dec 17 (pf6 round 3: barbie 11 / billy 5, 83% / 72% behind a BoxGeometry at every composition): the named thing stays while he turns round the pad centre, so a fixed +-100 degrees can put his work spot INSIDE the thing's footprint (billy: the truck's cab, his spot at its end)
    // or the thing between him and every lens of his front window (barbie: the reference tower stood in front of him, the lens behind it). The 3rd / 4th act turn by the first of these angles whose rotated spots (3 moments of each act) stand clear of the named thing and whose
    // front window (the lens 4.9 m / DCAM out, +-0.5 rad round his facing) is not blocked by it; the stock +-1.75 is tried first and kept whenever it is clear
    const actRot = ACT_ROT.slice();
    const mains = pc.main.length ? (stations[li].grp.updateMatrixWorld(true), pc.main.map((o) => new THREE.Box3().setFromObject(o)).filter((b) => !b.isEmpty() && b.max.y > 3)) : [];
    if (mains.length && acts.length >= 3) {
      const ln = L[li], cc = stations[li].grp.position, DC = 4.9 / (2 * 0.333 * Math.tan((22 * PI) / 180));
      const blockedBy = (x: number, z: number, dx: number, dz: number, len: number, pad: number) => mains.some((b) => { let t0 = 0, t1 = len; for (const [o, d, lo, hi] of [[x, dx, b.min.x - pad, b.max.x + pad], [z, dz, b.min.z - pad, b.max.z + pad]]) { if (Math.abs(d) < 1e-9) { if (o < lo || o > hi) return false; } else { const a = (lo - o) / d, c2 = (hi - o) / d; t0 = Math.max(t0, Math.min(a, c2)); t1 = Math.min(t1, Math.max(a, c2)); if (t0 > t1) return false; } } return true; });
      const score = (k: number, R: number, soft = true): number => { const q = acts[k]; let sc = 0; const sn = Math.sin(R), cs = Math.cos(R);
        for (const fq of [0.25, 0.6, 0.8]) { const tk = Math.max(0, (q.a + q.n * fq - ln.a) / 30), h = h0(tk + 0.8 + li * 0.3 + (ln.ph ?? 0), tk, ln.phiL ?? 0.8, ln.ho ?? 6), X = cc.x + h.pos[0] * cs + h.pos[2] * sn, Z = cc.z - h.pos[0] * sn + h.pos[2] * cs, F = h.face + R;
          if (blockedBy(X, Z, 1, 0, 0, 1.2)) sc += 10;      // his work spot stands inside the named thing
          for (const d of [-0.5, -0.25, 0, 0.25, 0.5]) if (blockedBy(X, Z, Math.sin(F + d), Math.cos(F + d), DC * 0.8, 0.3)) sc++; }
        // his path over the act, across the lens axis: the fit has to hold all of it inside the frame (barbie 11 at -1.3: a 9 m wide union across the lens, head_edge); the lens yaw stands 0.4 rad off his facing on the side of the part's own offset (the fit's start, +-0.2 for its window), the best of those counts
        const ps: { x: number; z: number; f: number }[] = [];
        for (let j = 0; j <= 8; j++) { const tk = Math.max(0, (q.a + q.n * j / 8 - ln.a) / 30), h = h0(tk + 0.8 + li * 0.3 + (ln.ph ?? 0), tk, ln.phiL ?? 0.8, ln.ho ?? 6); ps.push({ x: h.pos[0] * cs + h.pos[2] * sn, z: -h.pos[0] * sn + h.pos[2] * cs, f: h.face + R }); }
        let best = 9e9; for (const d of [-0.2, 0, 0.2].map((e) => e + 0.4 * (q.off >= 0 ? 1 : -1))) { let lo = 9e9, hi = -9e9; for (const p of ps) { const Y = ps[0].f + d, v = p.x * Math.cos(Y) - p.z * Math.sin(Y); lo = Math.min(lo, v); hi = Math.max(hi, v); } best = Math.min(best, hi - lo); }
        if (soft) sc += 1.0 * best;
        return sc; };
      const CAND = [1.75, -1.75, ...[1.3, 1.4, 1.5, 1.6, 1.7, 1.8, 1.9, 2.0, 2.1, 2.2, 2.3, 2.4, 2.5, 2.6, 2.7, 2.8].flatMap((r) => [r, -r])];
      const pick = (k: number, bad: number[]): number => { let bR = ACT_ROT[k], bS = 1e9; const ok = (R: number) => bad.every((q) => Math.abs(Math.atan2(Math.sin(R - q), Math.cos(R - q))) > 1.2);
        for (const R of [ACT_ROT[k], ...CAND]) { if (!ok(R)) continue; const sc = score(k, R); if (sc < bS - 1e-9) { bS = sc; bR = R; } } return bR; };
      const base3 = score(2, ACT_ROT[2], false) + (acts.length > 3 ? score(3, ACT_ROT[3], false) : 0);
      if (base3 > 0) { actRot[2] = pick(2, [0]); if (acts.length > 3) actRot[3] = pick(3, [0, actRot[2]]); }
    }
    rotAt[li] = (tl: number) => { const f = L[li].a + tl * 30 + 1e-6; let p = lp[0]; for (const q of lp) if (f >= q.a) p = q; const k = p.kind === "act" ? acts.indexOf(p) : -1; return k < 0 ? 0 : actRot[k % actRot.length]; };
    pc.heroAt = (t, tl, phi, ho, tr) => { const h = h0(t, tl, phi, ho), R = rotAt[li](tr ?? tl); if (!R) return h; const sn = Math.sin(R), cs = Math.cos(R); return { ...h, pos: [h.pos[0] * cs + h.pos[2] * sn, h.pos[1], -h.pos[0] * sn + h.pos[2] * cs] as V3, face: h.face + R }; };
  }
  const setRig = (li: number, R: number) => { if (R === rigR[li]) return; rigR[li] = R; const q = new THREE.Quaternion().setFromAxisAngle(Y_AX, R); rigs[li].forEach((g) => { g.o.position.copy(g.p).applyAxisAngle(Y_AX, R); g.o.quaternion.copy(q).multiply(g.q); }); stations[li].grp.updateMatrixWorld(true); };
  root.traverse((o) => { if (o.userData.bill) bills.push(o); });
  th.land.slice(0, 3).forEach((nm, k) => { try { const t = makeThing(nm), s = (55 + rnd() * 20) / t.size; t.root.scale.setScalar(s); t.root.position.set((k % 2 ? 1 : -1) * (220 + rnd() * 40), -4, -SPACING * (k * 1.6 + 1.2)); root.add(t.root); } catch { /* unknown name: skip */ } });
  for (let k = 0; k < 16; k++) { const c = sp(root, 4 + rnd() * 4, new THREE.MeshBasicMaterial({ color: night ? dim(hor, 0.9) : "#ffffff", transparent: true, opacity: night ? 0.25 : 0.85, fog: false }), (rnd() - 0.5) * 340, 20 + rnd() * 40, -rnd() * SPACING * (L.length + 1) - 30); c.scale.set(2.2, 0.7, 1.2); c.userData.gsky = true; }
  // round 9 SCALE LADDER: one backdrop group per line (sky dome + ground + its own features), shown only while its line is on screen; the global sky, hills and clouds hide meanwhile
  const bds: (THREE.Group | null)[] = L.map((ln, i) => { if (!ln.bd) return null; const b = makeBackdrop(ln.bd, th.seed + i * 31); if (b) { b.position.set(...centre(i)); root.add(b); } return b; });
  const gsky: THREE.Object3D[] = []; root.traverse((o) => { if (o.userData.gsky) gsky.push(o); });
  // round 3 LIGHTING: faces must read. A brand-palette ambient FLOOR (a pale tint of the brand's main colour, never below 0.9) plus a KEY light that follows the camera and aims at the active hero, so no scene is ever too dark for a face
  const floorCol = "#" + new THREE.Color(th.cols[0] ?? "#ffffff").lerp(new THREE.Color("#ffffff"), 0.75).getHexString();
  const lift = 1 + (th.lift ?? 0), key = new THREE.DirectionalLight("#fff6ea", (night ? 2.2 : 1.7) * lift); root.add(key.target);
  const lights: THREE.Light[] = [new THREE.HemisphereLight(night ? "#a9b6f0" : "#ffffff", night ? "#3a3870" : "#c9d6ea", night ? 1.9 : 1.6), new THREE.AmbientLight(floorCol, (night ? 1.1 : 0.9) * lift), (() => { const d = new THREE.DirectionalLight(th.sun, night ? 1.4 : 2.4); d.position.set(30, 60, 40); return d; })(), key];
  // ---- camera: the sampled track (pipeline/world_format.camera_track) carries the camera between pads; inside a line every shot is its own KIND:
  //   wide   = the whole named thing (top included) + the hero as the scale reference, from far enough that the wide box fits the safe zone
  //   act    = the hero doing the line's action, 45% of the frame (medium)
  //   insert = a close-up on the detail of the action (the brick being placed, the summit, the tape), hero optional
  const tr = w.track, st = w.step, PARTS = w.parts;
  const trackAt = (f: number): { from: V3; look: V3 } => {
    const k = clamp(f / st, 0, tr.length - 1.001), i = Math.floor(k), a = tr[i], b = tr[i + 1] ?? a, q = k - i;
    return { from: [lerp(a[1], b[1], q), lerp(a[2], b[2], q), lerp(a[3], b[3], q)], look: [lerp(a[4], b[4], q), lerp(a[5], b[5], q), lerp(a[6], b[6], q)] };
  };
  const partAt = (f: number, line: number): WPart => { let p = PARTS.find((q) => q.line === line) ?? PARTS[0]; for (const q of PARTS) if (q.line === line && f >= q.a) p = q; return p; };
  const curLine = (f: number) => { let cur = 0; while (cur + 1 < L.length && f >= L[cur + 1].a) cur++; return cur; };
  const DCAM = 4.9 / (2 * 0.333 * Math.tan((22 * PI) / 180)), TAN_V = Math.tan((22 * PI) / 180), TAN_H = TAN_V * (1080 / 1920);
  const wrapA = (a: number) => Math.atan2(Math.sin(a), Math.cos(a));
  /** round 8 (back_only): the camera stays on the hero's FRONT half, within +-70 degrees of his facing */
  const frontPh = (want: number, face: number, lim = 0.9) => face + clamp(wrapA(want - face), -lim, lim);
  /** Dec 11 back_view (Sam: nobody shown from behind): the camera azimuth `want` is kept within `lim` radians of his facing AT THIS FRAME (the old clamp used his facing at the middle of the shot, so a hero who turns during the act showed his back at the sampled frames).
   *  The wrap is centred on the side of the part's offset, so the camera never flips sides across the back of him: it follows his turn from the side it is on. */
  const followFace = (want: number, face: number, side: number, lim = 0.95) => { const c0 = 0.4 * (side >= 0 ? 1 : -1); let d = want - face; d -= 2 * PI * Math.round((d - c0) / (2 * PI)); return face + clamp(d, -lim, lim); };
  const pyawCache = new Map<string, number>(), nxCache = new Map<string, number>();
  const shotAt0 = (f: number, best: number, noRef = false): { from: V3; look: V3; part: WPart; ph: number } => {
    const ln = L[best], stn = stations[best], c = stn.grp.position, part = partAt(Math.max(f, ln.a), best), tl = Math.max(0, (f - ln.a) / 30), moonLn = !!ln.tilt && ln.pic === "thing:moon";      // Dec 12 w38: the Moon line's own cameras (the Moon big and clear in the upper frame, the tower beam climbing to it, the hero low in the frame)
    const tm = Math.max(0, (part.a + part.n / 2 - ln.a) / 30), hm = stn.piece.heroAt(tm + 0.8 + best * 0.3 + (ln.ph ?? 0), tm, ln.phiL ?? 0.8, ln.ho ?? 6);
    // Dec 7 round 5 (face_cut / back_only): an ACT shot's camera sits on the FRONT side of the hero (his facing at the middle of the shot, +/- the part's offset): his face is always seen, never his back
    let ph = (ln.phiL ?? 0.8) + part.off;
    if (part.kind === "act") ph = hm.face + part.off * 0.5;
    else if (part.kind === "wide" && !(ln as any).orbit) ph = frontPh(ph, hm.face);      // round 8: a wide shot never shows his back either (the orbit view keeps its side-on azimuth: the line must stand side-on)
    else if (part.kind === "wide") ph = (ln.phiL ?? 0.8) + clamp(part.off, -0.3, 0.3);      // round 9: the orbit view's tower line stands side-on to the phiL camera; the gate autofix may swing a repeated shot by 30 degrees a time, which turned the line END-ON: the swing is capped at 17 degrees
    const h = stn.piece.heroAt(tl + 0.8 + best * 0.3 + (ln.ph ?? 0), tl, ln.phiL ?? 0.8, ln.ho ?? 6);
    let from: V3, look: V3;
    // round 8 composition (python world_parts comp): the background the camera looks onto behind the hero, the camera height, the hero's place in the frame, the size class
    const cp = part.kind === "act" && !ln.tilt ? part.comp : undefined;
    let cdy = NaN, clookUp = 0, csd = 0, ck = 1;
    if (cp) {
      stn.grp.updateMatrixWorld(true);
      const Hw = [c.x + hm.pos[0], c.z + hm.pos[2]], bb = new THREE.Box3(); stn.piece.main.forEach((o) => bb.expandByObject(o)); const tc = bb.getCenter(new THREE.Vector3());
      const fac = [c.x - 15, c.z - 10], tow = [tc.x, tc.z], u = (p: number[]) => { const dx = p[0] - Hw[0], dz = p[1] - Hw[1], m = Math.hypot(dx, dz) || 1; return [dx / m, dz / m]; };
      const qr = stn.piece.q?.ref; const mt = qr ? qr.getWorldPosition(new THREE.Vector3()) : null;
      let T: number[] | null = null;
      if (cp.bg === "factory") T = fac; else if (cp.bg === "tower") T = tow; else if (cp.bg === "mountain") T = mt ? [mt.x, mt.z] : [c.x + 20, c.z - 400];
      else if (cp.bg === "field") { const a = u(fac), b = u(tow); let dx = -(a[0] + b[0]), dz = -(a[1] + b[1]); if (Math.hypot(dx, dz) < 0.3) { dx = 1; dz = 0; } T = [Hw[0] + dx * 100, Hw[1] + dz * 100]; }
      if (T) ph = frontPh(Math.atan2(Hw[0] - T[0], Hw[1] - T[1]), hm.face);
      cdy = { low: -0.05, eye: 0.08, high: 0.34 }[cp.h] ?? 0.08; if (cp.bg === "sky") { cdy = -0.12; clookUp = 0.27; } else if (cp.h === "low") clookUp = 0.06;
      csd = { L: 0.07, C: 0, R: -0.07 }[cp.pos] ?? 0; ck = { near: 0.92, mid: 1, far: 1.25 }[cp.size] ?? 1;
      if (!noRef) {      // similar_shot: the gate compares a shot with the previous 2 of its line: the camera azimuth round the pad (judged at the shot's two gate frames, as the gate does) differs >= 35 degrees from the previous 2 acts of the line (the gate wants 25), inside his front half
        // Dec 12 w38 (redbull / switch / mms w37: similar_shot 2 / 1 / 2, 94 compositions tried and none >= 25 deg: the old step judged the azimuth at the middle of the shot against ONE earlier act, with the hero where he stands mid-shot; the gate samples 25% / 60% of the shot and 2 earlier shots): the same two frames, the same two neighbours, and the follow clamp (followFace) the camera is really under
        const pvs = PARTS.filter((q) => q.line === best && q.kind === "act" && q.a < part.a).slice(-2);
        if (pvs.length || PARTS.some((q) => q.line === best && q.kind === "act" && q.a > part.a)) {
          const gfr = (q: WPart): number[] => { const n = q.n, f2a = Math.max(Math.floor(n * 0.6), Math.ceil(0.73 * 30)), f2 = f2a > n - 1 ? Math.floor(n * 0.6) : f2a, f1 = Math.min(Math.floor(n * 0.25), Math.max(0, f2 - 1)); return [q.a + f1, q.a + f2]; };
          const cmean = (ys: number[]) => Math.atan2(ys.reduce((a, y) => a + Math.sin(y), 0), ys.reduce((a, y) => a + Math.cos(y), 0));
          const key = PARTS.filter((q) => q.line === best && q.kind === "act").map((q) => q.a + JSON.stringify(q.comp) + q.off).join("|") + "|" + (ln.ph ?? 0) + "|" + (ln.wk ?? 1);
          const pyaw = pvs.map((pv) => { const kk = key + "#" + pv.a; let v = pyawCache.get(kk); if (v === undefined) { v = cmean(gfr(pv).map((fx) => { const ps = shotAt(fx, best); return Math.atan2(ps.from[0] - c.x, ps.from[2] - c.z); })); pyawCache.set(kk, v); } return v; });
          const d0 = DCAM * ck, cs0 = Math.sqrt(1 - cdy * cdy), own = gfr(part);
          const yawOf = (pp: number) => cmean(own.map((fx) => { const tk = Math.max(0, (fx - ln.a) / 30), hq = stn.piece.heroAt(tk + 0.8 + best * 0.3 + (ln.ph ?? 0), tk, ln.phiL ?? 0.8, ln.ho ?? 6, tm), pe = followFace(pp, hq.face, part.off, 0.6); return Math.atan2(c.x + hq.pos[0] + Math.sin(pe) * d0 * cs0 - c.x, c.z + hq.pos[2] + Math.cos(pe) * d0 * cs0 - c.z); }));
          const gap = (pp: number) => { if (!pyaw.length) return 9; const y = yawOf(pp); return Math.min(...pyaw.map((q) => Math.abs(wrapA(y - q)))); };
          const THR = 0.62;
          const nxs = PARTS.filter((q) => q.line === best && q.kind === "act" && q.a > part.a).slice(0, 2);      // Dec 17 (every similar_shot of gates 49950618768 / 49968058012 = the 3rd / 4th act of a line whose wides were demoted to acts, 13 of 17, N vs N-2: act B stood 35 deg from act A, the cheapest spot, and the third act's +-34 degree front window then held no angle >= 25 deg from both): an act is placed where the next 2 acts of its line (their own front windows, the gate's 25 deg + margin) can still clear it and the one before it
          const yawNx = (pt: WPart, pp: number): number => {
            const kk = pt.a + JSON.stringify(pt.comp) + pt.off + "|" + pp.toFixed(3) + "|" + (ln.ph ?? 0); let v = nxCache.get(kk);
            if (v === undefined) { const dN = DCAM * ({ near: 0.92, mid: 1, far: 1.25 } as any)[pt.comp?.size ?? "mid"], cdN = pt.comp?.bg === "sky" ? -0.12 : ({ low: -0.05, eye: 0.08, high: 0.34 } as any)[pt.comp?.h ?? "eye"], cN = dN * Math.sqrt(1 - cdN * cdN); v = cmean(gfr(pt).map((fx) => { const tk = Math.max(0, (fx - ln.a) / 30), hq = stn.piece.heroAt(tk + 0.8 + best * 0.3 + (ln.ph ?? 0), tk, ln.phiL ?? 0.8, ln.ho ?? 6), pe = followFace(pp, hq.face, pt.off, 0.6); return Math.atan2(hq.pos[0] + Math.sin(pe) * cN, hq.pos[2] + Math.cos(pe) * cN); })); nxCache.set(kk, v); }
            return v;
          };
          const chainVal = (prev: number[], k: number): number => {      // the widest angle (rad) the next acts can all keep from the 2 acts before each (their own front windows, 41 azimuths each): max over their azimuths of min(gap, the rest of the chain)
            if (k >= nxs.length) return 9;
            const pt = nxs[k], tmN = Math.max(0, (pt.a + pt.n / 2 - ln.a) / 30), fN = stn.piece.heroAt(tmN + 0.8 + best * 0.3 + (ln.ph ?? 0), tmN, ln.phiL ?? 0.8, ln.ho ?? 6).face; let bv = -1;
            for (let i = -20; i <= 20; i++) { const y = yawNx(pt, fN + i * 0.03), g = Math.min(...prev.slice(-2).map((q) => Math.abs(wrapA(y - q)))); if (g <= bv) continue; const v = Math.min(g, chainVal([...prev, y], k + 1)); if (v > bv) bv = v; if (bv >= THR) break; }
            return bv;
          };
          const score = (q: number) => Math.min(gap(q), chainVal([...pyaw, yawOf(q)], 0));
          const SAFE = 0.5;      // 28.6 deg: the gate's 25 + the few degrees the final camera (truck, distance fit) can differ from this model
          const pk = "av|" + part.a + "|" + key + "|" + ph.toFixed(4); const hit = pyawCache.get(pk);
          if (hit !== undefined) ph = hit;
          else {
            if (gap(ph) < THR) { let bp = ph, bg = gap(ph); for (const dd of [0.15, -0.15, 0.3, -0.3, 0.45, -0.45, 0.6, -0.6, 0.8, -0.8, 1.0, -1.0]) { const q = frontPh(ph + dd, hm.face), g2 = gap(q); if (g2 >= THR) { bp = q; break; } if (g2 > bg) { bg = g2; bp = q; } } ph = bp; }      // the step as it was: >= 35 deg from the 2 acts before (or the widest the window has)
            if (nxs.length && score(ph) < SAFE) {      // only when that spot dooms a later act of the line: the nearest azimuth (EVERY azimuth of the window, not only +-1 rad of the composition's) that keeps the next acts >= SAFE, or within 0.015 rad of the widest chain the window offers
              const cands = [ph, ...Array.from({ length: 160 }, (_, k) => frontPh(ph + (k % 2 ? -1 : 1) * 0.02 * (1 + (k >> 1)), hm.face))], sc = cands.map(score), target = Math.min(SAFE, Math.max(...sc) - 0.015);
              ph = cands[sc.findIndex((v) => v >= target)];
            }
            pyawCache.set(pk, ph);
          }
        }
      }
    }
    if (part.kind === "act") ph = followFace(ph, h.face, part.off, 0.6);      // Dec 11 back_view: the act camera follows his turn within +-46 degrees of his facing at THIS frame (the head turns ~10 more: < 63 at the lens)
    if (part.kind === "wide" && moonLn) {
      // Dec 12 w38 (crayola w37: the Moon wide never passed, every Moon line became two near-identical acts, the Moon a smudge): the establishing view of the Moon line is the same look pulled back (1.35 x the act distance, so he stays >= 24% of the frame) from the Moon's other side (+8 degrees): the whole beam climbing to the Moon above him
      const D2 = DCAM * 1.25, hx = c.x + h.pos[0], hz = c.z + h.pos[2], hw2 = h.face + 0.4, sn = Math.sin(hw2), cs = Math.cos(hw2), fy = c.y + h.pos[1] + 1.4, bm = hw2 + 0.05;      // the lens 23 degrees round from where he faces; the Moon is turned to stand LEFT of the centre (+ 3 degrees: the disc is 16 degrees wide in a 25 degree frame, it must stay inside it), he stands right of it
      from = [hx + sn * D2 - cs * 1.0, fy, hz + cs * D2 + sn * 1.0]; look = [from[0] - sn * D2, fy + D2 * Math.tan(MOON_ELEV - 0.19), from[2] - cs * D2];
      dome.position.set(from[0], from[1], from[2]); dome.rotation.y = bm - MOON_BEARING; stn.piece.aimTo?.(bm);      // the dome (the Moon) turns with the camera: whichever way the lens looks, the Moon is there
    } else if (part.kind === "wide") {
      const W = stn.piece.wide, qq = stn.piece.q, hasRef = !!(qq && (qq.ref || qq.lab)), fitMode = W.fit || hasRef, wc = !ln.tilt ? part.comp : undefined;
      let wel = W.el ?? 0.08, wsd = 0, wsx = 0, wsz = 0;
      if (wc) {      // round 8: the wide shots differ too: camera height, the named thing's place in the frame, and (when no reference object has to stand beside it) the background behind it
        wsd = hasRef ? 0 : ({ L: 0.09, C: 0, R: -0.09 }[wc.pos] ?? 0);      // the named thing's place in the frame (the fit below keeps it inside the margin)
        wel = Math.max(0.03, (W.el ?? 0.08) * (hasRef && !(ln as any).orbit ? ({ low: 0.75, eye: 1, high: 2.0 }[wc.h] ?? 1) : ({ low: 0.4, eye: 1, high: hasRef ? 3 : 1.6 }[wc.h] ?? 1)));      // the horizon moves with the camera height (a piece whose heights must stay in true proportion keeps its elevation)
        if (!hasRef && !W.fit && !(ln as any).orbit) {
          stn.grp.updateMatrixWorld(true); const bw = new THREE.Box3(); stn.piece.main.forEach((o) => bw.expandByObject(o)); const pc = bw.getCenter(new THREE.Vector3());
          const T2 = wc.bg === "factory" ? [c.x - 15, c.z - 10] : wc.bg === "tower" ? null : wc.bg === "mountain" ? [c.x + 20, c.z - 400] : wc.bg === "field" ? [pc.x + 100, pc.z + 30] : null;
          if (T2) ph = frontPh(Math.atan2(pc.x - T2[0], pc.z - T2[1]), hm.face);
        }
      }
      if (hasRef && qq?.ref && qq.obj && !(ln as any).orbit) {      // round 9 scale_order: the named thing and its reference object stand at the SAME depth (the camera looks along the normal of the line between them), so the on-screen height ratio is the real ratio, not a perspective accident
        stn.grp.updateMatrixWorld(true); const pa = new THREE.Box3().setFromObject(qq.obj).getCenter(new THREE.Vector3()), pb = new THREE.Box3().setFromObject(qq.ref).getCenter(new THREE.Vector3());
        const ax = pb.x - pa.x, az = pb.z - pa.z;
        if (Math.hypot(ax, az) > 0.5) { const n0 = Math.atan2(-az, ax), cands = [n0, n0 + PI].map(wrapA).filter((q) => Math.abs(wrapA(q - hm.face)) <= 1.2); if (cands.length) ph = cands.reduce((u, v) => (Math.abs(wrapA(u - ph)) <= Math.abs(wrapA(v - ph)) ? u : v)); }
      }
      if (!hasRef && !(ln as any).orbit) {      // Dec 11 back_view: the same for a wide that has no reference object to stand square to (the hero is the scale there)
        // Dec 11 (w7, cloud 48752237604: mms clock wide 15% at the 25% frame / 21% at the 60% frame, factory 15% / 18%: the follow moved the camera 9-16 m during the shot): ONE azimuth for the whole shot when one exists that keeps his face
        // inside the same +-1.0 rad window at EVERY sampled frame of the part (so every frame shows the thing as big as the fit made it); only a hero who turns further than that makes the camera follow his turn frame by frame, as before
        const c0 = 0.4 * (part.off >= 0 ? 1 : -1), ph0 = ph, tw = (part.a - ln.a) / 30; let dlo = -9, dhi = 9; const dk: number[] = [];
        for (let k = 0; k <= 8; k++) { const tk = tw + (part.n / 30) * k / 8, hk = stn.piece.heroAt(tk + 0.8 + best * 0.3 + (ln.ph ?? 0), tk, ln.phiL ?? 0.8, ln.ho ?? 6, tm); let d = ph0 - hk.face; d -= 2 * PI * Math.round((d - c0) / (2 * PI)); dk.push(d); dlo = Math.max(dlo, -0.78 - d); dhi = Math.min(dhi, 0.78 - d); /* w8: 0.8 rad limit (a bowed head added 9-16 degrees at 1.0) */ }
        if (dlo <= dhi) ph = ph0 + clamp(0, dlo, dhi);
        else {
          // Dec 11 (w10, cloud 48762743109: switch pile wide payoff 16% at the 25% frame / 30% at the 60% frame, redbull ringearth wide 20% / 15%, the lens 25-40 m apart between the two frames): a carrying hero turns ~180 degrees inside the shot, no ONE azimuth keeps his face inside the window at all nine samples, so the camera followed his turn
          // frame by frame and swung round the pad: the frame the fit made was never the frame the gate saw. Still ONE azimuth: the one that keeps his face inside the window at the most samples, the two gate frames (25% and 60% = samples 2 and 5) counting three times; the follow is the fallback only when it cannot hold both gate frames
          let bs = -1, bd = 0; for (let g = -40; g <= 40; g++) { const dd = g * 0.04; let sc = 0; dk.forEach((d, k) => { if (Math.abs(d + dd) <= 0.8) sc += k === 2 || k === 5 ? 3 : 1; }); if (sc > bs || (sc === bs && Math.abs(dd) < Math.abs(bd))) { bs = sc; bd = dd; } }
          if (Math.abs(dk[2] + bd) <= 0.8 && Math.abs(dk[5] + bd) <= 0.8) ph = ph0 + bd; else ph = followFace(ph, h.face, part.off, 0.8);
        }
      }
      let P: V3 = [c.x + W.c[0], c.y + W.c[1], c.z + W.c[2]], D = Math.max(W.hh / (0.66 * TAN_V), W.hw / (0.82 * TAN_H)) * (ln.wk ?? 1) * clamp(part.wk ?? 1, 0.7, 1.4), lowY = P[1] * 0.55;
      wel = Math.min(wel, 0.3);      // Dec 11 w19 (redbull w18 shot 4: the load_truck wide at W.el 0.5 x 1.6 = 0.8 put the lens 42 deg above him: back of his head, back_view 60 / 66 deg): a wide never looks down on him more than ~17 degrees, so his face stays on the lens
      if (fitMode) {   // round 8 (payoff_cropped): the camera is fitted to the UNION box of the named thing + the reference object + its label with a 10% margin, by projecting its 8 corners through the real camera (nothing may be cut at any side)
        const bb = new THREE.Box3(); stn.grp.updateMatrixWorld(true); [...stn.piece.main, ...(qq?.ref ? [qq.ref] : []), ...(qq?.lab ? [qq.lab] : [])].forEach((o) => bb.expandByObject(o));
        const sz = bb.getSize(new THREE.Vector3()), ce = bb.getCenter(new THREE.Vector3()), el = Math.atan(wel), dv = sz.x * Math.abs(Math.sin(ph)) + sz.z * Math.abs(Math.cos(ph));
        const hw = 0.5 * (sz.x * Math.abs(Math.cos(ph)) + sz.z * Math.abs(Math.sin(ph))), hh = 0.5 * (sz.y * Math.cos(el) + dv * Math.sin(el));
        P = [ce.x, ce.y, ce.z]; D = Math.max(hh / (0.78 * TAN_V), hw / (0.82 * TAN_H)) * (ln.wk ?? 1) * clamp(part.wk ?? 1, 0.7, 1.4); lowY = P[1];
        const cam = new THREE.PerspectiveCamera(44, 1080 / 1920, 0.1, 1e6), pt = new THREE.Vector3(), cs: THREE.Vector3[] = [];
        for (const X of [bb.min.x, bb.max.x]) for (const Y of [bb.min.y, bb.max.y]) for (const Z of [bb.min.z, bb.max.z]) cs.push(new THREE.Vector3(X, Y, Z));
        const hps: THREE.Vector3[] = [];
        if (!hasRef) { const tw0 = (part.a - ln.a) / 30; for (let k = 0; k <= 6; k++) { const tk = tw0 + (part.n / 30) * k / 6, hh = stn.piece.heroAt(tk + 0.8 + best * 0.3 + (ln.ph ?? 0), tk, ln.phiL ?? 0.8, ln.ho ?? 6, tm); for (const dy of [0, 5.0]) hps.push(new THREE.Vector3(c.x + hh.pos[0], c.y + hh.pos[1] + dy, c.z + hh.pos[2]));
          /* Dec 11 (mms clock wide, switch pile wide: head_edge): the HEAD is 1.2 wide and a bent / reaching hero leans ~3 out of his root: the head's two sides and the lean point are inside the fitted frame too */
          for (const sx of [-1.3, 1.3]) hps.push(new THREE.Vector3(c.x + hh.pos[0] + Math.cos(ph) * sx, c.y + hh.pos[1] + 4.5, c.z + hh.pos[2] - Math.sin(ph) * sx));
          if (hh.pose === "pickup" || hh.pose === "place") { const lf = Math.max(3.0, leanFwd(hh) + 0.4), LX = c.x + hh.pos[0] + Math.sin(hh.face) * lf, LZ = c.z + hh.pos[2] + Math.cos(hh.face) * lf; hps.push(new THREE.Vector3(LX, c.y + hh.pos[1] + 3.2, LZ)); for (const sx of [-1.3, 1.3]) hps.push(new THREE.Vector3(LX + Math.cos(ph) * sx, c.y + hh.pos[1] + 3.4, LZ - Math.sin(ph) * sx)); } } }      // round 11 (hero_off_frame): the hero stands in the wide shot too: his whole path over the shot is inside the fitted frame
        const lim = hasRef ? 0.9 : 0.96, rx = Math.cos(ph), rz = -Math.sin(ph);      // a union with a reference object / label: 10% margin; the rest: only never cropped
        for (let it = 0; it < 8; it++) {
          cam.position.set(P[0] + Math.sin(ph) * D, lowY + D * wel, P[2] + Math.cos(ph) * D); cam.lookAt(P[0] + rx * wsd * D, P[1] + D * 0.03, P[2] + rz * wsd * D); cam.updateMatrixWorld(true); cam.updateProjectionMatrix();
          let m = 0; for (const q of cs) { pt.copy(q).project(cam); m = Math.max(m, Math.abs(pt.x), Math.abs(pt.y)); } for (const q of hps) { pt.copy(q).project(cam); m = Math.max(m, (Math.abs(pt.x) / 0.84) * lim, (Math.abs(pt.y) / 0.9) * lim); }
          const r = m / lim; if (hasRef ? Math.abs(r - 1) < 0.02 : r <= 1) break; D *= clamp(r, 0.7, 2.5);
        }
        wsx = rx * wsd * D; wsz = rz * wsd * D;
      }
      from = [P[0] + Math.sin(ph) * D, lowY + D * wel, P[2] + Math.cos(ph) * D]; look = [P[0] + wsx, P[1] + D * 0.03, P[2] + wsz];
    } else if (part.kind === "insert") {
      const Dt = stn.piece.detail, P: V3 = [c.x + Dt.c[0], c.y + Dt.c[1], c.z + Dt.c[2]];
      const dI = Dt.d * clamp(part.ik ?? 1, 0.7, 1.4); from = [P[0] + Math.sin(ph) * dI, P[1] + dI * clamp(part.ie ?? 0.15, -0.1, 0.5), P[2] + Math.cos(ph) * dI]; look = P;
    } else {
      const p = trackAt(f), H: V3 = [c.x + h.pos[0], c.y + h.pos[1] + 2.45, c.z + h.pos[2]], d = DCAM * (cp ? ck : part.side ? 0.94 : 1), vk = best * 2 + (part.side > 0 ? 0 : 1), bentShot = [0, 1, 2, 3, 4, 5, 6, 7, 8].some((k) => { const tk = (part.a - ln.a) / 30 + (part.n / 30) * k / 8, hq = stn.piece.heroAt(tk + 0.8 + best * 0.3 + (ln.ph ?? 0), tk, ln.phiL ?? 0.8, ln.ho ?? 6, tm); return hq.pose === "pickup" || (hq.pose === "place" && (hq.reach ?? 9) < 1.0); }),
        dy = Math.min(cp ? cdy : moonLn ? -0.085 : ln.tilt ? 0.02 : [clamp((p.from[1] - H[1]) / d, -0.05, 0.26), 0.3, -0.02, 0.16][vk % 4], bentShot ? 0.1 : 9), cs = Math.sqrt(1 - dy * dy);      // Dec 11 w19 (switch w18 sheet: lens 16-21 deg above a bent pickup = the crown, no face): a shot that has him bend keeps the lens at his head height (<= 0.1 of the distance above his chest)
      const sd = cp ? csd * d : moonLn ? 0 : 1.24 * part.side * [1, 0.55, 1.35][best % 3], sx = Math.cos(ph) * sd, sz = -Math.sin(ph) * sd;   // the hero alternates sides of the frame between the act shots of a line
      from = [H[0] + Math.sin(ph) * d * cs, H[1] + dy * d, H[2] + Math.cos(ph) * d * cs]; look = [H[0] + sx, H[1] + (ln.tilt ? 0.2 * d : 0) + clookUp * d, H[2] + sz];
      // Dec 11 w26 (mms w25 shots 8 / 12, switch 0: the head sat at x 0.49 carrying and 0.78-0.87 bending to place / pick up, face_cut + head_edge): the lens trucks sideways with the HEAD's lean (smoothed over +-0.45 s so it glides, never a jump at the pose change), the head stays where it was
      { let lat = 0; for (let k = -3; k <= 3; k++) { const tk = Math.max(0, tl + 0.15 * k), hq = stn.piece.heroAt(tk + 0.8 + best * 0.3 + (ln.ph ?? 0), tk, ln.phiL ?? 0.8, ln.ho ?? 6, tl); lat += (leanFwd(hq) - 0.3) * (Math.sin(hq.face) * Math.cos(ph) - Math.cos(hq.face) * Math.sin(ph)) / 7; }
        const tx = 0.9 * lat * Math.cos(ph), tz = -0.9 * lat * Math.sin(ph); from = [from[0] + tx, from[1], from[2] + tz]; look = [look[0] + tx, look[1], look[2] + tz]; }
      // round 11 (hero_off_frame / face_cut): a bent / reaching hero's head leans ~3 units out of his root and the thing he works on stands beside him: fit the camera to the UNION of the hero's whole path over this act window, his lean and the objects within his reach (10% margin),
      // from the same side and height; the framing is kept as is when it already holds all of that (and then keeps following him)
      let heroPts: THREE.Vector3[] = [], fitted = false, fitWorst: (fr: V3, lk: V3) => number = () => 0;      // Dec 11 (w10): the fit's own margin check, kept for the swing below (a swung / nearer lens must still hold the head inside the frame)
      { const pts: THREE.Vector3[] = [], tl0 = (part.a - ln.a) / 30; stn.grp.updateMatrixWorld(true);
        for (let k = 0; k <= 8; k++) { const tk = tl0 + (part.n / 30) * k / 8, hh = stn.piece.heroAt(tk + 0.8 + best * 0.3 + (ln.ph ?? 0), tk, ln.phiL ?? 0.8, ln.ho ?? 6, tm), X = c.x + hh.pos[0], Y = c.y + hh.pos[1], Z = c.z + hh.pos[2];
          pts.push(new THREE.Vector3(X, Y, Z), new THREE.Vector3(X, Y + 5.5, Z));      // Dec 11 w18 (redbull w17 shot 8 head_edge: head circle edge at 0.94): the head circle is R = 0.42 x 2.9 = 1.22 round a centre ~4.3 up, so the top is at 5.5 and the sides at +-1.5 (lean included), not 5.0 / +-1.1
          for (const sx of [-1.5, 1.5]) pts.push(new THREE.Vector3(X + Math.cos(ph) * sx, Y + 4.6, Z - Math.sin(ph) * sx));      // Dec 11 (w8, switch shot 7 head_edge: the fit kept the head CENTRE inside 0.88, the gate wants the whole head circle + 5%): the head's two sides are inside the fitted frame too
          if (hh.pose === "pickup" || hh.pose === "place") { const lf = Math.max(3.0, leanFwd(hh) + 0.4), LX = X + Math.sin(hh.face) * lf, LZ = Z + Math.cos(hh.face) * lf;      // Dec 11 w26: the bent head is a whole circle (centre, both sides, top), not one point
            pts.push(new THREE.Vector3(LX, Y + 3.2, LZ), new THREE.Vector3(LX, Y + 4.8, LZ)); for (const sx of [-1.5, 1.5]) pts.push(new THREE.Vector3(LX + Math.cos(ph) * sx, Y + 3.4, LZ - Math.sin(ph) * sx)); } }
        const hbb = new THREE.Box3().setFromPoints(pts);
        heroPts = pts;
        // Dec 15 (caption_over_hero, barbie 49201764460 shot 7: the 3-line caption "ABOUT 290,000 KM" fills the frame down to y 0.26 and the head stood at 0.54 at ALL 68 compositions: the pill is a fixed 2D overlay, nothing in the camera knew it): the vertical window the hero (his whole path) must stay in is
        // [-0.92, capTop]: the caption's lower edge less a margin when this line shows a caption (the gate: the hero box must not stand in the caption rect), else the old +-0.92. The fit centres the union in that window (the lens looks above it), so he stands BELOW the pill and not smaller
        const capR = ln.label ? capLayout(ln.label).rect[1] : 9, capTop = capR < 0.9 ? Math.max(0.02, capR - 0.03) : 0.92, capLift = (0.92 - capTop) / 2 * Math.tan(22 * PI / 180);
        const cam = new THREE.PerspectiveCamera(44, 1080 / 1920, 0.1, 1e6), pt = new THREE.Vector3(), worst = (fr: V3, lk: V3) => { cam.position.set(...fr); cam.lookAt(...lk); cam.updateMatrixWorld(true); cam.updateProjectionMatrix(); let mx = 0, my = 0; for (const q of pts) { pt.copy(q).project(cam); mx = Math.max(mx, Math.abs(pt.x)); my = Math.max(my, pt.y > 0 ? pt.y / capTop : -pt.y / 0.92); } return Math.max(mx / 0.88, my); };
        fitWorst = worst;
        if (worst(from, look) > 1) {
          const ub = new THREE.Box3().setFromPoints(pts), uc = ub.getCenter(new THREE.Vector3()), dir = new THREE.Vector3(from[0] - H[0], from[1] - H[1], from[2] - H[2]).normalize(), d0 = d;
          const dCap = Math.max(d0, Math.min(d0 * 1.4, DCAM * 1.4)), capped = dCap < d0 * 1.4 - 1e-6;      // Dec 16 (billy 49930781951 shot 10, hero_small 24%: a far lens (1.25 x) + the +40% of the fit = 1.75 x the base distance, the hero 23-25% at the only distance whose static union holds his whole path; every nearer lens failed head_edge): the static fit may never push the lens past the distance where he is still ~31% of the frame (1.4 x the base distance of a mid shot, ~31%)
          let dd = d0, fr: V3 = from, lk: V3 = look, mm = 9;
          for (let it = 0; it < 10; it++) { lk = [uc.x, uc.y + capLift * dd, uc.z]; fr = [uc.x + dir.x * dd, uc.y + dir.y * dd, uc.z + dir.z * dd]; mm = worst(fr, lk); if (mm <= 1 && it > 0) break; dd = Math.min(dCap, dd * clamp(mm, 0.8, 1.6)); }      // Dec 12 w38 (crayola / heinz / hersheys w37: head_edge + face_cut at ALL 83-112 compositions, the fit stopped at +10% distance with the head still at 1.08): a walk that needs more room takes up to +40% (he stays >= 28% of the frame)
          if (!(capped && mm > 1)) { from = fr; look = lk; fitted = true; }      // the union does not fit inside that distance: he is followed at the base distance (head kept in frame by the lens following him) instead of a static far lens
        } }
      // round 11 (face_covered): nothing may stand between the lens and his head. A rig object (the truck's box, a stack, a wall) on the ray hides the face; the CAMERA swings round the look point (smallest angle first, then a nearer lens) until the five head rays are clear.
      // The occluders are everything on the pad (the truck, the stacks, the walls); the hero himself, the brick in his hands and labels never count.
      // Dec 11 (w10, cloud 48762743109: redbull ringearth shots 13 / 15 face_covered 40-60% behind a CylinderGeometry (the heap's cans) at BOTH gate frames of a shot whose swing had passed at its middle): the rays are judged over the shot, not at one instant. His head at three
      // moments of the shot (the two gate frames sit at ~25% and ~60%), upright AND (picking up / placing) bowed 1.8 toward his facing and lower, each seen from the camera as it follows him: the swing keeps every one of them clear (the worst moment counts)
      { const occ: THREE.Object3D[] = [stn.grp], smp = [0.25, 0.6, 0.8].map((fq) => { const tk = Math.max(0, (part.a + part.n * fq - ln.a) / 30), hk = stn.piece.heroAt(tk + 0.8 + best * 0.3 + (ln.ph ?? 0), tk, ln.phiL ?? 0.8, ln.ho ?? 6, tm), bent = hk.pose === "pickup" || hk.pose === "place";
          return { sh: (fitted ? [0, 0, 0] : [hk.pos[0] - h.pos[0], hk.pos[1] - h.pos[1], hk.pos[2] - h.pos[2]]) as V3, heads: [new THREE.Vector3(c.x + hk.pos[0], c.y + hk.pos[1] + 4.3, c.z + hk.pos[2]), ...(bent ? [new THREE.Vector3(c.x + hk.pos[0] + Math.sin(hk.face) * 1.8, c.y + hk.pos[1] + 3.6, c.z + hk.pos[2] + Math.cos(hk.face) * 1.8)] : [])] }; }),
          rc = new THREE.Raycaster(),
          isIn = (o: THREE.Object3D, r: THREE.Object3D) => { for (let q: THREE.Object3D | null = o; q; q = q.parent) if (q === r) return true; return false; },
          hitsOf = (fr: V3): number => {      // the same swing for every frame of the shot (never a flicker): the worst of the sampled moments
          let worst = 0; const r = new THREE.Vector3(Math.cos(ph), 0, -Math.sin(ph));
          for (const sm0 of smp) for (const hp0 of sm0.heads) { let blocked = 0; const o = new THREE.Vector3(fr[0] + sm0.sh[0], fr[1] + sm0.sh[1], fr[2] + sm0.sh[2]);
            for (const [dx, dy] of [[0, 0], [0.5, 0], [-0.5, 0], [0, 0.5], [0, -0.5]]) { const tgt = hp0.clone().addScaledVector(r, dx).setY(hp0.y + dy), dv = tgt.clone().sub(o), dl = dv.length(); rc.set(o, dv.normalize()); rc.far = dl - 0.3;
              if (rc.intersectObjects(occ, true).some((x) => !x.object.userData.noOcc && !x.object.userData.bill && (x.object as THREE.Mesh).isMesh && !isIn(x.object, stn.hero.root) && !isIn(x.object, stn.carry))) blocked++; }
            worst = Math.max(worst, blocked); }
          return worst; };
        // Dec 15 (occlusion, barbie 49190809011 shot 8 / spam shot 15: a BoxGeometry rig piece 12-17 m from the lens covered 8-11% of the frame over the hero at every swing the head rays accepted: five thin rays pass between boxes the gate's SCREEN rule still counts): the swing is also judged by the
        // probe's own occluder rule (probe.ts: a visible mesh of a rig size, nearer than him and wholly in front of his far side, whose screen box covers > 8% of the frame and overlaps his box). boxOcc = 1 when any such mesh stands in front of the hero's whole path box at this lens
        const heroBox = new THREE.Box3().setFromPoints(heroPts), cands: THREE.Mesh[] = [], bcam = new THREE.PerspectiveCamera(44, 1080 / 1920, 0.1, 1e6), bv = new THREE.Vector3();
        stn.grp.traverse((o) => { const m = o as THREE.Mesh; if (!m.isMesh || isIn(o, stn.hero.root) || isIn(o, stn.carry) || !o.visible || m.userData.noOcc || m.userData.label || m.userData.bill || (m as unknown as { isInstancedMesh?: boolean }).isInstancedMesh) return;
          const mat = m.material as THREE.Material | undefined; if (mat && mat.transparent && mat.opacity < 0.5) return; cands.push(m); });
        const boxes = cands.map((m) => new THREE.Box3().setFromObject(m)).map((bb) => ({ bb, sz: bb.getSize(new THREE.Vector3()), ctr: bb.getCenter(new THREE.Vector3()) })).filter((x) => !x.bb.isEmpty() && Math.max(x.sz.x, x.sz.y, x.sz.z) <= 6.0 && x.bb.max.y >= heroBox.min.y + 0.35);
        const ndc = (bb: THREE.Box3) => { let x0 = 9, x1 = -9, y0 = 9, y1 = -9, front = true; for (const X of [bb.min.x, bb.max.x]) for (const Y of [bb.min.y, bb.max.y]) for (const Z of [bb.min.z, bb.max.z]) { bv.set(X, Y, Z); const cz = bv.clone().applyMatrix4(bcam.matrixWorldInverse).z; if (cz > -0.1) front = false; bv.project(bcam); x0 = Math.min(x0, bv.x); x1 = Math.max(x1, bv.x); y0 = Math.min(y0, bv.y); y1 = Math.max(y1, bv.y); } return { x0, x1, y0, y1, front }; };
        const boxOcc = (fr: V3, lk: V3): number => {
          bcam.position.set(...fr); bcam.lookAt(...lk); bcam.updateMatrixWorld(true); bcam.updateProjectionMatrix();
          const hb = ndc(heroBox), hd = bcam.position.distanceTo(heroBox.getCenter(bv.clone()));
          for (const x of boxes) { if (bcam.position.distanceTo(x.ctr) >= hd - 0.2) continue;
            let far = 0; for (const X of [x.bb.min.x, x.bb.max.x]) for (const Y of [x.bb.min.y, x.bb.max.y]) for (const Z of [x.bb.min.z, x.bb.max.z]) far = Math.max(far, bcam.position.distanceTo(bv.set(X, Y, Z))); if (far > hd + 0.3) continue;
            const n = ndc(x.bb); if (!n.front) continue;
            const w = Math.max(0, Math.min(1, n.x1) - Math.max(-1, n.x0)), hh2 = Math.max(0, Math.min(1, n.y1) - Math.max(-1, n.y0));
            if ((w * hh2) / 4 >= 0.08 && n.x0 < hb.x1 && n.x1 > hb.x0 && n.y0 < hb.y1 && n.y1 > hb.y0) return 1; }
          return 0; };
        const cost = (fr: V3): number => hitsOf(fr) + 3 * boxOcc(fr, look);
        const hit0 = occ.length ? cost(from) : 0;
        if (hit0 >= 2) {
          const px = look[0], pz = look[2]; let best2: V3 | null = null, bestH = hit0;
          swing: for (const sc of [1, 0.75, 0.55]) for (const dl of [0, 0.25, -0.25, 0.5, -0.5, 0.8, -0.8, 1.1, -1.1, 1.5, -1.5, 2.0, -2.0]) {
            const ca = Math.cos(dl), sa = Math.sin(dl), vx = (from[0] - px) * sc, vz = (from[2] - pz) * sc, cand: V3 = [px + vx * ca + vz * sa, from[1], pz - vx * sa + vz * ca];
            if (Math.abs(wrapA(Math.atan2(cand[0] - px, cand[2] - pz) - h.face)) > 0.85) continue;
            if (fitWorst(cand, look) > 1) continue;      // Dec 11 (w10, redbull ringearth shot 2: face_cut + head_edge at all 95 compositions): the swing (and its nearer lens, scale 0.75 / 0.55) is never judged by the fit, so a lens swung round the look point lost the margin the fit had made: a swing must still hold the head, his path and his lean inside the frame      // Dec 11 (w8, redbull ringearth shot 15: the swing round the look point went up to 115 degrees and put the lens BEHIND him, back_view 168 deg): a swing never leaves the front half (within 49 degrees of his facing at THIS frame, the head turns ~10 more)
            const hc = cost(cand); if (hc < bestH) { best2 = cand; bestH = hc; } if (hc === 0) break swing; }      // no swing clears every moment: the one with the fewest blocked rays (never worse than the camera as it was)
          if (best2) from = best2; }
      }
    }
    if (moonLn && part.kind === "act") {      // Dec 12 w38: the Moon act is composed directly (the fit / swing above only protect a camera that follows him): the lens 2.4 m up, 15 degrees up, the Moon heading (+ 3 degrees) so the Moon stands upper right of the centre, he stands left of it (lateral 1.5 m) and the beam he builds climbs from beside him to the Moon
      const hc = ph, bm = hc - 0.05, dm = DCAM * 0.95, sn = Math.sin(hc), cs = Math.cos(hc), Hx = c.x + h.pos[0], Hz = c.z + h.pos[2];      // the lens looks along his front (the follow above); the Moon is turned to stand RIGHT of the centre (- 5 degrees), he stands left of it
      from = [Hx + sn * dm + cs * 1.3, c.y + h.pos[1] + 2.4, Hz + cs * dm - sn * 1.3]; look = [from[0] - sn * dm, from[1] + dm * Math.tan(MOON_ELEV - 0.19), from[2] - cs * dm];
      dome.position.set(from[0], from[1], from[2]); dome.rotation.y = bm - MOON_BEARING; stn.piece.aimTo?.(bm);
    }
    return { from, look, part, ph };
  };
  /** Dec 17: the line's work objects stand where the part holding frame f has them (the occlusion / fit rays of a nested earlier-act shot included); the state of the caller is restored */
  const shotAt = (f: number, best: number, noRef = false): { from: V3; look: V3; part: WPart; ph: number } => { const R = rotAt[best](Math.max(0, (f - L[best].a) / 30)), R0 = rigR[best]; if (R === R0) return shotAt0(f, best, noRef); setRig(best, R); try { return shotAt0(f, best, noRef); } finally { setRig(best, R0); } };
  let tickRef: (f: number, cam: THREE.Vector3) => void = () => {};
  // Dec 15 (practice post 49631596639, billy 281: guard_frames 5 'short shot' of 7-12 frames INSIDE plan cuts): the raw camera is continuous only while the fit / swing / follow clamp stay in one branch; at a few frames of a cut the fit switches on
  // (worst(from) crosses 1: a 3 m jump in ONE frame at 326), the occlusion swing flips with a carton coming into view, and the follow clamp whips the lens 18 m in 6 frames while he stands still (pickup -> carry). Each reads as a hard cut / whip to the guard
  // (frame diff >= 0.12) although the plan has no cut there. camAt is the raw camera averaged over +-SMOOTH_K frames of the SAME cut (never across a cut or the flight to the next pad), so no single frame holds more than 1/5 of a jump.
  const SMOOTH_K = 6, SMOOTH_STEP = 3;
  const camRaw = (f: number): CamOut & { w: number; pa: number; pe: number } => {
    const p0 = camAtRaw(f), L0 = curLine(f);
    let best = 0, bw = -1; L.forEach((ln, i) => { const T0 = Math.min(16, ln.n * 0.3), nx = i + 1 < L.length ? L[i + 1].a : 1e9, wv = sm((f - (ln.a - 30)) / 10) * (1 - sm((f - (nx - T0)) / (T0 * 0.6))); if (wv > bw) { bw = wv; best = i; } });
    const pt = partAt(Math.max(f, L[best].a), best);
    void L0; return { ...p0, w: sm(bw), pa: pt.a, pe: pt.a + pt.n - 1 };
  };
  const camAt = (f: number): CamOut => {
    const r0 = camRaw(f);
    if (r0.w < 0.999 || r0.pe - r0.pa < 2 * SMOOTH_STEP) return { from: r0.from, look: r0.look, blur: r0.blur };      // flights between pads are one continuous blend already; a tiny cut is left alone
    const sum = { f: [0, 0, 0], l: [0, 0, 0] }; let n = 0;
    for (let k = -SMOOTH_K; k <= SMOOTH_K; k += SMOOTH_STEP) {
      const fk = Math.min(r0.pe, Math.max(r0.pa, f + k)), r = fk === f ? r0 : camRaw(fk);
      if (r.w < 0.999 || r.pa !== r0.pa) continue;
      for (let j = 0; j < 3; j++) { sum.f[j] += r.from[j]; sum.l[j] += r.look[j]; } n++;
    }
    tickRef(f, lastCam);      // the world is posed AT f again (the samples posed it at f +- k)
    if (!n) return { from: r0.from, look: r0.look, blur: r0.blur };
    return { from: [sum.f[0] / n, sum.f[1] / n, sum.f[2] / n], look: [sum.l[0] / n, sum.l[1] / n, sum.l[2] / n], blur: r0.blur };
  };
  const camAtRaw = (f: number): CamOut => {
    tickRef(f, lastCam);      // plan-time framing: the camera is a pure function of the frame: the world is posed AT f first (the fits read the pieces' boxes: a growing stack, a lifted brick), never left as the last frame / the build left it
    const p = trackAt(f); let best = 0, bw = -1;
    L.forEach((ln, i) => { const T0 = Math.min(16, ln.n * 0.3), nx = i + 1 < L.length ? L[i + 1].a : 1e9, wv = sm((f - (ln.a - 30)) / 10) * (1 - sm((f - (nx - T0)) / (T0 * 0.6))); if (wv > bw) { bw = wv; best = i; } });
    const w2 = sm(bw); if (w2 < 0.01) return { from: p.from, look: p.look, blur: 1 };
    const s = shotAt(f, best);
    return { from: [lerp(p.from[0], s.from[0], w2), lerp(p.from[1], s.from[1], w2), lerp(p.from[2], s.from[2], w2)], look: [lerp(p.look[0], s.look[0], w2), lerp(p.look[1], s.look[1], w2), lerp(p.look[2], s.look[2], w2)], blur: 1 };
  };
  // round 9 scale_order: the gate measures the on-screen height of the named object's boxes against the reference object's boxes. A wide mountain box has depth (cones behind each other), a thin tower has none, so a perspective
  // bias of ~10% made 8.8 km beside 14.4 km read x0.68 instead of x0.61. Once per line (deterministic, before any frame is drawn) the reference's height is trimmed until the picture shows the real ratio.
  const scrH = (o: THREE.Object3D, cam: THREE.Camera): number => { let y0 = 9, y1 = -9; const V = new THREE.Vector3(); o.traverse((m) => { const me = m as THREE.Mesh; if (!me.isMesh) return; const bb = new THREE.Box3().setFromObject(me); if (bb.isEmpty()) return;
    for (const X of [bb.min.x, bb.max.x]) for (const Y of [bb.min.y, bb.max.y]) for (const Z of [bb.min.z, bb.max.z]) { V.set(X, Y, Z).project(cam); y0 = Math.min(y0, V.y); y1 = Math.max(y1, V.y); } }); return (y1 - y0) / 2; };
  L.forEach((ln, i) => {
    const q = stations[i].piece.q, w = PARTS.find((x) => x.line === i && x.kind === "wide");
    if (!ln.qratio || !q?.ref || !q.obj || (ln as any).orbit || !w) return;
    for (let it = 0; it < 4; it++) {
      const sh = shotAt(w.a + w.n / 2, i, true), cam = new THREE.PerspectiveCamera(44, 1080 / 1920, 0.1, 1e6); cam.position.set(...sh.from); cam.lookAt(...sh.look); cam.updateMatrixWorld(true); cam.updateProjectionMatrix(); stations[i].grp.updateMatrixWorld(true);
      const m = scrH(q.obj, cam), r = scrH(q.ref, cam); if (!m || !r) break;
      const k = clamp(m / Math.max(ln.qratio, 0.5) / r, 0.8, 1.25);      // Dec 11: an earlier number that is more than 2x the bigger one is drawn 2x (a gate direction, not a true ratio: a pole of 23x would leave the frame)
      if (Math.abs(k - 1) < 0.01) break; q.ref.scale.y *= k;
    }
  });
  const pos = new THREE.Vector3(), lastCam = new THREE.Vector3(), tmpA = new THREE.Vector3(), tmpB = new THREE.Vector3();
  let fitF = 0;
  const mirrorCache = new Map<string, boolean>();
  const oneHandMirror = (li: number, part: WPart): boolean => {
    const ln = L[li], key = `${li}|${part.a}|${part.n}|${part.off}|${JSON.stringify(part.comp ?? null)}|${ln.ph ?? 0}|${(ln as any).wk ?? 0}`;      // the planner's setters change off / comp / ph / wk: the key follows them
    let m = mirrorCache.get(key); if (m !== undefined) return m;
    const fm = part.a + Math.floor(part.n / 2), tm = Math.max(0, (fm - ln.a) / 30), keep = rigR[li];
    setRig(li, rotAt[li](tm)); const hm = stations[li].piece.heroAt(tm + 0.8 + li * 0.3 + (ln.ph ?? 0), tm, ln.phiL ?? 0.8, ln.ho ?? 6), c = stations[li].grp.position;
    setRig(li, keep);
    const sh = shotAt(fm, li), dx = sh.from[0] - (c.x + hm.pos[0]), dz = sh.from[2] - (c.z + hm.pos[2]);
    m = dx * Math.cos(hm.face) - dz * Math.sin(hm.face) < 0;      // his local +x (the right arm) in the world is (cos face, -sin face): the lens on the other side = mirror
    mirrorCache.set(key, m); return m;
  };
  const tickAt = (f: number, cam: THREE.Vector3) => {
    fitF = f;
    const t = f / 30; dome.position.copy(cam); { const cl = L[curLine(f)]; if (!(cl && cl.tilt && cl.pic === "thing:moon")) dome.rotation.y = 0; }      // Dec 12 w38: only a Moon shot turns the sky (shotAt sets it for the frame)
    { let bl = curLine(f), bw = 0.5; L.forEach((ln, i) => { const T0 = Math.min(16, ln.n * 0.3), nx = i + 1 < L.length ? L[i + 1].a : 1e9, wv = sm((f - (ln.a - 30)) / 10) * (1 - sm((f - (nx - T0)) / (T0 * 0.6))); if (wv > bw) { bw = wv; bl = i; } });   // the line the camera is on (camAt's own weights)
      bds.forEach((b, i) => { if (b) b.visible = i === bl; }); const on = !!bds[bl]; gsky.forEach((o) => { o.visible = !on; }); }
    const cur = curLine(f), insPart = partAt(f, cur), isIns = insPart.kind === "insert" && f >= L[cur].a;
    FA.visible = isIns;
    for (const b of bills) b.lookAt(cam);      // text labels face the camera
    stations.forEach((s, i) => { const gr = s.piece.grip; if (gr) { gr.visible = isIns && i === cur; const gp = gr.getWorldPosition(tmpA); gr.rotation.set(0.35 + 0.12 * Math.sin(t * 2.2), Math.atan2(cam.x - gp.x, cam.z - gp.z) - s.grp.rotation.y, 0); } });
    if (isIns) { const Dt = stations[cur].piece.detail, c0 = stations[cur].grp.position, Pi = new THREE.Vector3(c0.x + Dt.c[0], c0.y + Dt.c[1], c0.z + Dt.c[2]), dm = stations[cur].piece.dmain ?? stations[cur].piece.main;
      placeForearms(cam, Pi, Dt.d * clamp(insPart.ik ?? 1, 0.7, 1.4), (f - L[cur].a) / 30, dm);
      const gr0 = stations[cur].piece.grip; if (gr0) { holdGrip(gr0); placeForearms(cam, Pi, Dt.d * clamp(insPart.ik ?? 1, 0.7, 1.4), (f - L[cur].a) / 30, dm); } }
    { const hp = stations[cur].hero.root.getWorldPosition(new THREE.Vector3()); key.target.position.set(hp.x, hp.y + 2.5, hp.z); key.position.set(cam.x + 5, cam.y + 7, cam.z + 3); }
    stations.forEach((s, i) => {
      s.grp.scale.setScalar(Math.max(0.001, pop((f - s.t0) / 14))); s.grp.visible = f >= s.t0 - 1 && i >= cur;       // a pad we have left is gone: the wide shots never fly through it
      const tl = Math.max(0, (f - L[i].a) / 30), pl = L[i].phiL ?? 0.8, h = (setRig(i, rotAt[i](tl)), s.piece.heroAt)(tl + 0.8 + i * 0.3 + (L[i].ph ?? 0), tl, pl, L[i].ho ?? 6); s.hero.root.position.set(...h.pos); s.hero.root.rotation.y = h.face;
      s.piece.tick?.(t + i * 1.7, tl, h.pos, pl);
      { const T0 = Math.min(16, L[i].n * 0.3), nx = i + 1 < L.length ? L[i + 1].a : 1e9, vin = sm((f - (L[i].a - 30)) / 10), vout = 1 - sm((f - (nx - T0)) / (T0 * 0.6)); s.hero.root.scale.setScalar(Math.max(0.001, HERO_K * vin * vout)); }
      // Dec 17 (pf10): a one-handed act (eat) works with the hand on the CAMERA side of the shot: decided once per part from the planned camera at its middle, so it never swaps mid-shot (bigmac shot 2: the lens on his side away from the burger hand = no action seen)
      s.hero.root.userData.mirrorArms = h.pose === "eat" ? oneHandMirror(i, partAt(f, i)) : false;
      s.hero.root.userData.reachY = h.reach; s.hero.set(t, h.pose as never, ((t * 0.7) | 0) % 2 ? "grin" : "smile");
      s.pose = h.pose;
      if (s.piece.post) { s.grp.updateMatrixWorld(true); s.piece.post(s.hero, s.grp); }
      s.hero.root.visible = !(isIns && i === cur);      // an insert shows two forearms, never his body
      if (h.held && h.held > 0.01 && !(isIns && i === cur)) {   // the story's prop in both hands: it follows them
        s.hero.root.updateMatrixWorld(true); s.hero.hand("l").getWorldPosition(tmpA); s.hero.hand("r").getWorldPosition(tmpB); tmpA.add(tmpB).multiplyScalar(0.5); s.grp.worldToLocal(tmpA);
        s.carry.position.set(tmpA.x, tmpA.y + 0.1, tmpA.z); s.carry.rotation.y = h.face; s.carry.scale.setScalar(HELD_K * h.held); s.carry.visible = true;
        // Dec 11 (w14, owner: a held console covers his face): a held item sits at chest height, its TOP below his chin (the real head frame), whatever the item's size
        { s.grp.updateMatrixWorld(true); const hf = s.hero.headFrame(), rs = s.hero.root.getWorldScale(tmpB).y, chin = hf.c.y - 0.5 * rs; s.carry.updateMatrixWorld(true); const top = new THREE.Box3().setFromObject(s.carry).max.y;
          if (top > chin) s.carry.position.y -= (top - chin) / Math.max(0.2, s.grp.scale.y); }
      } else s.carry.visible = false;
    });
  };
  // ---- Dec 7 round 5: BUILD's INSERT RIG (insertrig.ts), world flavour: in an insert (detail) shot the hero's BODY is hidden and two sleeved forearms (his outfit colour + skin tone) come up from the bottom edge
  //      to the detail point, so the hero is never between the camera and the named object. The arms live in camera space at the detail point (a fixed length, a hand can only reach as high as its forearm).
  const FA = new THREE.Group(); FA.visible = false; FA.userData.insertRig = true; root.add(FA);
  // round 6: BUILD's insertrig.ts, exactly: two MIRRORED forearms of a FIXED length (LF = 0.7 of the half frame height = 35% of the frame height) come up from the BOTTOM edge, the hands grip the object's LEFT and RIGHT sides as the camera sees it.
  // They are drawn on top of the world (depthTest off): the ground / pad used to swallow the lower half of the sleeve and left two detached stubs.
  const faParts = [0, 1].map((_, fi) => {
    const g = new THREE.Group(), flat = (c: string) => new THREE.MeshBasicMaterial({ color: c, toneMapped: false, depthTest: true, depthFunc: THREE.AlwaysDepth, transparent: true })   /* Dec 11 w9: depthTest ON with AlwaysDepth (never depthTest false): the ink + lens-blur post passes read the DEPTH buffer, and a draw with the depth test off writes no depth, so the world's edge lines (belt rings, pad rims) and its blur showed THROUGH the sleeves and fists as translucent ghosts */;
    // Dec 11 (w7, the LIVE IT look: insertrig.ts / the Taylor cash insert): a THICK sleeve in his outfit colour, toon-shaded in three bands (lit / mid / shade, so it never reads as a flat light beam), a wide white cuff with a dark band of the outfit colour, a big skin-tone fist
    // Dec 11 w9: the cylinder's +y end is the FAR (bottom-of-frame) end: radiusTop 0.19 / radiusBottom 0.15 = a sleeve of near-constant width, 1.27x wider away from the wrist (the w7 0.2 / 0.135 read as a funnel widening toward the bottom edge)
    const base = new THREE.Color(w.look.body ?? "#2f6fdd"); { const lu = 0.2126 * base.r + 0.7152 * base.g + 0.0722 * base.b; if (lu < 0.2) base.lerp(new THREE.Color("#ffffff"), (0.2 - lu) / (1 - lu)); }   // Dec 11 w9: a dark outfit (navy) gets a LIT sleeve (never a black column in the bottom corners: the world-lit / vignette gate reads the corners)
    const sg0 = new THREE.CylinderGeometry(0.19, 0.15, 1, 24), nm = sg0.attributes.normal, cl: number[] = [];
    for (let k = 0; k < nm.count; k++) { const nx = nm.getX(k), m = nx < -0.2 ? 1.0 : nx < 0.35 ? 0.82 : 0.62; cl.push(base.r * m, base.g * m, base.b * m); }
    sg0.setAttribute("color", new THREE.Float32BufferAttribute(cl, 3));
    const sl = new THREE.Mesh(sg0, new THREE.MeshBasicMaterial({ vertexColors: true, toneMapped: false, depthTest: true, depthFunc: THREE.AlwaysDepth, transparent: true })), cuff = new THREE.Mesh(new THREE.CylinderGeometry(0.165, 0.165, 0.12, 24), flat("#f4f1ea"));
    const band = new THREE.Mesh(new THREE.CylinderGeometry(0.172, 0.172, 0.035, 24), flat("#" + base.clone().multiplyScalar(0.55).getHexString()));
    const skin = new THREE.Color(w.look.skin ?? "#c68642"), skinDk = "#" + skin.clone().multiplyScalar(0.72).getHexString(), skinLt = "#" + skin.clone().lerp(new THREE.Color("#ffffff"), 0.12).getHexString();
    const hand = new THREE.Mesh(new THREE.SphereGeometry(0.14, 16, 12), flat("#" + skin.getHexString())), thumb = new THREE.Mesh(new THREE.CapsuleGeometry(0.045, 0.1, 4, 10), flat(skinLt));
    sl.name = "forearm_sleeve"; cuff.name = "forearm_cuff"; band.name = "forearm_band"; hand.name = "forearm_hand"; thumb.name = "forearm_thumb"; [sl, cuff, band, hand, thumb].forEach((m) => { m.renderOrder = 980; m.userData.noOcc = true; });      /* Dec 11 w11: the sleeve, cuff and fist are drawn BEHIND the held item (renderOrder 990) so the item overlaps the fist's inner half; only the fingers (6000) curl over its face */
    // Dec 11 w9: the ink outline is a DARKER SHADE OF THE PART'S OWN COLOUR and thin (the w7 near-black shells round a sphere + thumb read as a little face: two dark eyes and a mouth on every fist); the fingers are four rounded knuckles in a row across the front of the fist, split by skin-dark gaps, never dots
    [[sl, 0.035, sl.material], [cuff, 0.03, null], [band, 0.015, null], [hand, 0.02, null], [thumb, 0.015, null]].forEach(([m, w_]) => { const mm = m as THREE.Mesh; mm.geometry.computeBoundingSphere(); const r = mm.geometry.boundingSphere?.radius || 1, col = m === cuff ? "#b9b2a4" : m === band ? "#" + base.clone().multiplyScalar(0.35).getHexString() : m === sl ? "#" + base.clone().multiplyScalar(0.4).getHexString() : skinDk, o = new THREE.Mesh(mm.geometry, new THREE.MeshBasicMaterial({ color: col, side: THREE.BackSide, toneMapped: false, depthTest: true, depthFunc: THREE.AlwaysDepth, transparent: true })); o.scale.setScalar(1 + (w_ as number) / r); o.renderOrder = 979; o.userData.noOcc = true; o.name = "forearm_ink"; mm.add(o); });
    // Dec 11 w11 (w9 still C:/tt25/w9_mms_insert.jpg: the fists sat in FRONT of / below the item with four knuckles pointing UP, palms to camera, holding nothing): a real hold. The fist sits on the item's SIDE (its inner half is hidden behind the item), the four fingers lie HORIZONTALLY across the item's front face
    // curling inward from the fist (stacked top to bottom, the lowest a little shorter), the thumb stays behind the item. fi 0 = left hand (inward = +x), 1 = right hand (inward = -x)
    const inw = fi ? -1 : 1, fing = [0, 1, 2, 3].map((k) => { const f = new THREE.Mesh(new THREE.CapsuleGeometry(0.03, 0.07 - 0.012 * (k === 3 ? 1 : 0), 4, 8), flat(k % 2 ? skinLt : "#" + skin.getHexString())); f.name = "forearm_finger"; f.renderOrder = 6000; f.userData.noOcc = true; f.rotation.z = PI / 2; f.position.set(inw * 0.11, (1.5 - k) * 0.058 + 0.01, 0.12); hand.add(f); return f; });
    void fing; void skinDk;
    g.renderOrder = 5999; FA.renderOrder = 5999; /* three sorts by the innermost GROUP's renderOrder first: a set / card group with order 18 drew its lines over the arms whatever the meshes' own order */ g.add(sl, cuff, band, hand, thumb); FA.add(g); return { sl, cuff, band, hand, thumb };
  });
  const HOLD_Y = -0.3, faUp = new THREE.Vector3(0, 1, 0), faM = new THREE.Matrix4(), faB = new THREE.Box3(), faC = new THREE.Vector3(), faR = new THREE.Vector3();
  /** half width (in half-frame-height units at the detail point) of the object the hands grip: the named detail objects that lie inside the middle of the frame, projected on the camera's right axis */
  const gripHalf = (cam: THREE.Vector3, P: THREE.Vector3, d: number, objs: THREE.Object3D[]): number => {
    const k = Math.tan(22 * PI / 180) * d; faR.set(1, 0, 0).applyQuaternion(FA.quaternion); let hw = 0;
    for (const o of objs) { faB.setFromObject(o); if (faB.isEmpty()) continue; faB.getCenter(faC); faC.sub(P); const x = faC.dot(faR) / k, y = faC.y / k; if (Math.abs(x) > 0.95 || Math.abs(y) > 0.95) continue;
      const sz = faB.getSize(new THREE.Vector3()); hw = Math.max(hw, Math.abs(x) + 0.5 * (Math.abs(faR.x) * sz.x + Math.abs(faR.z) * sz.z) / k); }
    return hw;
  };
  const placeForearms = (cam: THREE.Vector3, P: THREE.Vector3, d: number, t: number, objs: THREE.Object3D[]) => {
    FA.position.copy(P); faM.lookAt(cam, P, faUp); FA.quaternion.setFromRotationMatrix(faM); FA.scale.setScalar(Math.tan(22 * PI / 180) * d);   // unit frame height 2 -> the real frame height 2 d tan(fov/2)
    const lift = 0.5 - 0.5 * Math.cos(PI * 2 * t / 1.4), LF = 0.8, gh = gripHalf(cam, P, d, objs), gx = clamp(gh > 0 ? gh + 0.02 : 0.3, 0.2, 0.44);   // Dec 11 w11: the fists sit ON the item's sides (centre 0.02 outside its edge: the item overlaps their inner half, the fingers curl over its face); the forearms enter from the bottom corners, slanted in toward the object
    faParts.forEach((A, i) => {
      const sg = i ? 1 : -1, n = new THREE.Vector3(sg * 0.15, -1, 0.1).normalize(), h = new THREE.Vector3(sg * (gx - 0.03 * lift), HOLD_Y + 0.05 * lift, 0.1);   // the hand is as high as the (long enough to leave the frame) forearm needs
      A.hand.position.copy(h); A.thumb.position.copy(h).add(new THREE.Vector3(-sg * 0.1, 0.05, 0.06));
      A.sl.position.copy(h).addScaledVector(n, LF * 0.5 + 0.08); A.sl.scale.y = LF; A.sl.quaternion.setFromUnitVectors(faUp, n);
      A.cuff.position.copy(h).addScaledVector(n, 0.12); A.cuff.quaternion.copy(A.sl.quaternion);
      A.band.position.copy(h).addScaledVector(n, 0.2); A.band.quaternion.copy(A.sl.quaternion);
    });
  };
  /** Dec 11 insert_arms (mms conveyor insert: the item hung 0.3 frame heights ABOVE the hands, they held nothing): the held item is moved (in the camera's plane, so the picture only changes where it should) until it is centred between the two hands
   *  and its lower half sits on the hand line; the hands then touch its lower sides. Runs on the item itself, never on the arms (they keep their fixed length). */
  const holdGrip = (gr: THREE.Object3D) => {
    if (!gr.userData.onTop) { gr.userData.onTop = true;      // the held item is drawn OVER the belt / pad like the arms (mms: the belt hid its lower half, so the hands seemed to hold nothing): its own copies of the materials, depth test off
      gr.traverse((o) => { const m = o as THREE.Mesh; if (!m.isMesh) return; const mt = m.material as THREE.Material | THREE.Material[]; m.material = Array.isArray(mt) ? mt.map((x) => { const c = x.clone(); c.depthTest = true; c.depthFunc = THREE.AlwaysDepth; c.transparent = true; return c; }) : (() => { const c = mt.clone(); c.depthTest = true; c.depthFunc = THREE.AlwaysDepth; c.transparent = true; return c; })(); m.renderOrder = 990 + (m.material && (m.material as THREE.Material).side === THREE.BackSide ? -1 : 0); }); }
    if (gr.userData.s0 === undefined) gr.userData.s0 = gr.scale.x; gr.scale.setScalar(gr.userData.s0);      // Dec 11 (w7): the held item is fitted ABSOLUTELY every frame (reset, measure, scale, measure): a pure function of the frame
    FA.updateMatrixWorld(true); let x0 = 9, x1 = -9, y0 = 9, y1 = -9; const v = new THREE.Vector3();
    const meas = () => { x0 = 9; x1 = -9; y0 = 9; y1 = -9; gr.updateWorldMatrix(true, true); gr.traverse((o) => { const m = o as THREE.Mesh; if (!m.isMesh || m.userData.noOcc) return; for (let q: THREE.Object3D | null = o; q && q !== gr.parent; q = q.parent) if (!q.visible) return; const ps = m.geometry.attributes.position; if (!ps) return; m.updateWorldMatrix(true, false);
      for (let k = 0; k < ps.count; k++) { FA.worldToLocal(v.fromBufferAttribute(ps, k).applyMatrix4(m.matrixWorld)); x0 = Math.min(x0, v.x); x1 = Math.max(x1, v.x); y0 = Math.min(y0, v.y); y1 = Math.max(y1, v.y); } }); };
    meas(); if (x0 <= x1) { gr.scale.multiplyScalar(clamp(0.76 / Math.max(0.05, x1 - x0), 0.3, 4)); meas(); }      // Dec 11 (w7): the item the hands hold is as wide as the gap between them (LIVE IT: the object fills the frame, the fists wrap its lower corners)
    if (x0 > x1 || !gr.parent) return;      // the drawn vertices in the rig's frame (an axis-aligned world box of a turned ball is ~1.4x too big)      // the drawn meshes only (a hidden helper must not stretch the box)
    const yh = (y1 - y0) / 2, wantY = Math.max(HOLD_Y + 0.02, -0.93 + yh), dx = -(x0 + x1) / 2, dy = wantY - (y0 + y1) / 2, sc = FA.scale.x;
    const rt = new THREE.Vector3(1, 0, 0).applyQuaternion(FA.quaternion), up = new THREE.Vector3(0, 1, 0).applyQuaternion(FA.quaternion), wp = gr.getWorldPosition(new THREE.Vector3());
    wp.addScaledVector(rt, dx * sc).addScaledVector(up, dy * sc); gr.position.copy(gr.parent.worldToLocal(wp));
  };
  const signList: THREE.Object3D[] = []; root.traverse((o) => { if (o.userData.sign) signList.push(o); });
  const refLabs: THREE.Object3D[] = []; root.traverse((o) => { if (o.name === "reflabel") refLabs.push(o); });
  const fitBox = new THREE.Box3(), fitV = new THREE.Vector3();
  /** a sign / badge only PARTLY inside the frame would show a clipped word (COC, OCA-COLA): hide it at draw time; fully in or fully out stays */
  const fitSigns = (cam: THREE.Camera) => {
    cam.updateMatrixWorld(true); (cam as THREE.PerspectiveCamera).updateProjectionMatrix(); root.updateMatrixWorld(true);
    // the active hero's head rectangle (top 38% of his screen box): a sign behind it is hidden (never a sign over the head)
    let hd: number[] | null = null; { let cur = 0; while (cur + 1 < L.length && fitF >= L[cur + 1].a) cur++; const hs = (stations[cur + 1] && stations[cur + 1].hero.root.scale.x > stations[cur].hero.root.scale.x) ? stations[cur + 1] : stations[cur];
      if (hs.hero.root.scale.x > HERO_K * 0.3) { const hb = new THREE.Box3().setFromObject(hs.hero.root); let x0 = 9, x1 = -9, y0 = 9, y1 = -9; for (const x of [hb.min.x, hb.max.x]) for (const y of [hb.min.y, hb.max.y]) for (const z of [hb.min.z, hb.max.z]) { fitV.set(x, y, z).project(cam); x0 = Math.min(x0, fitV.x); x1 = Math.max(x1, fitV.x); y0 = Math.min(y0, fitV.y); y1 = Math.max(y1, fitV.y); } const w_ = x1 - x0, h_ = y1 - y0; hd = [x0 + 0.2 * w_, y1 - 0.38 * h_, x1 - 0.2 * w_, y1]; } }
    let lr: number[] | null = null; { const cur = curLine(fitF); if (L[cur].label && fitF >= L[cur].a - 2) lr = [...capLayout(L[cur].label).rect]; }
    // round 10 label_overlap / label_cropped: ONE size label per shot. The caption (2D overlay) is the size label; an in-world "reflabel" board is shown only in a WIDE shot (the earlier quantity's name tag), one at a time (the line's own first),
    // fully inside the frame and never behind the caption band; in an act / insert shot none (a second size label beside the caption, cut by the frame, is a glitch)
    { const cur = curLine(fitF), kind = partAt(fitF, cur).kind, keep = stations[cur].piece.q?.lab ?? null; let shown = 0;
      for (const m of refLabs.slice().sort((a, b) => (b === keep ? 1 : 0) - (a === keep ? 1 : 0))) {
        m.visible = true; let up = true; for (let q: THREE.Object3D | null = m.parent; q; q = q.parent) if (!q.visible) up = false; if (!up) continue;
        fitBox.setFromObject(m); if (fitBox.isEmpty()) continue;
        let x0 = 9, x1 = -9, y0 = 9, y1 = -9, front = true;
        for (const x of [fitBox.min.x, fitBox.max.x]) for (const y of [fitBox.min.y, fitBox.max.y]) for (const z of [fitBox.min.z, fitBox.max.z]) { fitV.set(x, y, z).project(cam); if (fitV.z > 1) front = false; x0 = Math.min(x0, fitV.x); x1 = Math.max(x1, fitV.x); y0 = Math.min(y0, fitV.y); y1 = Math.max(y1, fitV.y); }
        const hit = front && x1 > -1 && x0 < 1 && y1 > -1 && y0 < 1, ins = x0 >= -1 && x1 <= 1 && y0 >= -1 && y1 <= 1;
        if (!hit) continue;
        if (kind !== "wide" || !ins || shown >= 1 || (lr && Math.min(x1, lr[2]) - Math.max(x0, lr[0]) > 0 && Math.min(y1, lr[3]) - Math.max(y0, lr[1]) > 0)) m.visible = false; else shown++;
      } }
    for (const s of signList) {
      s.visible = true; fitBox.setFromObject(s); if (fitBox.isEmpty()) continue;
      let x0 = 9, x1 = -9, y0 = 9, y1 = -9, front = true;
      for (const x of [fitBox.min.x, fitBox.max.x]) for (const y of [fitBox.min.y, fitBox.max.y]) for (const z of [fitBox.min.z, fitBox.max.z]) { fitV.set(x, y, z).project(cam); if (fitV.z > 1) front = false; x0 = Math.min(x0, fitV.x); x1 = Math.max(x1, fitV.x); y0 = Math.min(y0, fitV.y); y1 = Math.max(y1, fitV.y); }
      const hit = front && x1 > -1 && x0 < 1 && y1 > -1 && y0 < 1, ins = x0 >= -1 && x1 <= 1 && y0 >= -1 && y1 <= 1;
      if (hit && !ins) s.visible = false;
      else if (hit && lr && Math.min(x1, lr[2]) - Math.max(x0, lr[0]) > 0 && Math.min(y1, lr[3]) - Math.max(y0, lr[1]) > 0) s.visible = false;   // a sign behind the caption band is hidden
      else if (hit && hd) { const ox = Math.min(x1, hd[2]) - Math.max(x0, hd[0]), oy = Math.min(y1, hd[3]) - Math.max(y0, hd[1]); if (ox > 0 && oy > 0 && ox * oy > 0.08 * (x1 - x0) * (y1 - y0)) s.visible = false; }
    }
  };
  const probeAt = (f: number): WProbe => {   // the render probe (probe.ts) measures the REAL active hero, the caption rectangle, the payoff object and every sign / badge of the world
    const cur = curLine(f), s = (stations[cur + 1] && stations[cur + 1].hero.root.scale.x > stations[cur].hero.root.scale.x) ? stations[cur + 1] : stations[cur], signs: THREE.Object3D[] = []; root.traverse((o) => { if (o.userData.sign) signs.push(o); });
    const part = partAt(f, cur), c = stations[cur].grp.position, cam = lastCam;
    return { line: cur, hero: s.hero.root.scale.x > HERO_K * 0.3 ? s.hero : undefined, pose: s.pose ?? "stand", kind: part.kind, act: stations[cur].piece.act, yaw: Math.atan2(cam.x - c.x, cam.z - c.z), label: L[cur].label, held: stations[cur].carry.visible, tools: [s.carry, ...(s.piece.tools ?? []), ...s.piece.main, ...(s.piece.dmain ?? [])], ground: s.grp.position.y, q: stations[cur].piece.q ? { obj: stations[cur].piece.q!.obj, ref: stations[cur].piece.q!.ref, ratio: L[cur].qratio, label: stations[cur].piece.q!.lab } : undefined, payoff: part.kind === "insert" ? (stations[cur].piece.dmain ?? stations[cur].piece.main) : stations[cur].piece.main, signs,
      poseAt: (fr2) => tickAt(fr2, lastCam) };   // takes an ABSOLUTE frame (Ah.tsx maps the probe's shot-time to it)
  };
  tickRef = tickAt;
  return { root, lights, bg: hor, fog: new THREE.Fog(hor, 300, 900), camAt, setComp: (i, comp) => { if (PARTS[i]) PARTS[i].comp = comp; }, setPhase: (line, ph) => { if (L[line]) L[line].ph = ph; }, setWk: (line, wk) => { if (L[line]) L[line].wk = wk; }, setOff: (i, off) => { if (PARTS[i]) PARTS[i].off = off; }, tickAt: (f, c) => { lastCam.copy(c); tickAt(f, c); }, probeAt, fitSigns };
};

export const buildWorld = (w: WorldFull, a: number, n: number): Pov3 => {
  let core = CORES.get(w.theme.seed); if (!core) { core = makeCore(w); CORES.set(w.theme.seed, core); }
  const c = core, fr = (u: number) => a + u * Math.max(1, n - 1);
  return { root: c.root, lights: c.lights, bg: c.bg, fog: c.fog, cam: (u) => c.camAt(fr(u)), setComp: (i, comp) => c.setComp(i, comp), setPhase: (line, ph) => c.setPhase(line, ph), setWk: (line, wk) => c.setWk(line, wk), setOff: (i, off) => c.setOff(i, off), tick: (u, cam) => c.tickAt(fr(u), cam), probe: (u) => c.probeAt(fr(u)), fit: (cam) => c.fitSigns(cam) };
};
