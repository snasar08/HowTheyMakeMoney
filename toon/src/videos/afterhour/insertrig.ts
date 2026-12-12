// Dec 4: the INSERT RIG, shared by every format that cuts to a hands-on close-up (ported from style-s4 acts/hands.ts, commits 6f4d020 + c8d922d: tabletop insert, room hidden, soft backdrop,
// two sleeved forearms in his outfit colour and skin tone entering from the frame edge). The person is hidden and replaced by the forearms: an arm can never float, a head is never half in frame.
// Rules that go with it (probe.ts + pipeline/quality_gates.py): object_cut (the object's box never touches the frame edge) and sleeve_over_object (a sleeve covers <= 10% of the object).
import * as THREE from "three";
import { toonMat, outline, canvasTex } from "./common";
import type { Char } from "./char";
import type { ActCtx } from "./acts/types";
import { placeHands, THUMB_OFF } from "./handplace";

export type InsertRig = { group: THREE.Group; /** a = left-hand target, b = right-hand target, world coordinates; returns the shift the caller applies to the PRODUCT so both hands still reach it (the arm never stretches: the product moves, not the arm) */ set: (a: THREE.Vector3, b: THREE.Vector3) => THREE.Vector3; /** Dec 9: the longest visible forearm / hand size on screen right now (the probe's forearm_long measure; 0 without a slanted camera): the act uses it to slide its camera toward the arms' side */ fore?: () => number; handSz?: () => number };
const mixc = (a: string, b: string, k: number) => "#" + new THREE.Color(a).lerp(new THREE.Color(b), k).getHexString();
// flat = the exact colour (the outfit is unlit: a lit sleeve read pale pink)
const part = (g: THREE.Object3D, geo: THREE.BufferGeometry, col: string, ink = 0, flat = false) => { const m = new THREE.Mesh(geo, flat ? new THREE.MeshBasicMaterial({ color: col, toneMapped: false }) : toonMat(col)); m.castShadow = true; m.receiveShadow = true; if (ink) outline(m, ink); g.add(m); return m; };

/** hide the person and the whole room (lights stay), then build the little stage: soft backdrop in the brand colour, a plain tabletop, two forearms.
 *  Call BEFORE the act creates its own groups (anything created afterwards is visible). The forearms run out through the BOTTOM edge of the frame. */
export function makeInsertRig(c: ActCtx, hero: Char, o: { sleeve: string; skin: string; mat: string; top: string; look: THREE.Vector3; tableY: number; /** the frame height in metres at the product (2 d tan(fov/2)): the forearm is a fixed ~46% of it, its elbow just below the frame */ H?: number | (() => number); /** directions the forearms run out of the frame (default: down and a little toward the camera, ~17 deg off vertical: they enter from the bottom edge) */ dirs?: [THREE.Vector3, THREE.Vector3]; /** a slanted / top-down camera (hands-on): the forearms run along the camera's own DOWN vector (+ a little toward the lens), kept above the tabletop, and each hand is pulled down the screen until its elbow is below the frame bottom */ cam?: () => THREE.PerspectiveCamera; /** the backdrop colour (default: mat); the planner rotates it through the brand palette so consecutive inserts never share a wall */ bg?: string; /** the step object's world box (null when none): the hands grip its LEFT and RIGHT sides as the camera sees them, never its front */ obj?: () => THREE.Box3 | null; /** true while the act is fitting its object to the camera: the hands do not matter then, skip the clearance work */ fitting?: () => boolean; /** Dec 9 (HANDS-ON): the insert is shot IN the room, on the real work surface: only the person is hidden, the table / room stay, no studio backdrop and no extra tabletop */ room?: boolean }): InsertRig {
  hero.root.visible = false;
  const IR = new THREE.Group(); IR.userData.insertRig = true; c.root.add(IR);
  if (o.room) {   // Dec 10 (tea14 shot 11: a bystander's purple legs hung cut off at the top edge of a pour insert): the room stays, its PEOPLE go (userData.extra: crowd.ts / makeExtra); the probe + person_cut_edge judge what is left
    let top: THREE.Object3D = c.root; while (top.parent) top = top.parent;
    top.traverse((q) => { if (q.userData.extra) q.visible = false; });
    return rigArms(IR, o);
  }
  c.root.children.forEach((ch) => { if (!(ch as THREE.Light).isLight) ch.visible = false; });
  // everything ELSE in the scene that draws (the room, its people, the sky) is hidden too, lights stay: a bystander's face can never sit at the edge of an insert
  for (let n: THREE.Object3D = c.root; n.parent; n = n.parent) n.parent.children.forEach((ch) => { if (ch === n) return; ch.traverse((o) => { const m = o as THREE.Mesh & THREE.Sprite & THREE.Line & THREE.Points; if (m.isMesh || m.isSprite || m.isLine || m.isPoints) o.visible = false; }); });
  const bg = new THREE.Mesh(new THREE.SphereGeometry(9, 24, 16), new THREE.MeshBasicMaterial({ side: THREE.BackSide, toneMapped: false, fog: false, depthWrite: false, map: canvasTex(8, 256, (g) => {
    const gr = g.createLinearGradient(0, 0, 0, 256); gr.addColorStop(0, mixc(o.bg ?? o.mat, "#000000", 0.5)); gr.addColorStop(0.5, mixc(o.bg ?? o.mat, "#000000", 0.62)); gr.addColorStop(1, mixc(o.bg ?? o.mat, "#000000", 0.74));
    g.fillStyle = gr; g.fillRect(0, 0, 8, 256); }) }));   // a dark brand-colour wall: white / red products pop
  bg.name = "insert_backdrop"; bg.position.copy(o.look); IR.add(bg);
  const top = part(IR, new THREE.BoxGeometry(7, 0.06, 6), o.top, 0.02); top.position.set(o.look.x, o.tableY - 0.03, o.look.z); top.name = "insert_table"; top.userData.noOcc = true;
  top.traverse((q) => { q.renderOrder = -2; const mm = (q as THREE.Mesh).material as THREE.Material | undefined; if (mm) mm.depthWrite = false; });   // the forearms run down past the tabletop: the table is only a picture (drawn first, writes no depth) so a sleeve is never swallowed by it
  return rigArms(IR, o);
}

function rigArms(IR: THREE.Group, o: { sleeve: string; skin: string; look: THREE.Vector3; tableY: number; H?: number | (() => number); dirs?: [THREE.Vector3, THREE.Vector3]; cam?: () => THREE.PerspectiveCamera; obj?: () => THREE.Box3 | null; fitting?: () => boolean }): InsertRig {
  // Dec 8: hands are OPAQUE and depth-tested (a hand is never drawn through the object it grips)
  const arms = [0, 1].map(() => {
    // a slanted camera sees the arm run down THROUGH the tabletop: the arm is drawn over the table (it never sits in front of the product: it enters from the bottom edge)
    const g = new THREE.Group(); IR.add(g);
    const sl = part(g, new THREE.CylinderGeometry(0.125, 0.075, 1, 20), o.sleeve, 0.008, true), cuff = part(g, new THREE.CylinderGeometry(0.086, 0.086, 0.07, 20), "#f4f1ea", 0.006, true);
    const hand = part(g, new THREE.SphereGeometry(0.085, 14, 10), o.skin, 0.006, true), thumb = part(g, new THREE.SphereGeometry(0.035, 10, 8), o.skin, 0, true); thumb.position.set(0.05, 0.01, 0.03);
    [sl, cuff, hand, thumb].forEach((m, j) => { m.traverse((q) => { q.userData.noOcc = true; });   // the rig's own parts (outline shells included) are judged by sleeve_over_object, not as occluders
       m.traverse((q) => { const mm = (q as THREE.Mesh).material as THREE.Material | undefined; if (mm) { mm.depthTest = true; mm.transparent = false; mm.opacity = 1; } }); }); sl.userData.sleeve = true; sl.name = "forearm_sleeve"; cuff.name = "forearm_cuff"; hand.name = "forearm_hand"; thumb.name = "forearm_thumb"; const fingers = [0, 1, 2].map((k) => { const f = part(g, new THREE.SphereGeometry(0.03, 10, 8), o.skin, 0.004, true); f.name = "forearm_finger"; f.visible = false; f.traverse((q) => { q.userData.noOcc = true; q.userData.noBox = true; }); return f; });
    return { sl, cuff, hand, thumb, fingers };
  });
  const up = new THREE.Vector3(0, 1, 0), Hn = () => (typeof o.H === "function" ? o.H() : o.H ?? 2);   // H may change after the rig is built (the act dollies the camera back to frame its object)
  // both forearms come up from the BOTTOM edge, mirrored (~12 deg out of vertical, a little toward the camera), a FIXED length each; a hand can only be as high as its forearm reaches from just below the frame edge
  const dirs = o.dirs ?? [-1, 1].map((sg) => new THREE.Vector3(sg * 0.2, -1, 0.3).normalize()) as [THREE.Vector3, THREE.Vector3];
  const yMax = (i: number) => o.look.y - 0.52 * Hn() + 0.46 * Hn() * Math.abs(dirs[i].y);
  return { group: IR, handSz() {   // H15: the probe's handSz (the biggest rig hand's diameter in frame heights), so the camera fit can keep both hands a sane size
    const cm = o.cam?.(); if (!cm) return 0; cm.updateMatrixWorld(true); let worst = 0;
    arms.forEach((A) => { const h = A.hand.getWorldPosition(new THREE.Vector3()), rad = (A.hand.geometry as THREE.SphereGeometry).parameters.radius * A.hand.getWorldScale(new THREE.Vector3()).x, p0 = h.clone().project(cm);
      if (p0.z > 1 || h.distanceTo(cm.position) < 0.4) { worst = 1; return; } if (Math.abs(p0.x) > 1.3 || Math.abs(p0.y) > 1.3) return;
      worst = Math.max(worst, Math.abs(h.clone().addScaledVector(new THREE.Vector3().setFromMatrixColumn(cm.matrixWorld, 1), rad).project(cm).y - p0.y)); });
    return worst; }, fore() {
    const cm = o.cam?.(); if (!cm) return 0; cm.updateMatrixWorld(true); let worst = 0;
    arms.forEach((A) => { const h = A.hand.getWorldPosition(new THREE.Vector3()), rad = (A.hand.geometry as THREE.SphereGeometry).parameters.radius * A.hand.getWorldScale(new THREE.Vector3()).x;
      A.sl.updateWorldMatrix(true, false); const ea = A.sl.localToWorld(new THREE.Vector3(0, 0.5, 0)), eb = A.sl.localToWorld(new THREE.Vector3(0, -0.5, 0)), far = ea.distanceTo(h) > eb.distanceTo(h) ? ea : eb;
      const p0 = h.clone().project(cm); if (p0.z > 1 || Math.abs(p0.x) > 1 || Math.abs(p0.y) > 1) return;
      const hs = Math.abs(h.clone().addScaledVector(new THREE.Vector3().setFromMatrixColumn(cm.matrixWorld, 1), rad).project(cm).y - p0.y); let ln = 0, prev = p0; const vq = new THREE.Vector3();
      for (let i = 1; i <= 48; i++) { vq.copy(h).lerp(far, i / 48).project(cm); if (vq.z > 1 || Math.abs(vq.x) > 1 || Math.abs(vq.y) > 1) break; ln += Math.hypot((vq.x - prev.x) * (1080 / 1920) / 2, (vq.y - prev.y) / 2); prev = vq.clone(); }
      worst = Math.max(worst, ln / Math.max(1e-6, hs)); });
    return worst; }, set(a, b) {
    const LF = 0.46 * Hn(), cm = o.cam?.();
    if (cm) {   // a slanted insert camera (hands-on): handplace.ts puts the hands on the object's sides, never off screen, with the forearms running out through the bottom edge
      const pl = placeHands(cm, a, b, o.fitting?.() ? null : o.obj?.() ?? null, o.tableY, LF);
      pl.hands.forEach((h, i) => { const n = pl.dirs[i], A = arms[i], Li = pl.lens[i];
        A.hand.position.copy(h); A.thumb.position.copy(h).add(THUMB_OFF);
        A.sl.position.copy(h).addScaledVector(n, Li * 0.5 + 0.02); A.sl.scale.y = Li; A.sl.quaternion.setFromUnitVectors(up, n);
        A.cuff.position.copy(h).addScaledVector(n, 0.1); A.cuff.quaternion.copy(A.sl.quaternion); });
      // Dec 9 (tea9 tiles 1 + 5: hands beside the saucer / cup): the grip is real: three fingers curl onto the object's nearest part, over its RIM when the hand is at the top of the part, on its side otherwise
      const bx0 = o.fitting?.() ? null : o.obj?.() ?? null, pts = (bx0 as (THREE.Box3 & { parts?: THREE.Box3[] }) | null)?.parts?.filter((b) => !b.isEmpty()) ?? (bx0 && !bx0.isEmpty() ? [bx0] : []);
      pl.hands.forEach((h, i) => { const A = arms[i]; let bp: THREE.Box3 | null = null, bq = new THREE.Vector3(), bd = 9;
        for (const b of pts) { const q = h.clone().clamp(b.min, b.max), d = h.distanceTo(q); if (d < bd) { bd = d; bp = b; bq = q; } }
        const grip = !!bp && bd < 0.1;
        A.fingers.forEach((f, k) => { f.visible = grip; if (!grip || !bp) return;
          const dir = new THREE.Vector3(bq.x - h.x, 0, bq.z - h.z); if (dir.lengthSq() < 1e-8) dir.set(0, 0, 1); dir.normalize();
          const lat = new THREE.Vector3(0, 1, 0).cross(dir).normalize(), top = h.y > bp.max.y - 0.07, base = bq.clone();
          if (top) base.y = bp.max.y + 0.012; else base.y = Math.min(bp.max.y - 0.02, Math.max(bp.min.y + 0.02, h.y));
          f.position.copy(base).addScaledVector(dir, top ? -0.012 : 0.018).addScaledVector(lat, (k - 1) * 0.05); });
      });
      return new THREE.Vector3();
    }
    // a flat camera (BUILD's rig): a fixed-length forearm, a hand can only be as high as its forearm reaches from just below the frame edge
    const hs = [a, b].map((h, i) => { const q = h.clone(); q.y = Math.min(q.y, yMax(i)); return q; });
    const shift = hs[0].clone().sub(a).add(hs[1].clone().sub(b)).multiplyScalar(0.5);
    hs.forEach((h, i) => {
      const n = dirs[i].clone().normalize(), A = arms[i];
      A.hand.position.copy(h); A.thumb.position.copy(h).add(THUMB_OFF);
      A.sl.position.copy(h).addScaledVector(n, LF * 0.5 + 0.02); A.sl.scale.y = LF; A.sl.quaternion.setFromUnitVectors(up, n);
      A.cuff.position.copy(h).addScaledVector(n, 0.1); A.cuff.quaternion.copy(A.sl.quaternion);
    });
    return shift;
  } };
}
