// Nov 29 mention pops (Sam: "when something is mentioned it should pop up"): every name / thing a sentence says appears above
// the hero's head on its own word, with an overshoot scale-in (0 -> 1.15 -> 1 over ~8 frames) and a short bloom, and stays to the shot's end.
// Signs are plain bold text on a coloured plate (no logos); models come from the things loader. The director (pipeline/toon.py ah_pops)
// decides what pops and when (`f` = absolute frame of the word).
import * as THREE from "three";
import { drawCard, forgetCard, CardSpec } from "./cards";
import { addStand, tickStand, typedCount, Stand } from "./worldtext";
import { makeThing } from "./things3d";

export type PopSpec = { text?: string; model?: string; kind: "sign" | "model"; bg?: string; fg?: string; f: number };
type V3 = [number, number, number];
/** same shape as FitItem in Ah.tsx (the frame-fit pass nudges / shrinks items so nothing is cropped) */
type FitLike = { pos: THREE.Vector3; hw: number; hh: number; set: (k: number) => void; held?: boolean };
export type PopObj = { g: THREE.Group; mats: THREE.MeshBasicMaterial[]; f: number; base: number; hw: number; hh: number; off?: boolean; sign: boolean; stand?: Stand; /** the shot already has a sign card on its stand: this name is a flat tag, no second billboard */ noStand?: boolean; typed?: { spec: CardSpec; W: number; H: number; shown: number; mat: THREE.MeshBasicMaterial } };

const PW = 700, PH = 260;
const MIN_CARD_H = 0.105;   // min plate height as a fraction of the frame height (the sign text is then ~4% of it)

/** Build the pops of a shot above the hero's head (and above its cards). `ck` = the far-view growth the cards use. */
export const buildPops = (specs: PopSpec[] | undefined, root: THREE.Group, heroX: number, headTop: number, ck: number, fitItems: FitLike[], ceil?: number): PopObj[] => {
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
    const stand = addStand(g, w, h, undefined, ceil);   // Dec 1 world look: the name is a billboard standing in the street
    return { p, g, w, h, mats: [mat], stand, typed: { spec: { text: txt, kind: "sign" as const, bg: p.bg, fg: p.fg }, W: PW, H: ph, shown: -1, mat } };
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
    it.g.traverse((o) => { if (it.p.kind !== "sign" || o.userData.stand) return; o.renderOrder = 18; const mm = (o as THREE.Mesh).material as THREE.Material | undefined; if (mm && !Array.isArray(mm)) { mm.depthTest = true; mm.depthFunc = THREE.AlwaysDepth; mm.depthWrite = true; } });   // drawn over the set and held things
    root.add(it.g);
    const po: PopObj = { g: it.g, mats: it.mats, f: it.p.f, base: 1, hw: it.w / 2, hh: it.h / 2, sign: it.p.kind === "sign", stand: (it as { stand?: Stand }).stand, typed: (it as { typed?: PopObj["typed"] }).typed };
    out.push(po);
    fitItems.push({ pos: it.g.position, hw: it.w / 2, hh: it.h / 2, set: (k) => { po.base *= k; po.hw *= k; po.hh *= k; } });
  });
  return out;
};

/** 0 -> 1.15 in 5 frames, back to 1 in 3 more */
const popScale = (d: number) => (d < 0 ? 0 : d >= 8 ? 1 : d < 5 ? 1.15 * (1 - (1 - d / 5) ** 3) : 1.15 - 0.15 * ((d - 5) / 3));

export const tickPops = (pops: PopObj[] | undefined, f: number) => {
  // round 2: ONE text object in focus: of the name signs that are up, only the newest is drawn (the older ones yield)
  let newest: PopObj | undefined; for (const p of pops ?? []) if (p.sign && f - p.f >= 0 && !p.off && (!newest || p.f >= newest.f)) newest = p;
  for (const p of pops ?? []) {
    const d = f - p.f, k = popScale(d);
    p.g.visible = k > 0.001 && !p.off && (!p.sign || !newest || p === newest);
    p.g.scale.setScalar(Math.max(0.001, k * p.base));
    const glow = d >= 0 ? Math.max(0, 1 - d / 12) : 0;      // bloom: the plate burns brighter than white for a moment (the bloom pass picks it up)
    for (const m of p.mats) m.color.setScalar(1 + 1.6 * glow);
    if (p.typed && p.g.visible) {   // the sign writes itself letter by letter on its word
      const T = p.typed, full = T.spec.text.replace(/\n/g, "").length, sh = typedCount(full, f, p.f);
      if (sh !== T.shown) {
        if (T.shown > 0 && T.shown < full) forgetCard({ ...T.spec, shown: T.shown }, T.W, T.H);
        T.mat.map = drawCard(sh >= full ? T.spec : { ...T.spec, shown: sh }, T.W, T.H); T.mat.needsUpdate = true; T.shown = sh;
      }
    }
    if (p.stand) { tickStand(p.stand, p.g, p.base); if (p.noStand) p.stand.g.visible = false; }
  }
};

/** After the frame-fit pass: no pop may overlap a card, a held thing, a head or another pop, or leave the frame, in any camera of the shot
 *  (start, 3/4 and end of the dolly, plus a pushed-in copy for the slow push). A pop that cannot be placed slides sideways / up / down to
 *  the nearest free spot and shrinks. A NAME is never dropped (Round 4): if it still has no free spot it becomes a second sign beside the
 *  shot's first sign card (same height, both shrunk until the row fits); only models and act-shot names without a sign card are dropped. */
type Rect = { x0: number; x1: number; y0: number; y1: number };
type Box = { pos: THREE.Vector3; hw: number; hh: number; set?: (k: number) => void; hide?: boolean };
const _v = new THREE.Vector3();
const rectOf = (c: THREE.PerspectiveCamera, p: THREE.Vector3, hw: number, hh: number, hz: number): Rect | null => {
  let x0 = 9, x1 = -9, y0 = 9, y1 = -9;
  for (const sx of [-1, 1]) for (const sy of [-1, 1]) for (const sz of [-1, 1]) {
    _v.set(p.x + sx * hw, p.y + sy * hh, p.z + sz * hz).project(c);
    if (_v.z > 1) return null;
    x0 = Math.min(x0, _v.x); x1 = Math.max(x1, _v.x); y0 = Math.min(y0, _v.y); y1 = Math.max(y1, _v.y);
  }
  return { x0, x1, y0, y1 };
};
const hitR = (a: Rect, b: Rect, m: number) => a.x0 < b.x1 + m && a.x1 > b.x0 - m && a.y0 < b.y1 + m && a.y1 > b.y0 - m;
const camsWithPush = (cams: THREE.PerspectiveCamera[], act: boolean) => {
  const all: { c: THREE.PerspectiveCamera; push: boolean }[] = [];
  for (const c of cams) {
    all.push({ c, push: false });
    if (act) continue;                                   // act shots hold one framing (no slow push)
    const look = new THREE.Vector3(0, 0, -1).transformDirection(c.matrixWorld).multiplyScalar(6).add(c.position);
    const p = c.clone(); p.position.copy(look).lerp(c.position, 0.78); p.updateMatrixWorld(true); p.updateProjectionMatrix(); all.push({ c: p, push: true });
  }
  return all;
};
type Probe = (pos: THREE.Vector3, hw: number, hh: number, blockers: { pos: THREE.Vector3; hw: number; hh: number; r?: number }[], strict: boolean, loose?: boolean | "row") => boolean;
const makeProbe = (cams: THREE.PerspectiveCamera[], act: boolean, floor = -0.7): Probe => {
  const all = camsWithPush(cams, act);
  return (pos, hw, hh, blockers, strict, loose) => {
    for (const { c, push } of all) {
      const r = rectOf(c, pos, hw, hh, 0.02);
      if (!r || (push && !strict)) continue;
      const LX = push ? 0.9 : act ? (loose === "row" ? 0.96 : loose ? 0.6 : 0.5) : loose === "row" ? 0.8 : 0.84, YT = push ? 0.88 : act ? (loose ? 0.92 : 0.58) : 0.7;
      if (r.x0 < -LX || r.x1 > LX || r.y1 > YT || r.y0 < floor) return false;
      for (const o of blockers) { const q = o.r ? rectOf(c, o.pos, o.r, o.r, o.r) : rectOf(c, o.pos, o.hw, o.hh, 0.02); if (q && hitR(r, q, o.r ? 0.03 : 0.025)) return false; }
    }
    return true;
  };
};
const heads2 = (heads: { pos: THREE.Vector3; r: number }[]) => heads.map((h) => ({ pos: h.pos, hw: h.r, hh: h.r, r: h.r }));
const spiral = (dy0: number, dy1: number, sx = 0.2) => {
  const cs: [number, number][] = [];
  for (let dx = -3; dx <= 3.001; dx += sx) for (let dy = dy0; dy <= dy1; dy += 0.15) cs.push([dx, dy]);
  return cs.sort((a, b) => Math.hypot(a[0], a[1] * 1.3) - Math.hypot(b[0], b[1] * 1.3));
};

export const layoutPops = (pops: PopObj[], cams: THREE.PerspectiveCamera[], others: Box[], heads: { pos: THREE.Vector3; r: number }[], act = false, anchor?: Box) => {
  if (!pops.length || !cams.length) return;
  const free = makeProbe(cams, act), hb = heads2(heads), placed: PopObj[] = [];
  let fallbacks = 0;
  const asB = (ps: PopObj[]): Box[] => ps.map((o) => ({ pos: o.g.position, hw: o.hw, hh: o.hh }));
  for (const p of pops) {
    const x0 = p.g.position.x, y0 = p.g.position.y, pos = new THREE.Vector3();
    let done = false;
    const cs = spiral(-1.2, act ? 3.2 : 1.8);
    for (let pass = 0; pass < 2 && !done; pass++) for (let shrink = 0; shrink < 6 && !done; shrink++) {
      const hw = p.hw * 0.85 ** shrink, hh = p.hh * 0.85 ** shrink;
      for (const [dx, dy] of cs) {
        pos.set(x0 + dx, y0 + dy, p.g.position.z);
        if (free(pos, hw, hh, [...others, ...hb, ...asB(placed)], pass === 0)) { p.g.position.copy(pos); p.base *= 0.85 ** shrink; p.hw = hw; p.hh = hh; done = true; break; }
      }
    }
    if (!done && p.sign && anchor) {      // a name next to the first sign: same height, both as big as the row allows (up to ~80% of the frame width in the widest camera), shrunk only when it truly does not fit; else a second row
      const asp = p.hw / p.hh, ax = anchor.pos.x, ay0 = anchor.pos.y, az = anchor.pos.z, gap = 0.06, cardsOnly = others.filter((o) => o !== anchor);
      const tries: [number, number, boolean][] = [[0, 0.45, false], [0, 0, false], [0, -0.45, false], [1, 0, false], [0, 0, true], [1, 0, true]];   // [pass, dy, stacked]
      for (const [pass, dy, stacked] of tries) for (let i = 0; i < 14 && !done; i++) {
        const sc = 0.92 ** i, ahw = anchor.hw * sc, ahh = anchor.hh * sc, phh = ahh * 0.9, phw = Math.min(phh * asp, anchor.hw * sc * 1.6), ay = ay0 + dy;
        const bl = pass === 0 ? [...hb, ...cardsOnly, ...asB(placed)] : [...hb, ...asB(placed)];
        let aPos: THREE.Vector3, cands: THREE.Vector3[];
        if (stacked) {        // two rows: the name above (then below) the first sign, both centred
          if (fallbacks) continue;
          aPos = new THREE.Vector3(ax, ay0, az); cands = [1, -1].map((sd) => new THREE.Vector3(ax, ay0 + sd * (ahh + phh + gap), az + 0.01));
        } else {
          const total = 2 * ahw + gap + 2 * phw;
          aPos = new THREE.Vector3(fallbacks ? ax : ax - total / 2 + ahw, fallbacks ? anchor.pos.y : ay, az);
          cands = fallbacks ? [1, -1].map((sd) => new THREE.Vector3(ax + sd * (ahw + gap + phw), aPos.y, az + 0.01)) : [new THREE.Vector3(ax + total / 2 - phw, ay, az + 0.01)];
        }
        for (const c of cands) {
          if ((fallbacks || free(aPos, ahw, ahh, bl, false, "row")) && free(c, phw, phh, bl, false, "row")) {
            anchor.set?.(sc); anchor.hw *= sc; anchor.hh *= sc; anchor.pos.copy(aPos); fallbacks++;
            const k = phw / p.hw; p.g.position.copy(c); p.base *= k; p.hw = phw; p.hh = phh; done = true; break;
          }
        }
      }
    }
    if (!done && p.sign && !act) {         // last resort for a name: anywhere in frame that is not a face (it may overlap a card, never dropped)
      for (let shrink = 0; shrink < 8 && !done; shrink++) {
        const hw = p.hw * 0.85 ** shrink, hh = p.hh * 0.85 ** shrink;
        for (const [dx, dy] of cs) { pos.set(x0 + dx, y0 + dy, p.g.position.z); if (free(pos, hw, hh, [...hb, ...asB(placed)], false)) { p.g.position.copy(pos); p.base *= 0.85 ** shrink; p.hw = hw; p.hh = hh; done = true; break; } }
      }
    }
    if (!done) {                           // Dec 1 world look round 1: every named thing shows up. Act shots dropped most pops (the tight act framing left no free spot): retry with the loose act frame, ignoring cards / held things (never faces, never other pops), shrinking further
      const cs2 = spiral(-2.4, act ? 4.2 : 2.6, 0.25);
      for (const loose of [true, "row" as const]) for (let shrink = 0; shrink < 10 && !done; shrink++) {
        const hw = p.hw * 0.86 ** shrink, hh = p.hh * 0.86 ** shrink;
        for (const [dx, dy] of cs2) {
          pos.set(x0 + dx, y0 + dy, p.g.position.z);
          if (free(pos, hw, hh, [...hb, ...asB(placed)], false, loose)) { p.g.position.copy(pos); p.base *= 0.86 ** shrink; p.hw = hw; p.hh = hh; done = true; break; }
        }
      }
    }
    if (done) placed.push(p); else p.off = true;
  }
};

/** Cards / brand signs are drawn on top of the set (depthTest off), so they must never sit on a face, a held thing or the act's raised trophy:
 *  a card that overlaps one slides up / sideways to the nearest free spot (it stays put when it is already free). */
export const CARD_FLOOR = -0.1;   // Dec 1 (192 "$113 MILLION" under the caption): cards / signs stay above NDC y -0.1 (px ~1056); the caption owns the lower band (render.py _face_aware_y: bands 1265 / 1600 when a shot has cards)
export const layoutCards = (cards: Box[], cams: THREE.PerspectiveCamera[], blockers: Box[], heads: { pos: THREE.Vector3; r: number }[], act = false) => {
  if (!cards.length || !cams.length) return;
  const free = makeProbe(cams, act, CARD_FLOOR), hb = heads2(heads), pos = new THREE.Vector3();
  const bl: Box[] = [...blockers], SK = act ? 0.95 : 0.85;
  // Nov 29 minimum readable size: in a far view (wide / ws, an act's wide framing) a sign must stay readable on a phone: its plate is
  // at least MIN_H of the frame height in the farthest camera of the shot (text then ~4% of the frame). Scaled up, never shrunk below this.
  const nonPush = cams.filter((_, i) => i >= 0);
  const hNdc = (cd: Box, hh: number) => { let m = 9; for (const c of nonPush) { const r = rectOf(c, cd.pos, 0, hh, 0); if (r) m = Math.min(m, (r.y1 - r.y0) / 2); } return m; };
  for (const cd of cards) {
    const h0 = hNdc(cd, cd.hh);
    if (h0 < MIN_CARD_H && h0 > 0.005) { const k = Math.min(2.4, MIN_CARD_H / h0); cd.set?.(k); cd.hw *= k; cd.hh *= k; }
  }
  for (const cd of cards) {
    const here = [...bl, ...hb];
    if (free(cd.pos, cd.hw, cd.hh, here, false, act)) { bl.push(cd); continue; }
    const base = cd.pos.clone();
    let moved = false;
    for (let shrink = 0; shrink < 12 && !moved; shrink++) for (const loose of act ? [false, true, "row" as const] : [false]) {      // act shots: the tight act framing first, then a looser one (the act dolly pulls back for the head); then a smaller card
      const hw = cd.hw * SK ** shrink, hh = cd.hh * SK ** shrink;
      if (shrink && hNdc(cd, hh) < MIN_CARD_H * 0.84) break;           // never shrink a card below the readable size
      for (const [dx, dy] of spiral(act ? -3.6 : -0.4, act ? 2.8 : 1.6, act ? 0.07 : 0.2)) {
        pos.set(base.x + dx, base.y + dy, base.z);
        if (free(pos, hw, hh, [...here], false, loose)) { cd.pos.copy(pos); if (shrink) { cd.set?.(SK ** shrink); cd.hw = hw; cd.hh = hh; } moved = true; break; }
      }
      if (moved) break;
    }
    if (!moved && heads.length) {   // Dec 1 R1: nothing nearby was free (the card used to stay at its spot, often half out of frame): try straight above the hero's head, shrinking, with the loosest frame
      const h0 = heads[0], hw0 = cd.hw, hh0 = cd.hh;
      for (let shrink = 0; shrink < 8 && !moved; shrink++) {
        const hw = hw0 * 0.88 ** shrink, hh = hh0 * 0.88 ** shrink;
        if (shrink && hNdc(cd, hh) < MIN_CARD_H * 0.7) break;
        for (const dy of [0.2, 0.5, 0.8, 1.1, 1.5, 2.0]) for (const dxx of [0, -0.5, 0.5]) {
          pos.set(h0.pos.x + dxx, h0.pos.y + h0.r + hh + dy, cd.pos.z);
          if (free(pos, hw, hh, [...bl.slice(blockers.length), ...hb], false, "row")) { cd.pos.copy(pos); if (shrink) { cd.set?.(0.88 ** shrink); cd.hw = hw; cd.hh = hh; } moved = true; break; }
        }
      }
    }
    if (!moved) {   // Dec 4 (Nintendo: 6 cards missing): card placement wins over everything but faces. Nothing free among the props: let the card sit over a prop / the shelf, only the faces stay clear
      for (let shrink = 0; shrink < 10 && !moved; shrink++) {
        const hw = cd.hw * 0.93 ** shrink, hh = cd.hh * 0.93 ** shrink; if (shrink && hNdc(cd, hh) < MIN_CARD_H * 0.7) break;
        for (const [dx, dy] of spiral(act ? -3.6 : -0.4, act ? 3.2 : 1.6, 0.07)) { pos.set(base.x + dx, base.y + dy, base.z); if (free(pos, hw, hh, [...hb], false, "row")) { cd.pos.copy(pos); if (shrink) { cd.set?.(0.93 ** shrink); cd.hw = hw; cd.hh = hh; } moved = true; break; } }
      }
    }
    if (!moved && !free(cd.pos, cd.hw, cd.hh, hb, false, act ? "row" : false)) cd.hide = true;   // Dec 1 R1: no free spot that clears the face (a close-up fills the frame): the card is not drawn on this piece (faces are never covered; it showed in the piece before)
    bl.push(cd);
  }
};

/** The act's own popups ("GOAL!", "CHA-CHING!": meshes with userData.popup, hidden until their moment) as blockers: their whole animated
 *  extent (scale up to 1.3 and a tilt, so 1.45x of the plane) counts, whether or not they are visible on this frame. */
export const actPopupBoxes = (root: THREE.Object3D, mine: PopObj[], ext = 1.45): { pos: THREE.Vector3; hw: number; hh: number }[] => {
  const out: { pos: THREE.Vector3; hw: number; hh: number }[] = [];
  root.updateMatrixWorld(true);
  root.traverse((o) => {
    const m = o as THREE.Mesh;
    if (!m.isMesh || !o.userData.popup || mine.some((p) => { let a: THREE.Object3D | null = o; while (a) { if (a === p.g) return true; a = a.parent; } return false; })) return;
    const g = m.geometry as THREE.PlaneGeometry, pr = g.parameters;
    if (!pr || !pr.width) return;
    const pos = new THREE.Vector3().setFromMatrixPosition(m.matrixWorld), sc = new THREE.Vector3().setFromMatrixScale(m.matrixWorld);
    if (pos.y < 0.8) return;
    out.push({ pos, hw: (pr.width * sc.x * ext) / 2, hh: (pr.height * sc.y * ext) / 2 });
  });
  return out;
};
