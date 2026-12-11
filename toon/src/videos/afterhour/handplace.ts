// Dec 8: where the two rig hands go for a slanted insert camera (pure THREE maths, no canvas: handplace.check.ts runs it under deno).
// Rules (Sam, tea8: "the hands were missing from the inserts"): a hand is NEVER pushed off screen. It grips the object's LEFT / RIGHT side as the camera sees it, slides sideways along the grip
// (never far) only to leave the object's box, and the forearm (a fixed 0.46 x frame height; longer only if its elbow would still be inside the frame) enters from the BOTTOM edge.
import * as THREE from "three";

export type Placed = { hands: THREE.Vector3[]; dirs: THREE.Vector3[]; lens: number[] };
export const PEN_MIN = 0.002, PEN_AIM = 0.005, PEN_MAX = 0.008;   // a hand overlaps the object's part box by 2-8 mm (aim 5)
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
    const rr = new THREE.Vector3(e[0], 0, e[2]).normalize(), bb = new THREE.Vector3(e[8], 0, e[10]).normalize(), bad = (h: THREE.Vector3) => penOf(h) > PEN_MAX;
    hs.forEach((h, i) => { const h0 = h.clone(), sg = i === 0 ? -1 : 1;
      for (let it = 0; it < 45 && bad(h); it++) { h.addScaledVector(rr, sg * 0.01); if (!inFrame(cm, h, v)) { h.addScaledVector(rr, -sg * 0.01); break; } }
      for (let it = 0; it < 70 && bad(h); it++) { h.addScaledVector(bb, 0.01); if (!inFrame(cm, h, v)) { h.addScaledVector(bb, -0.01); break; } }
      if (bad(h) && inFrame(cm, h0, v)) h.copy(h0);   // no clean spot in the frame: stay on the grip point (the hand_intersects gate reports it)
      if (bad(h)) {   // Dec 11 (H9, tea228 shot 4, the sip: the hand sat 9.7 cm inside the cup's box, the two slides above found no way out): any direction, nearest first (8 around the camera's right / back axes, then straight up), in frame, until the hand is clear of the part boxes; the contact step below then settles it back onto the part
        let hit: THREE.Vector3 | null = null;
        for (let rad = 0.02; rad <= 0.3 && !hit; rad += 0.02) for (let k = 0; k < 8 && !hit; k++) { const an = (k * Math.PI) / 4, q = h0.clone().addScaledVector(rr, Math.cos(an) * rad).addScaledVector(bb, Math.sin(an) * rad); q.y = Math.max(q.y, tableY + 0.03); if (!bad(q) && inFrame(cm, q, v)) hit = q; }
        for (let up = 0.02; up <= 0.3 && !hit; up += 0.02) { const q = h0.clone(); q.y += up; if (!bad(q) && inFrame(cm, q, v)) hit = q; }
        if (hit) h.copy(hit);
      }
    });
  }
  if (has) {   // Dec 9 (hand_contact gate, tea9 tiles 1 + 5: hands BESIDE the saucer / cup): a hand must OVERLAP the object's part box by PEN_MIN..PEN_MAX (2-8 mm, the hand_intersects gate allows 1 cm): it slides straight to the part and settles PEN_AIM into it, in frame, never deeper
    hs.forEach((h) => { const { q, d } = nearest(h), pen = HAND_R - d;
      if (d > 1e-6 && (pen < PEN_MIN || pen > PEN_MAX)) { const h2 = h.clone().addScaledVector(q.clone().sub(h).normalize(), d - (HAND_R - PEN_AIM)); h2.y = Math.max(h2.y, tableY + 0.03); const p2 = penOf(h2); if (inFrame(cm, h2, v) && p2 >= PEN_MIN * 0.5 && p2 <= PEN_MAX) h.copy(h2); } });
  }
  // Dec 9 (tea9 tiles 3 + 15: a tube forearm across half the picture): a forearm has a FIXED length (BUILD's rule: 0.46 x the frame height at the product), never stretched to reach the edge. Each arm lies on the table (horizontal, so it never sinks into it)
  // and comes in from the nearest side: of 5 directions (toward the camera .. straight sideways) the one whose visible part on screen is shortest. The planner / gate (forearm_long: <= 1.6 x the hand's size) moves the camera when none is short enough.
  const rh = new THREE.Vector3(r.x, 0, r.z).normalize(), bh = new THREE.Vector3(bk.x, 0, bk.z).normalize(), p3 = new THREE.Vector3();
  const visLen = (h: THREE.Vector3, dir: THREE.Vector3) => { let ln = 0, prev = h.clone().project(cm); for (let i = 1; i <= 40; i++) { p3.copy(h).addScaledVector(dir, LF * i / 40).project(cm); if (p3.z > 1 || Math.abs(p3.x) > 1 || Math.abs(p3.y) > 1) return ln; ln += Math.hypot((p3.x - prev.x) * 9 / 32, (p3.y - prev.y) / 2); prev.copy(p3); } return ln; };
  const dirs2 = hs.map((h, i) => { const sg = i === 0 ? -1 : 1; let best = dirs[i], bl = 9;
    for (const th of [90, 70, 50, 30, 10, 110, 130]) { const a = (th * Math.PI) / 180, dd = bh.clone().multiplyScalar(Math.cos(a)).addScaledVector(rh, sg * Math.sin(a)).normalize(), l = visLen(h, dd); if (l < bl - 1e-6) { bl = l; best = dd; } }
    return best; });
  return { hands: hs, dirs: dirs2, lens: hs.map(() => LF) };
}
