// Dec 4: the INSERT RIG, shared by every format that cuts to a hands-on close-up (ported from style-s4 acts/hands.ts, commits 6f4d020 + c8d922d: tabletop insert, room hidden, soft backdrop,
// two sleeved forearms in his outfit colour and skin tone entering from the frame edge). The person is hidden and replaced by the forearms: an arm can never float, a head is never half in frame.
// Rules that go with it (probe.ts + pipeline/quality_gates.py): object_cut (the object's box never touches the frame edge) and sleeve_over_object (a sleeve covers <= 10% of the object).
import * as THREE from "three";
import { toonMat, outline, canvasTex } from "./common";
import type { Char } from "./char";
import type { ActCtx } from "./acts/types";

export type InsertRig = { group: THREE.Group; /** a = left-hand target, b = right-hand target, world coordinates; returns the shift the caller applies to the PRODUCT so both hands still reach it (the arm never stretches: the product moves, not the arm) */ set: (a: THREE.Vector3, b: THREE.Vector3) => THREE.Vector3 };
const mixc = (a: string, b: string, k: number) => "#" + new THREE.Color(a).lerp(new THREE.Color(b), k).getHexString();
// flat = the exact colour (the outfit is unlit: a lit sleeve read pale pink)
const part = (g: THREE.Object3D, geo: THREE.BufferGeometry, col: string, ink = 0, flat = false) => { const m = new THREE.Mesh(geo, flat ? new THREE.MeshBasicMaterial({ color: col, toneMapped: false }) : toonMat(col)); m.castShadow = true; m.receiveShadow = true; if (ink) outline(m, ink); g.add(m); return m; };

/** hide the person and the whole room (lights stay), then build the little stage: soft backdrop in the brand colour, a plain tabletop, two forearms.
 *  Call BEFORE the act creates its own groups (anything created afterwards is visible). The forearms run out through the BOTTOM edge of the frame. */
export function makeInsertRig(c: ActCtx, hero: Char, o: { sleeve: string; skin: string; mat: string; top: string; look: THREE.Vector3; tableY: number; /** the frame height in metres at the product (2 d tan(fov/2)): the forearm is a fixed ~46% of it, its elbow just below the frame */ H?: number | (() => number); /** directions the forearms run out of the frame (default: down and a little toward the camera, ~17 deg off vertical: they enter from the bottom edge) */ dirs?: [THREE.Vector3, THREE.Vector3]; /** a slanted / top-down camera (hands-on): the forearms run along the camera's own DOWN vector (+ a little toward the lens), kept above the tabletop, and each hand is pulled down the screen until its elbow is below the frame bottom */ cam?: () => THREE.PerspectiveCamera; /** the backdrop colour (default: mat); the planner rotates it through the brand palette so consecutive inserts never share a wall */ bg?: string; /** the step object's world box (null when none): the hands grip its LEFT and RIGHT sides as the camera sees them, never its front */ obj?: () => THREE.Box3 | null; /** true while the act is fitting its object to the camera: the hands do not matter then, skip the clearance work */ fitting?: () => boolean }): InsertRig {
  hero.root.visible = false;
  c.root.children.forEach((ch) => { if (!(ch as THREE.Light).isLight) ch.visible = false; });
  // everything ELSE in the scene that draws (the room, its people, the sky) is hidden too, lights stay: a bystander's face can never sit at the edge of an insert
  for (let n: THREE.Object3D = c.root; n.parent; n = n.parent) n.parent.children.forEach((ch) => { if (ch === n) return; ch.traverse((o) => { const m = o as THREE.Mesh & THREE.Sprite & THREE.Line & THREE.Points; if (m.isMesh || m.isSprite || m.isLine || m.isPoints) o.visible = false; }); });
  const IR = new THREE.Group(); IR.userData.insertRig = true; c.root.add(IR);
  const bg = new THREE.Mesh(new THREE.SphereGeometry(9, 24, 16), new THREE.MeshBasicMaterial({ side: THREE.BackSide, toneMapped: false, fog: false, depthWrite: false, map: canvasTex(8, 256, (g) => {
    const gr = g.createLinearGradient(0, 0, 0, 256); gr.addColorStop(0, mixc(o.bg ?? o.mat, "#000000", 0.5)); gr.addColorStop(0.5, mixc(o.bg ?? o.mat, "#000000", 0.62)); gr.addColorStop(1, mixc(o.bg ?? o.mat, "#000000", 0.74));
    g.fillStyle = gr; g.fillRect(0, 0, 8, 256); }) }));   // a dark brand-colour wall: white / red products pop
  bg.name = "insert_backdrop"; bg.position.copy(o.look); IR.add(bg);
  const top = part(IR, new THREE.BoxGeometry(7, 0.06, 6), o.top, 0.02); top.position.set(o.look.x, o.tableY - 0.03, o.look.z); top.name = "insert_table"; top.userData.noOcc = true;
  top.traverse((q) => { q.renderOrder = -2; const mm = (q as THREE.Mesh).material as THREE.Material | undefined; if (mm) mm.depthWrite = false; });   // the forearms run down past the tabletop: the table is only a picture (drawn first, writes no depth) so a sleeve is never swallowed by it
  // Dec 8: hands are OPAQUE and depth-tested (a hand is never drawn through the object it grips)
  const arms = [0, 1].map(() => {
    // a slanted camera sees the arm run down THROUGH the tabletop: the arm is drawn over the table (it never sits in front of the product: it enters from the bottom edge)
    const g = new THREE.Group(); IR.add(g);
    const sl = part(g, new THREE.CylinderGeometry(0.125, 0.075, 1, 20), o.sleeve, 0.008, true), cuff = part(g, new THREE.CylinderGeometry(0.086, 0.086, 0.07, 20), "#f4f1ea", 0.006, true);
    const hand = part(g, new THREE.SphereGeometry(0.085, 14, 10), o.skin, 0.006, true), thumb = part(g, new THREE.SphereGeometry(0.035, 10, 8), o.skin, 0, true); thumb.position.set(0.05, 0.01, 0.03);
    [sl, cuff, hand, thumb].forEach((m, j) => { m.traverse((q) => { q.userData.noOcc = true; });   // the rig's own parts (outline shells included) are judged by sleeve_over_object, not as occluders
       m.traverse((q) => { const mm = (q as THREE.Mesh).material as THREE.Material | undefined; if (mm) { mm.depthTest = true; mm.transparent = false; mm.opacity = 1; } }); }); sl.userData.sleeve = true; sl.name = "forearm_sleeve"; cuff.name = "forearm_cuff"; hand.name = "forearm_hand"; thumb.name = "forearm_thumb"; return { sl, cuff, hand, thumb };
  });
  const up = new THREE.Vector3(0, 1, 0), Hn = () => (typeof o.H === "function" ? o.H() : o.H ?? 2);   // H may change after the rig is built (the act dollies the camera back to frame its object)
  // both forearms come up from the BOTTOM edge, mirrored (~12 deg out of vertical, a little toward the camera), a FIXED length each; a hand can only be as high as its forearm reaches from just below the frame edge
  const dirs = o.dirs ?? [-1, 1].map((sg) => new THREE.Vector3(sg * 0.2, -1, 0.3).normalize()) as [THREE.Vector3, THREE.Vector3];
  const yMax = (i: number) => o.look.y - 0.52 * Hn() + 0.46 * Hn() * Math.abs(dirs[i].y);
  const tmpV = new THREE.Vector3();
  return { group: IR, set(a, b) {
    const LF = 0.46 * Hn(), cm = o.cam?.();
    let nn: THREE.Vector3[] | null = null;
    if (cm) { cm.updateMatrixWorld(true); const e = cm.matrixWorld.elements, r = new THREE.Vector3(e[0], e[1], e[2]), u = new THREE.Vector3(e[4], e[5], e[6]), bk = new THREE.Vector3(e[8], e[9], e[10]);
      nn = [-1, 1].map((sg) => { const n = u.clone().multiplyScalar(-1).addScaledVector(r, sg * 0.22).addScaledVector(bk, 0.1); return n.normalize(); }); }
    // the hands grip the object's LEFT and RIGHT sides AS THE CAMERA SEES THEM: the target that is further left on screen goes to the left forearm (arms never cross), and a hand that sits in front of the
    // object (inside its screen-width, nearer the camera than its centre) slides sideways along the camera's right axis to the object's edge (<= 0.14 m), so it never hides the front of the object
    let ta = a, tb = b;
    if (cm) {
      cm.updateMatrixWorld(true); const e = cm.matrixWorld.elements, r = new THREE.Vector3(e[0], e[1], e[2]), bk = new THREE.Vector3(e[8], e[9], e[10]);
      if (a.dot(r) > b.dot(r)) { ta = b; tb = a; }
      const bb = o.obj?.();
      if (bb && !bb.isEmpty()) {
        const ctr = bb.getCenter(new THREE.Vector3()); let lo = 9, hi = -9; const v = new THREE.Vector3();
        for (const x of [bb.min.x, bb.max.x]) for (const y of [bb.min.y, bb.max.y]) for (const z of [bb.min.z, bb.max.z]) { const d = v.set(x, y, z).sub(ctr).dot(r); lo = Math.min(lo, d); hi = Math.max(hi, d); }
        const side = (h: THREE.Vector3, sg: number) => { const rel = h.clone().sub(ctr), s = rel.dot(r), inFront = rel.dot(bk) > 0.02;
          if (!inFront || s < lo - 0.02 || s > hi + 0.02) return h;
          const want = sg < 0 ? lo - 0.07 : hi + 0.07, mv = Math.max(-0.14, Math.min(0.14, want - s)); return h.clone().addScaledVector(r, mv); };
        ta = side(ta, -1); tb = side(tb, 1);
      }
    }
    const hs = [ta, tb].map((h, i) => { const q = h.clone();
      if (cm && nn) { q.y = Math.max(q.y, o.tableY + 0.03); for (let it = 0; it < 60; it++) { tmpV.copy(q).addScaledVector(nn[i], LF).project(cm); if (tmpV.y < -1.04 || tmpV.z > 1) break; q.addScaledVector(nn[i], 0.02); q.y = Math.max(q.y, o.tableY + 0.03); } }
      else q.y = Math.min(q.y, yMax(i));
      return q; });
    const shift = hs[0].clone().sub(ta).add(hs[1].clone().sub(tb)).multiplyScalar(0.5);
    // Dec 8 (Sam, tea6: hands drawn through the object): a hand never sits INSIDE the object. Each hand slides out of the object's box along the camera's right axis, its own side (the
    // left forearm to the left, the right to the right), so it grips the object's side; if that is not enough it comes toward the camera. Same measure as the probe's hand_intersects gate (sphere vs box, 1 cm).
    const bb2 = cm && !o.fitting?.() ? o.obj?.() : null;
    if (cm && bb2 && !bb2.isEmpty()) {
      cm.updateMatrixWorld(true); const e2 = cm.matrixWorld.elements, rr = new THREE.Vector3(e2[0], 0, e2[2]).normalize(), bk2 = new THREE.Vector3(e2[8], 0, e2[10]).normalize();
      const thOff = new THREE.Vector3(0.07, 0.015, 0.05), tq = new THREE.Vector3();
      const pen = (c: THREE.Vector3, rad: number) => { tq.copy(c).clamp(bb2.min, bb2.max); const d = c.distanceTo(tq); if (d > 1e-6) return Math.max(0, rad - d); return rad + Math.min(c.x - bb2.min.x, bb2.max.x - c.x, c.y - bb2.min.y, bb2.max.y - c.y, c.z - bb2.min.z, bb2.max.z - c.z); };
      const bad = (h: THREE.Vector3) => pen(h, 0.085) > 0.002 || pen(tq.copy(h).add(thOff), 0.035) > 0.002;
      hs.forEach((h, i) => { for (let it = 0; it < 90 && bad(h); it++) h.addScaledVector(rr, (i === 0 ? -1 : 1) * 0.01); for (let it = 0; it < 90 && bad(h); it++) h.addScaledVector(bk2, 0.01); });
    }
    hs.forEach((h, i) => {
      const n = (nn ? nn[i] : dirs[i]).clone().normalize(), A = arms[i];
      A.hand.position.copy(h); A.thumb.position.copy(h).add(new THREE.Vector3(0.07, 0.015, 0.05));
      A.sl.position.copy(h).addScaledVector(n, LF * 0.5 + 0.02); A.sl.scale.y = LF; A.sl.quaternion.setFromUnitVectors(up, n);
      A.cuff.position.copy(h).addScaledVector(n, 0.1); A.cuff.quaternion.copy(A.sl.quaternion);
    });
    return shift;
  } };
}
