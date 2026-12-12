// Afterhour sports acts, part 3 (Nov 28, sportB): athletes PLAY their sport.
// golf_swing (rebuilt), golf_putt, tennis_forehand, tennis_backhand, soccer_dribble, header, hockey_shot, hockey_skate, count_cash (rebuilt).
// Body model: root yaw = hips, rig twist = shoulders (legs counter-twist), hands are placed in a frame that turns with the shoulders
// (relative to the shoulder midpoint), so a swing really turns the whole body. Everything is a pure function of t.
import * as THREE from "three";
import { toonMat, canvasTex } from "../common";
import type { Char, Expr } from "../char";
import {
  cl, sm, mix, seg, wp, rigOf, kf, kl, armW, legsOf, stance, plant, INK, mesh, bx, cyl, paint, blob, dropShadow, aimY,
  ball, spark, trail, racket,
} from "./sports2";
import { exAt, popText, soccerball, clearBall } from "./sports";
import { fatBill, flashTex, flashPlane } from "./daily";
import type { ActDef, ActCtx, ActRun, ActPose } from "./types";

const Vec = THREE.Vector3, PI = Math.PI;
const UP = new Vec(0, 1, 0);
const EUL = new THREE.Euler(0, 0, 0, "YXZ");

const headOf = (h: Char) => rigOf(h).children.find((o) => Math.abs(o.position.y - h.headY) < 0.06 && o.children.length >= 2);
type Post = { yaw: number; tw?: number; lean?: number; legs: [number, number, number, number]; spread?: number; at: [number, number]; hp?: number; hy?: number; ctw?: number; lift?: number };
/** root yaw = hips, rig twist = shoulders, lean = forward bend (about the turned spine), legs counter-twist, feet planted at `at` */
const posture = (h: Char, p: Post) => {
  const rig = rigOf(h), tw = p.tw ?? 0, lean = p.lean ?? 0, L = legsOf(h);
  h.root.rotation.y = p.yaw;
  rig.quaternion.setFromEuler(EUL.set(lean, tw, 0, "YXZ"));
  stance(h, p.legs[0], p.legs[1], p.legs[2], p.legs[3], lean, p.spread ?? 0.12);
  const k = p.ctw ?? 0.85; L.hR.rotation.y = -tw * k; L.hL.rotation.y = -tw * k;
  plant(h, p.at[0], p.at[1]);
  if (p.lift) { h.root.position.y += p.lift; h.root.updateMatrixWorld(true); }
  const hd = headOf(h); if (hd) { hd.rotation.x += p.hp ?? 0; hd.rotation.y += p.hy ?? 0; }
};
const shoulderMid = (h: Char) => { h.root.updateMatrixWorld(true); return wp(h.hand("r").parent!.parent!).add(wp(h.hand("l").parent!.parent!)).multiplyScalar(0.5); };
const bodyPt = (S: THREE.Vector3, psi: number, x: number, y: number, z: number) => new Vec(x, y, z).applyAxisAngle(UP, psi).add(S);
/** head turns back against the body so the face never points further than ~3/4 profile (~0.45 rad) from the camera */
const headYaw = (psi: number, k = 0.55) => cl(cl((1 - k) * psi, -0.45, 0.45) - psi, -1.6, 1.6);
/** ballistic flight with floor bounces, pure function of t (fixed steps) */
const flight = (p0: THREE.Vector3, v0: THREE.Vector3, t: number, r: number, g = 9.8, e = 0.5, fr = 0.985) => {
  const p = p0.clone(), v = v0.clone(); let tt = 0;
  while (tt < t - 1e-9) {
    const hh = Math.min(1 / 240, t - tt); v.y -= g * hh; p.addScaledVector(v, hh);
    if (p.y < r) { p.y = r; v.y = -v.y * e; if (Math.abs(v.y) < 1.0) v.y = 0; v.x *= fr; v.z *= fr; }
    tt += hh;
  }
  return p;
};
const setBallFx = (b: THREE.Object3D, p: THREE.Vector3, t: number, k = 1) => { b.position.copy(p); b.rotation.set(t * 9 * k, 0, t * 4 * k); };

// ================================================================ generic two-handed swing (golf, hockey slap shot)
type SwingCfg = {
  view: string; ry0: number; baseOff: [number, number]; TI: number;
  /** rows: t, yawOff, twist, lean, aR, bR, aL, bL, sway(m along target), headPitch */
  body: number[][];
  /** rows: t, x, y, z  = hands relative to the shoulder midpoint in the shoulder frame */
  hands: number[][];
  /** rows: t, x, y, z  = shaft direction (hands -> head) in the target frame: x = along the target line, y up, z = towards the ball side */
  dir: number[][];
  LEN: number; butt: number; grip: [number, number]; ballR: number;
  prop: (root: THREE.Object3D) => { g: THREE.Group; fit: (len: number) => void };
  dress: (c: ActCtx, T: THREE.Vector3, ZB: THREE.Vector3, ballAt: THREE.Vector3) => { tick(t: number): void; pos(t: number): THREE.Vector3 | null; burstAt: number };
  face: [number, Expr][];
  hitW?: number;
};
const swing = (cfg: SwingCfg): ActDef => ({ pose: "stand", view: cfg.view, build(c: ActCtx): ActRun {
  const { root, hero, heroAt: H } = c;
  const T = new Vec(Math.cos(cfg.ry0), 0, -Math.sin(cfg.ry0)), ZB = new Vec(Math.sin(cfg.ry0), 0, Math.cos(cfg.ry0));
  const base: [number, number] = [H[0] + cfg.baseOff[0], H[2] + cfg.baseOff[1]];
  const pr = cfg.prop(root);
  const apply = (t: number) => {
    const b = kf(t, cfg.body), yaw = cfg.ry0 + b[0], psi = yaw + b[1];
    posture(hero, { yaw, tw: b[1], lean: b[2], legs: [b[3], b[4], b[5], b[6]], at: [base[0] + T.x * b[7], base[1] + T.z * b[7]], hp: b[8], hy: headYaw(psi) });
    return psi;
  };
  const grip = (t: number, psi: number) => { const S = shoulderMid(hero), h = kf(t, cfg.hands); return bodyPt(S, psi, h[0], h[1], h[2]); };
  hero.set(cfg.TI, "stand", "grin"); const psiI = apply(cfg.TI); const GI = grip(cfg.TI, psiI);
  const hy = GI.y - cfg.ballR, off = Math.sqrt(Math.max(0.05, cfg.LEN * cfg.LEN - hy * hy));
  const ballAt = new Vec(GI.x + ZB.x * off, cfg.ballR, GI.z + ZB.z * off);
  const D = cfg.dress(c, T, ZB, ballAt);
  const hitW = cfg.hitW ?? 0.07;
  return { tick(t) {
    const psi = apply(t), G = grip(t, psi);
    const dd = kf(t, cfg.dir), dT = new Vec(dd[0], dd[1], dd[2]).normalize();
    const dW = new Vec().addScaledVector(T, dT.x).addScaledVector(UP, dT.y).addScaledVector(ZB, dT.z).normalize();
    const toBall = ballAt.clone().sub(G).normalize();
    const w = Math.max(Math.exp(-(((t - cfg.TI) / hitW) ** 2)), 1 - seg(t, 0.3, 0.55));
    const d = dW.lerp(toBall, w).normalize();
    pr.fit(cfg.LEN + cfg.butt); pr.g.position.copy(G).addScaledVector(d, -cfg.butt); aimY(pr.g, d);
    armW(hero, "r", G.clone().addScaledVector(d, cfg.grip[0]), [1.0, -0.6, -0.3]);
    armW(hero, "l", G.clone().addScaledVector(d, cfg.grip[1]), [-1.0, -0.6, -0.3]);
    D.tick(t);
    return { pose: "stand", t, expr: exAt(t, cfg.face) } as ActPose;
  } };
} });

const flagPole = (root: THREE.Object3D, at: THREE.Vector3) => {
  const green = mesh(new THREE.CircleGeometry(2.0, 28), toonMat("#46c25a"), at.x, 0.03, at.z, false); green.rotation.x = -PI / 2; root.add(green);
  const hole = mesh(new THREE.CircleGeometry(0.2, 14), toonMat("#1b1b24"), at.x, 0.036, at.z, false); hole.rotation.x = -PI / 2; root.add(hole);
  cyl(root, 0.04, 2.6, "#fafafa", at.x, 1.3, at.z, 0.025);
  const flag = new THREE.Group(); flag.position.set(at.x, 2.4, at.z); root.add(flag);
  const s = new THREE.Shape([new THREE.Vector2(0, 0), new THREE.Vector2(1.0, 0.3), new THREE.Vector2(0, 0.6)]);
  const m = mesh(new THREE.ShapeGeometry(s), new THREE.MeshToonMaterial({ color: "#e53935", side: THREE.DoubleSide, gradientMap: (toonMat("#fff") as THREE.MeshToonMaterial).gradientMap }), 0, 0, 0, false); m.position.y = -0.3; flag.add(m);
  return { flag, hole };
};
const clubProp = (root: THREE.Object3D, headCol: string, headW: number, headD: number) => {
  const g = new THREE.Group(); root.add(g);
  const shaft = mesh(new THREE.CylinderGeometry(0.02, 0.02, 1, 8), toonMat("#c8ccd4"), 0, 0.5, 0); shaft.add(new THREE.Mesh(new THREE.CylinderGeometry(0.04, 0.04, 1.04, 8), INK)); g.add(shaft);
  const grip = mesh(new THREE.CylinderGeometry(0.034, 0.034, 0.34, 10), toonMat("#2a2a32"), 0, 0.15, 0); g.add(grip);
  const head = bx(g, headW, 0.1, headD, headCol, 0, 1.0, 0.02, 0.02);
  return { g, fit: (len: number) => { shaft.scale.y = len; shaft.position.y = len * 0.5; head.position.y = len + 0.02; } };
};

// ---------------------------------------------------------------- golf_swing
const TI_G = 1.25;
const golf_swing: ActDef = swing({
  view: "actc", ry0: 0.86, baseOff: [-0.7, -0.3], TI: TI_G, LEN: 0.95, butt: 0.2, grip: [-0.06, 0.05], ballR: 0.17,
  body: [
    [0, 0, 0, 0.55, 0.35, 0.62, 0.35, 0.62, 0, 0.35], [0.4, 0, 0, 0.55, 0.35, 0.62, 0.35, 0.62, 0, 0.35],
    [0.7, -0.3, -0.4, 0.5, 0.32, 0.58, 0.34, 0.7, -0.03, 0.3], [1.0, -0.55, -0.62, 0.46, 0.3, 0.5, 0.36, 0.82, -0.06, 0.25],
    [1.13, -0.05, -0.5, 0.45, 0.25, 0.42, 0.34, 0.8, 0, 0.3], [TI_G, 0.3, -0.2, 0.42, 0.2, 0.35, 0.3, 0.75, 0.05, 0.3],
    [1.5, 0.5, 0.2, 0.22, 0.08, 0.15, 0.25, 0.95, 0.08, 0.05], [1.85, 0.45, 0.3, 0.05, 0.03, 0.05, 0.2, 1.05, 0.1, -0.05], [3.2, 0.45, 0.3, 0.05, 0.03, 0.05, 0.2, 1.05, 0.1, -0.05],
  ],
  hands: [
    [0, 0, -0.5, 0.3], [0.4, 0, -0.5, 0.3], [0.6, -0.12, -0.42, 0.32], [0.8, -0.3, -0.05, 0.25], [1.0, -0.18, 0.24, 0.0],
    [1.13, -0.02, -0.14, 0.12], [TI_G, 0.04, -0.52, 0.3], [1.4, 0.2, -0.3, 0.38], [1.6, 0.32, 0.0, 0.2], [1.85, 0.3, 0.26, -0.05], [3.2, 0.3, 0.26, -0.05],
  ],
  dir: [
    [0, 0, -0.8, 0.55], [0.4, 0, -0.8, 0.55], [0.6, -0.95, -0.2, 0.2], [0.75, -0.9, 0.35, 0.15], [0.87, -0.3, 0.9, 0.1], [1.0, 0.85, 0.2, 0.25],
    [1.08, 0.55, -0.55, 0.35], [1.18, 0.2, -0.85, 0.45], [TI_G, 0, -0.85, 0.5], [1.32, 0.35, -0.85, 0.35], [1.45, 0.95, -0.1, 0.3],
    [1.6, 0.5, 0.8, 0.1], [1.75, -0.4, 0.5, -0.7], [1.9, 0.1, 0.75, -0.5], [3.2, 0.1, 0.75, -0.5],
  ],
  face: [[0, "focus"], [0.8, "effort"], [TI_G - 0.1, "shout"], [TI_G + 0.3, "grin"], [TI_G + 0.9, "laugh"]],
  prop: (root) => clubProp(root, "#3a3f4a", 0.22, 0.1),
  dress(c, T, _ZB, ballAt) {
    const { root, heroAt: H } = c;
    const flagAt = new Vec(H[0] + 1.7, 0, H[2] - 4.6);
    const { flag } = flagPole(root, flagAt);
    const tee = mesh(new THREE.CylinderGeometry(0.012, 0.03, 0.12, 8), toonMat("#f4d27a"), ballAt.x, 0.06, ballAt.z, false); root.add(tee);
    const bl = ball(0.13, "#ffffff", 0.024), sh = blob(root); root.add(bl);
    const trl = trail(root, 10, 0.07), burst = spark(root);
    const fv = new Vec(flagAt.x - ballAt.x, 0, flagAt.z - ballAt.z).multiplyScalar(1 / 0.95), vy0 = 7.6, G = 16;
    const popG = popText(root, "NICE SHOT!", [H[0] + 0.5, 3.6, H[2] - 1.2], 1.7);
    const pos = (t: number): THREE.Vector3 | null => {
      if (t < TI_G) return ballAt.clone().setY(0.2);
      const a = Math.min(t - TI_G, 0.95), y = 0.2 + vy0 * a - 0.5 * G * a * a;
      return t > TI_G + 0.93 ? null : new Vec(ballAt.x + fv.x * a, Math.max(0.1, y), ballAt.z + fv.z * a);
    };
    void T;
    return { burstAt: TI_G, pos, tick(t) {
      const p = pos(t); bl.visible = !!p; if (p) { setBallFx(bl, p, t, 1.3); dropShadow(sh, p, 0.1); sh.visible = p.y < 0.5 && t < TI_G + 0.05; }
      tee.visible = t < TI_G + 0.02;
      trl((tt) => (tt >= TI_G ? pos(tt) : null), t, 0.05);
      flag.rotation.y = Math.sin(t * 6) * 0.25;
      burst(TI_G, t, ballAt.clone().add(new Vec(0, 0.15, 0)), 0.7); popG(TI_G + 0.45, t);
    } };
  },
});

// ---------------------------------------------------------------- golf_putt
const TI_P = 1.15;
const golf_putt: ActDef = swing({
  view: "actc", ry0: 1.0, baseOff: [-1.0, -0.1], TI: TI_P, LEN: 0.8, butt: 0.15, grip: [-0.05, 0.05], ballR: 0.075, hitW: 0.05,
  body: [
    [0, 0, 0, 0.66, 0.22, 0.42, 0.22, 0.42, 0, 0.5], [0.45, 0, 0, 0.66, 0.22, 0.42, 0.22, 0.42, 0, 0.5],
    [0.85, -0.04, -0.2, 0.66, 0.22, 0.42, 0.22, 0.42, 0, 0.5], [TI_P, 0.02, 0.04, 0.66, 0.22, 0.42, 0.22, 0.42, 0.01, 0.5],
    [1.45, 0.06, 0.18, 0.64, 0.22, 0.42, 0.22, 0.42, 0.02, 0.45], [1.9, 0.0, 0.0, 0.55, 0.15, 0.3, 0.15, 0.3, 0, 0.1],
    [2.4, 0.05, 0.1, 0.25, 0.08, 0.12, 0.08, 0.12, 0, -0.1], [3.2, 0.05, 0.1, 0.22, 0.08, 0.12, 0.08, 0.12, 0, -0.1],
  ],
  hands: [
    [0, 0, -0.46, 0.22], [0.45, 0, -0.46, 0.22], [0.85, -0.2, -0.46, 0.2], [TI_P, 0.0, -0.46, 0.22], [1.45, 0.2, -0.46, 0.2], [1.9, 0.12, -0.46, 0.22], [2.4, 0.12, -0.46, 0.22], [3.2, 0.12, -0.46, 0.22],
  ],
  dir: [
    [0, 0, -0.85, 0.5], [0.45, 0, -0.85, 0.5], [0.85, -0.4, -0.85, 0.35], [TI_P, 0, -0.85, 0.5], [1.45, 0.45, -0.85, 0.3], [1.9, 0.1, -0.9, 0.4], [3.2, 0.1, -0.9, 0.4],
  ],
  face: [[0, "focus"], [0.6, "effort"], [TI_P + 0.2, "focus"], [2.35, "shout"], [2.6, "laugh"]],
  prop: (root) => clubProp(root, "#2f333c", 0.3, 0.09),
  dress(c, T, _ZB, ballAt) {
    const { root, hero, heroAt: H } = c;
    const holeAt = ballAt.clone().addScaledVector(T, 1.7); holeAt.y = 0;
    flagPole(root, holeAt);
    const bl = ball(0.075, "#ffffff", 0.02), sh = blob(root); root.add(bl);
    const burst = spark(root), popP = popText(root, "NICE PUTT!", [H[0] + 0.4, 3.3, H[2] - 1.4], 1.7);
    const TR = 1.0;   // roll time to the hole
    const pos = (t: number): THREE.Vector3 | null => {
      if (t < TI_P) return ballAt.clone();
      const a = t - TI_P; if (a < TR) { const k = 1 - (1 - a / TR) ** 1.6; return new Vec(mix(ballAt.x, holeAt.x, k), ballAt.y, mix(ballAt.z, holeAt.z, k)); }
      const d = a - TR; if (d > 0.22) return null; return new Vec(holeAt.x, ballAt.y - 0.6 * (d / 0.22), holeAt.z);
    };
    return { burstAt: TI_P, pos, tick(t) {
      const p = pos(t); bl.visible = !!p; if (p) { setBallFx(bl, p, t, 0.6); dropShadow(sh, p, 0.06); sh.visible = p.y > 0.05; }
      burst(TI_P, t, ballAt.clone().add(new Vec(0, 0.1, 0)), 0.4); popP(TI_P + TR + 0.2, t);
      // after the ball drops: the trail arm shoots up in a fist pump
      const f = seg(t, TI_P + TR + 0.15, TI_P + TR + 0.5);
      if (f > 0) { const S = shoulderMid(hero); armW(hero, "l", S.clone().add(new Vec(-0.2, 0.55 * f - 0.4 * (1 - f), 0.25)), [-1, -0.4, -0.3]); }
    } };
  },
});

// ================================================================ tennis forehand / backhand
const tennisStroke = (back: boolean): ActDef => ({ pose: "stand", view: "act", build(c: ActCtx): ActRun {
  const { root, hero, heroAt: H } = c;
  const m = back ? -1 : 1, two = back, xs = back ? 0.7 : 1, RY = m * 0.93, TC = 1.05;
  const N = new Vec(Math.cos(RY) * m, 0, -Math.sin(RY) * m);   // towards the net (and the far court)
  const P = new Vec(-N.z, 0, N.x);                              // across the court
  const base: [number, number] = [H[0] + 0.7, H[2] + 0.2];
  const bpt = new Vec(base[0], 0, base[1]);
  // net across, ~2.2 m out
  const NETD = 2.3, NW = 4.6, net = new THREE.Group(); net.name = "tennis net"; net.position.copy(bpt).addScaledVector(N, NETD); net.rotation.y = Math.atan2(-P.z, P.x); root.add(net);
  for (const s of [-1, 1]) cyl(net, 0.05, 1.1, "#2a2a32", s * NW / 2, 0.55, 0, 0.015);
  const nt = canvasTex(128, 32, (x) => { x.clearRect(0, 0, 128, 32); x.strokeStyle = "#f2f2f2"; x.lineWidth = 2; for (let i = 0; i <= 32; i++) { x.beginPath(); x.moveTo(i * 4, 0); x.lineTo(i * 4, 32); x.stroke(); } for (let j = 0; j <= 8; j++) { x.beginPath(); x.moveTo(0, j * 4); x.lineTo(128, j * 4); x.stroke(); } });
  const nm = new THREE.Mesh(new THREE.PlaneGeometry(NW, 0.95), new THREE.MeshBasicMaterial({ map: nt, transparent: true, alphaTest: 0.3, side: THREE.DoubleSide, toneMapped: false })); nm.position.y = 0.55; net.add(nm);
  bx(net, NW, 0.09, 0.03, "#fafafa", 0, 1.05, 0, 0.012);
  const rk = racket(); root.add(rk);
  const bl = ball(0.15, "#d4f23a", 0.024), sh = blob(root); root.add(bl);
  const burst = spark(root), trl = trail(root, 12, 0.085, "#f4ffa0");
  const popT = popText(root, back ? "BACKHAND!" : "FOREHAND!", [H[0] + 1.0, 3.0, H[2] - 1.2], 1.3);
  // body keys: t, yawOff(from RY), twist, lean, aR,bR,aL,bL (R = net-side leg for the forehand), sway, headPitch
  const f = (o: number) => m * o;
  const frontR = !back;   // which leg steps to the net
  const leg = (front: number[], rear: number[]): number[] => (frontR ? [...front, ...rear] : [...rear, ...front]);
  const BODY = [
    [0, ...[0, 0, 0.15], ...leg([0.3, 0.6], [0.3, 0.6]), 0, 0.1], [0.4, ...[f(-0.5), f(-0.45), 0.2], ...leg([0.2, 0.5], [0.3, 0.9]), -0.04, 0.1],
    [0.7, ...[f(-0.62), f(-0.35), 0.22], ...leg([0.35, 0.7], [0.25, 0.95]), -0.06, 0.15], [TC - 0.12, ...[f(-0.15), f(-0.2), 0.2], ...leg([0.55, 0.8], [0.0, 0.6]), 0.0, 0.1],
    [TC, ...[f(0.15), f(0.0), 0.15], ...leg([0.5, 0.7], [-0.05, 0.5]), 0.05, 0.05], [1.35, ...[f(0.35), f(0.2), 0.05], ...leg([0.3, 0.4], [0.0, 0.7]), 0.08, 0],
    [1.8, ...[f(0.4), f(0.2), 0.05], ...leg([0.2, 0.3], [0.0, 0.7]), 0.08, 0], [2.4, ...[f(0.2), f(0.1), 0.12], ...leg([0.25, 0.5], [0.15, 0.5]), 0.03, 0.05], [3.2, ...[0, 0, 0.15], ...leg([0.3, 0.6], [0.3, 0.6]), 0, 0.1],
  ];
  // racket hand (in the shoulder frame) and racket direction (hand -> head, shoulder frame); forehand numbers, mirrored for the backhand
  const HAND = [
    [0, -0.15, -0.3, 0.35], [0.4, -0.45, -0.35, 0.05], [0.75, -0.42, -0.4, 0.12], [TC, 0.1, -0.35, 0.45], [1.3, 0.3, 0.12, 0.12], [1.55, 0.45, -0.45, 0.25], [1.8, -0.1, -0.5, 0.35], [2.1, 0.5, -0.42, 0.2], [2.4, 0.0, -0.4, 0.3], [2.8, -0.15, -0.3, 0.35], [3.2, -0.15, -0.3, 0.35],
  ];
  const DIR = [
    [0, 0.25, 0.85, 0.45], [0.4, -0.2, 0.8, -0.55], [0.75, -0.35, -0.1, -0.9], [TC - 0.1, 0.4, 0.1, -0.3], [TC, 0.95, 0.2, 0.25], [1.25, 0.8, 0.5, 0.1], [1.45, -0.1, 0.5, -0.85], [1.8, -0.2, 0.4, -0.9], [2.4, 0.1, 0.8, 0.3], [3.2, 0.25, 0.85, 0.45],
  ];
  const OFF = [
    [0, 0.12, -0.3, 0.35], [0.4, 0.4, -0.05, 0.4], [TC, 0.1, -0.15, 0.3], [1.5, 0.12, -0.12, 0.28], [1.85, 0.45, -0.45, 0.3], [2.2, 0.05, -0.5, 0.3], [2.5, 0.45, -0.45, 0.3], [2.8, 0.12, -0.3, 0.35], [3.2, 0.12, -0.3, 0.35],
  ];
  const body = (t: number) => {
    const b = kf(t, BODY), yaw = RY + b[0], psi = yaw + b[1];
    posture(hero, { yaw, tw: b[1], lean: b[2], legs: [b[3], b[4], b[5], b[6]], at: [base[0] + N.x * b[7], base[1] + N.z * b[7]], hp: b[8], hy: headYaw(psi, 0.6), spread: 0.16 });
    return psi;
  };
  const racketAt = (t: number, psi: number) => {
    const S = shoulderMid(hero), h = kf(t, HAND), d = kf(t, DIR);
    const hw = bodyPt(S, psi, m * h[0] * xs, h[1], h[2]);
    const dir = new Vec(m * d[0], d[1], d[2]).normalize().applyAxisAngle(UP, psi);
    return { hw, dir, S };
  };
  hero.set(TC, "stand", "grin"); const psiC = body(TC); const rc = racketAt(TC, psiC);
  const Pc = rc.hw.clone().addScaledVector(rc.dir, 0.62);
  // ball: from the far court (cross-court), one bounce, to the racket; then over the net into the far court
  const P0 = Pc.clone().addScaledVector(N, 6.0).addScaledVector(P, back ? -2.2 : 2.2); P0.y = 1.5;
  const Tb = 0.55, Tr = TC;   // bounce time, contact time
  const Pb = new Vec(mix(P0.x, Pc.x, 0.62), 0.15, mix(P0.z, Pc.z, 0.62));
  const G = 9.8;
  const vy1 = (0.15 - P0.y + 0.5 * G * Tb * Tb) / Tb, a2 = Tr - Tb, vy2 = (Pc.y - 0.15 + 0.5 * G * a2 * a2) / a2;
  const Lp = bpt.clone().addScaledVector(N, 6.8).addScaledVector(P, back ? 0.8 : -0.8); Lp.y = 0.12;
  const TL = 0.75, vh = new Vec(Lp.x - Pc.x, 0, Lp.z - Pc.z).multiplyScalar(1 / TL), vyo = (0.12 - Pc.y + 0.5 * G * TL * TL) / TL;
  const ballPos = (t: number): THREE.Vector3 => {
    if (t < Tb) { const k = t / Tb; return new Vec(mix(P0.x, Pb.x, k), P0.y + vy1 * t - 0.5 * G * t * t, mix(P0.z, Pb.z, k)); }
    if (t < Tr) { const a = t - Tb, k = a / a2; return new Vec(mix(Pb.x, Pc.x, k), 0.15 + vy2 * a - 0.5 * G * a * a, mix(Pb.z, Pc.z, k)); }
    const a = t - Tr;
    if (a < TL) return new Vec(Pc.x + vh.x * a, Pc.y + vyo * a - 0.5 * G * a * a, Pc.z + vh.z * a);
    const b = a - TL; return new Vec(Lp.x + vh.x * 0.5 * b, Math.max(0.12, 0.12 + 2.4 * b - 5 * b * b), Lp.z + vh.z * 0.5 * b);
  };
  return { tick(t) {
    const psi = body(t), R = racketAt(t, psi);
    rk.position.copy(R.hw).addScaledVector(R.dir, -0.12); aimY(rk, R.dir);
    armW(hero, "l", R.hw, [-1.3, 0.2, -0.7]);
    if (two) armW(hero, "r", R.hw.clone().addScaledVector(R.dir, 0.17), [1.3, 0.2, -0.7]);
    else { const o = kf(t, OFF), S = R.S; armW(hero, "r", bodyPt(S, psi, o[0], o[1], o[2]), [1, -0.4, -0.3]); }
    const p = ballPos(t); setBallFx(bl, p, t, 1.2); dropShadow(sh, p, 0.1);
    trl((tt) => (tt >= Tr - 0.05 ? ballPos(tt) : null), t, 0.025);
    burst(Tr, t, Pc, 0.8); popT(Tr + 0.5, t);
    return { pose: "stand", t, expr: exAt(t, [[0, "focus"], [0.5, "effort"], [Tr - 0.05, "shout"], [Tr + 0.3, "smug"], [Tr + 1.1, "grin"]]) } as ActPose;
  } };
} });

// ================================================================ soccer_dribble: jog with the ball at the feet, a touch every step
const soccer_dribble: ActDef = { pose: "run", view: "act", build(c: ActCtx): ActRun {
  const { root, hero, heroAt: H } = c;
  clearBall(c);
  const RY = 0.9, f = new Vec(Math.sin(RY), 0, Math.cos(RY)), V = 1.15, SP = 0.62;   // heading, speed, run-cycle speed factor
  const start = new Vec(H[0] - 1.3, H[1], H[2] - 1.0);
  const bl = soccerball(0.2), sh = blob(root); root.add(bl.g);
  const cones: THREE.Mesh[] = [];
  for (let i = 0; i < 3; i++) { const m = mesh(new THREE.ConeGeometry(0.16, 0.4, 12), toonMat("#ff8a1a"), start.x + f.x * (1.9 + i * 1.3) + 0.55 * f.z * (i % 2 ? 1 : -1) * 0, 0.2, start.z + f.z * (1.9 + i * 1.3) - 0.5, true); root.add(m); cones.push(m); }
  const PER = Math.PI / (11 * SP);   // time between touches (the legs swap each half cycle)
  const heroAtT = (t: number) => start.clone().addScaledVector(f, V * t);
  return { tick(t) {
    hero.root.rotation.y = RY; hero.root.position.copy(heroAtT(t));
    const ph = (((t / PER) % 1) + 1) % 1, k = Math.sin(PI * ph);
    const gap = 0.5 + 0.28 * k, side = 0.12 * (Math.floor(t / PER) % 2 ? 1 : -1) * (1 - ph);
    const p = heroAtT(t).addScaledVector(f, gap + 0.35).add(new Vec(f.z, 0, -f.x).multiplyScalar(side)); p.y = 0.2;
    bl.g.position.copy(p); bl.spin.rotation.x = -(V * t + 2 * k * t) / 0.2; dropShadow(sh, p, 0.18);
    return { pose: "run", t: t * SP, expr: exAt(t, [[0, "focus"], [0.8, "grin"], [2.0, "laugh"]]) } as ActPose;
  } };
} };

// ================================================================ header: jump, neck snap, the ball flies off the forehead
const header: ActDef = { pose: "stand", view: "act", build(c: ActCtx): ActRun {
  const { root, hero, heroAt: H } = c;
  clearBall(c);
  const RY = 0.55, TC = 0.95, base: [number, number] = [H[0] + 0.45, H[2] + 0.1];
  const fw = new Vec(Math.sin(RY), 0, Math.cos(RY));
  const bl = soccerball(0.2), sh = blob(root); root.add(bl.g);
  const burst = spark(root), trl = trail(root, 10, 0.12, "#ffffff"), popH = popText(root, "WHAT A HEADER!", [H[0] + 0.9, 3.4, H[2] - 1.0], 1.6);
  const BODY = [   // t, yawOff, twist, lean, aR,bR,aL,bL, lift, headPitch
    [0, 0, 0, 0.05, 0.1, 0.25, 0.1, 0.25, 0, 0], [0.3, -0.1, -0.1, 0.0, 0.5, 1.0, 0.5, 1.0, 0, 0], [0.55, -0.15, -0.15, -0.1, 0.7, 1.3, 0.7, 1.3, 0, -0.1],
    [0.7, -0.1, -0.2, -0.3, 0.2, 0.6, 0.2, 0.5, 0.35, -0.3], [0.88, 0, -0.1, -0.35, 0.4, 0.9, 0.4, 0.9, 0.62, -0.25], [TC, 0.05, 0.05, 0.25, 0.5, 1.0, 0.5, 1.0, 0.6, 0.35],
    [1.15, 0.0, 0.0, 0.3, 0.55, 1.0, 0.45, 0.9, 0.4, 0.3], [1.35, 0.0, 0.0, 0.2, 0.6, 1.2, 0.6, 1.2, 0.0, 0.1], [1.7, 0.0, 0.0, 0.05, 0.1, 0.25, 0.1, 0.25, 0, 0], [3.2, 0.0, 0.0, 0.05, 0.1, 0.25, 0.1, 0.25, 0, 0],
  ];
  const lift = (t: number) => { const w = cl((t - 0.62) / 0.72); return w > 0 && w < 1 ? 0.62 * 4 * w * (1 - w) : 0; };
  const body = (t: number) => {
    const b = kf(t, BODY), yaw = RY + b[0], psi = yaw + b[1];
    posture(hero, { yaw, tw: b[1], lean: b[2], legs: [b[3], b[4], b[5], b[6]], at: base, hp: b[8], hy: headYaw(psi, 0.4), spread: 0.14, lift: lift(t) });
    return psi;
  };
  hero.set(TC, "stand", "shout"); const psiC = body(TC);
  const hc = wp(headOf(hero)!), Pc = hc.clone().addScaledVector(fw, 0.6).add(new Vec(0, 0.05, 0));
  const P0 = Pc.clone().add(new Vec(2.6, 1.9, -2.0)), G = 9.8;
  const v0 = new Vec((Pc.x - P0.x) / TC, (Pc.y - P0.y + 0.5 * G * TC * TC) / TC, (Pc.z - P0.z) / TC);
  const vOut = new Vec(2.4, 1.2, -2.6);
  const pos = (t: number): THREE.Vector3 => (t < TC ? flight(P0, v0, t, 0.2) : flight(Pc, vOut, t - TC, 0.2, 9.8, 0.55, 0.97));
  return { tick(t) {
    const psi = body(t), S = shoulderMid(hero);
    // arms: back for the jump, out for balance in the air, down after
    const up = seg(t, 0.2, 0.6) * (1 - seg(t, 1.0, 1.4));
    const air = seg(t, 0.6, 0.85) * (1 - seg(t, 1.1, 1.35));
    armW(hero, "r", bodyPt(S, psi, 0.35 + 0.35 * air, -0.45 + 0.35 * air - 0.1 * up, -0.2 - 0.25 * up + 0.15 * air), [1.2, -0.5, -0.4]);
    armW(hero, "l", bodyPt(S, psi, -0.35 - 0.35 * air, -0.45 + 0.35 * air - 0.1 * up, -0.2 - 0.25 * up + 0.15 * air), [-1.2, -0.5, -0.4]);
    const p = pos(t); setBallFx(bl.g, p, t, 0.8); dropShadow(sh, p, 0.18);
    trl((tt) => (tt >= TC - 0.04 ? pos(tt) : null), t, 0.03);
    burst(TC, t, Pc, 1.0); popH(TC + 0.5, t);
    return { pose: "stand", t, expr: exAt(t, [[0, "focus"], [0.55, "effort"], [TC - 0.08, "shout"], [TC + 0.35, "grin"], [TC + 0.9, "laugh"]]) } as ActPose;
  } };
} };

// ================================================================ hockey
const stickProp = (root: THREE.Object3D) => {
  const g = new THREE.Group(); root.add(g);
  const shaft = mesh(new THREE.BoxGeometry(0.04, 1, 0.05), toonMat("#c8a060"), 0, 0.5, 0); shaft.add(new THREE.Mesh(new THREE.BoxGeometry(0.075, 1.04, 0.085), INK)); g.add(shaft);
  const tape = mesh(new THREE.BoxGeometry(0.047, 0.28, 0.057), toonMat("#f4f7fb"), 0, 0.14, 0, false); g.add(tape);
  const blade = bx(g, 0.04, 0.09, 0.34, "#2a2a32", 0, 1.0, 0.13, 0.015);
  return { g, fit: (len: number) => { shaft.scale.y = len; shaft.position.y = len * 0.5; blade.position.y = len; } };
};
const hockeyGoal = (root: THREE.Object3D, at: THREE.Vector3, facing: number) => {
  const g = new THREE.Group(); g.position.copy(at); g.rotation.y = facing; root.add(g);
  const W = 2.1, Ht = 1.3, D = 0.9, red = "#d6283a";
  for (const s of [-1, 1]) { cyl(g, 0.05, Ht, red, s * W / 2, Ht / 2, 0, 0.015); cyl(g, 0.04, Ht - 0.2, red, s * W / 2, (Ht - 0.2) / 2, -D, 0.012); }
  const bar = mesh(new THREE.CylinderGeometry(0.05, 0.05, W, 10), toonMat(red), 0, Ht, 0); bar.rotation.z = PI / 2; bar.add(new THREE.Mesh(new THREE.CylinderGeometry(0.07, 0.07, W + 0.03, 10), INK)); g.add(bar);
  const nt = canvasTex(128, 128, (x) => { x.clearRect(0, 0, 128, 128); x.strokeStyle = "#ffffff"; x.lineWidth = 4; for (let i = 0; i <= 8; i++) { x.beginPath(); x.moveTo(i * 16, 0); x.lineTo(i * 16, 128); x.stroke(); x.beginPath(); x.moveTo(0, i * 16); x.lineTo(128, i * 16); x.stroke(); } });
  const nm = () => new THREE.MeshBasicMaterial({ map: nt, transparent: true, alphaTest: 0.3, side: THREE.DoubleSide, toneMapped: false });
  const back = new THREE.Mesh(new THREE.PlaneGeometry(W, Ht - 0.2), nm()); back.position.set(0, (Ht - 0.2) / 2, -D); g.add(back);
  const top = new THREE.Mesh(new THREE.PlaneGeometry(W, D), nm()); top.rotation.x = -PI / 2; top.position.set(0, Ht - 0.1, -D / 2); g.add(top);
  for (const s of [-1, 1]) { const sd = new THREE.Mesh(new THREE.PlaneGeometry(D, Ht - 0.1), nm()); sd.rotation.y = PI / 2; sd.position.set(s * W / 2, (Ht - 0.1) / 2, -D / 2); g.add(sd); }
  return { g, back };
};
const puckMesh = () => { const g = new THREE.Group(); const m = mesh(new THREE.CylinderGeometry(0.13, 0.13, 0.07, 18), toonMat("#1b1b24")); m.add(new THREE.Mesh(new THREE.CylinderGeometry(0.15, 0.15, 0.09, 18), INK)); g.add(m); return g; };
const TI_H = 1.15;
const hockey_shot: ActDef = swing({
  view: "actc", ry0: 0.8, baseOff: [-0.5, 0.0], TI: TI_H, LEN: 1.0, butt: 0.3, grip: [-0.22, 0.14], ballR: 0.05,
  body: [
    [0, 0, 0, 0.4, 0.3, 0.6, 0.3, 0.6, 0, 0.3], [0.35, 0, 0, 0.4, 0.3, 0.6, 0.3, 0.6, 0, 0.3],
    [0.7, -0.25, -0.4, 0.3, 0.25, 0.55, 0.3, 0.8, -0.03, 0.2], [0.92, -0.45, -0.55, 0.28, 0.22, 0.5, 0.32, 0.9, -0.06, 0.15],
    [1.05, -0.1, -0.4, 0.4, 0.3, 0.6, 0.32, 0.8, 0.0, 0.3], [TI_H, 0.25, -0.15, 0.45, 0.3, 0.55, 0.3, 0.75, 0.05, 0.35],
    [1.4, 0.45, 0.2, 0.2, 0.15, 0.3, 0.25, 0.85, 0.08, 0.05], [1.8, 0.5, 0.3, 0.1, 0.1, 0.2, 0.2, 0.9, 0.1, 0], [3.2, 0.5, 0.3, 0.1, 0.1, 0.2, 0.2, 0.9, 0.1, 0],
  ],
  hands: [
    [0, 0.0, -0.45, 0.32], [0.35, 0, -0.45, 0.32], [0.6, -0.12, -0.2, 0.2], [0.78, -0.25, 0.15, 0.1], [0.92, -0.22, 0.28, 0.0],
    [1.05, -0.05, -0.15, 0.15], [TI_H, 0.05, -0.5, 0.3], [1.3, 0.2, -0.35, 0.38], [1.5, 0.32, -0.1, 0.3], [1.8, 0.35, 0.1, 0.2], [3.2, 0.35, 0.1, 0.2],
  ],
  dir: [
    [0, 0, -0.9, 0.45], [0.35, 0, -0.9, 0.45], [0.55, -0.9, -0.2, 0.25], [0.75, -0.9, 0.4, 0.1], [0.92, -0.4, 0.9, 0.05],
    [1.0, 0.1, 0.9, 0.2], [1.07, 0.2, 0.0, 0.4], [TI_H, 0.05, -0.9, 0.4], [1.3, 0.6, -0.5, 0.25], [1.5, 0.8, 0.3, 0.15], [1.8, 0.7, 0.55, 0.1], [3.2, 0.7, 0.55, 0.1],
  ],
  face: [[0, "focus"], [0.6, "effort"], [TI_H - 0.12, "shout"], [TI_H + 0.35, "grin"], [TI_H + 1.0, "laugh"]],
  prop: stickProp, hitW: 0.06,
  dress(c, T, _ZB, ballAt) {
    const { root, hero, heroAt: H } = c;
    // the set's own loose puck and stick are in the way: hide those near the hero
    const GL = ballAt.clone().addScaledVector(T, 1.9); GL.y = 0;
    const goal = hockeyGoal(root, GL, Math.atan2(-T.x, -T.z));
    const pk = puckMesh(); root.add(pk); const sh = blob(root);
    const burst = spark(root), trl = trail(root, 8, 0.06, "#cfe6ff"), popG = popText(root, "GOAL!", [H[0] + 0.3, 3.3, H[2] - 1.5], 1.4);
    const dist = ballAt.distanceTo(new Vec(GL.x, 0.05, GL.z)), TF = 0.45;
    const pos = (t: number): THREE.Vector3 => {
      if (t < TI_H) return ballAt.clone().setY(0.05);
      const a = t - TI_H, k = Math.min(1, a / TF); return new Vec(mix(ballAt.x, GL.x, k), 0.05 + 0.12 * Math.sin(PI * k), mix(ballAt.z, GL.z, k));
    };
    void dist; void hero;
    return { burstAt: TI_H, pos, tick(t) {
      const p = pos(t); pk.position.copy(p); pk.rotation.y = t * 22; sh.visible = false;
      trl((tt) => (tt >= TI_H && tt < TI_H + TF + 0.02 ? pos(tt) : null), t, 0.025);
      goal.back.position.z = -0.9 - 0.18 * Math.exp(-Math.max(0, t - TI_H - TF) * 6) * (t > TI_H + TF ? 1 : 0);
      pk.visible = t < TI_H + TF + 0.04;
      burst(TI_H, t, ballAt.clone().add(new Vec(0, 0.15, 0)), 0.5); popG(TI_H + TF + 0.1, t);
    } };
  },
});

/** skater: crouched stride, one leg glides while the other pushes out behind, stick handling the puck side to side at the blade */
const hockey_skate: ActDef = { pose: "stand", view: "act", build(c: ActCtx): ActRun {
  const { root, hero, heroAt: H } = c;
  const RY = 0.85, f = new Vec(Math.sin(RY), 0, Math.cos(RY)), side = new Vec(f.z, 0, -f.x), V = 0.8;
  const start = new Vec(H[0] - 0.4, H[1], H[2] - 0.9);
  const st = stickProp(root), pk = puckMesh(); root.add(pk); const sh = blob(root);
  const spray = trail(root, 6, 0.08, "#ffffff");
  const PERIOD = 1.0;   // one full stride pair
  const pos = (t: number) => start.clone().addScaledVector(f, V * t);
  const leg = (ph: number): [number, number, number] => {   // push (0..0.5) then recover (0.5..1): thigh a, knee b, spread
    const u = ph % 1;
    if (u < 0.5) { const k = sm(u / 0.5); return [mix(0.5, -0.25, k), mix(0.95, 0.15, k), mix(0.1, 0.55, k)]; }
    const k = sm((u - 0.5) / 0.5); return [mix(-0.25, 0.5, k), mix(0.15, 0.95, k), mix(0.55, 0.1, k)];
  };
  return { tick(t) {
    const ph = t / PERIOD, A = leg(ph), B = leg(ph + 0.5);
    const p = pos(t);
    const sway = Math.sin(2 * PI * ph);   // weight shifts onto the gliding leg
    hero.root.rotation.y = RY + 0.08 * sway;
    const rig = rigOf(hero); rig.quaternion.setFromEuler(EUL.set(0.42, 0.14 * sway, -0.05 * sway, "YXZ"));
    const L = legsOf(hero);
    stance(hero, A[0], A[1], B[0], B[1], 0.42, 0.1);
    L.hR.rotation.z = A[2]; L.hL.rotation.z = -B[2];
    plant(hero, p.x, p.z);
    const S = shoulderMid(hero), psi = RY + 0.08 * sway + 0.14 * sway;
    const hd = headOf(hero); if (hd) { hd.rotation.x += -0.2; hd.rotation.y += -0.35; }
    // stick: both hands low at the side, blade out ahead; the puck slides left-right along the blade
    const G = bodyPt(S, psi, 0.3, -0.5, 0.3), hs = Math.sin(t * 7.5);
    const d = new Vec(0.2, -0.7, 0.55).applyAxisAngle(UP, psi).normalize();
    st.fit(1.15); st.g.position.copy(G).addScaledVector(d, -0.3); aimY(st.g, d);
    armW(hero, "r", G.clone().addScaledVector(d, -0.18), [1, -0.6, -0.3]); armW(hero, "l", G.clone().addScaledVector(d, 0.1), [-1, -0.6, -0.3]);
    const bladeAt = G.clone().addScaledVector(d, 0.85);
    const pp = new Vec(bladeAt.x, 0.05, bladeAt.z).addScaledVector(new Vec(Math.sin(psi + 0.1), 0, Math.cos(psi + 0.1)), 0.25).addScaledVector(side, 0.22 * hs);
    pk.position.copy(pp); pk.rotation.y = t * 3;
    // stick blade rocks with the puck
    spray((tt) => { const q = pos(tt); return new Vec(q.x - f.x * 0.1, 0.1, q.z - f.z * 0.1).addScaledVector(side, ((Math.floor(tt * 2) % 2) ? 0.15 : -0.15)); }, t, 0.05);
    void sh;
    return { pose: "stand", t, expr: exAt(t, [[0, "focus"], [0.9, "effort"], [1.8, "grin"], [2.4, "laugh"]]) } as ActPose;
  } };
} };

// ================================================================ count_cash: the right hand peels bills off a stack in the left hand, one by one, onto a growing pile on the table
const count_cash: ActDef = { pose: "stand", view: "actsing", build(c: ActCtx): ActRun {
  const { root, hero, heroAt: H } = c;
  const G = new THREE.Group(); root.add(G);
  const NB = 12, T0 = 0.35, PER = 0.21, BW = 0.4, LT = 0.03, TLT = 0.3;
  const RYc = 0.12;
  hero.set(0, "stand", "focus"); posture(hero, { yaw: RYc, lean: 0.1, legs: [0.1, 0.25, 0.1, 0.25], at: [H[0], H[2]], hy: 0, hp: 0.15 });
  const S0 = shoulderMid(hero);
  const tableY = S0.y - 0.62;
  // desk in front of the hero
  const rigPt = (x: number, y: number, z: number) => bodyPt(S0, RYc, x, y, z);
  const dk = rigPt(0.1, 0, 0.62); dk.y = tableY - 0.04;
  bx(G, 1.7, 0.08, 0.9, "#a9743f", dk.x, dk.y, dk.z, 0.02);
  for (const sx of [-0.75, 0.75]) bx(G, 0.08, tableY - 0.04, 0.08, "#7b522b", dk.x + sx, (tableY - 0.04) / 2 + 0.01, dk.z + 0.32, 0.015);
  G.traverse((o) => { o.userData.noOcc = true; });      // Dec 11 (oprah 0, cloud 48717244822: "BoxGeometry" 10% still counted: bx() adds an INK outline mesh as a CHILD of the box, children.forEach missed it): the whole desk incl. its outlines. Dec 10 (taylor 13: "BoxGeometry" 16% of the frame): the counting desk is the act's own work surface in front of him (waist high, never over his face: subject_occluded still judges his head + chest), not a blocker
  const pile = rigPt(0.42, 0, 0.58); pile.y = tableY + 0.008;
  const stk = new THREE.Group(); G.add(stk);
  const layers: THREE.Mesh[] = []; for (let i = 0; i < NB + 4; i++) { const m = bx(stk, BW, LT * 0.92, BW / 2, i % 2 ? "#2f9a4e" : "#43b862", 0, (i + 0.5) * LT, 0, 0.01); layers.push(m); }
  const topP = fatBill(BW); stk.add(topP);
  const band = bx(stk, 0.07, 1, BW / 2 + 0.02, "#f2d36b", -0.12, 0.5, 0, 0.008);
  const flying: THREE.Group[] = []; const rest: THREE.Group[] = [];
  for (let i = 0; i < NB; i++) { const b = fatBill(BW * 0.95); G.add(b); flying.push(b); }
  void rest;
  const pop = flashPlane(flashTex("CHA-CHING!", "#7dff8f", 640, 170, 92), 0.9, 0.24); G.add(pop); pop.visible = false; (pop.material as THREE.MeshBasicMaterial).depthTest = false; pop.renderOrder = 20;
  const tp = (j: number) => T0 + j * PER;   // grab of bill j
  const cyc = (t: number): number => (((t - T0) / PER) % 1 + 1) % 1;
  const pileOff = (j: number): [number, number, number, number] => [((j * 37) % 11 - 5) * 0.008, ((j * 53) % 9 - 4) * 0.007, (((j * 29) % 13) - 6) * 0.04, j * 0.018 + 0.012];
  const rigY = hero.headY;
  void rigY;
  return { tick(t) {
    const nAll = Math.max(0, Math.floor((t - T0) / PER + 0.12) + 1), nPulled = nAll % NB;      // Dec 11 (L21, taylor 11-14 / jokic 15-17: after the 12th bill he stood over the pile = idle): the count goes on, lap after lap (a fresh banded stack every NB bills, the pile's bills are replaced one by one), his hands never stop
    const bob = Math.exp(-((cyc(t) * PER) * 9));
    posture(hero, { yaw: RYc, lean: 0.12 + 0.05 * bob, legs: [0.1, 0.25, 0.1, 0.25], at: [H[0], H[2]], hy: 0, hp: 0.18 + 0.12 * bob });
    const S = shoulderMid(hero);
    // left hand holds the stack at chest height, tilted up to the camera
    // Dec 12 (L27, jokic 15 / 16 idle once the sway bug was fixed: the right hand is behind the stack from the act camera, the stack hand moved 0.09 m / 0.6 s): the stack hand JOLTS with every bill (down 0.07 m on the peel, back up before the next) and fans the stack side to side: ~0.45 m of seen hand travel per 0.6 s, a counter's real rhythm
    const jolt = Math.sin(2 * PI * (t - T0) / PER);
    const lh = bodyPt(S, RYc, -0.2 + 0.05 * Math.cos(2 * PI * (t - T0) / (2 * PER)), -0.36 - 0.07 * (0.5 + 0.5 * jolt), 0.42);
    const nv = NB + 4 - nPulled;
    stk.position.copy(lh).add(new Vec(0.02, 0.06, 0.0)); stk.rotation.set(0.7, RYc + 0.15, 0.0);
    layers.forEach((m, i) => { m.visible = i < nv; });
    topP.position.set(0, nv * LT + 0.004, 0); topP.rotation.set(0, 0, 0); band.scale.y = nv * LT + 0.01; band.position.y = (nv * LT + 0.01) / 2;
    armW(hero, "l", lh.clone().add(new Vec(-0.02, -0.07, 0.04)), [-1, -0.7, -0.2]);
    stk.updateMatrixWorld(true);
    // right hand: grab the top bill, drag it out to the pile, let go, come back
    const live = t > T0 - 0.05;
    const u = live ? cyc(t) : 0.9;
    const top = stk.localToWorld(new Vec(0.1, nv * LT + 0.03, 0.0));
    const dropAt = new Vec(pile.x, tableY + 0.28, pile.z);
    let hp: THREE.Vector3;
    if (!live) hp = rigPt(t < T0 ? 0.3 : 0.2, -0.45, 0.36);
    else if (u < 0.2) hp = top.clone().lerp(top, 1);
    else if (u < 0.55) { const k = sm((u - 0.2) / 0.35); hp = top.clone().lerp(dropAt, k); hp.y += 0.1 * Math.sin(PI * k); }
    else { const k = sm((u - 0.55) / 0.45); hp = dropAt.clone().lerp(top.clone().add(new Vec(0.0, 0.1, 0.05)), k); hp.y += 0.04 * Math.sin(PI * k); if (u > 0.9) hp.lerp(top, (u - 0.9) / 0.1); }
    armW(hero, "r", hp, [0.9, -0.8, -0.3]);
    // bills
    flying.forEach((b, j) => {
      const jj = j + NB * Math.floor((nAll - 1 - j) / NB), a = t - tp(jj), pulled = nAll > j && a > 0.0;
      b.visible = pulled; if (!pulled) return;
      const [ox, oz, ro, py] = pileOff(j), dest = new Vec(pile.x + ox * 3, tableY + 0.01 + py, pile.z + oz * 0.8 + ro * 0.1);
      if (a < 0.115) { const k = sm(a / 0.115), s0 = stk.localToWorld(new Vec(0.1, (NB + 4 - j) * LT + 0.02, 0)); b.position.copy(s0).lerp(hp, 0.5 + 0.5 * k); b.rotation.set(0.7 * (1 - k) + 0.1, 0.3 * k, 0.15 * Math.sin(a * 30)); }
      else if (a < 0.2) { b.position.copy(hp); b.rotation.set(0.3, 0.5, 0.25); }
      else { const k = sm(Math.min(1, (a - 0.2) / 0.14)); b.position.copy(hp.clone().setY(hp.y)).lerp(dest, k); b.position.y += 0.05 * Math.sin(PI * k); b.rotation.set(mix(0.3, 0, k), mix(0.5, ro * 2, k), mix(0.25, 0, k)); }
    });
    const tEnd = T0 + NB * PER;
    const lapA = (t - tEnd - 0.1) % (NB * PER); pop.visible = t > tEnd + 0.1 && lapA < 1.2; if (pop.visible) { const a = lapA, hd = wp(headOf(hero)!); pop.position.set(hd.x - 0.05, hd.y - 0.8, hd.z + 0.6);   /* Dec 7: the face_covered gate (popup vs projected face) wants it clear of the chin */ /* Nov 29: low over the table front, clear of the money sign card and the face. Dec 1 R2: ~0.4 m higher so the caption (bottom band, y ~1520-1614) sits under it, not on it (facemap.py has the same box) */ pop.scale.setScalar(1 + 0.4 * Math.exp(-a * 10)); pop.rotation.z = -0.06; pop.userData.p0 = pop.position.clone(); /* Ah.tsx keeps popups in frame from this base position (p0) */ }
    return { pose: "stand", t, expr: exAt(t, [[0, "focus"], [0.9, "grin"], [tEnd - 0.1, "smug"]]) } as ActPose;
  } };
} };

export const SPORTS3: Record<string, ActDef> = {
  golf_swing, golf_putt, tennis_forehand: tennisStroke(false), tennis_backhand: tennisStroke(true), soccer_dribble, header, hockey_shot, hockey_skate, count_cash,
};
void paint; void kl; void aimY; void ball; void mix;
