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
/** a plain number card ("$27B", "43%", "244", "$154.6M", "500 HOURS"): returns the pieces, or null (years, "AGE 15", words, small numbers) */
export const parseCount = (text: string) => {
  if (text.includes("\n")) return null;
  const m = text.match(NUM); if (!m) return null;
  const whole = Number(m[2].replace(/,/g, "")), val = whole + (m[3] ? Number(m[3]) : 0);
  if (/^[#]/.test(m[1]) || (m[1] === "" && !m[3] && whole >= 1900 && whole <= 2100 && m[4] === "")) return null;   // "#1", a bare year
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
