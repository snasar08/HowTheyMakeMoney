// RENDER PROBE (Dec 4, shared by every style). The plan can say anything; this measures the REAL three.js scene + camera of the frame that is being drawn:
//   hero screen box (height %, inside the frame), occluders (a mesh in front of the hero covering > 8% of the frame), a sit pose with no seat under him,
//   limb motion over the last 0.6 s (idle detection: the act's tick() is a pure function of t, so the earlier pose is re-evaluated, then restored), text panels fully on screen.
// Ah.tsx calls probeFrame() at the end of every frame it draws when the props carry `probe` (stills.mjs always sets it; cloud renders set AH_PROBE=1) and logs one
// "AHPROBE {json}" line per frame; stills.mjs / frames.mjs collect them into <prefix>probe.json; pipeline/quality_gates.py reads that sidecar.
import * as THREE from "three";
import type { Char } from "./char";
import { idleMotion, IDLE_DT, IDLE_WINDOW, IDLE_MIN, type IdleSample, type P3 } from "./idle";

export type ProbeIn = {
  frame: number; shot: number; /** the shot's length in frames (idle_unjudged: a cut under 0.73 s cannot show his work) */ n?: number; scene: THREE.Scene; cam: THREE.PerspectiveCamera; hero: Char | undefined; heroPose: string | undefined;
  /** pose the shot (hero, act, props) at shot-time t; the probe calls it with earlier times and finally with `tl` again */ poseAt: (t: number) => void; tl: number;
  cards: THREE.Object3D[]; /** plan-time framing: the candidate this measurement belongs to (pipeline/world_plan.py) */ cand?: number; /** an explicit-camera cutaway on an object: no hero-size rules */ insert?: boolean;
  /** WORLD format (style 3): the on-screen label + every sign / badge of the world, so the probe can tell a label sitting on top of a sign */ world?: { /** the 2D caption overlay (worldcap.tsx): its rect in NDC + cap height / frame height */ cap?: { rect: number[]; capH: number }; signs: THREE.Object3D[]; line?: number; kind?: string; act?: string; yaw?: number; /** the objects that ARE the named thing */ payoff?: THREE.Object3D[]; /** round 6 scale_order: the object that IS the line's distance + the earlier quantity drawn beside it, and the real ratio between them */ q?: { obj: THREE.Object3D; ref?: THREE.Object3D; ratio?: number; /** round 7 reference_visible: the small text label standing next to the earlier quantity */ label?: THREE.Object3D }; /** round 10: the objects the hands work with (the held prop, the reel, the piece's named things) for presenting / hand contact */ tools?: THREE.Object3D[]; /** the pad's ground height (unsupported) */ ground?: number };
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
  const out: Record<string, unknown> = { f: p.frame, shot: p.shot, ...(p.n !== undefined ? { sn: p.n } : {}), ...(p.cand !== undefined ? { cand: p.cand } : {}), ...(p.insert ? { insert: true } : {}), ...(p.world ? { world: true, line: p.world.line } : {}) };
  // ---- WORLD (Dec 7): kind of shot, camera yaw round the pad, the 2D caption (overlay layer: nothing in 3D can cover it; every visible 3D mesh behind its rect is counted), the payoff box
  if (p.world) {
    out.kind = p.world.kind; out.act = p.world.act; out.yaw = +(p.world.yaw ?? 0).toFixed(3); out.pose = p.heroPose;
    const cp = p.world.cap;
    if (cp) {
      const r = cp.rect, behind: string[] = [], hits: string[] = [];
      scene.traverse((o) => { const m = o as THREE.Mesh; if (!m.isMesh || !visibleChain(o) || m.userData.noOcc) return; const bb = new THREE.Box3().setFromObject(m); if (bb.isEmpty()) return; const nb = ndcBox(bb, cam); if (!nb.front) return;
        if (Math.min(nb.x1, r[2]) - Math.max(nb.x0, r[0]) > 0 && Math.min(nb.y1, r[3]) - Math.max(nb.y0, r[1]) > 0) behind.push((m.name || m.geometry?.type || "mesh").toString().slice(0, 16)); });
      for (const s2 of p.world.signs) { if (!visibleChain(s2)) continue; const sb = ndcBox(new THREE.Box3().setFromObject(s2), cam); if (!sb.front) continue; const ox = Math.min(r[2], sb.x1, 1) - Math.max(r[0], sb.x0, -1), oy = Math.min(r[3], sb.y1, 1) - Math.max(r[1], sb.y0, -1); if (ox > 0.02 && oy > 0.02) hits.push(((s2 as THREE.Mesh).name || "sign") + ":" + (ox * oy / 4).toFixed(3)); }
      out.label = { rect: r.map((v) => +v.toFixed(3)), capH: +(cp.capH * 100).toFixed(2), layer: "overlay", over: hits.slice(0, 4), behind: behind.length };
    }
    // round 10 label_overlap / label_cropped: every in-world size label ("reflabel" boards) that is drawn: its NDC rect and whether it lies fully inside the frame
    { const rl: { r: number[]; ins: boolean }[] = []; scene.traverse((o) => { if (o.name !== "reflabel" || !visibleChain(o)) return; const nb = ndcBox(new THREE.Box3().setFromObject(o), cam); if (!nb.front) return; if (nb.x1 < -1 || nb.x0 > 1 || nb.y1 < -1 || nb.y0 > 1) return;
        rl.push({ r: [nb.x0, nb.y0, nb.x1, nb.y1].map((v) => +v.toFixed(3)), ins: nb.x0 >= -1 && nb.x1 <= 1 && nb.y0 >= -1 && nb.y1 <= 1 }); }); if (rl.length) out.rl = rl; }
    const po = p.world.payoff ?? [];
    if (po.length) { let x0 = 9, x1 = -9, y0 = 9, y1 = -9, any = false; for (const g of po) g.traverse((o) => { const m = o as THREE.Mesh; if (!m.isMesh || !visibleChain(o)) return; const bb = new THREE.Box3().setFromObject(m); if (bb.isEmpty()) return; const nb = ndcBox(bb, cam); if (!nb.front) return; any = true; x0 = Math.min(x0, nb.x0); x1 = Math.max(x1, nb.x1); y0 = Math.min(y0, nb.y0); y1 = Math.max(y1, nb.y1); });
      if (any) out.payoff = [x0, y0, x1, y1].map((v) => +v.toFixed(3)); }
  }
  // ---- WORLD insert / detail shot (round 5, detail_occluded): of the area the NAMED object (the payoff objects) would cover in the frame unoccluded, how much is really visible (first ray hit is the object, not the hero / a prop / an arm)
  if (p.world && p.insert) {
    const mainSet = new Set<THREE.Object3D>(); (p.world.payoff ?? []).forEach((g) => g.traverse((o) => mainSet.add(o)));
    const all: THREE.Mesh[] = [], own: THREE.Mesh[] = [];
    scene.traverse((o) => { const m = o as THREE.Mesh; if (!m.isMesh || !visibleChain(o) || m.userData.label) return; const mt = m.material as THREE.MeshBasicMaterial | undefined; if (mt && mt.transparent && mt.opacity < 0.5) return; all.push(m); if (mainSet.has(o)) own.push(m); });
    const rc = new THREE.Raycaster(), NX = 14, NY = 24; let free = 0, seen = 0; const blockers: Record<string, number> = {};
    for (let ix = 0; ix < NX; ix++) for (let iy = 0; iy < NY; iy++) {
      rc.setFromCamera(new THREE.Vector2(-0.96 + 1.92 * (ix + 0.5) / NX, -0.96 + 1.92 * (iy + 0.5) / NY), cam);
      if (!rc.intersectObjects(own, false).length) continue;
      free++; const b = rc.intersectObjects(all, false)[0]; if (b && mainSet.has(b.object)) seen++; else if (b) { const nm = (b.object.name || b.object.parent?.name || (b.object as THREE.Mesh).geometry?.type || "mesh").toString().slice(0, 20); blockers[nm] = (blockers[nm] ?? 0) + 1; }
    }
    out.det = { free, seen, vis: free ? +(seen / free).toFixed(3) : 0, total: NX * NY, blockers };
  }
  // ---- round 6 scale_order: the on-screen height (NDC, NOT clipped: a tower running off the top counts in full) of the line's distance object and of the earlier quantity beside it
  if (p.world && p.world.q) {
    const hgt = (g: THREE.Object3D) => { let y0 = 9, y1 = -9, x0 = 9, x1 = -9, any = false; g.traverse((o) => { const m = o as THREE.Mesh; if (!m.isMesh || !visibleChain(o)) return; const bb = new THREE.Box3().setFromObject(m); if (bb.isEmpty()) return; const nb = ndcBox(bb, cam); if (!nb.front) return; any = true; y0 = Math.min(y0, nb.y0); y1 = Math.max(y1, nb.y1); x0 = Math.min(x0, nb.x0); x1 = Math.max(x1, nb.x1); }); return any ? { h: Math.max(y1 - y0, (x1 - x0) * cam.aspect) /* the LENGTH on screen: a line reaching out sideways (orbit view) counts along its length */, inF: x1 > -1 && x0 < 1 && y1 > -1 && y0 < 1 } : null; };
    const m = hgt(p.world.q.obj), r = p.world.q.ref ? hgt(p.world.q.ref) : null;
    // round 7 reference_visible: the label of the earlier quantity counts only when it is drawn and lies completely inside the frame
    let rlab = false; const lb = p.world.q.label; if (lb && visibleChain(lb)) { const bb = new THREE.Box3().setFromObject(lb); if (!bb.isEmpty()) { const nb = ndcBox(bb, cam); rlab = nb.front && nb.x0 >= -1 && nb.x1 <= 1 && nb.y0 >= -1 && nb.y1 <= 1; } }
    out.q = { m: m ? +(m.h / 2).toFixed(4) : null, r: r ? +(r.h / 2).toFixed(4) : null, rin: r ? r.inF : false, ratio: p.world.q.ratio ?? null, rlab };
  }
  // ---- round 6 forearm_short (BUILD insertrig.ts): every visible forearm of an insert is >= 20% of the frame height long inside the frame and reaches the bottom edge
  if (p.world && p.insert) {
    const fa: { len: number; touch: boolean }[] = [];
    scene.traverse((o) => { if (o.name !== "forearm_sleeve" || !visibleChain(o)) return; o.updateWorldMatrix(true, false);
      const a0 = new THREE.Vector3(0, -0.5, 0).applyMatrix4(o.matrixWorld), b0 = new THREE.Vector3(0, 0.5, 0).applyMatrix4(o.matrixWorld);
      let len = 0, touch = false, pv: THREE.Vector3 | null = null;
      for (let j = 0; j <= 80; j++) { const q = a0.clone().lerp(b0, j / 80).project(cam), inF = q.z < 1 && Math.abs(q.x) <= 1 && Math.abs(q.y) <= 1; if (inF && q.y <= -0.97) touch = true; if (pv && inF) len += Math.hypot((q.x - pv.x) * cam.aspect, q.y - pv.y) / 2; pv = inF ? q : null; }
      fa.push({ len: +len.toFixed(3), touch }); });
    out.fa = fa;
    // round 7 hands_empty: the gap between each hand (the rig's sphere surface) and the bounding box of the held object (the insert's payoff meshes), in rig units (the rig's frame height is 2)
    const hb = new THREE.Box3(), pm: THREE.Mesh[] = []; (p.world.payoff ?? []).forEach((g) => g.traverse((o) => { const m = o as THREE.Mesh; if (m.isMesh && visibleChain(o)) pm.push(m); }));
    for (const m of pm) hb.expandByObject(m);
    const ha: { gap: number | null }[] = [];
    scene.traverse((o) => { if (o.name !== "forearm_hand" || !visibleChain(o)) return; o.updateWorldMatrix(true, false); const c = new THREE.Vector3().setFromMatrixPosition(o.matrixWorld), sc = o.matrixWorld.getMaxScaleOnAxis();
      ha.push({ gap: hb.isEmpty() ? null : +(Math.max(0, hb.distanceToPoint(c) - 0.085 * sc) / sc).toFixed(4) }); });
    out.ha = ha;
    // Dec 11 insert_arms (mms conveyor insert: the hands hung 0.3 frame heights BELOW the item they should hold, the sleeve was the pad's colour): where each hand is on screen next to the SCREEN box of the held item's own meshes, and how the sleeve end compares with the pad behind it
    { const ndc = (v: THREE.Vector3) => v.clone().project(cam); const hbx = { x0: 9, y0: 9, x1: -9, y1: -9, n: pm.length };
      for (const m of pm) { const ps = m.geometry.attributes.position; if (!ps) continue; m.updateWorldMatrix(true, false); const v = new THREE.Vector3(); for (let k = 0; k < ps.count; k++) { const q = ndc(v.fromBufferAttribute(ps, k).applyMatrix4(m.matrixWorld)); hbx.x0 = Math.min(hbx.x0, q.x); hbx.x1 = Math.max(hbx.x1, q.x); hbx.y0 = Math.min(hbx.y0, q.y); hbx.y1 = Math.max(hbx.y1, q.y); } }      // the exact screen box of the drawn vertices (an axis-aligned world box of a turned ball is ~1.4x too big)
      const hp: number[][] = []; scene.traverse((o) => { if (o.name !== "forearm_hand" || !visibleChain(o)) return; o.updateWorldMatrix(true, false); const q = ndc(new THREE.Vector3().setFromMatrixPosition(o.matrixWorld)); hp.push([+q.x.toFixed(3), +q.y.toFixed(3)]); });
      out.hb = hbx.x0 > hbx.x1 ? null : { box: [hbx.x0, hbx.y0, hbx.x1, hbx.y1].map((v) => +v.toFixed(3)), n: hbx.n }; out.hp = hp; }
  }
  if (!hero || p.insert) { console.log("AHPROBE " + JSON.stringify({ ...out, hero: null })); return; }
  // his box: VISIBLE meshes only (hidden helpers / shadow blobs / far-off sprites must not stretch it)
  const heroBox = new THREE.Box3(), mb = new THREE.Box3(); let low = ""; let lowY = 9;
  hero.root.updateMatrixWorld(true);
  hero.root.traverse((o) => { const m = o as THREE.Mesh; if (!m.isMesh || !visibleChain(o)) return; mb.setFromObject(m); if (mb.isEmpty()) return; heroBox.union(mb); if (mb.min.y < lowY) { lowY = mb.min.y; low = (m.name || m.parent?.name || m.geometry.type) + ""; } });
  const hb = ndcBox(heroBox, cam), heroH = Math.max(0, Math.min(1, hb.y1) - Math.max(-1, hb.y0)) / 2;
  // inside the frame = head + torso on screen: top edge inside, centre inside, and >= 55% of his box visible (a medium shot may crop the legs)
  const bw = Math.max(1e-6, hb.x1 - hb.x0), bh = Math.max(1e-6, hb.y1 - hb.y0), vis = (Math.max(0, Math.min(1, hb.x1) - Math.max(-1, hb.x0)) * Math.max(0, Math.min(1, hb.y1) - Math.max(-1, hb.y0))) / (bw * bh);
  const inFrame = hb.front && hb.y1 < 1.0 && Math.abs((hb.x0 + hb.x1) / 2) < 0.9 && vis >= 0.55;
  out.hero = { hPct: +(heroH * 100).toFixed(1), fullH: +(((hb.y1 - hb.y0) / 2) * 100).toFixed(1), inFrame, box: [hb.x0, hb.y0, hb.x1, hb.y1].map((v) => +v.toFixed(3)) };
  // ---- face region (round 3): the head's screen circle (centre = mouth, radius from a 0.3 m offset), so quality_gates.py can sample the still's brightness there
  // ---- facing (round 5, back_only): dot of his forward direction (+z of the root) with the direction to the camera: 1 = full face, 0 = profile, -1 = back to the camera
  { const fw = new THREE.Vector3(0, 0, 1).transformDirection(hero.root.matrixWorld); fw.y = 0; fw.normalize(); const tc = cam.position.clone().sub(hero.root.getWorldPosition(new THREE.Vector3())); tc.y = 0; tc.normalize(); out.facing = +fw.dot(tc).toFixed(3); }
  { const mo = hero.mouth().clone(), up = mo.clone(); up.y += 0.3 * Math.max(0.6, hero.root.scale.y); mo.project(cam); up.project(cam); out.face = [+mo.x.toFixed(3), +(mo.y + (up.y - mo.y) * 0.9).toFixed(3), +Math.abs(up.y - mo.y).toFixed(3), mo.z < 1 ? 1 : 0]; }
  // ---- Dec 11 back_view (Sam: nobody shown from behind / head down): the HEAD's own frame (char.headFrame: it follows bends, leans and turns) against the lens. ang = horizontal angle between where his face points and the direction to the camera
  //      (0 = full face, 90 = profile, 180 = back of the head); a3 = the same in 3D (a bowed head that shows its top counts); el = degrees the lens is above his head; top = degrees between the top of his head and the lens (< 30 = we look down on his crown)
  { const hf = hero.headFrame(), tc = cam.position.clone().sub(hf.c), el = Math.atan2(tc.y, Math.hypot(tc.x, tc.z)) * 180 / Math.PI; tc.normalize();
    const fh = new THREE.Vector3(hf.fwd.x, 0, hf.fwd.z), ch = new THREE.Vector3(tc.x, 0, tc.z); fh.normalize(); ch.normalize();
    const deg = (v: number) => Math.acos(Math.max(-1, Math.min(1, v))) * 180 / Math.PI;
    out.fdir = { ang: +deg(fh.dot(ch)).toFixed(0), a3: +deg(hf.fwd.dot(tc)).toFixed(0), el: +el.toFixed(0), top: +deg(hf.up.dot(tc)).toFixed(0), pitch: +(Math.asin(Math.max(-1, Math.min(1, hf.fwd.y))) * 180 / Math.PI).toFixed(0) }; }
  // ---- torso sample points from the SHOULDER JOINTS (the real skeleton): just inside each shoulder, a little below it: above the chest number, inside the arm meshes
  { const sl = new THREE.Vector3(), sr = new THREE.Vector3(); hero.hand("l").parent!.parent!.getWorldPosition(sl); hero.hand("r").parent!.parent!.getWorldPosition(sr);
    const pts = [sl.clone().lerp(sr, 0.12), sr.clone().lerp(sl, 0.12)].map((v) => { v.y -= 0.14 * Math.max(0.6, hero.root.scale.y); v.project(cam); return [+v.x.toFixed(3), +v.y.toFixed(3), v.z < 1 ? 1 : 0]; });
    out.torso = pts; }
  // ---- round 10 face_covered (BUILD's rays, ported): 5 rays from the camera to points just under the front of his head; a visible mesh (not him, not a glow / sky) hit first covers his face
  { const hs0 = new Set<THREE.Object3D>(); hero.root.traverse((o) => hs0.add(o));
    const hc = hero.headFrame().c, rs = hero.root.getWorldScale(new THREE.Vector3()).y, cand: THREE.Object3D[] = [];      // Dec 11: the REAL head centre (a bowed / leaning head moved off the rest-pose point the rays used to aim at)
    scene.traverse((o) => { const m = o as THREE.Mesh; if (!m.isMesh || hs0.has(o) || !visibleChain(o) || m.userData.label || m.userData.bill) return; const mt = m.material as THREE.MeshBasicMaterial | undefined; if (mt && (mt.side === THREE.BackSide || mt.blending === THREE.AdditiveBlending || (mt.transparent && mt.opacity < 0.5))) return; cand.push(o); });
    // Dec 11 (mms: a candy he holds hid his face, face_covered stayed 0: everything under his hands counted as "him"): a HELD item (a mesh below a hand that is not the hand, its outline or a thumb) is a candidate too
    for (const hn of ["l", "r"] as const) hero.hand(hn).traverse((o) => { const m = o as THREE.Mesh; if (!m.isMesh || o === hero.hand(hn) || !visibleChain(o)) return; const mt = m.material as THREE.MeshBasicMaterial | undefined; if (mt && (mt.side === THREE.BackSide || mt.blending === THREE.AdditiveBlending || (mt.transparent && mt.opacity < 0.5))) return;
      const g = m.geometry as THREE.SphereGeometry; if (g && g.type === "SphereGeometry" && (g.parameters?.radius ?? 1) <= 0.065) return; if (m.userData.label || m.userData.bill) return; cand.push(o); });
    const toC = cam.position.clone().sub(hc).normalize(), R = 0.42 * rs, rt = new THREE.Vector3().setFromMatrixColumn(cam.matrixWorld, 0), upv = new THREE.Vector3().setFromMatrixColumn(cam.matrixWorld, 1), rc = new THREE.Raycaster(); let blocked = 0; const by2: Record<string, number> = {};
    for (const [ax, ay] of [[0, 0], [0.5, 0], [-0.5, 0], [0, 0.5], [0, -0.5]]) { const pt = hc.clone().addScaledVector(toC, R * 0.8).addScaledVector(rt, ax * R * 0.6).addScaledVector(upv, ay * R * 0.6), d = pt.clone().sub(cam.position), L = d.length();
      rc.set(cam.position, d.normalize()); rc.near = 0; rc.far = L - 0.03; const hit = rc.intersectObjects(cand, false)[0];
      if (hit) { blocked++; const nm = (hit.object.name || hit.object.parent?.name || (hit.object as THREE.Mesh).geometry?.type || "mesh") + ""; by2[nm] = (by2[nm] ?? 0) + 1; } }
    out.headHidden = +(blocked / 5).toFixed(2); if (blocked) out.headBy = Object.entries(by2).sort((a, b) => b[1] - a[1])[0][0];
    // ---- round 11 head_edge: the WHOLE head circle (centre hc, radius R in world units, projected along the camera's right / up axes) in NDC: [cx, cy, rx, ry, inFront]; the gate keeps it >= 5% of the frame away from every edge
    { const hm = hero.mouth().clone(); hm.y += 0.13 * rs; /* the REAL head (his mouth is on the skeleton: a bent / leaning pose moves it; headY is the rest pose) */ const c0 = hm.clone().project(cam), px = hm.clone().addScaledVector(rt, R).project(cam), py = hm.clone().addScaledVector(upv, R).project(cam); out.head = [+c0.x.toFixed(3), +c0.y.toFixed(3), +Math.abs(px.x - c0.x).toFixed(3), +Math.abs(py.y - c0.y).toFixed(3), c0.z < 1 ? 1 : 0]; }
    // ---- round 11 body_covered: rays from the camera to 18 points of his body (5 heights x 3 widths of his box + head + hands); any scenery mesh hit first (a mountain face, a tall bar, a giant brick: not him, not something small he holds / touches) covers that part of him
    { const hh = heroBox.max.y - heroBox.min.y, rp0 = hero.root.getWorldPosition(new THREE.Vector3()), near = heroBox.clone().expandByScalar(0.3 * rs), body: THREE.Object3D[] = [];
      for (const o of cand) { const bb = new THREE.Box3().setFromObject(o); if (bb.isEmpty()) continue; const sz = bb.getSize(new THREE.Vector3()); if (bb.intersectsBox(near) && Math.max(sz.x, sz.y, sz.z) < 1.2 * hh) continue; body.push(o); }      // a brick in his arms / a tool in his hand is not scenery
      const pts: THREE.Vector3[] = [hero.mouth().clone()]; for (const hn of ["l", "r"] as const) { const v = new THREE.Vector3(); hero.hand(hn).getWorldPosition(v); pts.push(v); }
      for (const fy of [0.12, 0.3, 0.5, 0.7, 0.88]) for (const fx of [-0.5, 0, 0.5]) pts.push(new THREE.Vector3(rp0.x, heroBox.min.y + fy * hh, rp0.z).addScaledVector(rt, fx * 0.3 * rs));
      let bl = 0; const by3: Record<string, number> = {};
      for (const pt of pts) { const d = pt.clone().sub(cam.position), L = d.length(); rc.set(cam.position, d.normalize()); rc.near = 0; rc.far = L - 0.03; const hit = rc.intersectObjects(body, false)[0];
        if (hit) { bl++; const nm = (hit.object.name || hit.object.parent?.name || (hit.object as THREE.Mesh).geometry?.type || "mesh") + ""; by3[nm] = (by3[nm] ?? 0) + 1; } }
      out.bodyHidden = +(bl / pts.length).toFixed(2); if (bl) out.bodyBy = Object.entries(by3).sort((a, b) => b[1] - a[1])[0][0];
      if (bl) { const hit = (() => { for (const pt of pts) { const d = pt.clone().sub(cam.position), L = d.length(); rc.set(cam.position, d.normalize()); rc.near = 0; rc.far = L - 0.03; const h = rc.intersectObjects(body, false)[0]; if (h) return h.object; } return null; })(); if (hit) { const bb = new THREE.Box3().setFromObject(hit), r2 = (v: number) => +v.toFixed(1); let top: THREE.Object3D = hit; while (top.parent && top.parent.type !== "Scene" && top.parent.parent) top = top.parent; out.bodyBox = [r2(bb.min.x), r2(bb.min.y), r2(bb.min.z), r2(bb.max.x), r2(bb.max.y), r2(bb.max.z)]; out.bodyTop = top.name || top.type; } } } }      // Dec 10: which scenery covers him (its box + its top group), so a covered frame can be read from the probe
  // ---- round 10 unsupported (SP/s4 HANDS-ON's check, WORLD flavour): the hero stands on the pad (root at the ground, no jump) and every rope / tape (userData.rope) ends on the ground or in a hand
  if (p.world) {
    const uns: string[] = [], gy = p.world.ground ?? 0, rp = hero.root.getWorldPosition(new THREE.Vector3());
    if (rp.y - gy > 0.35 && p.heroPose !== "jump") uns.push(`hero ${(rp.y - gy).toFixed(2)} above the ground`);
    const hands: THREE.Vector3[] = (["l", "r"] as const).map((hn) => { const v = new THREE.Vector3(); hero.hand(hn).getWorldPosition(v); return v; }), sc0 = Math.max(0.5, hero.root.scale.y);
    scene.traverse((o) => { if (!o.userData.rope || !visibleChain(o)) return; o.updateWorldMatrix(true, false); if (new THREE.Vector3().setFromMatrixPosition(o.matrixWorld).setY(rp.y).distanceTo(rp) > 40) return;      // another pad's rope
      const ends = [new THREE.Vector3(0, -0.5, 0).applyMatrix4(o.matrixWorld), new THREE.Vector3(0, 0.5, 0).applyMatrix4(o.matrixWorld)];
      ends.forEach((e, k) => { const onG = e.y - gy < 0.6, inHand = hands.some((h) => h.distanceTo(e) < 0.35 * sc0); if (!onG && !inHand) uns.push(`${o.name || "rope"} end ${k} hangs ${(e.y - gy).toFixed(1)} above the ground, in no hand`); }); });
    if (uns.length) out.unsup = uns.slice(0, 4);
  }
  // ---- occluders: any visible mesh nearer than the hero whose screen box covers > 8% of the frame and overlaps the hero box
  const heroSet = new Set<THREE.Object3D>(); hero.root.traverse((o) => heroSet.add(o));
  const heroDist = cam.position.distanceTo(heroBox.getCenter(new THREE.Vector3())), occ: { name: string; area: number; dist: number }[] = [];
  const cardSet = new Set<THREE.Object3D>(p.cards);
  scene.traverse((o) => {
    const m = o as THREE.Mesh; if (!m.isMesh || heroSet.has(o) || !visibleChain(o) || cardSet.has(o)) return;
    const mat = m.material as THREE.MeshBasicMaterial | undefined; if (mat && mat.transparent && mat.opacity < 0.5) return;
    if (m.userData.noOcc || m.userData.label || (m as unknown as { isInstancedMesh?: boolean }).isInstancedMesh) return;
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
  // Dec 11 (WORLD w22, redbull w21 shot 15: he stands smiling in a face picture at the end of the reel while the probe credited 3.5 m of travel and 0.9 hero units of hand work that nobody can see; ported from LIVE L18 / BUILD B8, TIGHTEN ONLY):
  //  (1) a hand counts as limb / hand motion only while it is SEEN (inside the picture, not behind his own torso, not over his own head; a hand at a tool / the named thing, or a cutaway insert, always counts)
  //  (2) in a TRACKED picture (he fills >= 40% of the frame height: the lens follows him) a standing / working rig's body travel and mouth path are not seen as movement: they count only for a walking / carrying / running / jumping pose
  //  (3) the window that ENDS the cut is judged too (min of both windows): a cut that works early and stands for its last second is idle
  const rcH = new THREE.Raycaster(), tl0 = p.world?.tools ?? [], headE = out.head as number[] | undefined, allSeen = !p.world || p.world.kind === "insert" || p.insert;
  const toolBoxes = () => tl0.filter((o) => visibleChain(o)).map((o) => new THREE.Box3().setFromObject(o)).filter((bb) => !bb.isEmpty());
  const seenHand = (v: THREE.Vector3, tb: THREE.Box3[]) => {
    if (allSeen) return true;
    const q = v.clone().project(cam); if (!(q.z < 1 && Math.abs(q.x) <= 1 && Math.abs(q.y) <= 1)) return false;
    const ks = Math.max(0.5, hero.root.scale.y); if (tb.some((bb) => bb.distanceToPoint(v) / ks <= 0.25)) return true;      // a hand in the picture at a tool / the named thing is working (the prop hides it from the ray)
    const dir = v.clone().sub(cam.position), dd = dir.length(); dir.normalize(); rcH.set(cam.position, dir); rcH.far = dd;
    if (rcH.intersectObject(hero.root, true).some((h) => h.distance < dd - 0.14 && (h.object as THREE.Mesh).isMesh && h.object.visible)) return false;
    if (headE && headE[4] && headE[2] > 0 && headE[3] > 0 && ((q.x - headE[0]) / headE[2]) ** 2 + ((q.y - headE[1]) / headE[3]) ** 2 < 1) return false;
    return true;
  };
  const LOCO = ["walk", "run", "carry", "jump", "dribble", "dunk"], trackedPic = !allSeen && heroH >= 0.4 && !LOCO.includes(String(p.heroPose));
  type Smp = { l: THREE.Vector3; r: THREE.Vector3; m: THREE.Vector3; root: THREE.Vector3; lv: boolean; rv: boolean };
  const grab = (tb: THREE.Box3[]): Smp => { hero.root.updateMatrixWorld(true); const l = new THREE.Vector3(), r = new THREE.Vector3(), m = hero.mouth().clone(); hero.hand("l").getWorldPosition(l); hero.hand("r").getWorldPosition(r); return { l, r, m, root: hero.root.position.clone(), lv: seenHand(l, tb), rv: seenHand(r, tb) }; };
  // one 0.6 s window ending at shot time `te`: { motion (max path of a seen hand / mouth / root), limb (seen hands relative to the root), idle (the shared 10 Hz measure), armHeld }
  const windowAt = (te: number) => {
    const tb = toolBoxes(), times = [0.6, 0.45, 0.3, 0.15, 0], pts: Smp[] = [];
    for (const dt of times) { p.poseAt(te - dt); pts.push(grab(tb)); }
    let motion = 0; const sc = Math.max(0.5, hero.root.scale.y); let limb = 0;
    for (const j of ["l", "r", "m", "root"] as const) { let path = 0; for (let i = 1; i < times.length; i++) { if ((j === "l" && !(pts[i].lv && pts[i - 1].lv)) || (j === "r" && !(pts[i].rv && pts[i - 1].rv))) continue; if ((j === "m" || j === "root") && trackedPic) continue; path += pts[i][j].distanceTo(pts[i - 1][j]); } motion = Math.max(motion, path); }
    for (const j of ["l", "r"] as const) { const vk = j === "l" ? "lv" : "rv"; let path = 0; for (let i = 1; i < times.length; i++) { if (!(pts[i][vk] && pts[i - 1][vk])) continue; path += pts[i][j].clone().sub(pts[i].root).distanceTo(pts[i - 1][j].clone().sub(pts[i - 1].root)) / sc; } limb = Math.max(limb, path); }
    const smp: IdleSample[] = [], lat: boolean[] = [];
    const trk = () => { const g = grab(tb), l2 = hero.root.worldToLocal(g.l.clone()), r2 = hero.root.worldToLocal(g.r.clone()); lat.push(Math.max(Math.abs(l2.x), Math.abs(r2.x)) > 0.5);
      return { l: [g.l.x, g.l.y, g.l.z] as P3, r: [g.r.x, g.r.y, g.r.z] as P3, m: [g.m.x, g.m.y, g.m.z] as P3, root: [g.root.x, g.root.y, g.root.z] as P3, lv: g.lv, rv: g.rv }; };
    for (let dt = IDLE_WINDOW; dt > 1e-6; dt -= IDLE_DT) { p.poseAt(te - dt); smp.push(trk()); }
    p.poseAt(te); smp.push(trk());
    return { motion, limb, idleM: idleMotion(smp, trackedPic), armHeld: lat.every((v) => v) };
  };
  let motion = 9, limb = 9, idleM = 9, armHeld = false;
  if (p.tl > 0.65) {
    const w = windowAt(p.tl); motion = w.motion; limb = w.limb; idleM = w.idleM; armHeld = w.armHeld;
    const tEnd = p.n !== undefined ? (p.n - 1) / 30 : undefined;
    if (tEnd !== undefined && tEnd - p.tl > 0.25) { const we = windowAt(tEnd); out.idleEnd = +we.idleM.toFixed(3); motion = Math.min(motion, we.motion); limb = Math.min(limb, we.limb); idleM = Math.min(idleM, we.idleM); }
    p.poseAt(p.tl); out.tracked = trackedPic;
  }                                   // the first 0.65 s of a shot are not judged (motion 9)
  out.motion = +motion.toFixed(3); out.limb = +limb.toFixed(3);
  { const hp = hero.root.getWorldPosition(new THREE.Vector3()); out.camP = [+cam.position.x.toFixed(2), +cam.position.y.toFixed(2), +cam.position.z.toFixed(2)]; out.heroP = [+hp.x.toFixed(2), +hp.y.toFixed(2), +hp.z.toFixed(2)]; }      // Dec 10: where the lens and the hero stand (world), so a covered frame can be read from the probe
  { const l = new THREE.Vector3(), r = new THREE.Vector3(); hero.root.updateMatrixWorld(true); hero.hand("l").getWorldPosition(l); hero.hand("r").getWorldPosition(r); hero.root.worldToLocal(l); hero.root.worldToLocal(r); out.armsOut = Math.abs(l.x) > 0.5 && Math.abs(r.x) > 0.5; }
  // ---- round 10 presenting: 8 samples over the last 1.4 s; a sample is PRESENTING when he faces the lens (> 0.6) and neither hand is within 0.25 hero units of a tool / the named thing (a talking gesture is not an act)
  if (p.world && p.tl > 0.65) {
    const tools = p.world.tools ?? [], N = 8, win = Math.min(1.4, p.tl - 0.05); let pres = 0, onObj = 0;
    for (let i = 0; i < N; i++) {
      p.poseAt(p.tl - win * (1 - i / (N - 1))); hero.root.updateMatrixWorld(true); scene.updateMatrixWorld(true);
      const fw = new THREE.Vector3(0, 0, 1).transformDirection(hero.root.matrixWorld); fw.y = 0; fw.normalize(); const tc = cam.position.clone().sub(hero.root.getWorldPosition(new THREE.Vector3())); tc.y = 0; tc.normalize();
      const sc1 = Math.max(0.5, hero.root.scale.y), hs: THREE.Vector3[] = (["l", "r"] as const).map((hn) => { const v = new THREE.Vector3(); hero.hand(hn).getWorldPosition(v); return v; }); let gap = 9;
      for (const o of tools) { if (!visibleChain(o)) continue; const bb = new THREE.Box3().setFromObject(o); if (bb.isEmpty()) continue; for (const h of hs) gap = Math.min(gap, bb.distanceToPoint(h) / sc1); }
      const on = gap <= 0.25; if (on) onObj++; if (fw.dot(tc) > 0.6 && !on) pres++;
    }
    p.poseAt(p.tl); out.pres = +(pres / N).toFixed(2); out.onObj = +(onObj / N).toFixed(2);
  }
  // ---- Dec 11 w18 presenting at the START of a shot (switch w17 shot 12, tl 0.33: the 1.4 s window above needs tl > 0.65, so a hero standing beside his reel with hands hanging was never judged): the hands-to-tool gap (hero units) at THIS instant
  if (p.world && p.tl <= 0.65) {
    const tools = p.world.tools ?? [], sc1 = Math.max(0.5, hero.root.scale.y); let gap = 9;
    hero.root.updateMatrixWorld(true); scene.updateMatrixWorld(true);
    for (const hn of ["l", "r"] as const) { const hv2 = new THREE.Vector3(); hero.hand(hn).getWorldPosition(hv2); for (const o of tools) { if (!visibleChain(o)) continue; const bb = new THREE.Box3().setFromObject(o); if (bb.isEmpty()) continue; gap = Math.min(gap, bb.distanceToPoint(hv2) / sc1); } }
    out.gapNow = +gap.toFixed(2);
  }
  // ---- Dec 12 w43 hang (WORLD w42 oreo shot 6 / hotwheels shot 4 / krispykreme shot 2: he stands upright with both arms hanging beside the row, the gate passed it: root TRAVEL (a walk to the crate) and a hand within 0.25 of a tool lying at his feet both count as work):
  //  the fraction of 5 samples over the last 0.6 s (the frame's own instant when the shot is younger) in which BOTH arms hang straight down (shoulder -> hand within HANG_ANG of vertical, arm fully extended) with the hands at hip height or higher (>= 0.3 of the mouth's height above the floor: bent over a low crate they are at the floor):
  //  a standing / walking-with-dead-arms pose. A carry (arms forward, bent), a place / pickup (bent over, or arms reaching) and a swing past 30 deg are not "hanging", so work never reads as hang
  if (p.world && !p.insert && p.world.kind !== "insert") {
    const HANG_ANG = 30, HAND_MIN = 0.3, N = 5, win = Math.min(0.6, Math.max(0, p.tl)); let dn = 0, tsum = 0;
    for (let i = 0; i < N; i++) {
      p.poseAt(Math.max(0, p.tl - win * (1 - i / (N - 1)))); hero.root.updateMatrixWorld(true);
      const mo = hero.mouth().clone(), rp = hero.root.getWorldPosition(new THREE.Vector3()); let ok = true, hs = 9;      // standing arms-down hands hang at hip height (~0.45 of the mouth's height); bent over a low crate / tower they are at the floor
      for (const hn of ["l", "r"] as const) {
        const h = hero.hand(hn), el = h.parent!, sh = el.parent!, hv = new THREE.Vector3(), ev = new THREE.Vector3(), sv = new THREE.Vector3(); h.getWorldPosition(hv); el.getWorldPosition(ev); sh.getWorldPosition(sv);
        const d = hv.clone().sub(sv), len = d.length(), arm = sv.distanceTo(ev) + ev.distanceTo(hv), ang = Math.acos(Math.max(-1, Math.min(1, -d.y / Math.max(1e-6, len)))) * 180 / Math.PI;
        hs = Math.min(hs, (hv.y - rp.y) / Math.max(0.1, mo.y - rp.y)); if (ang > HANG_ANG || len < 0.8 * arm) ok = false;
      }
      if (hs < HAND_MIN) ok = false; tsum += hs; if (ok) dn++;
    }
    p.poseAt(p.tl); out.hang = +(dn / N).toFixed(2); out.hangH = +(tsum / N).toFixed(2);
  }
  out.idleM = +idleM.toFixed(3); out.armHeld = armHeld; out.tl = +p.tl.toFixed(2);
  out.idle = idleM < IDLE_MIN;
  // ---- text panels fully on screen
  let off = 0, n = 0;
  for (const m of p.cards) { if (!visibleChain(m)) continue; n++; const nb = ndcBox(new THREE.Box3().setFromObject(m), cam); if (!nb.front || nb.x0 < -1 || nb.x1 > 1 || nb.y0 < -1 || nb.y1 > 1) off++; }
  scene.traverse((o) => { if (!o.userData.popup || !(o as THREE.Mesh).isMesh || !visibleChain(o)) return; n++; const nb = ndcBox(new THREE.Box3().setFromObject(o), cam); if (!nb.front || nb.x0 < -1 || nb.x1 > 1 || nb.y0 < -1 || nb.y1 > 1) off++; });
  out.text = { n, off };
  // ---- WORLD: a sign / badge drawn only partly inside the frame is a clipped word (COC, OCA-COLA): Ah.tsx hides those at draw time; any still visible is reported
  if (p.world) { const cl: string[] = []; for (const s of p.world.signs) { if (!visibleChain(s)) continue; const sb = ndcBox(new THREE.Box3().setFromObject(s), cam); if (!sb.front) continue; const ins = sb.x0 >= -1 && sb.x1 <= 1 && sb.y0 >= -1 && sb.y1 <= 1, hit = sb.x1 > -1 && sb.x0 < 1 && sb.y1 > -1 && sb.y0 < 1; if (hit && !ins) cl.push(((s as THREE.Mesh).name || "sign")); } if (cl.length) out.clipped = cl.slice(0, 4);
    const sg: number[][] = []; for (const s of p.world.signs) { if (!visibleChain(s)) continue; const sb = ndcBox(new THREE.Box3().setFromObject(s), cam); if (!sb.front || sb.x0 < -1 || sb.x1 > 1 || sb.y0 < -1 || sb.y1 > 1) continue; sg.push([sb.x0, sb.y0, sb.x1, sb.y1].map((v) => +v.toFixed(3))); } if (sg.length) out.sg = sg.slice(0, 8); }
  console.log("AHPROBE " + JSON.stringify(out));
}
