// RENDER PROBE (Dec 4, shared by every style). The plan can say anything; this measures the REAL three.js scene + camera of the frame that is being drawn:
//   hero screen box (height %, inside the frame), occluders (a mesh in front of the hero covering > 8% of the frame), a sit pose with no seat under him,
//   limb motion over the last 0.6 s (idle detection: the act's tick() is a pure function of t, so the earlier pose is re-evaluated, then restored), text panels fully on screen.
// Ah.tsx calls probeFrame() at the end of every frame it draws when the props carry `probe` (stills.mjs always sets it; cloud renders set AH_PROBE=1) and logs one
// "AHPROBE {json}" line per frame; stills.mjs / frames.mjs collect them into <prefix>probe.json; pipeline/quality_gates.py reads that sidecar.
import * as THREE from "three";
import type { Char } from "./char";

export type ProbeIn = {
  frame: number; shot: number; scene: THREE.Scene; cam: THREE.PerspectiveCamera; hero: Char | undefined; heroPose: string | undefined;
  /** pose the shot (hero, act, props) at shot-time t; the probe calls it with earlier times and finally with `tl` again */ poseAt: (t: number) => void; tl: number;
  cards: THREE.Object3D[]; /** an explicit-camera cutaway on an object: no hero-size rules */ insert?: boolean;
};
const V = new THREE.Vector3(), BIG = 6.0;
const corners = (bb: THREE.Box3) => { const o: THREE.Vector3[] = []; for (const x of [bb.min.x, bb.max.x]) for (const y of [bb.min.y, bb.max.y]) for (const z of [bb.min.z, bb.max.z]) o.push(new THREE.Vector3(x, y, z)); return o; };
const ndcBox = (bb: THREE.Box3, cam: THREE.Camera) => {
  let x0 = 9, x1 = -9, y0 = 9, y1 = -9, front = true;
  for (const c of corners(bb)) { V.copy(c).project(cam); if (V.z > 1) front = false; x0 = Math.min(x0, V.x); x1 = Math.max(x1, V.x); y0 = Math.min(y0, V.y); y1 = Math.max(y1, V.y); }
  return { x0, x1, y0, y1, front };
};
const visibleChain = (o: THREE.Object3D) => { for (let p: THREE.Object3D | null = o; p; p = p.parent) if (!p.visible) return false; return true; };

export function probeFrame(p: ProbeIn) {
  const { scene, cam, hero } = p;
  scene.updateMatrixWorld(true); cam.updateMatrixWorld(true); cam.updateProjectionMatrix();
  const out: Record<string, unknown> = { f: p.frame, shot: p.shot, pose: p.heroPose, ...(p.insert ? { insert: true } : {}) };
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
  // ---- face visible: the direction his face points (root -> mouth, horizontal) against the direction to the camera; > 70 degrees off-axis = the back of his head
  { const rp = hero.root.getWorldPosition(new THREE.Vector3()), mp = hero.mouth().clone(), f = new THREE.Vector3(mp.x - rp.x, 0, mp.z - rp.z), c2 = new THREE.Vector3(cam.position.x - rp.x, 0, cam.position.z - rp.z);
    const fl = f.length();
    if (fl < 0.03) f.set(0, 0, 1).applyQuaternion(hero.root.getWorldQuaternion(new THREE.Quaternion())).setY(0);
    f.normalize(); c2.normalize();
    out.face = { ang: +(Math.acos(Math.max(-1, Math.min(1, f.dot(c2)))) * 180 / Math.PI).toFixed(0), fl: +fl.toFixed(3) }; }
  // ---- occluders: any visible mesh nearer than the hero whose screen box covers > 8% of the frame and overlaps the hero box
  const heroSet = new Set<THREE.Object3D>(); hero.root.traverse((o) => heroSet.add(o));
  const heroDist = cam.position.distanceTo(heroBox.getCenter(new THREE.Vector3())), occ: { name: string; area: number; dist: number }[] = [];
  const cardSet = new Set<THREE.Object3D>(p.cards);
  scene.traverse((o) => {
    const m = o as THREE.Mesh; if (!m.isMesh || heroSet.has(o) || !visibleChain(o) || cardSet.has(o)) return;
    const mat = m.material as THREE.MeshBasicMaterial | undefined; if (mat && mat.transparent && mat.opacity < 0.5) return;
    if (m.userData.noOcc || (m as unknown as { isInstancedMesh?: boolean }).isInstancedMesh) return;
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
  out.occluders = occ.sort((a, b) => b.area - a.area).slice(0, 4);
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
  const track = () => { hero.root.updateMatrixWorld(true); const l = new THREE.Vector3(), r = new THREE.Vector3(), m = hero.mouth().clone(); hero.hand("l").getWorldPosition(l); hero.hand("r").getWorldPosition(r); return [l, r, m, hero.root.position.clone()]; };
  let motion = 9;
  if (p.tl > 0.65) {
    const times = [0.6, 0.45, 0.3, 0.15, 0], pts: THREE.Vector3[][] = [];
    for (const dt of times) { p.poseAt(p.tl - dt); pts.push(track()); }
    motion = 0;
    for (let j = 0; j < 4; j++) { let path = 0; for (let i = 1; i < times.length; i++) path += pts[i][j].distanceTo(pts[i - 1][j]); motion = Math.max(motion, path); }
    p.poseAt(p.tl);
  }                                   // the first 0.65 s of a shot are not judged (motion 9)
  // idle, tightened (Dec 4 round 7): waving arms behind a static prop is idle: hands must be within reach (0.5 m) of a prop in the room, or the body must move >= 0.3 m over the window
  let rootMove = 9, handNear = 0;
  if (p.tl > 0.65) {
    const rp: THREE.Vector3[] = []; for (const dt of [0.6, 0.3, 0]) { p.poseAt(p.tl - dt); rp.push(hero.root.position.clone()); } rootMove = rp[0].distanceTo(rp[1]) + rp[1].distanceTo(rp[2]);
    p.poseAt(p.tl); hero.root.updateMatrixWorld(true);
    const hl = new THREE.Vector3(), hr2 = new THREE.Vector3(); hero.hand("l").getWorldPosition(hl); hero.hand("r").getWorldPosition(hr2); handNear = 9;
    scene.traverse((o) => { const m = o as THREE.Mesh; if (!m.isMesh || heroSet.has(o) || !visibleChain(o) || (m.material as THREE.Material | undefined)?.transparent) return;
      const bb = new THREE.Box3().setFromObject(m); if (bb.isEmpty()) return; const sz = bb.getSize(new THREE.Vector3()); if (Math.max(sz.x, sz.y, sz.z) > 2.6 || bb.max.y < 0.15 || sz.y < 0.04 && Math.max(sz.x, sz.z) > 1.5) return;
      handNear = Math.min(handNear, bb.distanceToPoint(hl), bb.distanceToPoint(hr2)); });
  }
  out.rootMove = +rootMove.toFixed(2); out.handNear = +handNear.toFixed(2);
  out.motion = +motion.toFixed(3);
  out.idle = motion < 0.18 || (rootMove < 0.3 && handNear > 0.5);
  // ---- text panels fully on screen
  let off = 0, n = 0;
  for (const m of p.cards) { if (!visibleChain(m)) continue; n++; const nb = ndcBox(new THREE.Box3().setFromObject(m), cam); if (!nb.front || nb.x0 < -1 || nb.x1 > 1 || nb.y0 < -1 || nb.y1 > 1) off++; }
  scene.traverse((o) => { if (!o.userData.popup || !(o as THREE.Mesh).isMesh || !visibleChain(o)) return; n++; const nb = ndcBox(new THREE.Box3().setFromObject(o), cam); if (!nb.front || nb.x0 < -1 || nb.x1 > 1 || nb.y0 < -1 || nb.y1 > 1) off++; });
  out.text = { n, off };
  // wall text (userData.walltext): fully in frame OR fully out of it; a partly visible name ("BEAST INDUSTR") is a failure
  { let wn = 0, wi = 0, wo = 0, wp = 0;
    scene.traverse((o) => { if (!o.userData.walltext || !(o as THREE.Mesh).isMesh || !visibleChain(o)) return; wn++; const nb = ndcBox(new THREE.Box3().setFromObject(o), cam);
      const inside = nb.front && nb.x0 >= -1 && nb.x1 <= 1 && nb.y0 >= -1 && nb.y1 <= 1, outside = !nb.front || nb.x1 < -1 || nb.x0 > 1 || nb.y1 < -1 || nb.y0 > 1;
      if (inside) wi++; else if (outside) wo++; else wp++; });
    out.wall = { n: wn, in: wi, out: wo, partial: wp }; }
  console.log("AHPROBE " + JSON.stringify(out));
}
