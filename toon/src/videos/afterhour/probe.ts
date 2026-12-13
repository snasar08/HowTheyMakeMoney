// RENDER PROBE (Dec 4, shared by every style). The plan can say anything; this measures the REAL three.js scene + camera of the frame that is being drawn:
//   hero screen box (height %, inside the frame), occluders (a mesh in front of the hero covering > 8% of the frame), a sit pose with no seat under him,
//   limb motion over the last 0.6 s (idle detection: the act's tick() is a pure function of t, so the earlier pose is re-evaluated, then restored), text panels fully on screen.
// Ah.tsx calls probeFrame() at the end of every frame it draws when the props carry `probe` (stills.mjs always sets it; cloud renders set AH_PROBE=1) and logs one
// "AHPROBE {json}" line per frame; stills.mjs / frames.mjs collect them into <prefix>probe.json; pipeline/quality_gates.py reads that sidecar.
import * as THREE from "three";
import type { Char } from "./char";
import { solids, personVis, peeks, textUp } from "./peek";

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

/** Dec 11 (tea228 / lemonade229 / cocoa230: wall_text_partial 1 + 1 + 3 shots, a sign 96 / 84 / 72 / 48% in the frame or half behind his head): wall text (userData.wallText) is WHOLE or ABSENT in every drawn frame, by construction.
 *  The gate's own measure (probeFrame `signs`: a 10 x 5 ray grid over the sign, a cell counts when it is inside the frame and no hero mesh is between it and the lens) is taken right before the draw; a sign with some but not all cells seen is hidden for that frame.
 *  Runs in the renderer (Ah.tsx, HANDS) so the plan never needs to predict a sign: whatever the camera pan / pull-back did, the picture never shows half a sign. */
export function hideClippedSigns(scene: THREE.Scene, cam: THREE.PerspectiveCamera, heroRoot?: THREE.Object3D): number {
  scene.updateMatrixWorld(true); cam.updateMatrixWorld(true);
  const signs: THREE.Mesh[] = [];
  scene.traverse((o) => { if (o.userData.signHid) { o.visible = true; o.userData.signHid = false; } });
  scene.traverse((o) => { const m = o as THREE.Mesh; if (o.userData.wallText && m.isMesh && visibleChain(o)) signs.push(m); });
  if (!signs.length) return 0;
  const hm: THREE.Object3D[] = []; heroRoot?.traverse((o) => { if ((o as THREE.Mesh).isMesh && visibleChain(o)) hm.push(o); });
  const rc = new THREE.Raycaster(); let hid = 0;
  for (const o of signs) {
    const gp = (o.geometry as THREE.PlaneGeometry).parameters, N = 10, M = 5; let ok = 0;
    for (let i = 0; i < N; i++) for (let j = 0; j < M; j++) { const pt = o.localToWorld(new THREE.Vector3(((i + 0.5) / N - 0.5) * gp.width, ((j + 0.5) / M - 0.5) * gp.height, 0)), q = pt.clone().project(cam);
      if (q.z >= 1 || Math.abs(q.x) > 1 || Math.abs(q.y) > 1) continue;
      const d = pt.clone().sub(cam.position), L = d.length(); rc.set(cam.position, d.normalize()); rc.near = 0; rc.far = Math.max(0, L - 0.02);
      if (hm.length && rc.intersectObjects(hm, false).length) continue; ok++; }
    if (ok > 0 && ok < N * M) { o.visible = false; o.userData.signHid = true; hid++; }
  }
  return hid;
}

/** Dec 11 (cocoa230 shot 13: a bystander cut by the frame edge in an insert, person_cut_edge): in a HANDS insert every background person (userData.extra) is WHOLE in the frame or ABSENT. The gate's own box (probeFrame `people`:
 *  the screen box of the person's meshes, shadow blob left out) reaching past +-0.97 while overlapping the frame hides the person for that frame. Runs in the renderer, so no plan has to predict where a bystander stands. */
export function hideClippedExtras(scene: THREE.Scene, cam: THREE.PerspectiveCamera): number {
  scene.updateMatrixWorld(true); cam.updateMatrixWorld(true);
  scene.traverse((o) => { if (o.userData.extraHid) { o.visible = true; o.userData.extraHid = false; } });
  const tb = new THREE.Box3(), pb = new THREE.Box3(); let hid = 0; const cut: THREE.Object3D[] = [];
  scene.traverse((o) => { if (!o.userData.extra || !visibleChain(o)) return; pb.makeEmpty();
    o.traverse((q) => { const m = q as THREE.Mesh; if (!m.isMesh || !visibleChain(q)) return; const mt = m.material as THREE.MeshBasicMaterial | undefined; if (m.geometry.type === "CircleGeometry" && mt && mt.transparent) return; tb.setFromObject(m); if (!tb.isEmpty()) pb.union(tb); });
    if (pb.isEmpty()) return; const nb = ndcBox(pb, cam); if (!nb.front || nb.x1 < -1 || nb.x0 > 1 || nb.y1 < -1 || nb.y0 > 1) return;
    if (nb.x0 < -0.97 || nb.x1 > 0.97 || nb.y0 < -0.97 || nb.y1 > 0.97) cut.push(o); });
  for (const o of cut) { o.visible = false; o.userData.extraHid = true; hid++; }
  return hid;
}

export function probeFrame(p: ProbeIn) {
  const { scene, cam, hero } = p;
  scene.updateMatrixWorld(true); cam.updateMatrixWorld(true); cam.updateProjectionMatrix();
  const out: Record<string, unknown> = { f: p.frame, shot: p.shot, ...(p.insert ? { insert: true } : {}) };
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
  // ---- Dec 8 (same_framing): his HEAD in the frame (centre + radius in NDC; r = the head's half height as a fraction of the frame half height) and the camera's elevation over his middle (< 0 = a low angle)
  { const rs = hero.root.getWorldScale(new THREE.Vector3()).y, hc = hero.root.localToWorld(new THREE.Vector3(0, hero.headY, 0)), pc = hc.clone().project(cam);
    const up = new THREE.Vector3().setFromMatrixColumn(cam.matrixWorld, 1).multiplyScalar(0.42 * rs), pt = hc.clone().add(up).project(cam), mid = heroBox.getCenter(new THREE.Vector3());
    out.head = { cx: +pc.x.toFixed(3), cy: +pc.y.toFixed(3), r: +Math.abs(pt.y - pc.y).toFixed(3) };
    { const tb = hero.root.getWorldPosition(new THREE.Vector3()); tb.y += 0.86; tb.project(cam); out.heroUp = +((pt.y - tb.y) / 2).toFixed(3); }   // Dec 9 (hero_small): the head box's top down to the table top (the part of him a mid shows), as a fraction of the frame height
    // Dec 8 (face_covered, Nintendo ending: the door leaf hung in front of his face): 5 rays from the camera to points just under the front of his head; a visible mesh (not him, not a card, not a glow / sky) hit first covers his face
    { const hs0 = new Set<THREE.Object3D>(); hero.root.traverse((o) => hs0.add(o)); const cs0 = new Set<THREE.Object3D>(p.cards);
      const cand: THREE.Object3D[] = []; scene.traverse((o) => { const m = o as THREE.Mesh; if (!m.isMesh || hs0.has(o) || !visibleChain(o) || cs0.has(o)) return; const mt = m.material as THREE.MeshBasicMaterial | undefined; if (mt && (mt.side === THREE.BackSide || mt.blending === THREE.AdditiveBlending || (mt.transparent && mt.opacity < 0.5))) return; cand.push(o); });
      const toC = cam.position.clone().sub(hc).normalize(), R = 0.42 * rs, rt = new THREE.Vector3().setFromMatrixColumn(cam.matrixWorld, 0), upv = new THREE.Vector3().setFromMatrixColumn(cam.matrixWorld, 1), rc = new THREE.Raycaster(); let blocked = 0; const by2: Record<string, number> = {};
      for (const [ax, ay] of [[0, 0], [0.5, 0], [-0.5, 0], [0, 0.5], [0, -0.5]]) { const pt = hc.clone().addScaledVector(toC, R * 0.8).addScaledVector(rt, ax * R * 0.6).addScaledVector(upv, ay * R * 0.6), d = pt.clone().sub(cam.position), L = d.length();
        rc.set(cam.position, d.normalize()); rc.near = 0; rc.far = L - 0.03; const hit = rc.intersectObjects(cand, false)[0];
        if (hit) { blocked++; const nm = (hit.object.name || hit.object.parent?.name || (hit.object as THREE.Mesh).geometry?.type || "mesh") + ""; by2[nm] = (by2[nm] ?? 0) + 1; } }
      out.headHidden = +(blocked / 5).toFixed(2); if (blocked) out.headBy = Object.entries(by2).sort((a, b) => b[1] - a[1])[0][0]; }
    out.camEl = +(Math.atan2(cam.position.y - mid.y, Math.hypot(cam.position.x - mid.x, cam.position.z - mid.z)) * 180 / Math.PI).toFixed(0); }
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
  // ---- HANDS format (Dec 4): the step object (userData.stepObj group, acts/hands.ts) must cover >= 8% of the frame and be fully visible in a close-up; nothing may hide it;
  // both arms must be joined to a visible shoulder (never a disembodied arm entering from the top edge)
  { const objs: THREE.Object3D[] = []; scene.traverse((o) => { if (o.userData.stepObj && visibleChain(o)) objs.push(o); });
    if (objs.length) {
      let rigOn = false; scene.traverse((o) => { if (o.userData.insertRig) rigOn = true; });
      const ob = new THREE.Box3(), tb = new THREE.Box3(); const objSet = new Set<THREE.Object3D>();
      // Dec 12 (H28, plant261 shot 16 obj_occluded at the sprout's sparks: a mid's object box took the celebration sparks flying 1.4 m wide, so the counter front "covered" the pot): the sparks (userData.spark) are decoration, never part of the named object
      const pbs: THREE.Box3[] = [];   // the object's MESH boxes: a hand touches / sinks into a part, not only the union box
      for (const g of objs) g.traverse((o) => { objSet.add(o); const m = o as THREE.Mesh; if (!m.isMesh || !visibleChain(o) || (o.userData.noBox && rigOn) || o.userData.spark) return; tb.setFromObject(m); if (!tb.isEmpty()) { ob.union(tb); pbs.push(tb.clone()); } });
      const nb = ndcBox(ob, cam), w = Math.max(0, Math.min(1, nb.x1) - Math.max(-1, nb.x0)), h = Math.max(0, Math.min(1, nb.y1) - Math.max(-1, nb.y0));
      const objDist = cam.position.distanceTo(ob.getCenter(new THREE.Vector3())), oc: { name: string; area: number }[] = [];
      // Dec 11 (H12, tea228 shot 16: a note on a tea TRAY: the tray slab was 2 cm thick, the sheet 1.4 cm, so the picture showed an empty tray and a pen): buried = the share (screen area) of the object's parts that the lens reaches only THROUGH a work surface (a ray from the camera to the part's top first hits a noOcc surface whose top is at or over the part's top); a cup standing on a tray is fine, a sheet inside its slab is gone
      let buried = 0; const burList: string[] = [];
      { const hit: THREE.Mesh[] = []; scene.traverse((o) => { const m = o as THREE.Mesh; if (m.isMesh && visibleChain(o) && !heroSet.has(o)) hit.push(m); });
        const rc = new THREE.Raycaster(), org = cam.position.clone(); let tot = 0, bur = 0;
        for (const pb of pbs) { const nb2 = ndcBox(pb, cam), a2 = Math.max(0, Math.min(1, nb2.x1) - Math.max(-1, nb2.x0)) * Math.max(0, Math.min(1, nb2.y1) - Math.max(-1, nb2.y0)); if (a2 <= 0) continue; tot += a2;
          const tp = pb.getCenter(new THREE.Vector3()); tp.y = pb.max.y - 0.0008; const dir = tp.clone().sub(org), dist = dir.length(); rc.set(org, dir.normalize()); rc.far = dist - 0.0005;
          const h0 = rc.intersectObjects(hit, false).find((x) => { const mt = x.object.material as THREE.Material; return mt.side !== THREE.BackSide && !(mt as THREE.MeshBasicMaterial).transparent; });
          if (h0 && h0.object.userData.noOcc && !objSet.has(h0.object) && new THREE.Box3().setFromObject(h0.object).max.y >= pb.max.y - 0.001) { bur += a2; burList.push("part top " + pb.max.y.toFixed(3) + " size " + pb.getSize(new THREE.Vector3()).toArray().map((v) => v.toFixed(3)).join("x") + " under " + (h0.object.name || h0.object.geometry?.type) + " top " + new THREE.Box3().setFromObject(h0.object).max.y.toFixed(3) + " box " + (() => { const q = new THREE.Box3().setFromObject(h0.object); return q.min.toArray().map((v) => v.toFixed(2)).join(",") + ".." + q.max.toArray().map((v) => v.toFixed(2)).join(","); })() + " part " + pb.min.toArray().map((v) => v.toFixed(2)).join(",") + ".." + pb.max.toArray().map((v) => v.toFixed(2)).join(",")); } }      // (a surface that hides the part from the lens AND reaches over its top: a rim in front of a tall cup does not count)
        buried = tot > 0 ? bur / tot : 0; }
      scene.traverse((o) => { const m = o as THREE.Mesh; if (!m.isMesh || objSet.has(o) || heroSet.has(o) || !visibleChain(o) || cardSet.has(o) || m.userData.noOcc) return;
        const mat = m.material as THREE.MeshBasicMaterial | undefined; if (mat && mat.transparent && mat.opacity < 0.5) return;
        const bb = new THREE.Box3().setFromObject(m); if (bb.isEmpty()) return; const sz = bb.getSize(new THREE.Vector3()); if (Math.max(sz.x, sz.y, sz.z) > BIG) return;
        if (bb.max.y <= ob.min.y + 0.03) return;   // Dec 8: a surface the object stands on (the table top / its pedestal, entirely below the object's base) cannot hide it from a camera above the table
        if (cam.position.distanceTo(bb.getCenter(new THREE.Vector3())) >= objDist - 0.1) return; const b2 = ndcBox(bb, cam); if (!b2.front) return;
        const a = (Math.max(0, Math.min(1, b2.x1) - Math.max(-1, b2.x0)) * Math.max(0, Math.min(1, b2.y1) - Math.max(-1, b2.y0))) / 4;
        if (a > 0.08 && b2.x0 < nb.x1 && b2.x1 > nb.x0 && b2.y0 < nb.y1 && b2.y1 > nb.y0) oc.push({ name: (m.name || m.parent?.name || m.geometry?.type || "mesh").toString().slice(0, 24), area: +a.toFixed(3) }); });
      const sh = (hn: "l" | "r") => { const v = new THREE.Vector3(); hero.hand(hn).parent!.parent!.getWorldPosition(v); v.project(cam); return v; };
      const hd = (hn: "l" | "r") => { const v = new THREE.Vector3(); hero.hand(hn).getWorldPosition(v); v.project(cam); return v; };
      const inF = (v: THREE.Vector3) => v.z < 1 && Math.abs(v.x) < 0.99 && Math.abs(v.y) < 0.99;
      const ext = (hn: "l" | "r") => { const a = new THREE.Vector3(), b = new THREE.Vector3(), el = hero.hand(hn).parent!; hero.hand(hn).parent!.parent!.getWorldPosition(a); hero.hand(hn).getWorldPosition(b); return +(a.distanceTo(b) / (el.position.length() + hero.hand(hn).position.length())).toFixed(2); };   // Dec 11 (H8): shoulder-hand distance / full reach (1 = a straight stick)
      const arms = (["l", "r"] as const).map((hn) => ({ shoulder: inF(sh(hn)), hand: inF(hd(hn)), ext: ext(hn) }));
      let rig = false; scene.traverse((o) => { if (o.userData.insertRig) rig = true; });
      let sleeveOver = 0;   // a rig sleeve may cover <= 10% of the object's box (the first 0.12 m past the hand is the hand itself)
      if (rig && nb.front) { const bw = Math.max(1e-6, (nb.x1 - nb.x0) * (nb.y1 - nb.y0)), tf = Math.tan((cam.fov * Math.PI) / 360);
        scene.traverse((o) => { if (!o.userData.sleeve || !visibleChain(o)) return; o.updateWorldMatrix(true, false);
          const a = new THREE.Vector3(0, -0.5, 0).applyMatrix4(o.matrixWorld), b = new THREE.Vector3(0, 0.5, 0).applyMatrix4(o.matrixWorld), L = a.distanceTo(b); if (L < 0.2) return;
          let ins = 0, pv: THREE.Vector3 | null = null; const mid = a.clone().lerp(b, 0.5), wid = 0.11 / (cam.position.distanceTo(mid) * tf);
          for (let j = 0; j <= 60; j++) { const m = 0.12 / L + (1 - 0.12 / L) * (j / 60), q = a.clone().lerp(b, m).project(cam);
            if (pv && q.z < 1 && q.x >= nb.x0 && q.x <= nb.x1 && q.y >= nb.y0 && q.y <= nb.y1) ins += Math.hypot(q.x - pv.x, q.y - pv.y); pv = q; }
          sleeveOver = Math.max(sleeveOver, (ins * wid) / bw); }); }
      // the object's REAL footprint: world bounds of its visible meshes (no flight trail / tape / flag), divided by the group's scale: pipeline/footprint.py turns these into content/footprints.json
      const fb = new THREE.Box3(); let gs = 1; for (const g of objs) { gs = g.scale.x || 1; g.traverse((o) => { const m = o as THREE.Mesh; if (!m.isMesh || !visibleChain(o) || o.userData.noBox) return; tb.setFromObject(m); if (!tb.isEmpty()) fb.union(tb); }); }
      const fsz = fb.isEmpty() ? [0, 0, 0] : fb.getSize(new THREE.Vector3()).toArray().map((v) => +(v / gs).toFixed(3));
      // face_covered: the object's screen box over his FACE box (a result shot must keep the face clear)
      let faceCover = 0; if (!rig && hero.root.visible) { const hc = hero.root.getWorldPosition(new THREE.Vector3()); hc.y += hero.headY * hero.root.scale.y; const c0 = hc.clone().project(cam), c1 = hc.clone().add(new THREE.Vector3(0, 0.2, 0)).project(cam), c2 = hc.clone().add(new THREE.Vector3(0.2, 0, 0).applyQuaternion(cam.quaternion)).project(cam);
        const ry = Math.abs(c1.y - c0.y), rx = Math.abs(c2.x - c0.x), fx0 = c0.x - rx, fx1 = c0.x + rx, fy0 = c0.y - ry, fy1 = c0.y + ry;
        if (objDist < cam.position.distanceTo(hc) && c0.z < 1) faceCover = (Math.max(0, Math.min(fx1, nb.x1) - Math.max(fx0, nb.x0)) * Math.max(0, Math.min(fy1, nb.y1) - Math.max(fy0, nb.y0))) / Math.max(1e-6, (fx1 - fx0) * (fy1 - fy0)); }
      // Dec 10 (tea12 shots 9 + 12: the back of his big head filled a third of the picture and sat in front of the work): headShare = his head's outline (radius x 1.3: hair + ink) as a share of the frame, clipped to it;
      // headOver = the share of the OBJECT's box the head covers when the head is nearer the camera than the object (the hero's own head is not an "occluder": heroSet is skipped above)
      let headShare = 0, headOver = 0, headClip = 1;
      if (!rig && hero.root.visible && out.head) { const hd0 = out.head as { cx: number; cy: number; r: number }, ry = hd0.r * 1.3, rx = ry / (cam.aspect || 0.5625), hc2 = hero.root.localToWorld(new THREE.Vector3(0, hero.headY, 0));
        const cw = Math.max(0, Math.min(1, hd0.cx + rx) - Math.max(-1, hd0.cx - rx)), ch = Math.max(0, Math.min(1, hd0.cy + ry) - Math.max(-1, hd0.cy - ry)); headShare = +((Math.PI / 4) * cw * ch / 4).toFixed(3); headClip = +(cw * ch / Math.max(1e-6, 4 * rx * ry)).toFixed(3);
        if (cam.position.distanceTo(hc2) < objDist && nb.front) { let inn = 0, tot = 0; for (let i = 0; i < 12; i++) for (let j = 0; j < 12; j++) { const x = nb.x0 + (nb.x1 - nb.x0) * (i + 0.5) / 12, y = nb.y0 + (nb.y1 - nb.y0) * (j + 0.5) / 12; tot++; if (((x - hd0.cx) / rx) ** 2 + ((y - hd0.cy) / ry) ** 2 <= 1) inn++; } headOver = +(inn / tot).toFixed(3); } }
      // Dec 8 (product_generic, ported from BUILD 2d8755a): how many distinct colours the object shows and how much of its box ONE plain mesh covers (a blank slab = < 3 colours or > 50%)
      const cols = new Set<string>(); let blank = 0; const boxA = Math.max(1e-6, (nb.x1 - nb.x0) * (nb.y1 - nb.y0));
      for (const g of objs) g.traverse((o) => { const m = o as THREE.Mesh; if (!m.isMesh || !visibleChain(o) || (o.userData.noBox && rigOn)) return; const mt = m.material as THREE.MeshBasicMaterial; if (!mt || mt.side === THREE.BackSide || !mt.color || (mt.transparent && mt.opacity < 0.5)) return;
        const mb2 = ndcBox(new THREE.Box3().setFromObject(m), cam), a2 = Math.max(0, Math.min(1, mb2.x1) - Math.max(-1, mb2.x0)) * Math.max(0, Math.min(1, mb2.y1) - Math.max(-1, mb2.y0));
        if (a2 / boxA > 0.02 && mt.map) cols.add("map"); if (a2 / boxA > 0.02) cols.add(mt.color.getHexString().replace(/(.)(.)(.)(.)(.)(.)/, (_x, a3, _b, c3, _d, e3) => a3 + c3 + e3)); blank = Math.max(blank, a2 / boxA); });
      // Dec 8 (hands drawn through the object): the deepest a rig hand / thumb sphere sits inside the object's world box (0 = outside or touching)
      let handPen = 0;
      if (rig && !ob.isEmpty()) scene.traverse((o) => { if ((o.name !== "forearm_hand" && o.name !== "forearm_thumb") || !visibleChain(o)) return; o.updateWorldMatrix(true, false);
        const ctr = new THREE.Vector3().setFromMatrixPosition(o.matrixWorld), rad = ((o as THREE.Mesh).geometry as THREE.SphereGeometry).parameters.radius * new THREE.Vector3().setFromMatrixScale(o.matrixWorld).x;
        for (const bq of pbs) { const q = ctr.clone().clamp(bq.min, bq.max), d = ctr.distanceTo(q);
          const pen = d > 1e-6 ? Math.max(0, rad - d) : rad + Math.min(ctr.x - bq.min.x, bq.max.x - ctr.x, ctr.y - bq.min.y, bq.max.y - ctr.y, ctr.z - bq.min.z, bq.max.z - ctr.z);
          handPen = Math.max(handPen, pen); } });
      // Dec 8 (Sam: hands missing from the inserts): how many rig hands have their centre inside the frame (hands_empty gate: 0 = no hand in the picture)
      let handsIn = 0;
      if (rig) scene.traverse((o) => { if (o.name !== "forearm_hand" || !visibleChain(o)) return; o.updateWorldMatrix(true, false); const q = new THREE.Vector3().setFromMatrixPosition(o.matrixWorld).project(cam); if (q.z < 1 && Math.abs(q.x) <= 1 && Math.abs(q.y) <= 1) handsIn++; });
      // Dec 9 (tea9 tiles 3 + 15: a tube forearm across half the picture; gate forearm_long): the part of each forearm that shows (hand centre -> where the sleeve leaves the frame, or its far end if that is inside), in frame heights,
      // divided by the hand's own diameter in frame heights. A forearm has a fixed length: a long visible one means the hand is far from the edge it comes from.
      let fore = 0, foreLen = 0, foreHand = 0, handSz = 0;   // handSz (H15, tea228 shot 6: a near insert camera put the free hand at the lens, a fist across 40% of the width): the biggest rig hand's diameter in frame heights (a hand behind the lens or within 0.4 m of it counts 1)
      if (rig) scene.traverse((o) => { if (o.name !== "forearm_sleeve" || !visibleChain(o)) return; const hd = o.parent?.children.find((q) => q.name === "forearm_hand"); if (!hd) return; o.updateWorldMatrix(true, false); hd.updateWorldMatrix(true, false);
        const h = new THREE.Vector3().setFromMatrixPosition(hd.matrixWorld), rad = ((hd as THREE.Mesh).geometry as THREE.SphereGeometry).parameters.radius * new THREE.Vector3().setFromMatrixScale(hd.matrixWorld).x;
        const ea = o.localToWorld(new THREE.Vector3(0, 0.5, 0)), eb = o.localToWorld(new THREE.Vector3(0, -0.5, 0)), far = ea.distanceTo(h) > eb.distanceTo(h) ? ea : eb;
        const p0 = h.clone().project(cam); if (p0.z > 1 || Math.abs(p0.x) > 1 || Math.abs(p0.y) > 1) return;
        const up = new THREE.Vector3().setFromMatrixColumn(cam.matrixWorld, 1), hs = Math.abs(h.clone().addScaledVector(up, rad).project(cam).y - p0.y);
        let ln = 0, prev = p0, vq = new THREE.Vector3();   // walk the sleeve in 3D (a far end behind the lens projects wrongly): the screen path length until it leaves the frame
        for (let i = 1; i <= 48; i++) { vq.copy(h).lerp(far, i / 48).project(cam); if (vq.z > 1 || Math.abs(vq.x) > 1 || Math.abs(vq.y) > 1) break; ln += Math.hypot((vq.x - prev.x) * (1080 / 1920) / 2, (vq.y - prev.y) / 2); prev = vq.clone(); }
        const ratio = ln / Math.max(1e-6, hs);
        if (ratio > fore) { fore = ratio; foreLen = ln; foreHand = hs; } });
      if (rig) scene.traverse((o) => { if (o.name !== "forearm_hand" || !visibleChain(o)) return; o.updateWorldMatrix(true, false); const h = new THREE.Vector3().setFromMatrixPosition(o.matrixWorld), rad = ((o as THREE.Mesh).geometry as THREE.SphereGeometry).parameters.radius * new THREE.Vector3().setFromMatrixScale(o.matrixWorld).x, p0 = h.clone().project(cam);
        if (p0.z > 1 || h.distanceTo(cam.position) < 0.4) { handSz = Math.max(handSz, 1); return; } if (Math.abs(p0.x) > 1.3 || Math.abs(p0.y) > 1.3) return;
        handSz = Math.max(handSz, Math.abs(h.clone().addScaledVector(new THREE.Vector3().setFromMatrixColumn(cam.matrixWorld, 1), rad).project(cam).y - p0.y)); });
      // Dec 9 (Sam, tea8: the hands never touched the cup, the jug floated): (1) hand_contact: the screen boxes of the rig hands + the gap (metres) from the nearest hand / thumb sphere to the object's world box;
      // (2) unsupported: every top-level part of the step object must rest on the table (its base at the table top) or on another supported part, or be held (a hand / thumb sphere within 4 cm), else it floats
      const hp: { c: THREE.Vector3; r: number; hand: boolean }[] = [];
      if (rig) scene.traverse((o) => { if ((o.name !== "forearm_hand" && o.name !== "forearm_thumb") || !visibleChain(o)) return; o.updateWorldMatrix(true, false);
        hp.push({ c: new THREE.Vector3().setFromMatrixPosition(o.matrixWorld), r: ((o as THREE.Mesh).geometry as THREE.SphereGeometry).parameters.radius * new THREE.Vector3().setFromMatrixScale(o.matrixWorld).x, hand: o.name === "forearm_hand" }); });
      else (["l", "r"] as const).forEach((hn) => { const v = new THREE.Vector3(); hero.hand(hn).getWorldPosition(v); hp.push({ c: v, r: 0.1, hand: true }); });   // the character's stick hand (IK, wrist point): a 10 cm reach counts as holding
      const gapTo = (b: THREE.Box3) => hp.reduce((m, h) => Math.min(m, Math.max(0, h.c.distanceTo(h.c.clone().clamp(b.min, b.max)) - h.r)), 9);
      const hbx = hp.filter((h) => h.hand).map((h) => { const q = h.c.clone().project(cam), qx = h.c.clone().add(new THREE.Vector3().setFromMatrixColumn(cam.matrixWorld, 0).multiplyScalar(h.r)).project(cam), qy = h.c.clone().add(new THREE.Vector3().setFromMatrixColumn(cam.matrixWorld, 1).multiplyScalar(h.r)).project(cam), rx = Math.abs(qx.x - q.x), ry = Math.abs(qy.y - q.y);
        return [q.x - rx, q.y - ry, q.x + rx, q.y + ry].map((v) => +v.toFixed(3)); });
      const handGap = pbs.length ? pbs.reduce((m, b) => Math.min(m, gapTo(b)), 9) : 9;
      const tY = objs.map((g) => g.userData.tableY as number | undefined).find((v) => v !== undefined), unsup: string[] = [];
      if (tY !== undefined) {
        const kids: { n: string; b: THREE.Box3 }[] = [];
        for (const g of objs) for (const ch of g.children) { if (!visibleChain(ch) || ch.userData.noBox || ch.userData.noSupport) continue; const bq = new THREE.Box3(); let any = false;
          ch.traverse((o) => { const m = o as THREE.Mesh; if (!m.isMesh || !visibleChain(o) || o.userData.noBox || o.userData.noSupport) return; const mt = m.material as THREE.MeshBasicMaterial; if (mt && (mt.side === THREE.BackSide || (mt.transparent && mt.opacity < 0.5))) return; tb.setFromObject(m); if (!tb.isEmpty()) { bq.union(tb); any = true; } });
          if (any) kids.push({ n: (ch.name || "part") + "#" + g.children.indexOf(ch), b: bq }); }
        const okv = kids.map((k) => k.b.min.y <= tY + 0.03 || gapTo(k.b) <= 0.04);
        for (let it = 0; it < 4; it++) kids.forEach((k, i) => { if (okv[i]) return; kids.forEach((q, j) => { if (okv[j] && (q.b.containsPoint(k.b.getCenter(new THREE.Vector3())) /* Dec 10: a part INSIDE a supported container (a spoon in the cup) is carried by it */ || Math.abs(k.b.min.y - q.b.max.y) <= 0.03) && k.b.min.x < q.b.max.x && k.b.max.x > q.b.min.x && k.b.min.z < q.b.max.z && k.b.max.z > q.b.min.z) okv[i] = true; }); });
        kids.forEach((k, i) => { if (!okv[i]) unsup.push(k.n + " base " + (k.b.min.y - tY).toFixed(2) + " m over the table, nearest hand " + (gapTo(k.b) * 100).toFixed(0) + " cm"); });
      }
      out.cam = cam.position.toArray().map((v) => +v.toFixed(2)); out.camq = cam.getWorldDirection(new THREE.Vector3()).toArray().map((v) => +v.toFixed(2)); out.fov = cam.fov;
      out.hands = true; out.rig = rig; out.obj = { share: +((w * h) / 4).toFixed(3), full: nb.front && nb.x0 >= -1 && nb.x1 <= 1 && nb.y0 >= -1 && nb.y1 <= 1, box: [nb.x0, nb.y0, nb.x1, nb.y1].map((v) => +v.toFixed(3)), buried: +buried.toFixed(2), burList: burList.slice(0, 3), occ: oc.slice(0, 3), sleeve: +sleeveOver.toFixed(3), wsize: fsz, face: +faceCover.toFixed(3), headShare, headOver, headClip, colours: cols.size, blank: +blank.toFixed(2), handPen: +handPen.toFixed(3), handsIn, handBoxes: hbx, handGap: +handGap.toFixed(3), unsup, fore: +fore.toFixed(2), foreLen: +foreLen.toFixed(3), foreHand: +foreHand.toFixed(3), handSz: +handSz.toFixed(3) };
      // Dec 10 (tea17 shot 17: hands over a note and NO pen): a write act holds a visible pen (userData.pen, the group origin is the nib) whose tip rests on the paper (userData.paper); the gate also needs it to move between the shot's frames
      { const pens: THREE.Object3D[] = []; scene.traverse((o) => { if (o.userData.pen && visibleChain(o)) pens.push(o); });
        if (pens.length) { const pb = new THREE.Box3(), tp = new THREE.Vector3(); pens[0].traverse((o) => { const m = o as THREE.Mesh; if (!m.isMesh || !visibleChain(o)) return; tb.setFromObject(m); if (!tb.isEmpty()) pb.union(tb); });
          pens[0].updateWorldMatrix(true, false); tp.setFromMatrixPosition(pens[0].matrixWorld);
          let paperTop = -9; const pq = new THREE.Box3(); scene.traverse((o) => { const m = o as THREE.Mesh; if (!m.isMesh || !o.userData.paper || !visibleChain(o)) return; tb.setFromObject(m); if (!tb.isEmpty()) { pq.union(tb); paperTop = Math.max(paperTop, tb.max.y); } });
          const ks2 = Math.max(0.3, objs[0].scale.x || 1), np = ndcBox(pb, cam), tn = tp.clone().project(cam), pw = Math.max(0, Math.min(1, np.x1) - Math.max(-1, np.x0)), ph = Math.max(0, Math.min(1, np.y1) - Math.max(-1, np.y0));
          const onPaper = paperTop > -9 && Math.abs(tp.y - paperTop) <= 0.012 * ks2 && tp.x >= pq.min.x - 0.03 * ks2 && tp.x <= pq.max.x + 0.03 * ks2 && tp.z >= pq.min.z - 0.03 * ks2 && tp.z <= pq.max.z + 0.03 * ks2;
          const inF2 = tn.z < 1 && Math.abs(tn.x) < 0.98 && Math.abs(tn.y) < 0.98;
          const covered = rig && hbx.some((h) => tn.x > h[0] && tn.x < h[2] && tn.y > h[1] && tn.y < h[3]);
          out.pen = { share: +((pw * ph) / 4).toFixed(4), onPaper, gap: +((tp.y - paperTop) / ks2).toFixed(4), inFrame: inF2, covered, tip: tp.toArray().map((v) => +v.toFixed(3)) }; } }
      out.arms = arms;
    } }
  // ---- Dec 10 (tea17 shot 4: a cluster of tea boxes hung in the air at head height): every tagged piece of the room dressing (userData.dress, acts/hands.ts) must stand on the floor or on another piece below it
  // (a mesh whose box reaches from under its base up to it and overlaps its footprint); wall decals (< 6 cm deep) are exempt. out.floating lists the unsupported pieces that show in the frame.
  { const it: { m: THREE.Mesh; bb: THREE.Box3; sz: THREE.Vector3 }[] = [];
    scene.traverse((o) => { const m = o as THREE.Mesh; if (!m.isMesh || !o.userData.dress || !visibleChain(o)) return; const mt = m.material as THREE.MeshBasicMaterial; if (mt && (mt.side === THREE.BackSide || (mt.transparent && mt.opacity < 0.5))) return;
      const bb = new THREE.Box3().setFromObject(m); if (!bb.isEmpty()) it.push({ m, bb, sz: bb.getSize(new THREE.Vector3()) }); });
    if (it.length) {
      // Dec 10 (tea18: 6 shots flagged cups on a diner counter and a window frame): anything that rests on ANY visible mesh below it counts, not only on tagged dressing (a counter / bench / table of the place kit is no "dress"), and a piece tagged userData.wall is fixed to the wall (window frame + sill)
      const others: typeof it = []; scene.traverse((o) => { const m = o as THREE.Mesh; if (!m.isMesh || o.userData.dress || !visibleChain(o)) return; const mt = m.material as THREE.MeshBasicMaterial; if (mt && (mt.side === THREE.BackSide || (mt.transparent && mt.opacity < 0.5))) return;
        const bb = new THREE.Box3().setFromObject(m); if (!bb.isEmpty()) others.push({ m, bb, sz: bb.getSize(new THREE.Vector3()) }); });
      const ok = it.map((q) => q.m.userData.wall === true || q.bb.min.y <= 0.1 || Math.max(q.sz.x, q.sz.y) > 3 || q.sz.z < 0.06 || (q.sz.y < 0.004 && q.bb.min.y < 1.2));
      const sup = (a: (typeof it)[0], b: (typeof it)[0]) => b !== a && b.sz.z >= 0.06 && b.bb.min.y < a.bb.min.y - 0.005 && b.bb.max.y >= a.bb.min.y - 0.03 && b.bb.min.x < a.bb.max.x + 0.03 && b.bb.max.x > a.bb.min.x - 0.03 && b.bb.min.z < a.bb.max.z + 0.03 && b.bb.max.z > a.bb.min.z - 0.03;
      for (let r = 0; r < 8; r++) { let ch = false; it.forEach((a, i) => { if (ok[i]) return; if (it.some((b, j) => ok[j] && sup(a, b)) || others.some((b) => sup(a, b))) { ok[i] = true; ch = true; } }); if (!ch) break; }
      const fl: { name: string; y: number; share: number; box: number[]; up: string }[] = [];
      it.forEach((a, i) => { if (ok[i]) return; const nb = ndcBox(a.bb, cam); if (!nb.front) return; const sh = (Math.max(0, Math.min(1, nb.x1) - Math.max(-1, nb.x0)) * Math.max(0, Math.min(1, nb.y1) - Math.max(-1, nb.y0))) / 4; if (sh < 0.003) return;
        fl.push({ name: (a.m.name || a.m.parent?.name || a.m.geometry?.type || "mesh").toString().slice(0, 24), y: +a.bb.min.y.toFixed(2), share: +sh.toFixed(3), up: ((): string => { const r: string[] = []; let o: THREE.Object3D | null = a.m; for (let k = 0; o && k < 6; k++, o = o.parent) r.push((o.name || o.type) + (o.userData.dress ? "*" : "")); return r.join("<"); })(), box: [a.bb.min.x, a.bb.min.y, a.bb.min.z, a.bb.max.x, a.bb.max.y, a.bb.max.z].map((v) => +v.toFixed(2)) }); });
      out.floating = fl.sort((x, y) => y.share - x.share).slice(0, 4); } }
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
  out.motion = +motion.toFixed(3);
  out.idle = motion < 0.18;
  // ---- text panels fully on screen
  let off = 0, n = 0;
  for (const m of p.cards) { if (!visibleChain(m)) continue; n++; const nb = ndcBox(new THREE.Box3().setFromObject(m), cam); if (!nb.front || nb.x0 < -1 || nb.x1 > 1 || nb.y0 < -1 || nb.y1 > 1) off++; }
  scene.traverse((o) => { if (!o.userData.popup || !(o as THREE.Mesh).isMesh || !visibleChain(o)) return; n++; const nb = ndcBox(new THREE.Box3().setFromObject(o), cam); if (!nb.front || nb.x0 < -1 || nb.x1 > 1 || nb.y0 < -1 || nb.y1 > 1) off++; });
  out.text = { n, off };
  // ---- Dec 10 (tea13 shot 11: a kettle turned upside down / sideways over no cup): a HELD VESSEL (userData.heldVessel, acts/hands.ts pour) keeps its up-axis within 100 degrees of vertical; while it pours
  // (userData.pouring) its spout tip (userData.pourTip) is over the target cup's rim circle and above its rim; neither the spout nor the cup's rim is hidden behind the vessel's own body (userData.pourTarget = the cup group); held.away = how far (degrees) the spout points from straight away from the lens.
  { let vessel: THREE.Object3D | undefined, target: THREE.Object3D | undefined, tipO: THREE.Object3D | undefined;
    scene.traverse((o) => { if (!visibleChain(o)) return; if (o.userData.heldVessel) vessel = o; if (o.userData.pourTarget) target = o; if (o.userData.pourTip) tipO = o; });
    if (vessel && target && tipO) {
      const ves = vessel as THREE.Object3D, tg = target as THREE.Object3D;
      ves.updateWorldMatrix(true, true); tg.updateWorldMatrix(true, true);
      const upv = new THREE.Vector3(0, 1, 0).transformDirection(ves.matrixWorld), upDeg = Math.acos(Math.max(-1, Math.min(1, upv.y))) * 180 / Math.PI;
      const tip = (tipO as THREE.Object3D).getWorldPosition(new THREE.Vector3()), ctr = tg.getWorldPosition(new THREE.Vector3()), rim = tg.localToWorld(new THREE.Vector3(0, (tg.userData.rimTop as number) ?? 0.14, 0));
      const sc = tg.getWorldScale(new THREE.Vector3()).x || 1, rimR = ((tg.userData.rimR as number) ?? 0.11) * sc, pouring = !!ves.userData.pouring;
      const over = Math.hypot(tip.x - ctr.x, tip.z - ctr.z) <= rimR + 0.03 * sc && tip.y >= rim.y - 0.01 * sc;
      const vm: THREE.Object3D[] = []; ves.traverse((o) => { if ((o as THREE.Mesh).isMesh && visibleChain(o)) vm.push(o); });
      const rc = new THREE.Raycaster(), hid = (pt: THREE.Vector3, tol: number) => { const d = pt.clone().sub(cam.position), L = d.length(); rc.set(cam.position, d.normalize()); rc.near = 0; rc.far = Math.max(0, L - tol * sc); return rc.intersectObjects(vm, false).length > 0; };
      const inF = (pt: THREE.Vector3) => { const q = pt.clone().project(cam); return q.z < 1 && Math.abs(q.x) <= 1 && Math.abs(q.y) <= 1; };
      const bp = ves.getWorldPosition(new THREE.Vector3()), sd = new THREE.Vector2(tip.x - bp.x, tip.z - bp.z).normalize(), vd = new THREE.Vector2(bp.x - cam.position.x, bp.z - cam.position.z).normalize();
      const away = Math.acos(Math.max(-1, Math.min(1, sd.dot(vd)))) * 180 / Math.PI;      // 0 = the spout points straight away from the lens (the kettle's body is between the lens and the cup: a view from the handle side)
      out.held = { up: +upDeg.toFixed(0), away: +away.toFixed(0), pouring, over, spoutHidden: hid(tip, 0.07), cupHidden: hid(rim, 0.05), tipIn: inF(tip), cupIn: inF(rim) };
    } }
  // ---- Dec 10 (tea13 shot 1: the head covered half of the LEAF & CO sign): wall text (userData.wallText) is fully visible or fully hidden: the share of a sign's surface that is inside the frame and not behind the hero (a grid of rays) is 0 or ~1
  { const signs: number[] = []; const hrc = new THREE.Raycaster(), hm: THREE.Object3D[] = []; hero.root.traverse((o) => { if ((o as THREE.Mesh).isMesh && visibleChain(o)) hm.push(o); });
    scene.traverse((o) => { const m = o as THREE.Mesh; if (!o.userData.wallText || !m.isMesh || !visibleChain(o)) return; o.updateWorldMatrix(true, false);
      const gp = (m.geometry as THREE.PlaneGeometry).parameters, N = 10, M = 5; let ok = 0;
      for (let i = 0; i < N; i++) for (let j = 0; j < M; j++) { const pt = o.localToWorld(new THREE.Vector3(((i + 0.5) / N - 0.5) * gp.width, ((j + 0.5) / M - 0.5) * gp.height, 0)), q = pt.clone().project(cam);
        if (q.z >= 1 || Math.abs(q.x) > 1 || Math.abs(q.y) > 1) continue;
        const d = pt.clone().sub(cam.position), L = d.length(); hrc.set(cam.position, d.normalize()); hrc.near = 0; hrc.far = Math.max(0, L - 0.02);
        if (hrc.intersectObjects(hm, false).length) continue; ok++; }
      signs.push(+(ok / (N * M)).toFixed(2)); });
    if (signs.length) out.signs = signs; }
  // ---- Dec 10 (tea14 shot 11, person_cut_edge): every visible background PERSON (userData.extra roots: crowd.ts / makeExtra) that overlaps the frame: its screen box [x0, y0, x1, y1] (shadow blob left out); quality_gates fails a person
  // who shows only partly at the frame edge in an insert
  { const ppl: number[][] = [];
    scene.traverse((o) => { if (!o.userData.extra || !visibleChain(o)) return; const pb = new THREE.Box3(), tb2 = new THREE.Box3();
      o.traverse((q) => { const m = q as THREE.Mesh; if (!m.isMesh || !visibleChain(q)) return; const mt = m.material as THREE.MeshBasicMaterial | undefined; if (m.geometry.type === "CircleGeometry" && mt && mt.transparent) return; tb2.setFromObject(m); if (!tb2.isEmpty()) pb.union(tb2); });
      if (pb.isEmpty()) return; const nb = ndcBox(pb, cam); if (!nb.front || nb.x1 < -1 || nb.x0 > 1 || nb.y1 < -1 || nb.y0 > 1) return; ppl.push([nb.x0, nb.y0, nb.x1, nb.y1].map((v) => +v.toFixed(3))); });
    if (ppl.length) out.people = ppl; }
  // ---- Dec 11 (tea228 / lemonade229 / cocoa230): peek = a bystander whose HEAD shows (>= 45% of its points seen from the lens) while his BODY is hidden (< 20%) = a floating head over a booth back; tdir = every flat text plate (userData.txt) in the frame:
  // degrees its letters' top is turned off screen-up (0 upright, 180 upside down), whether it faces the lens, its share of the frame
  { const cand = solids(scene, (o) => { if (!hero) return false; for (let q: THREE.Object3D | null = o; q; q = q.parent) if (q === hero.root) return true; return false; }), pk: Record<string, number | number[]>[] = [], td: Record<string, number>[] = [];
    scene.traverse((o) => { if (!o.userData.extra || !visibleChain(o)) return; const v = personVis([cam.position], o, cand); if (!v || !peeks(v)) return;
      const hc = new THREE.Vector3((v.box.min.x + v.box.max.x) / 2, v.box.max.y - 0.12, (v.box.min.z + v.box.max.z) / 2).project(cam); if (hc.z > 1 || Math.abs(hc.x) > 1 || Math.abs(hc.y) > 1) return;
      const nb = ndcBox(v.box, cam); pk.push({ head: +v.head.toFixed(2), body: +v.body.toFixed(2), box: [nb.x0, nb.y0, nb.x1, nb.y1].map((q) => +q.toFixed(3)) }); });
    scene.traverse((o) => { if (!o.userData.txt || !visibleChain(o)) return; const bb = new THREE.Box3().setFromObject(o); if (bb.isEmpty()) return; const nb = ndcBox(bb, cam); if (!nb.front) return;
      const w = Math.max(0, Math.min(1, nb.x1) - Math.max(-1, nb.x0)), h = Math.max(0, Math.min(1, nb.y1) - Math.max(-1, nb.y0)), sh = w * h / 4; if (sh < 0.002) return;
      const t = textUp(o, cam); if (t) td.push({ ang: +t.ang.toFixed(0), front: t.front, share: +sh.toFixed(4) }); });
    if (pk.length) out.peek = pk; if (td.length) out.tdir = td; }
  // ---- Dec 11 (tea24 shot 9: a big black curved shape across the top right, a lamp shade hung beside the lens): NEAR-PLANE INTRUSION. A 12 x 20 grid of rays from the lens: a cell whose FIRST visible hit lies within NEAR_M and is not the hero, a card, a hand rig, the step object,
  // a hand-held thing or a surface seen from above (a floor / table top: normal up) is "foreign near". out.near = {share (of the cells), corner (the worst 2 x 2 corner block's share), dist, name} for the gate (quality_gates.check_near).
  { const NEAR_M = 1.3, GX = 12, GY = 20, rc = new THREE.Raycaster(), cand: THREE.Object3D[] = [];
    const heroS = new Set<THREE.Object3D>(); if (hero) hero.root.traverse((o) => heroS.add(o));
    const cardS = new Set<THREE.Object3D>(p.cards);
    const okChain = (o: THREE.Object3D) => { for (let q: THREE.Object3D | null = o; q; q = q.parent) { if (q.userData.noOcc || q.userData.stepObj || q.userData.insertRig || q.userData.noBox || heroS.has(q) || cardS.has(q)) return true; } return false; };
    scene.traverse((o) => { const m = o as THREE.Mesh; if (!m.isMesh || !visibleChain(o)) return; const mt = m.material as THREE.MeshBasicMaterial | undefined; if (mt && ((mt.transparent && mt.opacity < 0.5) || mt.side === THREE.BackSide)) return; cand.push(o); });
    const hit = new Map<string, number>(); let n = 0, corner = [0, 0, 0, 0], cornerN = [0, 0, 0, 0], dMin = 99, who = "", whoAt: number[] = [], whoSz: number[] = [];
    for (let i = 0; i < GX; i++) for (let j = 0; j < GY; j++) {
      const nx = -1 + (2 * (i + 0.5)) / GX, ny = -1 + (2 * (j + 0.5)) / GY, d = new THREE.Vector3(nx, ny, 0.5).unproject(cam).sub(cam.position).normalize();
      rc.set(cam.position, d); rc.near = 0; rc.far = NEAR_M; const hs = rc.intersectObjects(cand, false);
      const ci = (i < 2 ? 0 : i >= GX - 2 ? 1 : -1), cj = (j < 3 ? 0 : j >= GY - 3 ? 1 : -1), cq = ci < 0 || cj < 0 ? -1 : ci + 2 * cj; if (cq >= 0) cornerN[cq]++;
      const h = hs[0]; if (!h) continue; if (okChain(h.object)) continue;
      const nrm = h.face ? h.face.normal.clone().transformDirection(h.object.matrixWorld) : null; if (nrm && nrm.y > 0.7 && (h.object as THREE.Mesh).geometry.type !== "SphereGeometry") continue;   // a floor / table top seen from above
      n++; if (cq >= 0) corner[cq]++; if (h.distance < dMin) { dMin = h.distance; { const wb = new THREE.Box3().setFromObject(h.object), wc = wb.getCenter(new THREE.Vector3()), ws = wb.getSize(new THREE.Vector3()); whoAt = [wc.x, wc.y, wc.z].map((v) => +v.toFixed(2)); whoSz = [ws.x, ws.y, ws.z].map((v) => +v.toFixed(2)); } who = (() => { const nm: string[] = []; for (let q: THREE.Object3D | null = h.object; q && nm.length < 5; q = q.parent) nm.push((q.name || (q as THREE.Mesh).geometry?.type || q.type) + (q.userData.extra ? "[extra]" : "")); return nm.join("<"); })(); } hit.set(who, (hit.get(who) ?? 0) + 1); }
    out.near = { share: +(n / (GX * GY)).toFixed(3), corner: +Math.max(...corner.map((c, k) => (cornerN[k] ? c / cornerN[k] : 0))).toFixed(2), dist: +dMin.toFixed(2), name: who, at: whoAt, sz: whoSz }; }      // (Dec 11: where the intruder stands + its size, so the cause of a near_intrusion can be read off the probe)
  { const pj = (globalThis as { __pixJ?: number }).__pixJ; if (pj !== undefined) out.pj = pj; }      // plan-pixel mode (scripts/planpix.mjs): the physical frame this probe belongs to
  console.log("AHPROBE " + JSON.stringify(out));
}
