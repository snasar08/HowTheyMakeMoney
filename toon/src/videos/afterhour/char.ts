// Afterhour look: cel-shaded 3D cartoon character (see SPEC.md "char.ts contract").
import * as THREE from "three";
import { toonMat, metalMat, glowMat, outline, canvasTex } from "./common";

export type Expr = "smile" | "grin" | "smug" | "laugh" | "shock" | "sad" | "angry" | "wink" | "neutral" | "scream"
  | "bite" | "chew_a" | "chew_b" | "gulp" | "yum" | "sip" | "effort" | "shout" | "focus";
export type Look = { body: string; legs?: string; skin?: string; hat?: "none" | "crown" | "hardhat" | "fedora" | "cap" | "hair";
  hatColor?: string; hatText?: string; hair?: string; glasses?: "none" | "round" | "shades"; tie?: string; text?: string; halo?: boolean;
  /** colour of a shirt / collar showing at the neck */ shirt?: string;
  /** override the jacket colour used when `body` is near black (default #2f2f3a) */ jacket?: string;
  /** 1 = normal; 1.3 = very tall (longer legs, torso and arms; the head stays the same size) */ height?: number;
  /** "jacket" (default), "jersey" (basketball tank top + shorts, `text` = big number, `trim` colour) or "leather" (black leather jacket) */ outfit?: "jacket" | "jersey" | "leather" | "baseball" | "football";
  /** jersey trim colour at the neck, arm holes, hem, shorts stripe, socks and number (default white) */ trim?: string;
  /** facial hair on the round head: "goatee" (chin patch + thin moustache), "full" (band along the jaw and chin) or "stubble" (faint shadow on the chin) */ beard?: "goatee" | "full" | "stubble"; /** beard colour (default near-black brown) */ beardCol?: string };
export type Pose = "stand" | "sit" | "cheer" | "wave" | "point" | "walk" | "dig" | "shrug"
  | "jump" | "dunk" | "run" | "dribble" | "shoot" | "throw" | "type" | "play_pad" | "eat" | "talk" | "phone" | "count" | "dance" | "fistpump" | "fall" | "facepalm" | "think" | "sleep" | "carry" | "walk_point" | "walk_pointl" | "walk_up" | "pickup" | "place";
export const POSES: Pose[] = ["stand", "sit", "cheer", "wave", "point", "walk", "dig", "shrug",
  "jump", "dunk", "run", "dribble", "shoot", "throw", "type", "play_pad", "eat", "talk", "phone", "count", "dance", "fistpump", "fall", "facepalm", "think", "sleep", "carry", "walk_point", "walk_pointl", "walk_up", "pickup", "place"];
export type Char = { root: THREE.Group; /** head centre height above the root when standing (1.55 at height 1) */ readonly headY: number; set(t: number, pose: Pose, expr: Expr, blink?: boolean): void;
  /** the hand mesh ("r" = the character's right hand, the one most poses use) so props can be parented to it or read at its world position */ hand(side: "l" | "r"): THREE.Object3D;
  /** world-space centre of the mouth (front of the head at mouth height, follows pose/height/jumps) */ mouth(): THREE.Vector3;
  /** Dec 11: the head's own frame in world space: forward = where his face points (head local +z), up = the top of his head (local +y), c = the head's origin; follows bends / leans, so a pickup that bows his head shows in it */ headFrame(): { c: THREE.Vector3; fwd: THREE.Vector3; up: THREE.Vector3 };
  /** show / hide the look's own hat or hair (so an act can put a helmet or hat on the hero without doubling up) */ showHat(on: boolean): void };

const INK = "#14101a";
const HEAD_R = 0.42;
const PLACE_B0 = 1.25, PLACE_BR = 0.7, PLACE_LEAN = 0.45;   // place with a given hand height: the bend starts below a hand height of PLACE_B0 and is full PLACE_BR lower
const BASE_L = 0.3;   // upper arm length, elbow -> hand centre length (scaled by height)

// ---------------------------------------------------------------- faces
const FW = 512, FH = 384, CX = 256, FS = 0.95;
// patch geometry: phi +-0.8 around front, theta 0.95..2.15 (centre slightly below equator)
const PHI_HALF = 0.8, TH0 = 0.95, TH_LEN = 1.2;

const line = (g: CanvasRenderingContext2D, w = 17) => { g.lineWidth = w * 1.45; g.lineCap = "round"; g.lineJoin = "round"; g.strokeStyle = INK; };

function brow(g: CanvasRenderingContext2D, x0: number, y0: number, x1: number, y1: number, bend = 0, w = 17) {
  line(g, w); g.beginPath(); g.moveTo(x0, y0);
  g.quadraticCurveTo((x0 + x1) / 2, (y0 + y1) / 2 + bend, x1, y1); g.stroke();
}
function dotEye(g: CanvasRenderingContext2D, x: number, y: number, rx = 21, ry = 31) {
  g.fillStyle = INK; g.beginPath(); g.ellipse(x, y, rx, ry, 0, 0, Math.PI * 2); g.fill();
  g.fillStyle = "#fff"; g.beginPath(); g.arc(x + rx * 0.3, y - ry * 0.35, rx * 0.3, 0, Math.PI * 2); g.fill();
}
function blinkEye(g: CanvasRenderingContext2D, x: number, y: number) {
  line(g, 16); g.beginPath(); g.moveTo(x - 28, y + 4); g.quadraticCurveTo(x, y + 26, x + 28, y + 4); g.stroke();
}
function happyEye(g: CanvasRenderingContext2D, x: number, y: number) {
  line(g, 18); g.beginPath(); g.moveTo(x - 28, y + 16); g.quadraticCurveTo(x, y - 30, x + 28, y + 16); g.stroke();
}
function openMouth(g: CanvasRenderingContext2D, cx: number, top: number, w: number, depth: number, teeth: boolean, tongue: boolean, flat = true) {
  g.save();
  const p = new Path2D();
  if (flat) {
    p.moveTo(cx - w, top); p.quadraticCurveTo(cx, top + 8, cx + w, top);
    p.bezierCurveTo(cx + w, top + depth * 1.25, cx - w, top + depth * 1.25, cx - w, top);
  } else {
    p.ellipse(cx, top + depth / 2, w, depth / 2, 0, 0, Math.PI * 2);
  }
  g.fillStyle = INK; g.fill(p);
  g.clip(p);
  if (tongue) { g.fillStyle = "#ee5566"; g.beginPath(); g.ellipse(cx, top + depth * 1.05, w * 0.62, depth * 0.42, 0, 0, Math.PI * 2); g.fill(); }
  if (teeth) { g.fillStyle = "#fff"; g.fillRect(cx - w, top - 4, w * 2, depth * 0.26); }
  g.restore();
  line(g, 14); g.stroke(p);
}

function drawFace(g: CanvasRenderingContext2D, e: Expr, blink: boolean) {
  // Nov 26: reference faces are small and simple; draw everything at ~0.76 around the middle of the face (a bit smaller than before), lines thinner with it
  g.save(); g.translate(CX, 215); g.scale(FS, FS); g.translate(-CX, -215);
  drawFace0(g, e, blink);
  g.restore();
}
function drawFace0(g: CanvasRenderingContext2D, e: Expr, blink: boolean) {
  const EY = 168, EX = 88, M = 272;
  const eyes = (kind: "dot" | "happy" | "none" = "dot", rx = 21, ry = 31) => {
    for (const s of [-1, 1]) {
      const x = CX + s * EX;
      if (kind === "happy") happyEye(g, x, EY);
      else if (kind === "dot") { if (blink) blinkEye(g, x, EY); else dotEye(g, x, EY, rx, ry); }
    }
  };
  switch (e) {
    case "smile":   // small friendly mouth, brows lifted
      eyes(); brow(g, CX - EX - 28, 106, CX - EX + 28, 98, -10, 15); brow(g, CX + EX - 28, 98, CX + EX + 28, 106, -10, 15);
      line(g, 15); g.beginPath(); g.moveTo(CX - 46, M - 2); g.quadraticCurveTo(CX, M + 42, CX + 46, M - 2); g.stroke();
      break;
    case "grin":
      eyes(); brow(g, CX - EX - 28, 104, CX - EX + 28, 94, -10, 15); brow(g, CX + EX - 28, 94, CX + EX + 28, 104, -10, 15);
      openMouth(g, CX, M - 8, 62, 50, true, true);
      break;
    case "smug": {   // half lids, one brow cocked high, tiny sideways smirk
      for (const s of [-1, 1]) {
        const x = CX + s * EX;
        if (blink) { blinkEye(g, x, EY); continue; }
        g.save(); g.beginPath(); g.rect(x - 40, EY - 4, 80, 60); g.clip(); dotEye(g, x, EY + 6, 24, 30); g.restore();
        line(g, 16); g.beginPath(); g.moveTo(x - 34, EY - 3); g.lineTo(x + 34, EY - 3); g.stroke();
      }
      brow(g, CX - EX - 30, 122, CX - EX + 30, 112, -4, 15); brow(g, CX + EX - 30, 84, CX + EX + 30, 92, -18, 15);
      line(g, 15); g.beginPath(); g.moveTo(CX - 30, M + 14); g.quadraticCurveTo(CX + 14, M + 28, CX + 52, M - 10); g.stroke();
      line(g, 11); g.beginPath(); g.moveTo(CX + 52, M - 10); g.lineTo(CX + 64, M - 22); g.stroke();
      break;
    }
    case "laugh":   // big open D mouth, brows way up
      eyes("happy"); brow(g, CX - EX - 28, 92, CX - EX + 28, 84, -10, 14); brow(g, CX + EX - 28, 84, CX + EX + 28, 92, -10, 14);
      openMouth(g, CX, M - 20, 100, 100, true, true);
      break;
    case "shock":
      for (const s of [-1, 1]) {
        const x = CX + s * (EX - 2);
        g.fillStyle = "#fff"; g.beginPath(); g.ellipse(x, EY, 32, 42, 0, 0, Math.PI * 2); g.fill();
        line(g, 12); g.stroke();
        if (blink) { g.fillStyle = INK; g.fillRect(x - 34, EY - 46, 68, 50); line(g, 12); g.beginPath(); g.moveTo(x - 34, EY + 4); g.lineTo(x + 34, EY + 4); g.stroke(); }
        else { g.fillStyle = INK; g.beginPath(); g.arc(x, EY + 2, 11, 0, Math.PI * 2); g.fill(); }
      }
      brow(g, CX - EX - 34, 82, CX - EX + 30, 72, -24, 15); brow(g, CX + EX - 30, 72, CX + EX + 34, 82, -24, 15);
      openMouth(g, CX, M - 6, 30, 76, false, false, false);
      // sweat drop
      g.fillStyle = "#58c8ff"; g.strokeStyle = INK; g.lineWidth = 9;
      g.beginPath(); g.moveTo(CX + 190, 70); g.quadraticCurveTo(CX + 232, 126, CX + 190, 142); g.quadraticCurveTo(CX + 148, 126, CX + 190, 70); g.fill(); g.stroke();
      break;
    case "sad":
      eyes("dot", 20, 30);
      brow(g, CX - EX - 34, 132, CX - EX + 30, 98, -4, 15); brow(g, CX + EX - 30, 98, CX + EX + 34, 132, -4, 15);
      line(g, 16); g.beginPath(); g.moveTo(CX - 44, M + 46); g.quadraticCurveTo(CX, M - 4, CX + 44, M + 46); g.stroke();
      g.fillStyle = "#58c8ff"; g.strokeStyle = INK; g.lineWidth = 7;
      g.beginPath(); g.moveTo(CX - EX - 8, EY + 40); g.quadraticCurveTo(CX - EX + 14, EY + 78, CX - EX - 8, EY + 90); g.quadraticCurveTo(CX - EX - 30, EY + 78, CX - EX - 8, EY + 40); g.fill(); g.stroke();
      break;
    case "angry":
      eyes("dot", 19, 25);
      brow(g, CX - EX - 38, 94, CX - EX + 34, 140, 0, 20); brow(g, CX + EX - 34, 140, CX + EX + 38, 94, 0, 20);
      line(g, 16); g.beginPath(); g.moveTo(CX - 50, M + 36); g.quadraticCurveTo(CX, M - 6, CX + 50, M + 36); g.stroke();
      break;
    case "wink": {
      dotEye(g, CX - EX, EY); happyEye(g, CX + EX, EY);
      if (blink) { /* wink already closed one eye; blink closes the other */ g.clearRect(CX - EX - 40, EY - 50, 80, 100); blinkEye(g, CX - EX, EY); }
      brow(g, CX - EX - 28, 106, CX - EX + 28, 98, -8, 14); brow(g, CX + EX - 28, 84, CX + EX + 28, 92, -12, 14);
      openMouth(g, CX + 6, M - 10, 54, 46, true, true);
      break;
    }
    case "neutral":   // tiny flat mouth
      eyes(); brow(g, CX - EX - 26, 112, CX - EX + 26, 110, 0, 14); brow(g, CX + EX - 26, 110, CX + EX + 26, 112, 0, 14);
      line(g, 15); g.beginPath(); g.moveTo(CX - 28, M + 14); g.lineTo(CX + 28, M + 14); g.stroke();
      break;
    case "scream":
      for (const s of [-1, 1]) {
        const x = CX + s * EX;
        line(g, 19); g.beginPath();
        g.moveTo(x - s * 28, EY - 30); g.lineTo(x + s * 22, EY + 2); g.lineTo(x - s * 28, EY + 34); g.stroke();
      }
      brow(g, CX - EX - 34, 88, CX - EX + 30, 74, -20, 16); brow(g, CX + EX - 30, 74, CX + EX + 34, 88, -20, 16);
      openMouth(g, CX, M - 34, 106, 134, true, true, true);
      break;
    case "bite": {   // mouth WIDE open: big oval, dark inside, pink tongue, white teeth top + bottom
      eyes("happy"); brow(g, CX - EX - 28, 96, CX - EX + 28, 88, -10, 15); brow(g, CX + EX - 28, 88, CX + EX + 28, 96, -10, 15);
      const cx = CX, top = 216, w = 98, h = 142;
      g.save(); const p = new Path2D(); p.ellipse(cx, top + h / 2, w, h / 2, 0, 0, Math.PI * 2);
      g.fillStyle = INK; g.fill(p); g.clip(p);
      g.fillStyle = "#ee5566"; g.beginPath(); g.ellipse(cx, top + h * 0.92, w * 0.62, h * 0.3, 0, 0, Math.PI * 2); g.fill();
      g.fillStyle = "#fff"; g.fillRect(cx - w, top - 4, w * 2, 30); g.fillRect(cx - w, top + h - 26, w * 2, 30);
      g.strokeStyle = INK; g.lineWidth = 5; for (const dx of [-42, -14, 14, 42]) { g.beginPath(); g.moveTo(cx + dx, top + 4); g.lineTo(cx + dx, top + 24); g.moveTo(cx + dx, top + h - 24); g.lineTo(cx + dx, top + h - 4); g.stroke(); }
      g.restore(); line(g, 15); g.stroke(p);
      break;
    }
    case "chew_a": case "chew_b": {   // closed wavy mouth, both cheeks puffed; a / b shift the mouth and swap the bigger cheek
      const a = e === "chew_a", sh = a ? -16 : 16;
      eyes("happy"); brow(g, CX - EX - 28, 100, CX - EX + 28, 94, -8, 15); brow(g, CX + EX - 28, 94, CX + EX + 28, 100, -8, 15);
      for (const s of [-1, 1]) {
        const big = (s < 0) === a, r = big ? 62 : 46, x = CX + s * 164, y = 262;
        g.fillStyle = "#ff9fb0"; g.globalAlpha = 0.55; g.beginPath(); g.arc(x, y, r, 0, Math.PI * 2); g.fill(); g.globalAlpha = 1;
        line(g, 11); g.beginPath(); g.arc(x, y, r, -0.6, Math.PI * 0.9); g.stroke();
      }
      line(g, 17); g.beginPath(); g.moveTo(CX - 62 + sh, M + 6);
      for (let i = 0; i < 4; i++) g.quadraticCurveTo(CX - 62 + sh + i * 31 + 16, M + (i % 2 ? 30 : -18), CX - 62 + sh + (i + 1) * 31, M + 6);
      g.stroke();
      break;
    }
    case "effort": {   // squeezed eyes, gritted teeth showing, sweat drop
      for (const s of [-1, 1]) {
        const x = CX + s * EX; line(g, 19); g.beginPath();
        g.moveTo(x - s * 26, EY - 22); g.lineTo(x + s * 22, EY + 2); g.lineTo(x - s * 26, EY + 26); g.stroke();
      }
      brow(g, CX - EX - 36, 98, CX - EX + 30, 124, -2, 19); brow(g, CX + EX - 30, 124, CX + EX + 36, 98, -2, 19);
      g.save(); const p = new Path2D(); p.roundRect(CX - 70, M - 14, 140, 62, 22);
      g.fillStyle = "#fff"; g.fill(p); g.clip(p); g.strokeStyle = INK; g.lineWidth = 6;
      for (let i = -3; i <= 3; i++) { g.beginPath(); g.moveTo(CX + i * 20, M - 14); g.lineTo(CX + i * 20, M + 48); g.stroke(); }
      g.beginPath(); g.moveTo(CX - 70, M + 17); g.lineTo(CX + 70, M + 17); g.stroke(); g.restore();
      line(g, 15); g.stroke(p);
      g.fillStyle = "#58c8ff"; g.strokeStyle = INK; g.lineWidth = 9;
      g.beginPath(); g.moveTo(CX + 186, 66); g.quadraticCurveTo(CX + 228, 122, CX + 186, 138); g.quadraticCurveTo(CX + 144, 122, CX + 186, 66); g.fill(); g.stroke();
      break;
    }
    case "shout": {   // huge open yelling mouth, angry-happy brows
      for (const s of [-1, 1]) {
        const x = CX + s * EX; line(g, 19); g.beginPath();
        g.moveTo(x - 30, EY + 14); g.quadraticCurveTo(x, EY - 28, x + 30, EY + 14); g.stroke();
      }
      brow(g, CX - EX - 38, 96, CX - EX + 32, 120, -2, 20); brow(g, CX + EX - 32, 120, CX + EX + 38, 96, -2, 20);
      openMouth(g, CX, M - 42, 118, 150, true, true, false);
      break;
    }
    case "focus": {   // narrowed eyes, brows pulled in, tongue poking out the side of the mouth
      for (const s of [-1, 1]) {
        const x = CX + s * EX;
        if (blink) { blinkEye(g, x, EY); continue; }
        g.save(); g.beginPath(); g.rect(x - 40, EY - 6, 80, 60); g.clip(); dotEye(g, x, EY + 8, 23, 29); g.restore();
        line(g, 17); g.beginPath(); g.moveTo(x - 34, EY - 5); g.lineTo(x + 34, EY - 5); g.stroke();
      }
      brow(g, CX - EX - 34, 100, CX - EX + 30, 118, -2, 17); brow(g, CX + EX - 30, 118, CX + EX + 34, 100, -2, 17);
      g.fillStyle = "#ee5566"; g.beginPath(); g.moveTo(CX + 8, M + 6); g.quadraticCurveTo(CX + 70, M + 4, CX + 74, M + 38); g.quadraticCurveTo(CX + 62, M + 62, CX + 38, M + 44); g.quadraticCurveTo(CX + 14, M + 34, CX + 8, M + 6); g.fill();
      line(g, 11); g.stroke(); line(g, 8); g.beginPath(); g.moveTo(CX + 48, M + 14); g.lineTo(CX + 50, M + 40); g.stroke();
      line(g, 16); g.beginPath(); g.moveTo(CX - 36, M + 4); g.quadraticCurveTo(CX - 8, M + 12, CX + 12, M + 4); g.stroke();
      break;
    }
    case "gulp":
      eyes("dot", 25, 37); brow(g, CX - EX - 28, 92, CX - EX + 28, 84, -12, 15); brow(g, CX + EX - 28, 84, CX + EX + 28, 92, -12, 15);
      line(g, 16); g.beginPath(); g.moveTo(CX - 30, M + 12); g.quadraticCurveTo(CX, M + 26, CX + 30, M + 12); g.stroke();
      line(g, 10); g.beginPath(); g.arc(CX, M + 62, 14, 0.2, Math.PI - 0.2); g.stroke();   // throat bump
      break;
    case "yum": {
      eyes("happy"); brow(g, CX - EX - 28, 96, CX - EX + 28, 88, -10, 15); brow(g, CX + EX - 28, 88, CX + EX + 28, 96, -10, 15);
      g.fillStyle = "#ee5566"; g.beginPath(); g.moveTo(CX - 6, M + 2); g.quadraticCurveTo(CX - 40, M + 70, CX + 4, M + 78); g.quadraticCurveTo(CX + 48, M + 70, CX + 30, M + 2); g.fill();
      line(g, 12); g.stroke();
      line(g, 15); g.beginPath(); g.moveTo(CX - 62, M - 10); g.quadraticCurveTo(CX, M + 22, CX + 62, M - 10); g.stroke();
      break;
    }
    case "sip":
      eyes(); brow(g, CX - EX - 28, 106, CX - EX + 28, 98, -10, 15); brow(g, CX + EX - 28, 98, CX + EX + 28, 106, -10, 15);
      g.fillStyle = "#e0455a"; g.beginPath(); g.ellipse(CX, M + 10, 26, 22, 0, 0, Math.PI * 2); g.fill();
      line(g, 14); g.stroke(); g.fillStyle = INK; g.beginPath(); g.ellipse(CX, M + 10, 9, 8, 0, 0, Math.PI * 2); g.fill();
      break;
  }
}

const EAT = new Set<string>(["bite", "chew_a", "chew_b", "gulp", "yum", "sip"]);
const _mouth = new THREE.Vector3();
const faceMats = new Map<string, THREE.MeshBasicMaterial>();
function faceMat(e: Expr, blink: boolean, halo = "") {
  const key = e + (blink ? "|b" : "") + halo;
  let m = faceMats.get(key);
  if (!m) {
    const tex = canvasTex(FW, FH, (g) => {
      if (!halo) { drawFace(g, e, blink); return; }
      // dark skin: the black lines would vanish, so every stroke gets a light skin-tone rim (cel look kept, ink stays near-black)
      const a = document.createElement("canvas"); a.width = FW; a.height = FH;
      const ag = a.getContext("2d")!; drawFace(ag, e, blink);
      const s = document.createElement("canvas"); s.width = FW; s.height = FH;
      const sg = s.getContext("2d")!; sg.drawImage(a, 0, 0); sg.globalCompositeOperation = "source-in"; sg.fillStyle = halo; sg.fillRect(0, 0, FW, FH);
      for (const r of [11, 6]) for (let i = 0; i < 16; i++) { const t = (i / 16) * Math.PI * 2; g.drawImage(s, Math.cos(t) * r, Math.sin(t) * r); }
      g.drawImage(a, 0, 0);
    });
    m = new THREE.MeshBasicMaterial({ map: tex, transparent: true, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -2 });
    faceMats.set(key, m);
  }
  return m;
}

// ---------------------------------------------------------------- helpers
const mesh = (g: THREE.BufferGeometry, m: THREE.Material, x = 0, y = 0, z = 0, shadow = true) => {
  const o = new THREE.Mesh(g, m); o.position.set(x, y, z); o.castShadow = shadow; o.receiveShadow = false; return o;
};
const GEO = new Map<string, THREE.BufferGeometry>();
const geo = <T extends THREE.BufferGeometry>(key: string, make: () => T): T => {
  let g = GEO.get(key) as T | undefined;
  if (!g) { g = make(); GEO.set(key, g); }
  return g;
};
const dome = (r: number, thetaMax: number, mat: THREE.Material) =>
  mesh(new THREE.SphereGeometry(r, 32, 16, 0, Math.PI * 2, 0, thetaMax), mat);

const INK_MAT = new THREE.MeshBasicMaterial({ color: INK, side: THREE.BackSide });
/** thin-limb outline: a slightly fatter back-face copy (radius + t, length + 2t) */
const ink = (m: THREE.Mesh, g: THREE.BufferGeometry) => { const o = new THREE.Mesh(g, INK_MAT); o.castShadow = false; m.add(o); return m; };
const tube = (r: number, len: number, mat: THREE.Material, t: number, rad = 12, x = 0, y = 0, z = 0) => {
  const m = mesh(geo(`cyl|${r}|${len}|${rad}`, () => new THREE.CylinderGeometry(r, r, len, rad)), mat, x, y, z);
  if (t > 0) ink(m, geo(`cylo|${r}|${len}|${t}|${rad}`, () => new THREE.CylinderGeometry(r + t, r + t, len + t * 2, rad)));
  return m;
};
/** tapered limb segment: radius rt at the top, rb at the bottom */
const ttube = (rt: number, rb: number, len: number, mat: THREE.Material, t: number, rad = 12, x = 0, y = 0, z = 0) => {
  const m = mesh(geo(`tcyl|${rt}|${rb}|${len}|${rad}`, () => new THREE.CylinderGeometry(rt, rb, len, rad)), mat, x, y, z);
  if (t > 0) ink(m, geo(`tcylo|${rt}|${rb}|${len}|${t}|${rad}`, () => new THREE.CylinderGeometry(rt + t, rb + t, len + t * 2, rad)));
  return m;
};
const ball = (r: number, mat: THREE.Material, t: number, w = 14, h = 10, x = 0, y = 0, z = 0) => {
  const m = mesh(geo(`sph|${r}|${w}|${h}`, () => new THREE.SphereGeometry(r, w, h)), mat, x, y, z);
  if (t > 0) ink(m, geo(`spho|${r}|${t}|${w}|${h}`, () => new THREE.SphereGeometry(r + t, w, h)));
  return m;
};

function labelTex(text: string, bg: string, fg: string) {
  return canvasTex(512, 256, (g) => {
    g.fillStyle = bg; g.fillRect(0, 0, 512, 256);
    g.fillStyle = fg; g.textAlign = "center"; g.textBaseline = "middle";
    let size = 170;
    do { g.font = `900 ${size}px "Arial Black", Impact, Arial, sans-serif`; size -= 6; } while (g.measureText(text).width > 440 && size > 30);
    g.fillText(text, 256, 134);
  });
}
function chestTex(text: string, col: string, big = 190, edge?: string) {
  return canvasTex(512, 256, (g) => {
    g.fillStyle = col; g.textAlign = "center"; g.textBaseline = "middle";
    let size = big;
    do { g.font = `900 ${size}px "Arial Black", Impact, Arial, sans-serif`; size -= 6; } while (g.measureText(text).width > 450 && size > 30);
    if (edge) { g.lineWidth = 14; g.lineJoin = "round"; g.strokeStyle = edge; g.strokeText(text, 256, 134); }
    g.fillText(text, 256, 134);
  });
}
const STD = new Map<string, THREE.MeshStandardMaterial>();
const stdMat = (key: string, o: THREE.MeshStandardMaterialParameters) => { let m = STD.get(key); if (!m) { m = new THREE.MeshStandardMaterial(o); STD.set(key, m); } return m; };
const lum = (c: string) => { const k = new THREE.Color(c); return 0.3 * k.r + 0.59 * k.g + 0.11 * k.b; };
const shade = (c: string, f: number) => "#" + new THREE.Color(c).multiplyScalar(f).getHexString();

type Limb = { sh: THREE.Group; el: THREE.Group; hand: THREE.Mesh; s: number; sy: number; l1: number; l2: number };

const B_R = 0.205;   // Nov 26: slim bean torso (was 0.26)
const SH_X = 0.232;     // shoulder / hip offsets, slimmer body
const HIP_X = 0.095;

const _a = new THREE.Vector3(), _b = new THREE.Vector3(), _c = new THREE.Vector3(), _d = new THREE.Vector3(), _e = new THREE.Vector3(), _f = new THREE.Vector3();
const _q = new THREE.Quaternion(), _q2 = new THREE.Quaternion(), DOWN = new THREE.Vector3(0, -1, 0);
/** two-bone reach: the hand centre goes to `target` (rig space); `pole` says which way the elbow bends */
function reach(a: Limb, target: THREE.Vector3, pole: THREE.Vector3) {
  const L1 = a.l1, L2 = a.l2;
  const P = _a.set(a.s * SH_X, a.sy, 0);
  const v = _b.copy(target).sub(P); let D = v.length();
  D = Math.min(Math.max(D, 0.12), L1 + L2 - 0.004);
  const dir = _f.copy(v).normalize();                          // shoulder -> hand (own vector: v is reused below)
  const aa = (L1 * L1 - L2 * L2 + D * D) / (2 * D), h = Math.sqrt(Math.max(0, L1 * L1 - aa * aa));
  const perp = _c.copy(pole).addScaledVector(dir, -pole.dot(dir)).normalize();
  const E = _d.copy(P).addScaledVector(dir, aa).addScaledVector(perp, h);   // elbow
  const d1 = _e.copy(E).sub(P).normalize();
  a.sh.quaternion.setFromUnitVectors(DOWN, d1);
  const hand = _b.copy(P).addScaledVector(dir, D);   // Nov 17: dir used to alias _b, so the hand/forearm direction was wrong (the "cursed" arms)
  const d2 = hand.sub(E).normalize();                          // in rig space
  _q.copy(a.sh.quaternion).invert();
  _q2.setFromUnitVectors(DOWN, d2);
  a.el.quaternion.copy(_q.multiply(_q2));
}

function buildChar(look: Look, cheap: boolean): Char {
  const root = new THREE.Group();
  const rig = new THREE.Group(); root.add(rig);
  // ---- height: legs take ~72% of the extra, torso the rest, arms a bit; the head stays the same size
  const hgt = look.height ?? 1;
  const G = (hgt - 1) * 1.55, legG = G * 0.72, tg = G - legG;
  const HIP_Y = 0.55 + legG, SHOULDER_Y = 1.2 + G, HEAD_Y = 1.55 + G, sl = HIP_Y / 0.55;
  const B_CY = 0.95 + legG + tg / 2, B_HALF = 0.165 + tg / 2;
  const L1 = BASE_L * (1 + (hgt - 1) * 0.5), L2 = L1;
  const up = G, lo = legG, mid = legG + tg * 0.5;   // y shifts for parts at the neck / hem / chest
  /** point on the body surface at height y, around-the-body angle a (0 = front), pushed out by `off` */
  const bodyPt = (a: number, y: number, off = 0.004) => {
    const dy = Math.abs(y - B_CY) - B_HALF;
    const r = (dy <= 0 ? B_R : Math.sqrt(Math.max(0.0001, B_R * B_R - dy * dy))) + off;
    return new THREE.Vector3(Math.sin(a) * r, y, Math.cos(a) * r);
  };
  const bodyTube = (a: number, y0: number, y1: number, rad: number, mat: THREE.Material, n = 14) => {
    const pts: THREE.Vector3[] = [];
    for (let i = 0; i <= n; i++) pts.push(bodyPt(a, y0 + (y1 - y0) * (i / n)));
    return mesh(new THREE.TubeGeometry(new THREE.CatmullRomCurve3(pts), n * 2, rad, 5, false), mat, 0, 0, 0, false);
  };
  /** a flat patch wrapped onto the body front: rows of [y, xLeft, xRight] (xLeft < xRight, metres across the front) */
  const wrapPatch = (rows: [number, number, number][], depth: number, grow = 0, M = 6) => {
    const pos: number[] = [], idx: number[] = [];
    const n = rows.length;
    rows.forEach(([y, xl, xr], j) => {
      const yy = y + (j === 0 ? grow : j === n - 1 ? -grow : 0);
      for (let k = 0; k <= M; k++) {
        const x = xl - grow + (xr - xl + grow * 2) * (k / M);
        const p = bodyPt(x / 0.26, yy, depth);
        pos.push(p.x, p.y, p.z);
      }
    });
    for (let j = 0; j < n - 1; j++) for (let k = 0; k < M; k++) {
      const a0 = j * (M + 1) + k, a1 = a0 + 1, b0 = a0 + M + 1, b1 = b0 + 1;
      idx.push(a0, b0, a1, a1, b0, b1);
    }
    const g = new THREE.BufferGeometry();
    g.setAttribute("position", new THREE.Float32BufferAttribute(pos, 3)); g.setIndex(idx); g.computeVertexNormals();
    return g;
  };
  /** panel with a black ink edge behind it */
  const inked = (rows: [number, number, number][], depth: number, mat: THREE.Material, edge = 0.012) => {
    const gr = new THREE.Group();
    const mm = mat.clone(); mm.side = THREE.DoubleSide;
    const m = new THREE.Mesh(wrapPatch(rows, depth), mm);
    const ik = new THREE.Mesh(wrapPatch(rows, depth - 0.004, edge), new THREE.MeshBasicMaterial({ color: INK, side: THREE.DoubleSide }));
    gr.add(ik, m); return gr;
  };
  const outfit = look.outfit ?? "jacket";
  const jersey = outfit === "jersey", leather = outfit === "leather";
  const sportTop = outfit === "baseball" || outfit === "football";   // Dec 1: a sleeved team shirt + long pants (belt, side stripe, number; football adds shoulder pads), not a basketball tank
  const trimCol = look.trim ?? "#ffffff";
  // Nov 17 (Sam: "Shaq should be black"): look.skin tints head, hands, bare arms and legs; very dark tones are lifted a little so the toon ramp still shows a face, not a black ball
  // Nov 26 (owner: realistic skin tones, no egg heads): 8 real tones; no look.skin = a deterministic pick from the character's own look (same character, same tone, every shot); an explicit skin is used as given. Very dark tones get a small lift (keeping hue and saturation, so no ashy grey) and the face strokes get a light rim.
  const SKIN8 = ["#f3cfbf", "#e8bf94", "#cba56f", "#c28a46", "#a8683a", "#84492a", "#6a3b25", "#32180e"];
  const skin = (() => { let c = look.skin; if (!c) { let k = 2166136261 >>> 0; for (const ch of [look.body, look.hair ?? "", look.text ?? "", look.legs ?? "", look.hat ?? "", look.tie ?? ""].join("|")) k = Math.imul(k ^ ch.charCodeAt(0), 16777619) >>> 0; k ^= k >>> 15; k = Math.imul(k, 2246822507) >>> 0; k = (k ^ (k >>> 13)) >>> 0; c = SKIN8[k % SKIN8.length]; }
    const k = new THREE.Color(c), h = { h: 0, s: 0, l: 0 }; k.getHSL(h); if (h.l < 0.14) k.setHSL(h.h, Math.max(h.s, 0.3), 0.14 + (h.l - 0.14) * 0.3); return "#" + k.getHexString(); })();
  const faceHalo = lum(skin) < 0.5 ? "#" + new THREE.Color(skin).lerp(new THREE.Color("#ffffff"), 0.55).getHexString() : "";
  const dark = lum(look.body) < 0.14;
  // Nov 17: saturated dark kit colours (Lakers purple #552583) went black under the 3-step ramp: lift HSL lightness to ~0.42 for jerseys (light kits untouched)
  const liftKit = (c: string) => { const k = new THREE.Color(c), hsl = { h: 0, s: 0, l: 0 }; k.getHSL(hsl); if (hsl.s > 0.25 && hsl.l < 0.42) k.setHSL(hsl.h, hsl.s, 0.42); return "#" + k.getHexString(); };
  const sat = (c: string) => { const h = { h: 0, s: 0, l: 0 }; new THREE.Color(c).getHSL(h); return h.s > 0.25; };   // coloured, not just dark grey
  // Nov 26: flat saturated clothes: a grey / near-black / washed-out outfit colour becomes a saturated one (picked from the colour itself, so a look keeps its colour every shot)
  const POP = ["#e0443c", "#2f7de1", "#2aa76b", "#f2a21a", "#8a56d8", "#e8548a", "#18aeb0", "#ef7a2a"];
  const popBody = (() => { const h = { h: 0, s: 0, l: 0 }; new THREE.Color(look.body).getHSL(h); if (jersey || leather || sportTop || (h.s > 0.4 && h.l > 0.25 && h.l < 0.8)) return look.body;
    let k = 0; for (const ch of look.body) k = (k * 31 + ch.charCodeAt(0)) >>> 0; return POP[k % POP.length]; })();
  const jacketCol = look.jacket ?? (jersey ? (sat(look.body) ? liftKit(look.body) : dark ? "#26262e" : look.body) : popBody);
  const sleeveCol = shade(jacketCol, 0.2);   // Nov 26: thin near-black sticks like the reference
  const legCol = look.legs ?? "#33333e";
  const legLit = jersey ? (sat(legCol) ? liftKit(legCol) : lum(legCol) < 0.14 ? "#26262e" : legCol) : legCol;
  // the key light (130) blows a raw tone out to peach, so the diffuse is scaled down per tone (light tones need more, dark tones much less) until the RENDERED face lands on the real tone; dark tones also lose a little saturation (the warm key light makes them orange)
  const skinMat = (() => { const lu = lum(skin), ex = Math.min(0.2, Math.max(0.012, -0.03 + 0.26 * Math.sqrt(lu))), ds = lu < 0.3 ? 0.2 : 0;
    return toonMat(shade("#" + new THREE.Color(skin).lerp(new THREE.Color(lu, lu, lu), ds).getHexString(), ex), { emissive: skin, emissiveIntensity: lu > 0.3 ? 0.12 : 0 }); })();
  const leatherCol = lum(look.body) < 0.2 ? "#30303a" : look.body;
  const leatherMat = leather ? stdMat(`leather|${leatherCol}`, { color: leatherCol, metalness: 0.25, roughness: 0.28, emissive: "#1a1a22", emissiveIntensity: 0.9 }) : undefined;
  const limbMat: THREE.Material = jersey ? skinMat : leather ? leatherMat! : toonMat(sleeveCol, { emissive: sleeveCol, emissiveIntensity: 0.3 });
  const bodyMat: THREE.Material = leather ? leatherMat! : toonMat(jacketCol, { emissive: jacketCol, emissiveIntensity: jersey ? 0.45 : 0.28 });
  const trimMat = toonMat(dark ? "#1a1a22" : shade(look.body, 0.6));
  const zipMat = toonMat("#b4b6c4", { emissive: "#6a6c78", emissiveIntensity: 0.5 });
  const zipMetal: THREE.Material = leather ? stdMat("zip", { color: "#e4e7f0", metalness: 0.9, roughness: 0.2, emissive: "#a0a4b4", emissiveIntensity: 0.7 }) : zipMat;

  // body (jacket)
  const body = outline(mesh(new THREE.CapsuleGeometry(B_R, 0.33 + tg, cheap ? 4 : 8, cheap ? 12 : 22), bodyMat, 0, B_CY, 0), 0.022);
  rig.add(body);
  if (jersey) {
    const tm = toonMat(trimCol, { emissive: trimCol, emissiveIntensity: 0.35 });
    const yT = SHOULDER_Y;
    // bare chest in the scoop neck + trim around it
    const scoop: [number, number, number][] = [[yT + 0.05, -0.125, 0.125], [yT - 0.02, -0.122, 0.122], [yT - 0.08, -0.1, 0.1], [yT - 0.125, -0.06, 0.06], [yT - 0.145, -0.02, 0.02]];
    rig.add(inked(scoop, 0.006, skinMat, 0.004));
    const pts: THREE.Vector3[] = [];
    const edge: [number, number][] = [[-0.13, yT + 0.05], [-0.128, yT - 0.02], [-0.108, yT - 0.085], [-0.065, yT - 0.133], [0, yT - 0.152], [0.065, yT - 0.133], [0.108, yT - 0.085], [0.128, yT - 0.02], [0.13, yT + 0.05]];
    for (const [x, y] of edge) pts.push(bodyPt(x / 0.26, y, 0.006));
    rig.add(mesh(new THREE.TubeGeometry(new THREE.CatmullRomCurve3(pts), 24, 0.0165, 6, false), tm, 0, 0, 0, false));
    if (!cheap) {
      for (const s of [-1, 1]) {
        const ring = mesh(new THREE.TorusGeometry(0.08, 0.014, 7, 24), tm, s * 0.19, SHOULDER_Y - 0.035, 0, false);   // arm hole binding
        ring.rotation.y = Math.PI / 2; ring.scale.set(1, 1.05, 1); rig.add(ring);
        rig.add(bodyTube(s * 1.42, SHOULDER_Y - 0.1, 0.58 + lo, 0.012, tm, 10));   // side stripe
      }
      const hem = mesh(new THREE.TorusGeometry(0.198, 0.013, 6, 30), tm, 0, HIP_Y + 0.115, 0); hem.rotation.x = Math.PI / 2; rig.add(hem);
    }
    // shorts waist
    const waist = outline(mesh(new THREE.CylinderGeometry(0.2, 0.23, 0.2, cheap ? 14 : 28), toonMat(legLit, { emissive: legLit, emissiveIntensity: 0.3 }), 0, HIP_Y + 0.02, 0), 0.02);
    rig.add(waist);
  } else if (leather) {
    const yT = SHOULDER_Y;
    const L = leatherMat!, lapM = stdMat("lapel", { color: "#4a4a58", metalness: 0.3, roughness: 0.25, emissive: "#2a2a35", emissiveIntensity: 0.9 });
    const shirtC = look.shirt ?? "#09090c";
    const shirtM = toonMat(shirtC, { emissive: "#15151b", emissiveIntensity: 0.6 });
    // black shirt at the neck (V between the lapels)
    rig.add(inked([[yT + 0.05, -0.1, 0.1], [yT - 0.05, -0.085, 0.085], [yT - 0.17, -0.05, 0.05], [yT - 0.3, -0.012, 0.012]], 0.008, shirtM, 0.003));
    // standing collar ring
    const collar = outline(mesh(new THREE.TorusGeometry(0.165, 0.04, 10, 26), L, 0, 1.175 + up, -0.01), 0.01);
    collar.rotation.x = Math.PI / 2 - 0.12; rig.add(collar);
    // wide notch lapels (wrapped onto the chest)
    for (const s of [-1, 1]) {
      const rows = ([[yT + 0.05, 0.055, 0.215], [yT + 0.0, 0.05, 0.245], [yT - 0.055, 0.045, 0.21], [yT - 0.09, 0.05, 0.255], [yT - 0.16, 0.04, 0.14], [yT - 0.24, 0.032, 0.075], [yT - 0.32, 0.022, 0.04]] as [number, number, number][])
        .map(([y, a, b]) => (s > 0 ? [y, a, b] : [y, -b, -a]) as [number, number, number]);
      rig.add(inked(rows, 0.016, lapM, 0.011));
    }
    // silver zipper down the front + teeth
    rig.add(bodyTube(0, yT - 0.31, 0.6 + lo, 0.011, zipMetal, 16));
    const toothG = geo("tooth", () => new THREE.BoxGeometry(0.036, 0.009, 0.014));
    for (let i = 0; i < 40; i++) {
      const y = yT - 0.33 - i * 0.032; if (y < 0.62 + lo) break;
      const p = bodyPt(0, y, 0.008); rig.add(mesh(toothG, zipMetal, p.x, p.y, p.z, false));
    }
    const pull = outline(mesh(new THREE.BoxGeometry(0.034, 0.06, 0.016), zipMetal, 0, yT - 0.325, B_R + 0.012), 0.008); rig.add(pull);
    if (!cheap) {
      const hem = mesh(new THREE.TorusGeometry(0.16, 0.017, 6, 28), stdMat("hem", { color: "#15151a", metalness: 0.2, roughness: 0.35 }), 0, 0.6 + lo, 0); hem.rotation.x = Math.PI / 2; rig.add(hem);
      // shiny highlight streaks (cel specular): chest sides, belly and shoulders
      const hi = new THREE.MeshBasicMaterial({ color: "#f4f7ff", transparent: true, opacity: 0.3, depthWrite: false, side: THREE.DoubleSide });
      const hi2 = new THREE.MeshBasicMaterial({ color: "#c9d6fb", transparent: true, opacity: 0.06, depthWrite: false, side: THREE.DoubleSide });
      /** a soft pointed-oval shine on the chest: centre x, from y0 down to y1, half width w, slanted by `lean` */
      const sheen = (xc: number, y0: number, y1: number, w: number, lean: number, mat: THREE.Material) => {
        const rows: [number, number, number][] = [];
        for (let i = 0; i <= 8; i++) {
          const t = i / 8, hw = Math.max(0.002, w * Math.pow(Math.sin(Math.PI * t), 0.75)), c = xc + lean * (t - 0.5);
          rows.push([y0 + (y1 - y0) * t, c - hw, c + hw]);
        }
        const m = new THREE.Mesh(wrapPatch(rows, 0.021, 0, 4), mat); m.renderOrder = 3; m.castShadow = false; return m;
      };
      for (const s of [-1, 1]) {
        rig.add(sheen(s * 0.165, yT - 0.2, yT - 0.5, 0.05, s * 0.03, hi2));
        rig.add(sheen(s * 0.17, yT - 0.22, yT - 0.46, 0.017, s * 0.03, hi));
        rig.add(sheen(s * 0.225, yT - 0.0, yT - 0.12, 0.014, 0, hi));
        rig.add(sheen(s * 0.2, 0.86 + lo, 0.72 + lo, 0.013, 0, hi));
      }
    }
  } else if (look.tie) {
    const tm = toonMat(look.tie);
    const knot = mesh(new THREE.BoxGeometry(0.07, 0.06, 0.03), tm, 0, 1.2 + up, 0.2);
    const blade = mesh(new THREE.BoxGeometry(0.08, 0.26, 0.025), tm, 0, 1.04 + up, 0.208);
    blade.scale.set(1, 1, 1); blade.rotation.x = 0.05;
    rig.add(mesh(new THREE.BoxGeometry(0.15, 0.05, 0.02), toonMat("#ffffff"), 0, 1.255 + up, 0.19), knot, blade);
  } else if (!cheap) {
    // jacket: collar ring + flaps, optional shirt at the neck, zipper, seams, hem
    const shirtCol = look.shirt ?? "#f4f1ea";
    if (shirtCol) {
      const sm = toonMat(shirtCol);
      const v = mesh(new THREE.BoxGeometry(0.11, 0.14, 0.03), sm, 0, 1.15 + up, 0.18); v.rotation.x = -0.12; rig.add(v);
    }
    const collar = outline(mesh(new THREE.TorusGeometry(0.16, 0.035, 10, 26), bodyMat, 0, 1.175 + up, -0.01), 0.01);
    collar.rotation.x = Math.PI / 2 - 0.12; rig.add(collar);
    for (const s of [-1, 1]) {
      const fl = outline(mesh(new THREE.BoxGeometry(0.08, 0.1, 0.025), bodyMat, s * 0.07, 1.17 + up, 0.17), 0.008);
      fl.rotation.set(-0.15, s * -0.45, s * 0.35); rig.add(fl);
    }
    // Nov 26: flat clothes, no zipper / seams / pockets
  }
  if (sportTop && !cheap) {
    const tm = toonMat(trimCol, { emissive: trimCol, emissiveIntensity: 0.35 });
    const belt = mesh(new THREE.TorusGeometry(0.2, 0.016, 6, 30), tm, 0, HIP_Y + 0.115, 0); belt.rotation.x = Math.PI / 2; rig.add(belt);
    if (outfit === "football") for (const s of [-1, 1]) { const pad = outline(mesh(new THREE.SphereGeometry(0.11, 12, 10), bodyMat, s * 0.2, SHOULDER_Y - 0.01, 0), 0.02); pad.scale.set(1.15, 0.8, 1); rig.add(pad); }
    else rig.add(bodyTube(0, SHOULDER_Y - 0.12, 0.62 + lo, 0.009, tm, 14));   // baseball: button placket
  }
  if (look.text) {
    if (jersey) {
      const tex = chestTex(look.text, trimCol, 330, lum(jacketCol) < 0.5 ? "#0c0c10" : "#ffffff");
      const patch = new THREE.Mesh(new THREE.CylinderGeometry(B_R + 0.008, B_R + 0.008, 0.34, 28, 1, true, -1.15, 2.3), toonMat("#ffffff", { map: tex, transparent: true, emissive: trimCol, emissiveIntensity: 0.9 }));
      patch.position.y = SHOULDER_Y - 0.37; patch.castShadow = false; rig.add(patch);
    } else {
      const col = lum(jacketCol) > 0.5 ? "#15121a" : "#ffffff";
      const tex = chestTex(look.text, col);
      const patch = new THREE.Mesh(new THREE.CylinderGeometry(B_R + 0.008, B_R + 0.008, 0.22, 24, 1, true, -0.95, 1.9), toonMat("#ffffff", { map: tex, transparent: true }));
      patch.position.y = 1.0 + mid; patch.castShadow = false; rig.add(patch);
    }
  }

  // head
  const head = new THREE.Group(); head.position.set(0, HEAD_Y, 0); rig.add(head);
  // Nov 26: slightly egg-shaped head: wider at the top, a touch taller, leaning a hair to one side
  const egg = <T extends THREE.BufferGeometry>(g: T): T => {
    const p = g.attributes.position as THREE.BufferAttribute;
    for (let i = 0; i < p.count; i++) {
      const u = p.getY(i) / HEAD_R, w = 1 + 0.07 * u;
      p.setXYZ(i, p.getX(i) * w + 0.014 * u, p.getY(i) * 1.03, p.getZ(i) * w);
    }
    g.computeVertexNormals(); return g;
  };
  head.add(outline(mesh(egg(new THREE.SphereGeometry(HEAD_R, cheap ? 22 : 40, cheap ? 16 : 28)), skinMat), 0.03));
  const face = new THREE.Mesh(
    egg(new THREE.SphereGeometry(HEAD_R + 0.006, cheap ? 14 : 32, cheap ? 10 : 24, Math.PI / 2 - PHI_HALF, PHI_HALF * 2, TH0, TH_LEN)), faceMat("neutral", false, faceHalo));
  face.renderOrder = 2; head.add(face);
  // mouth + eating helpers: canvas y 290 -> theta
  const MTH = TH0 + (265 / FH) * TH_LEN;
  const MY = HEAD_R * Math.cos(MTH), MZ = HEAD_R * Math.sin(MTH);
  // dark open-mouth interior: sits just under the face drawing (renderOrder 1), never writes depth, so food in front of the mouth stays on top
  const hole = new THREE.Mesh(new THREE.SphereGeometry(1, 16, 12), new THREE.MeshBasicMaterial({ color: INK, depthWrite: false, transparent: true }));
  hole.position.set(0, MY, MZ + 0.004); hole.rotation.x = Math.asin(-MY / HEAD_R) * 0.9; hole.scale.set(0.095, 0.07, 0.02); hole.renderOrder = 1; hole.visible = false; head.add(hole);
  const cheeks: THREE.Object3D[] = [];
  for (const s of [-1, 1]) {
    const c = mesh(new THREE.SphereGeometry(0.075, cheap ? 12 : 20, cheap ? 8 : 14), skinMat, s * 0.25, -0.11, 0.27, false);   // no outline + sunk into the head: reads as a puffed cheek, not a separate ball (Nov 16 review)
    c.visible = false; head.add(c); cheeks.push(c);
  }

  // facial hair (Nov 17): dark shapes hugging the head below / above the mouth; they sit under the face drawing, so mouths and eating still read
  if (look.beard && !cheap) {
    const bcol = faceHalo ? "#" + new THREE.Color(look.beardCol ?? "#15110e").lerp(new THREE.Color("#0c0a09"), 0.6).getHexString()   // dark skin: near-black beard, the ink outline + lifted skin keep it readable
      : "#" + new THREE.Color(look.beardCol ?? "#1b1511").lerp(new THREE.Color("#2a2420"), 0.85).getHexString(), bm = toonMat(bcol, { emissive: bcol, emissiveIntensity: 0.25 });
    const onHead = (th: number, ph: number, r = HEAD_R - 0.004) => new THREE.Vector3(Math.sin(th) * Math.sin(ph) * r, Math.cos(th) * r, Math.sin(th) * Math.cos(ph) * r);
    const blob = (th: number, ph: number, sx: number, sy: number, rz = 0) => {   // flat ellipsoid lying on the head surface, outlined
      const m = outline(mesh(geo("beardblob", () => new THREE.SphereGeometry(1, 16, 12)), bm), 0.12);
      const pos = onHead(th, ph); m.position.copy(pos);
      m.scale.set(sx, sy, 0.03);
      m.rotation.order = "YXZ"; m.rotation.y = ph; m.rotation.x = th - Math.PI / 2; m.rotation.z = rz;
      head.add(m); return m;
    };
    const mous = () => { blob(1.66, 0.08, 0.05, 0.011, -0.3); blob(1.66, -0.08, 0.05, 0.011, 0.3); };
    if (look.beard === "goatee") {
      blob(2.5, 0, 0.042, 0.05); blob(2.42, 0, 0.055, 0.03); mous();
    } else if (look.beard === "full") {
      // jaw band from ear to ear under the mouth, chin tuft, moustache
      for (let k = -3; k <= 3; k++) blob(2.26 + 0.03 * Math.abs(k), k * 0.22, 0.1, 0.085);
      blob(2.38, 0, 0.1, 0.07); mous();
    } else {
      blob(2.3, 0, 0.1, 0.07); blob(2.22, 0.3, 0.06, 0.045); blob(2.22, -0.3, 0.06, 0.045);
    }
  }

  // accessories
  const hc = look.hatColor ?? "#e9a21a";
  const hatFrom = head.children.length;
  switch (look.hat ?? "none") {
    case "crown": {
      const gold = metalMat("#ffc928", 0.3);
      const spikes = cheap ? 4 : 6;
      const g = new THREE.Group(); g.position.set(0, 0.155, 0); g.scale.setScalar(0.8);   // ~20% smaller, sitting on the top of the head
      g.add(outline(mesh(new THREE.CylinderGeometry(0.285, 0.265, 0.13, cheap ? 16 : 28), gold, 0, 0.3, 0), 0.02));
      for (let i = 0; i < spikes; i++) {
        const a = (i / spikes) * Math.PI * 2 + Math.PI / spikes;
        const x = Math.sin(a) * 0.27, z = Math.cos(a) * 0.27;
        g.add(outline(mesh(new THREE.ConeGeometry(0.06, 0.18, 4), gold, x, 0.455, z), 0.015));
        if (!cheap) g.add(mesh(new THREE.SphereGeometry(0.032, 12, 10), toonMat(i % 2 ? "#3a7bff" : "#ff2a3c", { emissive: i % 2 ? "#3a7bff" : "#ff2a3c", emissiveIntensity: 0.6 }), x, 0.56, z));
      }
      g.add(mesh(new THREE.SphereGeometry(0.045, 14, 12), toonMat("#ff2a3c", { emissive: "#ff2a3c", emissiveIntensity: 0.6 }), 0, 0.3, 0.29));
      if (!cheap) {
        g.add(mesh(new THREE.SphereGeometry(0.03, 12, 10), toonMat("#3a7bff", { emissive: "#3a7bff", emissiveIntensity: 0.6 }), -0.14, 0.3, 0.25));
        g.add(mesh(new THREE.SphereGeometry(0.03, 12, 10), toonMat("#3a7bff", { emissive: "#3a7bff", emissiveIntensity: 0.6 }), 0.14, 0.3, 0.25));
        // soft golden glow
        const glow = new THREE.Mesh(new THREE.SphereGeometry(0.36, 18, 12), new THREE.MeshBasicMaterial({ color: "#ffd24a", transparent: true, opacity: 0.06, blending: THREE.AdditiveBlending, depthWrite: false }));
        glow.position.y = 0.42; glow.scale.set(1, 0.7, 1); glow.castShadow = false; g.add(glow);
      }
      head.add(g);
      break;
    }
    case "hardhat": {
      const m = toonMat(hc);
      const g = new THREE.Group();
      const d = dome(0.45, 1.15, m); d.position.y = 0.03; d.scale.set(0.97, 1, 0.97); outline(d, 0.03); g.add(d);
      const brim = mesh(new THREE.CylinderGeometry(0.54, 0.54, 0.035, 28, 1, false, -1.15, 2.3), m, 0, 0.216, 0);
      brim.scale.set(0.95, 1, 1); outline(brim, 0.02); g.add(brim);
      const ridge = mesh(new THREE.BoxGeometry(0.07, 0.04, 0.8), m, 0, 0.475, 0); ridge.scale.set(1, 1, 0.5); g.add(ridge);
      if (look.hatText && !cheap) {
        const lm = toonMat("#ffffff", { map: labelTex(look.hatText, "#ffffff", "#15121a") });
        const lab = new THREE.Mesh(new THREE.SphereGeometry(0.456, 28, 8, Math.PI / 2 - 0.62, 1.24, 0.5, 0.5), lm);
        lab.position.y = 0.03; lab.scale.set(0.97, 1, 0.97); lab.castShadow = false; g.add(lab);
      }
      head.add(g);
      break;
    }
    case "fedora": {
      const m = toonMat(look.hatColor ?? "#2b2b33");
      const g = new THREE.Group(); g.rotation.x = -0.07;
      g.add(outline(mesh(new THREE.CylinderGeometry(0.54, 0.54, 0.03, 36), m, 0, 0.27, 0), 0.025));
      g.add(outline(mesh(new THREE.CylinderGeometry(0.235, 0.285, 0.24, 28), m, 0, 0.39, 0), 0.03));
      g.add(mesh(new THREE.CylinderGeometry(0.29, 0.29, 0.07, 28), toonMat("#a8202f"), 0, 0.31, 0));
      head.add(g);
      break;
    }
    case "cap": {
      const m = toonMat(hc);
      const g = new THREE.Group();
      const d = dome(0.445, 1.22, m); d.position.y = 0.02; outline(d, 0.03); g.add(d);
      const vis = mesh(new THREE.CylinderGeometry(0.5, 0.5, 0.03, 24, 1, false, -0.85, 1.7), m, 0, 0.14, 0.03);
      vis.rotation.x = 0.0; outline(vis, 0.02); g.add(vis);
      g.add(mesh(new THREE.SphereGeometry(0.035, 12, 10), m, 0, 0.465, 0));
      head.add(g);
      break;
    }
    case "hair": {
      const m = toonMat(look.hair ?? "#3a2418");
      const g = new THREE.Group();
      const d = dome(0.437, 1.05, m); d.position.y = 0.02; d.rotation.x = -0.12; outline(d, 0.025); g.add(d);
      for (const [x, r] of [[-0.1, 0.07], [0, 0.085], [0.1, 0.07]] as [number, number][]) g.add(mesh(new THREE.SphereGeometry(r, 12, 10), m, x, 0.4, 0.17));
      head.add(g);
      break;
    }
  }
  const hatNodes = head.children.slice(hatFrom);
  if (look.halo) {
    const halo = mesh(new THREE.TorusGeometry(0.22, 0.032, 12, 40), glowMat("#ffd84a", 2.4), 0, 0.62, 0, false);
    halo.rotation.x = Math.PI / 2; halo.name = "halo"; head.add(halo);
  }
  const gl = look.glasses ?? "none";
  if (gl === "shades") {
    // small rounded-rectangle dark lenses with a thin frame, slightly reflective, at eye height (y ~0.04 on the face patch)
    const rr = (w: number, h: number, r: number) => {
      const s = new THREE.Shape(), x = -w / 2, y = -h / 2;
      s.moveTo(x + r, y); s.lineTo(x + w - r, y); s.quadraticCurveTo(x + w, y, x + w, y + r); s.lineTo(x + w, y + h - r);
      s.quadraticCurveTo(x + w, y + h, x + w - r, y + h); s.lineTo(x + r, y + h); s.quadraticCurveTo(x, y + h, x, y + h - r);
      s.lineTo(x, y + r); s.quadraticCurveTo(x, y, x + r, y); return s;
    };
    const frameG = geo("shade-frame", () => new THREE.ExtrudeGeometry(rr(0.152, 0.088, 0.024), { depth: 0.014, bevelEnabled: false }));
    const lensG = geo("shade-lens", () => new THREE.ExtrudeGeometry(rr(0.134, 0.07, 0.02), { depth: 0.012, bevelEnabled: false }));
    const glintG = geo("shade-glint", () => new THREE.PlaneGeometry(0.03, 0.012));
    const frameM = toonMat("#1d1d26");
    const lensM = SHADE_LENS ?? (SHADE_LENS = new THREE.MeshStandardMaterial({ color: "#07070c", metalness: 0.35, roughness: 0.3, emissive: "#0c1220", emissiveIntensity: 0.5 }));
    const glintM = new THREE.MeshBasicMaterial({ color: "#8fb4ff", transparent: true, opacity: 0.55 });
    for (const s of [-1, 1]) {
      const ph = s * 0.22, R = HEAD_R + 0.004, y = 0.028;
      const gp = new THREE.Group();
      gp.position.set(Math.sin(ph) * R, y, Math.cos(ph) * R); gp.rotation.y = ph; gp.rotation.x = -0.03; gp.scale.setScalar(0.82);
      gp.add(mesh(frameG, frameM, 0, 0, -0.003, false));
      gp.add(mesh(lensG, lensM, 0, 0, 0.0105, false));
      if (!cheap) { const gl1 = new THREE.Mesh(glintG, glintM); gl1.position.set(-0.03, 0.017, 0.0235); gl1.rotation.z = 0.5; gp.add(gl1); }
      head.add(gp);
      if (!cheap) {   // temple arm back along the head
        const arm = mesh(new THREE.BoxGeometry(0.012, 0.012, 0.12), frameM, s * 0.38, 0.045, 0.2, false); arm.rotation.y = s * -0.9; head.add(arm);
      }
    }
    head.add(mesh(new THREE.BoxGeometry(0.05, 0.012, 0.012), frameM, 0, 0.05, HEAD_R + 0.003, false));   // bridge
  } else if (gl === "round") {
    for (const s of [-1, 1]) {
      const r = mesh(new THREE.TorusGeometry(0.066, 0.01, 10, 28), toonMat("#15121a"), s * 0.088, 0.026, 0.408);
      r.rotation.y = s * 0.25; head.add(r);
    }
    head.add(mesh(new THREE.BoxGeometry(0.04, 0.01, 0.01), toonMat("#15121a"), 0, 0.04, 0.42));
  }

  // limbs (sleeves, thin outline so they read against the jacket)
  const ot = cheap ? 0 : 0.007, rad = cheap ? 6 : 12;
  const addArm = (s: number): Limb => {
    const sh = new THREE.Group(); sh.position.set(s * SH_X, SHOULDER_Y, 0); rig.add(sh);
    // Nov 17: thicker tapered sleeves; joint balls are exactly as wide as the tube (no bulge, no ring) so the elbow bends smoothly
    if (!cheap) sh.add(ball(0.031, limbMat, ot, 12, 10));
    sh.add(ttube(0.031, 0.028, L1 - 0.02, limbMat, ot, rad, 0, -L1 / 2, 0));
    const el = new THREE.Group(); el.position.y = -L1; sh.add(el);
    if (!cheap) el.add(ball(0.028, limbMat, ot, 10, 8));
    el.add(ttube(0.028, 0.025, L2 - 0.06, limbMat, ot, rad, 0, -(L2 - 0.06) / 2, 0));
    const hand = outline(mesh(geo(`hand${cheap}`, () => new THREE.SphereGeometry(0.058, cheap ? 8 : 16, cheap ? 6 : 12)), skinMat, 0, -L2, 0), cheap ? 0.008 : 0.01);
    el.add(hand);
    return { sh, el, hand, s, sy: SHOULDER_Y, l1: L1, l2: L2 };
  };
  const armR = addArm(1), armL = addArm(-1);

  const addLeg = (s: number) => {
    const hip = new THREE.Group(); hip.name = "hip"; hip.position.set(s * HIP_X, HIP_Y, 0); rig.add(hip);
    const lcol = jersey ? legLit : shade(legCol, 0.4);
    const lm = toonMat(lcol, { emissive: lcol, emissiveIntensity: 0.3 });
    const um = jersey ? skinMat : lm;   // bare legs below the shorts
    const pw = sportTop ? 1.6 : 1;   // Dec 1 R1: sport pants are real trouser legs (thicker), not bare sticks
    if (!cheap) hip.add(ball(0.032 * pw, um, ot, 10, 8));
    hip.add(tube(0.03 * pw, 0.26 * sl, um, ot, rad, 0, -0.14 * sl, 0));
    const knee = new THREE.Group(); knee.position.y = -0.28 * sl; hip.add(knee);
    if (!cheap) knee.add(ball(0.03 * pw, um, ot, 10, 8));
    knee.add(tube(0.028 * pw, 0.2 * sl, um, ot, rad, 0, -0.11 * sl, 0));
    const foot = ball(0.052, lm, ot, cheap ? 8 : 14, cheap ? 6 : 10, 0, -0.255 * sl, 0.035); foot.scale.set(0.9, 0.65, 1.5); foot.name = "foot"; knee.add(foot);
    if (sportTop && !cheap) { const stripeCol = Math.abs(lum(trimCol) - lum(legCol)) < 0.25 ? look.body : trimCol, tm2 = toonMat(stripeCol, { emissive: stripeCol, emissiveIntensity: 0.35 }); hip.add(mesh(new THREE.BoxGeometry(0.014, 0.36 * sl, 0.06), tm2, s * 0.05, -0.16 * sl, 0, false)); }   // pants side stripe
    if (jersey) {
      // wide shorts down to the knee, side stripe, long sock
      const sm = toonMat(lcol, { emissive: lcol, emissiveIntensity: 0.3 });
      const tm = toonMat(trimCol, { emissive: trimCol, emissiveIntensity: 0.35 });
      const sh = outline(mesh(new THREE.CylinderGeometry(0.12, 0.145, 0.31 * sl, cheap ? 12 : 20), sm, 0, -0.115 * sl, 0), 0.02);
      hip.add(sh);
      if (!cheap) {
        hip.add(mesh(new THREE.BoxGeometry(0.014, 0.26 * sl, 0.06), tm, s * 0.135, -0.12 * sl, 0, false));
        const cuff = mesh(new THREE.TorusGeometry(0.143, 0.011, 6, 22), tm, 0, -0.268 * sl, 0, false); cuff.rotation.x = Math.PI / 2; hip.add(cuff);
        const sock = ball(0.001, tm, 0); sock.geometry = geo(`sock|${sl}`, () => new THREE.CylinderGeometry(0.036, 0.033, 0.11 * sl, 14));
        sock.position.y = -0.1 * sl; sock.scale.setScalar(1);
        knee.add(sock);
        const sockOutline = new THREE.Mesh(geo(`socko|${sl}`, () => new THREE.CylinderGeometry(0.036 + ot, 0.033 + ot, 0.11 * sl + ot * 2, 14)), INK_MAT); sock.add(sockOutline);
        const band = mesh(new THREE.TorusGeometry(0.036, 0.007, 5, 16), toonMat(lcol), 0, -0.06 * sl, 0, false); band.rotation.x = Math.PI / 2; knee.add(band);
      }
    }
    return { hip, knee };
  };
  const legR = addLeg(1), legL = addLeg(-1);

  // shovel (dig only), held in both hands
  const shovel = new THREE.Group(); shovel.visible = false; rig.add(shovel);
  {
    const wood = toonMat("#8a5a2b"), steel = toonMat("#9aa3ad");
    shovel.add(mesh(new THREE.CylinderGeometry(0.024, 0.024, 1.25, 8), wood, 0, -0.2, 0));
    shovel.add(mesh(new THREE.BoxGeometry(0.16, 0.03, 0.03), wood, 0, 0.43, 0));
    const blade = outline(mesh(new THREE.BoxGeometry(0.22, 0.3, 0.02), steel, 0, -0.9, 0), 0.02); shovel.add(blade);
  }

  const setArm = (a: Limb, s: number, shx: number, shz: number, elx = 0, elz = 0, shy = 0) => {
    a.sh.rotation.set(shx, shy, shz * s); a.el.rotation.set(elx, 0, elz * s);
  };
  const tgt = new THREE.Vector3(), pole = new THREE.Vector3();

  // ---- motion helpers (all deterministic, driven by t only)
  const cl01 = (x: number) => Math.min(1, Math.max(0, x));
  const S = (x: number) => { x = cl01(x); return x * x * (3 - 2 * x); };
  const seg = (u: number, a: number, b: number) => S((u - a) / (b - a));
  const mixn = (a: number, b: number, k: number) => a + (b - a) * k;
  /** keyframes [u, v1, v2...] sorted by u, eased in/out between keys; first and last rows should match for a loop */
  const kfv = (u: number, rows: number[][]): number[] => {
    if (u <= rows[0][0]) return rows[0].slice(1);
    for (let i = 0; i < rows.length - 1; i++) {
      const A = rows[i], B = rows[i + 1];
      if (u <= B[0]) { const k = S((u - A[0]) / (B[0] - A[0])); return A.slice(1).map((v, j) => v + (B[j + 1] - v) * k); }
    }
    return rows[rows.length - 1].slice(1);
  };
  const drop = (a: number, b: number) => 0.28 * sl * (1 - Math.cos(a)) + 0.255 * sl * (1 - Math.cos(b - a));
  /** both legs: thigh forward a, knee bend b; returns how far the rig must sink so the feet stay on the floor */
  const legs2 = (a: number, b: number, spread = 0.06) => {
    legR.hip.rotation.x = -a; legL.hip.rotation.x = -a; legR.knee.rotation.x = b; legL.knee.rotation.x = b;
    legR.hip.rotation.z = spread; legL.hip.rotation.z = -spread;
    return drop(a, b);
  };
  /** hand to (x outward on the arm's own side, y, z) in rig space, elbow bending toward the pole */
  // Dec 17 (pf10, bigmac shot 2 hero_idle limb 0.044): a ONE-HANDED act (eat: the right hand carries the food, the left rests; phone) mirrors its arms when the shot's camera stands on his other side, so the working hand is the one the lens sees (the gate's limb measure and a viewer both ignore a hand behind his torso). The caller (worldpic) sets root.userData.mirrorArms once per shot
  let mirror = false;
  const hand = (a0: Limb, x: number, y: number, z: number, px = 1, py = -0.4, pz = -0.6) => {
    const a = mirror ? (a0 === armR ? armL : armR) : a0;
    // Nov 17: the elbow always bends down and back (px/py/pz kept for the callers but only nudge it), never outward or toward the camera
    tgt.set(a.s * x, y, z); pole.set(a.s * (0.25 + 0.08 * Math.min(px, 2)), -1, -0.45 + 0.1 * Math.max(-1, Math.min(0, pz))); reach(a, tgt, pole);
  };
  const jprof = (u: number, a1: number, a2: number, a3: number, a4: number, H: number) => {
    let c = 0, y = 0, air = 0;
    if (u < a1) c = S(u / a1);
    else if (u < a2) c = 1 - S((u - a1) / (a2 - a1));
    else if (u < a3) { const w = (u - a2) / (a3 - a2); y = H * 4 * w * (1 - w); air = Math.sin(Math.PI * w); }
    else if (u < a4) c = Math.sin(Math.PI * (u - a3) / (a4 - a3));
    return { c, y, air };
  };
  const jumpBody = (p: { c: number; y: number; air: number }) => {
    legs2(0.95 * p.c + 0.65 * p.air, 1.6 * p.c + 1.1 * p.air);
    rig.position.y += p.y - drop(0.95 * p.c, 1.6 * p.c);
    body.scale.x *= 1 + 0.07 * p.c; body.scale.z *= 1 + 0.07 * p.c; body.scale.y *= 1 - 0.08 * p.c;
    head.position.y -= 0.03 * p.c;
  };

  let curExpr = "", curBlink = false;
  const set = (t: number, pose: Pose, expr: Expr, blink = false) => {
    // face (extras only draw two expressions: happy / flat)
    let fe: Expr = expr;
    if (cheap && !EAT.has(expr)) fe = (expr === "smile" || expr === "grin" || expr === "laugh" || expr === "wink" || expr === "smug") ? "grin" : "neutral";
    const fb = cheap ? false : blink; if (EAT.has(fe) && fe !== "sip" && fe !== "gulp") blink = false;
    if (curExpr !== fe || curBlink !== fb) { (face.material as THREE.Material) = faceMat(fe, fb, faceHalo); curExpr = fe; curBlink = fb; }
    mirror = !!root.userData.mirrorArms && (pose === "eat" || pose === "phone");
    // reset
    rig.position.set(0, 0, 0); rig.rotation.set(0, 0, 0); rig.scale.set(1, 1, 1);
    head.position.set(0, HEAD_Y, 0);
    head.rotation.set(0, 0, 0); head.scale.set(1, 1, 1);
    shovel.visible = false;
    legR.hip.position.set(HIP_X, HIP_Y, 0); legL.hip.position.set(-HIP_X, HIP_Y, 0);
    legR.hip.rotation.set(0, 0, 0); legL.hip.rotation.set(0, 0, 0); legR.knee.rotation.set(0, 0, 0); legL.knee.rotation.set(0, 0, 0);
    const breath = Math.sin(t * 2.2);
    rig.position.y = breath * 0.008;
    body.scale.set(1 + breath * 0.012, 1 + breath * 0.02, 1 + breath * 0.012);
    head.position.y = HEAD_Y + Math.sin(t * 2.2 + 0.6) * 0.01;
    head.rotation.z = Math.sin(t * 1.3) * 0.025;
    head.rotation.y = Math.sin(t * 0.9) * 0.05;
    const halo = head.getObjectByName("halo");
    if (halo) halo.position.y = 0.62 + Math.sin(t * 3) * 0.02;

    switch (pose) {
      case "stand":
        setArm(armR, 1, 0.05, 0.14, 0, 0); setArm(armL, -1, 0.05, 0.14, 0, 0);
        break;
      case "sit": {
        // thighs forward, shins down, hands resting on the knees
        legR.hip.rotation.x = -Math.PI / 2 + 0.04; legL.hip.rotation.x = -Math.PI / 2 + 0.04;
        legR.knee.rotation.x = Math.PI / 2 - 0.04; legL.knee.rotation.x = Math.PI / 2 - 0.04;
        legR.hip.rotation.z = 0.1; legL.hip.rotation.z = -0.1;
        legR.hip.position.set(HIP_X + 0.015, HIP_Y + 0.09, 0.03); legL.hip.position.set(-HIP_X - 0.015, HIP_Y + 0.09, 0.03);
        const tw = Math.sin(t * 1.7) * 0.01;
        for (const a of [armR, armL]) {
          tgt.set(a.s * 0.2, 0.78 + (HIP_Y - 0.55) + tw, 0.24 + 0.14 * (sl - 1)); pole.set(a.s * 0.4, -1, -0.5);
          reach(a, tgt, pole);
        }
        break;
      }
      case "cheer": {
        // calmer: a natural V with slightly bent elbows, a little bounce
        const b = Math.abs(Math.sin(t * 7));
        rig.position.y += b * 0.05;
        const w = Math.sin(t * 7) * 0.05;
        hand(armR, 0.56 + w, SHOULDER_Y + 0.5, 0.05, 1, -1, -0.5);
        hand(armL, 0.56 - w, SHOULDER_Y + 0.5, 0.05, 1, -1, -0.5);
        legR.hip.rotation.z = 0.06; legL.hip.rotation.z = -0.06;
        break;
      }
      case "wave": {
        hand(armR, 0.5 + Math.sin(t * 9) * 0.09, SHOULDER_Y + 0.4, 0.1, 1, -1, -0.5);
        setArm(armL, -1, 0.05, 0.14, 0, 0);
        head.rotation.z += -0.05;
        break;
      }
      case "point": {
        // pointing out to the side and a little forward (never into the lens)
        hand(armR, 0.8, SHOULDER_Y - 0.04, 0.22, 1, -1, -0.5);
        setArm(armL, -1, 0.05, 0.14, 0, 0);
        head.rotation.y += -0.12;
        break;
      }
      case "walk": {
        const ph = t * 6.5, sw = Math.sin(ph);
        rig.position.y += Math.abs(Math.cos(ph)) * 0.035;
        const amp = 0.62 / Math.sqrt(sl);
        legR.hip.rotation.x = sw * amp; legL.hip.rotation.x = -sw * amp;
        legR.knee.rotation.x = Math.max(0, -Math.cos(ph)) * 0.7 + 0.05; legL.knee.rotation.x = Math.max(0, Math.cos(ph)) * 0.7 + 0.05;
        setArm(armR, 1, -sw * 0.6, 0.1, -0.35, 0); setArm(armL, -1, sw * 0.6, 0.1, -0.35, 0);
        rig.rotation.y = sw * 0.06;
        break;
      }
      case "walk_up": {   // Dec 7 round 6: walking toward the thing with the head tipped back, looking UP at it (arms swing; never an arm held out to "present")
        const ph = t * 6.5, sw = Math.sin(ph);
        rig.position.y += Math.abs(Math.cos(ph)) * 0.035;
        const amp = 0.62 / Math.sqrt(sl);
        legR.hip.rotation.x = sw * amp; legL.hip.rotation.x = -sw * amp;
        legR.knee.rotation.x = Math.max(0, -Math.cos(ph)) * 0.7 + 0.05; legL.knee.rotation.x = Math.max(0, Math.cos(ph)) * 0.7 + 0.05;
        setArm(armR, 1, -sw * 0.6, 0.1, -0.35, 0); setArm(armL, -1, sw * 0.6, 0.1, -0.35, 0);
        rig.rotation.y = sw * 0.06; head.rotation.x += -0.42 + 0.04 * Math.sin(ph * 0.5); head.rotation.y += Math.sin(t * 1.3) * 0.08;
        break;
      }
      case "dig": {
        const sw = Math.sin(t * 3.2);
        rig.rotation.x = 0.1 + sw * 0.04;
        shovel.visible = true;
        shovel.position.set(0, 1.04 + G * 0.9 + sw * 0.03, 0.44);
        shovel.rotation.set(-0.5 - sw * 0.3, 0, 0);
        shovel.updateMatrix();
        // both hands on the shaft: upper hand near the handle, lower hand lower down
        const grips: [number, number][] = [[0.22, 1], [-0.1, -1]];
        for (const a of [armR, armL]) {
          const g = a.s === 1 ? grips[0] : grips[1];
          tgt.set(a.s * 0.045, g[0], 0).applyMatrix4(shovel.matrix);
          pole.set(a.s * 0.35, -1, -0.3);
          reach(a, tgt, pole);
        }
        legR.hip.rotation.x = -0.12; legL.hip.rotation.x = 0.15; legR.knee.rotation.x = 0.12; legL.knee.rotation.x = 0.1;
        break;
      }
      case "shrug": {
        const up = (Math.sin(t * 4) * 0.5 + 0.5) * 0.08;
        for (const a of [armR, armL]) hand(a, 0.5, SHOULDER_Y - 0.32 + up, 0.2, 1, -1, -0.5);
        head.rotation.z += 0.09; head.position.y -= 0.03;
        break;
      }
      case "jump": {
        const u = ((t / 0.9) % 1 + 1) % 1, p = jprof(u, 0.2, 0.32, 0.76, 0.92, 0.5);
        jumpBody(p);
        const upk = seg(u, 0.3, 0.42) * (1 - seg(u, 0.68, 0.78));
        for (const a of [armR, armL]) setArm(a, a.s, 0.7 * p.c * (1 - upk) + 0.1, mixn(0.25, Math.PI - 0.75, upk), -0.3 * (1 - upk), 0);
        head.rotation.x += -0.12 * p.air + 0.1 * p.c;
        break;
      }
      case "dunk": {
        const u = ((t / 1.1) % 1 + 1) % 1, p = jprof(u, 0.22, 0.34, 0.74, 0.9, 0.55);
        jumpBody(p);
        const SY = SHOULDER_Y;
        const r = kfv(u, [[0, 0.3, SY - 0.35, -0.1], [0.22, 0.3, SY - 0.4, -0.25], [0.36, 0.5, SY + 0.3, 0.0], [0.47, 0.52, SY + 0.58, 0.1], [0.55, 0.52, SY + 0.6, 0.12],
          [0.62, 0.22, SY - 0.12, 0.58], [0.74, 0.2, SY - 0.38, 0.45], [0.9, 0.28, SY - 0.4, 0.05], [1, 0.3, SY - 0.35, -0.1]]);
        hand(armR, r[0], r[1], r[2], 1, 0, -0.4);
        const upk = seg(u, 0.3, 0.44) * (1 - seg(u, 0.7, 0.8));
        setArm(armL, -1, 0.5 * p.c * (1 - upk), mixn(0.25, 1.9, upk), -0.2, 0);
        rig.rotation.x = 0.08 * p.air;
        head.rotation.x += seg(u, 0.5, 0.62) * 0.2 - 0.1 * p.air;
        break;
      }
      case "carry": {   // Dec 7 WORLD acts: walking with a thing held in both hands in front of the chest (the held prop follows the hands)
        const ph = t * 6.5, sw = Math.sin(ph), amp = 0.55 / Math.sqrt(sl);
        rig.position.y += Math.abs(Math.cos(ph)) * 0.035;
        legR.hip.rotation.x = sw * amp; legL.hip.rotation.x = -sw * amp;
        legR.knee.rotation.x = Math.max(0, -Math.cos(ph)) * 0.65 + 0.05; legL.knee.rotation.x = Math.max(0, Math.cos(ph)) * 0.65 + 0.05;
        // Dec 11 w27 (cloud 48914348481: ending_presenting, a carry's hands were steady on his chest, limb 0.05-0.11 < 0.15): what he carries bobs with his steps (up and down once a stride, a little forward and back), as a real carried crate does. Dec 11 w28: 0.09 -> 0.11 (the gate's 5 samples over 0.6 s see >= 1.7 x the amplitude whatever the phase: 0.19 >= 0.15)
        // Dec 16 idle (spam shot 15, idleEnd 0.126 < 0.18 at the END window of a shot, a carry: both hands bobbed TOGETHER, so the pair-relative hand path the gate's idle measure reads was ~0): the crate rolls in his hands with the stride, the hands take it in turn (one forward while the other comes back, one up while the other dips), as a real two-handed carry does
        const hs = 0.07 * sw, hc = 0.045 * Math.cos(ph);
        hand(armR, 0.2, SHOULDER_Y - 0.5 + 0.11 * sw + hc, 0.42 + 0.05 * Math.cos(ph) + hs, 1, -0.6, -0.4); hand(armL, 0.2, SHOULDER_Y - 0.5 + 0.11 * sw - hc, 0.42 + 0.05 * Math.cos(ph) - hs, 1, -0.6, -0.4);
        rig.rotation.x = 0.06; rig.rotation.y = sw * 0.05; head.rotation.y += Math.sin(t * 1.5) * 0.05;
        break;
      }
      case "walk_point": {   // walking with one arm out pointing at the thing he is showing (legs + the other arm swing)
        const ph = t * 6.5, sw = Math.sin(ph), amp = 0.62 / Math.sqrt(sl);
        rig.position.y += Math.abs(Math.cos(ph)) * 0.035;
        legR.hip.rotation.x = sw * amp; legL.hip.rotation.x = -sw * amp;
        legR.knee.rotation.x = Math.max(0, -Math.cos(ph)) * 0.7 + 0.05; legL.knee.rotation.x = Math.max(0, Math.cos(ph)) * 0.7 + 0.05;
        hand(armR, 0.62, SHOULDER_Y + 0.05 + 0.03 * Math.sin(ph * 0.5), 0.5, 1, -1, -0.5);
        setArm(armL, -1, sw * 0.6, 0.1, -0.35, 0);
        rig.rotation.y = sw * 0.05; head.rotation.y += -0.1;
        break;
      }
      case "walk_pointl": {   // the same with the LEFT arm out (the one on the object's side when he walks the other way)
        const ph = t * 6.5, sw = Math.sin(ph), amp = 0.62 / Math.sqrt(sl);
        rig.position.y += Math.abs(Math.cos(ph)) * 0.035;
        legR.hip.rotation.x = sw * amp; legL.hip.rotation.x = -sw * amp;
        legR.knee.rotation.x = Math.max(0, -Math.cos(ph)) * 0.7 + 0.05; legL.knee.rotation.x = Math.max(0, Math.cos(ph)) * 0.7 + 0.05;
        hand(armL, 0.62, SHOULDER_Y + 0.05 + 0.03 * Math.sin(ph * 0.5), 0.5, 1, -1, -0.5);
        setArm(armR, 1, -sw * 0.6, 0.1, -0.35, 0);
        rig.rotation.y = sw * 0.05; head.rotation.y += 0.1;
        break;
      }
      case "pickup": {   // round 11: a real reach-and-lift: he bends to the thing, both hands go down to it and come up to his chest with it (a 1.5 s cycle; the hands travel ~0.6 hero units each way)
        const lift0 = 0.5 - 0.5 * Math.cos(t * 4.2), lift = lift0 * lift0, bend = 1 - lift;      // Dec 12 w46 (krispykreme w45 sheet: gate frames land mid-lift = upright, hands by his sides, over a donut on a low block): the lift dwells at the bottom (squared: 70% of the 1.5 s cycle with the hands within 0.25 of the lowest point, was 50%)
        const d = legs2(0.55 + 0.4 * bend, 0.9 + 0.7 * bend, 0.08);      // Dec 11 w19 (switch w18 sheet: he bent at the tower base and the owner saw the top of his head): the dip comes from the KNEES (more knee, less hip hinge), the head stays up
        rig.position.y += -d; rig.rotation.x = 0.3 + 0.3 * bend;      // Dec 12 w45: less torso lean (0.3 + 0.3 * bend -> 0.3 + 0.1 * bend): the lean tilts the arms' frame forward and cancelled the reach (world arm angle 2-19 deg at the bottom)
        // Dec 11 w26 (redbull w25 shot 14: idle at the end of a pickup, idleEnd 0.07 < 0.18: both hands rose and fell TOGETHER, so the pair-relative hand path the gate measures was ~0): one hand leads (the right takes hold first, the left follows 0.19 s later) and the grip settles by a few cm
        const liftL = 0.5 - 0.5 * Math.cos(t * 4.2 - 0.8), gw = 0.2 * Math.sin(t * 7), gz = 0.12 * Math.sin(t * 7 + 1.2);      // Dec 16 idle (barbie shot 10 hero_idle limb 0.113, spam shot 15 idle idleEnd 0.126: both frames in the bottom DWELL of the squared lift, where only the 0.1 grip settle moved the hands): the grip works the piece in turn, hands sliding fore-aft against each other too (the way the place tamps), so the dwell is work at every phase of a 0.6 s window
        // Dec 12 w45 (WORLD w42 oreo: the pickup bottom read as standing with arms down, hands 28 deg from vertical): at the bottom of the lift the hands reach well FORWARD of the shoulder (z 0.46 -> 0.84) and down to the crate, so the arm is > 40 deg from vertical and he is visibly bending to the thing
        hand(armR, 0.2, HIP_Y - 0.4 + 0.62 * lift + gw, 0.46 + 0.6 * (1 - lift) + 0.1 * bend + gz, 1, -0.6, -0.4); hand(armL, 0.2, HIP_Y - 0.4 + 0.62 * liftL - gw, 0.46 + 0.6 * (1 - liftL) + 0.1 * (1 - liftL) - gz, 1, -0.6, -0.4);
        head.rotation.x += -0.3 - 0.5 * bend;      // w19: net head pitch is ~11 degrees UP at the deepest point (the face reads from a lens above him)    //      // Dec 11 back_view (mms sheet: he bent over and the lens saw the top of his head): the head counter-pitches with the bend, so at the deepest point it is ~10 degrees down, not 31 (the face stays on the lens)
        break;
      }
      case "place": {   // reaching forward and up to set the thing down on top of a stack (a push every 0.9 s)
        const u = 0.5 - 0.5 * Math.cos(t * 7), ry = root.userData.reachY as number | undefined;
        // Dec 11 w25 (mms w24 shots 3 / 4 / 7 / 13: hands 0.27-0.68 hero units from the tower, "presenting" + hero_idle at every phase): the hands rode at shoulder height + 0.1..0.3 whatever the tower, so a one- or two-copy tower
        // (top ~1.2 m) was 2 m below them. The caller (worldpic) may give the hand height (hero units above the floor) of the tower's top: he bends the knees and leans to it, the hands push down onto it
        if (ry === undefined) {
          const wb0 = 0.11 * Math.sin(t * 7);      // Dec 11 w28 (cloud 48920354141, mms ending_presenting limb 0.042 / hero_idle 0.093 at a place window): the gate's 5 samples over 0.6 s see only 1.7 x the tamp's amplitude at the worst phase, 0.05 gave 0.09; 0.11 gives >= 0.19 (>= 0.15) at every phase
          hand(armR, 0.2, SHOULDER_Y + 0.1 + 0.2 * u + wb0, 0.42 + 0.1 * u, 1, -0.6, -0.4); hand(armL, 0.2, SHOULDER_Y + 0.1 + 0.2 * u - wb0, 0.42 + 0.1 * u, 1, -0.6, -0.4);
          legR.hip.rotation.x = 0.15; legL.hip.rotation.x = -0.1; legR.knee.rotation.x = 0.1;
          rig.rotation.x = 0.1 + 0.1 * u; head.rotation.x += -0.08;      // Dec 11 back_view: the head looks up at the stack, it no longer nods down onto it (was +0.12: 20 degrees of crown towards the lens)
        } else {
          const want = ry + 0.04 * u, b = Math.max(0, Math.min(1, (PLACE_B0 - want) / PLACE_BR)), d = legs2(0.1 + 0.6 * b, 0.1 + 1.0 * b, 0.07);
          rig.position.y += -d; rig.rotation.x = 0.1 + 0.1 * u + PLACE_LEAN * b;
          // Dec 11 w26 (redbull w25 shot 13: idle at the end of a place, idleEnd 0: the two hands pushed down together, so the pair-relative path was ~0): the hands tamp the piece in turn (right down while the left lifts, +-5 cm, one 0.9 s beat)
          const wb = 0.11 * Math.sin(t * 7);      // Dec 11 w28: 0.05 -> 0.11, see the tamp above (the hands stay within 0.2 of the tower's top)
          hand(armR, 0.2, want + d + 0.06 + 0.25 * b + wb, 0.42 + 0.1 * u, 1, -0.6, -0.4); hand(armL, 0.2, want + d + 0.06 + 0.25 * b - wb, 0.42 + 0.1 * u, 1, -0.6, -0.4);
          head.rotation.x += -0.08 - 0.45 * b;      // the head counter-pitches with the bend like the pickup (the face stays on the lens)
        }
        break;
      }
      case "run": {
        const ph = t * 11, sw = Math.sin(ph);
        const amp = 1.0 / Math.sqrt(sl);
        legR.hip.rotation.x = sw * amp; legL.hip.rotation.x = -sw * amp;
        legR.knee.rotation.x = Math.max(0, -Math.cos(ph)) * 1.7 + 0.25; legL.knee.rotation.x = Math.max(0, Math.cos(ph)) * 1.7 + 0.25;
        rig.position.y += Math.abs(Math.cos(ph)) * 0.07 + 0.03;
        rig.rotation.x = 0.3; rig.rotation.y = sw * 0.12;
        setArm(armR, 1, -sw * 1.0, 0.12, -1.4, 0); setArm(armL, -1, sw * 1.0, 0.12, -1.4, 0);
        head.rotation.x += -0.2;
        break;
      }
      case "dribble": {
        const ph = t * 12.566, k = 0.5 + 0.5 * Math.cos(ph);   // 0.5 s per bounce, k=1 hand high
        const d = legs2(0.95, 1.6, 0.12);
        rig.position.y += -d + (k - 0.5) * 0.03;
        rig.rotation.x = 0.3; rig.rotation.y = -0.2;
        hand(armR, 0.42, HIP_Y + 0.08 - 0.34 * (1 - k) - d * 0.5, 0.3 + 0.1 * (1 - k), 1.5, -0.2, -0.3);
        setArm(armL, -1, -0.5, 0.85, -0.9, 0);
        head.rotation.x += 0.12 + 0.03 * Math.sin(ph); head.rotation.y += 0.2;
        break;
      }
      case "shoot": {
        const u = ((t / 1.2) % 1 + 1) % 1, p = jprof(u, 0.22, 0.38, 0.78, 0.92, 0.22);
        jumpBody(p);
        const SY = SHOULDER_Y, HY = HEAD_Y;
        const r = kfv(u, [[0, 0.14, SY - 0.28, 0.38], [0.22, 0.15, SY - 0.4, 0.34], [0.38, 0.14, SY + 0.05, 0.42], [0.55, 0.12, HY + 0.4, 0.28], [0.64, 0.1, HY + 0.46, 0.4], [0.78, 0.12, HY + 0.1, 0.5], [0.92, 0.14, SY - 0.3, 0.4], [1, 0.14, SY - 0.28, 0.38]]);
        for (const a of [armR, armL]) hand(a, r[0], r[1], r[2], 1.2, 0.2, -0.3);
        head.rotation.x += -0.15 * seg(u, 0.4, 0.55) * (1 - seg(u, 0.8, 0.92));
        break;
      }
      case "throw": {
        const u = ((t / 1.4) % 1 + 1) % 1;
        const r = kfv(u, [[0, 0.05, 0.14, -0.1, 0, 0], [0.3, 2.0, 0.35, -1.3, 0.5, -0.2], [0.38, 2.15, 0.3, -1.4, 0.6, -0.3], [0.5, 3.8, 0.15, -0.1, -0.35, 0.25],
          [0.78, 5.5, 0.2, -0.2, -0.5, 0.3], [1, 0.05 + Math.PI * 2, 0.14, -0.1, 0, 0]]);
        setArm(armR, 1, r[0], r[1], r[2], 0);
        rig.rotation.y = r[3]; rig.rotation.x = r[4];
        setArm(armL, -1, -0.9 + 0.5 * seg(u, 0.4, 0.5), 0.4, -0.4, 0);
        legR.hip.rotation.x = 0.25 * seg(u, 0.3, 0.5); legL.hip.rotation.x = -0.3 * seg(u, 0.3, 0.5);
        legL.knee.rotation.x = 0.2 * seg(u, 0.3, 0.5);
        head.rotation.y += -0.2;
        break;
      }
      case "play_pad": {      // Dec 11: playing a handheld console: both hands hold its sides and steer it (it tilts left / right: the hands rise and fall in opposite directions, the body leans into the tilt), thumbs press; every ~4 s a win beat: he leans back
        const SY = SHOULDER_Y, tilt = Math.sin(t * 3.6), u = (((t / 4) % 1) + 1) % 1, win = u > 0.78 && u < 0.97 ? Math.sin(Math.PI * (u - 0.78) / 0.19) : 0, thumb = (o: number) => 0.03 * Math.max(0, Math.sin(t * 20 + o));
        hand(armR, 0.3, SY - 0.55 - 0.24 * tilt + thumb(0) + 0.1 * win, 0.42 - 0.1 * win, 2, -0.3, -0.2);
        hand(armL, 0.3, SY - 0.55 + 0.24 * tilt + thumb(2.2) + 0.1 * win, 0.42 - 0.1 * win, 2, -0.3, -0.2);
        rig.rotation.z = -tilt * 0.1; rig.rotation.x = 0.08 - 0.2 * win; head.rotation.x += 0.0 - 0.25 * win;      // Dec 11 w18 (switch w17: head bowed 15 deg over the pad, the lens saw hair): the face stays on the lens, his eyes (not his crown) go to the console head.rotation.z += tilt * 0.06;
        break;
      }
      case "type": {
        const SY = SHOULDER_Y, ph = t * 24;
        const bob = (o: number) => 0.035 * Math.max(0, Math.sin(ph + o));
        hand(armR, 0.2 + 0.03 * Math.sin(t * 5), SY - 0.55 + bob(0) * 1.6, 0.4, 2, -0.3, -0.2);
        hand(armL, 0.2 + 0.03 * Math.sin(t * 5 + 2), SY - 0.55 + bob(2.4) * 1.6, 0.4, 2, -0.3, -0.2);
        rig.rotation.x = 0.1; head.rotation.x += 0.25 + 0.02 * Math.sin(t * 9); head.rotation.y += Math.sin(t * 2) * 0.06;
        break;
      }
      case "eat": {      // Dec 17 (pf10): the free hand rubs his belly while he chews (a circle, 1.5 Hz): a front view hides the working hand over his face (the gate's seen-hand test), so the seen hand must still move (bigmac shot 2 limb 0.044 with the rest hand static)
        const u = ((t / 1.0) % 1 + 1) % 1, SY = SHOULDER_Y, HY = HEAD_Y;
        const r = kfv(u, [[0, 0.22, SY - 0.38, 0.38], [0.3, 0.06, HY - 0.15, 0.5], [0.6, 0.06, HY - 0.15, 0.5], [0.9, 0.22, SY - 0.38, 0.38], [1, 0.22, SY - 0.38, 0.38]]);
        hand(armR, r[0], r[1], r[2], 1, -0.3, -0.6);
        { const ph = t * 9.4; hand(armL, 0.1 + 0.07 * Math.cos(ph), SY - 0.5 + 0.1 * Math.sin(ph), 0.3, 1, -0.5, -0.5); }
        const chew = seg(u, 0.3, 0.4) * (1 - seg(u, 0.88, 1.0));
        head.rotation.x += chew * (0.04 + Math.sin(t * 22) * 0.05) - 0.08 * seg(u, 0.1, 0.3) * (1 - seg(u, 0.6, 0.9));
        head.position.y -= chew * Math.abs(Math.sin(t * 11)) * 0.02;
        rig.rotation.x = 0.04;
        break;
      }
      case "talk": {
        // hands gesture in front of the belly / chest, below the chin, modest z, elbows down and back
        const SY = SHOULDER_Y, ph = t * 4.8;
        hand(armR, 0.30 + 0.08 * Math.sin(ph), SY - 0.40 + 0.12 * Math.sin(ph * 2 + 0.4), 0.27 + 0.05 * Math.cos(ph), 1, -1, -0.5);
        hand(armL, 0.28 + 0.06 * Math.sin(ph + 2.2), SY - 0.50 + 0.08 * Math.sin(ph * 2 + 2.6), 0.24 + 0.04 * Math.cos(ph + 2.2), 1, -1, -0.5);
        head.rotation.x += Math.sin(ph * 2) * 0.05; head.rotation.y += Math.sin(ph * 0.5) * 0.12; rig.rotation.y = Math.sin(ph * 0.5) * 0.07;
        break;
      }
      case "phone": {
        const SY = SHOULDER_Y, HY = HEAD_Y;
        hand(armR, 0.5, HY - 0.1 + Math.sin(t * 3) * 0.008, 0.06, 1.2, -0.3, -0.6);
        hand(armL, 0.1 + 0.03 * Math.sin(t * 1.8), SY - 0.45, 0.32, 1, -0.5, -0.4);
        head.rotation.z += -0.12; head.position.x = 0.03; head.rotation.x += Math.sin(t * 5) * 0.035; head.rotation.y += Math.sin(t * 2.4) * 0.05;
        break;
      }
      case "count": {
        const SY = SHOULDER_Y, ph = t * 20;
        hand(armL, 0.0, SY - 0.45, 0.4, 1.5, -0.4, -0.3);
        hand(armR, 0.05 + 0.1 * Math.sin(ph), SY - 0.4 + 0.08 * Math.max(0, Math.sin(ph * 0.5 + 1)), 0.44, 1.5, -0.4, -0.3);
        head.rotation.x += 0.22 + Math.sin(t * 4) * 0.03; head.rotation.y += Math.sin(t * 1.5) * 0.08;
        break;
      }
      case "dance": {
        const ph = t * 10.47, sw = Math.sin(ph / 2);   // 0.6 s per bounce
        const bn = Math.abs(sw);
        const d = legs2(0.25 + 0.3 * (1 - bn), 0.5 + 0.7 * (1 - bn), 0.1);
        legR.hip.rotation.x = -0.25 - 0.3 * Math.max(0, sw); legL.hip.rotation.x = -0.25 - 0.3 * Math.max(0, -sw);
        rig.position.y += -d + bn * 0.06 - 0.02;
        rig.position.x = sw * 0.07; rig.rotation.z = sw * 0.1; rig.rotation.y = sw * 0.25;
        const aR = 0.5 + 0.5 * Math.sin(ph / 2 + 1.6), aL = 1 - aR;
        setArm(armR, 1, 0.1 - 0.5 * aR, mixn(0.3, 2.3, aR), -0.3 - 1.0 * (1 - aR), 0); setArm(armL, -1, 0.1 - 0.5 * aL, mixn(0.3, 2.3, aL), -0.3 - 1.0 * (1 - aL), 0);
        head.rotation.z += -sw * 0.12;
        break;
      }
      case "fistpump": {
        const u = ((t / 1.3) % 1 + 1) % 1, SY = SHOULDER_Y, HY = HEAD_Y;
        const r = kfv(u, [[0, 0.5, SY + 0.4, 0.15, 0], [0.12, 0.52, SY + 0.5, 0.15, 0], [0.22, 0.25, SY - 0.45, 0.3, 1], [0.34, 0.52, SY + 0.5, 0.15, 0], [0.44, 0.25, SY - 0.45, 0.3, 1],
          [0.6, 0.52, SY + 0.48, 0.15, 0.2], [0.8, 0.5, SY + 0.42, 0.15, 0], [1, 0.5, SY + 0.4, 0.15, 0]]);
        hand(armR, r[0], r[1], r[2], 1.2, 0.0, -0.6);
        const d = legs2(0.35 * r[3], 0.7 * r[3], 0.08);
        rig.position.y += -d; rig.rotation.x = 0.2 * r[3]; rig.rotation.y = -0.15 * r[3];
        setArm(armL, -1, 0.1, 0.3 + 0.3 * r[3], -0.4, 0);
        head.rotation.x += 0.12 * r[3];
        break;
      }
      case "fall": {
        const u = cl01(t / 0.75);
        const k = u < 1 ? 1 - Math.pow(1 - u, 3) * Math.cos(u * 4.2) : 1;   // ease out with a little overshoot
        const wob = Math.sin(t * 2.4) * 0.025 * seg(t, 0.8, 1.2);
        rig.rotation.x = -0.75 * k + wob;
        const d = legs2(0.55 * k, 1.0 * k, 0.12);
        rig.position.y += -d * 0.9; rig.position.z = -0.1 * k;
        for (const a of [armR, armL]) setArm(a, a.s, -0.5 * k + 0.4 * Math.sin(u * Math.PI), 0.9 + 0.5 * Math.sin(u * Math.PI) + wob * 2, -0.3, 0);
        head.rotation.x += -0.3 * k + 0.1 * Math.sin(t * 2.6) * seg(t, 0.8, 1.2); head.rotation.z += 0.18 * k; head.position.x = 0.06 * k;
        break;
      }
      case "facepalm": {
        const u = seg(t, 0, 0.45), SY = SHOULDER_Y, HY = HEAD_Y;
        hand(armR, mixn(0.2, 0.02, u), mixn(SY - 0.55, HY - 0.04, u) + 0.1 * Math.sin(Math.PI * u), mixn(0.05, 0.38, u), 1.5, -0.3, -0.5);
        head.position.z = -0.1 * u;
        setArm(armL, -1, 0.05, 0.14 + 0.1 * u, -0.1, 0);
        head.rotation.x += 0.4 * u; head.rotation.y += Math.sin(t * 4.5) * 0.06 * u; head.position.y -= 0.04 * u;
        rig.rotation.x = 0.1 * u + Math.sin(t * 1.6) * 0.01; rig.position.y -= 0.02 * u;
        break;
      }
      case "think": {
        const SY = SHOULDER_Y, HY = HEAD_Y, u = seg(t, 0, 0.35);
        hand(armR, mixn(0.25, 0.12, u), mixn(SY - 0.5, HY - 0.4, u), mixn(0.1, 0.32, u), 1.5, -0.6, -0.3);
        head.position.z = -0.04 * u;
        hand(armL, 0.02, SY - 0.42, 0.3, 1, -0.6, -0.4);
        head.rotation.z += -0.16 * u + Math.sin(t * 1.4) * 0.03; head.rotation.x += -0.05 * u; head.rotation.y += 0.14 * u + Math.sin(t * 1.1) * 0.05;
        rig.rotation.y = -0.05 * u;
        break;
      }
      case "sleep": {
        const br = Math.sin(t * 1.5);
        rig.rotation.x = 0.14; rig.rotation.z = Math.sin(t * 0.7) * 0.02;
        const d = legs2(0.12, 0.28, 0.1); rig.position.y += -d - 0.02 + br * 0.006;
        body.scale.set(1 + br * 0.03, 1 + br * 0.05, 1 + br * 0.03);
        head.rotation.z += 0.5; head.rotation.x += 0.3; head.position.x = -0.1; head.position.y -= 0.1;
        setArm(armR, 1, 0.12, 0.08, -0.05, 0); setArm(armL, -1, 0.12, 0.08, -0.05, 0);
        break;
      }
    }
    // expression head attitude
    if (expr === "smug") { head.rotation.z += -0.07; head.rotation.x += -0.03; }
    else if (expr === "sad") head.rotation.x += 0.12;
    else if (expr === "shock" || expr === "scream") head.rotation.x += -0.06;
    else if (expr === "angry") head.rotation.x += 0.06;
    else if (expr === "laugh") head.rotation.x += -0.1 + Math.sin(t * 14) * 0.03;
    else if (expr === "grin" || expr === "smile") head.rotation.x += -0.02 + Math.sin(t * 2.6) * 0.012;
    else if (expr === "wink") head.rotation.z += 0.05;
    else if (expr === "shout") head.rotation.x += -0.12 + Math.sin(t * 18) * 0.02;
    else if (expr === "effort") head.rotation.x += 0.05 + Math.sin(t * 30) * 0.006;
    else if (expr === "focus") head.rotation.x += 0.08;
    // eating: open mouth interior + jaw drop, puffed cheeks that alternate
    const chewing = expr === "chew_a" || expr === "chew_b";
    hole.visible = expr === "bite";
    if (expr === "bite") { head.scale.y = 1.03; head.position.y -= 0.006; head.rotation.x += 0.05; }
    cheeks[0].visible = cheeks[1].visible = chewing;
    if (chewing) { const a = expr === "chew_a"; cheeks[0].scale.setScalar(a ? 1.1 : 0.85); cheeks[1].scale.setScalar(a ? 0.85 : 1.1); head.rotation.z += a ? 0.025 : -0.025; }
    if (expr === "gulp") head.rotation.x -= 0.05;
  };
  set(0, "stand", "neutral", false);
  return { root, headY: HEAD_Y, set, showHat: (on) => { for (const n of hatNodes) n.visible = on; }, hand: (side) => (side === "l" ? armL.hand : armR.hand),
    headFrame: () => { head.updateWorldMatrix(true, false); const m = head.matrixWorld; return { c: new THREE.Vector3().setFromMatrixPosition(m), fwd: new THREE.Vector3(0, 0, 1).transformDirection(m), up: new THREE.Vector3(0, 1, 0).transformDirection(m) }; },
    mouth: () => { head.updateWorldMatrix(true, false); return _mouth.set(0, MY, MZ).applyMatrix4(head.matrixWorld).clone(); } };
}

let SHADE_LENS: THREE.MeshStandardMaterial | undefined;

export function makeChar(look: Look): Char { return buildChar(look, false); }
/** cheaper character for crowds (10-30): fewer segments, no seams/outlines on limbs, only two face drawings (happy / flat) */
export function makeExtra(look: Look): Char { return buildChar(look, true); }
