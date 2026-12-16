// usage: node <bundle of this file> <props.json> <out.json>
// Dec 15 (post 49671457290, billy 281: guard_frames 'short shot 13 frames' at 453-465 while the style gate, which renders 2 stills a shot, was clean): the camera path of EVERY frame of a WORLD reel, no pixels.
// Per frame: the lens, the look point and `gap` = how far the first visible rig mesh stands on the view's centre ray (a lens against a wall = 0.6). pipeline/camera_path.py judges it (cuts closer than MIN_SHOT, a lens against geometry).
import "./campath_stub";
import fs from "node:fs";
import * as THREE from "three";
import { buildWorld } from "../src/videos/afterhour/worldpic";
const props = JSON.parse(fs.readFileSync(process.argv[2], "utf8"));
const shots: any[] = props.ah?.shots ?? [];
const total = Number(props.plan?.total ?? shots.reduce((m: number, s: any) => Math.max(m, s.a + s.n), 0));
const out: any[] = [], built = new Map<number, any>(), rc = new THREE.Raycaster();
const want = new Set<number>(); for (const m of (process.argv[4] ?? "").matchAll(/(\d+)-(\d+)/g)) for (let f = +m[1]; f <= Math.min(total - 1, +m[2]); f++) want.add(f);      // optional 4th argument 'a-b[,c-d...]': only those frames (a quick local check of one stretch, and the shot search's pre-render screen; pipeline/camera_path.py always judges the whole reel)
const noRay = process.argv[5] === "noray";      // 5th argument 'noray': skip the centre-ray test (gap = 99): the cut / yaw numbers alone are ~3x cheaper
const all = want.size ? [...want].sort((x, y) => x - y) : Array.from({ length: total }, (_, i) => i);
for (const f of all) {
  const k = shots.findIndex((s) => s.world && f >= s.a && f < s.a + s.n);
  if (k < 0) { out.push({ f, shot: -1 }); continue; }
  const s = shots[k]; let p = built.get(k); if (!p) { p = buildWorld(s.world.full, s.a, s.n); built.set(k, p); }
  const u = (f - s.a) / Math.max(1, s.n - 1), c = p.cam(u), from = new THREE.Vector3(...c.from), look = new THREE.Vector3(...c.look);
  p.tick(u, from); p.root.updateMatrixWorld(true);
  rc.set(from, look.clone().sub(from).normalize()); rc.far = 40;
  const hit = noRay ? undefined : rc.intersectObject(p.root, true).find((h) => { const o: any = h.object; for (let q: any = o; q; q = q.parent) if (q.userData && (q.userData.noOcc || q.userData.bill || q.userData.label)) return false; if (!o.isMesh) return false; for (let q: any = o; q; q = q.parent) if (q.visible === false) return false; return true; });      // a mesh under a hidden group (a pad we have left: tick() hides it) is not drawn, so it is no wall (the Raycaster ignores `visible`: billy 281 gate 49704484132 shot 9 'lens_blocked' was the hidden pad 2's box)
  const pr = p.probe(u);      // Dec 16: the gate's own look-alike numbers (kind of the cut, its line, the camera's yaw round the pad: quality_gates similar_shot) without a pixel
  out.push({ f, shot: k, line: pr.line, kind: pr.kind, yaw: +pr.yaw.toFixed(4), from: c.from.map((v: number) => +v.toFixed(2)), look: c.look.map((v: number) => +v.toFixed(2)), gap: hit ? +hit.distance.toFixed(2) : 99, ...(hit && hit.distance < 3 ? { hit: ((): string => { const o: any = hit.object, b = new THREE.Box3().setFromObject(o), z = b.getSize(new THREE.Vector3()); return `${o.geometry?.type ?? o.type} ${o.name || ""} size ${z.x.toFixed(1)}x${z.y.toFixed(1)}x${z.z.toFixed(1)} at ${b.getCenter(new THREE.Vector3()).toArray().map((v: number) => v.toFixed(1)).join(",")}`; })() } : {}) });
}
fs.writeFileSync(process.argv[3], JSON.stringify(out));
console.log("campath", out.length, "frames");
