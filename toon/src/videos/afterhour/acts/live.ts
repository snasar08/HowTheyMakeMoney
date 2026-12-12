// Afterhour acts, LIVE format (Dec 3): the hero MOVES with the piece of his room the line is about.
// sign_at_desk (walks to the desk, sits, pen moves, the signed paper flies up onto the wall), slap_card (walks to the board, slaps his own name card on slot 33).
// type_code (desk + screen, hands typing), point_map (marker on a map board), mocap_suit (dotted suit, a move),
// watch_counter (a big number counter ticking up, cheer), carry_box (a box carried in), hand_disc (game box handed over a counter).
// Every act is a pure function of t (seconds into the shot) and ctx.seed. Generic shapes only: no logos, no brand text.
import * as THREE from "three";
import { toonMat, outline, canvasTex, seeded } from "../common";
import { makeExtra } from "../char";
import type { Char, Look, Expr } from "../char";
import type { ActCtx, ActDef, ActRun } from "./types";
import { makeThing } from "../things3d";

type V3 = [number, number, number];
const Vec = THREE.Vector3;
const PI = Math.PI;
export const cl = (x: number, a = 0, b = 1) => Math.min(b, Math.max(a, x));
export const sm = (x: number) => { x = cl(x); return x * x * (3 - 2 * x); };
export const seg = (t: number, a: number, b: number) => sm((t - a) / (b - a));
export const mix = (a: number, b: number, k: number) => a + (b - a) * k;
const back = (u: number) => { u = cl(u); return u <= 0 ? 0.001 : 1 + 2.2 * (u - 1) ** 3 + 1.2 * (u - 1) ** 2; };
export const lerpV = (a: THREE.Vector3, b: THREE.Vector3, k: number) => a.clone().lerp(b, k);
const rigOf = (c: Char) => c.root.children[0] as THREE.Group;

// ---------------------------------------------------------------- arm IK (same as everyday.ts)
const DOWN = new Vec(0, -1, 0), _q = new THREE.Quaternion(), _q2 = new THREE.Quaternion();
function ik(c: Char, side: "l" | "r", tgt: THREE.Vector3, pole: V3) {
  const hand = c.hand(side), el = hand.parent!, sh = el.parent!;
  const L1 = el.position.length(), L2 = hand.position.length(), P0 = sh.position;
  const v = tgt.clone().sub(P0); let D = v.length(); D = Math.min(Math.max(D, 0.12), L1 + L2 - 0.004);
  const dir = v.normalize(), pl = new Vec(...pole);
  const aa = (L1 * L1 - L2 * L2 + D * D) / (2 * D), h = Math.sqrt(Math.max(0, L1 * L1 - aa * aa));
  const perp = pl.clone().addScaledVector(dir, -pl.dot(dir)).normalize();
  const E = P0.clone().addScaledVector(dir, aa).addScaledVector(perp, h);
  sh.quaternion.setFromUnitVectors(DOWN, E.clone().sub(P0).normalize());
  const hp = P0.clone().addScaledVector(dir, D);
  _q.copy(sh.quaternion).invert(); _q2.setFromUnitVectors(DOWN, hp.sub(E).normalize());
  el.quaternion.copy(_q.multiply(_q2));
}
const shY = (c: Char) => c.hand("r").parent!.parent!.position.y;
export const armW = (c: Char, side: "l" | "r", p: THREE.Vector3, pole?: V3) => {
  const rig = rigOf(c); c.root.updateMatrixWorld(true);
  const s = side === "r" ? 1 : -1;
  ik(c, side, rig.worldToLocal(p.clone()), pole ?? [s * 1.2, -0.8, -0.3]);
};
export const rest = (c: Char, side: "l" | "r", dy = -0.55, z = 0.1) => rigOf(c).localToWorld(new Vec(side === "r" ? 0.22 : -0.22, shY(c) + dy, z));

// ---------------------------------------------------------------- building blocks
export const mesh = (g: THREE.BufferGeometry, m: THREE.Material, x = 0, y = 0, z = 0) => {
  const o = new THREE.Mesh(g, m); o.position.set(x, y, z); o.castShadow = true; o.receiveShadow = true; return o;
};
export const bx = (parent: THREE.Object3D, w: number, h: number, d: number, col: string | THREE.Material, x: number, y: number, z: number, ink = 0.02) => {
  const m = mesh(new THREE.BoxGeometry(w, h, d), typeof col === "string" ? toonMat(col) : col, x, y, z);
  if (ink) outline(m, ink);
  parent.add(m); return m;
};
export const grp = (c: ActCtx) => { const g = new THREE.Group(); g.name = "live_act"; g.position.set(c.heroAt[0], c.heroAt[1], c.heroAt[2]); c.root.add(g); return g; };
type EL = [number, Expr][];
const ex = (t: number, l: EL): Expr => { let e = l[0][1]; for (const [a, x] of l) if (t >= a) e = x; return e; };
export const world = (c: ActCtx, v: THREE.Vector3) => v.clone().add(new Vec(c.heroAt[0], c.heroAt[1], c.heroAt[2]));
export const sparks = (parent: THREE.Object3D, o: THREE.Vector3, n: number, seed: number, kind: "star" | "coin" = "star") => {
  const rnd = seeded(seed * 53 + 5), sp = 1.5, up = 1.9, gr = 6, life = 0.85;
  const geo = kind === "star" ? new THREE.OctahedronGeometry(0.07) : new THREE.CylinderGeometry(0.07, 0.07, 0.016, 12);
  const mat = new THREE.MeshBasicMaterial({ color: kind === "star" ? "#fff3a6" : "#f6c21f", toneMapped: false });
  const items = Array.from({ length: n }, () => {
    const m = new THREE.Mesh(geo, mat); m.visible = false; m.renderOrder = 4; parent.add(m);
    const a = rnd() * PI * 2, e = 0.3 + rnd() * 0.9;
    return { m, v: new Vec(Math.cos(a) * sp * e, up * (0.45 + rnd() * 0.8), Math.sin(a) * sp * e * 0.5), w: new Vec(rnd() * 12, rnd() * 12, rnd() * 12), d: rnd() * 0.1 };
  });
  return (a: number) => { for (const it of items) { const q = a - it.d;
    if (q < 0 || q > life) { it.m.visible = false; continue; }
    it.m.visible = true; it.m.position.set(o.x + it.v.x * q, o.y + it.v.y * q - 0.5 * gr * q * q, o.z + it.v.z * q);
    it.m.rotation.set(it.w.x * q, it.w.y * q, it.w.z * q); it.m.scale.setScalar(kind === "star" ? 1 - 0.85 * (q / life) ** 2 : 1); } };
};
const SKINS = ["#c68642", "#f1c27d", "#8d5524", "#e0ac69", "#a9743f"];
const partnerLook = (seed: number, body: string, legs = "#2a2f45"): Look =>
  ({ body, legs, skin: SKINS[seed % SKINS.length], hat: "hair", hair: ["#2a1d16", "#1a1410", "#5a3a1a", "#161616"][seed % 4] });
export const textMat = (w: number, h: number, draw: (g: CanvasRenderingContext2D) => void) => new THREE.MeshBasicMaterial({ toneMapped: false, map: canvasTex(w, h, draw) });

// ================================================================= acts
const paperTex = (title: string, amount: string, p: number) => canvasTex(256, 330, (g) => {
  g.fillStyle = "#fffdf4"; g.fillRect(0, 0, 256, 330); g.fillStyle = "#1d2a5b"; g.font = '900 40px "Arial Black", Arial'; g.textAlign = "center"; g.textBaseline = "middle"; g.fillText(title, 128, 40);
  g.fillRect(30, 66, 196, 5); g.fillStyle = "#c9ced8"; for (let i = 0; i < 5; i++) g.fillRect(30, 90 + i * 24, i % 3 === 2 ? 120 : 196, 9);
  g.fillStyle = "#1d2a5b"; g.font = '900 44px "Arial Black", Arial'; g.fillText(amount, 128, 232);
  g.strokeStyle = "#141f8f"; g.lineWidth = 6; g.lineCap = "round"; g.beginPath(); for (let i = 0; i <= 40 * p; i++) { const s = i / 40, x = 40 + 170 * s, y = 290 - 14 * Math.sin(s * 22) * (1 - 0.4 * s); if (i) g.lineTo(x, y); else g.moveTo(x, y); } g.stroke(); });

/** sign_at_desk: he walks to the desk, sits, the pen moves over the paper (the amount on it), then the signed paper flies up onto the wall and stars burst */
const sign_at_desk: ActDef = { pose: "sit", view: "actcode", build(c): ActRun {
  const { hero } = c, G = grp(c), arg = c.arg ?? {}, amount = arg.text ?? "", title = arg.text2 ?? "DEAL";
  const CH = arg.color ?? "#2a6fd6";   // Dec 4: a real office chair in his brand colour: fat seat, tall back, two arm rests, post, five-star base
  bx(G, 0.62, 0.1, 0.6, CH, -0.55, 0.48, 0, 0.02); bx(G, 0.6, 0.78, 0.1, CH, -0.9, 0.95, -0.02, 0.02); for (const z of [-0.3, 0.3]) bx(G, 0.5, 0.07, 0.07, "#1b1c24", -0.6, 0.72, z, 0.01);
  bx(G, 0.09, 0.3, 0.09, "#1b1c24", -0.55, 0.28, 0, 0.01); for (let i = 0; i < 5; i++) { const a = i * 1.2566, b2 = bx(G, 0.5, 0.05, 0.07, "#1b1c24", -0.55 + Math.cos(a) * 0.22, 0.06, Math.sin(a) * 0.22, 0.01); b2.rotation.y = -a; }   // chair (always spawned with the sign act, light so it reads, a leg to the floor)
  bx(G, 0.9, 0.06, 1.5, "#c79a62", 0.1, 0.78, 0, 0.02); bx(G, 0.06, 0.78, 1.4, "#8a6a4a", 0.1, 0.39, 0, 0.02);      // (Dec 11 L21: 0.2 m nearer to him so the pen hand is inside the picture)          // desk
  const sheet = new THREE.Mesh(new THREE.PlaneGeometry(0.5, 0.64), new THREE.MeshBasicMaterial({ toneMapped: false, side: THREE.DoubleSide })); G.add(sheet); sheet.userData.work = true;      // (the probe: a seated hero must show it)
  const pen = bx(G, 0.035, 0.035, 0.26, "#141f8f", 0.05, 0.95, 0.0, 0.01), fan = bx(G, 0.3, 0.38, 0.03, "#f4efe2", 0, 0, 0, 0.01);      // `fan`: the stack of signed pages the free hand fans in front of his chest pen.visible = false;      // Dec 11 (taylor 16 / 17: a seated hero behind the desk, the paper lying flat out of sight = "sitting idle"): the pen is drawn and moves with the hand
  const wall = c.spots.wall2 ?? c.spots.wall1 ?? [c.heroAt[0] + 3, 1.6, c.heroAt[2] - 3], WL = new Vec(wall[0] - c.heroAt[0], wall[1] - c.heroAt[1] + 0.3, wall[2] - c.heroAt[2] + 0.2);
  let lastP = -1; const star = sparks(G, WL.clone(), 14, c.seed);
  // Dec 11 (L21, oprah 13 / messi 0-2 / jokic 12-14: he signed once, then sat with one arm up or stood to cheer): he stays SEATED and keeps signing, page after page. Every PG = 2.2 s page: the pen writes (1.4 s), the page is flicked away to the wall piece
  // (0.8 s: the writing hand follows it up and the other hand squares the next page), the next blank page slides in. His hands are on a page or on the move between pages for as long as the act runs.
  const T1 = 1.0, PG = 2.2, WR = 1.4;
  return { tick(t) {
    const w = seg(t, 0, T1), sitting = t >= T1;
    const he: Expr = t < T1 + 0.4 ? "smile" : "grin";
    // walk in from the left, then turn and sit
    const wx = mix(-1.9, -0.55, w), wz = mix(0.9, 0, w);
    hero.root.position.set(c.heroAt[0] + (t < T1 ? wx : -0.55), c.heroAt[1] - (sitting ? 0.1 : 0), c.heroAt[2] + (t < T1 ? wz : 0));
    hero.root.rotation.y = t < T1 ? mix(1.4, 0.25, w) : 0.25;   // turned toward the lens so the number on his chest stays readable
    const pose = t < T1 ? "walk" : "sit";
    hero.set(t, pose, he);
    // the page: on the desk while he signs (signature grows), then it flies up to the wall piece
    const ta = Math.max(0, t - T1 - 0.2), pg = Math.floor(ta / PG), u = ta % PG, p = cl(u / (WR - 0.2)), fly = seg(u, WR, PG - 0.05);
    const k = Math.round(p * 30) + 100 * pg; if (k !== lastP) { lastP = k; (sheet.material as THREE.MeshBasicMaterial).map = paperTex(title, amount, p); (sheet.material as THREE.MeshBasicMaterial).needsUpdate = true; }
    const on = new Vec(0.05, 0.93, 0.12), off = WL;
    sheet.position.copy(lerpV(on, off, fly)); sheet.position.y += Math.sin(fly * PI) * 0.9; sheet.rotation.set(-PI / 2 * 0.42 * (1 - fly), 0, fly * 0.2 * Math.sin(t * 9)); sheet.scale.setScalar(mix(1.5, 1.6, fly));      // the paper lies on a SLANTED pad facing the lens (42% of flat) and is 1.5x, so the signature growing on it reads from the front camera
    sheet.visible = t >= T1 - 0.2 && fly < 1;
    const lh = new Vec(-0.15 + 0.12 * Math.cos(t * 7), 1.0 + 0.13 * Math.sin(t * 7), 0.4);      // the free hand fans the signed pages in front of his chest (1 m/s of travel, always in the picture: a hand under the desk edge is not seen)
    fan.visible = sitting; fan.position.set(lh.x, lh.y + 0.05, lh.z + 0.03); fan.rotation.set(-0.3, 0.2, 0.15 * Math.sin(t * 7));
    if (sitting) {
      hero.root.position.x += 0.05 * Math.sin(t * 5);
      if (u < WR) {      // pen hand circles over the paper (wide strokes: >= 0.18 m of hand travel per 0.6 s), the other hand holds the page down
        const wob = Math.sin(t * 12) * 0.14, hp = new Vec(0.0 + wob + p * 0.12, 0.98 + 0.03 * Math.sin(t * 12), 0.1 + Math.cos(t * 9) * 0.05);
        armW(hero, "r", world(c, hp), [1, -0.5, -0.3]); armW(hero, "l", world(c, lh), [-1, -0.5, -0.3]);
        pen.visible = true; pen.position.set(hp.x + 0.03, hp.y + 0.1, hp.z + 0.02); pen.rotation.set(0.5, 0, -0.35);
      } else {      // the page is flicked away: the pen hand follows it up and sets the pen down on the new page, the other hand slides the next page in
        const hp = lerpV(new Vec(0.1, 0.98, 0.1), new Vec(0.25, 1.5, 0.3), Math.sin(PI * seg(u, WR, PG - 0.05)));
        armW(hero, "r", world(c, hp), [1, -0.5, -0.3]); armW(hero, "l", world(c, lh), [-1, -0.5, -0.3]);
        pen.visible = true; pen.position.set(hp.x + 0.03, hp.y + 0.1, hp.z + 0.02); pen.rotation.set(0.5, 0, -0.35);
      }
    } else pen.visible = false;
    star(((t - T1 - 0.2) % PG) - (WR + 0.5));
    return { pose, t, expr: he };
  } };
} };

/** bump_screen (Dec 4): a number screen on his wall and he DOES something to it: he throws / kicks a ball at it three times and the number bumps up on every hit (arg.text = the figure, arg.text2 = label) */
const bump_screen: ActDef = { pose: "stand", view: "actm", build(c): ActRun {
  const { hero } = c, G = grp(c), arg = c.arg ?? {};
  hero.root.rotation.y = 0.0;
  bx(G, 2.0, 1.1, 0.12, "#14141c", 0.8, 1.9, -0.4, 0.02);
  const cv = document.createElement("canvas"); cv.width = 512; cv.height = 256; const g2 = cv.getContext("2d")!;
  const tex = new THREE.CanvasTexture(cv); tex.colorSpace = THREE.SRGBColorSpace;
  const face = new THREE.Mesh(new THREE.PlaneGeometry(1.88, 0.94), new THREE.MeshBasicMaterial({ map: tex, toneMapped: false })); face.position.set(0.8, 1.9, -0.33); G.add(face);
  const ARG = arg.text ? /^(\D*?)([\d,]*\.?\d+)(.*)$/.exec(arg.text) : null, TOP = ARG ? parseFloat(ARG[2].replace(/,/g, "")) : 74, LAB = arg.text2 ?? "";
  const fmt = (x: number) => ARG ? ARG[1] + Math.round(x).toLocaleString("en-US") + ARG[3] : String(Math.round(x));
  let last = ""; const draw = (v: number, flash: number) => { const key = Math.round(v) + ":" + Math.round(flash * 4); if (key === last) return; last = key;
    g2.fillStyle = flash > 0.2 ? "#2a4a14" : "#06121c"; g2.fillRect(0, 0, 512, 256); g2.fillStyle = flash > 0.2 ? "#fff27a" : "#ffd84a"; g2.font = '900 150px "Arial Black", Arial, sans-serif'; g2.textAlign = "center"; g2.textBaseline = "middle";
    const tx = fmt(v); if (tx.length > 5) g2.font = '900 ' + Math.floor(150 * 5 / tx.length) + 'px "Arial Black", Arial, sans-serif'; g2.fillText(tx, 256, 110); g2.fillStyle = "#8fa3b5"; g2.font = '700 38px Arial, sans-serif'; g2.fillText(LAB, 256, 218); tex.needsUpdate = true; };
  const ball = new THREE.Mesh(new THREE.SphereGeometry(0.17, 18, 14), new THREE.MeshBasicMaterial({ color: "#ffffff" })); G.add(ball);
  const ring = new THREE.Mesh(new THREE.SphereGeometry(0.175, 10, 8), new THREE.MeshBasicMaterial({ color: "#1b1b22", wireframe: true })); ball.add(ring);
  const star = sparks(G, new Vec(0.8, 1.9, -0.2), 14, c.seed);
  const HITS = [1.0, 1.9, 2.8], FLY = 0.5, steps = [0.62, 0.8, 0.92, 1.0];
  const from = new Vec(-0.35, 0.95, 0.45), to = new Vec(0.8, 1.9, -0.25);
  return { tick(t) {
    hero.root.position.set(c.heroAt[0] - 0.7, c.heroAt[1], c.heroAt[2] + 0.5);
    let n = 0; for (const h of HITS) if (t >= h) n++;
    const kt = HITS.findIndex((h) => t < h + 0.45), k = kt < 0 ? HITS.length - 1 : kt, h = HITS[k], q = (t - (h - FLY)) / FLY;       // phase of the current throw
    const he: Expr = n >= 3 ? "laugh" : n > 0 ? "grin" : "focus";
    hero.set(t, "stand", he);
    hero.root.position.y = c.heroAt[1] + (n >= 3 ? Math.abs(Math.sin((t - HITS[2]) * 8)) * 0.1 : 0);
    // wind-up (back, low) then the throw (forward, up)
    const wind = seg(t, h - FLY - 0.35, h - FLY), thr = seg(t, h - FLY, h - FLY + 0.15);
    const back = lerpV(rest(hero, "r", -0.3, 0.3), world(c, new Vec(-1.25, 0.8, 0.75)), wind), fwd = world(c, new Vec(-0.3, 1.5, 0.1));
    if (t < HITS[2] + 0.4) armW(hero, "r", lerpV(back, fwd, thr), [1, -0.6, -0.3]);
    if (t >= HITS[2]) armW(hero, "l", lerpV(rest(hero, "l", -0.3, 0.3), world(c, new Vec(-0.9, 2.4, 0.3)), seg(t, HITS[2], HITS[2] + 0.3)), [-1, -0.6, -0.3]);
    // the ball: flies hero -> screen, drops after the hit
    ball.visible = q > 0 && t < h + 0.5;
    if (ball.visible) { if (q < 1) { ball.position.lerpVectors(from, to, q); ball.position.y += Math.sin(q * PI) * 0.35; } else { const a = t - h; ball.position.set(to.x - a * 0.9, Math.max(0.17, to.y - a * a * 6), to.z + a * 0.9); } ball.rotation.set(t * 9, t * 6, 0); }
    const flash = n > 0 ? cl(1 - (t - HITS[n - 1]) / 0.35) : 0;
    draw(TOP * steps[n], flash);
    star(t - HITS[2]);
    return { pose: "stand", t, expr: he };
  } };
} };

/** slap_card: the draft board (rows of slots, 33 lit); he walks up, raises his own name card and slaps it on slot 33 (flash + stars), then pumps a fist */
const slap_card: ActDef = { pose: "stand", view: "actm", build(c): ActRun {
  const { hero } = c, G = grp(c), arg = c.arg ?? {}, name = (arg.text ?? "ME").toUpperCase().slice(0, 9), pick = parseInt(arg.text2 ?? "33") || 33;
  hero.root.rotation.y = 0.5;
  const W = 3.0, Hh = 1.9; bx(G, W + 0.14, Hh + 0.14, 0.06, "#2b2f3d", 0.9, 1.5, -0.35, 0.02);
  const cols = 10, rows = 4, cw = 512 / cols, ch = 320 / rows, slot = (n: number): [number, number] => [((n - 1) % cols + 0.5) * cw, (Math.floor((n - 1) / cols) + 0.5) * ch];
  const boardTex = (filled: boolean) => canvasTex(512, 320, (g) => { g.fillStyle = "#0e1a2c"; g.fillRect(0, 0, 512, 320); g.textAlign = "center"; g.textBaseline = "middle";
    for (let n = 1; n <= cols * rows; n++) { const [x, y] = slot(n); g.fillStyle = n === pick ? "#ffd84a" : "#1d3250"; g.fillRect(x - cw / 2 + 3, y - ch / 2 + 3, cw - 6, ch - 6); g.fillStyle = n === pick ? "#14203a" : "#7f9bbd"; g.font = "bold 22px Arial"; if (!(filled && n === pick)) g.fillText(String(n), x, y); } });
  const board = new THREE.Mesh(new THREE.PlaneGeometry(W, Hh), new THREE.MeshBasicMaterial({ map: boardTex(false), toneMapped: false })); board.position.set(0.9, 1.5, -0.31); G.add(board);
  const [sx, sy] = slot(pick), target = new Vec(0.9 + (sx / 512 - 0.5) * W, 1.5 + (0.5 - sy / 320) * Hh, -0.28);
  const card = new THREE.Mesh(new THREE.PlaneGeometry(0.66, 0.29), textMat(256, 112, (g) => { g.fillStyle = "#ffffff"; g.fillRect(0, 0, 256, 112); g.fillStyle = "#d62f3a"; g.fillRect(0, 0, 256, 16); g.fillStyle = "#14203a"; g.font = '900 ' + (name.length > 6 ? 46 : 60) + 'px "Arial Black", Arial'; g.textAlign = "center"; g.textBaseline = "middle"; g.fillText(name, 128, 66); }));
  G.add(card); const flash = new THREE.Mesh(new THREE.CircleGeometry(0.4, 20), new THREE.MeshBasicMaterial({ color: "#fff6c0", transparent: true, opacity: 0, toneMapped: false, depthWrite: false })); flash.position.copy(target).add(new Vec(0, 0, 0.05)); G.add(flash);
  const star = sparks(G, target.clone(), 16, c.seed);
  // Dec 11 (L21, oprah 6 / 7, jokic 0 / 1: after the slap he stood with a raised fist and a smile): he goes on SLAPPING cards onto the board, one every 0.9 s, alternating hands: a rank card (white, red band, a gold star) from his side onto a slot that is
  // 0.3 - 0.6 m from his own slot, the body shifting along the board with each one. His hands carry a card or hit the board for as long as the act runs (EXTRA = more than the longest take).
  const starTex = textMat(256, 112, (g) => { g.fillStyle = "#ffffff"; g.fillRect(0, 0, 256, 112); g.fillStyle = "#2f8a4e"; g.fillRect(0, 0, 256, 16); g.fillStyle = "#f0b81c"; g.beginPath(); for (let i = 0; i < 10; i++) { const r = i % 2 ? 18 : 40, a = -PI / 2 + i * PI / 5; g.lineTo(128 + Math.cos(a) * r, 64 + Math.sin(a) * r); } g.closePath(); g.fill(); });
  const OFFS: [number, number][] = [[0.3, 0.35], [-0.3, 0.1], [0.6, 0.5], [-0.6, 0.2], [0.3, 0.4], [-0.3, 0.0], [0.6, 0.45], [-0.6, 0.15]];      // (x from his own slot, y = 1.3 + dy: the extra cards go on the upper rows, chest height and up: in a face / mid picture only a hand above 0.95 m counts as seen)
  const EXTRA = 8, extra = Array.from({ length: EXTRA }, () => { const m = new THREE.Mesh(new THREE.PlaneGeometry(0.58, 0.26), starTex); m.visible = false; G.add(m); return m; });
  // Dec 12 (L27, Sam, oprah 6 / 7 "the pin board still reads as pointing": a hand at the board with no card in sight): the pile is a REAL deck of cards (a cream block with a green band) held in the FREE hand in front of his chest; the working hand TRAVELS to the deck, takes the top card, carries it across to a slot
  // and presses it on (a visible card in the hand the whole way), then returns to the deck: the hand covers 0.7 - 1.1 m per card, the deck bobs with the free hand
  const deck = bx(G, 0.5, 0.2, 0.12, "#f4efe2", 0, 0, 0, 0.012), deckBand = bx(G, 0.5, 0.05, 0.125, "#2f8a4e", 0, 0, 0, 0.01);
  deck.visible = deckBand.visible = false;
  const xTarget = (k: number) => { const o = OFFS[k % OFFS.length]; return new Vec(Math.min(0.9 + 1.25, Math.max(0.9 - 1.25, target.x + o[0])), 0.85 + 0.6 * o[1], -0.28); };      // Dec 11 (L25, exact camera scan oprah 6: a mid picture measured idle from 2 s on, the slaps at 1.3 - 1.8 m sat behind his big head from every side camera): the extra slaps are at 0.85 - 1.15 m, under his chin
  const T1 = 0.9, T2 = 1.7, T3 = T2 + 0.4, PERC = 0.9;
  return { tick(t) {
    const w = seg(t, 0, T1), he: Expr = t < T2 ? "focus" : "grin";
    const k = t < T3 ? -1 : Math.floor((t - T3) / PERC), u = k < 0 ? 0 : ((t - T3) % PERC) / PERC;      // extra card k: u 0 - 0.5 carried to its slot, 0.5 - 0.62 the slap, then back to the pile
    const xt = k < 0 ? target : xTarget(k), xtp = k < 1 ? target : xTarget(k - 1);
    const bodyX = k < 0 ? mix(-1.6, -0.3, w) : mix(xtp.x - 0.9, xt.x - 0.9, seg(u, 0, 0.45));      // he keeps abreast of the slot he is working on
    hero.root.position.set(c.heroAt[0] + bodyX, c.heroAt[1], c.heroAt[2] + (k < 0 ? mix(0.5, 0.1, w) : 0.1));
    const pose = t < T1 ? "walk" : "stand"; hero.set(t, pose, he);
    const wc = (v: THREE.Vector3) => world(c, v), hxw = hero.root.position.x - c.heroAt[0];
    const lft = k >= 0 && k % 2 === 1, pile = new Vec(hxw + (lft ? 0.42 : -0.42), 1.05, 0.45);      // the deck: held by the FREE hand on the far side of his chest, the working hand crosses to it (Dec 12 L27)
    const dkp = pile.clone().add(new Vec(0, 0.02 + 0.03 * Math.sin(t * 6), 0.0)); deck.visible = deckBand.visible = t > T1 - 0.2; deck.position.copy(dkp); deckBand.position.copy(dkp).add(new Vec(0, 0.1, 0.0)); deck.rotation.z = deckBand.rotation.z = lft ? -0.25 : 0.25;
    if (t < T2 - 0.12) {      // the first card: carried to his own slot and slapped there
      const hand = lerpV(wc(new Vec(0.55, 0.95, 0.2)), wc(new Vec(target.x - 0.05, target.y - 0.12, 0.2)), seg(t, T1 - 0.1, T2 - 0.12));
      card.position.copy(hand).sub(new Vec(c.heroAt[0], c.heroAt[1], c.heroAt[2])).add(new Vec(0.05, 0.05, 0.1));
      armW(hero, "r", hand, [1, -0.5, -0.3]);
    } else {
      card.position.copy(target).add(new Vec(0, 0, 0.02));
      if (k < 0) {      // the slap is done: the hand goes back to the pile for the next card
        armW(hero, "r", lerpV(wc(new Vec(target.x - 0.05, target.y - 0.12, 0.2)), wc(pile), seg(t, T2, T3)), [1, -0.6, -0.3]);
        armW(hero, "l", lerpV(rest(hero, "l", -0.3, 0.3), wc(dkp.clone().add(new Vec(0, -0.14, 0.02))), seg(t, T2, T3)), [-1, -0.6, -0.3]);
      } else {
        const hit = wc(new Vec(xt.x - 0.05, xt.y - 0.1, 0.2)), a = seg(u, 0, 0.5), b = seg(u, 0.62, 1);
        const hand = lerpV(lerpV(wc(pile), hit, a), wc(pile), b).add(new Vec(0, 0.12 * Math.sin(PI * a) * (1 - b), 0));
        armW(hero, lft ? "l" : "r", hand, lft ? [-1, -0.6, -0.3] : [1, -0.6, -0.3]);
        armW(hero, lft ? "r" : "l", wc(dkp.clone().add(new Vec(0, -0.14, 0.02))), lft ? [1, -0.6, -0.3] : [-1, -0.6, -0.3]);      // the free hand HOLDS the deck from below (Dec 12 L27)
      }
    }
    extra.forEach((m, i) => {      // mesh i shows the latest card k' <= k with k' % EXTRA == i: in the working hand until its slap, on the board after
      if (k < i) { m.visible = false; return; }
      const kk = k - ((((k - i) % EXTRA) + EXTRA) % EXTRA), tg = xTarget(kk), flying = kk === k && u < 0.55, pk = new Vec(hxw + (kk % 2 ? 0.42 : -0.42), 1.1, 0.45);
      m.visible = true; m.position.copy(flying ? lerpV(pk.clone().add(new Vec(0.05, 0.05, 0.1)), tg.clone().add(new Vec(0, 0, 0.12)), seg(u, 0, 0.5)) : tg.clone().add(new Vec(0, 0, 0.02)));
    });
    const fa = t - (T2 - 0.12); (flash.material as THREE.MeshBasicMaterial).opacity = fa > 0 && fa < 0.25 ? 0.9 * (1 - fa / 0.25) : 0; flash.scale.setScalar(1 + Math.max(0, fa) * 3);
    star(fa);
    return { pose, t, expr: he };
  } };
} };

/** raise_trophy (Dec 11 L21: the hands WORK the trophy the whole time, never a pose): he takes it off its stand, LIFTS it beside his head and pumps it overhead (shout, confetti), brings it down to his side and POLISHES it with a cloth (the free hand steadies the base),
 *  then lifts it again: one 3.2 s cycle that repeats for as long as the act runs. Nothing is ever set down and he never stands with empty or raised-but-still hands (cloud 48869635508: oprah 14-16 / messi 11 / jokic 7 stood smiling beside a trophy on its stand) */
const raise_trophy: ActDef = { pose: "stand", view: "actm", build(c): ActRun {
  const { hero } = c, G = grp(c), th = makeThing("trophy");
  const SC = 1.8; th.root.scale.setScalar(SC); G.add(th.root);
  bx(G, 0.5, 0.6, 0.5, "#6b4a2a", 0.2, 0.3, 0.2, 0.02);                                   // the stand he takes it from
  bx(G, 1.5, 0.08, 0.5, "#8a5a36", 1.9, 1.15, -0.1, 0.02); bx(G, 0.08, 1.15, 0.4, "#6b4a2a", 1.2, 0.58, -0.1, 0.02); bx(G, 0.08, 1.15, 0.4, "#6b4a2a", 2.6, 0.58, -0.1, 0.02);   // the shelf (his other trophies)
  for (const x of [1.5, 2.3]) { const m = makeThing("trophy"); m.root.scale.setScalar(0.7); m.root.position.set(x, 1.19, -0.1); G.add(m.root); }
  const cloth = bx(G, 0.2, 0.05, 0.16, "#fff4d6", 0, 0, 0, 0.01);                          // the polishing cloth in his right hand
  const conf = sparks(G, new Vec(0.2, 2.5, 0.2), 22, c.seed), shine = sparks(G, new Vec(0.5, 1.5, 0.4), 8, c.seed + 5);
  const A = 0.6, CY = 3.2;      // take it off the stand; then every cycle: lift 0 - 0.8, shake 0.8 - 2.0, lower 2.0 - 2.5, polish 2.5 - 3.2
  // Dec 12 (L28, honest probe: raise_trophy read idle for 90% of its time): the old path went through his FACE (a hand inside the face ellipse is skin on skin = unseen) and above y 2.0 (OUT of every act / picture frame, head top = 2.0): hands that nobody sees are not work.
  // Now the work happens where a lens sees it: the trophy goes up BESIDE his head (0.9 m to the side, never above y 1.8), is shaken there (0.25 m at 10 rad/s), the free hand pumps a fist on the other side, then it comes down in front of the chest and is polished
  return { tick(t) {
    const he: Expr = t < A ? "focus" : ((t - A) % CY) < 2.0 ? "shout" : "grin";
    hero.root.position.set(c.heroAt[0] - 0.1, c.heroAt[1], c.heroAt[2] + 0.3); hero.root.rotation.y = 0.3;
    hero.set(t, "stand", he);
    const hx = hero.root.position.x - c.heroAt[0];
    const u = t < A ? -1 : (t - A) % CY, cyc = t < A ? 0 : Math.floor((t - A) / CY);
    const low = new Vec(hx + 0.4, 1.0, 0.55), up = new Vec(hx + 0.95, 1.7, 0.4), pol = new Vec(hx + 0.2, 1.05, 0.55);
    const p = new Vec(0.2, 0.75, 0.2);
    let polish = 0, fistY = 1.3;
    const fistAt = (tt: number) => 1.45 + 0.3 * Math.sin(tt * 10 + 1);
    if (u < 0) p.lerp(low, seg(t, 0, A));
    else if (u < 0.8) { p.copy(cyc === 0 ? low : pol).lerp(up, seg(u, 0, 0.8)); }
    else if (u < 2.0) { p.copy(up); p.y = 1.55 + 0.25 * Math.sin((u - 0.8) * 10); p.x += 0.06 * Math.sin((u - 0.8) * 14); }      // shaken up and down beside his head
    else if (u < 2.5) { p.copy(up).lerp(pol, seg(u, 2.0, 2.5)); }
    else { p.copy(pol); polish = 1; }
    th.root.position.copy(p); th.root.rotation.y = polish ? 0.3 : Math.sin(t * 2.2) * 0.35 + 0.2;
    fistY = fistAt(t);
    if (polish) {      // the left hand buffs the cup in circles (0.12 m radius at 8 rad/s = 0.5 m of hand travel per 0.6 s), the right hand holds it up from below
      const w = (u - 2.5) * 8, hp = p.clone().add(new Vec(-0.05 + 0.12 * Math.cos(w), 0.05 + 0.12 * Math.sin(w), 0.14));
      armW(hero, "r", world(c, p.clone().add(new Vec(0.12, -0.28, 0.05))), [1, -0.6, -0.3]); armW(hero, "l", world(c, hp), [-1, -0.6, -0.3]);
      cloth.visible = true; cloth.position.copy(hp).add(new Vec(0.03, 0, 0.03)); cloth.rotation.set(0.3, w * 0.3, 0.2);
    } else {
      cloth.visible = false;
      armW(hero, "r", world(c, p.clone().add(new Vec(0.14, -0.22, 0.05))), [1, -0.6, -0.3]);
      armW(hero, "l", world(c, new Vec(hx - 0.85, fistY, 0.35)), [-1, -0.6, -0.3]);      // the free fist pumps on the other side of his head
    }
    conf(u < 0 ? -1 : u - 0.8); shine(u < 0 ? -1 : u - 2.5);
    return { pose: "stand", t, expr: he };
  } };
} };

// ================================================================ Dec 4 procedural parts (ROUTINE.md "missing parts"): simple pieces + the act that USES them
/** clean_ocean (ocean_cleanup): a real sea (rolling, lit by crest colour, foam) under a plank dock, a proper boat alongside; he works a long-handled net: dips it at each floating bag, pulls it back (a step back with every pull) and swings the load over the boat's rail onto the deck pile */
const clean_ocean: ActDef = { pose: "stand", view: "actm", build(c): ActRun {
  const { hero } = c, G = grp(c), col = c.arg?.color ?? "#2d9cdb";
  const W0 = 0.3;      // the sea surface sits above the beach set's sand mounds so no sand shows through; the dock is a little higher and he stands on it
  const mkSea = (w: number, h: number, sx: number, sy: number, cx: number, cz: number) => {
    const geo = new THREE.PlaneGeometry(w, h, sx, sy); geo.setAttribute("color", new THREE.BufferAttribute(new Float32Array(geo.attributes.position.count * 3), 3));
    const m = new THREE.Mesh(geo, new THREE.MeshBasicMaterial({ vertexColors: true, toneMapped: false })); m.rotation.x = -PI / 2; m.position.set(cx, W0, cz); G.add(m); return { m, cx, cz };
  };
  const seas = [mkSea(20, 22, 56, 60, 10.3, -8), mkSea(12.3, 18.3, 34, 46, -5.85, -9.85)];   // the sea fills the whole background and the water beside the dock; he stands on the dock
  const deep = new THREE.Color("#0b4fa6"), crest = new THREE.Color("#3f9be0"), foam = new THREE.Color("#ffffff"), tmp = new THREE.Color();
  bx(G, 3.6, 0.1, 1.3, "#8a6a4a", -1.7, W0 + 0.09, 0.4, 0.012); for (const px of [-3.2, -0.4]) for (const pz of [-0.2, 1.0]) bx(G, 0.14, 0.7, 0.14, "#5e4630", px, 0.1, pz, 0.01);   // dock + posts
  const boat = new THREE.Group(); boat.position.set(2.2, W0, -1.0); G.add(boat);
  { const sh = new THREE.Shape(); sh.moveTo(-1.5, 0.78); sh.lineTo(-1.25, 0.0); sh.lineTo(1.1, 0.0); sh.quadraticCurveTo(2.0, 0.1, 2.5, 0.85); sh.lineTo(-1.5, 0.78);      // pointed bow, high stern
    const hull = new THREE.Mesh(new THREE.ExtrudeGeometry(sh, { depth: 1.1, bevelEnabled: false }), toonMat(col)); hull.position.z = -0.55; outline(hull, 0.025); boat.add(hull); }
  bx(boat, 3.9, 0.07, 1.14, "#ffffff", 0.5, 0.8, 0, 0.01);                                  // white gunwale band
  for (const z of [-0.52, 0.52]) { bx(boat, 3.3, 0.05, 0.05, "#ffffff", 0.4, 1.2, z, 0.008); for (const x of [-1.2, -0.4, 0.4, 1.2, 1.9]) bx(boat, 0.05, 0.4, 0.05, "#ffffff", x, 1.0, z, 0.008); }   // rail
  bx(boat, 1.0, 0.8, 0.85, "#ffffff", -0.8, 1.2, 0, 0.015); bx(boat, 1.1, 0.1, 0.95, "#27384a", -0.8, 1.65, 0, 0.01); bx(boat, 0.04, 0.3, 0.55, "#27384a", -0.28, 1.3, 0, 0);   // small cabin
  bx(boat, 0.06, 1.7, 0.06, "#444", 0.3, 1.65, 0, 0.01);
  { const fl = new THREE.Mesh(new THREE.PlaneGeometry(0.8, 0.55), new THREE.MeshBasicMaterial({ map: canvasTex(128, 88, (g2) => { g2.fillStyle = col; g2.fillRect(0, 0, 128, 88); g2.fillStyle = "#ffffff"; g2.beginPath(); g2.arc(64, 44, 28, 0, Math.PI * 2); g2.fill(); g2.fillStyle = col; g2.beginPath(); g2.arc(64, 44, 18, 0, Math.PI * 2); g2.fill(); }), side: THREE.DoubleSide, toneMapped: false })); fl.position.set(0.72, 2.2, 0); boat.add(fl); }   // flag with his badge (a plain disc, no logo)
  { const ring = new THREE.Mesh(new THREE.TorusGeometry(0.17, 0.05, 8, 16), toonMat("#ff7a1a")); ring.position.set(-0.8, 1.3, 0.45); boat.add(ring); }
  const cols = ["#d9d94a", "#e86a6a", "#f2f2f6", "#7fd36a", "#d98a3a"];
  const trash = cols.map((cc, i) => ({ m: bx(G, 0.28, 0.24, 0.28, i % 2 ? cc : "#222831", 0, 0, 0, 0.012), cc, x: 0.7 + (i % 2) * 0.45 + i * 0.05, z: 0.15 - (i % 3) * 0.28 }));
  const deckAt = (i: number, by: number) => new Vec(2.2 + 0.25 + 0.34 * (i % 3) - 0.3, W0 + 0.9 + 0.18 * Math.floor(i / 3) + by, -1.0 + 0.22 * ((i % 2) - 0.5));
  const pole = new THREE.Mesh(new THREE.CylinderGeometry(0.025, 0.03, 1, 8), toonMat("#8a6a4a")); G.add(pole);
  const net = new THREE.Group(); G.add(net); { const rim = new THREE.Mesh(new THREE.TorusGeometry(0.24, 0.03, 8, 18), toonMat("#cfd6e0")); rim.rotation.x = PI / 2; net.add(rim); const bag = new THREE.Mesh(new THREE.SphereGeometry(0.24, 12, 8, 0, PI * 2, PI / 2, PI / 2), new THREE.MeshBasicMaterial({ color: "#cfd6e0", wireframe: true, toneMapped: false })); net.add(bag); }
  const T0 = 0.5, DT = 1.0, N = trash.length, star = sparks(G, new Vec(2.4, 1.6, -1.0), 14, c.seed);
  const waterAt = (i: number) => new Vec(trash[i].x, W0 + 0.08, trash[i].z), restSpot = new Vec(0.7, W0 + 0.5, 0.0), ph = new THREE.Vector3();
  return { tick(t) {
    t = t % (T0 + DT * N + 1.0);      // the haul repeats while the shot lasts (a long shot never ends in a held pose)
    for (const { m, cx, cz } of seas) { const pa = m.geometry.attributes.position, ca = m.geometry.attributes.color;
      for (let i = 0; i < pa.count; i++) { const x = cx + pa.getX(i), z = cz - pa.getY(i);
        const h = 0.07 * Math.sin(x * 1.3 + t * 2.2) + 0.05 * Math.sin(z * 1.7 - t * 1.8) + 0.03 * Math.sin((x + z) * 3.1 + t * 3.3); pa.setZ(i, h);
        const k = Math.max(0, Math.min(1, (h + 0.1) / 0.2)); tmp.copy(deep).lerp(crest, k); if (k > 0.68) tmp.lerp(foam, Math.min(1, (k - 0.68) / 0.12)); ca.setXYZ(i, tmp.r, tmp.g, tmp.b); }
      pa.needsUpdate = true; ca.needsUpdate = true; }
    const he: Expr = t < T0 + DT * N ? "focus" : "laugh";
    boat.position.y = W0 + 0.045 * Math.sin(t * 2.4); boat.rotation.z = 0.025 * Math.sin(t * 1.9);
    let spot = restSpot.clone(), pull = 0, act = -1;
    for (let i = 0; i < N; i++) { const a = (t - (T0 + DT * i)) / DT; if (a >= 0 && a < 1) act = i; }
    trash.forEach((it, i) => { const a = (t - (T0 + DT * i)) / DT, w = waterAt(i), wy = W0 + 0.06 + 0.04 * Math.sin(t * 3 + i * 2);
      if (a < 0.3) it.m.position.set(w.x, wy, w.z);                                         // floating
      else if (a < 0.9) { const s = cl((a - 0.4) / 0.45); it.m.position.set(...(lerpV(w, deckAt(i, 0.0), s).toArray() as [number, number, number])); it.m.position.y += Math.sin(s * PI) * 0.9 + 0.15; }
      else { const d = deckAt(i, 0.0); it.m.position.set(d.x, d.y + Math.max(0, 0.45 * (1 - (a - 0.9) / 0.1)), d.z); if (a >= 1) it.m.position.copy(d); }      // dropped on the deck pile
      it.m.rotation.y = a > 0.3 ? a * 6 : 0; });
    if (act >= 0) { const a = (t - (T0 + DT * act)) / DT, w = waterAt(act), s = cl((a - 0.4) / 0.45), sw = cl(a / 0.3);
      spot = a < 0.4 ? lerpV(restSpot, w, sw).add(new Vec(0, 0.35 * (1 - sw), 0)) : lerpV(w, deckAt(act, 0.0), s).add(new Vec(0, 0.15 + Math.sin(s * PI) * 0.9, 0));
      if (a >= 0.88) spot = lerpV(spot, restSpot, cl((a - 0.88) / 0.12)); pull = seg(a, 0.35, 0.8) * (1 - seg(a, 0.85, 1.0)); }
    hero.root.position.set(c.heroAt[0] - 0.2 - 0.45 * pull + 0.22 * Math.sin(t * 4.6), c.heroAt[1] + W0 + 0.14 + 0.04 * Math.abs(Math.sin(t * 4.6)), c.heroAt[2] + 0.2 + 0.1 * Math.sin(t * 2.3)); hero.root.rotation.y = 0.9;      // a step BACK with every pull
    hero.set(t, "stand", he);
    const hand = world(c, new Vec(0.38 + 0.12 * pull + 0.1 * Math.sin(t * 4.6), W0 + 0.14 + 1.0 + 0.2 * pull + 0.06 * Math.sin(t * 4.6 + 1), 0.2));
    armW(hero, "r", hand, [1, -0.6, -0.3]); armW(hero, "l", hand.clone().add(new Vec(-0.04, 0.2, -0.18)), [-1, -0.6, -0.3]);
    hero.root.updateMatrixWorld(true); hero.hand("r").getWorldPosition(ph);
    const hl = new Vec(ph.x - c.heroAt[0], ph.y - c.heroAt[1], ph.z - c.heroAt[2]), dir = spot.clone().sub(hl), len = Math.max(0.3, dir.length());
    pole.position.copy(hl.clone().add(spot).multiplyScalar(0.5)); pole.scale.set(1, len, 1); pole.quaternion.setFromUnitVectors(new Vec(0, 1, 0), dir.clone().normalize());
    net.position.copy(spot); net.position.y -= 0.02;
    star(t - (T0 + DT * N));
    return { pose: "stand", t, expr: he };
  } };
} };

/** pump_well (water_well): a stone well with a pump lever; he pumps it, a jet of clean water falls into a bucket and a puddle grows */
const pump_well: ActDef = { pose: "stand", view: "actm", build(c): ActRun {
  const { hero } = c, G = grp(c), col = c.arg?.color ?? "#2d9cdb";
  const ring = new THREE.Mesh(new THREE.CylinderGeometry(0.5, 0.55, 0.7, 20), toonMat("#a9a39a")); ring.position.set(1.2, 0.35, -0.3); outline(ring, 0.02); G.add(ring);
  bx(G, 0.08, 1.5, 0.08, "#6b4a2e", 0.85, 0.75, -0.3, 0.012); bx(G, 0.08, 1.5, 0.08, "#6b4a2e", 1.55, 0.75, -0.3, 0.012); bx(G, 0.9, 0.12, 0.5, col, 1.2, 1.55, -0.3, 0.015);
  const lever = new THREE.Group(); lever.position.set(0.85, 1.1, -0.3); G.add(lever); bx(lever, 0.9, 0.07, 0.07, "#333", -0.4, 0, 0, 0.01); bx(lever, 0.1, 0.1, 0.12, "#333", -0.85, 0, 0, 0);
  const jet = new THREE.Mesh(new THREE.CylinderGeometry(0.04, 0.04, 1, 8), new THREE.MeshBasicMaterial({ color: "#7fd0ff", toneMapped: false })); G.add(jet);
  const pud = new THREE.Mesh(new THREE.CircleGeometry(0.6, 24), new THREE.MeshBasicMaterial({ color: "#56b8f5", toneMapped: false })); pud.rotation.x = -PI / 2; pud.position.set(1.2, 0.03, 0.5); G.add(pud);
  bx(G, 0.3, 0.3, 0.3, "#c9ced8", 1.2, 0.15, 0.5, 0.012);
  const star = sparks(G, new Vec(1.2, 1.1, 0.2), 14, c.seed);
  return { tick(t) {
    const ang = 0.45 * Math.sin(t * 6), he: Expr = t < 3 ? "focus" : "laugh", on = seg(t, 0.7, 1.0);
    lever.rotation.z = ang;
    hero.root.position.set(c.heroAt[0] - 0.1 + 0.12 * Math.sin(t * 3), c.heroAt[1] + 0.07 * Math.abs(Math.sin(t * 6)), c.heroAt[2] + 0.3); hero.root.rotation.y = 0.5;
    hero.set(t, "stand", he);
    const hand = world(c, new Vec(0.85 - 0.85 * Math.cos(ang) * 0.9, 1.1 + Math.sin(ang) * -0.85 * -1 * 0.9, -0.3));
    armW(hero, "r", hand, [1, -0.6, -0.3]); armW(hero, "l", hand.clone().add(new Vec(-0.05, 0, 0.12)), [-1, -0.6, -0.3]);
    jet.visible = on > 0.02; jet.position.set(1.2, 0.75, 0.2); jet.scale.set(1, 0.9 * on, 1);
    pud.scale.setScalar(0.4 + 0.9 * cl((t - 0.8) / 3));
    star(t - 3);
    return { pose: "stand", t, expr: he };
  } };
} };

/** plant_tree (tree_planting): he walks in with a shovel, digs, sets a sapling that grows into a tree, cheers */
const plant_tree: ActDef = { pose: "stand", view: "actm", build(c): ActRun {
  const { hero } = c, G = grp(c);
  const mound = new THREE.Mesh(new THREE.SphereGeometry(0.5, 16, 8, 0, PI * 2, 0, PI / 2), toonMat("#6b4a2e")); mound.position.set(0.8, 0.02, 0.0); mound.scale.set(1, 0.35, 1); G.add(mound);
  const tree = new THREE.Group(); tree.position.set(0.8, 0.05, 0); G.add(tree);
  const trunk = new THREE.Mesh(new THREE.CylinderGeometry(0.06, 0.1, 1, 10), toonMat("#7a5230")); trunk.position.y = 0.5; tree.add(trunk); outline(trunk, 0.015);
  for (const [x, y, z, r] of [[0, 1.15, 0, 0.5], [0.3, 0.95, 0.1, 0.35], [-0.28, 0.98, -0.1, 0.35]] as [number, number, number, number][]) { const f = new THREE.Mesh(new THREE.SphereGeometry(r, 14, 10), toonMat("#3fae4a")); f.position.set(x, y, z); outline(f, 0.02); tree.add(f); }
  const shovel = new THREE.Group(); G.add(shovel); bx(shovel, 0.05, 0.9, 0.05, "#8a6a4a", 0, 0.2, 0, 0.01); bx(shovel, 0.22, 0.26, 0.04, "#aab", 0, -0.3, 0, 0.01);
  const star = sparks(G, new Vec(0.8, 1.6, 0), 14, c.seed);
  return { tick(t) {
    t = t % 5.2;      // dig - plant - grow - cheer, then he walks back in and plants the next one
    const w = seg(t, 0, 1.0), dig = t >= 1.0 && t < 2.4, grow = seg(t, 2.4, 3.8), he: Expr = t < 2.4 ? "focus" : "laugh";
    hero.root.position.set(c.heroAt[0] - 1.8 * (1 - w) - 0.2, c.heroAt[1], c.heroAt[2] + 0.4); hero.root.rotation.y = 0.8;
    hero.set(t, t < 1.0 ? "walk" : "stand", he);
    tree.scale.setScalar(Math.max(0.02, 0.15 + 0.85 * grow)); tree.rotation.y = t * 0.2;
    const sw = dig ? Math.sin((t - 1.0) * 7) : 0, hp = world(c, new Vec(0.15 + 0.2 * Math.max(0, sw), 1.0 - 0.3 * Math.max(0, sw), 0.25));
    shovel.position.set(hp.x - c.heroAt[0] + 0.25, 0.9 - 0.35 * Math.max(0, sw), hp.z - c.heroAt[2] + 0.1); shovel.rotation.z = -0.4 + 0.5 * sw; shovel.visible = t < 2.5;
    if (t >= 1.0 && t < 2.5) { armW(hero, "r", hp, [1, -0.6, -0.3]); armW(hero, "l", hp.clone().add(new Vec(0.05, 0.25, 0)), [-1, -0.6, -0.3]); }
    else if (t >= 2.5) { const up = seg(t, 3.6, 3.9); armW(hero, "r", lerpV(rest(hero, "r", -0.3, 0.3), world(c, new Vec(0.4, 2.2, 0.3)), up), [1, -0.6, -0.3]); }
    star(t - 3.7);
    return { pose: t < 1.0 ? "walk" : "stand", t, expr: he };
  } };
} };

/** home_cheer (closing shot after a trip): he is back in his room, walks along his souvenirs pumping both fists and bouncing, never a held pose */
const home_cheer: ActDef = { pose: "cheer", view: "actm", build(c): ActRun {
  const { hero } = c, G = grp(c), star = sparks(G, new Vec(0, 2.2, 0), 16, c.seed);
  return { tick(t) {
    const s = Math.sin(t * 2.4), he: Expr = "laugh";
    hero.root.position.set(c.heroAt[0] + 0.9 * s, c.heroAt[1] + 0.12 * Math.abs(Math.sin(t * 7)), c.heroAt[2] + 0.1); hero.root.rotation.y = 0.3 + 0.5 * Math.cos(t * 2.4);
    hero.set(t, "cheer", he);
    const a = Math.sin(t * 7);
    armW(hero, "r", world(c, new Vec(0.5 + 0.9 * s, 2.0 + 0.3 * a, 0.3)), [1, -0.6, -0.3]); armW(hero, "l", world(c, new Vec(-0.5 + 0.9 * s, 2.0 - 0.3 * a, 0.3)), [-1, -0.6, -0.3]);
    star(t - 0.3);
    return { pose: "cheer", t, expr: he };
  } };
} };

export const LIVE: Record<string, ActDef> = { sign_at_desk, slap_card, raise_trophy, bump_screen, clean_ocean, pump_well, plant_tree, home_cheer };
