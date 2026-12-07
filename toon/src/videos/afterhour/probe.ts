// RENDER PROBE (Dec 4, shared by every style). The plan can say anything; this measures the REAL three.js scene + camera of the frame that is being drawn:
//   hero screen box (height %, inside the frame), occluders (a mesh in front of the hero covering > 8% of the frame), a sit pose with no seat under him,
//   limb motion over the last 0.6 s (idle detection: the act's tick() is a pure function of t, so the earlier pose is re-evaluated, then restored), text panels fully on screen.
// Ah.tsx calls probeFrame() at the end of every frame it draws when the props carry `probe` (stills.mjs always sets it; cloud renders set AH_PROBE=1) and logs one
// "AHPROBE {json}" line per frame; stills.mjs / frames.mjs collect them into <prefix>probe.json; pipeline/quality_gates.py reads that sidecar.
import * as THREE from "three";
import { idleMotion, IDLE_DT, IDLE_WINDOW, IDLE_MIN, type IdleSample, type P3 } from "./idle";
import type { Char } from "./char";

export type ProbeIn = {
  frame: number; shot: number; scene: THREE.Scene; cam: THREE.PerspectiveCamera; hero: Char | undefined; heroPose: string | undefined;
  /** pose the shot (hero, act, props) at shot-time t; the probe calls it with earlier times and finally with `tl` again */ poseAt: (t: number) => void; tl: number;
  cards: THREE.Object3D[]; /** an explicit-camera cutaway on an object: no hero-size rules */ insert?: boolean; /** a product insert: the product / card / idle rules still apply */ pins?: boolean;
};
const V = new THREE.Vector3(), BIG = 6.0;
const corners = (bb: THREE.Box3) => { const o: THREE.Vector3[] = []; for (const x of [bb.min.x, bb.max.x]) for (const y of [bb.min.y, bb.max.y]) for (const z of [bb.min.z, bb.max.z]) o.push(new THREE.Vector3(x, y, z)); return o; };
const ndcBox = (bb: THREE.Box3, cam: THREE.Camera) => {
  let x0 = 9, x1 = -9, y0 = 9, y1 = -9, front = true;
  for (const c of corners(bb)) { V.copy(c).project(cam); if (V.z > 1) front = false; x0 = Math.min(x0, V.x); x1 = Math.max(x1, V.x); y0 = Math.min(y0, V.y); y1 = Math.max(y1, V.y); }
  return { x0, x1, y0, y1, front };
};
/** a flat plate (a card) projected by its own corners: a world-axis box of a plate turned to a yawed camera over-states its size */
const ndcPlate = (m: THREE.Mesh, cam: THREE.Camera) => {
  m.updateWorldMatrix(true, false); m.geometry.computeBoundingBox(); const g = m.geometry.boundingBox!;
  let x0 = 9, x1 = -9, y0 = 9, y1 = -9, front = true;
  for (const c of corners(g)) { V.copy(c).applyMatrix4(m.matrixWorld).project(cam); if (V.z > 1) front = false; x0 = Math.min(x0, V.x); x1 = Math.max(x1, V.x); y0 = Math.min(y0, V.y); y1 = Math.max(y1, V.y); }
  return { x0, x1, y0, y1, front };
};
const visibleChain = (o: THREE.Object3D) => { for (let p: THREE.Object3D | null = o; p; p = p.parent) if (!p.visible) return false; return true; };

/** Dec 4 (Chipotle: "CHIPOTL" / "TLE" on the walls): wall text and badge plates (userData.wallText) are WHOLE or ABSENT. Every frame, one that is not fully inside the frame is hidden. */
export function hideClippedWallText(scene: THREE.Scene, cam: THREE.Camera) {
  scene.updateMatrixWorld(true); cam.updateMatrixWorld(true);
  let n = 0, hid = 0; const vis: unknown[] = [];
  scene.traverse((o) => {
    if (!o.userData.wallText) return;
    n++; o.visible = true; const bb = new THREE.Box3().setFromObject(o); if (bb.isEmpty()) return;
    const nb = ndcBox(bb, cam); if (!nb.front || nb.x0 < -0.96 || nb.x1 > 0.96 || nb.y0 < -0.96 || nb.y1 > 0.96) { o.visible = false; hid++; } else vis.push([nb.x0, nb.x1, nb.y0, nb.y1].map((v) => +v.toFixed(2)));
  });
  scene.userData.wallTextStat = { n, hidden: hid, vis: vis };
}

/** characters (userData.char, visible, not in `skip`) whose HEAD is partly inside the frame and partly cut by its edge */
export const FACE_MARGIN = 0.82;   // Dec 7 (Nintendo shot 7: a bystander's face at the right edge behind the cards): a head showing at all must sit inside +-0.82 of the frame AND not under the held product, in EVERY shot type
export function faceCutChars(scene: THREE.Scene, cam: THREE.Camera, skip: Set<THREE.Object3D>, blocker?: number[]): THREE.Object3D[] {
  const res: THREE.Object3D[] = [];
  scene.traverse((o) => { if (!o.userData.char || skip.has(o) || !visibleChain(o)) return; const bb = new THREE.Box3(); o.traverse((q) => { const m = q as THREE.Mesh; if (m.isMesh && visibleChain(q)) { const b2 = new THREE.Box3().setFromObject(m); if (!b2.isEmpty()) bb.union(b2); } }); if (bb.isEmpty()) return;
    const h = bb.max.y - bb.min.y, hb2 = new THREE.Box3(new THREE.Vector3(bb.min.x, bb.max.y - 0.3 * h, bb.min.z), bb.max.clone()), nb = ndcBox(hb2, cam);
    const inX = Math.min(1, nb.x1) - Math.max(-1, nb.x0), inY = Math.min(1, nb.y1) - Math.max(-1, nb.y0), fr = nb.front && inX > 0 && inY > 0 ? (inX * inY) / Math.max(1e-6, (nb.x1 - nb.x0) * (nb.y1 - nb.y0)) : 0;
    const inM = nb.front ? Math.max(0, Math.min(FACE_MARGIN, nb.x1) - Math.max(-FACE_MARGIN, nb.x0)) * inY / Math.max(1e-6, (nb.x1 - nb.x0) * (nb.y1 - nb.y0)) : 0;
    let under = 0; if (blocker && nb.front && inX > 0 && inY > 0) under = Math.max(0, Math.min(nb.x1, blocker[2]) - Math.max(nb.x0, blocker[0])) * Math.max(0, Math.min(nb.y1, blocker[3]) - Math.max(nb.y0, blocker[1])) / Math.max(1e-6, (nb.x1 - nb.x0) * (nb.y1 - nb.y0));
    if ((fr > 0.05 && fr < 0.95) || (fr >= 0.95 && (inM < 0.95 || under > 0.1))) res.push(o); });
  return res;
}

export function probeFrame(p: ProbeIn) {
  const { scene, cam, hero } = p;
  scene.updateMatrixWorld(true); cam.updateMatrixWorld(true); cam.updateProjectionMatrix();
  const out: Record<string, unknown> = { f: p.frame, shot: p.shot, pose: p.heroPose, ...(p.insert ? { insert: true } : {}), ...(p.pins ? { pins: true } : {}) };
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
  const trk = () => { hero.root.updateMatrixWorld(true); const l = new THREE.Vector3(), r = new THREE.Vector3(); hero.hand("l").getWorldPosition(l); hero.hand("r").getWorldPosition(r); const m = hero.mouth(), q = hero.root.position; return { l: [l.x, l.y, l.z] as P3, r: [r.x, r.y, r.z] as P3, m: [m.x, m.y, m.z] as P3, root: [q.x, q.y, q.z] as P3 }; };
  let motion = 9;
  if (p.tl > 0.65) {   // sampled at 10 Hz over the last 0.6 s (idle.ts): 4 coarse samples aliased real thumb presses
    const smp: IdleSample[] = [];
    for (let dt = IDLE_WINDOW; dt > 1e-6; dt -= IDLE_DT) { p.poseAt(p.tl - dt); smp.push(trk()); }
    p.poseAt(p.tl); smp.push(trk());
    motion = idleMotion(smp);
  }                                   // the first 0.65 s of a shot are not judged (motion 9)
  out.motion = +motion.toFixed(3);
  out.idle = motion < IDLE_MIN;
  // ---- text panels fully on screen
  let off = 0, n = 0; const offBox: unknown[] = [];
  for (const m of p.cards) { if (!visibleChain(m)) continue; n++; const nb = (m as THREE.Mesh).geometry ? ndcPlate(m as THREE.Mesh, cam) : ndcBox(new THREE.Box3().setFromObject(m), cam); if (!nb.front || nb.x0 < -1 || nb.x1 > 1 || nb.y0 < -1 || nb.y1 > 1) { off++; offBox.push({ card: m.name || m.type, box: [nb.x0, nb.y0, nb.x1, nb.y1, nb.front].map((v) => typeof v === 'number' ? +v.toFixed(3) : v) }); } }
  scene.traverse((o) => { if (!o.userData.popup || !(o as THREE.Mesh).isMesh || !visibleChain(o)) return; n++; const nb = ndcBox(new THREE.Box3().setFromObject(o), cam); if (!nb.front || nb.x0 < -1 || nb.x1 > 1 || nb.y0 < -1 || nb.y1 > 1) { off++; offBox.push({ popup: o.name || o.type, box: [nb.x0, nb.y0, nb.x1, nb.y1, nb.front].map((v) => typeof v === 'number' ? +v.toFixed(3) : v) }); } });
  // ---- every big object is a recognisable thing: an UNNAMED primitive (sphere / cylinder / torus / cone / capsule) covering > 5% of the frame, not part of the hero, fails (name the model's group or mesh)
  { const un: { geo: string; area: number }[] = [];
    scene.traverse((o) => {
      const m = o as THREE.Mesh; if (!m.isMesh || heroSet.has(o) || !visibleChain(o) || cardSet.has(o) || m.userData.noOcc) return;
      const gt = m.geometry?.type ?? ""; if (!/^(Sphere|Cylinder|Torus|Cone|Capsule)Geometry$/.test(gt)) return;
      for (let q: THREE.Object3D | null = o; q; q = q.parent) if (q.name || q.userData.char) return;      // named itself, inside a named group or part of a character (his hair is not an unnamed ball) = a known thing
      const mat = m.material as THREE.MeshBasicMaterial | undefined; if (mat && mat.transparent && mat.opacity < 0.5) return;
      const bb = new THREE.Box3().setFromObject(m); if (bb.isEmpty() || Math.max(...bb.getSize(new THREE.Vector3()).toArray()) > BIG) return;
      const nb = ndcBox(bb, cam); if (!nb.front) return;
      const area = (Math.max(0, Math.min(1, nb.x1) - Math.max(-1, nb.x0)) * Math.max(0, Math.min(1, nb.y1) - Math.max(-1, nb.y0))) / 4;
      if (area > 0.05) { const chain: string[] = []; for (let q: THREE.Object3D | null = o; q && chain.length < 9; q = q.parent) chain.push(q.type + ((q as THREE.Mesh).geometry?.type ? ":" + (q as THREE.Mesh).geometry.type : "") + "@" + q.position.toArray().map((v) => +v.toFixed(2)).join(",") + "x" + (+q.scale.x.toFixed(2)) + ((q as THREE.Mesh).material && ((q as THREE.Mesh).material as THREE.MeshBasicMaterial).color ? "#" + ((q as THREE.Mesh).material as THREE.MeshBasicMaterial).color.getHexString() : "")); un.push({ geo: gt, area: +area.toFixed(3), at: bb.getCenter(new THREE.Vector3()).toArray().map((v) => +v.toFixed(1)), size: bb.getSize(new THREE.Vector3()).toArray().map((v) => +v.toFixed(2)), chain }); }
    });
    if (un.length) out.unnamed = un.sort((a, b) => b.area - a.area).slice(0, 3); }
  // ---- the product piece (userData.product: the food in his hand): how big it is in the frame
  { const pb = new THREE.Box3(), tmp = new THREE.Box3(); let any = false;
    scene.traverse((o) => { const m = o as THREE.Mesh; if (!m.isMesh || !visibleChain(o)) return; let q: THREE.Object3D | null = o, hit = false; for (; q; q = q.parent) if (q.userData.product) { hit = true; break; } if (!hit) return; tmp.setFromObject(m); if (!tmp.isEmpty()) { pb.union(tmp); any = true; } });
    if (any) { const nb = ndcBox(pb, cam);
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
        const mt = m.material as THREE.MeshBasicMaterial; if (!mt || mt.side === THREE.BackSide || !mt.color) return; const mb2 = ndcBox(new THREE.Box3().setFromObject(m), cam), a2 = Math.max(0, Math.min(1, mb2.x1) - Math.max(-1, mb2.x0)) * Math.max(0, Math.min(1, mb2.y1) - Math.max(-1, mb2.y0));
        if (a2 / boxA > 0.02 && mt.map) cols.add("map"); if (a2 / boxA > 0.02) cols.add(mt.color.clone().multiplyScalar(1).getHexString().replace(/(.)(.)(.)(.)(.)(.)/, (_x, a3, _b, c3, _d, e3) => a3 + c3 + e3)); blank = Math.max(blank, a2 / boxA); });
      out.product = { colours: cols.size, blank: +blank.toFixed(2), sleeve: +sleeveOver.toFixed(3), arm: +armVis.toFixed(3),  area: +((Math.max(0, Math.min(1, nb.x1) - Math.max(-1, nb.x0)) * Math.max(0, Math.min(1, nb.y1) - Math.max(-1, nb.y0))) / 4).toFixed(3), box: [nb.x0, nb.y0, nb.x1, nb.y1].map((v) => +v.toFixed(3)) }; } }
  // ---- Dec 4 (Nintendo: the walk-through camera sat inside the door): the camera must never be inside any solid mesh's bounds
  { const ins: { name: string; geo: string; size: number }[] = [];
    scene.traverse((o) => { const m = o as THREE.Mesh; if (!m.isMesh || !visibleChain(o) || m.userData.noOcc || (m as unknown as { isInstancedMesh?: boolean }).isInstancedMesh) return;
      const mat = m.material as THREE.Material | undefined; if (mat && (mat.side === THREE.BackSide || (mat as THREE.MeshBasicMaterial).transparent)) return;
      const bb = new THREE.Box3().setFromObject(m); if (bb.isEmpty()) return; const sz = bb.getSize(new THREE.Vector3()), mx = Math.max(sz.x, sz.y, sz.z), mn = Math.min(sz.x, sz.y, sz.z);
      if (mx > 40 || mn < 0.05) return;                                    // skies / ground slabs / paper-thin planes are not solids
      if (bb.containsPoint(cam.position)) ins.push({ name: m.name || o.parent?.name || "", geo: m.geometry?.type ?? "", size: +mx.toFixed(2) }); });
    if (ins.length) out.camInside = ins.slice(0, 3); }
  // ---- mini-town buildings (userData.town walls / roofs / awnings) must carry brand colour: white / grey ones fail
  let tn = 0, tu = 0;
  scene.traverse((o) => { if (!o.userData.town || !(o as THREE.Mesh).isMesh || !visibleChain(o)) return; const mt = (o as THREE.Mesh).material as THREE.MeshBasicMaterial; const col = mt?.color; if (!col) return; tn++; const mx = Math.max(col.r, col.g, col.b), mn = Math.min(col.r, col.g, col.b); if (mx > 0.55 && mx - mn < 0.12) tu++; });
  if (tn) out.town = { n: tn, untinted: tu };
  // ---- Dec 7: another person's FACE half out of the frame fails (Ah.tsx hides such a bystander for the frame, so this stays 0 unless it is the cast)
  { const cut = faceCutChars(scene, cam, new Set(hero ? [hero.root] : []), (out.product as { box?: number[] } | undefined)?.box); out.faceCut = cut.length; if (cut.length) out.faceCutAt = cut.map((o) => [+o.getWorldPosition(new THREE.Vector3()).x.toFixed(2), +o.getWorldPosition(new THREE.Vector3()).z.toFixed(2)]); }
  // ---- Dec 7: an INSERT shows only its stage (rig + product + card): any other visible thing inside the frame is a leak (a desk, a bystander's face at the edge)
  if (p.pins) { const keep = new Set<THREE.Object3D>(p.cards); scene.traverse((o) => { if (o.userData.insertRig || o.userData.insertKeep) keep.add(o); }); const leak: string[] = [];
    scene.traverse((o) => { const m = o as THREE.Mesh; if (!m.isMesh || !visibleChain(o)) return; for (let q: THREE.Object3D | null = o; q; q = q.parent) if (keep.has(q)) return; const nb = ndcBox(new THREE.Box3().setFromObject(m), cam); if (nb.front && nb.x1 > -1 && nb.x0 < 1 && nb.y1 > -1 && nb.y0 < 1 && leak.length < 4) { const path: string[] = []; for (let q: THREE.Object3D | null = o; q && path.length < 6; q = q.parent) path.push(q.name || q.type); leak.push(path.join("<")); } });
    if (leak.length) out.insertLeak = leak;
  }
  out.text = { n, off, ...(off ? { offBox } : {}) }; out.wallText = scene.userData.wallTextStat;
  console.log("AHPROBE " + JSON.stringify(out));
}
