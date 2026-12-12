// RENDER PROBE (Dec 4, shared by every style). The plan can say anything; this measures the REAL three.js scene + camera of the frame that is being drawn:
//   hero screen box (height %, inside the frame), occluders (a mesh in front of the hero covering > 8% of the frame), a sit pose with no seat under him,
//   limb motion over the last 0.6 s (idle detection: the act's tick() is a pure function of t, so the earlier pose is re-evaluated, then restored), text panels fully on screen.
// Ah.tsx calls probeFrame() at the end of every frame it draws when the props carry `probe` (stills.mjs always sets it; cloud renders set AH_PROBE=1) and logs one
// "AHPROBE {json}" line per frame; stills.mjs / frames.mjs collect them into <prefix>probe.json; pipeline/quality_gates.py reads that sidecar.
import * as THREE from "three";
import { idleMotion, IDLE_DT, IDLE_WINDOW, IDLE_MIN, WALK_POSES, type IdleSample, type P3 } from "./idle";
import type { Char } from "./char";

export type ProbeIn = {
  frame: number; shot: number; scene: THREE.Scene; cam: THREE.PerspectiveCamera; hero: Char | undefined; heroPose: string | undefined;
  /** pose the shot (hero, act, props) at shot-time t; the probe calls it with earlier times and finally with `tl` again */ poseAt: (t: number) => void; tl: number; /** Dec 11 (B10): the hero's pose NOW (after the last poseAt): the idle measure credits ground travel only while he walks */ poseNow?: () => string | undefined; /** Dec 11: report the idle measure at every 0.1 s of the act (pipeline/act_motion.py calibrate) */ scan?: boolean; /** Dec 11: the act time at the LAST frame of this cut: the idle window of the cut's end is judged too */ tEnd?: number;
  /** Dec 8: the renderer, for the product mask pass (visible product pixels) */ gl?: THREE.WebGLRenderer; cards: THREE.Object3D[]; /** an explicit-camera cutaway on an object: no hero-size rules */ insert?: boolean; /** a product insert: the product / card / idle rules still apply */ pins?: boolean;
};
const V = new THREE.Vector3(), BIG = 6.0;
const corners = (bb: THREE.Box3) => { const o: THREE.Vector3[] = []; for (const x of [bb.min.x, bb.max.x]) for (const y of [bb.min.y, bb.max.y]) for (const z of [bb.min.z, bb.max.z]) o.push(new THREE.Vector3(x, y, z)); return o; };
const ndcBox = (bb: THREE.Box3, cam: THREE.Camera) => {
  let x0 = 9, x1 = -9, y0 = 9, y1 = -9, front = true;
  for (const c of corners(bb)) { V.copy(c).project(cam); if (V.z > 1) front = false; x0 = Math.min(x0, V.x); x1 = Math.max(x1, V.x); y0 = Math.min(y0, V.y); y1 = Math.max(y1, V.y); }
  return { x0, x1, y0, y1, front };
};
/** a flat plate (a card) projected by its own corners: a world-axis box of a plate turned to a yawed camera over-states its size */
export const ndcPlate = (m: THREE.Mesh, cam: THREE.Camera) => {
  m.updateWorldMatrix(true, false); m.geometry.computeBoundingBox(); const g = m.geometry.boundingBox!;
  let x0 = 9, x1 = -9, y0 = 9, y1 = -9, front = true;
  for (const c of corners(g)) { V.copy(c).applyMatrix4(m.matrixWorld).project(cam); if (V.z > 1) front = false; x0 = Math.min(x0, V.x); x1 = Math.max(x1, V.x); y0 = Math.min(y0, V.y); y1 = Math.max(y1, V.y); }
  return { x0, x1, y0, y1, front };
};
const visibleChain = (o: THREE.Object3D) => { for (let p: THREE.Object3D | null = o; p; p = p.parent) if (!p.visible) return false; return true; };

/** Dec 4 (Chipotle: "CHIPOTL" / "TLE" on the walls): wall text and badge plates (userData.wallText) are WHOLE or ABSENT. Every frame, one that is not fully inside the frame is hidden. */
export function hideClippedWallText(scene: THREE.Scene, cam: THREE.Camera, insert = false, cardRects: number[][] = []) {   // Dec 10: an INSERT shows only its stage: a wall plate the side-on composition happens to see stays hidden (it was re-shown here)
  scene.updateMatrixWorld(true); cam.updateMatrixWorld(true);
  let n = 0, hid = 0; const vis: unknown[] = [];
  scene.traverse((o) => {
    if (!o.userData.wallText) return;
    n++; if (insert) { o.visible = false; hid++; return; } o.visible = true; const bb = new THREE.Box3().setFromObject(o); if (bb.isEmpty()) return;
    const nb = ndcBox(bb, cam); if (!nb.front || nb.x0 < -0.96 || nb.x1 > 0.96 || nb.y0 < -0.96 || nb.y1 > 0.96 || cardRects.some((r) => nb.x1 > r[0] - 0.01 && nb.x0 < r[2] + 0.01 && nb.y1 > r[1] - 0.01 && nb.y0 < r[3] + 0.01)) { o.visible = false; hid++; }   // Dec 11: ... or under a figure card else vis.push([nb.x0, nb.x1, nb.y0, nb.y1].map((v) => +v.toFixed(2)));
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


// ---- Dec 8 (Nintendo tt50 inserts 19 / 21: "the product is a small pink box / a small cartridge", yet the probe said 0.29 of the frame): the old product box was the AABB union of every product mesh, which counted hidden
// and white-on-white parts and the hands' space. This renders a MASK pass at 72x128 (product meshes white, the rig's hands / forearms grey, everything else black; depth-tested, so a hand in front of the product removes those pixels)
// and a COLOUR pass of the same frame: vis = the share of the frame the product really shows, vbox = its tight screen box, contrast = the share of its pixels that differ from the backdrop around it (a white box on a white table is NOT readable).
const PW = 72, PH = 128;
let PRT: THREE.WebGLRenderTarget | null = null;
export function productMask(gl: THREE.WebGLRenderer, scene: THREE.Scene, cam: THREE.Camera): { vis: number; vbox: number[] | null; contrast: number; hands: number } {
  if (!PRT) PRT = new THREE.WebGLRenderTarget(PW, PH);
  const col = new Uint8Array(PW * PH * 4), msk = new Uint8Array(PW * PH * 4);
  const bg0 = scene.background, fog0 = scene.fog, ca = gl.getClearAlpha(), cc = gl.getClearColor(new THREE.Color()), rt0 = gl.getRenderTarget();
  const hasUp = (o: THREE.Object3D, f: (q: THREE.Object3D) => boolean) => { for (let q: THREE.Object3D | null = o; q; q = q.parent) if (f(q)) return true; return false; };
  try {
    gl.setRenderTarget(PRT); gl.setClearColor(0x000000, 1); gl.clear(); gl.render(scene, cam); gl.readRenderTargetPixels(PRT, 0, 0, PW, PH, col);
    gl.setClearColor(0xff0000, 1);
    const WHITE = new THREE.MeshBasicMaterial({ color: 0xffffff, toneMapped: false, fog: false }), GREY = new THREE.MeshBasicMaterial({ color: 0x808080, toneMapped: false, fog: false }), BLACK = new THREE.MeshBasicMaterial({ color: 0x000000, toneMapped: false, fog: false });
    const saved: [THREE.Mesh, THREE.Material | THREE.Material[]][] = [], hid: THREE.Object3D[] = [];
    scene.background = null; scene.fog = null;
    scene.traverse((o) => { const m = o as THREE.Mesh & THREE.Sprite & THREE.Line & THREE.Points;
      if (m.isMesh) { if (!visibleChain(o)) return; saved.push([m, m.material]); m.material = hasUp(o, (q) => q.userData.product === true) ? WHITE : hasUp(o, (q) => (q.name || "").startsWith("forearm_")) ? GREY : BLACK; }
      else if ((m.isSprite || m.isLine || m.isPoints) && o.visible) { o.visible = false; hid.push(o); } });
    gl.clear(); gl.render(scene, cam); gl.readRenderTargetPixels(PRT, 0, 0, PW, PH, msk);
    saved.forEach(([m, mt]) => { m.material = mt; }); hid.forEach((o) => { o.visible = true; });
  } finally { scene.background = bg0; scene.fog = fog0; gl.setRenderTarget(rt0); gl.setClearColor(cc, ca); }
  let n = 0, hands = 0, x0 = PW, x1 = -1, y0 = PH, y1 = -1; const isP = (i: number) => msk[i * 4] > 200 && msk[i * 4 + 1] > 200 && msk[i * 4 + 2] > 200;
  for (let i = 0; i < PW * PH; i++) { if (isP(i)) { n++; const x = i % PW, y = Math.floor(i / PW); x0 = Math.min(x0, x); x1 = Math.max(x1, x); y0 = Math.min(y0, y); y1 = Math.max(y1, y); } else if (Math.abs(msk[i * 4] - msk[i * 4 + 1]) < 8 && msk[i * 4] > 90) hands++; }
  if (!n) return { vis: 0, vbox: null, contrast: 0, hands: +(hands / (PW * PH)).toFixed(3) };
  // the backdrop around it: non-product, non-hand pixels inside its box grown by 25%
  const gx = Math.ceil((x1 - x0 + 1) * 0.25), gy = Math.ceil((y1 - y0 + 1) * 0.25); let rs = [0, 0, 0], rn = 0;
  for (let y = Math.max(0, y0 - gy); y <= Math.min(PH - 1, y1 + gy); y++) for (let x = Math.max(0, x0 - gx); x <= Math.min(PW - 1, x1 + gx); x++) { const i = y * PW + x; if (!(msk[i * 4] > 90 && msk[i * 4 + 1] > 90)) { rs[0] += col[i * 4]; rs[1] += col[i * 4 + 1]; rs[2] += col[i * 4 + 2]; rn++; } }
  const bgc = rn ? rs.map((v) => v / rn) : [0, 0, 0]; let diff = 0;
  for (let i = 0; i < PW * PH; i++) if (isP(i)) { const d = (Math.abs(col[i * 4] - bgc[0]) + Math.abs(col[i * 4 + 1] - bgc[1]) + Math.abs(col[i * 4 + 2] - bgc[2])) / 3; if (d > 40) diff++; }
  // readRenderTargetPixels rows run bottom -> top: NDC y = (row / PH) * 2 - 1
  return { vis: +(n / (PW * PH)).toFixed(3), vbox: [(x0 / PW) * 2 - 1, (y0 / PH) * 2 - 1, ((x1 + 1) / PW) * 2 - 1, ((y1 + 1) / PH) * 2 - 1].map((v) => +v.toFixed(3)), contrast: +(diff / n).toFixed(2), hands: +(hands / (PW * PH)).toFixed(3) };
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
  // ---- Dec 8 (same_framing): his HEAD in the frame (centre + radius in NDC; r = the head's half height as a fraction of the frame half height) and the camera's elevation over his middle (< 0 = a low angle)
  { const rs = hero.root.getWorldScale(new THREE.Vector3()).y, hc = hero.root.localToWorld(new THREE.Vector3(0, hero.headY, 0)), pc = hc.clone().project(cam);
    const up = new THREE.Vector3().setFromMatrixColumn(cam.matrixWorld, 1).multiplyScalar(0.42 * rs), pt = hc.clone().add(up).project(cam), mid = heroBox.getCenter(new THREE.Vector3());
    out.head = { cx: +pc.x.toFixed(3), cy: +pc.y.toFixed(3), r: +Math.abs(pt.y - pc.y).toFixed(3) };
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
  const heroDist = cam.position.distanceTo(heroBox.getCenter(new THREE.Vector3())), occ: { name: string; area: number; dist: number; path?: string }[] = [];
  const ancestry = (o: THREE.Object3D) => { const a: string[] = []; for (let q: THREE.Object3D | null = o; q && a.length < 8; q = q.parent) a.push(q.name || q.type); const w = o.getWorldPosition(new THREE.Vector3()); return (a.join(" < ") + " @" + [w.x, w.y, w.z].map((v) => v.toFixed(1)).join(",")).slice(0, 160); };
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
    if (nb.x0 < hb.x1 && nb.x1 > hb.x0 && nb.y0 < hb.y1 && nb.y1 > hb.y0) occ.push({ name: (m.name || m.parent?.name || m.geometry?.type || "mesh").toString().slice(0, 24), area: +area.toFixed(3), dist: +near.toFixed(2), path: ancestry(o) });      // (path: the named ancestors, so a gate line says WHICH piece covers him)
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
  // Dec 11 (nintendo229 shots 2 / 12 / 18: he stood with his arms hanging and the probe said 0.9-1.4 m "moving"; ported from LIVE IT L8): the hands are measured in HIS BODY FRAME (root-local, scaled back to metres): a walk, a bounce or a sway of the whole rig is not an action; the head / mouth no longer counts
  // (an insert draws two sleeved forearms for the hidden hero's hands: always counted)
  // Dec 11 (B10, nintendo229 on cloud 48835734292: row 1 / 4 / 5 stood smiling and the probe said 0.6-1.9 m): a hand counts only while it is SEEN = inside the picture AND not hidden by his own torso / head (a ray from the lens to the hand meets his body first) AND not over his own head (skin on skin); ported from LIVE IT L18
  const rcH = new THREE.Raycaster();
  const inPic = (v: THREE.Vector3) => {
    const q = v.clone().project(cam); if (!(q.z < 1 && Math.abs(q.x) <= 1 && Math.abs(q.y) <= 1)) return false;
    const dir = v.clone().sub(cam.position), dd = dir.length(); dir.normalize(); rcH.set(cam.position, dir); rcH.far = dd;
    if (rcH.intersectObject(hero.root, true).some((h) => h.distance < dd - 0.14 && (h.object as THREE.Mesh).isMesh && h.object.visible)) return false;
    const rs = hero.root.getWorldScale(new THREE.Vector3()).y, hc = hero.root.localToWorld(new THREE.Vector3(0, hero.headY, 0)), pc = hc.clone().project(cam), upv = new THREE.Vector3().setFromMatrixColumn(cam.matrixWorld, 1).multiplyScalar(0.42 * rs), ry = Math.abs(hc.clone().add(upv).project(cam).y - pc.y), rx = ry / Math.max(0.2, cam.aspect);
    if (ry > 1e-4 && ((q.x - pc.x) / rx) ** 2 + ((q.y - pc.y) / ry) ** 2 < 1) return false;
    return true;
  };
  const trk = () => { hero.root.updateMatrixWorld(true); const l = new THREE.Vector3(), r = new THREE.Vector3(); hero.hand("l").getWorldPosition(l); hero.hand("r").getWorldPosition(r); const lv = p.pins || p.insert ? true : inPic(l), rv = p.pins || p.insert ? true : inPic(r); const ks = hero.root.scale.y || 1; hero.root.worldToLocal(l).multiplyScalar(ks); hero.root.worldToLocal(r).multiplyScalar(ks); const m = hero.mouth(), q = hero.root.position; return { l: [l.x, l.y, l.z] as P3, r: [r.x, r.y, r.z] as P3, m: [m.x, m.y, m.z] as P3, root: [q.x, q.y, q.z] as P3, lv, rv, walk: WALK_POSES.has(String(p.poseNow ? p.poseNow() : p.heroPose)) }; };
  let motion = 9;
  if (p.tl > 0.65) {   // sampled at 10 Hz over the last 0.6 s (idle.ts): 4 coarse samples aliased real thumb presses
    const smp: IdleSample[] = [];
    for (let dt = IDLE_WINDOW; dt > 1e-6; dt -= IDLE_DT) { p.poseAt(p.tl - dt); smp.push(trk()); }
    p.poseAt(p.tl); smp.push(trk());
    motion = idleMotion(smp);
    if (p.tEnd !== undefined && p.tEnd - p.tl > 0.25) {   // Dec 11: the window that ENDS the cut (the 25 % / 60 % frames alone missed a cut that moves early and stands for its last second)
      const se: IdleSample[] = [];
      for (let dt = IDLE_WINDOW; dt > 1e-6; dt -= IDLE_DT) { p.poseAt(p.tEnd - dt); se.push(trk()); }
      p.poseAt(p.tEnd); se.push(trk());
      const me = idleMotion(se); (out as Record<string, unknown>).motionEnd = +me.toFixed(3); motion = Math.min(motion, me);
      p.poseAt(p.tl);
    }
  }                                   // the first 0.65 s of a shot are not judged (motion 9)
  out.motion = +motion.toFixed(3);
  out.idle = motion < IDLE_MIN;
  // Dec 12 (B26, airbnb280 / pixar241 eye check: he STOOD beside a cash cart / desk with an arm out = presenting, not working; ported from WORLD's presenting gate): an act marks the things its hands WORK with (userData.work: the cash bundles, ...). In the last 0.6 s (4 samples) at least one hand must come within 0.25 hero units of one of them
  if (p.tl > 0.65 && !p.pins) {
    const wk: THREE.Mesh[] = []; scene.traverse((o) => { const m = o as THREE.Mesh; if (m.isMesh && o.userData.work && visibleChain(o)) wk.push(m); });
    if (wk.length) {
      let g = 9; const sc1 = Math.max(0.5, hero.root.scale.y);
      for (const dt of [0.6, 0.4, 0.2, 0]) {
        p.poseAt(p.tl - dt); hero.root.updateMatrixWorld(true); scene.updateMatrixWorld(true);
        const hs = (["l", "r"] as const).map((hn) => { const v = new THREE.Vector3(); hero.hand(hn).getWorldPosition(v); return v; });
        for (const o of wk) { if (!visibleChain(o)) continue; const bb = new THREE.Box3().setFromObject(o); if (bb.isEmpty()) continue; for (const h of hs) g = Math.min(g, bb.distanceToPoint(h) / sc1); }
      }
      p.poseAt(p.tl); hero.root.updateMatrixWorld(true); out.workGap = +g.toFixed(2);
    }
  }
  if (p.scan) {      // act time scan (pipeline/act_motion.py calibrate): the gate's own idle measure at every 0.1 s of act time, from ONE still
    const sc: { t: number; m: number }[] = [];
    const all = () => trk();      // Dec 11 (B11): the table is the gate's STRICT measure (B10: a hand counts only while SEEN from this still's camera; the old scan counted every hand, so plan time said "moves" where the gate said 0: ikea230 shot 11 sand_wood). pipeline/act_motion.py calibrate renders each act from a camera on each side and keeps the lower value
    for (let tt = 0.7; tt <= 6.5; tt += 0.1) { const smp: IdleSample[] = []; for (let dt = IDLE_WINDOW; dt > 1e-6; dt -= IDLE_DT) { p.poseAt(tt - dt); smp.push(all()); } p.poseAt(tt); smp.push(all()); sc.push({ t: +tt.toFixed(1), m: +idleMotion(smp).toFixed(3) }); }
    p.poseAt(p.tl); hero.root.updateMatrixWorld(true); (out as Record<string, unknown>).scan = sc;
  }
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
      out.product = { colours: cols.size, blank: +blank.toFixed(2), sleeve: +sleeveOver.toFixed(3), arm: +armVis.toFixed(3),  area: +((Math.max(0, Math.min(1, nb.x1) - Math.max(-1, nb.x0)) * Math.max(0, Math.min(1, nb.y1) - Math.max(-1, nb.y0))) / 4).toFixed(3), box: [nb.x0, nb.y0, nb.x1, nb.y1].map((v) => +v.toFixed(3)) };
      // Dec 10 (nintendo4: show_product read idle, the product stood beside him / hung at his hip): where the product is relative to HIS hands and body (world, metres): handD = the nearest hand to the product's box (0 = touching), rise = the product centre's height as a share of his height, fwd = how much nearer the lens the product is than his root
      { const hh = [hero.hand("l"), hero.hand("r")].map((h) => h.getWorldPosition(new THREE.Vector3())), hb = heroBox, rt = hero.root.getWorldPosition(new THREE.Vector3()), pc = pb.getCenter(new THREE.Vector3());
        const pr = out.product as Record<string, unknown>; pr.handD = +Math.min(...hh.map((v) => pb.distanceToPoint(v))).toFixed(3); pr.rise = +((pc.y - hb.min.y) / Math.max(1e-6, hb.max.y - hb.min.y)).toFixed(3); pr.fwd = +(cam.position.distanceTo(rt) - cam.position.distanceTo(pc)).toFixed(3); } } }
  if (p.gl && p.pins && out.product) { const pm = productMask(p.gl, scene, cam); (out.product as Record<string, unknown>).vis = pm.vis; (out.product as Record<string, unknown>).vbox = pm.vbox; (out.product as Record<string, unknown>).contrast = pm.contrast; (out.product as Record<string, unknown>).hands = pm.hands; }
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
    scene.traverse((o) => { const m = o as THREE.Mesh; if (!m.isMesh || !visibleChain(o)) return; for (let q: THREE.Object3D | null = o; q; q = q.parent) if (keep.has(q)) return; const nb = ndcBox(new THREE.Box3().setFromObject(m), cam); if (nb.front && nb.x1 > -1 && nb.x0 < 1 && nb.y1 > -1 && nb.y0 < 1 && leak.length < 4) { const path: string[] = []; for (let q: THREE.Object3D | null = o; q && path.length < 6; q = q.parent) path.push(q.name || q.type); const wp = m.getWorldPosition(new THREE.Vector3()); leak.push(path.join("<") + ` [${(m.geometry as THREE.BufferGeometry | undefined)?.type ?? "?"} @ ${wp.x.toFixed(1)},${wp.y.toFixed(1)},${wp.z.toFixed(1)}]`); } });
    if (leak.length) out.insertLeak = leak;
  }
  // ---- Dec 9: what each visible card SAYS at this frame vs the script's value (a count-up caught mid-way showed 1876 for 1889)
  out.cardText = p.cards.filter((m) => visibleChain(m)).map((m) => { const want = (m.userData.card?.c?.text ?? null) as string | null, sp = m.userData.spec as { text: string; shown?: number } | undefined; return { shown: sp && sp.shown === undefined ? sp.text : want, want }; });   // a counting card keeps its mid-count text in userData.spec
  // ---- Dec 11 (nintendo5): where each visible CARD really is on screen (NDC rect), so the gate can test it against his head (card_over_face)
  out.cardBoxes = p.cards.filter((m) => visibleChain(m)).map((m) => { const nb = (m as THREE.Mesh).geometry ? ndcPlate(m as THREE.Mesh, cam) : ndcBox(new THREE.Box3().setFromObject(m), cam); return { text: (m.userData.card?.c?.text ?? null) as string | null, box: [nb.x0, nb.y0, nb.x1, nb.y1].map((v) => +v.toFixed(3)) }; });
  // ---- Dec 11 (nintendo5 shot 16: "OM+ CONSOLES SO" on the in-room counter behind his head, the same figure as the card): every in-room TEXT panel (userData.popup + userData.txt): what it says and how much of its face is hidden behind something nearer (his head, a prop): text_covered / duplicate_text
  { const cs1 = new Set<THREE.Object3D>(p.cards), cand2: THREE.Object3D[] = []; scene.traverse((o) => { const m = o as THREE.Mesh; if (!m.isMesh || !visibleChain(o) || cs1.has(o) || (m as unknown as { isInstancedMesh?: boolean }).isInstancedMesh) return; const mt = m.material as THREE.MeshBasicMaterial | undefined; if (mt && (mt.side === THREE.BackSide || mt.blending === THREE.AdditiveBlending || (mt.transparent && mt.opacity < 0.5))) return; cand2.push(o); });
    const panels: unknown[] = [], rc2 = new THREE.Raycaster();
    scene.traverse((o) => { const m = o as THREE.Mesh; if (!m.isMesh || !o.userData.popup || !o.userData.txt || !visibleChain(o)) return;
      const nb = ndcPlate(m, cam); if (!nb.front) return; let tot = 0, blocked = 0;
      for (const fx of [0.1, 0.3, 0.5, 0.7, 0.9]) for (const fy of [0.2, 0.5, 0.8]) { const pt = new THREE.Vector3(nb.x0 + (nb.x1 - nb.x0) * fx, nb.y0 + (nb.y1 - nb.y0) * fy, 0.5); if (Math.abs(pt.x) > 1 || Math.abs(pt.y) > 1) continue; tot++;
        rc2.setFromCamera(new THREE.Vector2(pt.x, pt.y), cam); rc2.near = 0; const hits = rc2.intersectObjects([m, ...cand2.filter((q) => q !== o)], false); if (hits.length && hits[0].object !== o) blocked++; }
      panels.push({ txt: String(o.userData.txt), box: [nb.x0, nb.y0, nb.x1, nb.y1].map((v) => +v.toFixed(3)), covered: tot ? +(blocked / tot).toFixed(2) : 0 }); });
    out.panels = panels; }
  out.text = { n, off, ...(off ? { offBox } : {}) }; out.wallText = scene.userData.wallTextStat;
  // ---- Dec 11 (tea24 shot 9: a big black curved shape across the top right, a lamp shade hung beside the lens): NEAR-PLANE INTRUSION. A 12 x 20 grid of rays from the lens: a cell whose FIRST visible hit lies within NEAR_M and is not the hero, a card, a hand rig, the step object,
  // a hand-held thing or a surface seen from above (a floor / table top: normal up) is "foreign near". out.near = {share (of the cells), corner (the worst 2 x 2 corner block's share), dist, name} for the gate (quality_gates.check_near).
  { const NEAR_M = 1.3, GX = 12, GY = 20, rc = new THREE.Raycaster(), cand: THREE.Object3D[] = [];
    const heroS = new Set<THREE.Object3D>(); if (hero) hero.root.traverse((o) => heroS.add(o));
    const cardS = new Set<THREE.Object3D>(p.cards);
    const okChain = (o: THREE.Object3D) => { for (let q: THREE.Object3D | null = o; q; q = q.parent) { if (q.userData.noOcc || q.userData.stepObj || q.userData.insertRig || q.userData.insertKeep || q.userData.product || q.userData.sleeve || q.userData.noBox || heroS.has(q) || cardS.has(q)) return true; } return false; };
    scene.traverse((o) => { const m = o as THREE.Mesh; if (!m.isMesh || !visibleChain(o)) return; const mt = m.material as THREE.MeshBasicMaterial | undefined; if (mt && ((mt.transparent && mt.opacity < 0.5) || mt.side === THREE.BackSide)) return; cand.push(o); });
    const hit = new Map<string, number>(); let n = 0, corner = [0, 0, 0, 0], cornerN = [0, 0, 0, 0], dMin = 99, who = "";
    for (let i = 0; i < GX; i++) for (let j = 0; j < GY; j++) {
      const nx = -1 + (2 * (i + 0.5)) / GX, ny = -1 + (2 * (j + 0.5)) / GY, d = new THREE.Vector3(nx, ny, 0.5).unproject(cam).sub(cam.position).normalize();
      rc.set(cam.position, d); rc.near = 0; rc.far = NEAR_M; const hs = rc.intersectObjects(cand, false);
      const ci = (i < 2 ? 0 : i >= GX - 2 ? 1 : -1), cj = (j < 3 ? 0 : j >= GY - 3 ? 1 : -1), cq = ci < 0 || cj < 0 ? -1 : ci + 2 * cj; if (cq >= 0) cornerN[cq]++;
      const h = hs[0]; if (!h) continue; if (okChain(h.object)) continue;
      const nrm = h.face ? h.face.normal.clone().transformDirection(h.object.matrixWorld) : null; if (nrm && nrm.y > 0.7 && (h.object as THREE.Mesh).geometry.type !== "SphereGeometry") continue;   // a floor / table top seen from above
      n++; if (cq >= 0) corner[cq]++; if (h.distance < dMin) { dMin = h.distance; who = (() => { const nm: string[] = []; for (let q: THREE.Object3D | null = h.object; q && nm.length < 5; q = q.parent) nm.push((q.name || (q as THREE.Mesh).geometry?.type || q.type) + (q.userData.extra ? "[extra]" : "")); return nm.join("<"); })(); } hit.set(who, (hit.get(who) ?? 0) + 1); }
    out.near = { share: +(n / (GX * GY)).toFixed(3), corner: +Math.max(...corner.map((c, k) => (cornerN[k] ? c / cornerN[k] : 0))).toFixed(2), dist: +dMin.toFixed(2), name: who }; }
  // ---- Dec 11 (nintendo229 shot 14: the in-room 'SWITCH' board half hidden behind the year card): where every in-room SIGN really is on screen (NDC rect): act boards (userData.sign), counter panels (popup + txt) and the visible wall names;
  // the gate (quality_gates.check_card_sign) tests them against the cards' real rectangles
  { const sg: unknown[] = []; scene.traverse((o) => { const m = o as THREE.Mesh; if (!m.isMesh || !visibleChain(o) || !(o.userData.sign || (o.userData.popup && o.userData.txt))) return; const nb = ndcPlate(m, cam); if (!nb.front) return; sg.push({ kind: "board", txt: String(o.userData.sign ?? o.userData.txt), box: [nb.x0, nb.y0, nb.x1, nb.y1].map((v) => +v.toFixed(3)) }); });
    const wt = (scene.userData.wallTextStat as { vis?: number[][] } | undefined)?.vis ?? []; for (const w of wt) sg.push({ kind: "wall", txt: "wall name", box: [w[0], w[2], w[1], w[3]] });      // vis is [x0, x1, y0, y1]
    out.signBoxes = sg; }
  // ---- Dec 11 (nintendo229 shot 1: the carried desk top seen EDGE-ON at his chest, one flat grey-red bar across the whole frame): a thin planar slab (smallest local extent < 25% of the next) whose plane the lens sees within 10 degrees of edge-on and that spans > 35% of the frame width while staying under 10% of its height
  { let best = 0, who = "", bh = 0; const cs = new Set<THREE.Object3D>(p.cards), hs = new Set<THREE.Object3D>(); if (hero) hero.root.traverse((o) => hs.add(o));
    scene.traverse((o) => { const m = o as THREE.Mesh; if (!m.isMesh || !visibleChain(o) || hs.has(o) || cs.has(o) || m.userData.noOcc || (m as unknown as { isInstancedMesh?: boolean }).isInstancedMesh) return; const gt = m.geometry?.type ?? ""; if (gt !== "BoxGeometry") return;
      const mt = m.material as THREE.MeshBasicMaterial | undefined; if (mt && ((mt.transparent && mt.opacity < 0.5) || mt.side === THREE.BackSide)) return;
      const gp = (m.geometry as THREE.BoxGeometry).parameters, ax = [gp.width, gp.height, gp.depth], sc = new THREE.Vector3(); m.getWorldScale(sc); const dim = [ax[0] * sc.x, ax[1] * sc.y, ax[2] * sc.z], idx = [0, 1, 2].sort((a, b) => dim[a] - dim[b]);
      if (dim[idx[0]] > 0.25 * dim[idx[1]] || Math.max(...dim) > BIG || Math.max(...dim) < 0.5) return;
      const nrm = new THREE.Vector3(idx[0] === 0 ? 1 : 0, idx[0] === 1 ? 1 : 0, idx[0] === 2 ? 1 : 0).transformDirection(m.matrixWorld), c0 = new THREE.Box3().setFromObject(m).getCenter(new THREE.Vector3()), vd = c0.clone().sub(cam.position).normalize();
      if (Math.abs(nrm.dot(vd)) > Math.sin(Math.PI / 18)) return;
      // Dec 11 scope (cloud 48785467089: 32 false fires on ordinary desk tops / display boards / shelves in the background): only a piece that is CARRIED (an ancestor group with userData.down === false: carry_in) or that stands IN FRONT of the hero
      // (nearer the lens by > 0.3 m and overlapping his screen box) can be the glitch; furniture behind or beside him seen at eye level is a normal room
      const bx = new THREE.Box3().setFromObject(m); let carried = false; for (let q: THREE.Object3D | null = o; q; q = q.parent) if (q.userData.down === false || q.userData.carried) { carried = true; break; }
      const nb = ndcBox(bx, cam); if (!nb.front) return;
      const inFront = cam.position.distanceTo(bx.getCenter(new THREE.Vector3())) < heroDist - 0.3 && nb.x0 < hb.x1 && nb.x1 > hb.x0 && nb.y0 < hb.y1 && nb.y1 > hb.y0; if (!carried && !inFront) return;
      const w = (Math.min(1, nb.x1) - Math.max(-1, nb.x0)) / 2, h = (Math.min(1, nb.y1) - Math.max(-1, nb.y0)) / 2;
      if (w > best && h < 0.1) { best = w; bh = h; { const nm: string[] = []; for (let q: THREE.Object3D | null = o; q && nm.length < 4; q = q.parent) { const u = q.userData as Record<string, unknown>; const n = (q.name || (typeof u.piece === "string" ? u.piece : "") || (typeof u.food === "string" ? u.food : "") || (typeof u.tag === "string" ? u.tag : "")).toString(); if (n) nm.push(n); } const wp = c0.clone(), col = ((mt as unknown as { color?: THREE.Color })?.color?.getHexString?.() ?? "?"); who = ("slab:" + (nm.join("<") || "unnamed") + ":" + dim.map((v) => v.toFixed(2)).join("x") + "@" + [wp.x, wp.y, wp.z].map((v) => v.toFixed(2)).join(",") + "#" + col + "^" + (o.parent?.children.length ?? 0)).slice(0, 120); } } });
    out.slab = { w: +best.toFixed(2), h: +bh.toFixed(2), name: who }; }
  console.log("AHPROBE " + JSON.stringify(out));
}
