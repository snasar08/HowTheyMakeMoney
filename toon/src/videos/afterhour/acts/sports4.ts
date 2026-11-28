// Afterhour sports acts, part 4 (Nov 28): football_catch, boxing_combo, gym_flip, swim.
// Rule (owner): the athlete visibly PLAYS the sport: the whole body moves, the prop moves with hands / feet, the camera is never the point.
// Same machinery as sports2.ts (helpers copied: that file is owned by another branch): everything is a pure function of t.
// Ah calls tick() twice per frame (before and after posing the hero): overrides are absolute assignments, props follow the posed hero.
import * as THREE from "three";
import { toonMat, outline, canvasTex, seeded } from "../common";
import { makeChar, Char } from "../char";
import { exAt, popText, starAt } from "./sports";
import type { ActDef, ActCtx, ActRun, ActPose } from "./types";

type V3 = [number, number, number];
const Vec = THREE.Vector3;
const PI = Math.PI;
const cl = (x: number, a = 0, b = 1) => Math.min(b, Math.max(a, x));
const sm = (x: number) => { x = cl(x); return x * x * (3 - 2 * x); };
const mix = (a: number, b: number, k: number) => a + (b - a) * k;
const seg = (t: number, a: number, b: number) => sm((t - a) / (b - a));
const wp = (o: THREE.Object3D) => o.getWorldPosition(new Vec());
const rigOf = (c: Char) => c.root.children[0] as THREE.Group;
/** keyframes [t, v...] (sorted), eased in/out between keys */
const kf = (t: number, rows: number[][]): number[] => {
  if (t <= rows[0][0]) return rows[0].slice(1);
  for (let i = 0; i < rows.length - 1; i++) {
    const A = rows[i], B = rows[i + 1];
    if (t <= B[0]) { const k = sm((t - A[0]) / (B[0] - A[0])); return A.slice(1).map((v, j) => v + (B[j + 1] - v) * k); }
  }
  return rows[rows.length - 1].slice(1);
};

// ---------------------------------------------------------------- arm IK (copy of sports.ts)
const DOWN = new Vec(0, -1, 0), _q = new THREE.Quaternion(), _q2 = new THREE.Quaternion();
function ik(c: Char, side: "l" | "r", tgt: THREE.Vector3, pole: V3) {
  const hand = c.hand(side), el = hand.parent!, sh = el.parent!;
  const L1 = el.position.length(), L2 = hand.position.length(), P = sh.position;
  const v = tgt.clone().sub(P); let D = v.length(); D = Math.min(Math.max(D, 0.12), L1 + L2 - 0.004);
  const dir = v.normalize(), pl = new Vec(...pole);
  const aa = (L1 * L1 - L2 * L2 + D * D) / (2 * D), h = Math.sqrt(Math.max(0, L1 * L1 - aa * aa));
  const perp = pl.clone().addScaledVector(dir, -pl.dot(dir)).normalize();
  const E = P.clone().addScaledVector(dir, aa).addScaledVector(perp, h);
  sh.quaternion.setFromUnitVectors(DOWN, E.clone().sub(P).normalize());
  const hp = P.clone().addScaledVector(dir, D);
  _q.copy(sh.quaternion).invert(); _q2.setFromUnitVectors(DOWN, hp.sub(E).normalize());
  el.quaternion.copy(_q.multiply(_q2));
}
const shY = (c: Char) => c.hand("r").parent!.parent!.position.y;
const dpole = (side: "l" | "r"): V3 => (side === "r" ? [1.2, -0.7, -0.3] : [-1.2, -0.7, -0.3]);
/** hand to a rig-space point (x signed: +x = the rig's right) */
const armRig = (c: Char, side: "l" | "r", p: THREE.Vector3 | V3, pole?: V3) => {
  const v = Array.isArray(p) ? new Vec(...p) : p;
  ik(c, side, v, pole ?? dpole(side));
};
/** hand to a world point */
const armW = (c: Char, side: "l" | "r", p: THREE.Vector3, pole?: V3) => {
  c.root.updateMatrixWorld(true);
  ik(c, side, rigOf(c).worldToLocal(p.clone()), pole ?? dpole(side));
};
/** rig space -> world */
const RW = (c: Char, x: number, y: number, z: number) => { c.root.updateMatrixWorld(true); return rigOf(c).localToWorld(new Vec(x, y, z)); };
/** arm length (shoulder to fist) in world units */
const reachOf = (c: Char) => { const h = c.hand("l"), el = h.parent!; c.root.updateMatrixWorld(true); const sc = RW(c, 0, 1, 0).sub(RW(c, 0, 0, 0)).length(); return (el.position.length() + h.position.length()) * sc; };

// ---------------------------------------------------------------- legs: custom stances + planting the feet so any lean stays on the ground
type Legs = { hR: THREE.Object3D; kR: THREE.Object3D; hL: THREE.Object3D; kL: THREE.Object3D; sl: number };
const LEGS = new WeakMap<Char, Legs>();
const legsOf = (c: Char): Legs => {
  let L = LEGS.get(c); if (L) return L;
  const rig = rigOf(c);
  const hips = rig.children.filter((o) => o.type === "Group" && o.name === "hip" && o.children.length >= 3);
  const hR = hips.find((o) => o.position.x > 0) ?? hips[0], hL = hips.find((o) => o.position.x < 0) ?? hips[1];
  const kn = (h: THREE.Object3D) => h.children.find((o) => o.type === "Group")!;
  L = { hR, hL, kR: kn(hR), kL: kn(hL), sl: hR.position.y / 0.55 };
  LEGS.set(c, L); return L;
};
/** thigh forward a (rad), knee bend b, optional outward spread; the lean `lean` of the rig is cancelled so thighs are measured in the world */
const stance = (c: Char, aR: number, bR: number, aL: number, bL: number, lean = 0, spread = 0.06) => {
  const L = legsOf(c);
  L.hR.rotation.set(-aR - lean, 0, spread); L.kR.rotation.x = bR; L.hL.rotation.set(-aL - lean, 0, -spread); L.kL.rotation.x = bL;
};
const SOLE = 0.015;
/** put the feet's midpoint at (ax, az) with the lowest sole on `floor`: call after the root yaw, rig lean and legs are set */
const plant = (c: Char, ax: number, az: number, floor = 0) => {
  const L = legsOf(c), r = c.root; r.position.set(ax, 0, az); r.updateMatrixWorld(true);
  const a = L.kR.localToWorld(new Vec(0, -0.255 * L.sl, 0)), b = L.kL.localToWorld(new Vec(0, -0.255 * L.sl, 0));
  const ymin = Math.min(a.y, b.y) - SOLE * L.sl, mx = (a.x + b.x) / 2, mz = (a.z + b.z) / 2;
  r.position.x += ax - mx; r.position.z += az - mz; r.position.y += floor - ymin;
  r.updateMatrixWorld(true);
};
/** the hero's head group (the only unnamed group of the rig sitting at head height) */
const headOf = (c: Char) => rigOf(c).children.find((o) => o.type === "Group" && o.name === "" && o.children.length >= 3 && Math.abs(o.position.y - c.headY) < 0.2 && Math.abs(o.position.x) < 0.02);

// ---------------------------------------------------------------- props
const INK = new THREE.MeshBasicMaterial({ color: "#151018", side: THREE.BackSide });
const mesh = (g: THREE.BufferGeometry, m: THREE.Material, x = 0, y = 0, z = 0, cast = true) => {
  const o = new THREE.Mesh(g, m); o.position.set(x, y, z); o.castShadow = cast; o.receiveShadow = true; return o;
};
const bx = (parent: THREE.Object3D, w: number, h: number, d: number, col: string | THREE.Material, x: number, y: number, z: number, ink = 0.02) => {
  const m = mesh(new THREE.BoxGeometry(w, h, d), typeof col === "string" ? toonMat(col) : col, x, y, z);
  if (ink) m.add(new THREE.Mesh(new THREE.BoxGeometry(w + ink * 2, h + ink * 2, d + ink * 2), INK));
  parent.add(m); return m;
};
const cyl = (parent: THREE.Object3D, r: number, h: number, col: string, x: number, y: number, z: number, ink = 0.02, rt = r) => {
  const m = mesh(new THREE.CylinderGeometry(rt, r, h, 16), toonMat(col), x, y, z);
  if (ink) m.add(new THREE.Mesh(new THREE.CylinderGeometry(rt + ink, r + ink, h + ink * 2, 16), INK));
  parent.add(m); return m;
};
const paint = (parent: THREE.Object3D, w: number, d: number, col: string, x: number, z: number, y = 0.025) => {
  const m = mesh(new THREE.PlaneGeometry(w, d), toonMat(col), x, y, z, false); m.rotation.x = -PI / 2; m.receiveShadow = true; parent.add(m); return m;
};
const BLOB = new THREE.MeshBasicMaterial({ color: "#000000", transparent: true, opacity: 0.34, depthWrite: false });
const blob = (parent: THREE.Object3D) => { const m = new THREE.Mesh(new THREE.CircleGeometry(1, 24), BLOB); m.rotation.x = -PI / 2; m.position.y = 0.035; m.renderOrder = 2; parent.add(m); return m; };
const dropShadow = (b: THREE.Object3D, p: THREE.Vector3, r: number, floor = 0) => {
  const h = Math.max(0, p.y - floor - r); b.position.set(p.x, floor + 0.035, p.z); b.scale.setScalar(r * (1.25 - 0.1 * Math.min(h, 3)) * 1.1); b.visible = h < 6;
};
const Z = new Vec(0, 0, 1), Y = new Vec(0, 1, 0);
const aimZ = (o: THREE.Object3D, d: THREE.Vector3) => { o.quaternion.setFromUnitVectors(Z, d.clone().normalize()); };
const arc = (p0: THREE.Vector3, p1: THREE.Vector3, s: number, hh: number) => new Vec(mix(p0.x, p1.x, s), mix(p0.y, p1.y, s) + 4 * hh * s * (1 - s), mix(p0.z, p1.z, s));
/** an American football, long axis = local +z; spin = group to roll about the axis */
const football = (L = 1) => {
  const g = new THREE.Group(), spin = new THREE.Group(); g.add(spin);
  const m = mesh(new THREE.SphereGeometry(1, 24, 16), toonMat("#9a5a28")); m.scale.set(0.17 * L, 0.17 * L, 0.3 * L);
  const hull = new THREE.Mesh(new THREE.SphereGeometry(1, 24, 16), INK); hull.scale.setScalar(1.13); m.add(hull); spin.add(m);
  for (const z of [-0.13, 0.13]) { const t = mesh(new THREE.TorusGeometry(0.152 * L * (1 - Math.abs(z) * 0.28), 0.012 * L, 6, 24), toonMat("#fafafa"), 0, 0, z * L, false); spin.add(t); }
  for (let i = 0; i < 5; i++) spin.add(mesh(new THREE.BoxGeometry(0.05 * L, 0.01 * L, 0.012 * L), toonMat("#fafafa"), 0, 0.168 * L, (-0.06 + i * 0.03) * L, false));
  spin.add(mesh(new THREE.BoxGeometry(0.01 * L, 0.01 * L, 0.14 * L), toonMat("#fafafa"), 0, 0.169 * L, 0, false));
  return { g, spin };
};
const fwdOf = (c: Char) => { const r = c.root.rotation.y; return new Vec(Math.sin(r), 0, Math.cos(r)); };
const gloveOn = (c: Char, col: string, cuffCol = "#fafafa") => {
  for (const side of ["r", "l"] as const) {
    const gl = new THREE.Group(), m = mesh(new THREE.SphereGeometry(0.14, 16, 12), toonMat(col, { emissive: col, emissiveIntensity: 0.18 }), 0, -0.01, 0.01); outline(m, 0.02); gl.add(m);
    gl.add(mesh(new THREE.CylinderGeometry(0.085, 0.09, 0.07, 12), toonMat(cuffCol), 0, 0.12, 0)); gl.scale.setScalar(1.6);
    c.hand(side).add(gl);
  }
};

// ================================================================ football_catch: the receiver runs a route, the ball arrives, he catches it with both hands and tucks it
const football_catch: ActDef = { pose: "run", view: "act", build(c: ActCtx): ActRun {
  const { root, hero, heroAt: H } = c;
  const SY = shY(hero), HY = hero.headY;
  const fb = football(1.1), sh = blob(root); root.add(fb.g);
  const TC = 1.55, TH = TC + 0.8;                                   // catch time, the run ends here
  const P0 = [H[0] + 0.0, H[2] - 3.2], PC = [H[0] + 1.3, H[2] - 0.3], PC2 = [H[0] + 2.0, H[2] + 0.5], PC3 = [H[0] + 2.2, H[2] + 0.7];
  const pos = (t: number): [number, number] => {
    if (t < TC) { const k = t / TC; return [mix(P0[0], PC[0], k), mix(P0[1], PC[1], k)]; }
    if (t < TH) { const k = (t - TC) / (TH - TC); return [mix(PC[0], PC2[0], k), mix(PC[1], PC2[1], k)]; }
    const k = 1 - (1 - cl((t - TH) / 0.6)) ** 2; return [mix(PC2[0], PC3[0], k), mix(PC2[1], PC3[1], k)];
  };
  const yaw = (t: number) => kf(t, [[0, 0.5], [TC - 0.1, 0.5], [TC + 0.5, 0.8], [TH, 0.8], [TH + 0.4, 0.4]])[0];
  const poseOf = (t: number): ActPose => (t < TH ? { pose: "run", t: t * 0.8 } : { pose: "cheer", t: t - TH });
  const body = (t: number) => {
    hero.root.rotation.y = yaw(t);
    const [x, z] = pos(t); plant(hero, x, z, H[1]);
  };
  // where the ball meets the hands: in front of the chest at the catch time
  hero.set(TC * 0.8, "run", "effort"); body(TC);
  const Pcatch = RW(hero, 0, SY - 0.12, 0.62);
  const Prel = new Vec(H[0] - 3.2, H[1] + 2.6, H[2] - 5.5);       // the quarterback is off screen, up the field
  const pop = popText(root, "CAUGHT IT!", [H[0] + 1.4, H[1] + 3.4, H[2] - 0.2], 1.4);
  const star = starAt(root);
  return { tick(t) {
    const pp: ActPose = { ...poseOf(t), expr: exAt(t, [[0, "focus"], [TC - 0.6, "effort"], [TC - 0.15, "shout"], [TC + 0.15, "grin"], [TH, "laugh"]]) };
    pop(TC + 0.1, t);
    body(t);
    const rh = [wp(hero.hand("r")), wp(hero.hand("l"))];
    // ball
    const bp = new Vec(), axis = new Vec(0, 0, 1);
    const tuck = RW(hero, -0.27, SY - 0.58, 0.14), up = RW(hero, -0.3, HY + 0.5, 0.12);
    if (t < TC) {
      const s = t / TC; bp.copy(arc(Prel, Pcatch, s, 1.5)); axis.copy(arc(Prel, Pcatch, Math.min(1, s + 0.02), 1.5)).sub(bp);
      if (axis.lengthSq() < 1e-8) axis.set(1, 0, 0);
      axis.normalize(); fb.spin.rotation.z = t * 30;
    } else {
      const k = seg(t, TC, TC + 0.34), r = 0;
      bp.copy(Pcatch).lerp(tuck, k).lerp(up, r);
      axis.copy(RW(hero, 0, 0.2, 1)).sub(RW(hero, 0, 0, 0)).normalize(); axis.lerp(new Vec(0.1, 1, 0.2), r).normalize();
      fb.spin.rotation.z = TC * 30;
    }
    fb.g.position.copy(bp); aimZ(fb.g, axis);
    dropShadow(sh, bp, 0.15, H[1]);
    // arms: run swing -> both hands up to the ball -> catch -> left arm tucks it, right arm pumps again
    const side = new Vec().crossVectors(axis, Y); if (side.lengthSq() < 1e-6) side.set(0, 0, 1); side.normalize().multiplyScalar(0.15);
    const hL = bp.clone().add(side), hR = bp.clone().sub(side);
    const reach = seg(t, TC - 0.85, TC - 0.1);
    if (t < TC) {
      armW(hero, "r", rh[0].clone().lerp(hR, reach), [1.0, -0.3, -0.5]); armW(hero, "l", rh[1].clone().lerp(hL, reach), [-1.0, -0.3, -0.5]);
    } else {
      const k = seg(t, TC, TC + 0.34), pump = seg(t, TC + 0.12, TC + 0.5), r = 0;
      const tuckHand = RW(hero, -0.2, SY - 0.4, 0.32), upHand = RW(hero, -0.3, SY + 0.35, 0.28);
      armW(hero, "l", hL.clone().lerp(tuckHand, k).lerp(upHand, r), [-1.0, -0.6, -0.5]);
      armW(hero, "r", hR.clone().lerp(rh[0], pump), [1.0, -0.4, -0.5]);
    }
    if (t >= TC + 0.34) { fb.g.position.copy(wp(hero.hand("l"))).add(new Vec(0, -0.1, 0)); dropShadow(sh, fb.g.position, 0.15, H[1]); }
    star(TC - 0.02, t, bp.clone().add(new Vec(0, 0.35, 0)), 0.5);
    return pp;
  } };
} };

// ================================================================ boxing_combo: jab, jab, cross at the coach's focus pads, body turning, feet shuffling
const boxing_combo: ActDef = { pose: "stand", view: "actw", build(c: ActCtx): ActRun {
  const { root, hero, heroAt: H } = c;
  const SY = shY(hero), HY = hero.headY, FL = H[1];
  gloveOn(hero, "#2a5adf", "#fafafa");
  const hx = H[0] - 0.65, yawT = PI / 2, dir = new Vec(Math.sin(yawT), 0, Math.cos(yawT)), left = new Vec(-Math.cos(yawT), 0, Math.sin(yawT));   // dir = hero -> coach, left = the hero's left
  const reach = reachOf(hero), Dp = reach * 0.86, Dc = Dp + reach * 2.1;
  const sy0 = RW(hero, 0, SY, 0).y - hero.root.position.y;       // shoulder height above the floor
  // the coach: holds two focus pads, keeps his distance
  const coach = makeChar({ body: "#e8a21a", legs: "#26262e", hat: "hair", hair: "#241812", skin: "#7a4a2d", height: 1.05 }); root.add(coach.root);
  coach.root.rotation.y = yawT + PI;
  const mkPad = () => {
    const g = new THREE.Group(); bx(g, 0.52, 0.46, 0.13, "#e03a2e", 0, 0, 0, 0.015);
    const d = cyl(g, 0.17, 0.02, "#ffd21f", 0, 0, 0.08, 0); d.rotation.x = PI / 2; g.rotation.y = yawT + PI; root.add(g); return g;
  };
  const padL = mkPad(), padR = mkPad();
  const hits: [number, "l" | "r"][] = [[0.55, "r"], [0.9, "r"], [1.35, "l"], [2.35, "r"], [2.7, "l"]];
  const hw = (i: number) => hits[i][0];
  const ext = (t: number, i: number) => seg(t, hw(i) - 0.13, hw(i)) * (1 - seg(t, hw(i) + 0.03, hw(i) + 0.2));
  const bump = (t: number, i: number) => (t > hw(i) ? Math.exp(-(t - hw(i)) * 13) : 0);
  // footwork: slide in and out along the line of the coach
  const step = (t: number) => kf(t, [[0, -0.3], [0.45, 0.0], [0.7, 0.1], [1.0, 0.0], [1.4, 0.16], [1.85, -0.25], [2.1, -0.3], [2.4, 0.02], [2.75, 0.14]])[0];
  const star = starAt(root);
  // ring set: hide the front ropes (they cut across the faces) and the additive light cones (they wash out the heads)
  root.traverse((o) => { const m = o as THREE.Mesh, g = m.geometry as THREE.BufferGeometry | undefined; if (!g) return; if (g.type === "ConeGeometry" && (m.material as THREE.Material).transparent) m.visible = false; if (g.type === "CylinderGeometry" && (g as THREE.CylinderGeometry).parameters.radiusTop === 0.035 && m.position.z > 2) m.visible = false; });
  const pops: ((t0: number, t: number, t1?: number) => void)[] = [
    popText(root, "JAB!", [hx + 0.5, FL + 2.7, H[2] + 1.2], 1.0, "#ffe14a"),
    popText(root, "JAB!", [hx + 0.5, FL + 2.7, H[2] + 1.2], 1.0, "#ffe14a"),
    popText(root, "CROSS!", [hx + 0.5, FL + 2.7, H[2] + 1.2], 1.3, "#ff5a4a"),
    popText(root, "JAB!", [hx + 0.5, FL + 2.7, H[2] + 1.2], 1.0, "#ffe14a"),
    popText(root, "BAM!", [hx + 0.5, FL + 2.7, H[2] + 1.2], 1.2, "#ff5a4a"),
  ];
  const padPos = (t: number, side: "l" | "r") => {
    const s = step(t), base = new Vec(hx, 0, H[2]).addScaledVector(dir, Dp + s * 1.0);
    base.y = FL + sy0 - 0.22 + 0.03 * Math.sin(t * 12);
    base.addScaledVector(left, side === "l" ? 0.21 : -0.21);
    for (let i = 0; i < hits.length; i++) if (hits[i][1] === side) base.addScaledVector(dir, 0.1 * bump(t, i));
    return base;
  };
  return { tick(t) {
    const s = step(t);
    const jab = Math.max(ext(t, 0), ext(t, 1), ext(t, 3)), crs = Math.max(ext(t, 2), ext(t, 4));
    hero.root.rotation.y = yawT - 0.6 + 0.08 * jab + 0.3 * crs;
    const bob = 0.1 * Math.sin(t * 13);
    const lean = 0.14 + 0.1 * jab + 0.1 * crs;
    rigOf(hero).rotation.set(lean, 0.0, 0);
    const lunge = 0.05 * jab + 0.1 * crs;
    stance(hero, 0.34 + lunge, 0.5 + bob, -0.28 - lunge, 0.55 - bob + 0.06 * crs, lean, 0.13);
    const bp = new Vec(hx, 0, H[2]).addScaledVector(dir, s);
    plant(hero, bp.x, bp.z, FL);
    // coach
    let rc = 0; for (let i = 0; i < hits.length; i++) rc += 0.12 * bump(t, i);
    const cp = new Vec(hx, 0, H[2]).addScaledVector(dir, Dc + s * 1.0 + rc);
    coach.set(t, "stand", exAt(t, [[0, "smile"], [hw(0), "grin"], [hw(2), "laugh"], [hw(3), "grin"]]));
    coach.root.rotation.y = yawT + PI + 0.6; coach.root.position.set(cp.x, FL, cp.z);
    const pl = padPos(t, "l"), pr = padPos(t, "r");
    armW(coach, "l", pr.clone().addScaledVector(dir, 0.12), [-1.0, -0.6, -0.5]);   // coach's left hand is on the hero's right side
    armW(coach, "r", pl.clone().addScaledVector(dir, 0.12), [1.0, -0.6, -0.5]);
    padL.position.copy(pl); padR.position.copy(pr);
    // hero's arms: guard, then straight to the pad
    for (const sd of ["l", "r"] as const) {
      const sg = sd === "r" ? 1 : -1, guard = RW(hero, sg * 0.3, HY - 0.62 + 0.03 * Math.sin(t * 13 + sg), 0.3 + 0.05 * (sd === "l" ? jab : 0));
      let e = 0; hits.forEach((h, i) => { if (h[1] === sd) e = Math.max(e, ext(t, i)); });
      const tgt = (sd === "l" ? pl : pr).clone().addScaledVector(dir, -0.14);
      armW(hero, sd, guard.lerp(tgt, e), [sg * 0.9, -0.9, -0.3]);
    }
    // sparks and pops on each contact
    hits.forEach(([h, sd], i) => {
      star(h, t, (sd === "l" ? pl : pr).clone().addScaledVector(dir, 0.12).add(new Vec(0, -0.05, 0)), 0.4);
      pops[i](h + 0.03, t, h + (i === 2 ? 0.9 : 0.5));
    });
    // head: look at the pads, shout on the hit
    const hitNow = hits.some(([h]) => t > h - 0.04 && t < h + 0.16);
        return { pose: "stand", t, expr: hitNow ? ("shout" as const) : exAt(t, [[0, "focus"], [hw(4) + 0.3, "grin"]]) };
  } };
} };

// ================================================================ gym_flip: run-up, take-off, front somersault on the tumbling mat, stick the landing, arms up
const gym_flip: ActDef = { pose: "run", view: "actw", build(c: ActCtx): ActRun {
  const { root, hero, heroAt: H } = c;
  const SY = shY(hero), HY = hero.headY, L = legsOf(hero);
  const Hm = H[1] + 0.14, cyR = L.hR.position.y + 0.15;          // top of the mat, pivot (hips) height in the rig
  // tumbling mat: red body, blue top, yellow edge lines
  bx(root, 7.6, 0.14, 1.9, "#d62839", H[0] + 0.4, H[1] + 0.07, H[2], 0.012);
  paint(root, 7.4, 1.7, "#2a7de0", H[0] + 0.4, H[2], Hm + 0.004);
  paint(root, 7.4, 0.1, "#ffd21f", H[0] + 0.4, H[2] - 0.7, Hm + 0.008); paint(root, 7.4, 0.1, "#ffd21f", H[0] + 0.4, H[2] + 0.7, Hm + 0.008);
  const yaw0 = 1.0, fw = new Vec(Math.sin(yaw0), 0, Math.cos(yaw0)), GX = H[0] + 0.5;
  const TT = 1.0, TA = 0.78, TL = TT + TA, HP = 0.95;               // take-off, air time, landing, peak height
  const S = (t: number) => (t < TT ? mix(-2.2, -0.45, t / TT) : t < TL ? mix(-0.45, 0.7, (t - TT) / TA) : 0.7 + 0.2 * seg(t, TL, TL + 0.5));
  const pop = popText(root, "STUCK IT!", [H[0] + 1.0, H[1] + 3.1, H[2] + 0.2], 1.4);
  const star = starAt(root);
  const base = (t: number) => new Vec(GX, 0, H[2]).addScaledVector(fw, S(t));
  return { tick(t) {
    hero.root.rotation.y = t < TL ? yaw0 : kf(t, [[TL, yaw0], [TL + 0.45, 0.3]])[0];
    const u = (t - TT) / TA, air = t >= TT && t < TL;
    const rig = rigOf(hero), P = base(t);
    const rh = [wp(hero.hand("r")), wp(hero.hand("l"))];           // pose hands (run swing), only used before take-off
    let expr: "focus" | "effort" | "shout" | "laugh" = "focus";
    if (t < TT) {
      plant(hero, P.x, P.z, Hm);
      const w = seg(t, TT - 0.14, TT + 0.0);                        // arms swing back and up for the jump
      const up = (s: number) => RW(hero, s * 0.22, HY + 0.4, 0.05);
      armW(hero, "r", rh[0].clone().lerp(up(1), w), [1.0, -0.3, -0.5]); armW(hero, "l", rh[1].clone().lerp(up(-1), w), [-1.0, -0.3, -0.5]);
      expr = t > 0.5 ? "effort" : "focus";
      return { pose: "run", t: t * 0.8, expr } as ActPose;
    }
    if (air) {
      const th = 2 * PI * seg(u, 0.05, 0.9), jump = 4 * HP * u * (1 - u);
      hero.root.position.set(P.x, Hm + jump, P.z);
      rig.rotation.set(th, 0, 0); rig.position.set(0, cyR * (1 - Math.cos(th)), -cyR * Math.sin(th));
      const a = kf(u, [[0, 0.0, 0.05], [0.12, 0.0, 0.05], [0.3, 1.5, 2.2], [0.6, 1.5, 2.2], [0.8, 0.1, 0.12], [1, 0.45, 0.5]]);
      stance(hero, a[0], a[1], a[0], a[1], 0, 0.07);
      hero.root.updateMatrixWorld(true);
      const kR = wp(L.kR), kL = wp(L.kL), tuck = seg(u, 0.18, 0.32) * (1 - seg(u, 0.6, 0.72));
      const open = seg(u, 0.64, 0.82);
      const upT = (s: number) => RW(hero, s * 0.2, HY + 0.5, 0.05), outT = (s: number) => RW(hero, s * 0.75, SY + 0.05, 0.12);
      const shin = (k: THREE.Vector3, s: number) => k.clone().add(new Vec(0, 0.0, 0)).addScaledVector(fwdOf(hero), 0.0).add(RW(hero, s * 0.14, 0, 0).sub(RW(hero, 0, 0, 0)));
      for (const [sd, s, kk] of [["r", 1, kR], ["l", -1, kL]] as const) {
        const upP = upT(s), grab = shin(kk, s), outP = outT(s);
        armW(hero, sd, upP.clone().lerp(grab, tuck).lerp(outP, open), [s * 1.0, -0.3, -0.4]);
      }
      expr = u < 0.7 ? "shout" : "laugh";
      return { pose: "stand", t, expr } as ActPose;
    }
    // landing and stick: crouch, rise, arms up
    rig.position.set(0, 0, 0);
    const cr = kf(t, [[TL, 1.0, 1.6, 0.3], [TL + 0.22, 0.85, 1.4, 0.26], [TL + 0.6, 0.05, 0.1, 0.0]]);
    rig.rotation.set(cr[2], 0, 0);
    stance(hero, cr[0], cr[1], cr[0], cr[1], cr[2], 0.1);
    plant(hero, P.x, P.z, Hm);
    const ta = seg(t, TL + 0.2, TL + 0.6);
    const front = (s: number) => RW(hero, s * 0.4, SY - 0.05, 0.45), top = (s: number) => RW(hero, s * 0.6, SY + 0.42, 0.05);
    armW(hero, "r", front(1).lerp(top(1), ta), [1.0, -0.3, -0.4]); armW(hero, "l", front(-1).lerp(top(-1), ta), [-1.0, -0.3, -0.4]);
    pop(TL + 0.25, t);
    star(TL + 0.18, t, new Vec(P.x - fw.x * 0.1, Hm + 1.1, P.z + 0.5), 0.8);
    return { pose: "stand", t, expr: "laugh" } as ActPose;
  } };
} };

// ================================================================ swim: freestyle in a pool lane: arms windmill, legs flutter, head turns to breathe, splashes
const swim: ActDef = { pose: "stand", view: "actc", hideHat: true, build(c: ActCtx): ActRun {
  const { root, hero, heroAt: H } = c;
  const SY = shY(hero), HY = hero.headY, L = legsOf(hero), hd = headOf(hero);
  const Yw = 1.05;                                                  // water surface height (the set's pool is dry: we pour our own water)
  const X0 = -8.9, X1 = 8.9, Z0 = -14.9, Z1 = 10.9;
  const wm = new THREE.MeshBasicMaterial({ color: "#2fa8e8", transparent: true, opacity: 0.5, depthWrite: false, side: THREE.DoubleSide, toneMapped: false });
  const vol = new THREE.Mesh(new THREE.BoxGeometry(X1 - X0, Yw, Z1 - Z0), wm); vol.position.set((X0 + X1) / 2, Yw / 2, (Z0 + Z1) / 2); vol.renderOrder = 3; root.add(vol);
  const rip = canvasTex(256, 256, (g) => {
    g.fillStyle = "rgba(255,255,255,0)"; g.clearRect(0, 0, 256, 256); g.strokeStyle = "rgba(255,255,255,0.55)"; g.lineWidth = 5; g.lineCap = "round";
    const r = seeded(7);
    for (let i = 0; i < 26; i++) { const x = r() * 256, y = r() * 256, w = 18 + r() * 30; g.beginPath(); g.moveTo(x, y); g.quadraticCurveTo(x + w / 2, y - 7, x + w, y); g.stroke(); }
  });
  rip.wrapS = rip.wrapT = THREE.RepeatWrapping; rip.repeat.set(7, 6);
  const surf = new THREE.Mesh(new THREE.PlaneGeometry(X1 - X0, Z1 - Z0), new THREE.MeshBasicMaterial({ map: rip, transparent: true, depthWrite: false, toneMapped: false }));
  surf.rotation.x = -PI / 2; surf.position.set((X0 + X1) / 2, Yw + 0.004, (Z0 + Z1) / 2); surf.renderOrder = 4; root.add(surf);
  // lane rope behind the swimmer: alternating red / white floats
  const rope = (z: number, col: [string, string]) => { for (let i = 0; i < 70; i++) { const m = mesh(new THREE.CylinderGeometry(0.07, 0.07, 0.22, 10), toonMat(col[i % 2]), -7.6 + i * 0.22, Yw, z, false); m.rotation.z = PI / 2; root.add(m); } };
  rope(H[2] - 1.15, ["#e5233b", "#ffffff"]); rope(H[2] - 3.6, ["#2a5adf", "#ffffff"]);
  // swim cap (the look's own hair / hat is hidden for this act): a coloured dome on top of the head
  if (hd) {
    const cap = mesh(new THREE.SphereGeometry(0.445, 24, 14, 0, PI * 2, 0, 1.12), toonMat("#ff7a1a")); outline(cap, 0.02); cap.position.y = 0.02; hd.add(cap);
  }
  // foam + droplets
  const white = new THREE.MeshBasicMaterial({ color: "#ffffff", transparent: true, opacity: 0.9, depthWrite: false, toneMapped: false });
  const drops: THREE.Mesh[] = [], rings: THREE.Mesh[] = [];
  for (let i = 0; i < 4 * 8; i++) { const m = new THREE.Mesh(new THREE.SphereGeometry(0.08, 8, 6), white); m.visible = false; m.renderOrder = 6; root.add(m); drops.push(m); }
  for (let i = 0; i < 4; i++) { const m = new THREE.Mesh(new THREE.RingGeometry(0.6, 1, 28), new THREE.MeshBasicMaterial({ color: "#ffffff", transparent: true, opacity: 0.6, depthWrite: false, side: THREE.DoubleSide, toneMapped: false })); m.rotation.x = -PI / 2; m.visible = false; m.renderOrder = 5; root.add(m); rings.push(m); }
  const foam: THREE.Mesh[] = [];
  for (let i = 0; i < 6; i++) { const m = new THREE.Mesh(new THREE.CircleGeometry(1, 14), white); m.rotation.x = -PI / 2; m.visible = false; m.renderOrder = 5; root.add(m); foam.push(m); }
  const bub: THREE.Mesh[] = [];
  const bm = new THREE.MeshBasicMaterial({ color: "#e8fbff", transparent: true, opacity: 0.55, depthWrite: false, toneMapped: false });
  for (let i = 0; i < 6; i++) { const m = new THREE.Mesh(new THREE.SphereGeometry(0.04, 8, 6), bm); m.visible = false; m.renderOrder = 6; root.add(m); bub.push(m); }
  const P = 1.1, SP = 0.82, cyc = (SY + 0.0);                       // stroke period (s per arm cycle), swim speed (m/s)
  const cx = H[0] + 0.15;                                            // body-centre x at t = 1.5
  const dirX = 1, centerX = (t: number) => cx + (t - 1.5) * SP;
  const rootX = (t: number) => centerX(t) - dirX * (L.hR.position.y + 0.45);
  const handEntry = (k: number, sd: "r" | "l") => {                // world x of the hand entry of cycle k (right arm at k*P, left at (k+0.5)*P)
    const te = (k + (sd === "l" ? 0.5 : 0)) * P; return [te, rootX(te) + dirX * (SY + 0.55), H[2] + (sd === "r" ? -0.3 : 0.3)] as const;
  };
  const pop = popText(root, "SPLASH!", [H[0] + 1.0, Yw + 1.9, H[2] + 0.4], 1.3, "#ffe14a", "#1b4fa8");
  return { tick(t) {
    (surf.material as THREE.MeshBasicMaterial).map!.offset.set(-t * 0.18, t * 0.04);
    const ph = (t / P) * 2 * PI;                                    // right arm phase, left arm is half a cycle behind
    const fR = ph, fL = ph + PI;
    const breath = Math.max(0, -Math.sin(fL)) ** 1.2;   // turn to the left (camera) side while the left arm recovers
    const roll = -0.5 * Math.sin(fR);
    hero.root.rotation.y = PI / 2 - 0.12;
    const fwd = new Vec(Math.sin(PI / 2 - 0.12), 0, Math.cos(PI / 2 - 0.12));
    const rx = rootX(t), rz = H[2];
    hero.root.position.set(rx, Yw - 0.02 + 0.03 * Math.sin(ph * 2), rz);
    const rig = rigOf(hero);
    rig.rotation.set(1.46 - 0.07 * breath, roll * 0.9, 0); rig.position.set(0, 0, 0);
    // legs: flutter kick
    const k1 = Math.sin(t * 17), k2 = -k1;
    stance(hero, 0.28 * k1, 0.35 + 0.25 * Math.max(0, k1), 0.28 * k2, 0.35 + 0.25 * Math.max(0, k2), 0, 0.03);
    // arms: hand path in the rig frame: forward entry -> pull under the body -> push past the hip -> elbow-high recovery over the back
    for (const [sd, s, f] of [["r", 1, fR], ["l", -1, fL]] as const) {
      const a = ((f % (2 * PI)) + 2 * PI) % (2 * PI), R = a < PI ? 0.52 + 0.1 * Math.cos(a) : 0.48 + 0.12 * Math.cos(a);
      const lift = a > PI ? Math.sin(a) * 0.12 : 0;
      armRig(hero, sd, [s * (0.26 + (a < PI ? 0.0 : 0.1 * -Math.sin(a))), cyc + R * Math.cos(a), R * Math.sin(a) + lift], [s * 0.3, 0.0, -1.0]);
    }
    if (hd) hd.rotation.y = -1.35 * sm(breath * 1.6);
    // splashes: each hand entry throws droplets and a ring on the surface
    const kmax = Math.floor(t / P);
    let ri = 0, di = 0;
    drops.forEach((m) => (m.visible = false)); rings.forEach((m) => (m.visible = false));
    for (const sd of ["r", "l"] as const) for (let k = kmax - 1; k <= kmax + 1; k++) {
      const [te, ex, ez] = handEntry(k, sd), tau = t - te;
      if (tau < 0 || tau > 0.6 || k < 1) continue;
      const r = seeded(k * 13 + (sd === "r" ? 1 : 2));
      for (let i = 0; i < 8; i++) {
        const vx = (r() - 0.2) * 1.4, vy = 1.6 + r() * 1.6, vz = (sd === "r" ? -1 : 1) * (0.1 + r() * 0.9) * 0.9;
        const y = Yw + vy * tau - 4.5 * tau * tau, m = drops[di++ % drops.length];
        if (y > Yw) { m.visible = true; m.position.set(ex + vx * tau, y, ez + vz * tau); m.scale.setScalar(1 - 0.4 * tau); }
      }
      const g = rings[ri++ % rings.length]; g.visible = true; g.position.set(ex, Yw + 0.012, ez); g.scale.setScalar(0.2 + tau * 1.6);
      (g.material as THREE.MeshBasicMaterial).opacity = 0.85 * (1 - tau / 0.6);
    }
    pop(2.3, t);
    // kick foam behind the feet
    const fx = rx - 0.1, fzz = rz;
    foam.forEach((m, i) => { const q = ((t * 2.2 + i / 6) % 1); m.visible = true; m.position.set(fx - q * 0.9 - 0.05, Yw + 0.015, fzz + Math.sin(i * 2.3 + t * 5) * 0.16); m.scale.setScalar(0.06 + 0.12 * Math.sin(q * PI)); (m.material as THREE.MeshBasicMaterial); });
    // bubbles from the mouth, drifting up
    const hp = wp(hero.hand("r")); void hp;
    bub.forEach((m, i) => { const q = ((t * 0.9 + i / 6) % 1); m.visible = breath < 0.4; m.position.set(rx + fwd.x * (HY - 0.05) + 0.2 - q * 0.5, Yw - 0.45 + q * 0.4, rz + 0.1 + Math.sin(i * 3 + q * 7) * 0.08); m.scale.setScalar(0.6 + 0.8 * q); });
    return { pose: "stand", t, expr: breath > 0.5 ? ("effort" as const) : ("focus" as const) };
  } };
} };

export const SPORTS4: Record<string, ActDef> = { football_catch, boxing_combo, gym_flip, swim };
void cyl; void paint;
