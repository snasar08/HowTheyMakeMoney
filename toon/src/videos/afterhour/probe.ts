// RENDER PROBE (Dec 4, shared by every style). The plan can say anything; this measures the REAL three.js scene + camera of the frame that is being drawn:
//   hero screen box (height %, inside the frame), occluders (a mesh in front of the hero covering > 8% of the frame), a sit pose with no seat under him,
//   limb motion over the last 0.6 s (idle detection: the act's tick() is a pure function of t, so the earlier pose is re-evaluated, then restored), text panels fully on screen.
// Ah.tsx calls probeFrame() at the end of every frame it draws when the props carry `probe` (stills.mjs always sets it; cloud renders set AH_PROBE=1) and logs one
// "AHPROBE {json}" line per frame; stills.mjs / frames.mjs collect them into <prefix>probe.json; pipeline/quality_gates.py reads that sidecar.
import * as THREE from "three";
import type { Char } from "./char";
import { cardTextFrac } from "./cards";

export type ProbeIn = {
  frame: number; shot: number; scene: THREE.Scene; cam: THREE.PerspectiveCamera; hero: Char | undefined; heroPose: string | undefined;
  /** pose the shot (hero, act, props) at shot-time t; the probe calls it with earlier times and finally with `tl` again */ poseAt: (t: number) => void; tl: number; /** Dec 10 round 2: report the idle measure at every 0.1 s of the act (pipeline/act_motion.py calibrate) */ scan?: boolean; /** Dec 12 (L32): with scan, also report the hands (body frame) + root every 1/30 s: pipeline/act_loops.py finds the period an act repeats seamlessly */ trace?: boolean; /** Dec 12 (L30): last act time of the scan (default 6.5) */ scanTo?: number; /** Dec 11 (L18): the shot time at the LAST frame of this cut: the idle window that ENDS the cut is judged too */ tEnd?: number;
  cards: THREE.Object3D[]; /** an explicit-camera cutaway on an object: no hero-size rules */ insert?: boolean; /** a product insert: the product / card / idle rules still apply */ pins?: boolean; /** a LIVE picture-cycle cut: an insert whose face is still tested against the cards */ pic?: boolean; /** which picture (wide / crowd / face / hand / prop) */ picKind?: string; /** fans stand between the lens and the stage (the crowd rules apply) */ crowd?: boolean;
};
const V = new THREE.Vector3(), BIG = 6.0;
/** Dec 7: a blanket group name ("build_act", "group", "act") does not NAME an object: the previous helper silenced unnamed_big_object by naming every act group; only a name that says WHAT the thing is counts */
const GENERIC_NAME = /^(build_?act|act|group|root|object|obj|mesh|node|scene|holder|container|stuff|thing|props?)\d*$/i;
const corners = (bb: THREE.Box3) => { const o: THREE.Vector3[] = []; for (const x of [bb.min.x, bb.max.x]) for (const y of [bb.min.y, bb.max.y]) for (const z of [bb.min.z, bb.max.z]) o.push(new THREE.Vector3(x, y, z)); return o; };
const ndcBox = (bb: THREE.Box3, cam: THREE.Camera) => {
  let x0 = 9, x1 = -9, y0 = 9, y1 = -9, front = true;
  for (const c of corners(bb)) { V.copy(c).project(cam); if (V.z > 1) front = false; x0 = Math.min(x0, V.x); x1 = Math.max(x1, V.x); y0 = Math.min(y0, V.y); y1 = Math.max(y1, V.y); }
  return { x0, x1, y0, y1, front };
};
/** Dec 11 (messi 5, cloud 48730028237: subject_occluded 73-75%, the deal partner stood between the lens and him): the gate's OWN subject ray-cast (how much of his head + upper body in the frame is unoccluded), callable by the camera solver (buildroom.pairFix) as well as by the probe. `cards` = 2D card plates that never count as occluders */
export const subjectCast = (scene: THREE.Object3D, heroRoot: THREE.Object3D, cam: THREE.Camera, cards: Set<THREE.Object3D> = new Set()): { vis: number; occ: number; out: number; hvis: number; hocc: number; hout: number } => {
  scene.updateMatrixWorld(true); cam.updateMatrixWorld(true);
  const heroBox = new THREE.Box3(), mb = new THREE.Box3();
  heroRoot.traverse((o) => { const m = o as THREE.Mesh; if (!m.isMesh || !visibleChain(o)) return; mb.setFromObject(m); if (!mb.isEmpty()) heroBox.union(mb); });
  const hb = ndcBox(heroBox, cam), hg = heroRoot.userData.headGroup as THREE.Object3D | undefined, heroSet = new Set<THREE.Object3D>(); heroRoot.traverse((o) => heroSet.add(o));
  const rc = new THREE.Raycaster(), hm: THREE.Mesh[] = [], om: THREE.Mesh[] = [], nd = new THREE.Vector2();
  scene.traverse((o) => { const m = o as THREE.Mesh; if (!m.isMesh || !visibleChain(o) || (m as unknown as { isInstancedMesh?: boolean }).isInstancedMesh) return; if (heroSet.has(o)) { hm.push(m); return; }
    const mt = m.material as THREE.MeshBasicMaterial | undefined; if (m.userData.noOcc || m.userData.popup || cards.has(o) || (mt && !Array.isArray(mt) && ((mt.transparent && mt.opacity < 0.9) || mt.side === THREE.BackSide))) return;
    om.push(m); });
  const NX = 14, NY = 26, yCut = heroBox.min.y + 0.45 * (heroBox.max.y - heroBox.min.y); let vis = 0, occ = 0, outF = 0, hvis = 0, hocc = 0, hout = 0;      // the subject = his head and upper body (his legs behind his own table are the act)
  for (let iy = 0; iy < NY; iy++) for (let ix = 0; ix < NX; ix++) {
    const x = hb.x0 + ((ix + 0.5) / NX) * (hb.x1 - hb.x0), y = hb.y0 + ((iy + 0.5) / NY) * (hb.y1 - hb.y0); nd.set(x, y); rc.setFromCamera(nd, cam);
    const h1 = rc.intersectObjects(hm, false)[0]; if (!h1 || h1.point.y < yCut) continue;
    let isHead = false; if (hg) for (let q: THREE.Object3D | null = h1.object; q; q = q.parent) if (q === hg) { isHead = true; break; }
    if (Math.abs(x) > 1 || Math.abs(y) > 1) { outF++; if (isHead) hout++; continue; }
    const o1 = rc.intersectObjects(om, false)[0], blocked = !!o1 && o1.distance < h1.distance - 0.03;
    if (blocked) { occ++; if (isHead) hocc++; } else { vis++; if (isHead) hvis++; }
  }
  return { vis, occ, out: outF, hvis, hocc, hout };
};
/** true when the subject AND his head are >= minVis unoccluded (the gate's SUBJ_VISIBLE, with a margin) */
export const subjectFit = (scene: THREE.Object3D, heroRoot: THREE.Object3D, cam: THREE.Camera, minVis: number): boolean => {
  const s = subjectCast(scene, heroRoot, cam), n = s.vis + s.occ, hn = s.hvis + s.hocc;
  return !(n && s.vis / n < minVis) && !(hn && s.hvis / hn < minVis);
};
/** Dec 11 (oprah 12 / 13, cloud 48717244822: bystander_big 37% / face_cut although buildroom.pairFix framed the pair): the gate's OWN two bystander measures, callable by the camera solver: every other person's box (all visible meshes, world AABB) covers <= maxArea of the frame, and his head box (top 30% of the AABB) lies inside +-margin */
export const bystanderFit = (root: THREE.Object3D, heroRoot: THREE.Object3D, cam: THREE.Camera, maxArea: number, margin: number): boolean => {
  let ok = true;
  root.updateMatrixWorld(true); cam.updateMatrixWorld(true);
  root.traverse((o) => {
    if (!ok || !o.userData.char || o === heroRoot || !visibleChain(o)) return;
    const bb = new THREE.Box3(), ba = new THREE.Box3();
    o.traverse((q) => { const m = q as THREE.Mesh; if (!m.isMesh || !visibleChain(q)) return; const b2 = new THREE.Box3().setFromObject(m); if (b2.isEmpty()) return; bb.union(b2); const mt = m.material as THREE.MeshBasicMaterial | undefined; if (!(mt && !Array.isArray(mt) && mt.transparent)) ba.union(b2); });
    if (bb.isEmpty()) return;
    const h = bb.max.y - bb.min.y, hn = ndcBox(new THREE.Box3(new THREE.Vector3(bb.min.x, bb.max.y - 0.3 * h, bb.min.z), bb.max.clone()), cam);
    if (hn.front && (hn.x0 < -margin || hn.x1 > margin || hn.y1 > margin)) ok = false;
    if (!ba.isEmpty()) { const nb = ndcBox(ba, cam); if (nb.front) { const a = (Math.max(0, Math.min(1, nb.x1) - Math.max(-1, nb.x0)) * Math.max(0, Math.min(1, nb.y1) - Math.max(-1, nb.y0))) / 4; if (a > maxArea) ok = false; } }
  });
  return ok;
};
/** Dec 11 (L7, jokic 17 face_cut: a room person half out of the frame; messi 5 / oprah 3 / 4 subject_occluded): ONE camera test = the gate's own measures on the real scene: nobody else's face is cut by the frame edge (the probe's faceCut rule: head box 5-95% inside), no bystander covers more than maxArea,
 *  the subject (head + upper body) is >= minVis unoccluded (subjectCast). Used by the renderer's clearCam sweep so a lens is never put where something stands in front of him or cuts a face. Returns a score (1 = every test holds, lower = worse; the best candidate wins when none is clean). */
export const camScore = (root: THREE.Object3D, heroRoot: THREE.Object3D, cam: THREE.Camera, minVis: number, maxArea: number, cards: Set<THREE.Object3D> = new Set(), info?: { hout: number }): number => {
  root.updateMatrixWorld(true); cam.updateMatrixWorld(true);
  let cut = 0, big = 0;
  root.traverse((o) => {
    if (!o.userData.char || o === heroRoot || !visibleChain(o)) return;
    const bb = new THREE.Box3(), ba = new THREE.Box3();
    o.traverse((q) => { const m = q as THREE.Mesh; if (!m.isMesh || !visibleChain(q)) return; const b2 = new THREE.Box3().setFromObject(m); if (b2.isEmpty()) return; bb.union(b2); const mt = m.material as THREE.MeshBasicMaterial | undefined; if (!(mt && !Array.isArray(mt) && mt.transparent)) ba.union(b2); });
    if (bb.isEmpty()) return;
    const h = bb.max.y - bb.min.y, nb = ndcBox(new THREE.Box3(new THREE.Vector3(bb.min.x, bb.max.y - 0.3 * h, bb.min.z), bb.max.clone()), cam);
    const inX = Math.min(1, nb.x1) - Math.max(-1, nb.x0), inY = Math.min(1, nb.y1) - Math.max(-1, nb.y0), fr = nb.front && inX > 0 && inY > 0 ? (inX * inY) / Math.max(1e-6, (nb.x1 - nb.x0) * (nb.y1 - nb.y0)) : 0;
    if (fr > 0.03 && fr < 0.97) cut++;
    if (!ba.isEmpty()) { const q2 = ndcBox(ba, cam); if (q2.front) big = Math.max(big, (Math.max(0, Math.min(1, q2.x1) - Math.max(-1, q2.x0)) * Math.max(0, Math.min(1, q2.y1) - Math.max(-1, q2.y0))) / 4); }
  });
  const s = subjectCast(root, heroRoot, cam, cards), n = s.vis + s.occ, hn = s.hvis + s.hocc, v = n ? s.vis / n : 1, hv = hn ? s.hvis / hn : 1;
  if (info) info.hout = s.hout / Math.max(1, s.hvis + s.hocc + s.hout);      // Dec 11 (L9): the share of his head outside the frame (the renderer's last-word sweep never moves a lens where more of it is cut)
  let sc = Math.min(1, v / minVis, hv / minVis);
  if (cut) sc = Math.min(sc, 0.5);
  { const sk = heroRoot.userData.skull as THREE.Object3D | undefined;      // Dec 12 (L29, messi 7 / oprah 16: face_cut, a mid / wide whose head box touched the frame edge): the gate's own head box (skull + hair) must lie inside +-0.965, else the lens is not clean (clearCam dollies back)
    if (sk) { const hx = new THREE.Box3().setFromObject(sk); hx.max.y += 0.12;
      if (!hx.isEmpty()) { const nb = ndcBox(hx, cam), inX = Math.min(1, nb.x1) - Math.max(-1, nb.x0), inY = Math.min(1, nb.y1) - Math.max(-1, nb.y0);
        if (nb.front && inX > 0 && inY > 0 && Math.max(nb.y1, -nb.y0, -nb.x0, nb.x1) > 0.965) sc = Math.min(sc, 0.7); } } }
  if (occluderList(root, heroRoot, cam, cards).length) sc = Math.min(sc, 0.55);      // Dec 11 (L9): the gate's occlusion rule (a set box over > 8% of the frame between the lens and him)
  if (big > maxArea) sc = Math.min(sc, 0.6 * maxArea / big);
  return sc;
};
/** Dec 11 (L7, taylor 11 / messi 16: a wide of count_cash from 24 deg above showed the top of her head): how many degrees his face (head local +z) points BELOW the horizontal (a head bent over cash / a desk reads positive); the gate's top_down adds it to the lens elevation */
export const headPitch = (root: THREE.Object3D): number => {
  const hg = root.userData.headGroup as THREE.Object3D | undefined; if (!hg) return 0;
  hg.updateWorldMatrix(true, false); const fw = new THREE.Vector3(0, 0, 1).transformDirection(hg.matrixWorld);
  return +(Math.asin(Math.max(-1, Math.min(1, -fw.y))) * 180 / Math.PI).toFixed(0);
};
/** Dec 11 (L7): the act's WORK piece (userData.work: the signing paper) as the gate sees it: its share of the frame and how squarely it faces the lens; null when the scene has none. Shared by the probe (sit_idle) and the renderer's clearCam */
export const workStats = (scene: THREE.Object3D, cam: THREE.Camera): { n: number; share: number; face: number; vis: boolean } | null => {
  const wk: THREE.Object3D[] = []; scene.traverse((o) => { if (o.userData.work) wk.push(o); });
  if (!wk.length) return null;
  let share = 0, face = 0, vis = false;
  for (const o of wk) { if (!visibleChain(o)) continue; vis = true; const bb = new THREE.Box3().setFromObject(o); if (bb.isEmpty()) continue; const nb = ndcBox(bb, cam); if (!nb.front) continue;
    const w = Math.max(0, Math.min(1, nb.x1) - Math.max(-1, nb.x0)), h = Math.max(0, Math.min(1, nb.y1) - Math.max(-1, nb.y0)), c0 = bb.getCenter(new THREE.Vector3()), nrm = new THREE.Vector3(0, 0, 1).applyQuaternion(o.getWorldQuaternion(new THREE.Quaternion())), fc = Math.abs(nrm.dot(cam.position.clone().sub(c0).normalize()));
    if ((w * h) / 4 > share) { share = (w * h) / 4; face = fc; } }
  return { n: wk.length, share, face, vis };
};
/** a flat plate (a card) projected by its own corners: a world-axis box of a plate turned to a yawed camera over-states its size */
const ndcPlate = (m: THREE.Mesh, cam: THREE.Camera) => {
  m.updateWorldMatrix(true, false); m.geometry.computeBoundingBox(); const g = m.geometry.boundingBox!;
  let x0 = 9, x1 = -9, y0 = 9, y1 = -9, front = true;
  for (const c of corners(g)) { V.copy(c).applyMatrix4(m.matrixWorld).project(cam); if (V.z > 1) front = false; x0 = Math.min(x0, V.x); x1 = Math.max(x1, V.x); y0 = Math.min(y0, V.y); y1 = Math.max(y1, V.y); }
  return { x0, x1, y0, y1, front };
};
/** Dec 11 (L8): the screen rectangle of a text plate's LETTERS (canvasTex records userData.textUV), not of the whole plate: a name plate 5.6 m wide whose 1.5 m of text sits at the frame edge is a CUT label, whatever the transparent plate does. null = no record / not a plain plane */
export const textNdc = (o: THREE.Object3D, cam: THREE.Camera) => {
  const m = o as THREE.Mesh, mt = m.material as THREE.MeshBasicMaterial | undefined, uv = mt && !Array.isArray(mt) && mt.map ? (mt.map.userData?.textUV as number[] | undefined) : undefined, gp = (m.geometry as THREE.PlaneGeometry | undefined)?.parameters;
  if (!uv || !gp || (m.geometry as THREE.BufferGeometry).type !== "PlaneGeometry") return null;
  m.updateWorldMatrix(true, false); let x0 = 9, x1 = -9, y0 = 9, y1 = -9, front = true;
  for (const [cu, cv] of [[uv[0], uv[1]], [uv[2], uv[1]], [uv[0], uv[3]], [uv[2], uv[3]]]) { V.set((cu - 0.5) * gp.width, (0.5 - cv) * gp.height, 0).applyMatrix4(m.matrixWorld).project(cam); if (V.z > 1) front = false; x0 = Math.min(x0, V.x); x1 = Math.max(x1, V.x); y0 = Math.min(y0, V.y); y1 = Math.max(y1, V.y); }
  return { x0, x1, y0, y1, front };
};
const visibleChain = (o: THREE.Object3D) => { for (let p: THREE.Object3D | null = o; p; p = p.parent) if (!p.visible) return false; return true; };

/** Dec 7: the FACE as a screen rectangle (NDC): the head sphere (0.48 m) round his mouth, projected at the mouth's depth. Ah.tsx places the overlay cards with it, the probe gate tests the real card rects against it. */
export const FACE_R = 0.48;
export function faceNdc(hero: Char, cam: THREE.PerspectiveCamera, r = FACE_R): [number, number, number, number] | null {
  cam.updateMatrixWorld(true); const fw = new THREE.Vector3(0, 0, -1).transformDirection(cam.matrixWorld), mp = hero.mouth(), tf = Math.tan((cam.fov * Math.PI) / 360);
  const dist = Math.max(0.5, mp.clone().sub(cam.position).dot(fw)), v = new THREE.Vector3(mp.x, mp.y + 0.1, mp.z).project(cam);
  if (v.z > 1) return null;
  const rx = r / (dist * tf * cam.aspect), ry = r / (dist * tf);
  return [v.x - rx, v.y - ry, v.x + rx, v.y + ry];
}
/** a text-bearing in-world mesh (a sign, banner, wall name, screen caption): its canvas texture saw fillText (common.ts canvasTex) or it is flagged wall text. Cards / popups are judged by their own rules. */
export const isWorldText = (o: THREE.Object3D): boolean => { const m = o as THREE.Mesh; if (!m.isMesh || o.userData.popup || o.userData.card || o.userData.char) return false;
  const mt = m.material as THREE.MeshBasicMaterial | undefined; return !!(o.userData.walltext || o.userData.wallText || (mt && !Array.isArray(mt) && mt.map && mt.map.userData && mt.map.userData.hasText)); };

/** Dec 4 (Chipotle: "CHIPOTL" / "TLE" on the walls): wall text and badge plates (userData.wallText) are WHOLE or ABSENT. Every frame, one that is not fully inside the frame is hidden. */
export function hideClippedWallText(scene: THREE.Scene, cam: THREE.Camera) {
  scene.updateMatrixWorld(true); cam.updateMatrixWorld(true);
  let n = 0, hid = 0; const vis: unknown[] = [];
  scene.traverse((o) => {
    if (o.userData.popup && (o as THREE.Mesh).isMesh && visibleChain(o)) {      // Dec 12 (L29, jokic 9 text_off_screen: the SWISH popup 1.9 - 3.0 above the frame top): an act popup is whole or absent too (the gate counts every popup box that is not fully inside)
      const bp = new THREE.Box3().setFromObject(o); if (!bp.isEmpty()) { const np = ndcBox(bp, cam); if (!np.front || np.x0 < -1 || np.x1 > 1 || np.y0 < -1 || np.y1 > 1) { o.visible = false; hid++; } }
      return; }
    const flagged = !!o.userData.wallText;
    if (!flagged) {      // Dec 7 (Sam, Taylor: "ERAS T" sign cut at the frame edge): EVERY in-world text mesh is whole or absent, not only the flagged wall names
      if (!isWorldText(o)) return;
      if (o.userData.edgeHid) { o.visible = true; o.userData.edgeHid = false; } else if (!visibleChain(o)) return;
      const bb2 = new THREE.Box3().setFromObject(o); if (bb2.isEmpty()) return; const nb2 = textNdc(o, cam) ?? ndcBox(bb2, cam);
      if (nb2.front && nb2.x0 >= -1 && nb2.x1 <= 1 && nb2.y0 >= -1 && nb2.y1 <= 1) return;
      const inX = Math.min(1, nb2.x1) - Math.max(-1, nb2.x0), inY = Math.min(1, nb2.y1) - Math.max(-1, nb2.y0), full = Math.max(1e-6, (nb2.x1 - nb2.x0) * (nb2.y1 - nb2.y0));
      if (nb2.front && inX > 0 && inY > 0 && (inX * inY) / full < 0.98 && full < 3.2) { o.visible = false; o.userData.edgeHid = true; hid++; }       // partly in the frame (not a wall-sized plane): hidden whole
      return;
    }
    n++; o.visible = true; const bb = new THREE.Box3().setFromObject(o); if (bb.isEmpty()) return;
    const nb = ndcBox(bb, cam); if (!nb.front || nb.x0 < -0.96 || nb.x1 > 0.96 || nb.y0 < -0.96 || nb.y1 > 0.96) { o.visible = false; hid++; } else vis.push([nb.x0, nb.x1, nb.y0, nb.y1].map((v) => +v.toFixed(2)));
  });
  scene.userData.wallTextStat = { n, hidden: hid, vis: vis };
}

/** Dec 11 (L9, messi 11: a set box 2.7 m from the lens covered 15% of the frame, the renderer's camera never tested it): the gate's occlusion measure as a function - any visible mesh nearer than the hero whose screen box covers > 8% of the frame and overlaps the hero box. probeFrame reports it, camScore (the renderer's clearCam sweep) rejects lenses that have one. */
export const occluderList = (scene: THREE.Object3D, heroRoot: THREE.Object3D, cam: THREE.Camera, cardSet: Set<THREE.Object3D>): { name: string; area: number; dist: number }[] => {
  scene.updateMatrixWorld(true); cam.updateMatrixWorld(true);
  const heroBox = new THREE.Box3(), mb = new THREE.Box3();
  heroRoot.traverse((o) => { const m = o as THREE.Mesh; if (!m.isMesh || !visibleChain(o)) return; mb.setFromObject(m); if (mb.isEmpty()) return; heroBox.union(mb); });
  const hb = ndcBox(heroBox, cam), hero = { root: heroRoot };
  const heroSet = new Set<THREE.Object3D>(); hero.root.traverse((o) => heroSet.add(o));
  const heroDist = cam.position.distanceTo(heroBox.getCenter(new THREE.Vector3())), occ: { name: string; area: number; dist: number }[] = [];
  scene.traverse((o) => {
    const m = o as THREE.Mesh; if (!m.isMesh || heroSet.has(o) || !visibleChain(o) || cardSet.has(o)) return;
    const mat = m.material as THREE.MeshBasicMaterial | undefined; if (mat && mat.transparent && mat.opacity < 0.5) return;
    if (m.userData.noOcc || (m as unknown as { isInstancedMesh?: boolean }).isInstancedMesh) return;
    for (let q: THREE.Object3D | null = o; q; q = q.parent) if (q.userData.product) return;      // a held product is judged by face_covered, not as a generic occluder
    const bb = new THREE.Box3().setFromObject(m); if (bb.isEmpty()) return;
    const sz = bb.getSize(new THREE.Vector3()); if (Math.max(sz.x, sz.y, sz.z) > BIG) return;      // floors / walls / skies are not occluders
    if (bb.max.y < heroBox.min.y + 0.35) return;                                                    // flat floor art (the centre circle, rugs) is under his feet, not in front of him
    const near = cam.position.distanceTo(bb.getCenter(new THREE.Vector3())); if (near >= heroDist - 0.2) return;
    let far = 0; for (const c of corners(bb)) far = Math.max(far, cam.position.distanceTo(c)); if (far > heroDist + 0.3) return;   // a wall / screen BEHIND him has far corners beyond him
    const nb = ndcBox(bb, cam); if (!nb.front) return;
    const w = Math.max(0, Math.min(1, nb.x1) - Math.max(-1, nb.x0)), h = Math.max(0, Math.min(1, nb.y1) - Math.max(-1, nb.y0)), area = (w * h) / 4;
    if (area < 0.08) return;
    if (nb.x0 < hb.x1 && nb.x1 > hb.x0 && nb.y0 < hb.y1 && nb.y1 > hb.y0) occ.push({ name: (m.name || m.parent?.name || m.geometry?.type || "mesh").toString().slice(0, 24), area: +area.toFixed(3), dist: +near.toFixed(2) });
  });
  return occ.sort((a, b) => b.area - a.area).slice(0, 4);
};
export function probeFrame(p: ProbeIn) {
  const { scene, cam, hero } = p;
  scene.updateMatrixWorld(true); cam.updateMatrixWorld(true); cam.updateProjectionMatrix();
  const out: Record<string, unknown> = { f: p.frame, shot: p.shot, pose: p.heroPose, ...(p.insert ? { insert: true } : {}), ...(p.pins ? { pins: true } : {}), ...(p.picKind ? { pic: p.picKind } : {}), ...(p.crowd ? { crowd: true } : {}) };
  if (!hero) { console.log("AHPROBE " + JSON.stringify({ ...out, hero: null })); return; }
  // his box: VISIBLE meshes only (hidden helpers / shadow blobs / far-off sprites must not stretch it)
  const heroBox = new THREE.Box3(), mb = new THREE.Box3(); let low = ""; let lowY = 9;
  hero.root.updateMatrixWorld(true);
  hero.root.traverse((o) => { const m = o as THREE.Mesh; if (!m.isMesh || !visibleChain(o)) return; mb.setFromObject(m); if (mb.isEmpty()) return; heroBox.union(mb); if (mb.min.y < lowY) { lowY = mb.min.y; low = (m.name || m.parent?.name || m.geometry.type) + ""; } });
  const hb = ndcBox(heroBox, cam), heroH = Math.max(0, Math.min(1, hb.y1) - Math.max(-1, hb.y0)) / 2;
  // inside the frame = head + torso on screen: top edge inside, centre inside, and >= 55% of his box visible (a medium shot may crop the legs)
  const bw = Math.max(1e-6, hb.x1 - hb.x0), bh = Math.max(1e-6, hb.y1 - hb.y0), vis = (Math.max(0, Math.min(1, hb.x1) - Math.max(-1, hb.x0)) * Math.max(0, Math.min(1, hb.y1) - Math.max(-1, hb.y0))) / (bw * bh);
  const inFrame = hb.front && hb.y1 < 1.0 && Math.abs((hb.x0 + hb.x1) / 2) < 0.9 && vis >= 0.55;
  out.hero = { hPct: +(heroH * 100).toFixed(1), fullH: +(((hb.y1 - hb.y0) / 2) * 100).toFixed(1), inFrame, box: [hb.x0, hb.y0, hb.x1, hb.y1].map((v) => +v.toFixed(3)) };
  // ---- torso sample points from the SHOULDER JOINTS (the real skeleton): just inside each shoulder, a little below it: above the chest number, inside the arm meshes
  { const sl = new THREE.Vector3(), sr = new THREE.Vector3(); hero.hand("l").parent!.parent!.getWorldPosition(sl); hero.hand("r").parent!.parent!.getWorldPosition(sr);
    const pts = [sl.clone().lerp(sr, 0.12), sr.clone().lerp(sl, 0.12)].map((v) => { v.y -= 0.14 * Math.max(0.6, hero.root.scale.y); v.project(cam); return [+v.x.toFixed(3), +v.y.toFixed(3), v.z < 1 ? 1 : 0]; });
    out.torso = pts; }
  // ---- Dec 11 (L13, messi 14 jersey_colour: torso hue 56 sat 0.28 on a pale pink kit - the chest points sat on the lit cash fan the hands hold): the SHIRT mesh probed itself. A 7 x 6 grid across the chest (between the shoulder joints, 5 - 40 cm below them) is ray-cast; a point counts only when the NEAREST surface under it is the body mesh (userData.shirt), so a held fan / cup / arm / number never gets sampled by the colour gate
  { const sl = new THREE.Vector3(), sr = new THREE.Vector3(); hero.hand("l").parent!.parent!.getWorldPosition(sl); hero.hand("r").parent!.parent!.getWorldPosition(sr);
    const rc3 = new THREE.Raycaster(), all3: THREE.Mesh[] = [], nd3 = new THREE.Vector2(), ys = Math.max(0.6, hero.root.scale.y), pts3: number[][] = [];
    scene.traverse((o) => { const m = o as THREE.Mesh; if (!m.isMesh || !visibleChain(o) || (m as unknown as { isInstancedMesh?: boolean }).isInstancedMesh) return; const mt = m.material as THREE.MeshBasicMaterial | undefined; if (mt && !Array.isArray(mt) && (mt.side === THREE.BackSide || (mt.transparent && mt.opacity < 0.5))) return; all3.push(m); });
    for (let j = 0; j < 6; j++) for (let i = 0; i < 7; i++) { const v = sl.clone().lerp(sr, 0.2 + 0.6 * (i / 6)); v.y -= (0.05 + 0.07 * j) * ys; v.project(cam); if (v.z >= 1 || Math.abs(v.x) > 0.97 || Math.abs(v.y) > 0.97) continue;
      nd3.set(v.x, v.y); rc3.setFromCamera(nd3, cam); const h3 = rc3.intersectObjects(all3, false)[0]; if (h3 && h3.object.userData.shirt) pts3.push([+v.x.toFixed(3), +v.y.toFixed(3)]); }
    out.shirt = pts3; }
  // ---- face visible: the direction his face points (root -> mouth, horizontal) against the direction to the camera; > 70 degrees off-axis = the back of his head
  { const rp = hero.root.getWorldPosition(new THREE.Vector3()), mp = hero.mouth().clone(), f = new THREE.Vector3(mp.x - rp.x, 0, mp.z - rp.z), c2 = new THREE.Vector3(cam.position.x - rp.x, 0, cam.position.z - rp.z);
    const fl = f.length();
    if (fl < 0.03) f.set(0, 0, 1).applyQuaternion(hero.root.getWorldQuaternion(new THREE.Quaternion())).setY(0);
    f.normalize(); c2.normalize();
    out.face = { ang: +(Math.acos(Math.max(-1, Math.min(1, f.dot(c2)))) * 180 / Math.PI).toFixed(0), fl: +fl.toFixed(3), el: +(Math.atan2(cam.position.y - mp.y, Math.hypot(cam.position.x - mp.x, cam.position.z - mp.z)) * 180 / Math.PI).toFixed(0), pt: headPitch(hero.root) }; }      // Dec 11 (taylor 8 / 10: a top-down lens saw the top of his head): el = how many degrees the lens is above his mouth (the gate's top_down)
  // ---- occluders: any visible mesh nearer than the hero whose screen box covers > 8% of the frame and overlaps the hero box (occluderList, shared with the renderer's camera sweep)
  out.occluders = occluderList(scene, hero.root, cam, new Set<THREE.Object3D>(p.cards));
  const heroSet = new Set<THREE.Object3D>(); hero.root.traverse((o) => heroSet.add(o));
  const heroDist = cam.position.distanceTo(heroBox.getCenter(new THREE.Vector3()));
  const cardSet = new Set<THREE.Object3D>(p.cards);
  // ---- Dec 11 (taylor 16 / 17: a seated hero behind a desk, the paper out of sight = "sitting idle"): a piece of WORK the act draws (userData.work: the signing paper) must be seen while he sits: share of the frame + how squarely it faces the lens
  if (p.heroPose === "sit") {
    const wk = workStats(scene, cam);
    if (wk) out.work = { n: wk.n, share: +wk.share.toFixed(4), face: +wk.face.toFixed(2) };
  }
  // ---- sit with no seat: a sitting hero needs a mesh whose top is near his hip, right under him
  const sitting = p.heroPose === "sit";
  let seat = true;
  if (sitting) {
    const hip = heroBox.min.y + (heroBox.max.y - heroBox.min.y) * 0.33, wp = hero.root.getWorldPosition(new THREE.Vector3()), cx = wp.x, cz = wp.z; seat = false;
    scene.traverse((o) => {
      const m = o as THREE.Mesh; if (seat || !m.isMesh || heroSet.has(o) || !visibleChain(o)) return;
      const bb = new THREE.Box3().setFromObject(m); if (bb.isEmpty()) return; const sz = bb.getSize(new THREE.Vector3()); if (Math.max(sz.x, sz.z) > 3.0 || sz.y < 0.03) return;
      if (bb.max.y > hip - 0.45 && bb.max.y < hip + 0.2 && cx > bb.min.x - 0.35 && cx < bb.max.x + 0.35 && cz > bb.min.z - 0.35 && cz < bb.max.z + 0.35) seat = true;
    });
  }
  out.sit = { sitting, seat, ...(sitting && !seat ? { low, pose: p.heroPose, tl: +p.tl.toFixed(2), root: hero.root.getWorldPosition(new THREE.Vector3()).toArray().map((v) => +v.toFixed(2)), y0: +heroBox.min.y.toFixed(2) } : {}) };
  // ---- limb motion over the last 0.6 s: re-pose at earlier times (pure functions of t), measure hands + root + head, then restore the frame's own pose
  // Dec 11 (L8, jokic 7 / 8 / 11: he stood with his arms hanging and the probe said "moving"): what Sam sees is HIS ARMS working, so the measure is the two HANDS' travel RELATIVE TO HIS BODY (root frame: a walk, a side-step or a body sway moves the whole rig and the hands with it, that is not an action) and the body's real travel
  // WITHOUT the act's decorative sway (userData.swayAdd: Ah.tsx adds 0.32 m x sin(7 t) to his x for "mostly arm work" acts, which used to count as 0.9 m of "motion" while he stood with his arms down). The head / mouth no longer counts (a nod is not an action).
  // Dec 11 (L18, oprah: she stood smiling with her arms down and the probe passed it; ported from BUILD B8): a hand counts as motion only while it is INSIDE the picture (a hand working off-screen = he stands as far as Sam can see); a cut's insert / product close-up draws forearms for the hidden hero: always counted
  const hv: boolean[] = [true, true];
  const rcH = new THREE.Raycaster();
  // a hand is SEEN when it is inside the picture AND his own body (torso / head, nearer to the lens) does not hide it: oprah 4 / 9 on cloud 48823962679 stood turned 0.8 rad with both hands behind the torso, the probe measured 0.45-0.7 m of "arm work" that nobody can see
  const inPic = (v: THREE.Vector3) => { const q = v.clone().project(cam); if (!(q.z < 1 && Math.abs(q.x) <= 1 && Math.abs(q.y) <= 1)) return false; const dir = v.clone().sub(cam.position), dd = dir.length(); dir.normalize(); rcH.set(cam.position, dir); rcH.far = dd; if (rcH.intersectObject(hero.root, true).some((h) => h.distance < dd - 0.14 && (h.object as THREE.Mesh).isMesh && h.object.visible)) return false; const fb = faceNdc(hero, cam); if (fb) { const cx = (fb[0] + fb[2]) / 2, cy = (fb[1] + fb[3]) / 2, rx = (fb[2] - fb[0]) / 2, ry = (fb[3] - fb[1]) / 2; if (((q.x - cx) / rx) ** 2 + ((q.y - cy) / ry) ** 2 < 1) return false; } return true; };      // (a hand over his own head is skin on skin: oprah 4 / 9 on cloud 48823962679, fists raised beside the big face = two dots nobody can tell from the head)
  const track = () => { hero.root.updateMatrixWorld(true); const l = new THREE.Vector3(), r = new THREE.Vector3(); hero.hand("l").getWorldPosition(l); hero.hand("r").getWorldPosition(r); const all = p.pins || (p.insert && !p.pic); hv[0] = all ? true : inPic(l); hv[1] = all ? true : inPic(r); const ks = hero.root.scale.y || 1; hero.root.worldToLocal(l).multiplyScalar(ks); hero.root.worldToLocal(r).multiplyScalar(ks); const sw = (hero.root.userData.swayAdd as number) ?? 0; const rp = hero.root.position.clone(); rp.x -= sw; return [l, r, rp]; };
  const trackV = () => { const t = track(); return { pts: t, vis: [hv[0], hv[1]] }; };
  // the idle measure over the 0.6 s window ending at act time `te` (hands only count while in the picture)
  // Dec 11 (L18, oprah 4 / 9 / 16 on cloud 48823962679: she stands smiling with her hands behind her big head and the probe credits 0.7 - 1.1 m of "body travel"): in a face / mid PICTURE the lens follows him, a sway or side-step of a standing rig is not seen as movement (the figure stays put, only the room slides): body travel counts there only for a walking / running / jumping pose
  const tracked = (p.picKind === "face" || p.picKind === "mid") && !["walk", "run", "dribble", "jump", "dunk"].includes(String(p.heroPose));
  const HI_HAND = 0.95;      // Dec 11 (L19): a hand above this height in the body frame (chest and up, metres) is inside a face / mid picture (plan-time measure, pipeline/act_motion.py)
  const windowMotion = (te: number) => { const times = [0.6, 0.45, 0.3, 0.15, 0], ws: { pts: THREE.Vector3[]; vis: boolean[] }[] = []; for (const dt of times) { p.poseAt(te - dt); ws.push(trackV()); } let armM = 0, bodyM = 0, armHi = 0; for (let j = 0; j < 3; j++) { let path = 0, pathHi = 0; for (let i = 1; i < ws.length; i++) { if (j < 2 && !(ws[i].vis[j] && ws[i - 1].vis[j])) { if (j < 2 && ws[i].pts[j].y > HI_HAND && ws[i - 1].pts[j].y > HI_HAND) pathHi += ws[i].pts[j].distanceTo(ws[i - 1].pts[j]); continue; } const dd = ws[i].pts[j].distanceTo(ws[i - 1].pts[j]); path += dd; if (j < 2 && ws[i].pts[j].y > HI_HAND && ws[i - 1].pts[j].y > HI_HAND) pathHi += dd; } if (j < 2) { armM = Math.max(armM, path); armHi = Math.max(armHi, pathHi); } else bodyM = path; } const body0 = bodyM; if (tracked) bodyM = 0; return { m: Math.max(armM, bodyM), armM, bodyM: body0, armHi }; };
  let motion = 9;
  if (p.tl > 0.65) {
    const w = windowMotion(p.tl); motion = w.m; out.armMove = +w.armM.toFixed(3); (out as Record<string, unknown>).handsSeen = [hv[0], hv[1]];
    if (p.tEnd !== undefined && p.tEnd - p.tl > 0.25) { const we = windowMotion(p.tEnd); (out as Record<string, unknown>).motionEnd = +we.m.toFixed(3); motion = Math.min(motion, we.m); }      // Dec 11 (L18): the window that ENDS the cut too (min of both): a cut that moves early and stands for its last second is idle
    p.poseAt(p.tl);
  }                                   // the first 0.65 s of a shot are not judged (motion 9)
  // idle, tightened (Dec 4 round 7): waving arms behind a static prop is idle: hands must be within reach (0.5 m) of a prop in the room, or the body must move >= 0.3 m over the window
  let rootMove = 9, handNear = 0;
  if (p.tl > 0.65) {
    const rp: THREE.Vector3[] = []; for (const dt of [0.6, 0.3, 0]) { p.poseAt(p.tl - dt); const q0 = hero.root.position.clone(); q0.x -= (hero.root.userData.swayAdd as number) ?? 0; rp.push(q0); } rootMove = rp[0].distanceTo(rp[1]) + rp[1].distanceTo(rp[2]);
    handNear = 9;
    for (const dt of [0.6, 0.3, 0]) {      // Dec 10 (jokic 9: a real jump shot, 2.2 m of motion, was "idle": the ball had left his hands 0.9 m behind): his hands count as working a prop when they were within reach of it at ANY of the three samples of the 0.6 s window, not only at its last instant
      p.poseAt(p.tl - dt); scene.updateMatrixWorld(true);      // Dec 11 (jokic 9, cloud 48730028237): the WHOLE scene, not only the hero: an act's own prop (the shot's ball) lives outside his rig and Box3.setFromObject read its matrix from the LAST render (frame time), so its distance to the hands at the earlier samples was wrong
      const hl = new THREE.Vector3(), hr2 = new THREE.Vector3(); hero.hand("l").getWorldPosition(hl); hero.hand("r").getWorldPosition(hr2);
      scene.traverse((o) => { const m = o as THREE.Mesh; if (!m.isMesh || heroSet.has(o) || !visibleChain(o) || (m.material as THREE.Material | undefined)?.transparent) return;
        const bb = new THREE.Box3().setFromObject(m); if (bb.isEmpty()) return; const sz = bb.getSize(new THREE.Vector3()); if (Math.max(sz.x, sz.y, sz.z) > 2.6 || bb.max.y < 0.15 || sz.y < 0.04 && Math.max(sz.x, sz.z) > 1.5) return;
        handNear = Math.min(handNear, bb.distanceToPoint(hl), bb.distanceToPoint(hr2)); });
    }
    p.poseAt(p.tl); scene.updateMatrixWorld(true);
  }
  out.rootMove = +rootMove.toFixed(2); out.handNear = +handNear.toFixed(2);
  out.motion = +motion.toFixed(3);
  out.idle = motion < 0.18 || (rootMove < 0.3 && handNear > 0.5);
  if (p.scan) {      // act time scan: the gate's own idle measure (motion over 0.6 s, root move, hands near a prop) at every 0.1 s
    const props: THREE.Mesh[] = []; scene.traverse((o) => { const m = o as THREE.Mesh; if (!m.isMesh || heroSet.has(o) || (m.material as THREE.Material | undefined)?.transparent) return; props.push(m); });      // Dec 11 (L11): every candidate prop, whether or not it is visible at the shot's own frame: an act's second ball / pieces appear later in the act, so each time step filters on ITS visibility like the real per-frame measure
    const sc: { t: number; m: number; r: number; h: number; i: number; it: number; ip: number; v: number; a: number; w: number }[] = [];      // Dec 11 (L23): ip = the gate's exact idle in THIS shot's own picture camera (a pic shot scanned with its real face / mid / wide camera); Dec 11 (L19): i = idle in a WIDE / act-camera cut (hands counted only while seen, like the gate), it = idle in a tracked FACE / MID picture (only hands above chest height count, no body credit unless he walks / runs / jumps)
    const movingPose = ["walk", "run", "dribble", "jump", "dunk"].includes(String(p.heroPose));
    for (let tt = 0.7; tt <= (p.scanTo ?? 6.5) + 1e-6; tt += 0.1) {      // Dec 12 (L30, jokic 9: a take started at 5.6 s passed the scan, its last window at 7.1 s lay beyond the 6.5 s row = "the tail value" and was idle in the real render): scan_fix asks for more (scanTo 9.0)

      const wm = windowMotion(tt); const mo = Math.max(wm.armM, wm.bodyM), moT = Math.max(wm.armHi, movingPose ? wm.bodyM : 0);
      const rp: THREE.Vector3[] = []; let hn = 9;
      for (const dt of [0.6, 0.3, 0]) { p.poseAt(tt - dt); scene.updateMatrixWorld(true); { const q1 = hero.root.position.clone(); q1.x -= (hero.root.userData.swayAdd as number) ?? 0; rp.push(q1); } const hl = new THREE.Vector3(), hr2 = new THREE.Vector3(); hero.hand("l").getWorldPosition(hl); hero.hand("r").getWorldPosition(hr2);
        for (const m of props) { if (!visibleChain(m)) continue; const bb = new THREE.Box3().setFromObject(m); if (bb.isEmpty()) continue; const sz = bb.getSize(new THREE.Vector3()); if (Math.max(sz.x, sz.y, sz.z) > 2.6 || bb.max.y < 0.15 || sz.y < 0.04 && Math.max(sz.x, sz.z) > 1.5) continue; hn = Math.min(hn, bb.distanceToPoint(hl), bb.distanceToPoint(hr2)); } }
      const rm = rp[0].distanceTo(rp[1]) + rp[1].distanceTo(rp[2]);
      sc.push({ t: +tt.toFixed(1), m: +mo.toFixed(3), r: +rm.toFixed(2), h: +hn.toFixed(2), i: mo < 0.18 || (rm < 0.3 && hn > 0.5) ? 1 : 0, it: moT < 0.18 || (rm < 0.3 && hn > 0.5) ? 1 : 0, ip: (tracked ? wm.armM : Math.max(wm.armM, wm.bodyM)) < 0.18 || (rm < 0.3 && hn > 0.5) ? 1 : 0, v: (hv[0] ? 1 : 0) + (hv[1] ? 2 : 0), a: +wm.armM.toFixed(3), w: ((): number => { if (p.heroPose !== "sit") return 0; const wk = workStats(scene, cam); return wk && (wk.share < 0.012 || wk.face < 0.3) ? 1 : 0; })() });      // Dec 12 (L30, jokic 13 sit_idle in 4 rounds): w = the gate's sit_idle at this act time (the work piece's share of the frame < 1.2% or not facing the lens) in THIS camera
    }
    if (p.trace) { const tr: number[][] = []; for (let tt = 0; tt <= (p.scanTo ?? 6.5) + 1e-6; tt += 1 / 30) { p.poseAt(tt); hero.root.updateMatrixWorld(true); const l = new THREE.Vector3(), r = new THREE.Vector3(); hero.hand("l").getWorldPosition(l); hero.hand("r").getWorldPosition(r); const ks = hero.root.scale.y || 1; hero.root.worldToLocal(l).multiplyScalar(ks); hero.root.worldToLocal(r).multiplyScalar(ks); const q = hero.root.position.clone(); q.x -= (hero.root.userData.swayAdd as number) ?? 0; tr.push([tt, l.x, l.y, l.z, r.x, r.y, r.z, q.x, q.y, q.z].map((v) => +v.toFixed(3))); } (out as Record<string, unknown>).trace = tr; }      // (Dec 12 L32)
    p.poseAt(p.tl); hero.root.updateMatrixWorld(true); (out as Record<string, unknown>).scan = sc;
  }
  // ---- text panels fully on screen
  let off = 0, n = 0; const offBox: unknown[] = [];
  for (const m of p.cards) { if (!visibleChain(m)) continue; n++; const nb = (m as THREE.Mesh).geometry ? ndcPlate(m as THREE.Mesh, cam) : ndcBox(new THREE.Box3().setFromObject(m), cam); if (!nb.front || nb.x0 < -1 || nb.x1 > 1 || nb.y0 < -1 || nb.y1 > 1) { off++; offBox.push({ card: m.name || m.type, box: [nb.x0, nb.y0, nb.x1, nb.y1, nb.front].map((v) => typeof v === 'number' ? +v.toFixed(3) : v) }); } }
  scene.traverse((o) => { if (!o.userData.popup || !(o as THREE.Mesh).isMesh || !visibleChain(o)) return; n++; const nb = ndcBox(new THREE.Box3().setFromObject(o), cam); if (!nb.front || nb.x0 < -1 || nb.x1 > 1 || nb.y0 < -1 || nb.y1 > 1) { off++; offBox.push({ popup: o.name || o.type, box: [nb.x0, nb.y0, nb.x1, nb.y1, nb.front].map((v) => typeof v === 'number' ? +v.toFixed(3) : v) }); } });
  hideClippedWallText(scene, cam);      // Dec 9: the idle probe re-ticked the act (its paper / sign shows again): the same clip pass that runs right before the draw runs here, so the probe judges what is drawn
  // wall text (userData.walltext): fully in frame OR fully out of it; a partly visible name ("BEAST INDUSTR") is a failure
  { let wn = 0, wi = 0, wo = 0, wp = 0;
    scene.traverse((o) => { if (!o.userData.walltext || !(o as THREE.Mesh).isMesh || !visibleChain(o)) return; wn++; const nb = textNdc(o, cam) ?? ndcBox(new THREE.Box3().setFromObject(o), cam);      // Dec 11 (L13, taylor 7 wall_text_partial: the plate's box poked out of the frame, its letters were whole): the LETTERS' rectangle, as hideClippedWallText judges them (a plate whose letters are cut still fails)
      const inside = nb.front && nb.x0 >= -1 && nb.x1 <= 1 && nb.y0 >= -1 && nb.y1 <= 1, outside = !nb.front || nb.x1 < -1 || nb.x0 > 1 || nb.y1 < -1 || nb.y0 > 1;
      if (inside) wi++; else if (outside) wo++; else wp++; });
    out.wall = { n: wn, in: wi, out: wo, partial: wp }; }
  // ---- every big object is a recognisable thing: an UNNAMED primitive (sphere / cylinder / torus / cone / capsule) covering > 5% of the frame, not part of the hero, fails (name the model's group or mesh)
  { const un: { geo: string; area: number }[] = [];
    scene.traverse((o) => {
      const m = o as THREE.Mesh; if (!m.isMesh || heroSet.has(o) || !visibleChain(o) || cardSet.has(o) || m.userData.noOcc) return;
      const gt = m.geometry?.type ?? ""; if (!/^(Sphere|Cylinder|Torus|Cone|Capsule)Geometry$/.test(gt)) return;
      for (let q: THREE.Object3D | null = o; q; q = q.parent) if ((q.name && !GENERIC_NAME.test(q.name)) || q.userData.char) return;      // named itself, inside a named group or part of a character (his hair is not an unnamed ball) = a known thing
      const mat = m.material as THREE.MeshBasicMaterial | undefined; if (mat && mat.transparent && mat.opacity < 0.5) return;
      const bb = new THREE.Box3().setFromObject(m); if (bb.isEmpty() || Math.max(...bb.getSize(new THREE.Vector3()).toArray()) > BIG) return;
      const nb = ndcBox(bb, cam); if (!nb.front) return;
      const area = (Math.max(0, Math.min(1, nb.x1) - Math.max(-1, nb.x0)) * Math.max(0, Math.min(1, nb.y1) - Math.max(-1, nb.y0))) / 4;
      if (area > 0.05) { const chain: string[] = []; for (let q: THREE.Object3D | null = o; q && chain.length < 9; q = q.parent) chain.push(q.type + ((q as THREE.Mesh).geometry?.type ? ":" + (q as THREE.Mesh).geometry.type : "") + "@" + q.position.toArray().map((v) => +v.toFixed(2)).join(",") + "x" + (+q.scale.x.toFixed(2)) + ((q as THREE.Mesh).material && ((q as THREE.Mesh).material as THREE.MeshBasicMaterial).color ? "#" + ((q as THREE.Mesh).material as THREE.MeshBasicMaterial).color.getHexString() : "")); un.push({ geo: gt, area: +area.toFixed(3), at: bb.getCenter(new THREE.Vector3()).toArray().map((v) => +v.toFixed(1)), size: bb.getSize(new THREE.Vector3()).toArray().map((v) => +v.toFixed(2)), chain }); }
    });
    if (un.length) out.unnamed = un.sort((a, b) => b.area - a.area).slice(0, 3); }
  // ---- the product piece (userData.product: the food in his hand): how big it is in the frame
  const productStats = (): Record<string, unknown> | null => { const pb = new THREE.Box3(), tmp = new THREE.Box3(); let any = false, nx0 = 9, nx1 = -9, ny0 = 9, ny1 = -9, nfront = true;
    scene.traverse((o) => { const m = o as THREE.Mesh; if (!m.isMesh || !visibleChain(o)) return; let q: THREE.Object3D | null = o, hit = false; for (; q; q = q.parent) if (q.userData.product) { hit = true; break; } if (!hit) return; tmp.setFromObject(m, true); if (!tmp.isEmpty()) { pb.union(tmp); any = true; const mb2 = ndcBox(tmp, cam); nx0 = Math.min(nx0, mb2.x0); nx1 = Math.max(nx1, mb2.x1); ny0 = Math.min(ny0, mb2.y0); ny1 = Math.max(ny1, mb2.y1); nfront = nfront && mb2.front; } });      // Dec 11 (L15, taylor 5 object_cut: the guitar turned 0.95 rad + leaning 0.5 rad had a world box 3 x its silhouette - the AABB of every rotated mesh's AABB poked 5% under the frame while the picture showed it whole): the PRECISE box of every mesh (the transformed vertices), projected mesh by mesh and united IN THE FRAME (the world AABB of the whole turned guitar, projected, was 0.1 - 0.2 larger on every side than anything drawn)
    if (any) { const nb = { x0: nx0, x1: nx1, y0: ny0, y1: ny1, front: nfront }; void pb;
      let sleeveOver = 0, armVis = 0;   // Dec 4 (ported from style-s4, c8d922d): a rig sleeve may cover <= 10% of the product's box (the first 0.12 m past the hand is the hand itself)
      { const bw = Math.max(1e-6, (nb.x1 - nb.x0) * (nb.y1 - nb.y0)), tf = Math.tan((cam.fov * Math.PI) / 360);
        scene.traverse((o) => { if (!o.userData.sleeve || !visibleChain(o)) return; o.updateWorldMatrix(true, false);
          const a0 = new THREE.Vector3(0, -0.5, 0).applyMatrix4(o.matrixWorld), b0 = new THREE.Vector3(0, 0.5, 0).applyMatrix4(o.matrixWorld), L = a0.distanceTo(b0); if (L < 0.2) return;
          let ins = 0, pv: THREE.Vector3 | null = null; const mid = a0.clone().lerp(b0, 0.5), wid = 0.11 / (cam.position.distanceTo(mid) * tf);
          for (let j2 = 0; j2 <= 60; j2++) { const m2 = 0.12 / L + (1 - 0.12 / L) * (j2 / 60), q = a0.clone().lerp(b0, m2).project(cam);
            if (pv && q.z < 1 && q.x >= nb.x0 && q.x <= nb.x1 && q.y >= nb.y0 && q.y <= nb.y1) ins += Math.hypot(q.x - pv.x, q.y - pv.y); pv = q; }
          sleeveOver = Math.max(sleeveOver, (ins * wid) / bw);
          // Dec 5: the VISIBLE forearm (clipped to the frame) as a fraction of the frame height: a long pole across the picture is a fail (<= 0.45)
          let vis = 0, pv2: THREE.Vector3 | null = null; for (let j3 = 0; j3 <= 80; j3++) { const q = a0.clone().lerp(b0, j3 / 80).project(cam), inF = q.z < 1 && Math.abs(q.x) <= 1 && Math.abs(q.y) <= 1; if (pv2 && inF) vis += Math.hypot((q.x - pv2.x) * cam.aspect, q.y - pv2.y) / 2; pv2 = inF ? q : null; }
          armVis = Math.max(armVis, vis); }); }
      // Dec 7 (product_generic): how many distinct colours the product shows and how much of its box ONE plain mesh covers
      const cols = new Set<string>(); let blank = 0; const boxA = Math.max(1e-6, (nb.x1 - nb.x0) * (nb.y1 - nb.y0));
      scene.traverse((o) => { const m = o as THREE.Mesh; if (!m.isMesh || !visibleChain(o)) return; let hit2 = false; for (let q: THREE.Object3D | null = o; q; q = q.parent) if (q.userData.product) { hit2 = true; break; } if (!hit2) return;
        const mt = m.material as THREE.MeshBasicMaterial; if (!mt || mt.side === THREE.BackSide || !mt.color) return; const mb2 = ndcBox(new THREE.Box3().setFromObject(m, true), cam), a2 = Math.max(0, Math.min(1, mb2.x1) - Math.max(-1, mb2.x0)) * Math.max(0, Math.min(1, mb2.y1) - Math.max(-1, mb2.y0));
        if (a2 / boxA > 0.02 && mt.map) cols.add("map"); if (a2 / boxA > 0.02) cols.add(mt.color.clone().multiplyScalar(1).getHexString().replace(/(.)(.)(.)(.)(.)(.)/, (_x, a3, _b, c3, _d, e3) => a3 + c3 + e3)); blank = Math.max(blank, a2 / boxA); });
      // Dec 8 (Sam, Taylor 5: the guitar insert was a sleeve tube with the guitar mostly hidden): the VISIBLE share of the frame the product really covers (ray-cast through a 24x43 grid, the nearest surface is the product): a sleeve in front of it does not count
      let pvis = 0; { const rc2 = new THREE.Raycaster(), all: THREE.Mesh[] = [], nd2 = new THREE.Vector2(), NX2 = 24, NY2 = 43;
        scene.traverse((o) => { const m = o as THREE.Mesh; if (!m.isMesh || !visibleChain(o) || (m as unknown as { isInstancedMesh?: boolean }).isInstancedMesh) return; const mt = m.material as THREE.MeshBasicMaterial | undefined; if (mt && !Array.isArray(mt) && (mt.side === THREE.BackSide || (mt.transparent && mt.opacity < 0.5))) return; all.push(m); });
        for (let iy = 0; iy < NY2; iy++) for (let ix = 0; ix < NX2; ix++) { nd2.set(-1 + ((ix + 0.5) / NX2) * 2, -1 + ((iy + 0.5) / NY2) * 2); rc2.setFromCamera(nd2, cam); const h1 = rc2.intersectObjects(all, false)[0]; if (!h1) continue;
          for (let q: THREE.Object3D | null = h1.object; q; q = q.parent) if (q.userData.product) { pvis++; break; } }
        pvis /= NX2 * NY2; }
      return { vis: +pvis.toFixed(3), colours: cols.size, blank: +blank.toFixed(2), sleeve: +sleeveOver.toFixed(3), arm: +armVis.toFixed(3),  area: +((Math.max(0, Math.min(1, nb.x1) - Math.max(-1, nb.x0)) * Math.max(0, Math.min(1, nb.y1) - Math.max(-1, nb.y0))) / 4).toFixed(3), box: [nb.x0, nb.y0, nb.x1, nb.y1].map((v) => +v.toFixed(3)) }; } return null; };
  { const ps = productStats(); if (ps) out.product = ps;
    if (p.scan && ps && Array.isArray((out as Record<string, unknown>).scan)) {      // Dec 11 (L25, taylor 5: the guitar insert measured product_generic / product_small / object_cut at act time 3.6 - 4.2 s): the act-time scan carries the product rules too (pv = visible share, bx = the box, bl = the plain face share, pc = colours) so a take can start where the insert is right
      for (const r of (out as Record<string, unknown>).scan as Record<string, unknown>[]) { p.poseAt(r.t as number); scene.updateMatrixWorld(true); const q = productStats() as { vis: number; box: number[]; blank: number; colours: number; sleeve: number; arm: number } | null; r.pv = q ? q.vis : -1; r.bx = q ? q.box : null; r.bl = q ? q.blank : 0; r.pc = q ? q.colours : 0; r.sl = q ? q.sleeve : 0; r.ar = q ? q.arm : 0; }
      p.poseAt(p.tl); scene.updateMatrixWorld(true); } }
  // ---- Dec 4 (Nintendo: the walk-through camera sat inside the door): the camera must never be inside any solid mesh's bounds
  { const ins: { name: string; geo: string; size: number }[] = [];
    scene.traverse((o) => { const m = o as THREE.Mesh; if (!m.isMesh || !visibleChain(o) || m.userData.noOcc || (m as unknown as { isInstancedMesh?: boolean }).isInstancedMesh) return;
      const mat = m.material as THREE.Material | undefined; if (mat && (mat.side === THREE.BackSide || (mat as THREE.MeshBasicMaterial).transparent)) return;
      const bb = new THREE.Box3().setFromObject(m); if (bb.isEmpty()) return; const sz = bb.getSize(new THREE.Vector3()), mx = Math.max(sz.x, sz.y, sz.z), mn = Math.min(sz.x, sz.y, sz.z);
      if (mx > 40 || mn < 0.05 || (m.geometry?.type === "SphereGeometry" && mx > 8)) return;      // (a sky dome is not a solid)                                    // skies / ground slabs / paper-thin planes are not solids
      if (bb.containsPoint(cam.position)) ins.push({ name: m.name || o.parent?.name || "", geo: m.geometry?.type ?? "", size: +mx.toFixed(2) }); });
    if (ins.length) out.camInside = ins.slice(0, 3); }
  // ---- mini-town buildings (userData.town walls / roofs / awnings) must carry brand colour: white / grey ones fail
  let tn = 0, tu = 0;
  scene.traverse((o) => { if (!o.userData.town || !(o as THREE.Mesh).isMesh || !visibleChain(o)) return; const mt = (o as THREE.Mesh).material as THREE.MeshBasicMaterial; const col = mt?.color; if (!col) return; tn++; const mx = Math.max(col.r, col.g, col.b), mn = Math.min(col.r, col.g, col.b); if (mx > 0.55 && mx - mn < 0.12) tu++; });
  if (tn) out.town = { n: tn, untinted: tu };
  // ---- Dec 7: another person's FACE half out of the frame (a head cut by the edge) fails; heads fully in or fully out are fine
  { let cut = 0; scene.traverse((o) => { if (!o.userData.char || o === hero?.root || !visibleChain(o)) return; const bb = new THREE.Box3(); o.traverse((q) => { const m = q as THREE.Mesh; if (m.isMesh && visibleChain(q)) { const b2 = new THREE.Box3().setFromObject(m); if (!b2.isEmpty()) bb.union(b2); } }); if (bb.isEmpty()) return;
      const h = bb.max.y - bb.min.y, hb2 = new THREE.Box3(new THREE.Vector3(bb.min.x, bb.max.y - 0.3 * h, bb.min.z), bb.max.clone()), nb = ndcBox(hb2, cam);
      const inX = Math.min(1, nb.x1) - Math.max(-1, nb.x0), inY = Math.min(1, nb.y1) - Math.max(-1, nb.y0), fr = nb.front && inX > 0 && inY > 0 ? (inX * inY) / Math.max(1e-6, (nb.x1 - nb.x0) * (nb.y1 - nb.y0)) : 0;
      if (fr > 0.05 && fr < 0.95) cut++; });
    out.faceCut = cut; }
  // ---- Dec 7 (Sam, Taylor: walls of fan heads, head cut at the top, singer hidden): the HEAD box (face_cut), how much of the SUBJECT and of his FACE is really visible (ray-cast, subject_occluded), every bystander's share of the frame (bystander_big) and where the near fans stand (crowd_pov)
  if (visibleChain(hero.root)) {
    const hg = hero.root.userData.headGroup as THREE.Object3D | undefined, sk = hero.root.userData.skull as THREE.Object3D | undefined;
    if (sk) { const hx = new THREE.Box3().setFromObject(sk); hx.max.y += 0.12;      // the skull + its hair
      if (!hx.isEmpty()) { const nb = ndcBox(hx, cam), w = Math.max(1e-6, nb.x1 - nb.x0), h = Math.max(1e-6, nb.y1 - nb.y0), inX = Math.min(1, nb.x1) - Math.max(-1, nb.x0), inY = Math.min(1, nb.y1) - Math.max(-1, nb.y0);
        out.head = { box: [nb.x0, nb.y0, nb.x1, nb.y1].map((v) => +v.toFixed(3)), inFrac: nb.front && inX > 0 && inY > 0 ? +((inX * inY) / (w * h)).toFixed(3) : 0, front: nb.front }; } }
    out.subj = subjectCast(scene, hero.root, cam, cardSet);
    const by: { a: number; t: number; b: number; near: number }[] = [];
    scene.traverse((o) => { if (!o.userData.char || o === hero.root || !visibleChain(o)) return; const bb = new THREE.Box3();
      o.traverse((q) => { const m = q as THREE.Mesh; if (!m.isMesh || !visibleChain(q)) return; const mt = m.material as THREE.MeshBasicMaterial | undefined; if (mt && !Array.isArray(mt) && mt.transparent) return; const b2 = new THREE.Box3().setFromObject(m); if (!b2.isEmpty()) bb.union(b2); });
      if (bb.isEmpty()) return; const nb = ndcBox(bb, cam); if (!nb.front) return; const a = (Math.max(0, Math.min(1, nb.x1) - Math.max(-1, nb.x0)) * Math.max(0, Math.min(1, nb.y1) - Math.max(-1, nb.y0))) / 4; if (a <= 0) return;
      by.push({ a: +a.toFixed(3), t: +Math.min(1, nb.y1).toFixed(3), b: +Math.max(-1, nb.y0).toFixed(3), near: cam.position.distanceTo(bb.getCenter(new THREE.Vector3())) < heroDist - 0.3 ? 1 : 0 }); });
    if (by.length) out.bystanders = by.sort((a, b) => b.a - a.a).slice(0, 8);
  }
  // ---- Dec 7 (Sam, Taylor: "149 SHOWS" / "$2 BILLION" cards sat on the singer's face): the FACE rectangle and every 2D card / popup rectangle, so the gate can test them against each other
  { const fb = p.insert && !p.pic ? null : faceNdc(hero, cam); if (fb) out.faceBox = fb.map((v) => +v.toFixed(3));
    const rects: { kind: string; box: number[]; text?: number }[] = [];
    for (const m of p.cards) { if (!visibleChain(m)) continue; const nb = ndcBox(new THREE.Box3().setFromObject(m), cam); if (nb.front) { const cd = m.userData.card as { c: never; W: number; Hh: number } | undefined; rects.push({ kind: "card", box: [nb.x0, nb.y0, nb.x1, nb.y1].map((v) => +v.toFixed(3)), ...(cd ? { text: +(((nb.y1 - nb.y0) / 2) * cardTextFrac(cd.c, cd.W, cd.Hh)).toFixed(4) } : {}) }); } }
    scene.traverse((o) => { if (!o.userData.popup || !(o as THREE.Mesh).isMesh || !visibleChain(o)) return; const nb = ndcBox(new THREE.Box3().setFromObject(o), cam); if (nb.front) rects.push({ kind: "popup", box: [nb.x0, nb.y0, nb.x1, nb.y1].map((v) => +v.toFixed(3)) }); });
    if (rects.length) out.cardRects = rects; }
  // ---- Dec 7: in-world signs (banners, wall names, screen captions): partly in the frame = cut text (draw time hides them, so a hit here means the hide did not run)
  { const cut: unknown[] = []; let wn = 0;
    scene.traverse((o) => { if (!isWorldText(o) || !visibleChain(o) || cardSet.has(o)) return; const bb = new THREE.Box3().setFromObject(o); if (bb.isEmpty()) return; const nb = textNdc(o, cam) ?? ndcBox(bb, cam); wn++;
      const inX = Math.min(1, nb.x1) - Math.max(-1, nb.x0), inY = Math.min(1, nb.y1) - Math.max(-1, nb.y0), full = Math.max(1e-6, (nb.x1 - nb.x0) * (nb.y1 - nb.y0));
      if (nb.front && inX > 0 && inY > 0 && (inX * inY) / full < 0.98 && full < 3.2) cut.push({ name: (o.name || o.parent?.name || "sign").toString().slice(0, 24), box: [nb.x0, nb.y0, nb.x1, nb.y1].map((v) => +v.toFixed(2)) }); });
    out.signs = { n: wn, cut: cut.slice(0, 4) }; }
  // ---- Dec 7 (ported from BUILD 2d8755a): an INSERT shows only its stage (rig + product + card): any other visible thing inside the frame is a leak
  if (p.pins) { const keep = new Set<THREE.Object3D>(p.cards); scene.traverse((o) => { if (o.userData.insertRig || o.userData.insertKeep) keep.add(o); }); const leak: string[] = [];
    scene.traverse((o) => { const m = o as THREE.Mesh; if (!m.isMesh || !visibleChain(o)) return; for (let q: THREE.Object3D | null = o; q; q = q.parent) if (keep.has(q)) return; const nb = ndcBox(new THREE.Box3().setFromObject(m), cam); if (nb.front && nb.x1 > -1 && nb.x0 < 1 && nb.y1 > -1 && nb.y0 < 1 && leak.length < 4) { const path: string[] = []; for (let q: THREE.Object3D | null = o; q && path.length < 6; q = q.parent) path.push(q.name || q.type); leak.push(path.join("<")); } });
    if (leak.length) out.insertLeak = leak;
  }
  out.text = { n, off, ...(off ? { offBox } : {}) }; out.wallText = scene.userData.wallTextStat;
  console.log("AHPROBE " + JSON.stringify(out));
}
