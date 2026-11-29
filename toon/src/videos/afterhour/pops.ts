// Nov 29 mention pops (Sam: "when something is mentioned it should pop up"): every name / thing a sentence says appears above
// the hero's head on its own word, with an overshoot scale-in (0 -> 1.15 -> 1 over ~8 frames) and a short bloom, and stays to the shot's end.
// Signs are plain bold text on a coloured plate (no logos); models come from the things loader. The director (pipeline/toon.py ah_pops)
// decides what pops and when (`f` = absolute frame of the word).
import * as THREE from "three";
import { drawCard } from "./cards";
import { makeThing } from "./things3d";

export type PopSpec = { text?: string; model?: string; kind: "sign" | "model"; bg?: string; fg?: string; f: number };
type V3 = [number, number, number];
/** same shape as FitItem in Ah.tsx (the frame-fit pass nudges / shrinks items so nothing is cropped) */
type FitLike = { pos: THREE.Vector3; hw: number; hh: number; set: (k: number) => void; held?: boolean };
export type PopObj = { g: THREE.Group; mats: THREE.MeshBasicMaterial[]; f: number; base: number; hw: number; hh: number; off?: boolean };

const PW = 700, PH = 260;

/** Build the pops of a shot above the hero's head (and above its cards). `ck` = the far-view growth the cards use. */
export const buildPops = (specs: PopSpec[] | undefined, root: THREE.Group, heroX: number, headTop: number, ck: number, fitItems: FitLike[]): PopObj[] => {
  const list = (specs ?? []).slice(0, 4);
  if (!list.length) return [];
  let cardTop = headTop - 0.42 + 0.25;                       // no card: just above the head
  for (const it of fitItems) cardTop = Math.max(cardTop, it.pos.y + it.hh);
  const items = list.map((p) => {
    if (p.kind === "model" && p.model) {
      const th = makeThing(p.model), s = (0.7 * ck) / Math.max(0.05, th.size);
      th.root.scale.setScalar(s);
      const g = new THREE.Group(); g.add(th.root);
      return { p, g, w: 0.77 * ck, h: 0.77 * ck, mats: [] as THREE.MeshBasicMaterial[] };
    }
    let txt = String(p.text ?? "").toUpperCase();
    if (txt.length > 12 && txt.includes(" ")) {   // long names break into two lines at the space nearest the middle (one line would be too small to read on a phone)
      const at = [...txt].map((c, i) => (c === " " ? i : -1)).filter((i) => i > 0).sort((a, b) => Math.abs(a - txt.length / 2) - Math.abs(b - txt.length / 2))[0];
      txt = txt.slice(0, at) + "\n" + txt.slice(at + 1);
    }
    const two = txt.includes("\n"), ph = two ? 420 : PH, longest = Math.max(...txt.split("\n").map((l) => l.length));
    const w = Math.min(1.1, Math.max(0.62, 0.3 + 0.085 * longest)) * 1.4 * ck, h = (w * ph) / PW;
    const mat = new THREE.MeshBasicMaterial({ map: drawCard({ text: txt, kind: "sign", bg: p.bg, fg: p.fg }, PW, ph), transparent: true, toneMapped: false });
    const m = new THREE.Mesh(new THREE.PlaneGeometry(w, h), mat);
    const g = new THREE.Group(); g.add(m);
    return { p, g, w, h, mats: [mat] };
  });
  // zig-zag: neighbours alternate between two rows so four names still fit the width of the frame
  const n = items.length, rowH = Math.max(...items.map((i) => i.h)) * 1.12, zig = n >= 3;
  const gap = n === 1 ? 0 : zig ? Math.max(...items.map((i) => i.w)) * 0.52 : Math.max(...items.map((i) => i.w)) * 1.08;
  const base = cardTop + 0.12 * ck + rowH / 2;
  const out: PopObj[] = [];
  items.forEach((it, i) => {
    const x = heroX + (i - (n - 1) / 2) * gap, y = base + (zig && i % 2 ? rowH : 0);
    it.g.position.set(x, y, -0.65);
    it.g.userData.popup = true; it.g.traverse((o) => { o.userData.popup = true; });
    it.g.renderOrder = 6; it.g.traverse((o) => { o.renderOrder = 6; });
    root.add(it.g);
    const po: PopObj = { g: it.g, mats: it.mats, f: it.p.f, base: 1, hw: it.w / 2, hh: it.h / 2 };
    out.push(po);
    fitItems.push({ pos: it.g.position, hw: it.w / 2, hh: it.h / 2, set: (k) => { po.base *= k; po.hw *= k; po.hh *= k; } });
  });
  return out;
};

/** 0 -> 1.15 in 5 frames, back to 1 in 3 more */
const popScale = (d: number) => (d < 0 ? 0 : d >= 8 ? 1 : d < 5 ? 1.15 * (1 - (1 - d / 5) ** 3) : 1.15 - 0.15 * ((d - 5) / 3));

export const tickPops = (pops: PopObj[] | undefined, f: number) => {
  for (const p of pops ?? []) {
    const d = f - p.f, k = popScale(d);
    p.g.visible = k > 0.001 && !p.off;
    p.g.scale.setScalar(Math.max(0.001, k * p.base));
    const glow = d >= 0 ? Math.max(0, 1 - d / 12) : 0;      // bloom: the plate burns brighter than white for a moment (the bloom pass picks it up)
    for (const m of p.mats) m.color.setScalar(1 + 1.6 * glow);
  }
};

/** After the frame-fit pass: no pop may overlap a card, a held thing, a head or another pop, or leave the frame, in any camera of the shot
 *  (start, 3/4 and end of the dolly, plus a pushed-in copy for the slow push). A pop that cannot be placed slides sideways / up / down to
 *  the nearest free spot, shrinks, and as a last resort is dropped. `others` = every non-pop item (cards, held things). */
type Rect = { x0: number; x1: number; y0: number; y1: number };
export const layoutPops = (pops: PopObj[], cams: THREE.PerspectiveCamera[], others: { pos: THREE.Vector3; hw: number; hh: number }[],
                           heads: { pos: THREE.Vector3; r: number }[], act = false) => {
  if (!pops.length || !cams.length) return;
  const all: THREE.PerspectiveCamera[] = [];
  for (const c of cams) {
    all.push(c);
    if (act) continue;                                   // act shots hold one framing (no slow push): fit the plain cameras, with a little more room at the top
    const look = new THREE.Vector3(0, 0, -1).transformDirection(c.matrixWorld).multiplyScalar(6).add(c.position);
    const p = c.clone(); p.position.copy(look).lerp(c.position, 0.78); p.updateMatrixWorld(true); p.updateProjectionMatrix(); (p as THREE.PerspectiveCamera & { push?: boolean }).push = true; all.push(p);
  }
  const v = new THREE.Vector3();
  const rect = (c: THREE.PerspectiveCamera, p: THREE.Vector3, hw: number, hh: number, hz: number): Rect | null => {
    let x0 = 9, x1 = -9, y0 = 9, y1 = -9;
    for (const sx of [-1, 1]) for (const sy of [-1, 1]) for (const sz of [-1, 1]) {
      v.set(p.x + sx * hw, p.y + sy * hh, p.z + sz * hz).project(c);
      if (v.z > 1) return null;
      x0 = Math.min(x0, v.x); x1 = Math.max(x1, v.x); y0 = Math.min(y0, v.y); y1 = Math.max(y1, v.y);
    }
    return { x0, x1, y0, y1 };
  };
  const hit = (a: Rect, b: Rect, m: number) => a.x0 < b.x1 + m && a.x1 > b.x0 - m && a.y0 < b.y1 + m && a.y1 > b.y0 - m;
  const free = (pos: THREE.Vector3, hw: number, hh: number, placed: PopObj[], strict: boolean) => {
    for (const c of all) {
      const pushed = !!(c as THREE.PerspectiveCamera & { push?: boolean }).push, r = rect(c, pos, hw, hh, 0.02);
      if (!r || (pushed && !strict)) continue;               // second pass: the slow push-in copy is ignored (a last chance before the pop is dropped)
      const LX = pushed ? 0.9 : act ? 0.5 : 0.84, YT = pushed ? 0.88 : act ? 0.58 : 0.7;
      if (r.x0 < -LX || r.x1 > LX || r.y1 > YT || r.y0 < -0.7) return false;
      for (const o of others) { const q = rect(c, o.pos, o.hw, o.hh, 0.02); if (q && hit(r, q, 0.025)) return false; }
      for (const h of heads) { const q = rect(c, h.pos, h.r, h.r, h.r); if (q && hit(r, q, 0.03)) return false; }
      for (const o of placed) { const q = rect(c, o.g.position, o.hw, o.hh, 0.02); if (q && hit(r, q, 0.025)) return false; }
    }
    return true;
  };
  const placed: PopObj[] = [];
  for (const p of pops) {
    const x0 = p.g.position.x, y0 = p.g.position.y, pos = new THREE.Vector3();
    let done = false;
    for (let pass = 0; pass < 2 && !done; pass++) for (let shrink = 0; shrink < 6 && !done; shrink++) {
      const hw = p.hw * 0.85 ** shrink, hh = p.hh * 0.85 ** shrink;
      const cs: [number, number][] = [];
      for (let dx = -3; dx <= 3.001; dx += 0.2) for (let dy = -1.2; dy <= (act ? 3.2 : 1.8); dy += 0.15) cs.push([dx, dy]);
      cs.sort((a, b) => Math.hypot(a[0], a[1] * 1.3) - Math.hypot(b[0], b[1] * 1.3));
      for (const [dx, dy] of cs) {
        pos.set(x0 + dx, y0 + dy, p.g.position.z);
        if (free(pos, hw, hh, placed, pass === 0)) { p.g.position.copy(pos); p.base *= 0.85 ** shrink; p.hw = hw; p.hh = hh; done = true; break; }
      }
    }
    if (done) placed.push(p); else p.off = true;
  }
};

/** The act's own popups ("GOAL!", "CHA-CHING!": meshes with userData.popup, hidden until their moment) as blockers: their whole animated
 *  extent (scale up to 1.3 and a tilt, so 1.45x of the plane) counts, whether or not they are visible on this frame. */
export const actPopupBoxes = (root: THREE.Object3D, mine: PopObj[]): { pos: THREE.Vector3; hw: number; hh: number }[] => {
  const out: { pos: THREE.Vector3; hw: number; hh: number }[] = [];
  root.updateMatrixWorld(true);
  root.traverse((o) => {
    const m = o as THREE.Mesh;
    if (!m.isMesh || !o.userData.popup || mine.some((p) => { let a: THREE.Object3D | null = o; while (a) { if (a === p.g) return true; a = a.parent; } return false; })) return;
    const g = m.geometry as THREE.PlaneGeometry, pr = g.parameters;
    if (!pr || !pr.width) return;
    const pos = new THREE.Vector3().setFromMatrixPosition(m.matrixWorld), sc = new THREE.Vector3().setFromMatrixScale(m.matrixWorld);
    if (pos.y < 0.8) return;
    out.push({ pos, hw: (pr.width * sc.x * 1.45) / 2, hh: (pr.height * sc.y * 1.45) / 2 });
  });
  return out;
};
