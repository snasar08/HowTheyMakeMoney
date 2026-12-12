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
export function makeInsertRig(c: ActCtx, hero: Char, o: { sleeve: string; skin: string; mat: string; top: string; look: THREE.Vector3; tableY: number; /** the frame height in metres at the product (2 d tan(fov/2)): the forearm is a fixed ~46% of it, its elbow just below the frame */ H?: number; /** directions the forearms run out of the frame (default: down and a little toward the camera, ~17 deg off vertical: they enter from the bottom edge) */ dirs?: [THREE.Vector3, THREE.Vector3] }): InsertRig {
  hero.root.visible = false;
  c.root.children.forEach((ch) => { if (!(ch as THREE.Light).isLight) ch.visible = false; });
  // everything ELSE in the scene that draws (the room, its people, the sky) is hidden too, lights stay: a bystander's face can never sit at the edge of an insert
  for (let n: THREE.Object3D = c.root; n.parent; n = n.parent) n.parent.children.forEach((ch) => { if (ch === n) return; ch.traverse((o) => { const m = o as THREE.Mesh & THREE.Sprite & THREE.Line & THREE.Points; if (m.isMesh || m.isSprite || m.isLine || m.isPoints) o.visible = false; }); });
  const IR = new THREE.Group(); IR.userData.insertRig = true; c.root.add(IR);
  // the wall is a dark brand colour so white / red products pop (a pale pink wall swallowed them)
  const bg = new THREE.Mesh(new THREE.SphereGeometry(9, 24, 16), new THREE.MeshBasicMaterial({ side: THREE.BackSide, toneMapped: false, fog: false, depthWrite: false, map: canvasTex(8, 256, (g) => {
    const gr = g.createLinearGradient(0, 0, 0, 256); gr.addColorStop(0, mixc(o.mat, "#000000", 0.5)); gr.addColorStop(0.5, mixc(o.mat, "#000000", 0.62)); gr.addColorStop(1, mixc(o.mat, "#000000", 0.74)); g.fillStyle = gr; g.fillRect(0, 0, 8, 256); }) }));
  bg.name = "insert_backdrop"; bg.position.copy(o.look); IR.add(bg);
  const top = part(IR, new THREE.BoxGeometry(7, 0.06, 6), o.top, 0.02); top.position.set(o.look.x, o.tableY - 0.03, o.look.z); top.name = "insert_table"; top.userData.noOcc = true;
  const arms = [0, 1].map(() => {
    const g = new THREE.Group(); IR.add(g);
    const sl = part(g, new THREE.CylinderGeometry(0.125, 0.075, 1, 20), o.sleeve, 0.008, true), cuff = part(g, new THREE.CylinderGeometry(0.086, 0.086, 0.07, 20), "#f4f1ea", 0.006, true);
    const hand = part(g, new THREE.SphereGeometry(0.085, 14, 10), o.skin, 0.006, true), thumb = part(g, new THREE.SphereGeometry(0.035, 10, 8), o.skin, 0, true); thumb.position.set(0.05, 0.01, 0.03);
    [sl, cuff, hand, thumb].forEach((m) => { m.userData.noOcc = true; }); sl.userData.sleeve = true; sl.name = "forearm_sleeve"; cuff.name = "forearm_cuff"; hand.name = "forearm_hand"; thumb.name = "forearm_thumb"; return { sl, cuff, hand, thumb };
  });
  const up = new THREE.Vector3(0, 1, 0), H = o.H ?? 2, LF = 0.44 * H;      // Dec 12 (L29, taylor 5 forearm_long 45% > 45%: 0.46 was marginal)
  // both forearms come up from the BOTTOM edge, mirrored (~12 deg out of vertical, a little toward the camera), a FIXED length each; a hand can only be as high as its forearm reaches from just below the frame edge
  const dirs = o.dirs ?? [-1, 1].map((sg) => new THREE.Vector3(sg * 0.2, -1, 0.3).normalize()) as [THREE.Vector3, THREE.Vector3];
  const yMax = (i: number) => o.look.y - 0.52 * H + LF * Math.abs(dirs[i].y);
  return { group: IR, set(a, b) {
    const hs = [a, b].map((h, i) => { const q = h.clone(); q.y = Math.min(q.y, yMax(i)); return q; });
    const shift = hs[0].clone().sub(a).add(hs[1].clone().sub(b)).multiplyScalar(0.5);
    hs.forEach((h, i) => {
      const n = dirs[i].clone().normalize(), A = arms[i];
      A.hand.position.copy(h); A.thumb.position.copy(h).add(new THREE.Vector3(0.07, 0.015, 0.05));
      A.sl.position.copy(h).addScaledVector(n, LF * 0.5 + 0.02); A.sl.scale.y = LF; A.sl.quaternion.setFromUnitVectors(up, n);
      A.cuff.position.copy(h).addScaledVector(n, 0.1); A.cuff.quaternion.copy(A.sl.quaternion);
    });
    return shift;
  } };
}
