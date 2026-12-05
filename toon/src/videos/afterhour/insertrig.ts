// Dec 4: the INSERT RIG, shared by every format that cuts to a hands-on close-up (ported from style-s4 acts/hands.ts, commits 6f4d020 + c8d922d: tabletop insert, room hidden, soft backdrop,
// two sleeved forearms in his outfit colour and skin tone entering from the frame edge). The person is hidden and replaced by the forearms: an arm can never float, a head is never half in frame.
// Rules that go with it (probe.ts + pipeline/quality_gates.py): object_cut (the object's box never touches the frame edge) and sleeve_over_object (a sleeve covers <= 10% of the object).
import * as THREE from "three";
import { toonMat, outline, canvasTex } from "./common";
import type { Char } from "./char";
import type { ActCtx } from "./acts/types";

export type InsertRig = { group: THREE.Group; /** a = left-hand target, b = right-hand target, world coordinates */ set: (a: THREE.Vector3, b: THREE.Vector3) => void };
const mixc = (a: string, b: string, k: number) => "#" + new THREE.Color(a).lerp(new THREE.Color(b), k).getHexString();
const part = (g: THREE.Object3D, geo: THREE.BufferGeometry, col: string, ink = 0) => { const m = new THREE.Mesh(geo, toonMat(col)); m.castShadow = true; m.receiveShadow = true; if (ink) outline(m, ink); g.add(m); return m; };

/** hide the person and the whole room (lights stay), then build the little stage: soft backdrop in the brand colour, a plain tabletop, two forearms.
 *  Call BEFORE the act creates its own groups (anything created afterwards is visible). `shoulders` = where the forearms run to (out through the frame edge). */
export function makeInsertRig(c: ActCtx, hero: Char, o: { sleeve: string; skin: string; mat: string; top: string; look: THREE.Vector3; tableY: number; shoulders: [THREE.Vector3, THREE.Vector3] }): InsertRig {
  hero.root.visible = false;
  c.root.children.forEach((ch) => { if (!(ch as THREE.Light).isLight) ch.visible = false; });
  const IR = new THREE.Group(); IR.userData.insertRig = true; c.root.add(IR);
  const bg = new THREE.Mesh(new THREE.SphereGeometry(9, 24, 16), new THREE.MeshBasicMaterial({ side: THREE.BackSide, toneMapped: false, fog: false, depthWrite: false, map: canvasTex(8, 256, (g) => {
    const gr = g.createLinearGradient(0, 0, 0, 256); gr.addColorStop(0, mixc(o.mat, "#ffffff", 0.55)); gr.addColorStop(0.5, mixc(o.mat, "#ffffff", 0.3)); gr.addColorStop(1, mixc(o.mat, "#000000", 0.3)); g.fillStyle = gr; g.fillRect(0, 0, 8, 256); }) }));
  bg.position.copy(o.look); IR.add(bg);
  const top = part(IR, new THREE.BoxGeometry(7, 0.06, 6), o.top, 0.02); top.position.set(o.look.x, o.tableY - 0.03, o.look.z); top.userData.noOcc = true;
  const arms = [0, 1].map(() => {
    const g = new THREE.Group(); IR.add(g);
    const sl = part(g, new THREE.CylinderGeometry(0.055, 0.055, 1, 20), o.sleeve, 0.008), cuff = part(g, new THREE.CylinderGeometry(0.064, 0.064, 0.06, 20), "#f4f1ea", 0.006);
    const hand = part(g, new THREE.SphereGeometry(0.062, 14, 10), o.skin, 0.006), thumb = part(g, new THREE.SphereGeometry(0.026, 10, 8), o.skin); thumb.position.set(0.05, 0.01, 0.03);
    [sl, cuff, hand, thumb].forEach((m) => { m.userData.noOcc = true; }); sl.userData.sleeve = true; return { sl, cuff, hand, thumb };
  });
  const up = new THREE.Vector3(0, 1, 0);
  return { group: IR, set(a, b) {
    [a, b].forEach((h, i) => {
      const e = h.clone().add(o.shoulders[i].clone().sub(h).multiplyScalar(5)), d = e.clone().sub(h), L = d.length(), A = arms[i], n = d.clone().normalize();
      A.hand.position.copy(h); A.thumb.position.copy(h).add(new THREE.Vector3(0.05, 0.01, 0.03));
      A.sl.position.copy(h).addScaledVector(d, 0.5); A.sl.scale.y = L; A.sl.quaternion.setFromUnitVectors(up, n);
      A.cuff.position.copy(h).addScaledVector(n, 0.07); A.cuff.quaternion.copy(A.sl.quaternion);
    });
  } };
}
