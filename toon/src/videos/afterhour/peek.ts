// Dec 11 (HANDS tea228 / lemonade229 / cocoa230, the coordinator's eye): two glitches the gates never saw.
//  1. PEEKING HEAD: a bystander in a booth / behind a counter whose BODY is hidden by the furniture while his head shows over it = a floating head. personVis() casts rays from the lens to the person's head and
//     torso and says how much of each is really seen; the act hides such a person for the shot (acts/hands.ts), the probe reports it (probe.ts out.peek), quality_gates fails peek_head.
//  2. UPSIDE-DOWN TEXT: a flat card / receipt / label (userData.txt, set by label() in acts/hands.ts) is drawn with its letters upside down or mirrored for the camera. textUp() measures where the letters' top points on
//     screen (degrees off screen-up, 0 = upright, 180 = upside down) and whether the plate faces the lens; flipText() turns a flat plate round its own normal by 180 degrees when it reads upside down.
import * as THREE from "three";

const chain = (o: THREE.Object3D) => { for (let p: THREE.Object3D | null = o; p; p = p.parent) if (!p.visible) return false; return true; };
const inside = (o: THREE.Object3D, root: THREE.Object3D) => { for (let p: THREE.Object3D | null = o; p; p = p.parent) if (p === root) return true; return false; };

/** every visible solid mesh of the scene (no glow, sky, shadow blob or transparent plate) the rays may hit */
export function solids(scene: THREE.Object3D, skip?: (o: THREE.Object3D) => boolean): THREE.Mesh[] {
  const out: THREE.Mesh[] = [];
  scene.traverse((o) => { const m = o as THREE.Mesh; if (!m.isMesh || !chain(o) || (skip && skip(o))) return; const mt = m.material as THREE.MeshBasicMaterial | undefined;
    if (mt && ((mt.transparent && mt.opacity < 0.5) || mt.side === THREE.BackSide || mt.blending === THREE.AdditiveBlending)) return; out.push(m); });
  return out;
}

/** share of the person's HEAD points and TORSO points the lens really sees (a ray reaches the point before any other solid), plus his world box. null = no drawn mesh */
export function personVis(cams: THREE.Vector3[], person: THREE.Object3D, cand: THREE.Mesh[]): { head: number; body: number; box: THREE.Box3 } | null {
  const bb = new THREE.Box3(), tb = new THREE.Box3();
  person.traverse((q) => { const m = q as THREE.Mesh; if (!m.isMesh || !chain(q)) return; const mt = m.material as THREE.MeshBasicMaterial | undefined; if (m.geometry.type === "CircleGeometry" && mt && mt.transparent) return; tb.setFromObject(m); if (!tb.isEmpty()) bb.union(tb); });
  if (bb.isEmpty()) return null;
  const h = bb.max.y - bb.min.y, c = bb.getCenter(new THREE.Vector3()), rc = new THREE.Raycaster();
  const others = cand.filter((m) => !inside(m, person));
  const seen = (cam: THREE.Vector3, y0: number, y1: number) => {
    let ok = 0, n = 0;
    for (const f of [0.15, 0.5, 0.85]) for (const ax of [-0.25, 0, 0.25]) { const y = y0 + (y1 - y0) * f, p = new THREE.Vector3(c.x + ax * (bb.max.x - bb.min.x), y, c.z + ax * (bb.max.z - bb.min.z)), d = p.clone().sub(cam), L = d.length();
      rc.set(cam, d.normalize()); rc.near = 0; rc.far = L - 0.04; n++; if (!rc.intersectObjects(others, false).length) ok++; }
    return ok / n;
  };
  let head = 0, body = 0; for (const cam of cams) { head = Math.max(head, seen(cam, bb.max.y - 0.2 * h, bb.max.y)); body = Math.max(body, seen(cam, bb.min.y + 0.3 * h, bb.min.y + 0.7 * h)); }
  return { head, body, box: bb };
}
export const PEEK_HEAD_MIN = 0.45, PEEK_BODY_MAX = 0.2;
/** the head shows over furniture that hides the body */
export const peeks = (v: { head: number; body: number } | null) => !!v && v.head >= PEEK_HEAD_MIN && v.body < PEEK_BODY_MAX;

/** a flat text plate (userData.txt): degrees the letters' top is turned away from screen-up (0 = upright, 90 = sideways, 180 = upside down), and 1 when the plate faces the lens (0 = its back: mirrored letters) */
export function textUp(o: THREE.Object3D, cam: THREE.Camera): { ang: number; front: number } | null {
  o.updateWorldMatrix(true, false); cam.updateMatrixWorld(true);
  const c = new THREE.Vector3().setFromMatrixPosition(o.matrixWorld), up = new THREE.Vector3().setFromMatrixColumn(o.matrixWorld, 1).normalize(), nz = new THREE.Vector3().setFromMatrixColumn(o.matrixWorld, 2).normalize();
  const a = c.clone().project(cam), b = c.clone().addScaledVector(up, 0.05).project(cam);
  if (a.z > 1 || b.z > 1) return null;
  const dx = (b.x - a.x) * (1080 / 1920), dy = b.y - a.y;      // the frame is 9:16: NDC x is narrower on screen
  if (Math.hypot(dx, dy) < 1e-4) return null;
  const ang = Math.abs(Math.atan2(dx, dy)) * 180 / Math.PI, front = nz.dot(cam.position.clone().sub(c)) > 0 ? 1 : 0;
  return { ang, front };
}

/** turn every flat text plate that reads upside down for the camera round its own normal by 180 degrees (the plate's centre stays, so it stays inside its card) */
export function flipText(scene: THREE.Object3D, cam: THREE.Camera, limit = 110): number {
  let n = 0; scene.updateMatrixWorld(true);
  scene.traverse((o) => { if (!o.userData.txt || !chain(o)) return; const t = textUp(o, cam); if (t && t.front && t.ang > limit) { o.rotateZ(Math.PI); n++; } });
  return n;
}
