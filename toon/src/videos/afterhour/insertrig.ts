// Dec 4: the INSERT RIG, shared by every format that cuts to a hands-on close-up (ported from style-s4 acts/hands.ts, commits 6f4d020 + c8d922d: tabletop insert, room hidden, soft backdrop,
// two sleeved forearms in his outfit colour and skin tone entering from the frame edge). The person is hidden and replaced by the forearms: an arm can never float, a head is never half in frame.
// Rules that go with it (probe.ts + pipeline/quality_gates.py): object_cut (the object's box never touches the frame edge) and sleeve_over_object (a sleeve covers <= 10% of the object).
import * as THREE from "three";
import { toonMat, outline, canvasTex } from "./common";
import type { Char } from "./char";
import type { ActCtx } from "./acts/types";

/** Dec 10 (Nintendo tt53: all 5 inserts were ONE picture: a red arm rising from the bottom edge to a product on a flat red background). An insert is one of 5 COMPOSITIONS (the planner rotates them: no two within 5 shots):
 *  camera azimuth / elevation / distance factor, the two forearms' elbow directions in CAMERA terms (right, up, toward the lens) and the set dressing (table height / shelf / foreground shoulder). */
export type InsertComp = "two_hands" | "side34" | "shelf" | "shoulder" | "overhead";
export const INSERT_COMPS: InsertComp[] = ["two_hands", "side34", "shelf", "shoulder", "overhead"];
export const COMP_CAM: Record<InsertComp, { az: number; el: number; dist: number }> = {
  two_hands: { az: 0.18, el: 0.09, dist: 1.0 },   // the original: both forearms up from the bottom edge, a little off straight on
  side34: { az: 0.5, el: 0.2, dist: 1.0 },      // a 3/4 side angle on a table: both forearms come in from the near side edge
  shelf: { az: 0.3, el: 0.04, dist: 1.0 },       // the product on a shelf / dock, one hand places it from the side edge, the other steadies it from below
  shoulder: { az: 0.5, el: 0.42, dist: 0.85 },     // over the shoulder: his shoulder in the foreground corner, both arms reach forward from it
  overhead: { az: 0.1, el: 0.5, dist: 1.0 },   // high above the table, both forearms in a V from the bottom corners
};
/** elbow direction (right, up, toward the lens) of the two forearms, camera on his right (sg = 1); sg = -1 mirrors "right" */
const COMP_ARMS: Record<InsertComp, [[number, number, number], [number, number, number]]> = {
  two_hands: [[-0.2, -1, 0.3], [0.2, -1, 0.3]],
  side34: [[1, -0.12, 0.25], [1, -0.4, 0.25]],
  shelf: [[1, -0.06, 0.2], [-0.35, -1, 0.3]],
  shoulder: [[-0.55, -0.85, 0.45], [-0.25, -1, 0.45]],
  overhead: [[-0.7, -1, 0.3], [0.7, -1, 0.3]],
};

export type InsertRig = { group: THREE.Group; /** a = left-hand target, b = right-hand target, world coordinates; returns the shift the caller applies to the PRODUCT so both hands still reach it (the arm never stretches: the product moves, not the arm) */ set: (a: THREE.Vector3, b: THREE.Vector3) => THREE.Vector3 };
const mixc = (a: string, b: string, k: number) => "#" + new THREE.Color(a).lerp(new THREE.Color(b), k).getHexString();
// flat = the exact colour (the outfit is unlit: a lit sleeve read pale pink)
const part = (g: THREE.Object3D, geo: THREE.BufferGeometry, col: string, ink = 0, flat = false) => { const m = new THREE.Mesh(geo, flat ? new THREE.MeshBasicMaterial({ color: col, toneMapped: false }) : toonMat(col)); m.castShadow = true; m.receiveShadow = true; if (ink) outline(m, ink); g.add(m); return m; };

/** hide the person and the whole room (lights stay), then build the little stage: soft backdrop in the brand colour, a plain tabletop, two forearms.
 *  Call BEFORE the act creates its own groups (anything created afterwards is visible). The forearms run out through the BOTTOM edge of the frame. */
export function makeInsertRig(c: ActCtx, hero: Char, o: { sleeve: string; skin: string; mat: string; top: string; look: THREE.Vector3; tableY: number; /** the frame height in metres at the product (2 d tan(fov/2)): the forearm is a fixed ~46% of it, its elbow just below the frame */ H?: number; /** directions the forearms run out of the frame (default: down and a little toward the camera, ~17 deg off vertical: they enter from the bottom edge) */ dirs?: [THREE.Vector3, THREE.Vector3]; /** Dec 10: the composition + the lens position (the arms and the set dressing are laid out in camera terms) */ comp?: InsertComp; camFrom?: THREE.Vector3; sg?: number }): InsertRig {
  hero.root.visible = false;
  c.root.children.forEach((ch) => { if (!(ch as THREE.Light).isLight) ch.visible = false; });
  // everything ELSE in the scene that draws (the room, its people, the sky) is hidden too, lights stay: a bystander's face can never sit at the edge of an insert
  for (let n: THREE.Object3D = c.root; n.parent; n = n.parent) n.parent.children.forEach((ch) => { if (ch === n) return; ch.traverse((o) => { const m = o as THREE.Mesh & THREE.Sprite & THREE.Line & THREE.Points; if (m.isMesh || m.isSprite || m.isLine || m.isPoints) o.visible = false; }); });
  const IR = new THREE.Group(); IR.userData.insertRig = true; c.root.add(IR);
  // the wall is a dark brand colour so white / red products pop (a pale pink wall swallowed them)
  const bg = new THREE.Mesh(new THREE.SphereGeometry(9, 24, 16), new THREE.MeshBasicMaterial({ side: THREE.BackSide, toneMapped: false, fog: false, depthWrite: false, map: canvasTex(8, 256, (g) => {
    const gr = g.createLinearGradient(0, 0, 0, 256); gr.addColorStop(0, mixc(o.mat, "#000000", 0.5)); gr.addColorStop(0.5, mixc(o.mat, "#000000", 0.62)); gr.addColorStop(1, mixc(o.mat, "#000000", 0.74)); g.fillStyle = gr; g.fillRect(0, 0, 8, 256); }) }));
  bg.name = "insert_backdrop"; bg.position.copy(o.look); IR.add(bg);
  const comp = o.comp ?? "two_hands", sg = o.sg ?? 1;
  // the camera basis (world up): right / up / toward the lens, so every composition is laid out the way the lens sees it
  const toCam = (o.camFrom ? o.camFrom.clone().sub(o.look) : new THREE.Vector3(Math.sin(0.18 * sg), 0.1, 1)).normalize();
  const rightC = new THREE.Vector3(0, 1, 0).cross(toCam).normalize(), upC = toCam.clone().cross(rightC).normalize();
  const at = (r: number, u: number, t: number) => o.look.clone().addScaledVector(rightC, r).addScaledVector(upC, u).addScaledVector(toCam, t);
  const tableY = comp === "side34" || comp === "overhead" ? o.look.y - 0.3 : o.tableY;   // the product stands just above the table in the table compositions
  const top = part(IR, new THREE.BoxGeometry(7, 0.06, 6), o.top, 0.02); top.position.set(o.look.x, tableY - 0.03, o.look.z); top.name = "insert_table"; top.userData.noOcc = true;
  if (comp === "shelf") {   // a shelf board under the product, a back panel and a few dummy boxes on the board: the hand places the product on it
    top.visible = false;
    const wall = part(IR, new THREE.BoxGeometry(3.4, 1.7, 0.05), mixc(o.mat, "#000000", 0.2), 0.01, true); wall.position.copy(at(0, 0.1, -0.45)); wall.quaternion.setFromRotationMatrix(new THREE.Matrix4().makeBasis(rightC, upC, toCam)); wall.userData.noOcc = true;
    const board = part(IR, new THREE.BoxGeometry(2.0, 0.07, 0.6), mixc(o.mat, "#ffffff", 0.6), 0.012, true); board.position.copy(at(0, -0.3, -0.12)); board.quaternion.copy(wall.quaternion); board.userData.noOcc = true;
    [-0.78, -0.62, 0.68, 0.84].forEach((x, i) => { const bx = part(IR, new THREE.BoxGeometry(0.13, 0.2 + 0.05 * (i % 2), 0.14), mixc(o.mat, "#ffffff", 0.25 + 0.12 * i), 0.008, true); bx.position.copy(at(x, -0.26 + 0.05 * (i % 2) * 0.5 + 0.0, -0.2)); bx.quaternion.copy(wall.quaternion); bx.userData.noOcc = true; });
  }
  if (comp === "shoulder") {   // his shoulder + upper arm in the foreground corner (outfit colour, no head: nothing covers a face); the forearms reach forward from it
    const sh = part(IR, new THREE.BoxGeometry(0.34, 0.3, 0.22), o.sleeve, 0.01, true); sh.name = "insert_shoulder"; sh.userData.noOcc = true;
    sh.position.copy(o.camFrom ?? at(0, 0, 3)).addScaledVector(toCam, -1.15).addScaledVector(rightC, -0.2).addScaledVector(upC, -0.42);
    sh.quaternion.setFromRotationMatrix(new THREE.Matrix4().makeBasis(rightC, upC, toCam)); sh.rotateZ(0.35);
  }
  const arms = [0, 1].map(() => {
    const g = new THREE.Group(); IR.add(g);
    const sl = part(g, new THREE.CylinderGeometry(0.125, 0.075, 1, 20), o.sleeve, 0.008, true), cuff = part(g, new THREE.CylinderGeometry(0.086, 0.086, 0.07, 20), "#f4f1ea", 0.006, true);
    const hand = part(g, new THREE.SphereGeometry(0.085, 14, 10), o.skin, 0.006, true), thumb = part(g, new THREE.SphereGeometry(0.035, 10, 8), o.skin, 0, true); thumb.position.set(0.05, 0.01, 0.03);
    [sl, cuff, hand, thumb].forEach((m) => { m.userData.noOcc = true; }); sl.userData.sleeve = true; sl.name = "forearm_sleeve"; cuff.name = "forearm_cuff"; hand.name = "forearm_hand"; thumb.name = "forearm_thumb"; return { sl, cuff, hand, thumb };
  });
  const up = new THREE.Vector3(0, 1, 0), H = o.H ?? 2, LF = 0.46 * H;
  // both forearms come up from the BOTTOM edge, mirrored (~12 deg out of vertical, a little toward the camera), a FIXED length each; a hand can only be as high as its forearm reaches from just below the frame edge
  const cdirs = COMP_ARMS[comp].map(([r, u, t]) => rightC.clone().multiplyScalar(r * sg).addScaledVector(upC, u).addScaledVector(toCam, t).normalize()) as [THREE.Vector3, THREE.Vector3];
  const dirs = o.dirs ?? (o.comp ? cdirs : [-1, 1].map((sg2) => new THREE.Vector3(sg2 * 0.2, -1, 0.3).normalize()) as [THREE.Vector3, THREE.Vector3]);
  // a hand can only be where its forearm still ends OUTSIDE the frame: along the edge the forearm leaves by (bottom: 0.52 H, a side: 0.33 H) the elbow must be past it
  const reach = (h: THREE.Vector3, i: number): THREE.Vector3 => {
    const n = dirs[i], nu = n.dot(upC), nr = n.dot(rightC), q = h.clone();
    const axis = Math.abs(nr) > Math.abs(nu) ? rightC.clone().multiplyScalar(Math.sign(nr)) : upC.clone().multiplyScalar(-1), lim = Math.abs(nr) > Math.abs(nu) ? 0.33 * H : 0.52 * H;
    const c = q.clone().sub(o.look).dot(axis) + LF * Math.abs(n.dot(axis));
    if (c < lim) q.addScaledVector(axis, lim - c);
    return q;
  };
  return { group: IR, set(a, b) {
    const hs = [a, b].map((h, i) => reach(h, i));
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
