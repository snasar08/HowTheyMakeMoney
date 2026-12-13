// Dec 7 WORLD caption: the number of a line is a 2D OVERLAY drawn by the browser on top of the whole 3D canvas (like BUILD's overlay cards and the POV pill),
// never a plane inside the scene (a brick flying past used to cover "1.5 MI-LION"). The layout is ONE pure function shared by the overlay and by the render
// probe (probe.ts -> pipeline/quality_gates.py: caption_small needs the real cap height, caption_occluded the real rectangle).
import React from "react";
import { useCurrentFrame } from "remotion";

export const CAP_FONT = '"Arial Black", Arial, sans-serif';
export const CAP_W = 1080, CAP_H = 1920, CAP_TOP = 70, CAP_PAD_X = 40, CAP_PAD_Y = 22;
/** the cap height of the caption's letters as a fraction of the frame height (the gate floor is 6%) */
export const CAP_TARGET = 0.066, CAP_FLOOR = 0.062;
const CAP_RATIO = 0.716;        // cap height / font size of Arial Black
const MAX_W = 960;

export type CapLayout = { lines: string[]; fs: number; /** cap height / frame height */ capH: number; /** pill in px */ box: { x: number; y: number; w: number; h: number }; /** pill in NDC [x0, y0, x1, y1] (y up) */ rect: [number, number, number, number] };
const CACHE = new Map<string, CapLayout>();
let ctx2: CanvasRenderingContext2D | null = null;
const width = (s: string, fs: number) => { ctx2 ??= document.createElement("canvas").getContext("2d")!; ctx2.font = `900 ${fs}px ${CAP_FONT}`; return ctx2.measureText(s).width; };

export const capLayout = (text: string): CapLayout => {
  const hit = CACHE.get(text); if (hit) return hit;
  const fs0 = (CAP_TARGET * CAP_H) / CAP_RATIO, fsMin = (CAP_FLOOR * CAP_H) / CAP_RATIO, wd = text.split(" ");
  const bestSplit = (n: number, f: number): { lines: string[]; m: number } => {      // the n-line break of the words with the narrowest widest line
    let best = { lines: [text], m: width(text, f) };
    if (n <= 1) return best;
    best = { lines: [text], m: 1e9 };
    const rec = (from: number, left: number, acc: string[]) => {
      if (left === 1) { const l = [...acc, wd.slice(from).join(" ")], m = Math.max(...l.map((x) => width(x, f))); if (m < best.m) best = { lines: l, m }; return; }
      for (let k = from + 1; k <= wd.length - left + 1; k++) rec(k, left - 1, [...acc, wd.slice(from, k).join(" ")]);
    };
    rec(0, Math.min(n, wd.length), []);
    return best;
  };
  let fs = fs0, lines = [text];
  const nMax = Math.min(4, wd.length);
  let done = false;
  for (let n = 1; n <= nMax && !done; n++) { const b = bestSplit(n, fs0); if (b.m <= MAX_W) { lines = b.lines; done = true; } }      // fewest lines that fit at the target size (labels like "ABOUT 290,000 KM" are 3 short lines, never a pill wider than the frame)
  if (!done) {      // too wide at the target size even in nMax lines: the 2-line break at the floor size when it fits, else the most lines at the floor size
    for (let n = 1; n <= nMax && !done; n++) { const b = bestSplit(n, fsMin); if (b.m <= MAX_W) { lines = b.lines; fs = fsMin; done = true; } }
    if (!done) { const b = bestSplit(nMax, fsMin); lines = b.lines; fs = fsMin; }
  }
  const widest = Math.max(...lines.map((l) => width(l, fs)));
  if (widest > MAX_W) fs = (fs * MAX_W) / widest;       // one unbreakable word wider than the frame: shrink it to fit (a small caption is a smaller fail than a label off the screen)
  const w2 = Math.max(...lines.map((l) => width(l, fs))), lh = fs * 1.12, bw2 = w2 + 2 * CAP_PAD_X, bh = lh * lines.length + 2 * CAP_PAD_Y;
  const x = (CAP_W - bw2) / 2, y = CAP_TOP;
  const out: CapLayout = { lines, fs, capH: (fs * CAP_RATIO) / CAP_H, box: { x, y, w: bw2, h: bh }, rect: [(2 * x) / CAP_W - 1, 1 - (2 * (y + bh)) / CAP_H, (2 * (x + bw2)) / CAP_W - 1, 1 - (2 * y) / CAP_H] };
  CACHE.set(text, out);
  return out;
};

const popK = (x: number) => (x <= 0 ? 0 : x >= 1 ? 1 : 1 + 2.2 * (x - 1) ** 3 + 1.2 * (x - 1) ** 2);
export type CapLine = { a: number; n: number; label: string };

/** the active line's caption (one at a time); `lines` = every line of the world with its first frame */
export const WorldCaption: React.FC<{ lines: CapLine[] }> = ({ lines }) => {
  const f = useCurrentFrame();
  let cur = -1; lines.forEach((l, i) => { if (f >= l.a - 2) cur = i; });
  const ln = cur >= 0 ? lines[cur] : undefined;
  if (!ln || !ln.label) return null;
  const lay = capLayout(ln.label), k = popK((f - ln.a) / 9), sc = Math.max(0.001, k);
  return (
    <div style={{ position: "absolute", inset: 0, pointerEvents: "none", fontFamily: CAP_FONT }}>
      <div style={{ position: "absolute", left: lay.box.x, top: lay.box.y, width: lay.box.w, height: lay.box.h, boxSizing: "border-box", transform: `scale(${sc})`, transformOrigin: "50% 0%", opacity: Math.min(1, Math.max(0, (f - ln.a + 2) / 3)),
        background: "rgba(14,12,26,0.72)", border: "6px solid #ffd23f", borderRadius: 40, boxShadow: "0 8px 0 rgba(10,8,18,0.8)", display: "flex", flexDirection: "column", alignItems: "center", justifyContent: "center", padding: `${CAP_PAD_Y}px ${CAP_PAD_X}px` }}>
        {lay.lines.map((t, i) => <div key={i} style={{ fontSize: lay.fs, lineHeight: 1.12, fontWeight: 900, color: "#ffd23f", whiteSpace: "nowrap", WebkitTextStroke: "3px #0b0b10", paintOrder: "stroke fill", letterSpacing: 1 }}>{t}</div>)}
      </div>
    </div>
  );
};
