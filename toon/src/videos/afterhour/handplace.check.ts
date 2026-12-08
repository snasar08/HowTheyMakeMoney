// deno run -A src/videos/afterhour/handplace.check.ts : the hands are in the frame, never inside the object, forearms leave through the bottom edge (Dec 8, hand_intersects + hands_empty tests)
import * as THREE from "three";
import { placeHands, handPen } from "./handplace";
let bad = 0; const eq = (c: boolean, m: string) => { if (!c) { bad++; console.log("FAIL", m); } };
const mk = (pos: number[], look: number[]) => { const c = new THREE.PerspectiveCamera(62, 9 / 16, 0.05, 60); c.position.set(pos[0], pos[1], pos[2]); c.up.set(0, 1, 0); c.lookAt(look[0], look[1], look[2]); c.updateMatrixWorld(true); c.updateProjectionMatrix(); return c; };
const proj = (c: THREE.PerspectiveCamera, p: THREE.Vector3) => p.clone().project(c);
let n = 0;
for (const cam of [[0.45, 2.3, -0.7], [-0.7, 2.0, -0.3], [0.9, 2.1, 1.6], [0, 3.2, 0.2], [-0.9, 2.4, 1.9]]) for (const w of [0.22, 0.42, 0.56]) for (const hgt of [0.1, 0.25]) {
  const c = mk(cam, [0, 0.9, 0.55]), box = new THREE.Box3(new THREE.Vector3(-w / 2, 0.86, 0.55 - w / 2), new THREE.Vector3(w / 2, 0.86 + hgt, 0.55 + w / 2));
  // grip targets deliberately INSIDE the box (the act's own targets sit at +-0.13 m of the object's centre)
  const pl = placeHands(c, new THREE.Vector3(-0.13, 0.95, 0.6), new THREE.Vector3(0.13, 0.95, 0.6), box, 0.86, 0.8);
  n++;
  pl.hands.forEach((h, i) => { const q = proj(c, h); eq(q.z < 1 && Math.abs(q.x) <= 1 && Math.abs(q.y) <= 1, `hand ${i} out of frame cam ${cam} w ${w}: ${q.x.toFixed(2)},${q.y.toFixed(2)}`);
    eq(handPen(h, box) <= 0.01, `hand ${i} inside the object by ${(handPen(h, box) * 100).toFixed(1)} cm cam ${cam} w ${w}`);
    const el = proj(c, h.clone().addScaledVector(pl.dirs[i], pl.lens[i])); eq(el.y < -1.05 || el.z > 1, `elbow ${i} inside the frame cam ${cam} w ${w}`); });
  eq(proj(c, pl.hands[0]).x < proj(c, pl.hands[1]).x, "arms cross");
}
console.log(bad ? `handplace: ${bad} FAILED of ${n} cases` : `handplace: ${n} cases ok`); if (bad) Deno.exit(1);
