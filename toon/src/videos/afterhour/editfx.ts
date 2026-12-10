// Nov 29 edit style (MrBeast-style reference study, C:/yt/v2/study.md): whip cuts inside one set, number cards that tick up,
// and ONE emphasis effect per beat (bloom on a card pop-in / confetti on wins / slam + camera shake on bad news).
// Pure helpers: Ah.tsx calls them in blocks marked `// Nov 29 edit style`; pipeline/toon.py (ah_fx) picks the effect per line.
import * as THREE from "three";

export type EditFx = "bloom" | "confetti" | "slam";

/** Cuts inside ONE set: about 70% whip (the rest stay the plain glide), deterministic by the incoming shot's index */
export const whipSameSet = (k: number): boolean => (k * 7 + 3) % 10 < 7;

/** back-eased pop-in 0..1 (overshoot), the same curve as the things */
export const popK = (x: number): number => (x <= 0 ? 0.001 : x >= 1 ? 1 : 1 + 2.2 * (x - 1) ** 3 + 1.2 * (x - 1) ** 2);

const NUM = /^([^0-9\n]{0,2})([0-9][0-9,]*)(\.[0-9]+)?(.*)$/;
/** a plain number card ("$27B", "43%", "244", "$154.6M", "500 HOURS"): returns the pieces, or null (years / any value with no unit, "AGE 15", words, small numbers) */
export const parseCount = (text: string) => {
  if (text.includes("\n")) return null;
  const m = text.match(NUM); if (!m) return null;
  const whole = Number(m[2].replace(/,/g, "")), val = whole + (m[3] ? Number(m[3]) : 0);
  if (/^[#]/.test(m[1])) return null;   // "#1"
  if (m[1] === "" && m[4].trim() === "" && !m[3]) return null;   // Dec 9 (Nintendo tt51: a "1889" card showed 1876): a value with NO unit (a year, a bare count) never counts up, it shows its final value at once
  if (/[A-Za-z]{2,}/.test(m[1])) return null;
  if (!(val >= 20 || /^[KMBT]/i.test(m[4]))) return null;
  return { pre: m[1], val, dec: m[3] ? m[3].length - 1 : 0, comma: m[2].includes(","), post: m[4] };
};
/** the card text while it counts: from 85% of its value to the value (p 0..1, eased out); the last frames show the script's own string */
export const countText = (text: string, p: number): string => {
  const c = parseCount(text); if (!c || p >= 1) return text;
  const v = c.val * (0.85 + 0.15 * (1 - (1 - Math.max(0, p)) ** 3));
  const s = c.dec ? v.toFixed(c.dec) : String(Math.round(v)), [ip, fp] = s.split(".");
  return `${c.pre}${c.comma || v >= 10000 ? ip.replace(/\B(?=(\d{3})+(?!\d))/g, ",") : ip}${fp ? "." + fp : ""}${c.post}`;
};

/** slam camera shake: small, decays in ~10 frames (no strobe), deterministic in the frame number */
export const shake = (since: number): { x: number; y: number; r: number } => {
  if (since < 0 || since > 11) return { x: 0, y: 0, r: 0 };
  const d = (1 - since / 11) ** 2;
  return { x: Math.sin(since * 2.7) * 0.08 * d, y: Math.cos(since * 3.3) * 0.06 * d, r: Math.sin(since * 2.1) * 0.02 * d };
};

/** confetti: small flat chips tumbling down BEHIND the hero (never over his face), for ~1.6 s from `t0` seconds */
export const makeConfetti = (): THREE.InstancedMesh => {
  const m = new THREE.InstancedMesh(new THREE.PlaneGeometry(0.2, 0.12), new THREE.MeshBasicMaterial({ side: THREE.DoubleSide, toneMapped: false }), 90);
  const cols = ["#ffd23a", "#ff4d5e", "#3ec6ff", "#5be37a", "#ff8ad8", "#ffffff"];
  for (let i = 0; i < 90; i++) m.setColorAt(i, new THREE.Color(cols[i % cols.length]));
  m.frustumCulled = false; return m;
};
export const tickConfetti = (m: THREE.InstancedMesh, tl: number, c0: [number, number, number], t0 = 0.12) => {
  const mt = new THREE.Matrix4(), q = new THREE.Quaternion(), sc = new THREE.Vector3(), ps = new THREE.Vector3();
  for (let i = 0; i < 90; i++) {
    const r1 = (i * 0.618) % 1, r2 = (i * 0.414 + 0.3) % 1, r3 = (i * 0.732 + 0.1) % 1;
    const t = tl - t0 - r1 * 0.5, y = 4.0 - t * (2.2 + r2 * 1.0), live = t > 0 && y > -0.2 && t < 2.4;
    ps.set(c0[0] + (r2 - 0.5) * 4.4 + Math.sin(t * 3 + i) * 0.25, y, c0[2] - 0.5 - r3 * 1.6);
    q.setFromEuler(new THREE.Euler(t * 5 + i, t * 3 + r1 * 6, t * 4)); sc.setScalar(live ? 1 : 0.0001);
    mt.compose(ps, q, sc); m.setMatrixAt(i, mt);
  }
  m.instanceMatrix.needsUpdate = true;
};

/** Dec 1 (170 coins / chips across the scoreboard and signs): the coin shower and the confetti never draw over a scoreboard / sign: after the
 *  camera is final each live instance is projected, and one that lands inside a no-fly rectangle (the set's scoreboard / sign / screen / banner
 *  spots as world boxes, + the cards' own screen rects) is shrunk to nothing on that frame. */
export type NoFly = { pos: THREE.Vector3; hw: number; hh: number };
const NOFLY_SPOTS: Record<string, [number, number]> = { scoreboard: [2.6, 1.3], sign: [3.0, 1.3], screen: [2.4, 1.3], banner: [3.0, 1.0], clock: [1.2, 1.2] };
export const noFlyOf = (spots: Record<string, [number, number, number]>): NoFly[] =>
  Object.entries(NOFLY_SPOTS).filter(([n]) => spots[n]).map(([n, [hw, hh]]) => ({ pos: new THREE.Vector3(...spots[n]), hw, hh }));
export const cullFx = (m: THREE.InstancedMesh, cam: THREE.Camera, boxes: NoFly[], rects: { x0: number; x1: number; y0: number; y1: number }[]) => {
  if (!boxes.length && !rects.length) return;
  const mt = new THREE.Matrix4(), ps = new THREE.Vector3(), q = new THREE.Quaternion(), sc = new THREE.Vector3(), v = new THREE.Vector3();
  const rs = boxes.map((b) => {
    let x0 = 9, x1 = -9, y0 = 9, y1 = -9, ok = true;
    for (const [sx, sy] of [[-1, -1], [1, -1], [-1, 1], [1, 1]]) {
      v.set(b.pos.x + sx * b.hw, b.pos.y + sy * b.hh, b.pos.z).project(cam as THREE.PerspectiveCamera); if (v.z > 1) ok = false;
      x0 = Math.min(x0, v.x); x1 = Math.max(x1, v.x); y0 = Math.min(y0, v.y); y1 = Math.max(y1, v.y);
    }
    return ok ? { x0, x1, y0, y1 } : null;
  }).filter((r): r is { x0: number; x1: number; y0: number; y1: number } => !!r).concat(rects);
  if (!rs.length) return;
  for (let i = 0; i < m.count; i++) {
    m.getMatrixAt(i, mt); mt.decompose(ps, q, sc); if (sc.x < 0.01) continue;
    v.copy(ps).project(cam as THREE.PerspectiveCamera); if (v.z > 1) continue;
    if (rs.some((r) => v.x > r.x0 - 0.04 && v.x < r.x1 + 0.04 && v.y > r.y0 - 0.04 && v.y < r.y1 + 0.04)) { sc.setScalar(0.0001); mt.compose(ps, q, sc); m.setMatrixAt(i, mt); }
  }
  m.instanceMatrix.needsUpdate = true;
};
