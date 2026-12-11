// Dec 4 (Nintendo): PRODUCT pieces for the BUILD room (the non-food twin of food.ts). Any product a line names (cards, a console, a handheld, a tablet console, game cartridges) is a real piece
// the hero HOLDS and shows on that line (act show_product). Generic shapes only: no look-alike hardware, brand colours only. pipeline/room_kits.PRODUCT_PARTS lists these names (a test keeps both equal).
import * as THREE from "three";
import { toonMat, outline } from "./common";

export const PRODUCTS = ["prod_deck", "prod_console", "prod_handheld", "prod_tablet", "prod_cartridge", "prod_fleet"] as const;
export type Product = (typeof PRODUCTS)[number];
export const isProduct = (n: string): n is Product => (PRODUCTS as readonly string[]).includes(n);

const part = (g: THREE.Object3D, geo: THREE.BufferGeometry, col: string, x: number, y: number, z: number, ink = 0.008) => { const m = new THREE.Mesh(geo, toonMat(col)); m.position.set(x, y, z); m.castShadow = true; if (ink) outline(m, ink); g.add(m); return m; };
const box = (g: THREE.Object3D, w: number, h: number, d: number, col: string, x: number, y: number, z: number, ink = 0.008) => part(g, new THREE.BoxGeometry(w, h, d), col, x, y, z, ink);
const cyl = (g: THREE.Object3D, r: number, h: number, col: string, x: number, y: number, z: number, ink = 0.006) => part(g, new THREE.CylinderGeometry(r, r, h, 14), col, x, y, z, ink);

/** the hand-held product, ~0.3 m, origin at its centre, front (screen / face) toward +z. Named parts are animated by useProduct() */
export const productItem = (kind: Product, accent = "#e60012", dark = "#2b2b30"): THREE.Group => {
  const g = new THREE.Group(); g.name = kind;
  if (kind === "prod_deck") {                              // a FANNED HAND of 5 playing cards (white faces, red corner pips + a centre diamond) over a red-backed deck
    box(g, 0.2, 0.3, 0.05, accent, 0.0, 0.0, -0.04, 0.006); const dm = box(g, 0.08, 0.08, 0.052, "#ffffff", 0.0, 0.0, -0.04, 0); dm.rotation.z = Math.PI / 4;   // the deck: red back with a white diamond
    const fan = new THREE.Group(); fan.name = "fan"; fan.position.set(0, -0.1, 0.02); g.add(fan);
    for (let i = 0; i < 5; i++) {
      const c = new THREE.Group(); c.name = "card" + i; c.position.z = i * 0.008; fan.add(c);
      box(c, 0.15, 0.22, 0.006, "#fbfaf4", 0, 0.11, 0, 0.004);
      for (const [x, y] of [[-0.05, 0.19], [0.05, 0.03]]) { const pp = box(c, 0.026, 0.026, 0.008, i % 2 ? "#d3202f" : "#15151a", x, y, 0.002, 0); pp.rotation.z = Math.PI / 4; }
      const mid = box(c, 0.05, 0.05, 0.008, i % 2 ? "#d3202f" : "#15151a", 0, 0.11, 0.002, 0); mid.rotation.z = Math.PI / 4;
    }
  } else if (kind === "prod_console") {                    // Dec 7 (Famicom read as a pink slab): a chunky TWO-TONE box: WHITE lower body + RED upper body (flat saturated colours), dark cartridge slot, a cartridge going in, and TWO WIRED CONTROLLERS (white pads, red buttons) joined to the front by cords
    // Dec 11 (B11, nintendo229 "FAMICOM 1983" insert read as a pale table / vent: two thin dark stripes on a washed pink top, a white cartridge on pink): the same footprint (the measured fit tables stay valid), but now a CONSOLE: WHITE lower body, saturated RED upper body, a GOLD trim band all round the seam, a dark cartridge slot with a DARK cartridge standing in it (yellow label), and RESET (red) + POWER (black) buttons on the front; the two vent-like stripes are gone
    box(g, 0.3, 0.05, 0.2, "#fbfaf6", 0, -0.025, 0, 0.007); box(g, 0.3, 0.05, 0.2, "#" + new THREE.Color(accent).multiplyScalar(0.3).getHexString(), 0, 0.025, 0, 0.007); box(g, 0.14, 0.012, 0.03, "#15151a", 0, 0.052, 0.0, 0);
    box(g, 0.304, 0.014, 0.204, "#a8741a", 0, 0.0, 0, 0); box(g, 0.3, 0.012, 0.004, "#15151a", 0, -0.03, 0.101, 0);
    box(g, 0.05, 0.022, 0.006, "#d3202f", 0.07, 0.025, 0.102, 0); box(g, 0.05, 0.022, 0.006, "#15151a", 0.125, 0.025, 0.102, 0); box(g, 0.012, 0.012, 0.006, "#7fe36a", -0.1, 0.025, 0.102, 0);
    const cart = box(g, 0.1, 0.1, 0.018, "#23262e", 0, 0.1, 0, 0.005); cart.name = "cart"; box(cart, 0.07, 0.04, 0.02, "#e8a317", 0, 0.01, 0, 0); box(cart, 0.07, 0.012, 0.022, accent, 0, -0.03, 0, 0);
    for (const [sx, nm] of [[-1, "L"], [1, "R"]] as const) {
      const pad = new THREE.Group(); pad.name = "pad" + nm; g.add(pad); box(pad, 0.085, 0.022, 0.05, "#fbfaf6", 0, 0, 0, 0.005); box(pad, 0.085, 0.006, 0.05, "#c9c9cf", 0, 0.012, 0, 0); box(pad, 0.03, 0.006, 0.02, "#15151a", -0.02, 0.013, 0, 0); cyl(pad, 0.009, 0.008, accent, 0.012, 0.013, 0, 0); cyl(pad, 0.009, 0.008, accent, 0.034, 0.013, 0, 0);
      const cord = box(g, 0.01, 0.01, 1, "#15151a", 0, 0, 0, 0); cord.name = "cord" + nm; cord.userData.sx = sx; pad.userData.sx = sx;
    }
    padRig(g, 0);
  } else if (kind === "prod_handheld") {                   // a grey handheld: lit screen, ROUND pad + 2 round buttons in a row (generic layout)
    box(g, 0.17, 0.27, 0.04, "#aeb3bb", 0, 0, 0, 0.007); box(g, 0.12, 0.1, 0.012, "#15151a", 0, 0.07, 0.022, 0);
    const scr = box(g, 0.1, 0.08, 0.013, "#9bd36a", 0, 0.07, 0.025, 0); scr.name = "screen";
    cyl(g, 0.03, 0.012, dark, -0.04, -0.07, 0.026, 0).rotation.x = Math.PI / 2;
    const b1 = cyl(g, 0.016, 0.012, accent, 0.02, -0.07, 0.026, 0); b1.rotation.x = Math.PI / 2; b1.name = "btnA"; const b2 = cyl(g, 0.016, 0.012, accent, 0.06, -0.07, 0.026, 0); b2.rotation.x = Math.PI / 2; b2.name = "btnB";
  } else if (kind === "prod_tablet") {                     // a tablet console: dark frame, bright screen, a RED grip on the left and a BLUE grip on the right (generic layout, plain colours)
    box(g, 0.26, 0.15, 0.02, "#15151a", 0, 0, 0, 0.006); const sc = box(g, 0.235, 0.125, 0.022, "#8fe0ff", 0, 0, 0.002, 0); sc.name = "screen"; box(sc, 0.1, 0.03, 0.004, "#ffffff", -0.04, 0.03, 0.002, 0); box(sc, 0.05, 0.05, 0.004, "#3b82f6", 0.06, -0.02, 0.002, 0);
    const L = box(g, 0.05, 0.17, 0.03, "#e60026", -0.157, 0, 0, 0.006); L.name = "ctrlL"; const R = box(g, 0.05, 0.17, 0.03, "#1ea0e0", 0.157, 0, 0, 0.006); R.name = "ctrlR";
    cyl(L, 0.012, 0.016, "#f4f1ea", 0, 0.04, 0.02, 0).rotation.x = Math.PI / 2; cyl(R, 0.012, 0.016, "#f4f1ea", 0, -0.04, 0.02, 0).rotation.x = Math.PI / 2;
  } else if (kind === "prod_fleet") {                      // Dec 8: a compact two-tier stack (about 2:1), not a long row (a wide product could not be 15% of the frame without touching its edges). Dec 7 ("consoles sold 870M+"): a growing ROW of DIFFERENT consoles: a box console, a handheld, a tablet console and a second console, ranked in a stack (useProduct adds units)
    const row = (name: string, x: number, y: number, build: (u: THREE.Group) => void) => { const u = new THREE.Group(); u.name = name; u.position.set(x, y, 0); g.add(u); build(u); return u; };
    row("unit0", -0.07, -0.09, (u) => { box(u, 0.2, 0.034, 0.14, "#fbfaf6", 0, -0.017, 0, 0.006); box(u, 0.2, 0.034, 0.14, accent, 0, 0.017, 0, 0.006); box(u, 0.07, 0.01, 0.02, "#15151a", 0, 0.036, 0, 0); });
    row("unit1", 0.14, -0.065, (u) => { box(u, 0.1, 0.17, 0.035, "#aeb3bb", 0, 0.085, 0, 0.006); box(u, 0.075, 0.06, 0.012, "#9bd36a", 0, 0.12, 0.02, 0); cyl(u, 0.014, 0.012, dark, -0.022, 0.04, 0.02, 0).rotation.x = Math.PI / 2; });
    row("unit2", -0.07, -0.02, (u) => { box(u, 0.2, 0.12, 0.022, "#15151a", 0, 0.06, 0, 0.006); box(u, 0.18, 0.1, 0.024, "#8fe0ff", 0, 0.06, 0.002, 0); box(u, 0.035, 0.125, 0.026, "#e60026", -0.118, 0.06, 0, 0.005); box(u, 0.035, 0.125, 0.026, "#1ea0e0", 0.118, 0.06, 0, 0.005); });
    row("unit3", 0.14, 0.11, (u) => { box(u, 0.17, 0.03, 0.12, "#fbfaf6", 0, -0.015, 0, 0.006); box(u, 0.17, 0.03, 0.12, "#2f6bd8", 0, 0.015, 0, 0.006); });
    row("unit4", -0.07, 0.1, (u) => { box(u, 0.12, 0.14, 0.03, "#e8b923", 0, 0.07, 0, 0.006); box(u, 0.08, 0.05, 0.012, "#2b3a2b", 0, 0.1, 0.018, 0); });
  } else {                                                 // Dec 8 (a game line): a CARTRIDGE going into a slot dock: grey dock with a dark slot + accent stripe, a grey cartridge with a coloured label (useProduct pushes it in and pulls it out)
    box(g, 0.16, 0.09, 0.14, "#3a3f4a", 0, -0.07, 0, 0.007); box(g, 0.16, 0.02, 0.145, accent, 0, -0.105, 0, 0.004); box(g, 0.13, 0.012, 0.03, "#0d0d11", 0, -0.0235, 0, 0);   // Dec 8: Dec 9 (Nintendo tt52 shot 17: the product's SILHOUETTE covered 0.109 of the frame at its largest camera that kept the frame edge clear): the cartridge is as wide as its dock, so the unit is one solid block, not a T (the mask pass counts silhouette pixels)
    const cart = new THREE.Group(); cart.name = "cart"; cart.position.set(0, 0.04, 0); g.add(cart); box(cart, 0.145, 0.13, 0.022, "#b7bcc4", 0, 0, 0, 0.005); box(cart, 0.1, 0.055, 0.024, accent, 0, 0.014, 0, 0); box(cart, 0.06, 0.014, 0.026, "#ffffff", 0, 0.014, 0, 0); box(cart, 0.12, 0.018, 0.024, "#15151a", 0, -0.045, 0, 0);
  }
  return g;
};

/** console controllers: `drop` (item units) lowers the two pads below the front edge and stretches their cords to reach them (insert: the hands hold the pads, the console is seen above) */
export const padRig = (g: THREE.Object3D, drop: number) => {
  for (const nm of ["L", "R"]) {
    const pad = g.getObjectByName("pad" + nm), cord = g.getObjectByName("cord" + nm); if (!pad || !cord) continue; const sx = pad.userData.sx as number;
    pad.position.set(sx * (0.09 + 0.45 * drop), -0.012 - drop, 0.19 + 0.9 * drop);
    const a = new THREE.Vector3(sx * 0.09, -0.02, 0.1), b = pad.position.clone().add(new THREE.Vector3(0, 0, -0.025)), L = a.distanceTo(b);
    cord.position.copy(a).lerp(b, 0.5); cord.scale.set(1, 1, L); cord.quaternion.setFromUnitVectors(new THREE.Vector3(0, 0, 1), b.clone().sub(a).normalize());
  }
};

/** Dec 4 (Nintendo: "he just holds it"): the hero USES the product in real, readable moves, one stroke per ~1.1 s (s runs 0..1..0 smoothly; the wrist travels >= 0.4 m per stroke, no fidgeting):
 *  deck: the hand fans the cards and DEALS the top card down onto the table; console: the cartridge is lifted out, then pushed in with a clear down-stroke; handheld: lifted up to play (screen lit, buttons
 *  pressed), then lowered (the lift itself is done by the act); tablet: a grip slides off and back on. Returns where his working hand goes (offset from the item centre, item units). */
export const useProduct = (g: THREE.Group, kind: Product, t: number, s = 0, sd = 1): THREE.Vector3 => {   // sd: +1 = the working hand is on the item's +x side, -1 = on its -x side (the act holds the product away from the camera)
  const by = (n: string) => g.getObjectByName(n);
  if (kind === "prod_deck") {
    const a = 0.1 + 0.3 * Math.min(1, s * 2); for (let i = 0; i < 5; i++) { const c = by("card" + i); if (c) c.rotation.z = (i - 2) * a; }
    const h = new THREE.Vector3(sd * 0.14 * s, -0.04 - 0.2 * s, 0.1); const top = by("card4"); if (top) { top.position.x = h.x * 0.8; top.position.y = h.y + 0.06; top.rotation.z = (4 - 2) * a * (1 - s); }
    return h;
  }
  if (kind === "prod_fleet") {      // units appear one after another (a growing row), the working hand lifts the newest one
    const n = g.userData.ins ? 5 : 3 + Math.min(2, Math.floor(s * 2 + t * 0.5));   // Dec 10: an INSERT shows the whole row from its first frame (units popping in changed the product's size between the gate's frames: no camera distance kept it >= 15% and uncut, tt54)
    for (let i = 0; i < 5; i++) { const u = by("unit" + i); if (u) { u.visible = i < n; const k = i < n ? 1 : 0; u.scale.setScalar(k); } }
    const ka = g.userData.ins ? 0.25 : 1, nu = by("unit" + (n - 1)); const fr = (s * 2 + t * 0.5) % 1; if (nu) { const b0 = (nu.userData.p0 ??= nu.position.clone()) as THREE.Vector3, p = 1 - Math.min(1, fr * 2.5); nu.position.set(b0.x + sd * ka * 0.2 * p * p, b0.y + ka * 0.2 * p * p, b0.z); }   // Dec 8: the next console is PLACED in the row: it comes in from above and the working hand carries it down onto its spot
    return new THREE.Vector3(sd * 0.0, 0.05 + ka * 0.25 * (1 - Math.min(1, fr * 2.5)), 0.08);
  }
  if (kind === "prod_console") { padRig(g, (g.userData.padDrop as number) ?? 0); const c = by("cart"); const y = 0.025 + 0.17 * (1 - s); if (c) c.position.y = y; return new THREE.Vector3(0.0, y + 0.03, 0.05); }
  if (kind === "prod_handheld") {
    const sc = by("screen") as THREE.Mesh | undefined; if (sc) (sc.material as THREE.MeshBasicMaterial).color?.setHSL(s > 0.3 ? (t * 0.6) % 1 : 0.6, 0.6, s > 0.3 ? 0.62 : 0.3);
    const A = by("btnA"), B = by("btnB"); if (A) A.position.z = 0.026 - (s > 0.5 && Math.sin(t * 9) > 0 ? 0.008 : 0); if (B) B.position.z = 0.026 - (s > 0.5 && Math.sin(t * 9) < 0 ? 0.008 : 0);
    return new THREE.Vector3(0.05, -0.07, 0.06);
  }
  if (kind === "prod_tablet") {
    const x = 0.157 + (g.userData.ins ? 0.02 : 0.12) * (1 - s), R = by(sd > 0 ? "ctrlR" : "ctrlL"); if (R) R.position.x = sd * x;   // Dec 8: the side grip on the working hand's side is DETACHED (slides clear) and attached again
    return new THREE.Vector3(sd * x, 0, 0.05);
  }
  const cart = by("cart"); const y = 0.04 + (g.userData.ins ? 0.07 : 0.16) * (1 - s); if (cart) cart.position.y = y;   // (insert: a short stroke keeps the cartridge + dock unit compact)   // Dec 8: the cartridge is pushed down into the slot and pulled out again
  return new THREE.Vector3(0, y + 0.075, 0.04);
};

/** the library piece: a small table with a tray and the product on it (~1.2 m wide), like foodStand */
export const productStand = (kind: Product, accent = "#e60012", dark = "#2b2b30"): THREE.Group => {
  const g = new THREE.Group();
  box(g, 1.2, 0.07, 0.7, "#f4efe6", 0, 0.9, 0, 0.02); for (const x of [-0.5, 0.5]) for (const z of [-0.28, 0.28]) box(g, 0.07, 0.88, 0.07, "#6b7280", x, 0.44, z, 0.012);
  box(g, 0.8, 0.03, 0.5, dark, 0, 0.955, 0, 0.012);
  const it = productItem(kind, accent, dark); it.position.set(0, 1.12, 0.02); it.scale.setScalar(1.5); g.add(it);
  return g;
};
