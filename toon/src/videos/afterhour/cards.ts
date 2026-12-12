// Afterhour look: text pictures in the world (date signs, money screens, flip calendars, headlines, tombstones).
import * as THREE from "three";
import { canvasTex } from "./common";

export type CardSpec = { text: string; kind?: "sign" | "screen" | "paper" | "flip" | "tomb" | "white"; sub?: string; bg?: string; fg?: string; xl?: boolean /* Dec 12 (L36): the card_small autofix: the main text goes on two lines and gets most of the plate height */; shown?: number /* Dec 1: sign writes itself, this many letters so far (layout uses the full text) */ };
const CACHE = new Map<string, THREE.Texture>();
export const CARD_TEXT_MIN = 0.0605;      // the card's biggest text is at least this share of the frame height (the card_small gate fails below 0.06)
const CAPS = new Map<string, number>();
/** Dec 7 (Sam, Taylor: "149 SHOWS" was ~3% of the frame): "149 SHOWS" / "$2 BILLION" draw as a big NUMBER over a smaller word, so the number can be read on a phone */
export const splitNum = (text: string): [string, string] | null => { const m = /^([$€£]?\d[\d.,]*[%kKmMbB]?)\s+([^\d\n]+)$/.exec(text.trim()); return m ? [m[1], m[2].trim()] : null; };
/** cap height of the biggest text line as a fraction of the plate height (the card_small gate multiplies it by the plate's share of the frame) */
export const cardTextFrac = (C: CardSpec, W: number, H: number): number => { drawCard(C, W, H); return CAPS.get(JSON.stringify([C, W, H])) ?? 0.2; };

export const drawCard = (C: CardSpec, W: number, H: number) => {
  const key = JSON.stringify([C, W, H]);
  const hit = CACHE.get(key); if (hit) return hit;
  let cap = 0;
  const t = canvasTex(W, H, (g) => {
    const kind = C.kind ?? "sign";
    const rr = (x0: number, y0: number, x1: number, y1: number, r: number) => { g.beginPath(); g.moveTo(x0 + r, y0); g.arcTo(x1, y0, x1, y1, r); g.arcTo(x1, y1, x0, y1, r); g.arcTo(x0, y1, x0, y0, r); g.arcTo(x0, y0, x1, y0, r); g.closePath(); };
    const fit = (s: string, maxW: number, size: number, font = '900 SIZEpx "Arial Black", Arial, sans-serif') => {
      g.font = font.replace("SIZE", String(size)); const w = g.measureText(s).width;
      if (w > maxW) { size = (size * maxW) / w; g.font = font.replace("SIZE", String(size)); } cap = Math.max(cap, size * 0.72 / H); return size; };
    const lines = C.text.split("\n");
    // Dec 11 (oprah 8, cloud 48717244822: "NUMBER 1 IN CHICAGO" on ONE line was 2.9% of the frame height, the plate cannot get wider than the frame): a long plain sign / screen text (no figure, no label) breaks into two balanced lines, so the letters are about twice as tall
    if ((kind === "sign" || kind === "screen") && lines.length === 1 && !C.sub && !splitNum(lines[0]) && lines[0].length >= 13) {
      const ws = lines[0].split(" "); let bi = -1, bm = 1e9;
      for (let i = 1; i < ws.length; i++) { const m = Math.max(ws.slice(0, i).join(" ").length, ws.slice(i).join(" ").length); if (m < bm) { bm = m; bi = i; } }
      if (bi > 0) lines.splice(0, 1, ws.slice(0, bi).join(" "), ws.slice(bi).join(" "));
    }
    g.textAlign = "center"; g.textBaseline = "middle"; g.lineJoin = "round";
    const ink = (lw: number) => { g.lineWidth = lw; g.strokeStyle = "#141018"; g.stroke(); };
    if (kind === "sign") {
      // Dec 1 world look: a painted billboard / board face (inner rim, corner bolts), letters written one by one when `shown` is set
      rr(14, 14, W - 14, H - 14, 36); g.fillStyle = C.bg ?? "#111316"; g.fill(); ink(18);
      rr(34, 34, W - 34, H - 34, 26); g.strokeStyle = "rgba(255,255,255,0.22)"; g.lineWidth = 5; g.stroke();
      g.fillStyle = "rgba(255,255,255,0.35)"; for (const [bx, by] of [[52, 52], [W - 52, 52], [52, H - 52], [W - 52, H - 52]]) { g.beginPath(); g.arc(bx, by, 7, 0, Math.PI * 2); g.fill(); }
      const sgn = lines.length === 1 && !C.sub ? splitNum(lines[0]) : null; if (sgn) { lines.length = 0; lines.push(sgn[0], sgn[1]); }
      // Dec 12 (L36, osaka 10 / 17, kelly 10: the overlay plate never gets wider than 92-98% of the frame, so growing the plate (card.w) changed nothing; the letters are fixed by the characters of the MAIN line): a long main line with a label breaks into two short lines that get the plate height, the label stays one small line
      let mainN = lines.length;
      if (C.sub && lines.length === 1) {
        const sn0 = splitNum(lines[0]), ws0 = lines[0].split(" ");
        if (sn0) { lines.length = 0; lines.push(sn0[0], sn0[1]); mainN = 2; }
        else if (ws0.length > 1 && lines[0].length >= 7) {
          let bi0 = -1, bm0 = 1e9; for (let i = 1; i < ws0.length; i++) { const m = Math.max(ws0.slice(0, i).join(" ").length, ws0.slice(i).join(" ").length); if (m < bm0) { bm0 = m; bi0 = i; } }
          lines.splice(0, 1, ws0.slice(0, bi0).join(" "), ws0.slice(bi0).join(" ")); mainN = 2;
        } else mainN = 1;
        const sw = C.sub.split(" ");      // Dec 12 (L34, osaka 10 / 17: a 12-17 character sub line is width-limited to 5.3-6.0% of the frame height (< 6%, card_small)): a long sub breaks into two balanced short lines (letters ~40% taller), the figure line keeps its size
        let bi = -1, bm = 1e9; if (C.sub.length >= 10 && mainN === 1) for (let i = 1; i < sw.length; i++) { const m = Math.max(sw.slice(0, i).join(" ").length, sw.slice(i).join(" ").length); if (m < bm) { bm = m; bi = i; } }
        if (bi > 0) lines.push(sw.slice(0, bi).join(" "), sw.slice(bi).join(" ")); else lines.push(C.sub);
      }
      const wts = lines.map((_, i) => (i < mainN ? (mainN === 1 ? 1.7 : 1.3) * (C.xl ? 1.15 : 1) : 0.7)), wsum = wts.reduce((a, b) => a + b, 0), avail = H - 140;
      let left = C.shown === undefined ? 1e9 : C.shown, yy = 70;
      lines.forEach((ln, i) => {
        const slot = (avail * wts[i]) / wsum, fs = fit(ln, W - 120, slot * (i < mainN ? 0.84 : 0.8)), full = g.measureText(ln).width, x0 = W / 2 - full / 2, cy = yy + slot / 2; yy += slot;
        const part = ln.slice(0, Math.max(0, Math.min(ln.length, Math.floor(left)))); left -= ln.length + 1;
        g.fillStyle = C.fg ?? "#b8f12a"; g.shadowColor = C.fg ?? "#b8f12a"; g.shadowBlur = 18; g.textAlign = "left";
        g.fillText(part, x0, cy);
        if (C.shown !== undefined && part.length > 0 && part.length < ln.length) g.fillRect(x0 + g.measureText(part).width + 6, cy - fs * 0.4, 9, fs * 0.8);   // pen caret while it writes
        g.textAlign = "center"; g.shadowBlur = 0;
      });
    } else if (kind === "screen") {
      rr(14, 14, W - 14, H - 14, 50); g.fillStyle = "#d9d6cf"; g.fill(); ink(18);
      rr(70, 70, W - 70, H - 70, 24); g.fillStyle = C.bg ?? "#0c1a12"; g.fill(); ink(10);
      if (C.sub) { fit(C.sub, W - 240, 86, '800 SIZEpx Arial, sans-serif'); g.fillStyle = "#cfe8d8"; g.fillText(C.sub, W / 2, 150); }      // (Dec 12 L34, kelly 10 card_small 5.3%: the label line may be 86 px, was 64)
      const sn = lines.length === 1 ? splitNum(lines[0]) : null;
      if (sn) {      // number slot ~60% of the plate, the word under it
        const y0 = C.sub ? 190 : 100, hN = C.sub ? 290 : 340, hW = C.sub ? 130 : 170;
        fit(sn[0], W - 220, hN * 0.9); g.fillStyle = C.fg ?? "#3ee07a"; g.fillText(sn[0], W / 2, y0 + hN / 2);
        fit(sn[1], W - 220, hW * 0.8); g.fillText(sn[1], W / 2, y0 + hN + hW / 2);
      } else {
      // Dec 12 (L36, kelly 10 "ALMOST 400" + label = 5.3%): a long single main line with a label breaks into two short lines (each ~40% taller)
      if (C.sub && lines.length === 1 && lines[0].includes(" ") && lines[0].length >= 7) {
        const ws0 = lines[0].split(" "); let bi0 = -1, bm0 = 1e9; for (let i = 1; i < ws0.length; i++) { const m = Math.max(ws0.slice(0, i).join(" ").length, ws0.slice(i).join(" ").length); if (m < bm0) { bm0 = m; bi0 = i; } }
        if (bi0 > 0) lines.splice(0, 1, ws0.slice(0, bi0).join(" "), ws0.slice(bi0).join(" "));
      }
      const sz = (H - (C.sub ? 280 : 220)) / lines.length;
      lines.forEach((ln, i) => { fit(ln, W - 200, sz * (lines.length > 1 && C.sub ? 0.88 : 0.8)); g.fillStyle = C.fg ?? "#3ee07a"; g.fillText(ln, W / 2, (C.sub ? 220 : 110) + sz * (i + 0.5)); }); }
    } else if (kind === "flip") {
      rr(14, 14, W - 14, H - 14, 30); g.fillStyle = "#ffffff"; g.fill(); ink(16);
      g.save(); rr(14, 14, W - 14, 200, 30); g.clip(); g.fillStyle = C.bg ?? "#e0343a"; g.fillRect(0, 0, W, 200); g.restore();
      if (C.sub) { fit(C.sub, W - 160, 110); g.fillStyle = "#ffffff"; g.fillText(C.sub, W / 2, 110); }
      fit(lines[0], W - 140, 360); g.fillStyle = C.fg ?? "#151515"; g.fillText(lines[0], W / 2, 200 + (H - 200) / 2);
    } else if (kind === "paper") {
      g.fillStyle = "#f4f2ec"; g.fillRect(10, 10, W - 20, H - 20); g.strokeStyle = "#141018"; g.lineWidth = 12; g.strokeRect(10, 10, W - 20, H - 20);
      const mast = C.sub ?? "The Daily News"; fit(mast, W - 140, 96, '700 SIZEpx Georgia, "Times New Roman", serif'); g.fillStyle = "#1a1a1a"; g.fillText(mast, W / 2, 110);
      g.fillRect(60, 180, W - 120, 8);
      lines.forEach((ln, i) => { fit(ln, W - 140, 110, '800 SIZEpx Georgia, serif'); g.fillText(ln, W / 2, 280 + i * 120); });
      g.fillStyle = "#a9c6cc"; g.fillRect(90, 560, 420, 330);
      g.fillStyle = "#9a9a9a"; for (let i = 0; i < 14; i++) g.fillRect(540, 570 + i * 24, W - 640, 9); for (let i = 0; i < 12; i++) g.fillRect(90, 930 + i * 28, W - 180, 9);
    } else if (kind === "tomb") {
      g.beginPath(); g.moveTo(140, H - 20); g.lineTo(140, 380); g.arc(W / 2, 380, W / 2 - 140, Math.PI, 0); g.lineTo(W - 140, H - 20); g.closePath();
      g.fillStyle = "#b9b2d6"; g.fill(); ink(18);
      lines.forEach((ln, i) => { fit(ln, W - 360, i ? 90 : 170); g.fillStyle = "#3b3560"; g.fillText(ln, W / 2, 560 + i * 170); });
    } else {
      rr(14, 14, W - 14, H - 14, 30); g.fillStyle = C.bg ?? "#ffffff"; g.fill(); ink(16);
      if (C.sub) { fit(C.sub, W - 160, 80, '800 SIZEpx Arial, sans-serif'); g.fillStyle = "#555"; g.fillText(C.sub, W / 2, 120); }
      const sz = (H - (C.sub ? 260 : 160)) / lines.length;
      lines.forEach((ln, i) => { fit(ln, W - 140, sz * 0.8); g.fillStyle = C.fg ?? "#e0343a"; g.fillText(ln, W / 2, (C.sub ? 190 : 80) + sz * (i + 0.5)); });
    }
  });
  CACHE.set(key, t); CAPS.set(key, cap || 0.2);
  return t;
};

// Nov 29 edit style: a counting number card draws a new texture every few frames; the one it leaves is freed
export const forgetCard = (C: CardSpec, W: number, H: number) => { const k = JSON.stringify([C, W, H]); CACHE.get(k)?.dispose(); CACHE.delete(k); CAPS.delete(k); };
