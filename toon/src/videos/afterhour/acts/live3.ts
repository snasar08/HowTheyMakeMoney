// Afterhour acts, LIVE format, Dec 12 round L32: the SPACE STATION acts (a space hero got a tech office and typed on 5 of 6 lines, new-topic test 48974605009 kelly = act_type_repeat 3, idle 15) and the rocket part
// (room_kits.LIVE_NEEDS blocked every rocket / spaceship / satellite line: "needs library part rocket_launch"). Same rules as live2.ts, learned from the L23 - L29 calibration runs:
//  - a LOW work table (top 0.62 m) right in front of him, everything within 0.45 m of his shoulder; BOTH hands work for the whole act (every cycle moves a hand >= 0.2 m per 0.6 s, the gate's idle test);
//  - hands work BELOW the mouth disc (<= 1.05 m): nothing here is taller than 1.2 m in front of his face; brand colour = c.arg?.color; text only (no logos); a pure function of t; a cycle repeats for as long as the act runs.
// launch_rocket: a launch console (keypad, throttle lever, LAUNCH button, countdown screen) and a rocket on its pad: he keys the countdown, slams the button, pushes the throttle, the rocket lifts off on flame and smoke, a new one rolls onto the pad (5 s cycle).
// space_experiment: a sample rack, a scanner and a dial: one hand carries a vial from the rack into the scanner, slides the tray; the other turns the dial; droplets float in the cabin (3.6 s cycle).
// space_float: weightless in the cabin: he floats beside a handrail and pulls himself along it hand over hand, pens and droplets drifting by (4 s cycle).
// spacewalk: a hull panel with bolts: one hand turns the wrench from bolt to bolt, the other feeds the next bolt from the tool tray and steadies the panel (4.8 s cycle).
import * as THREE from "three";
import { toonMat, outline, canvasTex, seeded } from "../common";
import { makeThing } from "../things3d";
import type { Expr } from "../char";
import type { ActDef, ActRun } from "./types";
import { cl, seg, mix, lerpV, armW, bx, grp, world, mesh } from "./live";

const Vec = THREE.Vector3;
const PI = Math.PI;
const TOPL = 0.62;      // work table top height (m), as live2.ts TOPL
const ZW = 0.54;      // depth (in front of him) of everything his hands work on

type Ctx = Parameters<ActDef["build"]>[0];
const stand = (c: Ctx, x = -0.15, z = 0.2) => { const h = c.hero; h.root.position.set(c.heroAt[0] + x, c.heroAt[1], c.heroAt[2] + z); h.root.rotation.y = 0.2; return x; };
const tint = (c: Ctx, d = "#2a6fd6") => String(c.arg?.color ?? d);
const named = <T extends THREE.Object3D>(o: T, n: string): T => { o.name = n; return o; };
const table = (G: THREE.Group, col: string, x0: number, w = 1.1, z = 0.68, d = 0.5, top = TOPL) => {
  const t = new THREE.Group(); t.name = "work_table"; G.add(t);
  bx(t, w, 0.06, d, "#e6e9f0", x0, top - 0.03, z, 0.02); bx(t, w - 0.08, 0.22, 0.05, col, x0, top - 0.17, z + d / 2 - 0.04, 0.02);
  for (const s of [-1, 1]) bx(t, 0.06, top - 0.06, 0.06, "#3a3f4d", x0 + s * (w / 2 - 0.07), (top - 0.06) / 2, z - d / 2 + 0.06, 0.01);
};
const ARM: [number, number, number] = [1, -0.6, -0.3], ARMl: [number, number, number] = [-1, -0.6, -0.3];
const rarm = (c: Ctx, p: THREE.Vector3) => armW(c.hero, "r", world(c, p), ARM);
const larm = (c: Ctx, p: THREE.Vector3) => armW(c.hero, "l", world(c, p), ARMl);
const arc = (a: THREE.Vector3, b: THREE.Vector3, k: number, h: number) => lerpV(a, b, k).add(new Vec(0, h * Math.sin(PI * cl(k)), 0));
const sph = (parent: THREE.Object3D, r: number, col: string, name: string) => { const m = mesh(new THREE.SphereGeometry(r, 14, 10), toonMat(col)); outline(m, 0.01); m.name = name; parent.add(m); return m; };
/** drifting droplets / pens in the cabin air: slow sinus drifts, each its own phase (weightless things never sit still) */
const drifters = (G: THREE.Group, n: number, seed: number, cx: number, y0: number, spread = 0.45) => {
  const rnd = seeded(seed * 29 + 11);
  const items = Array.from({ length: n }, (_, i) => ({ m: sph(G, 0.035 + rnd() * 0.03, i % 3 ? "#9fe0ff" : "#ffffff", "water_droplet"), a: rnd() * PI * 2, sx: 0.5 + rnd() * 0.6, sy: 0.4 + rnd() * 0.5, x: (rnd() - 0.5) * 2 * spread, y: rnd() * 0.3, z: 0.25 + rnd() * 0.5 }));
  return (t: number) => items.forEach((o) => o.m.position.set(cx + o.x + 0.1 * Math.sin(t * o.sx + o.a), y0 + o.y + 0.08 * Math.sin(t * o.sy + o.a * 2), o.z + 0.06 * Math.cos(t * o.sx * 0.8 + o.a)));
};
const screenTex = (w: number, h: number, draw: (g: CanvasRenderingContext2D) => void) => { const cv = document.createElement("canvas"); cv.width = w; cv.height = h; const g = cv.getContext("2d")!; const tex = new THREE.CanvasTexture(cv); tex.colorSpace = THREE.SRGBColorSpace; return { tex, redraw: () => { draw(g); tex.needsUpdate = true; } }; };

/** launch_rocket: key the countdown on the keypad (both hands sweep the keys), slam the red LAUNCH button, push the throttle lever; the rocket on its pad lifts off (5 s cycle, then the next one rolls in) */
const launch_rocket: ActDef = { pose: "stand", view: "actm", build(c): ActRun {
  const { hero } = c, G = grp(c), col = tint(c, "#e5262f"), hx = stand(c);
  table(G, col, hx, 1.1, 0.68, 0.5, TOPL);
  const KX = hx + 0.02, KZ = ZW;      // keypad: 4 x 2 keys
  const pad = new THREE.Group(); pad.name = "keypad"; G.add(pad);
  bx(pad, 0.5, 0.03, 0.26, "#2a2d3a", KX, TOPL + 0.015, KZ, 0.012);
  const keys: THREE.Mesh[] = [];
  for (let r = 0; r < 2; r++) for (let q = 0; q < 4; q++) keys.push(bx(pad, 0.08, 0.025, 0.08, (q + r) % 2 ? "#9fb4cc" : "#e8edf4", KX - 0.18 + q * 0.12, TOPL + 0.04, KZ - 0.06 + r * 0.12, 0.008));
  const BTN = new Vec(hx + 0.38, TOPL + 0.04, KZ + 0.02);      // the LAUNCH button
  const bt = new THREE.Group(); bt.name = "launch_button"; G.add(bt); bt.position.copy(BTN);
  const dome = new THREE.Mesh(new THREE.CylinderGeometry(0.075, 0.085, 0.05, 20), toonMat("#e5262f")); outline(dome, 0.012); dome.position.y = 0.02; bt.add(dome);
  bx(bt, 0.2, 0.025, 0.2, "#4a4e60", 0, -0.01, 0, 0.01);
  const LV = new Vec(hx - 0.38, TOPL, KZ);      // the throttle lever: a slot along x, a knob riding in it
  const lv = new THREE.Group(); lv.name = "throttle_lever"; G.add(lv);
  bx(lv, 0.05, 0.02, 0.3, "#15181c", LV.x, LV.y + 0.01, LV.z, 0.008);
  const knob = new THREE.Mesh(new THREE.CylinderGeometry(0.035, 0.04, 0.07, 14), toonMat("#ffc928")); outline(knob, 0.01); lv.add(knob);
  const scr = screenTex(256, 128, () => undefined);      // countdown screen above the keypad (not in front of his face)
  const sc = new THREE.Mesh(new THREE.PlaneGeometry(0.42, 0.21), new THREE.MeshBasicMaterial({ map: scr.tex, toneMapped: false })); sc.name = "countdown_screen"; sc.position.set(hx + 0.02, TOPL + 0.2, ZW + 0.2); sc.rotation.x = -0.5; G.add(sc);
  bx(G, 0.46, 0.25, 0.03, "#15181c", hx + 0.02, TOPL + 0.2, ZW + 0.22, 0.01).rotation.x = -0.5;
  // the rocket on its pad, to his left
  const RX = hx - 0.95, RZ = 0.38;
  const padB = new THREE.Group(); padB.name = "launch_pad"; G.add(padB); bx(padB, 0.6, 0.07, 0.6, "#4a4e60", RX, 0.035, RZ, 0.015); for (let i = 0; i < 4; i++) bx(padB, 0.12, 0.072, 0.62, i % 2 ? "#ffc928" : "#1b1b24", RX - 0.24 + i * 0.16, 0.036, RZ, 0);
  const rkW = new THREE.Group(); rkW.name = "rocket"; G.add(rkW);
  const rk = makeThing("rocket"); rk.root.scale.setScalar(0.3); rk.root.name = "rocket_model"; rkW.add(rk.root);
  let flame: THREE.Object3D | undefined; rk.root.traverse((o) => { if (o.userData.skip) flame = o; });
  const glow = new THREE.PointLight("#ff9a3a", 0, 6, 2); glow.position.set(RX, 0.3, RZ + 0.5); G.add(glow);
  const puffs: THREE.Mesh[] = []; for (let i = 0; i < 12; i++) { const m = sph(G, 0.14, i % 3 ? "#f3f3f6" : "#c9ccd8", "launch_smoke"); m.visible = false; puffs.push(m); }
  const rnd = seeded(c.seed * 17 + 3), pp = puffs.map(() => ({ a: rnd() * PI * 2, sp: 0.5 + rnd() * 0.8, ph: rnd() }));
  const CY = 5.0, SLAM = 2.5, LIFT = 2.85;
  let last = "";
  const drawScr = (u: number) => {
    const n = u < SLAM ? Math.max(1, Math.ceil((SLAM + 0.5 - u) / 0.6)) : 0, key = u < SLAM ? `c${n}` : u < LIFT + 1.2 ? "go" : "ok"; if (key === last) return; last = key;
    const g = (scr.tex.image as HTMLCanvasElement).getContext("2d")!;
    g.fillStyle = "#07120c"; g.fillRect(0, 0, 256, 128); g.textAlign = "center"; g.textBaseline = "middle";
    g.fillStyle = key === "go" ? "#ff5a3a" : "#35e08a"; g.font = '900 78px "Arial Black", Arial'; g.fillText(key[0] === "c" ? `T-${n}` : key === "go" ? "LIFTOFF" : "ORBIT", 128, 64);
    scr.tex.needsUpdate = true;
  };
  return { tick(t) {
    const k = Math.floor(t / CY), u = t % CY, he: Expr = u < SLAM ? "focus" : u < SLAM + 0.9 ? "shout" : "grin";
    hero.set(t, "stand", he); drawScr(u);
    // hands: the countdown keying (0 - 2.3), the slam (2.3 - 2.7), the throttle (2.7 - 4.4), back to the keys
    const w = t * 6.5;
    const keyR = new Vec(KX + 0.1 + 0.16 * Math.sin(w), TOPL + 0.1 + 0.05 * Math.abs(Math.sin(w * 2)), KZ + 0.04 * Math.cos(w));
    const keyL = new Vec(KX - 0.1 + 0.16 * Math.sin(w + 2.1), TOPL + 0.1 + 0.04 * Math.abs(Math.sin(w * 2 + 1)), KZ - 0.02 * Math.cos(w));
    const pushDown = seg(u, SLAM - 0.2, SLAM + 0.05), lift = seg(u, SLAM + 0.1, SLAM + 0.4), slamP = new Vec(BTN.x, TOPL + 0.2 + 0.0, BTN.z);
    let rh = keyR.clone();
    if (u >= SLAM - 0.6 && u < SLAM + 0.8) {
      const up = new Vec(BTN.x, TOPL + 0.3, BTN.z), dn = new Vec(BTN.x, TOPL + 0.12, BTN.z);
      rh = u < SLAM - 0.2 ? lerpV(keyR, up, seg(u, SLAM - 0.6, SLAM - 0.2)) : u < SLAM + 0.1 ? lerpV(up, dn, pushDown) : lerpV(dn, keyR, seg(u, SLAM + 0.1, SLAM + 0.8) * lift + (1 - lift) * 0);
      void slamP;
    }
    const lvy = seg(u, LIFT - 0.15, LIFT + 0.35);
    const slideZ = LV.z - 0.12 + 0.24 * (u < LIFT ? 0 : (0.5 - 0.5 * Math.cos((u - LIFT) * 5.0)));      // after the launch the lever rides up and down the slot
    const kn = new Vec(LV.x, LV.y + 0.07, u < LIFT - 0.15 ? LV.z - 0.12 : slideZ);
    knob.position.copy(kn);
    let lh = keyL.clone();
    if (u >= LIFT - 0.5 && u < 4.7) lh = lerpV(keyL, kn.clone().add(new Vec(0, 0.07, 0)), seg(u, LIFT - 0.5, LIFT - 0.15) * (1 - seg(u, 4.4, 4.7)));
    void lvy;
    dome.position.y = 0.02 - 0.03 * (u > SLAM - 0.05 && u < SLAM + 0.35 ? 1 : 0);
    keys.forEach((m, i) => { m.position.y = TOPL + 0.04 - (u < SLAM - 0.6 && Math.floor(w * 1.3 + i * 0.7) % 3 === 0 && (Math.floor(w * 3) % 8) === i ? 0.012 : 0); });
    rarm(c, rh); larm(c, lh);
    // the rocket: shakes on the pad, lifts off after the slam, a new one rolls onto the pad at the end of the cycle
    const a = Math.max(0, u - LIFT), rise = 0.5 * 3.4 * a * a + 0.1 * a, ig = seg(u, SLAM - 0.3, SLAM + 0.3);
    const roll = seg(u, 4.45, 4.9), gone = rise > 2.6;
    rkW.visible = !gone || roll > 0; const sc0 = gone ? Math.max(0.01, roll) : 1;
    rkW.position.set(RX + (u < LIFT ? 0.006 * ig * Math.sin(t * 90) : 0), 0.07 + (gone ? 0 : rise), RZ); rkW.scale.setScalar(sc0);
    if (flame) flame.scale.set(0.8 + 0.7 * ig, 0.3 + 0.8 * ig, 0.8 + 0.7 * ig);
    glow.intensity = u > SLAM - 0.3 && u < 4.4 ? 10 * ig * (0.9 + 0.1 * Math.sin(t * 40)) : 0;
    pp.forEach((p, i) => { const age = u - (SLAM - 0.2) - (i / puffs.length) * 1.0; const m = puffs[i];
      if (age < 0 || u > 4.6) { m.visible = false; return; }
      const f = (age % 1.0) / 1.0; m.visible = true; m.scale.setScalar(Math.max(0.01, Math.sin(PI * Math.pow(f, 0.6)) * (0.5 + 1.0 * f)));
      m.position.set(RX + Math.cos(p.a) * (0.12 + f * p.sp * 0.7), 0.14 + f * 0.35, RZ + Math.sin(p.a) * (0.12 + f * p.sp * 0.7)); });
    void k;
    return { pose: "stand", t, expr: he };
  } };
} };

/** space_experiment: the right hand carries a vial from the rack on his right into the scanner and slides the sample tray in and out while the left hand turns the dial; the vial goes back on the rack (3.6 s cycle) */
const space_experiment: ActDef = { pose: "stand", view: "actm", build(c): ActRun {
  const { hero } = c, G = grp(c), col = tint(c, "#2a6fd6"), hx = stand(c);
  table(G, col, hx, 1.1, 0.68, 0.5, TOPL);
  const RK = new Vec(hx + 0.36, TOPL, ZW), SCN = new Vec(hx + 0.02, TOPL, ZW + 0.02), DL = new Vec(hx - 0.36, TOPL + 0.04, ZW);
  const rack = new THREE.Group(); rack.name = "sample_rack"; G.add(rack); bx(rack, 0.2, 0.05, 0.12, "#4a4e60", RK.x, TOPL + 0.025, RK.z, 0.01);
  const vials = [0, 1, 2].map((i) => { const m = new THREE.Mesh(new THREE.CylinderGeometry(0.02, 0.02, 0.1, 12), toonMat(["#9fe0ff", "#7be07b", "#ffd24a"][i])); outline(m, 0.008); m.name = "sample_vial"; G.add(m); return m; });
  const scn = new THREE.Group(); scn.name = "scanner"; G.add(scn);
  bx(scn, 0.34, 0.12, 0.24, "#e6e9f0", SCN.x, TOPL + 0.06, SCN.z, 0.015); bx(scn, 0.12, 0.02, 0.1, col, SCN.x + 0.0, TOPL + 0.125, SCN.z - 0.03, 0.008);
  const tray = bx(scn, 0.14, 0.02, 0.1, "#9fb4cc", SCN.x, TOPL + 0.13, SCN.z + 0.13, 0.008);
  const bar = screenTex(192, 64, () => undefined);
  const sc = new THREE.Mesh(new THREE.PlaneGeometry(0.34, 0.11), new THREE.MeshBasicMaterial({ map: bar.tex, toneMapped: false })); sc.name = "scanner_screen"; sc.position.set(SCN.x, TOPL + 0.2, SCN.z + 0.115); sc.rotation.x = -0.4; G.add(sc);
  const dial = new THREE.Group(); dial.name = "dial"; G.add(dial); dial.position.copy(DL);
  const dk = new THREE.Mesh(new THREE.CylinderGeometry(0.07, 0.075, 0.05, 20), toonMat("#ffc928")); outline(dk, 0.012); dial.add(dk); bx(dial, 0.015, 0.02, 0.07, "#15181c", 0, 0.035, 0.03, 0);
  const drift = drifters(G, 7, c.seed, hx, 0.95);
  const CY = 3.6; let lastQ = -9;
  const drawBar = (p: number, k: number) => {
    const q = k * 100 + Math.round(p * 20); if (q === lastQ) return; lastQ = q;
    const g = (bar.tex.image as HTMLCanvasElement).getContext("2d")!; g.fillStyle = "#07120c"; g.fillRect(0, 0, 192, 64); g.strokeStyle = "#35e08a"; g.lineWidth = 3; g.strokeRect(10, 36, 172, 18); g.fillStyle = "#35e08a"; g.fillRect(13, 39, 166 * p, 12);
    g.font = '900 24px "Arial Black", Arial'; g.textAlign = "left"; g.fillText(p >= 1 ? "SAMPLE OK" : "SCANNING", 10, 24); bar.tex.needsUpdate = true;
  };
  return { tick(t) {
    const k = Math.floor(t / CY), u = t % CY, he: Expr = u < 2.4 ? "focus" : "grin";
    hero.set(t, "stand", he); drift(t);
    const slot = (i: number) => new Vec(RK.x - 0.06 + 0.06 * i, TOPL + 0.1, RK.z);
    const vi = k % 3, home = slot(vi), inS = new Vec(SCN.x, TOPL + 0.2, SCN.z), take = seg(u, 0.1, 0.9), back = seg(u, 2.7, 3.5);
    // the right hand: rack -> scanner (0.1 - 0.9), slides the tray in / out while the sample scans (0.9 - 2.6), carries the vial home (2.7 - 3.5)
    let rh: THREE.Vector3, vp: THREE.Vector3;
    if (u < 0.9) { rh = arc(home.clone().add(new Vec(0.02, 0.06, 0)), inS.clone().add(new Vec(0.06, 0.1, 0.0)), take, 0.12); vp = rh.clone().add(new Vec(-0.02, -0.06, 0)); }
    else if (u < 2.7) { const s = 0.5 - 0.5 * Math.cos((u - 0.9) * 5.2); rh = new Vec(SCN.x + 0.04 + 0.1 * Math.sin((u - 0.9) * 5.2), TOPL + 0.2 + 0.03 * s, SCN.z + 0.1 - 0.06 * s); vp = inS.clone(); }
    else { rh = arc(inS.clone().add(new Vec(0.06, 0.1, 0)), home.clone().add(new Vec(0.02, 0.06, 0)), back, 0.12); vp = u < 3.5 ? rh.clone().add(new Vec(-0.02, -0.06, 0)) : home.clone(); }
    vials.forEach((m, i) => { m.visible = true; const p = i === vi ? vp : slot(i); m.position.copy(p).add(new Vec(0, -0.0, 0)); });
    tray.position.z = SCN.z + 0.13 - 0.1 * (u > 0.9 && u < 2.7 ? seg(u, 0.9, 1.2) : 0);
    // the left hand turns the dial the whole time (a ring of 0.09 m round the knob, a turn every 0.75 s) and taps the scanner key between turns
    const a = t * 8.4, lh = new Vec(DL.x + 0.09 * Math.cos(a), TOPL + 0.15 + 0.02 * Math.sin(a * 2), DL.z + 0.09 * Math.sin(a));
    dial.rotation.y = -a;
    drawBar(u < 0.9 ? 0 : cl((u - 0.9) / 1.6), k);
    rarm(c, rh); larm(c, lh);
    return { pose: "stand", t, expr: he };
  } };
} };

/** space_float: weightless beside a handrail: he floats a hand's width off the floor and pulls himself along the rail hand over hand (both hands slide, the body drifts), pens and droplets drifting by (4 s cycle) */
const space_float: ActDef = { pose: "stand", view: "actm", build(c): ActRun {
  const { hero } = c, G = grp(c), hx = stand(c, -0.1, 0.15);
  const RY = 0.98, RZ = 0.5, RW = 1.7;
  const rail = new THREE.Group(); rail.name = "handrail"; G.add(rail);
  for (const s of [-1, 1]) bx(rail, 0.07, RY, 0.07, "#8a92a3", hx + s * (RW / 2 + 0.05), RY / 2, RZ, 0.012);
  const bar = new THREE.Mesh(new THREE.CylinderGeometry(0.028, 0.028, RW + 0.2, 14), toonMat("#ffc928")); outline(bar, 0.01); bar.rotation.z = PI / 2; bar.position.set(hx, RY, RZ); rail.add(bar);
  for (let i = 0; i < 5; i++) bx(rail, 0.05, 0.05, 0.05, "#15181c", hx - 0.7 + i * 0.35, RY, RZ, 0);      // grip marks along the rail
  const pens = [0, 1, 2].map((i) => { const m = new THREE.Mesh(new THREE.CylinderGeometry(0.012, 0.012, 0.16, 8), toonMat(["#e5262f", "#2a6fd6", "#ffc928"][i])); outline(m, 0.006); m.name = "floating_pen"; G.add(m); return m; });
  const drift = drifters(G, 6, c.seed + 5, hx, 0.85, 0.6);
  const CY = 4.0, A = 0.34;
  return { tick(t) {
    const w = (t % CY) / CY * PI * 2, he: Expr = (t % CY) < 3.0 ? "focus" : "grin";
    // the body floats: a hand's width off the floor, a slow bob, a slow roll; it is pulled along the rail (drifts +- 0.12 m)
    hero.root.position.set(c.heroAt[0] + hx + 0.12 * Math.sin(w), c.heroAt[1] + 0.2 + 0.03 * Math.sin(w * 2 + 1), c.heroAt[2] + 0.15);
    hero.root.rotation.z = 0.05 * Math.sin(w + 0.5);
    hero.set(t, "stand", he); drift(t);
    pens.forEach((m, i) => { m.position.set(hx - 0.5 + 0.5 * i + 0.14 * Math.sin(t * 0.7 + i * 2), 1.2 + 0.1 * Math.sin(t * 0.9 + i), 0.35 + 0.1 * Math.cos(t * 0.6 + i)); m.rotation.set(t * 0.8 + i, t * 0.5, t * 0.6 + i * 2); });
    // hand over hand: each hand reaches ahead along the rail, grips, and pulls back while the other reaches (a quarter cycle apart)
    const hand = (ph: number) => { const s = Math.sin(w * 2 + ph), cs = Math.cos(w * 2 + ph); return new Vec(hx + A * s + 0.12 * Math.sin(w), RY - 0.01 + 0.04 * Math.max(0, cs), RZ - 0.02); };
    rarm(c, hand(0)); larm(c, hand(PI * 0.9));
    return { pose: "stand", t, expr: he };
  } };
} };

/** spacewalk: a hull panel with six bolts at chest height: the right hand turns the wrench on one bolt, then swings to the next; the left hand feeds a fresh bolt from the tool tray to the hole and steadies the panel (4.8 s cycle, one bolt every 0.8 s) */
const spacewalk: ActDef = { pose: "stand", view: "actm", build(c): ActRun {
  const { hero } = c, G = grp(c), col = tint(c, "#e5262f"), hx = stand(c, -0.05, 0.12);
  const PY = 0.9, PZ = 0.66, PW = 0.72, PH = 0.36;      // the hull panel, tilted back a little so every bolt faces the lens
  const panel = new THREE.Group(); panel.name = "hull_panel"; G.add(panel); panel.position.set(hx, PY, PZ); panel.rotation.x = -0.35;
  bx(panel, PW, PH, 0.05, "#c9ced8", 0, 0, 0, 0.015); bx(panel, PW + 0.06, 0.04, 0.06, col, 0, PH / 2 + 0.02, 0, 0.01); bx(panel, PW + 0.06, 0.04, 0.06, col, 0, -PH / 2 - 0.02, 0, 0.01);
  for (const s of [-1, 1]) bx(panel, 0.04, PH + 0.1, 0.06, "#8a92a3", s * (PW / 2 + 0.02), 0, 0, 0.01);
  const BOLTS = [0, 1, 2, 3, 4, 5].map((i) => ({ x: -0.26 + (i % 3) * 0.26, y: 0.08 - 0.16 * Math.floor(i / 3) }));
  const bolts = BOLTS.map((b) => { const m = new THREE.Mesh(new THREE.CylinderGeometry(0.036, 0.036, 0.04, 6), toonMat("#4a4e60")); outline(m, 0.008); m.name = "hull_bolt"; m.rotation.x = PI / 2; m.position.set(b.x, b.y, 0.04); panel.add(m); return m; });
  const trayX = hx - 0.42; table(G, col, trayX, 0.34, 0.6, 0.3, 0.7);      // the tool tray, on a small table at his left
  const spare = new THREE.Mesh(new THREE.CylinderGeometry(0.03, 0.03, 0.035, 6), toonMat("#c8442a")); outline(spare, 0.008); spare.name = "spare_bolt"; G.add(spare);
  const wrench = new THREE.Group(); wrench.name = "wrench"; G.add(wrench); bx(wrench, 0.03, 0.22, 0.015, "#ffc928", 0, 0.08, 0, 0.008);
  const ring = new THREE.Mesh(new THREE.TorusGeometry(0.035, 0.012, 8, 14), toonMat("#ffc928")); outline(ring, 0.006); ring.name = "wrench_head"; ring.position.y = -0.04; wrench.add(ring);
  const tether = new THREE.Mesh(new THREE.TorusGeometry(0.2, 0.01, 6, 24, PI * 1.4), toonMat("#ffffff")); tether.name = "tether_line"; tether.position.set(hx + 0.4, 0.9, 0.35); G.add(tether);
  const drift = drifters(G, 4, c.seed + 9, hx, 1.0, 0.5);
  const CY = 4.8, PER = CY / 6;
  const pw = (b: { x: number; y: number }) => panel.localToWorld(new Vec(b.x, b.y, 0.09)).sub(new Vec(c.heroAt[0], c.heroAt[1], c.heroAt[2]));
  return { tick(t) {
    const u = t % CY, i = Math.floor(u / PER), f = (u % PER) / PER, he: Expr = f < 0.7 ? "effort" : "focus";
    hero.set(t, "stand", he); drift(t); panel.updateMatrixWorld(true);
    const b = BOLTS[i], nb = BOLTS[(i + 1) % 6];
    // the wrench: swings in to the bolt (0 - 0.25), turns it (0.25 - 0.8: the hand rings the bolt, 0.9 turns of 0.06 m), pulls out to the next bolt (0.8 - 1)
    const here = pw(b), nextP = pw(nb);
    const swing = seg(f, 0.8, 1.0), inn = seg(f, 0, 0.25), turn = f > 0.25 && f < 0.8 ? (f - 0.25) / 0.55 : 0;
    const base = lerpV(here, nextP, swing);
    const ringR = 0.06 * sm1(inn) * (1 - swing), ang = turn * PI * 3;
    const rh = base.clone().add(new Vec(ringR * Math.cos(ang), ringR * Math.sin(ang), 0.02 + 0.05 * (1 - inn)));
    wrench.position.copy(rh).add(new Vec(0, 0.02, 0.02)); wrench.rotation.z = ang * 0.5 + 0.4; wrench.position.add(new Vec(c.heroAt[0], c.heroAt[1], c.heroAt[2]).multiplyScalar(0)); const wp = rh.clone(); wrench.position.copy(wp.clone().add(new Vec(c.heroAt[0], c.heroAt[1], c.heroAt[2])));
    bolts.forEach((m, q) => { m.rotation.y = q === i ? ang : q < i ? PI * 3 : 0; });
    // the left hand: tool tray -> the hole of the NEXT bolt (feeds a fresh bolt), back to the tray (one trip per bolt, a ring of 0.03 m while it holds the bolt in place)
    const tray = new Vec(trayX, 0.84, 0.6), hole = pw(nb).add(new Vec(-0.06, -0.02, 0.0));
    const go = seg(f, 0.0, 0.45), ret = seg(f, 0.55, 1.0), lh0 = go < 1 ? lerpV(tray, hole, go) : lerpV(hole, tray, ret);
    const lh = lh0.add(new Vec(0.03 * Math.cos(t * 9) * (go >= 1 && ret <= 0 ? 1 : 0.3), 0.03 * Math.sin(t * 9) * (go >= 1 && ret <= 0 ? 1 : 0.3), 0));
    spare.position.copy(lh.clone().add(new Vec(0.01, -0.03, 0.02))).add(new Vec(c.heroAt[0], c.heroAt[1], c.heroAt[2])); spare.visible = !(ret > 0.9);
    rarm(c, rh); larm(c, lh);
    return { pose: "stand", t, expr: he };
  } };
} };
const sm1 = (x: number) => { x = cl(x); return x * x * (3 - 2 * x); };
void mix; void canvasTex;

export const LIVE3: Record<string, ActDef> = { launch_rocket, space_experiment, space_float, spacewalk };
