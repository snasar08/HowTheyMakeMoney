// Dec 8: where the two rig hands go for a slanted insert camera (pure THREE maths, no canvas: handplace.check.ts runs it under deno).
// Rules (Sam, tea8: "the hands were missing from the inserts"): a hand is NEVER pushed off screen. It grips the object's LEFT / RIGHT side as the camera sees it, slides sideways along the grip
// (never far) only to leave the object's box, and the forearm (a fixed 0.46 x frame height; longer only if its elbow would still be inside the frame) enters from the BOTTOM edge.
import * as THREE from "three";

export type Placed = { hands: THREE.Vector3[]; dirs: THREE.Vector3[]; lens: number[] };
export const HAND_R = 0.085, THUMB_R = 0.035, THUMB_OFF = new THREE.Vector3(0.07, 0.015, 0.05);
const inFrame = (cm: THREE.PerspectiveCamera, h: THREE.Vector3, v: THREE.Vector3) => { v.copy(h).project(cm); return v.z < 1 && Math.abs(v.x) < 0.95 && v.y > -0.95 && v.y < 0.9; };

/** the deepest a hand / thumb sphere sits inside the object's world box (0 = outside or touching): the same measure as the probe's handPen */
export function handPen(h: THREE.Vector3, box: THREE.Box3): number {
  const tq = new THREE.Vector3(), pen = (c: THREE.Vector3, rad: number) => { tq.copy(c).clamp(box.min, box.max); const d = c.distanceTo(tq); if (d > 1e-6) return Math.max(0, rad - d); return rad + Math.min(c.x - box.min.x, box.max.x - c.x, c.y - box.min.y, box.max.y - c.y, c.z - box.min.z, box.max.z - c.z); };
  return Math.max(pen(h, HAND_R), pen(h.clone().add(THUMB_OFF), THUMB_R));
}

/** a, b = the act's two hand targets (world); box = the object's world box (null when none / while fitting); LF = the forearm length */
export function placeHands(cm: THREE.PerspectiveCamera, a: THREE.Vector3, b: THREE.Vector3, box: THREE.Box3 | null, tableY: number, LF: number): Placed {
  cm.updateMatrixWorld(true); const e = cm.matrixWorld.elements, r = new THREE.Vector3(e[0], e[1], e[2]), u = new THREE.Vector3(e[4], e[5], e[6]), bk = new THREE.Vector3(e[8], e[9], e[10]), v = new THREE.Vector3();
  const dirs = [-1, 1].map((sg) => u.clone().multiplyScalar(-1).addScaledVector(r, sg * 0.22).addScaledVector(bk, 0.1).normalize());
  let ta = a, tb = b;
  if (a.dot(r) > b.dot(r)) { ta = b; tb = a; }       // the target further left on screen goes to the left forearm (arms never cross)
  const has = !!box && !box.isEmpty();
  // Dec 9: hands are judged against the object's real MESH boxes (box.parts, set by acts/hands.ts), not only the union box: a hand holding a tea bag's string touches the string, whatever the cup under it spans
  const parts = (box as (THREE.Box3 & { parts?: THREE.Box3[] }) | null)?.parts?.filter((b) => !b.isEmpty()) ?? [];
  const penOf = (h: THREE.Vector3) => (parts.length ? parts.reduce((m, b) => Math.max(m, handPen(h, b)), 0) : handPen(h, box!));
  const nearest = (h: THREE.Vector3) => { const cands = parts.length ? parts : [box!]; return cands.reduce((bs, b) => { const q = h.clone().clamp(b.min, b.max), d = h.distanceTo(q); return d < bs.d ? { q, d } : bs; }, { q: h.clone(), d: 9 }); };
  if (has) {   // a hand in front of the object (inside its screen width, nearer the camera than its centre) slides sideways to the object's edge (<= 0.14 m): it never hides the front of the object
    const ctr = box!.getCenter(new THREE.Vector3()); let lo = 9, hi = -9;
    for (const x of [box!.min.x, box!.max.x]) for (const y of [box!.min.y, box!.max.y]) for (const z of [box!.min.z, box!.max.z]) { const d = v.set(x, y, z).sub(ctr).dot(r); lo = Math.min(lo, d); hi = Math.max(hi, d); }
    const side = (h: THREE.Vector3, sg: number) => { const rel = h.clone().sub(ctr), s = rel.dot(r), inFront = rel.dot(bk) > 0.02;
      if (parts.length && nearest(h).d - HAND_R <= 0.03) return h;      // already gripping a part: it stays on it
      if (!inFront || s < lo - 0.02 || s > hi + 0.02) return h;
      const want = sg < 0 ? lo - 0.07 : hi + 0.07, mv = Math.max(-0.14, Math.min(0.14, want - s)); return h.clone().addScaledVector(r, mv); };
    ta = side(ta, -1); tb = side(tb, 1);
  }
  const hs = [ta, tb].map((h) => { const q = h.clone(); q.y = Math.max(q.y, tableY + 0.03); return q; });
  if (has) {   // a hand never sits INSIDE the object (hand_intersects gate, 1 cm): slide it along the camera's right axis, its own side, while it stays in the frame; then a little toward the camera
    const rr = new THREE.Vector3(e[0], 0, e[2]).normalize(), bb = new THREE.Vector3(e[8], 0, e[10]).normalize(), bad = (h: THREE.Vector3) => penOf(h) > 0.002;
    hs.forEach((h, i) => { const h0 = h.clone(), sg = i === 0 ? -1 : 1;
      for (let it = 0; it < 45 && bad(h); it++) { h.addScaledVector(rr, sg * 0.01); if (!inFrame(cm, h, v)) { h.addScaledVector(rr, -sg * 0.01); break; } }
      for (let it = 0; it < 70 && bad(h); it++) { h.addScaledVector(bb, 0.01); if (!inFrame(cm, h, v)) { h.addScaledVector(bb, -0.01); break; } }
      if (bad(h) && inFrame(cm, h0, v)) h.copy(h0);   // no clean spot in the frame: stay on the grip point (the hand_intersects gate reports it)
    });
  }
  if (has) {   // Dec 9 (hand_contact gate, Sam: "the hands never touch anything"): a hand that ended up more than ~1 cm off the object slides straight onto its surface (a 4 mm gap), while it stays in frame and never inside the box
    hs.forEach((h) => { const { q, d } = nearest(h), gap = d - HAND_R;
      if (d > 1e-6 && gap > 0.012) { const h2 = h.clone().addScaledVector(q.clone().sub(h).normalize(), gap - 0.004); h2.y = Math.max(h2.y, tableY + 0.03); if (inFrame(cm, h2, v) && penOf(h2) <= 0.002) h.copy(h2); } });
  }
  const lens = hs.map((h, i) => { let L = LF; for (let it = 0; it < 90; it++) { v.copy(h).addScaledVector(dirs[i], L).project(cm); if (v.y < -1.06 || v.z > 1) break; L += 0.05; } return L; });
  return { hands: hs, dirs, lens };
}
