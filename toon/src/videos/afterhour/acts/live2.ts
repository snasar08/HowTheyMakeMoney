// Afterhour acts, LIVE format, Dec 11 round L23: SIX hands-on work acts that fit MANY line types (money, fame, records, early life, business, sport), so a reel can give every line its own act.
// stack_boxes (packs products into branded boxes and stacks them), laptop_chart (types, turns the laptop to the lens: a growth chart), paint_banner (rolls paint onto a banner: the figure),
// stamp_papers (stamps a pile of contracts), sort_records (flips through a crate of records, pulls one out), build_model (snaps blocks onto a scale model that grows tier by tier).
// What the calibration runs taught (act_motion.py, the strict seen-hands idle measure):
//  - an arm reaches 0.6 m (char.ts BASE_L 0.3 + 0.3) from the shoulder: a prop farther than ~0.45 m from it clamps the arm, the hand barely travels and the cut measures idle. Everything he works on sits on a LOW table right in front of him
//    (z 0.5 - 0.6, hands 0.9 - 1.05 m, |dx| <= 0.35): the right hand takes the right half, the left hand the left half.
//  - a hand within 0.48 m of his mouth (probe.ts FACE_R) is "over his own face" and not seen: the hands work BELOW the mouth disc (<= 1.05 m) or beside it; nothing here is taller than 1.25 m, so nothing covers his face.
// Rules every act keeps: BOTH hands work a visible prop for the whole act (every cycle moves a hand >= 0.2 m per 0.6 s); brand colour = c.arg?.color; text only (no logos); a pure function of t; a cycle repeats for as long as the act runs.
import * as THREE from "three";
import { toonMat, outline, canvasTex } from "../common";
import type { Expr } from "../char";
import type { ActDef, ActRun } from "./types";
import { cl, seg, mix, lerpV, armW, bx, grp, world, sparks } from "./live";

const Vec = THREE.Vector3;
const PI = Math.PI;
const TOP = 0.84;      // work table top height (m)
const TOPL = 0.62;      // Dec 12 (L28, honest probe): stack_boxes / sort_records / build_model were idle 66-100% of the time: their hands worked at 1.04 - 1.14 m = inside the face ellipse (skin on skin, unseen) while the table top was 0.84. A table top at 0.62 puts the work at 0.8 - 0.95 m, under the chin; face / mid pictures are banned for them (framing_rules PIC_NO_FACE / PIC_NO_MID: a hand under 0.95 m does not count there)
const ZW = 0.54;       // depth (in front of him) of everything his hands work on

/** the hero's place behind the table, turned a little toward the lens side so the number on his chest stays readable */
const stand = (c: Parameters<ActDef["build"]>[0], x = -0.15, z = 0.2) => { const h = c.hero; h.root.position.set(c.heroAt[0] + x, c.heroAt[1], c.heroAt[2] + z); h.root.rotation.y = 0.2; return x; };
const tint = (c: Parameters<ActDef["build"]>[0], d = "#2a6fd6") => String(c.arg?.color ?? d);
/** the work table: a cream top, the brand colour on the front apron, two legs */
const table = (G: THREE.Group, col: string, x0: number, w = 1.1, z = 0.68, d = 0.5, top = TOP) => {
  bx(G, w, 0.06, d, "#efe6d2", x0, top - 0.03, z, 0.02); bx(G, w - 0.08, 0.22, 0.05, col, x0, top - 0.17, z + d / 2 - 0.04, 0.02);
  for (const s of [-1, 1]) bx(G, 0.06, top - 0.06, 0.06, "#3a3f4d", x0 + s * (w / 2 - 0.07), (top - 0.06) / 2, z - d / 2 + 0.06, 0.01);
};
const ARM: [number, number, number] = [1, -0.6, -0.3], ARMl: [number, number, number] = [-1, -0.6, -0.3];
const rarm = (c: Parameters<ActDef["build"]>[0], p: THREE.Vector3) => armW(c.hero, "r", world(c, p), ARM);
const larm = (c: Parameters<ActDef["build"]>[0], p: THREE.Vector3) => armW(c.hero, "l", world(c, p), ARMl);
const arc = (a: THREE.Vector3, b: THREE.Vector3, k: number, h: number) => lerpV(a, b, k).add(new Vec(0, h * Math.sin(PI * cl(k)), 0));

/** stack_boxes: a product from the pile on his right goes into the open branded box in front of him, both hands fold the lid shut, and the sealed box is lifted onto the stack on his left (one 2.2 s cycle, then the next empty box slides in) */
const stack_boxes: ActDef = { pose: "stand", view: "actm", build(c): ActRun {
  const { hero } = c, G = grp(c), col = tint(c), hx = stand(c);
  table(G, col, hx, 1.1, 0.68, 0.5, TOPL);
  const CY = 2.2, NP = 5, GS = 2;      // NP products on the pile, one stack of GS boxes (a full stack is shipped away when the next box needs its place)
  const cardboard = toonMat("#c89a62"), tape = toonMat(col);
  const mkBox = () => { const b = new THREE.Group(); const body = new THREE.Mesh(new THREE.BoxGeometry(0.26, 0.17, 0.22), cardboard); outline(body, 0.012); b.add(body);
    const t = new THREE.Mesh(new THREE.BoxGeometry(0.055, 0.175, 0.225), tape); b.add(t);
    const lidL = new THREE.Mesh(new THREE.BoxGeometry(0.13, 0.012, 0.22), cardboard); lidL.geometry.translate(0.065, 0, 0); lidL.position.set(-0.13, 0.085, 0); b.add(lidL);      // hinged on the box's left edge
    const lidR = new THREE.Mesh(new THREE.BoxGeometry(0.13, 0.012, 0.22), cardboard); lidR.geometry.translate(-0.065, 0, 0); lidR.position.set(0.13, 0.085, 0); b.add(lidR);
    G.add(b); return { b, lidL, lidR }; };
  const cur = mkBox(), done = Array.from({ length: 2 * GS }, () => mkBox());
  const prods = Array.from({ length: NP }, (_, i) => { const m = new THREE.Mesh(i % 2 ? new THREE.BoxGeometry(0.1, 0.12, 0.09) : new THREE.CylinderGeometry(0.05, 0.05, 0.13, 14), toonMat(["#fff4d6", col, "#f0b81c", "#d62f3a", "#2f8a4e"][i % 5])); outline(m, 0.01); G.add(m); return m; });
  const inHand = new THREE.Mesh(new THREE.BoxGeometry(0.1, 0.12, 0.09), toonMat("#fff4d6")); outline(inHand, 0.01); G.add(inHand);
  const PILE = new Vec(hx + 0.33, TOPL + 0.07, ZW), BOX = new Vec(hx + 0.0, TOPL + 0.085, ZW + 0.04);
  const slot = (n: number) => new Vec(hx - 0.33, TOPL + 0.085 + (n % GS) * 0.175, ZW);
  return { tick(t) {
    const k = Math.floor(t / CY), u = t % CY, he: Expr = u < 1.4 ? "focus" : "grin";
    hero.set(t, "stand", he);
    // the open box slides in from his right (0 - 0.35), takes a product (0.5 - 0.95), the lids fold shut under both hands (1.0 - 1.45), the sealed box is carried to the stack (1.55 - 2.15)
    const open = 1 - seg(u, 1.0, 1.45), carry = seg(u, 1.55, 2.15);
    cur.lidL.rotation.z = -1.25 * open; cur.lidR.rotation.z = 1.25 * open;
    cur.b.position.copy(carry > 0 ? arc(BOX, slot(k), carry, 0.12) : BOX.clone().add(new Vec(0.3 * (1 - seg(u, 0, 0.35)), 0, 0)));
    // earlier boxes: this stack group stays; the group before it is shipped (shrinks away) in the first half second of a new group's first cycle
    const gk = Math.floor(k / GS);
    done.forEach((d) => { d.b.visible = false; d.lidL.rotation.z = 0; d.lidR.rotation.z = 0; d.b.scale.setScalar(1); });
    for (let n = Math.max(0, GS * (gk - 1)); n < k; n++) { const d = done[n % done.length], g = Math.floor(n / GS); if (g === gk - 1 && k % GS !== 0) continue; d.b.visible = true; d.b.position.copy(slot(n)); if (g === gk - 1) d.b.scale.setScalar(Math.max(0.001, 1 - seg(u, 0, 0.5))); }
    const prodK = k % NP;
    prods.forEach((m, i) => { m.visible = i !== prodK || u < 0.1; m.position.set(PILE.x + 0.07 * (i % 3) - 0.07, PILE.y, PILE.z + 0.09 * Math.floor(i / 3) - 0.04); });
    // hands: right = pile -> box (0.1 - 0.95), both fold the lids (1.0 - 1.45), both lift the box to the stack (1.55 - 2.15), then the right hand returns to the pile
    const pile = new Vec(prods[prodK].position.x, PILE.y + 0.1, prods[prodK].position.z);
    let rh: THREE.Vector3, lh: THREE.Vector3;
    if (u < 0.5) { rh = lerpV(new Vec(BOX.x + 0.15, TOPL + 0.2, BOX.z), pile, seg(u, 0.05, 0.5)); lh = new Vec(BOX.x - 0.17, TOPL + 0.18 + 0.05 * Math.sin(t * 8), BOX.z); }
    else if (u < 1.0) { rh = arc(pile, BOX.clone().add(new Vec(0, 0.14, 0)), seg(u, 0.5, 0.95), 0.14); lh = new Vec(BOX.x - 0.17, TOPL + 0.2 + 0.06 * Math.sin(seg(u, 0.5, 0.95) * PI), BOX.z); }
    else if (u < 1.5) { const f = seg(u, 1.0, 1.45); rh = new Vec(BOX.x + 0.17 - 0.17 * f, TOPL + 0.24 - 0.03 * Math.sin(f * 14), BOX.z); lh = new Vec(BOX.x - 0.17 + 0.17 * f, TOPL + 0.24 + 0.03 * Math.sin(f * 14), BOX.z); }
    else if (u < 2.15) { const bp = cur.b.position; rh = bp.clone().add(new Vec(0.15, 0.05, 0)); lh = bp.clone().add(new Vec(-0.15, 0.05, 0)); }
    else { rh = lerpV(slot(k).add(new Vec(0.15, 0.1, 0)), new Vec(BOX.x + 0.15, TOPL + 0.2, BOX.z), seg(u, 2.15, 2.2)); lh = slot(k).add(new Vec(-0.15, 0.1, 0)); }
    inHand.visible = u >= 0.35 && u < 0.97; inHand.position.copy(rh).add(new Vec(0, -0.03, 0.03));
    rarm(c, rh); larm(c, lh);
    return { pose: "stand", t, expr: he };
  } };
} };

/** laptop_chart: he types (both hands run along the keys, the lid's back to the lens), turns the laptop round with one hand, and the screen shows a growth chart that climbs to the figure (arg.text) while his other hand traces the bars; then he turns it back and types on (4.2 s cycle) */
const laptop_chart: ActDef = { pose: "stand", view: "actm", build(c): ActRun {
  const { hero } = c, G = grp(c), col = tint(c), hx = stand(c), fig = String(c.arg?.text ?? ""), lab = String(c.arg?.text2 ?? "GROWTH").slice(0, 10);
  table(G, col, hx);
  const L = new THREE.Group(); G.add(L); L.position.set(hx + 0.3, TOP, ZW + 0.12);      // Dec 11 (L24): the laptop sits to his right of his own face line: a hand reaching to a screen in front of the big head is 'skin on skin' for the gate's seen-hands test = idle in every camera L.scale.setScalar(1.05);
  const base = new THREE.Mesh(new THREE.BoxGeometry(0.46, 0.02, 0.32), toonMat("#cfd3dc")); outline(base, 0.012); L.add(base);
  const keys = new THREE.Mesh(new THREE.PlaneGeometry(0.4, 0.2), new THREE.MeshBasicMaterial({ color: "#3b4050", toneMapped: false })); keys.rotation.x = -PI / 2; keys.position.set(0, 0.012, 0.04); L.add(keys);
  const lid = new THREE.Group(); lid.position.set(0, 0.01, -0.16); lid.rotation.x = 0.28; L.add(lid);      // the lid leans back 0.28 rad past upright
  const back = new THREE.Mesh(new THREE.BoxGeometry(0.46, 0.3, 0.014), toonMat(col)); back.position.set(0, 0.15, -0.007); outline(back, 0.012); lid.add(back);
  const cv = document.createElement("canvas"); cv.width = 320; cv.height = 200; const cg = cv.getContext("2d")!;
  const scrTex = new THREE.CanvasTexture(cv), scr = new THREE.Mesh(new THREE.PlaneGeometry(0.42, 0.26), new THREE.MeshBasicMaterial({ map: scrTex, toneMapped: false })); scr.position.set(0, 0.15, 0.001); scr.rotation.y = PI; lid.add(scr);
  const draw = (p: number) => { cg.fillStyle = "#f6f4ee"; cg.fillRect(0, 0, 320, 200); cg.fillStyle = col; cg.fillRect(0, 0, 320, 26); cg.fillStyle = "#ffffff"; cg.font = "bold 18px Arial"; cg.textAlign = "left"; cg.textBaseline = "middle"; cg.fillText(lab, 10, 14);
    const n = 6; for (let i = 0; i < n; i++) { const hh = (30 + 105 * Math.pow((i + 1) / n, 1.5)) * cl(p * (n + 1) - i, 0, 1); cg.fillStyle = i === n - 1 ? "#2f8a4e" : col; cg.globalAlpha = i === n - 1 ? 1 : 0.55 + 0.08 * i; cg.fillRect(24 + i * 46, 182 - hh, 34, hh); }
    cg.globalAlpha = 1; if (fig) { cg.fillStyle = "#14203a"; cg.font = "900 40px Arial"; cg.textAlign = "right"; cg.fillText(fig, 306, 62); } scrTex.needsUpdate = true; };
  let lastP = -1;
  const CY = 4.2;
  return { tick(t) {
    const u = t % CY, he: Expr = u < 1.9 ? "focus" : "grin";
    hero.set(t, "stand", he);
    // yaw: 0.35 (keys to him, the lid's back to the lens) while he types, round to PI - 0.2 (screen to the lens) while he shows it
    const turnA = seg(u, 1.8, 2.4), turnB = seg(u, 3.6, 4.1), yaw = mix(0.35, PI - 0.2, turnA) - (PI - 0.55) * turnB;
    L.rotation.y = yaw;
    const showP = cl((u - 2.3) / 1.1) * (1 - turnB);
    const pq = Math.round(showP * 24); if (pq !== lastP) { lastP = pq; draw(showP); }
    const kx = L.position.x, kz = ZW + 0.1;
    const showL = (w: number) => new Vec(kx - 0.12 + 0.34 * (0.5 - 0.5 * Math.cos(w * 7)), TOP + 0.22 + 0.15 * (0.5 - 0.5 * Math.cos(w * 7)) + 0.04 * Math.sin(w * 8), kz + 0.14);
    let rh: THREE.Vector3, lh: THREE.Vector3;
    if (u < 1.8 || u >= 4.1) { const w = (t * 7.5); rh = new Vec(kx + 0.1 + 0.17 * Math.sin(w), TOP + 0.1 + 0.05 * Math.abs(Math.sin(w * 2)), kz + 0.04 * Math.cos(w)); lh = new Vec(kx - 0.1 + 0.17 * Math.sin(w + 2.1), TOP + 0.1 + 0.03 * Math.abs(Math.sin(w * 2 + 1)), kz + 0.03 * Math.cos(w + 1)); }
    else if (u < 2.4) { rh = lerpV(new Vec(kx + 0.1, TOP + 0.12, kz), new Vec(kx + 0.3, TOP + 0.2, kz + 0.1), turnA); lh = new Vec(kx - 0.1 + 0.1 * Math.sin(t * 7), TOP + 0.12, kz); }
    else if (u < 3.6) { const w = (u - 2.4); rh = new Vec(kx + 0.3 + 0.03 * Math.sin(w * 6), TOP + 0.2 + 0.1 * Math.sin(w * 5.5), kz + 0.1 + 0.07 * Math.sin(w * 5.5 + 1.2)); lh = showL(w); }      // Dec 11 (L24): both hands keep working the whole show: the left traces the bars back and forth (0.34 m every 0.45 s, was one pass then still = 0.7 s idle), the right steadies the lid and rises and falls with it
    else { rh = lerpV(new Vec(kx + 0.3, TOP + 0.2, kz + 0.1), new Vec(kx + 0.1, TOP + 0.12, kz), turnB); lh = lerpV(showL(1.2), new Vec(kx - 0.1, TOP + 0.12, kz), turnB); }
    rarm(c, rh); larm(c, lh);
    return { pose: "stand", t, expr: he };
  } };
} };

/** paint_banner: he rolls paint onto a big banner beside him: the roller goes up and down in strokes while the figure (arg.text) appears in his brand colour; he dips the roller in the tray between coats; the other hand lifts the can (3.4 s cycle) */
const paint_banner: ActDef = { pose: "stand", view: "actm", build(c): ActRun {
  const { hero } = c, G = grp(c), col = tint(c), hx = stand(c, -0.5, 0.2), fig = String(c.arg?.text ?? ""), lab = String(c.arg?.text2 ?? "").slice(0, 12);
  const BX = hx + 1.05, BY = 1.08, BW = 0.85, BH = 0.95, BZ = 0.2;
  for (const s of [-1, 1]) bx(G, 0.07, 1.5, 0.07, "#6b4a2a", BX + s * (BW / 2 + 0.04), 0.75, BZ - 0.03, 0.015);      // the banner frame
  bx(G, BW + 0.2, 0.07, 0.07, "#6b4a2a", BX, BY + BH / 2 + 0.05, BZ - 0.03, 0.015);
  const cv = document.createElement("canvas"); cv.width = 400; cv.height = 300; const g = cv.getContext("2d")!;
  const tex = new THREE.CanvasTexture(cv), ban = new THREE.Mesh(new THREE.PlaneGeometry(BW, BH), new THREE.MeshBasicMaterial({ map: tex, toneMapped: false })); ban.position.set(BX, BY, BZ); G.add(ban);
  const TX = hx + 0.7; table(G, col, TX, 0.6, 0.55, 0.4); bx(G, 0.3, 0.05, 0.2, col, TX, TOP + 0.03, 0.55, 0.015);      // the paint tray on a small table at his side
  const roller = new THREE.Group(); G.add(roller); const drum = new THREE.Mesh(new THREE.CylinderGeometry(0.045, 0.045, 0.24, 14), toonMat(col)); drum.rotation.z = PI / 2; outline(drum, 0.012); roller.add(drum);
  bx(roller, 0.025, 0.2, 0.025, "#c9ced8", 0.0, -0.12, 0.0, 0.01);
  const CY = 3.4, drips = sparks(G, new Vec(BX, BY, BZ + 0.1), 6, c.seed + 9, "star");
  let lastP = -9;
  const render = (k: number, p: number) => {
    g.fillStyle = "#f4efe3"; g.fillRect(0, 0, 400, 300);
    const colr = [col, "#d62f3a", "#2f8a4e", "#14203a"][k % 4];
    g.save(); g.beginPath(); g.rect(0, 0, 400 * p, 300); g.clip(); g.fillStyle = colr; g.textAlign = "center"; g.textBaseline = "middle";
    const txt = fig || lab || "NO. 1"; g.font = `900 ${txt.length > 5 ? 96 : 130}px "Arial Black", Arial`; g.fillText(txt, 200, 130);
    if (lab && fig) { g.font = '900 38px "Arial Black", Arial'; g.fillText(lab, 200, 232); }
    g.restore(); g.fillStyle = colr; g.fillRect(0, 0, 400, 12); g.fillRect(0, 288, 400, 12); tex.needsUpdate = true; };
  return { tick(t) {
    const k = Math.floor(t / CY), u = t % CY, he: Expr = u < 2.9 ? "focus" : "grin";
    hero.set(t, "stand", he);
    const dip = u < 0.7, p = dip ? 0 : cl(seg(u, 0.7, 3.1));
    const pq = k * 100 + Math.round(p * 30) + (u < 0.7 ? -1 : 0); if (pq !== lastP) { lastP = pq; render(k, p); }
    let rh: THREE.Vector3;
    const rx = BX - BW / 2 + 0.12 + (BW - 0.24) * p;      // the roller sweeps along the banner while it goes up and down
    if (dip) rh = arc(new Vec(BX - 0.2, BY - 0.1, BZ + 0.3), new Vec(TX, TOP + 0.16, 0.55), seg(u, 0, 0.7), 0.1).add(new Vec(0, 0.04 * Math.sin(t * 16), 0));
    else rh = new Vec(rx - 0.3 * (1 - seg(u, 0.7, 0.95)), 0.95 + 0.25 * Math.sin((u - 0.7) * 5.2), BZ + 0.3);      // Dec 11 (L24): the stroke stays low (0.75 - 1.15 m, below the face circle): at 1.5 m the roller hand covered his own face = an unseen hand = idle in every camera
    roller.position.copy(rh).add(new Vec(0.0, 0.1, 0.02));
    rarm(c, rh);
    larm(c, new Vec(TX - 0.04 + 0.1 * Math.sin(t * 3), TOP + 0.14 + 0.24 * (0.5 - 0.5 * Math.cos(t * 6)), 0.5));      // the other hand lifts the paint can up and down beside the tray
    drips(((u - 2.9) > 0 ? u - 2.9 : -1));
    return { pose: "stand", t, expr: he };
  } };
} };

/** stamp_papers: contracts arrive from the pile on his right one at a time, the stamp (brand colour) is inked, lifted and slammed on the paper (a flash, a mark), and the paper is slid onto the done pile on his left (1.8 s cycle) */
const stamp_papers: ActDef = { pose: "stand", view: "actm", build(c): ActRun {
  const { hero } = c, G = grp(c), col = tint(c), hx = stand(c), TOP = 0.66, word = String(c.arg?.text2 ?? "APPROVED").slice(0, 9).toUpperCase();
  table(G, col, hx + 0.3, 1.5, 0.68, 0.5, TOP);
  const CY = 1.8, IN = new Vec(hx + 0.75, TOP + 0.03, ZW), MID = new Vec(hx + 0.3, TOP + 0.02, ZW + 0.02), OUT = new Vec(hx - 0.15, TOP + 0.03, ZW), PAD = new Vec(hx + 0.62, TOP + 0.03, ZW + 0.2);      // Dec 11 (L24): the stamp hand works to the right of his face line (the probe's FACE circle is 0.48 m round his mouth: the stamp hovered at x = 0 / 0.3, y 1.26 = inside it = an unseen hand, idle 0.8 s of every 1.8 s; hands now work 0.5 - 1.0 m to his right)
  const sheetTex = canvasTex(160, 200, (g) => { g.fillStyle = "#fffdf4"; g.fillRect(0, 0, 160, 200); g.fillStyle = "#c9ced8"; for (let i = 0; i < 7; i++) g.fillRect(16, 24 + i * 18, i % 3 === 2 ? 80 : 128, 7); });
  const stamped = canvasTex(160, 200, (g) => { g.fillStyle = "#fffdf4"; g.fillRect(0, 0, 160, 200); g.fillStyle = "#c9ced8"; for (let i = 0; i < 7; i++) g.fillRect(16, 24 + i * 18, i % 3 === 2 ? 80 : 128, 7);
    g.save(); g.translate(80, 150); g.rotate(-0.2); g.strokeStyle = col; g.fillStyle = col; g.lineWidth = 5; g.strokeRect(-62, -17, 124, 34); g.font = '900 ' + (word.length > 7 ? 19 : 24) + 'px "Arial Black", Arial'; g.textAlign = "center"; g.textBaseline = "middle"; g.fillText(word, 0, 1); g.restore(); });
  const sheetM = new THREE.MeshBasicMaterial({ map: sheetTex, toneMapped: false, side: THREE.DoubleSide }), stM = new THREE.MeshBasicMaterial({ map: stamped, toneMapped: false, side: THREE.DoubleSide });
  const mkSheet = (m: THREE.Material) => { const s = new THREE.Mesh(new THREE.PlaneGeometry(0.3, 0.38), m); s.rotation.x = -PI / 2 + 0.28; G.add(s); return s; };
  const inbox = Array.from({ length: 3 }, (_, i) => { const s = mkSheet(sheetM); s.position.set(IN.x, IN.y + 0.01 + i * 0.012, IN.z); return s; });
  const cur = mkSheet(sheetM), curS = mkSheet(stM), outs = Array.from({ length: 4 }, () => mkSheet(stM));
  const stampG = new THREE.Group(); G.add(stampG); bx(stampG, 0.06, 0.12, 0.06, col, 0, 0.06, 0, 0.012); bx(stampG, 0.14, 0.04, 0.1, "#2a2f45", 0, 0.0, 0, 0.012);
  bx(G, 0.2, 0.03, 0.14, "#a52a35", PAD.x, TOP + 0.015, PAD.z, 0.01);
  const flash = new THREE.Mesh(new THREE.CircleGeometry(0.2, 18), new THREE.MeshBasicMaterial({ color: "#fff6c0", transparent: true, opacity: 0, toneMapped: false, depthWrite: false })); flash.rotation.x = -PI / 2 + 0.28; G.add(flash);
  const star = sparks(G, new Vec(MID.x, TOP + 0.2, MID.z), 8, c.seed + 4);
  return { tick(t) {
    const k = Math.floor(t / CY), u = t % CY, he: Expr = u < 1.2 ? "focus" : "grin";
    hero.set(t, "stand", he);
    const slideIn = seg(u, 0, 0.4), slap = u >= 0.78, slideOut = seg(u, 1.0, 1.45);
    const pos = lerpV(lerpV(IN, MID, slideIn), OUT, slideOut);
    cur.visible = !slap; curS.visible = slap; for (const s of [cur, curS]) { s.position.copy(pos); s.position.y += 0.02; }
    inbox.forEach((s, i) => { s.visible = true; s.position.set(IN.x, IN.y + 0.01 + i * 0.012, IN.z); });
    outs.forEach((s, i) => { const n = k - 1 - i; s.visible = n >= 0; s.position.set(OUT.x + 0.02 * (i % 2), OUT.y + 0.01 + (3 - i) * 0.012, OUT.z); s.rotation.z = (i % 2 ? 0.05 : -0.04); });
    // the stamp: inked at the pad (0 - 0.2, 1.4 - 1.8), lifted and slammed on the paper at 0.78
    const lift = seg(u, 0.2, 0.55), down = seg(u, 0.6, 0.78), up = seg(u, 0.8, 1.05);
    const padTop = new Vec(PAD.x, TOP + 0.13, PAD.z), over = new Vec(MID.x, TOP + 0.26, MID.z), hit = new Vec(MID.x, TOP + 0.14, MID.z);
    let sp: THREE.Vector3;
    if (u < 0.2) sp = padTop.clone().add(new Vec(0, 0.1 * (1 - u / 0.2), 0));
    else if (u < 0.6) sp = lerpV(padTop.clone().add(new Vec(0, 0.1, 0)), over, lift);
    else if (u < 0.8) sp = lerpV(over, hit, down);
    else if (u < 1.05) sp = lerpV(hit, over, up);
    else sp = lerpV(over, padTop.clone().add(new Vec(0, 0.1, 0)), seg(u, 1.05, 1.8));      // (L24: no hold over the paper: the stamp travels back to the pad all the way, so the hand never stands still)
    stampG.position.copy(sp);
    const fa = u - 0.78; (flash.material as THREE.MeshBasicMaterial).opacity = fa > 0 && fa < 0.2 ? 0.8 * (1 - fa / 0.2) : 0; flash.position.copy(MID).add(new Vec(0, 0.03, 0)); flash.scale.setScalar(1 + Math.max(0, fa) * 4);
    rarm(c, sp.clone().add(new Vec(0.02, 0.12, 0.02)));
    // the other hand pulls the paper in, smooths it flat under the stamp (0.14 m strokes: Dec 11 L24, a hand held still there left the cut idle when the stamp hand is behind his body), then pushes it out to the done pile
    const hMid = MID.clone().add(new Vec(-0.08, 0.12, 0.1)), hOut = OUT.clone().add(new Vec(-0.08, 0.12, 0.1));
    const lh = u < 0.4 ? lerpV(new Vec(hx - 0.1, TOP + 0.14, ZW + 0.1), hMid, slideIn) : u < 1.0 ? hMid.clone().add(new Vec(0.14 * Math.sin(t * 5), 0.02 * Math.sin(t * 9), 0.04 * Math.cos(t * 5))) : u < 1.45 ? lerpV(hMid, hOut, slideOut) : lerpV(hOut, new Vec(hx - 0.1, TOP + 0.14, ZW + 0.1), seg(u, 1.45, 1.8));
    larm(c, lh);
    star(fa);
    return { pose: "stand", t, expr: he };
  } };
} };

/** sort_records: a crate of record sleeves in front of him: the right hand flicks through them nonstop (each sleeve tips forward as the hand passes), every 3 s the left hand pulls one out, tilts it toward the lens and slides it back (3 s cycle) */
const sort_records: ActDef = { pose: "stand", view: "actm", build(c): ActRun {
  const { hero } = c, G = grp(c), col = tint(c), hx = stand(c);
  table(G, col, hx, 1.1, 0.68, 0.5, TOPL);
  const N = 11, X0 = hx - 0.17, SPAN = 0.34;
  bx(G, 0.5, 0.2, 0.03, "#8a5a36", hx, TOPL + 0.1, ZW + 0.17, 0.012); bx(G, 0.5, 0.2, 0.03, "#8a5a36", hx, TOPL + 0.1, ZW - 0.12, 0.012); for (const s of [-1, 1]) bx(G, 0.03, 0.2, 0.3, "#8a5a36", hx + s * 0.25, TOPL + 0.1, ZW, 0.012);
  const PAL = [col, "#f0b81c", "#d62f3a", "#2f8a4e", "#fff4d6", "#14203a", "#e07b39"];
  const coverTex = (i: number) => canvasTex(128, 128, (g) => { g.fillStyle = PAL[i % PAL.length]; g.fillRect(0, 0, 128, 128); g.fillStyle = i % PAL.length === 4 ? "#14203a" : "#fff4d6"; g.beginPath(); g.arc(64, 64, 34, 0, PI * 2); g.fill(); g.fillStyle = PAL[(i + 2) % PAL.length]; g.beginPath(); g.arc(64, 64, 12, 0, PI * 2); g.fill(); });
  const covers = Array.from({ length: N }, (_, i) => new THREE.MeshBasicMaterial({ map: coverTex(i), toneMapped: false }));
  const sl = Array.from({ length: N }, (_, i) => { const g = new THREE.Group(); const m = new THREE.Mesh(new THREE.BoxGeometry(0.28, 0.28, 0.012), [toonMat("#222"), toonMat("#222"), toonMat("#222"), toonMat("#222"), covers[i], toonMat("#222")]); outline(m, 0.01); m.position.y = 0.14; g.add(m); G.add(g); return g; });
  const CY = 3.0, OM = 2 * PI / 1.3;
  return { tick(t) {
    const u = t % CY, k = Math.floor(t / CY), he: Expr = u < 1.5 ? "focus" : "grin";
    hero.set(t, "stand", he);
    // the right hand flicks through the sleeves NONSTOP (back and forth across the crate every 1.3 s, 0.2 m each way); every 3 s the left hand pulls one sleeve out, tilts it side to side toward the lens, and slides it back in
    const hxs = hx + 0.17 * Math.sin(t * OM) + 0.05;
    const pull = seg(u, 0.2, 1.0), back = seg(u, 2.3, 2.9), lift = pull * (1 - back), pi = (k * 4 + 5) % N;
    sl.forEach((g, i) => { const x = X0 + i * (SPAN / (N - 1)); g.position.set(x, TOPL, ZW); g.rotation.set(-0.42 * Math.max(0, 1 - Math.abs(x - hxs) / 0.09), 0, 0); });
    const g = sl[pi], pxy = new Vec(hx - 0.3 + 0.07 * Math.sin(t * 4) * lift, TOPL + 0.3, ZW + 0.2);
    g.position.set(mix(X0 + pi * (SPAN / (N - 1)), pxy.x, lift), TOPL + lift * 0.3, ZW + lift * 0.2); g.rotation.set(-0.1 * lift, lift * (0.35 + 0.3 * Math.sin(t * 4)), 0);
    rarm(c, new Vec(hxs, TOPL + 0.3 + 0.04 * Math.abs(Math.sin(t * OM * 2)), ZW));
    larm(c, lerpV(new Vec(hx - 0.3, TOPL + 0.24, ZW - 0.05), new Vec(pxy.x, pxy.y + 0.02, pxy.z), lift));
    return { pose: "stand", t, expr: he };
  } };
} };

/** build_model: a scale model (a stadium of coloured blocks on a turntable) grows tier by tier: he takes a block from the tray on his right, carries it over in an arc, presses it onto the model with two taps, and the other hand turns the model (1.6 s per block) */
const build_model: ActDef = { pose: "stand", view: "actm", build(c): ActRun {
  const { hero } = c, G = grp(c), col = tint(c), hx = stand(c);
  table(G, col, hx, 1.1, 0.68, 0.5, TOPL);
  const MX = hx - 0.05, MZ = ZW, PAL = [col, "#f0b81c", "#fff4d6", "#d62f3a", "#2f8a4e"];
  const turn = new THREE.Group(); turn.position.set(MX, TOPL + 0.03, MZ); G.add(turn);
  const disc = new THREE.Mesh(new THREE.CylinderGeometry(0.22, 0.22, 0.04, 22), toonMat("#c9ced8")); disc.position.y = -0.01; outline(disc, 0.012); turn.add(disc);
  const NB = 18, bw = 0.1, bh = 0.065, ring = [8, 6, 4];
  const slots: THREE.Vector3[] = []; let lvl = 0; for (const n of ring) { for (let i = 0; i < n; i++) { const a = (i / n) * PI * 2, r = 0.1 + (2 - lvl) * 0.025 + 0.04 * (3 - ring.indexOf(n)); slots.push(new Vec(Math.cos(a) * r, 0.04 + lvl * bh, Math.sin(a) * r)); } lvl++; }
  const blocks = Array.from({ length: NB }, (_, i) => { const m = new THREE.Mesh(new THREE.BoxGeometry(bw, bh, bw), toonMat(PAL[(i + Math.floor(i / 8)) % PAL.length])); outline(m, 0.01); turn.add(m); m.visible = false; return m; });
  const TRAY = new Vec(hx + 0.34, TOPL + 0.08, ZW); bx(G, 0.24, 0.05, 0.24, "#8a5a36", TRAY.x, TOPL + 0.03, TRAY.z, 0.012);
  for (let i = 0; i < 4; i++) bx(G, bw, bh, bw, PAL[i % PAL.length], TRAY.x + (i % 2 - 0.5) * 0.1, TOPL + 0.085 + Math.floor(i / 2) * 0.07, TRAY.z + (i % 2 - 0.5) * 0.06, 0.01);
  const carried = bx(G, bw, bh, bw, col, 0, 0, 0, 0.01);
  const CY = 1.6, puff = sparks(G, new Vec(MX, TOPL + 0.35, MZ), 6, c.seed + 6);
  return { tick(t) {
    const k = Math.floor(t / CY), u = t % CY, he: Expr = u < 1.2 ? "focus" : "grin";
    hero.set(t, "stand", he);
    const nDone = k % NB, wrap = Math.floor(k / NB), sl0 = slots[nDone];
    blocks.forEach((b, i) => { b.visible = i < nDone; b.position.copy(slots[i]); });
    turn.rotation.y = 0.6 * (k + seg(u, 1.1, 1.6)) + 0.3 * wrap;
    turn.updateMatrixWorld(true);
    const tgtW = turn.localToWorld(sl0.clone().add(new Vec(0, bh * 0.5, 0))).sub(new Vec(c.heroAt[0], c.heroAt[1], c.heroAt[2]));
    const pickP = new Vec(TRAY.x, TRAY.y + 0.1, TRAY.z);
    let rh: THREE.Vector3;
    if (u < 0.35) rh = lerpV(new Vec(tgtW.x + 0.05, tgtW.y + 0.16, tgtW.z), pickP, seg(u, 0.0, 0.35));
    else if (u < 1.0) rh = arc(pickP, tgtW.clone().add(new Vec(0, 0.07, 0)), seg(u, 0.35, 1.0), 0.14);
    else if (u < 1.45) { const tap = Math.abs(Math.sin((u - 1.0) * 2 * PI / 0.45)); rh = tgtW.clone().add(new Vec(0, 0.06 + 0.08 * tap, 0)); }
    else rh = lerpV(tgtW.clone().add(new Vec(0, 0.06, 0)), pickP.clone().add(new Vec(-0.05, 0.14, 0)), seg(u, 1.45, 1.6));
    carried.visible = u < 1.45 && u >= 0.12; carried.position.copy(rh).add(new Vec(0, -0.04, 0));
    if (u >= 1.0 && u < 1.45) carried.position.copy(tgtW).add(new Vec(0, 0.07 * Math.max(0, 1 - seg(u, 1.0, 1.1)), 0));
    if (u >= 1.12) blocks[nDone].visible = true;
    rarm(c, rh);
    larm(c, new Vec(MX - 0.27 + 0.04 * Math.sin(t * 5), TOPL + 0.2 + 0.08 * seg(u, 1.1, 1.6) * Math.sin((u - 1.1) * 7), MZ - 0.02 + 0.08 * Math.cos(t * 3)));      // the other hand turns the model on its disc
    puff(u - 1.1);
    return { pose: "stand", t, expr: he };
  } };
} };

export const LIVE2: Record<string, ActDef> = { stack_boxes, laptop_chart, paint_banner, stamp_papers, sort_records, build_model };
