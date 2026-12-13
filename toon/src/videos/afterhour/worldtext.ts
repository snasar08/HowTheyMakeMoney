// Dec 1 world look (Sam: text lives IN the world, no floating cards): every sign / card plate stands on two posts in a dark metal
// frame, a billboard in the street behind the hero, and signs write themselves letter by letter on their word.
// The plate itself is still placed by the layout passes (pops.ts layoutPops / layoutCards, Ah.tsx); the posts are re-measured every
// frame from wherever the plate ended up, so they always reach the ground.
import * as THREE from "three";
import { toonMat } from "./common";

export type Stand = { g: THREE.Group; w: number; h: number; parts: THREE.Mesh[]; posts: THREE.Mesh[]; frame: THREE.Mesh; /** indoor: the plate HANGS from the ceiling (y of the ceiling) instead of standing on posts */ ceil?: number };

/** ceiling height of the indoor sets (round 2, Dec 2: no billboard posts inside a room, the sign hangs on two rods like a shop board). Outdoor sets are not listed: posts. */
export const INDOOR_CEIL: Record<string, number> = { office: 5.2, boardroom: 6.3, diner: 6.3, lab: 6.3, store: 6.4, garage: 3.8, mansion: 6.9, showroom: 9, stage: 7, classroom: 3.9, kitchen: 6.7, gym: 4.5, studio: 4.5, buildroom: 6.5, bathroom: 3.3, factory: 10, throne: 9, court: 12, rink: 14, ring: 10 };
const POST = 0.07, RIM = 0.07, DEPTH = 0.07;
let _box: THREE.BoxGeometry | null = null;
const box = () => (_box ??= new THREE.BoxGeometry(1, 1, 1));

/** host = the object the plate (w x h in its local units) is part of: the plate mesh itself or the pop's group. */
export const addStand = (host: THREE.Object3D, w: number, h: number, tone = "#2b2f38", ceil?: number): Stand => {
  // the posts live in their own group next to the plate (not inside it): the render-time safety nets measure the plate alone (Box3 of the card)
  const g = new THREE.Group();
  const mk = (color: string) => { const m = new THREE.Mesh(box(), toonMat(color)); m.castShadow = true; m.userData.noFly = true; m.userData.stand = true; g.add(m); return m; };
  const frame = mk(tone), posts = [mk("#3d424d"), mk("#3d424d")];
  const st: Stand = { g, w, h, parts: [frame, ...posts], posts, frame, ceil };
  return st;
};

/** call after the plate was scaled / moved (every frame is fine) */
export const tickStand = (st: Stand, host: THREE.Object3D, ref: number) => {
  if (!st.g.parent && host.parent) host.parent.add(st.g);
  st.g.position.copy(host.position); st.g.rotation.copy(host.rotation); st.g.scale.copy(host.scale);
  let vis = true; for (let o: THREE.Object3D | null = host; o; o = o.parent) if (!o.visible) vis = false;
  st.g.visible = vis;
  const s = Math.max(1e-3, ref);
  st.frame.scale.set(st.w + (2 * RIM) / s, st.h + (2 * RIM) / s, DEPTH / s);
  st.frame.position.set(0, 0, -(DEPTH / 2 + 0.01) / s);
  if (st.ceil !== undefined) {   // indoors: two thin rods from the ceiling, the plate hangs
    const top = host.position.y + (st.h / 2) * s, len = Math.max(0.2, st.ceil - top) / s, show = st.ceil - top > 0.15;
    st.posts.forEach((p, i) => {
      p.visible = show;
      p.scale.set((POST * 0.45) / s, len, (POST * 0.45) / s);
      p.position.set((i ? 1 : -1) * st.w * 0.4, st.h / 2 + len / 2, -(DEPTH + 0.02) / s);
    });
    return;
  }
  const len = host.position.y / s - st.h / 2 - 0.02;
  const show = len > 0.15 / s;
  st.posts.forEach((p, i) => {
    p.visible = show;
    p.scale.set(POST / s, Math.max(0.01, len), POST / s);
    p.position.set((i ? 1 : -1) * st.w * 0.36, -st.h / 2 - len / 2, -(DEPTH + 0.02) / s);
  });
};

/** letters written so far (0..len) for a sign whose word is said at frame `f0`; `dur` frames to write it (never faster than 0.6 s for long names) */
export const typedCount = (len: number, f: number, f0: number, dur = 12) => {
  const d = f - f0;
  return d < 0 ? 0 : d >= dur ? len : Math.max(1, Math.ceil((len * (d + 1)) / dur));
};
