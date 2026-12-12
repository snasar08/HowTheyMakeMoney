// Afterhour look (Nov 16): real-3D cel-shaded characters in dense sets, one shot list driven by inputProps.ah.
// Post: lens blur (thin-lens DOF, from htmm) -> bloom (emissive) -> neutral tone mapping -> vignette.
import { probeFrame, hideClippedWallText, faceNdc, FACE_R, bystanderFit, subjectFit, camScore, workStats } from "./probe";
import React, { useEffect, useMemo, useState } from "react";
import * as THREE from "three";
import { AbsoluteFill, continueRender, delayRender, getInputProps, Sequence, useCurrentFrame } from "remotion";
import { ThreeCanvas } from "@remotion/three";
import { useThree, useFrame } from "@react-three/fiber";
import { BlendFunction, BloomEffect, ToneMappingEffect, ToneMappingMode, VignetteEffect, EffectComposer as CoreComposer, RenderPass, EffectPass } from "postprocessing";
import { LensBlur } from "../htmm/lensblur";
import { makeChar, Char, Look, Pose, Expr } from "./char";
import { makeSet, SetName } from "./sets";
import { drawCard, forgetCard, CardSpec, cardTextFrac, CARD_TEXT_MIN } from "./cards";
import { addStand, tickStand, typedCount, Stand, INDOOR_CEIL } from "./worldtext";   // Dec 1 world look: cards stand on posts, signs write themselves
import { EditFx, whipSameSet, popK, parseCount, countText, shake, makeConfetti, tickConfetti, noFlyOf, cullFx } from "./editfx";   // Nov 29 edit style
import { makeThing, isCodeThing, Thing } from "./things3d";
import { hasModel, loadModels, MODEL_INDEX } from "./models";
import { WORLD_MODELS, WORLD_SETS, loadWorldSky } from "./town";
import { DRESS_MODELS, DRESSED_SETS } from "./world";   // Dec 1 world look round 1: real sky + skyline + extras around the other sets
import { KIT_MODELS, KIT_OUTDOOR } from "./kits";
import { ACT_BRAND } from "./acts/build";
import { isFood } from "./food";
import { isProduct } from "./products";
import { AhBuild, BuildPiece, BuildSol, buildPieces, tickPieces, buildCam, frameFix, pairFix, ACT_FR } from "./buildroom";   // Dec 3 BUILD format: the room that keeps getting built
export type { AhBuildPiece } from "./buildroom";   // Dec 2: Kenney kit pieces, loaded only for the sets a shot uses
import { ACTS } from "./acts";
import { SPORTS } from "./acts/sports";
import { SPORTS2 } from "./acts/sports2";
import { SPORTS3 } from "./acts/sports3";
import { SPORTS4 } from "./acts/sports4";
import { probeFrame } from "./probe";
import { buildPops, tickPops, layoutPops, layoutCards, CARD_FLOOR, actPopupBoxes, PopSpec, PopObj } from "./pops";   // Nov 29 mention pops
import type { ActRun, ActPose } from "./acts/types";
import { buildUnits, buildJourney, Pov3, UnitsSpec, JourneySpec } from "./pov3d";
import { PovOverlay, PovHud } from "./pov";
import { GradeEffect } from "./grade";
import { tickExtras, addExtra } from "./crowd";
import { seeded } from "./common";
import { MotionBlurEffect } from "./motionblur";
import { InkEffect } from "./ink";

type V3 = [number, number, number];
/** `fg` (camera staging, Nov 26): the object is glued to the camera at this screen spot (x, y in NDC, d = metres in front of the lens): an over-the-shoulder bystander / a big blurred prop in the foreground */
export type FgSpot = { x: number; y: number; d: number };
export type AhChar = { look: Look; at?: string | V3; rot?: number; scale?: number; pose?: Pose; expr?: Expr; exprAt?: [number, Expr][]; fg?: FgSpot };
export type AhCard = CardSpec & { at?: string | V3; w?: number; rot?: number };
export type AhThing = { name: string; at?: string | V3; scale?: number; rot?: number; color?: string; text?: string; pop?: boolean; fg?: FgSpot; bg?: boolean /* Dec 2: a landmark standing big behind the hero (no slide, no shrink-to-fit) */ };
export type AhShot = { a: number; n: number; set: SetName; /** Dec 7 LIVE picture cycle: a different PICTURE of the same moment (wide + crowd / face / hand / crowd POV / prop); the camera is solved from the real hero + piece positions (camOf) */ pic?: "wide" | "crowd" | "face" | "hand" | "prop" | "mid"; /** Dec 8: the solved rig of a wide / crowd picture: a = camera azimuth round him (rad), k = distance scale, h = height scale, sx = where he stands in the frame; the planner gives every wide of a reel a new combination */ wr?: { a?: number; k?: number; h?: number; sx?: number }; /** Dec 8: the face picture's variant: an = camera angle round the face, dk = distance scale, sx = head position in the frame */ fr?: { an?: number; dk?: number; sx?: number }; /** Dec 8: the line names a place / object as its subject (an empty-of-people shot is allowed) */ obj_line?: boolean; /** a prop cut films this piece (planner: the line's own prop; a trophy only on an award line) */ pw?: string; award?: boolean; /** which real piece a "prop" cut films (rotates per cut) */ pk?: number; /** prop picture: the nth clean viewpoint round the piece (gate autofix steps it) */ pv?: number; /** fans standing between the lens and the stage (wide / crowd POV) */ crowd?: boolean; /** Dec 3 BUILD: every piece built so far; pieces with index >= add pop in on this shot (add < 0: none new) */ build?: AhBuild; view?: string; subject?: number; cam?: { from: V3; to: V3; look: V3 }; chars: AhChar[]; cards?: AhCard[]; things?: AhThing[]; coins?: boolean; pops?: PopSpec[];
  /** a scripted action around the subject (acts/*.ts): the ball, hoop, opponent... really happen; `at` places the hero */ act?: { kind: string; sway?: number; text?: string; text2?: string; color?: string; at?: V3; /** Dec 1: a long act is cut into pieces: seconds already played (the act is a pure function of time) */ off?: number; /** camera pulled in along its view ray (k < 1) */ zoom?: number; /** camera slid sideways (metres) so the piece is a new angle */ side?: number; /** Dec 4 product INSERT (1..3 = camera variant): tight on the hands using the product, no face needed */ pins?: number; /** Dec 8: which object a LIVE hand insert shows (mic / guitar / cash) */ obj?: string };
  /** POV format (Nov 24): a row of everyday objects / a follow-the-object flythrough (pov3d.ts); `hud` = the math-card stack is on screen: shift the picture down `shift` (fraction of the frame) and keep props below `ndc` */
  units?: UnitsSpec & { label?: string }; journey?: JourneySpec; hud?: { shift: number; ndc: number };
  /** Nov 29 edit style: the ONE emphasis effect of this beat (pipeline/toon.py ah_fx): glow on the card pop-in / confetti / slam-in + small camera shake */ fx?: EditFx;
  /** Dec 1 first second (pipeline/toon.py ah_open): `t0` = frames the shot's clock runs ahead (frame 0 is already mid-action, and the parts of one opening take continue the action); `hit` = the shot after the hook-title cut (whip in, cards pop fresh); `alt` = a camera move on top of the act view (closer k, swing yaw rad, lift dy) so the parts of one take are different pictures */
  t0?: number; hit?: boolean; /** Dec 1 world look camera (pipeline/toon.py ah_camera): this shot arrives in a NEW place: it opens on a high pulled-back establishing view and cranes down into its own pose */ arr?: boolean; alt?: { k: number; yaw: number; dy: number; dx?: number }; /** Dec 4 run-act tracking camera: hero height target (fraction of the frame, default 0.33); the quality-gate autofix raises it */ minHero?: number; /** Dec 1 R6 cutaway insert (pipeline/toon.py ah_cutaway): an explicit `cam` close on a named object, no hero-in-frame guards */ insert?: boolean; /** quality-gate autofix: hide the wall name in this shot (a half-visible name is a failure) */ noWallText?: boolean };
type AhProps = { test?: string; shots?: AhShot[]; pov?: PovHud; tag?: number; /** Dec 4: log the render probe (probe.ts) for every drawn frame */ probe?: boolean; /** Dec 11 (L12 plan-time pixel preview, scripts/planpix.mjs): physical frame j of the render shows the REAL frame planPix[j].f of the plan, in slot planPix[j].k with the candidate shot planPix[j].shot swapped in (when given). One page draws any list of (slot, candidate, frame): models, shaders and the clock are paid once, a slot scene is built once per candidate */ planPix?: PlanPix[] };
type PlanPix = { f: number; k: number; id?: string; shot?: AhShot };

const JEN: Look = { body: "#1b1b22", legs: "#141418", hat: "crown", glasses: "shades" };
const DEMO: AhShot[] = [   // the reference's first 5 shots (0-6.3 s)
  { a: 0, n: 14, set: "throne", view: "ws", chars: [{ look: JEN, at: "seat", pose: "sit", expr: "smug" }] },
  { a: 14, n: 56, set: "throne", view: "ms", chars: [{ look: JEN, at: "seat", pose: "sit", expr: "grin" }] },
  { a: 70, n: 28, set: "throne", view: "wide", chars: [{ look: JEN, at: "seat", pose: "sit", expr: "smug" }], cards: [{ text: "NVIDIA", kind: "sign", at: "banner", w: 4 }] },
  { a: 98, n: 31, set: "throne", view: "face", chars: [{ look: JEN, at: "seat", pose: "sit", expr: "smug", exprAt: [[0.5, "wink"], [0.7, "smug"]] }] },
  { a: 129, n: 60, set: "throne", view: "ms", chars: [{ look: JEN, at: "seat", pose: "cheer", expr: "laugh" }], coins: true },
];
const PROPS = (): AhProps => ((getInputProps() as { ah?: AhProps }).ah ?? {});

const LOOKS: Look[] = [JEN, { body: "#2f6fd8", hat: "hardhat", hatColor: "#f2c230", hatText: "GOOGLE" }, { body: "#e2453c", hat: "hair", hair: "#2a1d16" },
  { body: "#1f2b55", hat: "cap", hatColor: "#1f2b55", text: "FBI" }, { body: "#b59a6a", hat: "fedora", hatColor: "#2b2522" }];
const POSES: Pose[] = ["stand", "cheer", "wave", "walk", "dig", "point", "shrug", "sit"];
const EXPRS: Expr[] = ["smile", "grin", "smug", "laugh", "shock", "sad", "angry", "wink", "neutral", "scream"];
const SETS: SetName[] = ["throne", "office", "diner", "lab", "stall", "field", "ring", "track", "graveyard", "boardroom", "street", "beach"];

/** the shot list for this render: inputProps.ah.shots, a test layout, or the demo */
const shotsFor = (p: AhProps): AhShot[] => {
  if (p.test === "chars") return [
    { a: 0, n: 30, set: "throne", cam: { from: [0, 1.7, 9.5], to: [0, 1.7, 9.2], look: [0, 1.1, 0] }, chars: LOOKS.map((l, i) => ({ look: l, at: [(i - 2) * 1.4, 0, 0] as V3, pose: POSES[i], expr: EXPRS[i] })) },
    { a: 30, n: 30, set: "throne", view: "face", chars: [{ look: JEN, at: [0, 0, 0], pose: "stand", expr: "smile", exprAt: EXPRS.map((e, i) => [i * 0.1, e] as [number, Expr]) }] },
    { a: 60, n: 30, set: "throne", cam: { from: [0, 1.7, 9.5], to: [0, 1.7, 9.2], look: [0, 1.1, 0] }, chars: LOOKS.map((l, i) => ({ look: l, at: [(i - 2) * 1.4, 0, 0] as V3, pose: POSES[(i + 5) % 8], expr: EXPRS[(i + 5) % 10] })) },
  ];
  if (p.test === "things") {
    const ALL = ["shoe", "springshoe", "chip", "gpu", "cash", "cashstack", "coins", "goldbar", "trophy", "medal", "crown", "ring", "car", "sportscar", "bus", "truck", "rocket", "phone", "laptop", "tv", "monitor", "clock", "books", "letter", "newspaper", "briefcase", "shovel", "pickaxe", "box", "crate", "basketball", "football", "hoop", "mic", "headset", "controller", "burger", "pizza", "coffee", "plant", "robot", "drone", "satellite", "globe", "house", "factory", "stadium", "plane", "yacht", "chart", "arrowup", "arrowdown", "lightbulb", "lock", "key", "heart", "bomb", "fire", "camera"];
    const out: AhShot[] = [];
    for (let k = 0; k * 12 < ALL.length; k++) out.push({ a: k * 30, n: 30, set: "office", cam: { from: [0, 1.6, 7.2], to: [0, 1.6, 7.0], look: [0, 1.25, 0] }, chars: [],
      things: ALL.slice(k * 12, k * 12 + 12).map((nm, i) => ({ name: nm, at: [((i % 3) - 1) * 0.85, 0.1 + (3 - Math.floor(i / 3)) * 0.8, 1.5] as V3, fit: 0.5 }) as AhThing) });
    return out;
  }
  if (p.test === "models") {   // contact sheets of the CC0 library: 12 per shot; props {"ah":{"test":"models","from":0}} starts at that index
    const ALL = Object.keys(MODEL_INDEX).sort(), from = (p as AhProps & { from?: number }).from ?? 0, out: AhShot[] = [];
    for (let k = 0; k < 6 && from + k * 12 < ALL.length; k++) out.push({ a: k * 30, n: 30, set: "office", cam: { from: [0, 1.6, 7.2], to: [0, 1.6, 7.0], look: [0, 1.25, 0] }, chars: [],
      things: ALL.slice(from + k * 12, from + k * 12 + 12).map((nm, i) => ({ name: nm, at: [((i % 3) - 1) * 0.85, 0.1 + (3 - Math.floor(i / 3)) * 0.8, 1.5] as V3, fit: 0.5 }) as AhThing) });
    return out;
  }
  if (p.test === "sets") return SETS.map((s, k) => ({ a: k * 30, n: 30, set: s, cam: { from: [0, 1.6, 7], to: [0, 1.6, 6.6], look: [0, 1.2, 0] }, chars: [{ look: JEN, at: [0, 0, 0], pose: "stand", expr: "smile" }] }));
  return p.shots ?? DEMO;
};
/** Dec 7 (Sam, Taylor: walls of giant fan heads): the crowd POV and the wide are HIGH angles from the back of the hall; the fans are LOW silhouettes (their head tops solved onto the bottom quarter of the frame) and the singer stands in the upper middle, face clear */
const PIC_A_MAX = 0.7;      // rad: the widest picture-camera azimuth off his face (40 deg; with the act's sway the gate measured 33 - 57 deg at 0.8)
export const picRig = (pic: string, hx: number, hb: number, hz: number, sd = 1, wr?: { a?: number; k?: number; h?: number; sx?: number }, lift = 0): { from: V3; look: V3 } => {   // Dec 10: `lift` = metres the look target rises, so the hero stands LOWER in the frame (a carded wide: the figure card needs a free top band, 3 cards sat on his face at 41% hero height)
  const bx = wr ? 0 : pic === "crowd" ? 0.3 : 3.2 * sd, by = pic === "crowd" ? 5.4 : 4.2, bz = wr ? (pic === "crowd" ? 8.8 : 8.06) : pic === "crowd" ? 8.8 : 7.4, ly = pic === "crowd" ? 0.55 : 0.7, lz = pic === "crowd" ? 0 : -0.3;
  if (!wr) return { from: [hx + bx, hb + by, hz + bz], look: [hx, hb + ly + lift, hz + lz] };
  const a = wr.a ?? 0, k = wr.k ?? 1, h = wr.h ?? 1, sx = wr.sx ?? 0, c = Math.cos(a), sn = Math.sin(a);      // Dec 8: azimuth a round the hero, distance k, height h, and the look target slid sideways by sx (he stands off-centre)
  const ox = (bx * c + bz * sn) * k, oz = (-bx * sn + bz * c) * k, from: V3 = [hx + ox, hb + by * h, hz + oz], fl = Math.hypot(ox, oz) || 1, rx = oz / fl, rz = -ox / fl;
  return { from, look: [hx + rx * sx * 0.42 * k * 3.0, hb + ly + lift, hz + lz + rz * sx * 0.42 * k * 3.0] };
};
/** solves where a fan of height `topY` must stand so that his head top lands on NDC y = ty in this camera (fans differ in height: each is solved on its own); `row` = lateral positions across the frame */
const CARD_LIFT = 0.6;      // Dec 10: a carded wide looks 0.6 m higher (the hero stands ~0.3 NDC lower): jokic 5 / 12, oprah 11 had the figure card over 11-55% of his face
const FAN_MIN_DEPTH = 3.0;      // Dec 10 (taylor 1: one fan at 2.1 m covered 22% of the frame = bystander_big): 3 m (was 2)      // metres from the lens: nearer than this a fan fills the picture
const fanSolver = (rig: { from: V3; look: V3 }, fov: number) => {
  const cam = new THREE.PerspectiveCamera(fov, 1080 / 1920, 0.1, 100); cam.position.set(...rig.from); cam.lookAt(...rig.look); cam.updateMatrixWorld(true); cam.updateProjectionMatrix();
  const fx = rig.look[0] - rig.from[0], fz = rig.look[2] - rig.from[2], fl = Math.hypot(fx, fz), f: [number, number] = [fx / fl, fz / fl], rt: [number, number] = [-f[1], f[0]], tf = Math.tan((fov * Math.PI) / 360);
  const depth = (topY: number, ty: number) => { let lo = 1.2, hi = 9; for (let i = 0; i < 26; i++) { const d = (lo + hi) / 2, p = new THREE.Vector3(rig.from[0] + f[0] * d, topY, rig.from[2] + f[1] * d).project(cam); if (p.y > ty) hi = d; else lo = d; } return (lo + hi) / 2; };
  return { depth, at: (d: number, lat: number): [number, number] => [rig.from[0] + f[0] * d + rt[0] * lat, rig.from[2] + f[1] * d + rt[1] * lat], halfW: (d: number) => d * tf * (1080 / 1920) };
};
const PROP_PICK: Record<string, string[]> = { sing_stage: ["trophy", "guitar", "banner", "mic"], guitar: ["trophy", "mic", "banner", "guitar"], default: ["cash", "desk", "screen", "trophy", "banner"] };   // Dec 7: which real piece a "prop" cut films (first match)
const SHOTS_ = shotsFor(PROPS());
/** Dec 4 (Nintendo v5): a product insert (act.pins) films the hands + the product from a tight explicit camera (the product >= 15% of the frame); the act places him at BASE and he holds it at HOLD */
export const INS_DIST: Record<string, number> = { prod_deck: 2.5, prod_console: 3.1, prod_handheld: 2.3, prod_tablet: 2.4, prod_cartridge: 2.8, tv: 4.2 };
const prepInsert = (s: AhShot) => {      // Dec 11 (L12): a function, so a plan-pixel candidate gets the very same insert camera as a planned shot
  if (!s.act?.pins || s.cam) return;
  const at: V3 = s.act.at ?? (s.chars[s.subject ?? 0]?.at as V3 | undefined) ?? [0, 0, 0], v = s.act.pins, sg = v === 2 ? -1 : 1;
  if (s.act.kind === "guitar" || s.act.kind === "sing_stage" || s.act.kind === "count_cash") {      // Dec 7 (Sam, Taylor: a giant guitar body filled the frame): the LIVE hand insert = the shared insert rig, the object >= 15% of the frame, forearms from the bottom doing the act
    const ob = s.act.obj ?? (s.act.kind === "guitar" ? "guitar" : "mic"), look: V3 = [at[0] + 0.5, at[1] + 1.2, at[2] + 0.65], d = ob === "guitar" ? 1.5 : ob === "cash" ? 1.6 : 1.15, yaw = 0.1 * sg, ly = ob === "guitar" ? -0.08 : 0;      // Dec 12 (L26, taylor 5: product 13.6% visible + box under the bottom edge): the guitar's hands (forearm reach) pin its bottom, so the CAMERA sinks 0.08 m: the whole picture rides 0.09 up, the box sits inside +-0.95 and the guitar can grow 8% (act S 0.80)
    s.cam = { from: [look[0] + Math.sin(yaw) * d * 1.04, look[1] + 0.06 + ly, look[2] + Math.cos(yaw) * d * 1.04], to: [look[0] + Math.sin(yaw) * d * 0.96, look[1] + 0.02 + ly, look[2] + Math.cos(yaw) * d * 0.96], look: [look[0], look[1] + ly, look[2]] }; s.insert = true; delete s.alt; return;
  }
  const prod = [...(s.build?.pieces ?? [])].reverse().find((q) => isProduct(q.name))?.name ?? "prod_console", d = s.act.kind === "play_game" ? INS_DIST.tv : INS_DIST[prod] ?? 2.4;
  const look: V3 = s.act.kind === "play_game" ? [at[0] + 0.95, at[1] + 1.15, at[2] + 0.4] : [at[0] + 0.5, at[1] + 1.2, at[2] + 0.65];
  const yaw = 0.18 * sg * (v === 3 ? 0.4 : 1);
  s.cam = { from: [look[0] + Math.sin(yaw) * d * 1.06, look[1] + 0.22, look[2] + Math.cos(yaw) * d * 1.06], to: [look[0] + Math.sin(yaw) * d * 0.94, look[1] + 0.12, look[2] + Math.cos(yaw) * d * 0.94], look }; s.insert = true; delete s.alt;
};
for (const s of SHOTS_) prepInsert(s);
const PIX_ = PROPS().planPix ?? [];      // plan-pixel candidates (scripts/planpix.mjs)
for (const e of PIX_) if (e.shot) prepInsert(e.shot);
const ALL_SHOTS_ = [...SHOTS_, ...PIX_.flatMap((e) => (e.shot ? [e.shot] : []))];      // (what the models are loaded for: every candidate too)
/** every library model the shot list needs: loaded up front so rendering stays deterministic */
const USES_WORLD = ALL_SHOTS_.some((s) => WORLD_SETS.includes(s.set) || DRESSED_SETS.includes(s.set as never) || KIT_OUTDOOR.includes(s.set));
const MODEL_NAMES = [...new Set([...(USES_WORLD ? [...WORLD_MODELS, ...DRESS_MODELS] : []), ...ALL_SHOTS_.flatMap((s) => [...(KIT_MODELS[s.set] ?? []), ...(s.things ?? []).map((t) => t.name), ...(s.build?.pieces ?? []).map((p) => p.name), ...((s.act ? ACTS[s.act.kind]?.models : undefined) ?? []), ...(s.pops ?? []).filter((p) => p.model).map((p) => p.model!)])].filter((n) => !isCodeThing(n) && hasModel(n)))];
export const AH_FRAMES = Math.max(1, ...SHOTS_.map((s) => s.a + s.n));

/** camera presets relative to the subject's head (x, z of the subject; head at y ~1.55 standing, ~1.15 sitting) */
const VIEWS: Record<string, { from: V3; to: V3; look: V3; blur: number }> = {
  ws: { from: [0, 2.6, 11], to: [0, 2.4, 9.8], look: [0, 1.2, 0], blur: 0 },
  wide: { from: [0, 2.0, 8.5], to: [0, 2.0, 7.6], look: [0, 1.6, 0], blur: 2 },
  ms: { from: [0.2, 1.5, 4.4], to: [0.15, 1.5, 3.9], look: [0, 1.3, 0], blur: 8 },
  // opener (Nov 23): the hero is big from frame 0 and the camera pushes in hard; he sits low in frame so the hook title above never covers him or his card
  hook: { from: [0.1, 1.95, 6.0], to: [0.1, 1.9, 4.9], look: [0, 1.95, 0], blur: 3 },
  cu: { from: [0.3, 1.55, 2.6], to: [0.25, 1.55, 2.3], look: [0, 1.45, 0], blur: 12 },
  face: { from: [0.35, 1.45, 2.7], to: [0.3, 1.45, 2.4], look: [0, 1.38, 0], blur: 14 },
  low: { from: [0.8, 0.6, 3.6], to: [0.7, 0.6, 3.2], look: [0, 1.4, 0], blur: 8 },
  // POV format round 2 (Nov 24): the same sets from the other side / from above, so neighbouring views of one set never look alike
  wideL: { from: [-3.4, 2.1, 8.0], to: [-3.0, 2.0, 7.2], look: [0, 1.6, 0], blur: 2 },
  wideR: { from: [3.4, 2.1, 8.0], to: [3.0, 2.0, 7.2], look: [0, 1.6, 0], blur: 2 },
  hi: { from: [0.5, 4.2, 8.6], to: [0.5, 3.9, 7.8], look: [0, 1.0, 0], blur: 2 },
  msL: { from: [-1.7, 1.5, 4.1], to: [-1.5, 1.5, 3.7], look: [0, 1.3, 0], blur: 8 },
  msR: { from: [1.7, 1.5, 4.1], to: [1.5, 1.5, 3.7], look: [0, 1.3, 0], blur: 8 },
  // act views (acts/*.ts): whole body + the hoop / goal / opponent in frame, little blur
  act: { from: [1.4, 2.2, 11.2], to: [1.4, 2.2, 10.4], look: [1.4, 2.0, 0], blur: 1 },     // scene extends to the hero's right
  acts: { from: [0.9, 2.4, 13.2], to: [0.9, 2.4, 12.4], look: [0.9, 2.1, 0], blur: 1 },   // jump shot: shooter + hoop both whole (Nov 18)
  actl: { from: [0.25, 2.2, 10.2], to: [0.25, 2.2, 9.5], look: [0.25, 2.0, 0], blur: 1 },  // run-in from the right, hoop on the left
  actw: { from: [0.1, 1.95, 11.4], to: [0.1, 1.95, 10.6], look: [0.1, 1.8, 0], blur: 1 },
  actd: { from: [0.5, 2.2, 10.2], to: [0.5, 2.2, 9.5], look: [0.5, 2.0, 0], blur: 1 },
  actc: { from: [0, 1.9, 9.4], to: [0, 1.9, 8.7], look: [0, 1.8, 0], blur: 1 },
  actm: { from: [0.8, 1.5, 7.4], to: [0.8, 1.5, 6.8], look: [0.75, 1.2, 0], blur: 1 },
  acttd: { from: [1.2, 1.45, 6.0], to: [1.2, 1.45, 5.5], look: [1.15, 1.1, 0], blur: 1 },   // Dec 1 R1: touchdown run toward the lens: the hero is ~1/3 of the frame height at the start of the run (was a speck in actm)
  actb: { from: [0.8, 1.15, 8.4], to: [0.8, 1.15, 7.8], look: [0.8, 0.95, 0], blur: 1 },   // build_tools (Nov 26): hero AND the whole wooden house frame he nails, not a crop of one post
  actsing: { from: [0.5, 1.95, 5.4], to: [0.5, 1.9, 4.9], look: [0.1, 1.65, 0], blur: 1 },   // singer close on the stage
  actf: { from: [0.45, 1.6, 6.3], to: [0.4, 1.6, 5.8], look: [0.35, 1.4, 0], blur: 1 },      // hero at the camera's eyepiece, lens pointing right
  actcode: { from: [0.3, 1.6, 5.2], to: [0.3, 1.6, 4.7], look: [0.2, 1.4, 0], blur: 1 },     // seated coder, middle screen + DEPLOY button
  actt: { from: [0.3, 2.0, 8.0], to: [0.3, 2.0, 7.4], look: [0.3, 1.9, 0], blur: 1 },
};
/** Dec 1 R3 (world look): k is 1.0 now (the Nov 16 pull-in made the acted hero ~45% of the frame; the place shot is the default, see toon.py ah_world). Nov 16 (owner: the acted hero was ~1/8 of the frame): pull each act view in along its own view ray (k < 1 = closer) and aim lower, so the whole body fills ~45% of the frame height; the head-in-frame guard below still backs off for jumps */
const ACT_CLOSER: Record<string, [number, number]> = { acts: [1.0, -0.12], act: [1.0, -0.25], actl: [1.0, -0.25], actw: [1.0, -0.2], actd: [1.0, -0.25], actc: [1.0, -0.2], actm: [1.0, -0.08], actb: [1.0, -0.05], actsing: [1.0, -0.05], actf: [1.0, -0.05], actcode: [1.0, 0], actt: [1.0, -0.2] };
for (const [n, [k, dy]] of Object.entries(ACT_CLOSER)) {
  const v = VIEWS[n], c = (p: V3): V3 => [v.look[0] + (p[0] - v.look[0]) * k, v.look[1] + (p[1] - v.look[1]) * k + dy, v.look[2] + (p[2] - v.look[2]) * k];
  v.from = c(v.from); v.to = c(v.to); v.look = [v.look[0], v.look[1] + dy, v.look[2]];
}
const GLIDE_F = 9, WHIP_F = 5, WHIP_YAW = 0.7, WHIP_BLUR = 0.17;
const HOOK_F = 52;   // frames the frame-0 hook title can stay up (render.py _hook_dur caps it at 1.7 s)
const lerp = (a: V3, b: V3, u: number): V3 => [a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u, a[2] + (b[2] - a[2]) * u];
// refgap round 2 (Nov 26): the reference camera glides (symmetric ease, never a dead stop): in-out ease mixed with a little linear drift,
// and the ordinary views travel 1.5x as far (a slow push-in during the hold; the bursts come from the transitions below)
const ease = (u: number) => { const x = Math.max(0, Math.min(1, u)); return 0.35 * x + 0.65 * x * x * (3 - 2 * x); };
for (const [n, v] of Object.entries(VIEWS)) if (!n.startsWith("act")) v.to = lerp(v.from, v.to, 1.5);
// refgap round 5: lower camera heights (the reference shoots up at people), more background blur on every ordinary view
for (const n of ["ms", "msL", "msR", "wide", "wideL", "wideR", "cu", "face"]) { VIEWS[n].from = [VIEWS[n].from[0], VIEWS[n].from[1] - 0.3, VIEWS[n].from[2]]; VIEWS[n].to = [VIEWS[n].to[0], VIEWS[n].to[1] - 0.3, VIEWS[n].to[2]]; }
for (const [n, b] of Object.entries({ ws: 10, wide: 13, wideL: 13, wideR: 13, ms: 16, msL: 16, msR: 16, cu: 18, face: 20, low: 16, hi: 7 })) VIEWS[n].blur = b;
// Dec 1 (best-shorts #6): the far views left the hero tiny with 40-45% of the frame empty: pull them in along their own view ray (k < 1 = closer) and aim a little lower
for (const [n, k] of Object.entries({ ws: 0.8, wide: 0.78, wideL: 0.8, wideR: 0.8 })) {
  const v = VIEWS[n], dy = -0.18, c = (p: V3): V3 => [v.look[0] + (p[0] - v.look[0]) * k, v.look[1] + (p[1] - v.look[1]) * k, v.look[2] + (p[2] - v.look[2]) * k];
  v.from = c(v.from); v.to = c(v.to); v.look = [v.look[0], v.look[1] + dy, v.look[2]];
}
// camera round (Nov 26, owner: "every shot is the same frontal medium"): angles the director cycles through. Written as final values (no 1.5x travel);
// the head stays at NDC y +0.1..+0.5 (above the caption band, below the title bar) at every moment of the move (checked with C:/cmp/camC/proj.py)
Object.assign(VIEWS, {
  worm: { from: [1.3, 0.3, 6.0], to: [1.1, 0.35, 5.5], look: [0, 1.05, 0], blur: 14 },        // low angle, looking up at him
  thirdL: { from: [1.8, 1.3, 6.6], to: [1.6, 1.3, 6.1], look: [0.42, 1.15, 0], blur: 16 },      // him on the left third
  thirdR: { from: [-1.8, 1.3, 6.6], to: [-1.6, 1.3, 6.1], look: [-0.42, 1.15, 0], blur: 16 },   // him on the right third
  hi2: { from: [1.8, 4.4, 6.2], to: [1.6, 4.1, 5.7], look: [0.1, 1.0, 0], blur: 8 },           // high 3/4 angle, looking down
  ots: { from: [3.0, 1.5, 8.2], to: [2.8, 1.5, 7.6], look: [-0.5, 1.2, 0], blur: 14 },        // over the shoulder: the bystander (fg) is glued to the left edge
  top: { from: [0.2, 7.4, 1.5], to: [0.2, 6.8, 1.3], look: [0, 0.9, 0.15], blur: 5 },           // overhead, straight down at the table / desk (counting, dealing)
  wideLow: { from: [3.6, 0.7, 9.4], to: [3.2, 0.75, 8.6], look: [0, 1.3, 0], blur: 10 },       // wide establishing shot from the floor
} as Record<string, { from: V3; to: V3; look: V3; blur: number }>);
/** views that hold their composition (no sideways truck: he must not drift off the third) and the roll (dutch tilt, rad) each one leans into */
const NO_TRUCK = new Set(["worm", "thirdL", "thirdR", "hi2", "ots", "wideLow", "top"]);
const TILT: Record<string, number> = { worm: 0.15, thirdL: 0.08, thirdR: -0.08, hi2: -0.12, ots: -0.05, wideLow: 0.11 };

// Dec 1 WORLD LOOK camera (helper B): a wider lens for the far views (the place is the picture, the hero sits small inside it), a slightly wider lens for the mediums,
// ordinary shots alternate push-in / pull-back / crane, far views put the hero on a third, and a shot that arrives in a NEW place opens on a high pulled-back
// establishing view that cranes down into its own pose. pipeline/facemap.py mirrors every number below (_fov_of, _move_of, _FAR_OFF) for the face / safe-area logic.
const FAR_FOV = new Set(["ws", "wide", "wideL", "wideR", "wideLow", "hi", "hi2"]), MID_FOV = new Set(["ms", "msL", "msR", "thirdL", "thirdR", "ots", "low", "worm"]);
const FAR_OFF = new Set(["ws", "wide", "wideL", "wideR", "hi"]), FAR_OFF_M = 0.6;   // metres the far views slide sideways: the hero stands on a third, the place fills the rest
const MOVE_SKIP = new Set(["face", "cu", "hook", "low", "worm", "top"]);   // close views only push in
const ARR_K = 0.75, ARR_LIFT = 2.0, ARR_FRAC = 0.55, ARR_MAXD = 11.5;
// Dec 1 world look round 4 (mirrored in pipeline/facemap.py ROOM_HALF / MIN_HERO_RENDER, checked by pipeline/guard_layout.py):
// enclosed rooms: |camera x| stays inside the side walls (198 bathroom: a swung camera ended up behind the wall: only a wall in frame);
// minimum hero size: feet to hair top is at least MIN_HERO of the frame height (0.2 on the arrival crane): the camera dollies in along the camera->hero ray.
const ROOM_HALF: Record<string, number> = { arcade: 6.6, bathroom: 4.2, garage: 3.9, classroom: 5.6, office: 5.1, diner: 4.6, lab: 5.1, gym: 7.6, studio: 7.6, mansion: 7.1, store: 6.6, boardroom: 5.2, buildroom: 7.4 };
// round 4: one dominant colour mood per place (grade.ts multiplies the picture by it) + how much window-shaft / haze the place gets
const WARM_M: [number, number, number] = [1.09, 1.0, 0.86], COOL_M: [number, number, number] = [0.9, 1.0, 1.1], VIO_M: [number, number, number] = [1.0, 0.9, 1.12];
const MOOD_NONE = { t: [1, 1, 1] as [number, number, number], beam: 0.3 };
const MOOD: Record<string, { t: [number, number, number]; beam: number }> = {
  office: { t: WARM_M, beam: 1 }, store: { t: WARM_M, beam: 1 }, diner: { t: WARM_M, beam: 1 }, mansion: { t: WARM_M, beam: 1 }, kitchen: { t: WARM_M, beam: 1 }, classroom: { t: WARM_M, beam: 1 },
  stall: { t: WARM_M, beam: 0.7 }, buildroom: { t: WARM_M, beam: 0.6 }, studio: { t: WARM_M, beam: 0.8 }, gym: { t: WARM_M, beam: 0.7 }, town: { t: WARM_M, beam: 0.6 }, farm: { t: WARM_M, beam: 0.6 }, beach: { t: WARM_M, beam: 0.6 },
  lab: { t: COOL_M, beam: 0.8 }, bathroom: { t: COOL_M, beam: 0.9 }, garage: { t: COOL_M, beam: 0.9 }, boardroom: { t: WARM_M, beam: 0.9 }, factory: { t: COOL_M, beam: 0.8 }, showroom: { t: COOL_M, beam: 0.8 },
  throne: { t: VIO_M, beam: 0.5 }, stage: { t: VIO_M, beam: 0.4 }, street: { t: VIO_M, beam: 0.3 }, space: { t: VIO_M, beam: 0.2 },
};
/** Dec 9 LIVE zones: the shot's key / rim / window lights follow the ZONE (tint, strength): the stage-bright key (130) on a dark studio / bus floor was the pale cream floor under the person in every zone */
const ZONE_KEY: Record<string, [string, number]> = { mirror: ["#ffb4c4", 0.62], studio: ["#ffc070", 0.45], bus: ["#ff9c40", 0.38], gym: ["#f4f8ff", 0.7], press: ["#ffb48a", 0.5], field: ["#fff4d0", 0.85], board: ["#ffffff", 0.7], lab: ["#eef6ff", 0.7], edit: ["#c8f0c8", 0.4] };      // Dec 11 (LIVE round 4: the studio / press / edit key lights were BLUE (#7088ff ...) and turned every head grey-violet, taylor 1 / 4 / 10): each zone key is warm, rose or teal-green, never blue; pipeline/room_kits.py ZONE_KEY + tests/test_live_places.py keep skin warm
const ZONE_MOOD: Record<string, [number, number, number]> = { mirror: [1.18, 0.98, 1.04], studio: [1.04, 0.9, 0.8], bus: [1.15, 0.9, 0.66], gym: [0.98, 1.0, 0.96], press: [1.12, 0.9, 0.84], field: [0.98, 1.06, 0.9], board: [1, 1, 1], lab: [0.98, 1.0, 1.0], edit: [0.98, 0.98, 0.9] };      // Dec 11 (taylor 1 / 4 / 10 on cloud 48730028237: studio [0.62, 0.74, 1.1] multiplied a light skin to grey-violet, hue 266-288): every mood keeps skin warm (room_kits.ZONE_MOOD is the same table, tests/test_live_places.py proves it on light / medium / dark skin)
const MIN_HERO = 0.25, MIN_HERO_ARR = 0.2, MIN_HERO_LIVE = 0.36;   // Dec 3 LIVE: in his own room the hero is at least ~36% of the frame height, never cropped small by a board
const RUN_ACTS = new Set([...Object.keys(SPORTS), ...Object.keys(SPORTS2), ...Object.keys(SPORTS3), ...Object.keys(SPORTS4)].filter((k) => k !== "trophy_lift" && k !== "count_cash"));   // the hero runs / jumps: the act's own dolly-back guard frames him
function minSize(pos: V3, look: V3, fov: number, sp: V3, rootY: number, hy: number, target: number): V3 {
  const c = new THREE.PerspectiveCamera(fov, 1080 / 1920, 0.1, 400); c.position.set(...pos); c.lookAt(...look); c.updateMatrixWorld(true);
  const top = new THREE.Vector3(sp[0], rootY + hy + 0.45, sp[2]).project(c), bot = new THREE.Vector3(sp[0], rootY, sp[2]).project(c);
  if (top.z > 1 || bot.z > 1) return pos;
  const frac = Math.abs(top.y - bot.y) / 2;
  if (frac >= target || frac < 0.01) return pos;
  const k = Math.max(0.5, frac / target), cy = rootY + (hy + 0.45) / 2;
  return [sp[0] + (pos[0] - sp[0]) * k, cy + (pos[1] - cy) * k, sp[2] + (pos[2] - sp[2]) * k];
}
/** Dec 11 (L7, cloud 48743494597: subject_occluded oprah 4 / messi 3, face_cut jokic 2): the lens never stands where something blocks him. When the gate's own measures (probe.camScore: subject >= 90% visible, nobody else's face cut by the frame edge, no bystander over 17%) fail at the planned camera, the lens
 *  orbits the hero (small angles first, both signs, never more than CLEAR_ANG off the way his face points) and, for an acted cut, backs off along the ray, until the first clean spot; none clean = the best one. The picture cameras (wide / mid / face) orbit only (hero size is their own rule). */
const CLEAR_ANG = 1.05;
const SWEEP_MEMO = new Map<string, number[]>();      // Dec 11 (L9): the lens offset a shot's sweep settled on (mode, orbit, dolly, truck): tried first on the next frame, so a moving hero does not flip the camera between equal candidates
export const clearCam = (root: THREE.Object3D, heroRoot: THREE.Object3D, fov: number, from: V3, look: V3, hx: number, hz: number, fx: number, fz: number, dollies: number[], cards: Set<THREE.Object3D>, memoKey?: string, guardHead = false): { from: V3; look: V3 } => {
  const tc = new THREE.PerspectiveCamera(fov, 1080 / 1920, 0.1, 400);
  let ho0 = 0;
  const score = (f: V3, l: V3): number => { tc.position.set(...f); tc.lookAt(...l); tc.updateProjectionMatrix(); tc.updateMatrixWorld(true); const info = { hout: 0 }; let sc = camScore(root, heroRoot, tc, 0.9, 0.17, cards, info);
    const wk = workStats(root, tc); if (wk && wk.vis) sc = Math.min(sc, wk.share / 0.02, wk.face / 0.4);      // (the seated act's paper stays in the picture, facing the lens: the gate's sit_idle with a margin)
    if (guardHead && info.hout > ho0 + 0.03) sc = Math.min(sc, 0.4);      // (a last-word sweep never cuts more of his head than the lens it replaces)
    return Math.min(1, sc); };
  { tc.position.set(...from); tc.lookAt(...look); tc.updateProjectionMatrix(); tc.updateMatrixWorld(true); const info0 = { hout: 0 }; camScore(root, heroRoot, tc, 0.9, 0.17, cards, info0); ho0 = info0.hout; }
  const s0 = score(from, look);
  if (s0 >= 1) return { from, look };
  const fl = Math.hypot(fx, fz), rot = (p: V3, d: number): V3 => { const dx = p[0] - hx, dz = p[2] - hz, c = Math.cos(d), sn = Math.sin(d); return [hx + dx * c + dz * sn, p[1], hz - dx * sn + dz * c]; };
  const angOk = (f2: V3): boolean => { if (fl <= 0.03) return true; const cx = f2[0] - hx, cz = f2[2] - hz, cl = Math.hypot(cx, cz) || 1; return Math.acos(Math.max(-1, Math.min(1, (cx * fx + cz * fz) / (cl * fl)))) <= CLEAR_ANG; };
  const orbit = (d: number, k: number): { f: V3; l: V3 } => { const f1 = rot(from, d), l1 = rot(look, d); return { f: k === 1 ? f1 : [l1[0] + (f1[0] - l1[0]) * k, l1[1] + (f1[1] - l1[1]) * k, l1[2] + (f1[2] - l1[2]) * k], l: l1 }; };
  const vx = look[0] - from[0], vz = look[2] - from[2], vl = Math.hypot(vx, vz) || 1, px = vz / vl, pz = -vx / vl;
  const truck = (sh: number, d: number, k: number): { f: V3; l: V3 } => { const f1 = rot(from, d), l1 = rot(look, d); return { f: [l1[0] + (f1[0] - l1[0]) * k + px * sh, f1[1] + (f1[1] - l1[1]) * (k - 1), l1[2] + (f1[2] - l1[2]) * k + pz * sh], l: [l1[0] + px * sh, l1[1], l1[2] + pz * sh] }; };
  let best = { from, look }, bs = s0;
  const memo = memoKey ? SWEEP_MEMO.get(memoKey) : undefined;
  if (memo) { const c = memo[0] === 0 ? orbit(memo[1], memo[2]) : truck(memo[3], memo[1], memo[2]); if (angOk(c.f)) { const sc = score(c.f, c.l); if (sc > bs + 1e-6) { bs = sc; best = { from: c.f, look: c.l }; if (sc >= 1) return best; } } }
  for (const k of dollies) for (const d of [0, 0.2, -0.2, 0.4, -0.4, 0.6, -0.6, 0.8, -0.8, 1.0, -1.0]) {
    if (d === 0 && k === 1) continue;      // (that is the planned lens, scored above)
    const c = orbit(d, k); if (!angOk(c.f)) continue;
    const sc = score(c.f, c.l);
    if (sc > bs + 1e-6) { bs = sc; best = { from: c.f, look: c.l }; if (memoKey) SWEEP_MEMO.set(memoKey, [0, d, k, 0]); if (sc >= 1) return best; }
  }
  if (bs < 1 && dollies.length > 1) {      // phase 2 (acted cuts): the lens trucks sideways (his work / partner is off to one side of the frame)
    for (const sh of [0.45, -0.45, 0.9, -0.9, 1.35, -1.35]) for (const d of [0, 0.3, -0.3]) for (const k of [1, 0.85, 1.12]) {
      const c = truck(sh, d, k); if (!angOk(c.f)) continue;
      const sc = score(c.f, c.l);
      if (sc > bs + 1e-6) { bs = sc; best = { from: c.f, look: c.l }; if (memoKey) SWEEP_MEMO.set(memoKey, [1, d, k, sh]); if (sc >= 1) return best; }
    }
  }
  return best;
};
const ordinaryShot = (s: AhShot) => !s.act && !s.hud && !s.units && !s.journey && !s.cam;
export const fovOf = (s: AhShot): number => !ordinaryShot(s) ? (s.view === "face" ? 38 : s.act ? 44 : 40) : s.view === "face" ? 38 : FAR_FOV.has(s.view ?? "") ? 54 : MID_FOV.has(s.view ?? "") ? 46 : 40;
/** push / pull / crane, by the shot's start frame (deterministic, mirrored in facemap._move_of) */
const moveOf = (s: AhShot): "push" | "pull" | "crane" => { if (MOVE_SKIP.has(s.view ?? "")) return "push"; const h = (s.a * 7 + 3) % 10; return h < 5 || h === 9 ? "push" : h < 7 ? "pull" : "crane"; };

type Built = { crowdG?: THREE.Group; setRoot: THREE.Group; setLights: THREE.Light[]; hide: THREE.Object3D[]; instHide: InstHide[]; root: THREE.Group; chars: Char[]; things: Thing[]; run?: ActRun; view?: string; bg: string; fog?: THREE.Fog; spots: Record<string, V3>; coinGeo?: THREE.InstancedMesh; pov3?: Pov3; cardMs?: THREE.Mesh[]; conf?: THREE.InstancedMesh /* Nov 29 edit style */; pops?: PopObj[]; pieces?: BuildPiece[]; bsol?: Map<string, BuildSol> /* Dec 3 BUILD */ };
const BUILT = new Map<number, Built>();
const PIX_ID = new Map<number, string>();      // plan-pixel mode: which candidate stands in each slot
const INS_HID: THREE.Object3D[] = [];
let LATE_HIDE: (() => void) | null = null;
const spotOf = (b: { spots: Record<string, V3> }, at: string | V3 | undefined): V3 => (Array.isArray(at) ? at : at && b.spots[at] ? b.spots[at] : [0, 0, 0]);

/** set meshes that would block or clutter an act shot: anything between the camera and the hero, or within 1.5 m of the act area
 *  (taxis, crowds, goals, loose balls). Big containers are descended into; floors / platforms / walls are never hidden. */
const _bx = new THREE.Box3(), _sz = new THREE.Vector3(), _m4 = new THREE.Matrix4(), _ib = new THREE.Box3();
type InstHide = { mesh: THREE.InstancedMesh; idx: number[] };
const pickHidden = (setRoot: THREE.Object3D, cam: V3, hero: V3, headY: number, strict = false): { nodes: THREE.Object3D[]; inst: InstHide[] } => {
  const nodes: THREE.Object3D[] = [], inst: InstHide[] = [];
  setRoot.updateMatrixWorld(true);
  const dx = hero[0] - cam[0], dz = hero[2] - cam[2], len2 = dx * dx + dz * dz || 1, dist = Math.sqrt(len2);
  /** the box (in _bx / _sz) is clutter for this shot? floors and overhead things never are */
  const clutter = (): boolean => {
    if (_sz.y < 0.9 && Math.max(_sz.x, _sz.z) >= 1.5) return false;      // floor, rug, platform, bench: the hero may stand on it
    if (strict && (_bx.max.y < 0.5 || _bx.min.y > 2.6)) return false;   // plain shots: only what really stands in the line of sight
    if (_bx.max.y < 0.12 || _bx.min.y > 3.2) return false;               // paint on the floor, overhead lights
    // Dec 2 (r6 198 "remember..."): the lens sat INSIDE a parked taxi (dark frames) - anything around or right beside the camera itself is clutter
    if (cam[0] > _bx.min.x - 0.6 && cam[0] < _bx.max.x + 0.6 && cam[2] > _bx.min.z - 0.6 && cam[2] < _bx.max.z + 0.6 && cam[1] < _bx.max.y + 0.6 && cam[1] > _bx.min.y - 0.6) return true;
    if (!strict && _bx.max.x > hero[0] - 1.5 && _bx.min.x < hero[0] + 1.5 && _bx.max.z > hero[2] - 1.5 && _bx.min.z < hero[2] + 1.5) return true;   // within 1.5 m of the act area
    const cx = (_bx.min.x + _bx.max.x) / 2, cz = (_bx.min.z + _bx.max.z) / 2, tt = ((cx - cam[0]) * dx + (cz - cam[2]) * dz) / len2;
    if (tt <= 0.02 || tt >= 0.97) return false;
    const off = Math.hypot(cam[0] + dx * tt - cx, cam[2] + dz * tt - cz) - Math.max(_sz.x, _sz.z) / 2;
    if (strict) return off < 0.25 + 0.12 * tt * dist && tt < 0.97;       // plain shots (camera round): a car / wall / rack between the lens and his face
    return off < 0.35 || (tt < 0.95 && off < 0.28 * tt * dist + 0.3);   // on the camera -> hero ray, or inside the view cone in front of the hero
  };
  const visit = (n: THREE.Object3D) => {
    if ((n as THREE.Light).isLight) return;
    const im = n as THREE.InstancedMesh;
    if (im.isInstancedMesh && im.count > 1) {   // crowds / glow sticks: judge every instance on its own
      if (!im.geometry.boundingBox) im.geometry.computeBoundingBox();
      const idx: number[] = [];
      for (let i = 0; i < im.count; i++) {
        im.getMatrixAt(i, _m4); _ib.copy(im.geometry.boundingBox!).applyMatrix4(_m4.premultiply(im.matrixWorld));
        _bx.copy(_ib); _bx.getSize(_sz); if (clutter()) idx.push(i);
      }
      if (idx.length) inst.push({ mesh: im, idx });
      return;
    }
    _bx.setFromObject(n); if (_bx.isEmpty()) return;
    _bx.getSize(_sz);
    if (Math.max(_sz.x, _sz.z) > 4.5 || _sz.y > 9) { n.children.forEach(visit); return; }   // big containers: look inside, never hide whole
    if (clutter()) nodes.push(n);
  };
  setRoot.children.forEach(visit);
  return { nodes, inst };
};
/** every node any act shot hid, per set: restored each frame before the current shot hides its own (the set objects are shared by every shot using that set) */
const EVER_HIDDEN = new Map<THREE.Object3D, Set<THREE.Object3D>>();
/** instanced meshes: original matrices + which shot's hiding is applied now */
const INST_ORIG = new Map<THREE.InstancedMesh, { orig: Float32Array; applied: number }>();
const applyInstHide = (list: InstHide[], k: number, all: Set<THREE.InstancedMesh>) => {
  for (const m of all) {
    let st = INST_ORIG.get(m); if (!st) INST_ORIG.set(m, st = { orig: new Float32Array(m.instanceMatrix.array as Float32Array), applied: -1 });
    const mine = list.find((h) => h.mesh === m), want = mine ? k : -1;
    if (st.applied === want) continue;
    (m.instanceMatrix.array as Float32Array).set(st.orig);
    if (mine) for (const i of mine.idx) (m.instanceMatrix.array as Float32Array).fill(0, i * 16, i * 16 + 16);
    m.instanceMatrix.needsUpdate = true; st.applied = want;
  }
};
const EVER_INST = new Map<THREE.Object3D, Set<THREE.InstancedMesh>>();


/** Cards and things must sit fully inside the 9:16 frame (and clear of the top subtitle) at every moment of the shot's camera move:
 *  nudge them along the camera's right/up axes, and shrink them when they are simply too big for the view. */
/** Dec 1 (best-shorts #2): the 2nd, 3rd ... piece of a long act shot is a new angle of the same moment: closer and / or slid sideways */
const zoomV = <T extends { from: V3; to: V3; look: V3 }>(V: T, a?: { zoom?: number; side?: number; pins?: number }): T => {
  if (!a || (!a.zoom && !a.side)) return V;
  if (a.pins) return V;      // Dec 11 (cloud 48717244822, taylor 12 / jokic 16 product_small 12-13%): a hand INSERT films from its own fitted camera (the insert block below sets s.cam at the distance that makes the object >= 15% of the frame). A later piece of a long act carried zoom 0.85 / side 1.3 here, and a zoom < 1 on a close view PULLS BACK to 1.3 x, so the cash fan was drawn at 1/1.7 of the fitted size, seen from 39 degrees off axis
  const d0 = Math.hypot(V.from[0] - V.look[0], V.from[2] - V.look[2]);
  let k = a.zoom ?? 1; if (k < 1 && d0 * k < 3.8) k = d0 < 3.8 ? 1.3 : 3.8 / d0;   // already a close view: pull back instead (a closer piece would crop the face / cards)
  const sd = a.side ?? 0, c = (p: V3): V3 => [V.look[0] + (p[0] - V.look[0]) * k + sd, V.look[1] + (p[1] - V.look[1]) * k, V.look[2] + (p[2] - V.look[2]) * k];
  return { ...V, from: c(V.from), to: c(V.to) };
};
type FitItem = { hide?: boolean; pos: THREE.Vector3; hw: number; hh: number; set: (k: number) => void; /** a card / sign: stays above the caption band */ card?: boolean; /** a prop held by the hero: it must never overlap the head (Sam's rule: nothing covers a face) */ held?: boolean };
const fitInFrame = (s: AhShot, viewName: string | undefined, headY: number, root: THREE.Vector3, sitting: boolean, items: FitItem[]) => {
  if (!items.length) return [] as THREE.PerspectiveCamera[];
  const V = zoomV(s.cam ? { ...s.cam, blur: 4 } : VIEWS[(viewName && VIEWS[viewName]) ? viewName : "ms"] ?? VIEWS.ms, s.act);
  const sp: V3 = s.chars[s.subject ?? 0] ? [root.x, root.y, root.z] : [0, 0, 0];
  const drop = (sitting ? Math.max(0, root.y) : root.y) + (sitting ? 0 : headY - 1.55);
  const off = (p: V3): V3 => (s.cam ? p : [p[0] + sp[0], p[1] + drop, p[2] + sp[2]]);
  const fov = fovOf(s), tf = Math.tan((fov * Math.PI) / 360), asp = 1080 / 1920;
  const cams = [0, 0.75, 1].map((t) => {
    const c = new THREE.PerspectiveCamera(fov, asp, 0.1, 400);
    let ps = off(lerp(V.from, V.to, t)); const lk = off(V.look);
    if (s.alt) { const al = s.alt, dx = ps[0] - lk[0], dz = ps[2] - lk[2], co = Math.cos(al.yaw), sn = Math.sin(al.yaw);   // Dec 1 R1: lay the cards out for the swung camera the shot is really filmed from
      ps = [lk[0] + (dx * co + dz * sn) * al.k, ps[1] + (ps[1] - lk[1]) * (al.k - 1) + al.dy, lk[2] + (-dx * sn + dz * co) * al.k]; }
    c.position.set(...ps); c.lookAt(...lk); c.updateMatrixWorld(true); c.updateProjectionMatrix(); return c;
  });
  const sh2 = 2 * (s.hud?.shift ?? 0), LX = 0.84, YLO = -0.7 + sh2, YHI = (s.hud ? s.hud.ndc + sh2 : s.view === "hook" ? 0.34 : 0.66), v = new THREE.Vector3(), right = new THREE.Vector3(), up = new THREE.Vector3();
  // the head box (a cube around the head sphere, a margin for hair) in world space: held props are pushed out of it, sideways first, then down
  const hero = s.chars[s.subject ?? 0] ? new THREE.Vector3(root.x, root.y + headY, root.z) : undefined, hr = 0.58 * (s.chars[s.subject ?? 0]?.scale ?? 1);
  const headRect = (c: THREE.PerspectiveCamera) => {
    let x0 = 9, x1 = -9, y0 = 9, y1 = -9;
    for (const sx of [-1, 1]) for (const sy of [-1, 1]) for (const sz of [-1, 1]) {
      v.set(hero!.x + sx * hr, hero!.y + sy * hr, hero!.z + sz * hr).project(c); x0 = Math.min(x0, v.x); x1 = Math.max(x1, v.x); y0 = Math.min(y0, v.y); y1 = Math.max(y1, v.y);
    }
    return { x0, x1, y0, y1 };
  };
  for (const it of items) {
    for (let iter = 0; iter < 40; iter++) {
      let moved = false, tooBig = false;
      for (const c of cams) {
        let x0 = 9, x1 = -9, y0 = 9, y1 = -9, ok = true;
        for (const [sx, sy] of [[-1, -1], [1, -1], [-1, 1], [1, 1]]) {
          v.set(it.pos.x + sx * it.hw, it.pos.y + sy * it.hh, it.pos.z).project(c);
          if (v.z > 1) ok = false; x0 = Math.min(x0, v.x); x1 = Math.max(x1, v.x); y0 = Math.min(y0, v.y); y1 = Math.max(y1, v.y);
        }
        if (!ok) continue;
        const ylo = it.card ? Math.max(YLO, CARD_FLOOR + sh2) : YLO;
        if (x1 - x0 > 2 * LX || y1 - y0 > YHI - ylo) { tooBig = true; continue; }
        const dx = x1 > LX ? LX - x1 : x0 < -LX ? -LX - x0 : 0, dy = y1 > YHI ? YHI - y1 : y0 < ylo ? ylo - y0 : 0;
        let ddx = dx, ddy = dy;
        if (!dx && !dy && it.held && hero) {
          const h = headRect(c), m = 0.07;
          if (x0 < h.x1 + m && x1 > h.x0 - m && y0 < h.y1 + m && y1 > h.y0 - m) {
            const cxI = (x0 + x1) / 2, cxH = (h.x0 + h.x1) / 2, sgn = cxI >= cxH ? 1 : -1;
            const toR = h.x1 + m - x0, toL = -(x1 - (h.x0 - m));      // NDC shift that clears the head to the right / to the left
            if (sgn > 0 ? x1 + toR <= LX : x0 + toL >= -LX) ddx = sgn > 0 ? toR : toL;
            else if (sgn > 0 ? x0 + toL >= -LX : x1 + toR <= LX) ddx = sgn > 0 ? toL : toR;
            else if (y0 + (h.y0 - m - y1) >= YLO) ddy = h.y0 - m - y1;   // no room beside the head: hang it below the chin
            else tooBig = true;
          }
        }
        if (ddx || ddy) {
          const d = Math.max(0.5, v.set(it.pos.x, it.pos.y, it.pos.z).applyMatrix4(c.matrixWorldInverse).z * -1);
          right.setFromMatrixColumn(c.matrixWorld, 0); up.setFromMatrixColumn(c.matrixWorld, 1);
          it.pos.addScaledVector(right, ddx * d * tf * asp).addScaledVector(up, ddy * d * tf); moved = true;
        }
      }
      if (tooBig) { it.hw *= 0.88; it.hh *= 0.88; it.set(0.88); continue; }
      if (!moved) break;
    }
  }
  return cams;
};

const build = (k: number, s: AhShot): Built => {
  const hit = BUILT.get(k); if (hit) return hit;
  if (s.units || s.journey) {   // POV shots without a hero: a row of objects / a flythrough (pov3d.ts)
    const p3 = s.units ? buildUnits(s.units) : buildJourney(s.journey!), root = new THREE.Group();
    root.add(p3.root); p3.lights.forEach((l) => root.add(l));
    const nb: Built = { root, chars: [], things: [], bg: p3.bg, fog: p3.fog, spots: {}, hide: [], instHide: [], setRoot: p3.root, setLights: p3.lights, pov3: p3 };
    BUILT.set(k, nb); return nb;
  }
  const set = makeSet(s.set, s.build?.theme, s.build?.hq), root = new THREE.Group();
  root.add(set.root); set.lights.forEach((l) => root.add(l));
  const chars = s.chars.map((c) => {
    const ch = makeChar(c.look), p = spotOf(set, c.at);
    ch.root.position.set(p[0], c.pose === "sit" ? Math.max(0, p[1] - 0.55) : p[1], p[2]); ch.root.rotation.y = c.rot ?? 0;
    if (c.scale) ch.root.scale.setScalar(c.scale);   // small figures (a "1 in 10" row)
    root.add(ch.root); return ch;
  });
  let crowdG: THREE.Group | undefined;
  if (s.crowd && chars[s.subject ?? 0]) {      // Dec 7: an audience (backs to the lens) as LOW silhouettes: head tops on the bottom quarter of THIS picture's frame (fanSpots solves them from the real camera)
    const hp0 = chars[s.subject ?? 0].root.position, rr = seeded(900 + k); crowdG = new THREE.Group(); crowdG.name = "stage_crowd"; root.add(crowdG);
    const rg = picRig(s.pic === "crowd" ? "crowd" : "wide", hp0.x, hp0.y, hp0.z, (s.pk ?? 0) % 2 ? -1 : 1, s.wr, s.pic === "wide" && s.cards?.length ? CARD_LIFT : 0), sv = fanSolver(rg, 44), probe0 = addExtra(crowdG, { x: 0, z: 0, ry: Math.PI, role: "fan", r: seeded(1), pose: "stand" }); probe0.root.updateMatrixWorld(true);
    const top0 = new THREE.Box3().setFromObject(probe0.root).max.y - hp0.y; crowdG.remove(probe0.root); (crowdG.userData.extras as unknown[]).pop();
    [-0.9, -0.8].forEach((ty, ri) => { const d0 = sv.depth(hp0.y + top0 * 1.05, ty); if (d0 < FAN_MIN_DEPTH) return;      // Dec 9 (Taylor 6, shot 7): a low / close camera cannot put a head top that low at a sane distance: its fans would stand at the lens and rise to -0.44 / cover 20% of the frame, so that row is left out (a crowd POV keeps only LOW silhouettes)
      const hw = sv.halfW(d0) * 1.1, n = Math.max(3, Math.round((2 * hw) / 0.8));
      for (let i2 = 0; i2 < n; i2++) { const lat = -hw + ((i2 + 0.5) / n) * 2 * hw + (ri % 2) * 0.22 + (rr() - 0.5) * 0.14, fan = addExtra(crowdG!, { x: 0, z: 0, ry: Math.PI + (rr() - 0.5) * 0.3, role: "fan", r: rr, pose: "stand" });
        fan.root.updateMatrixWorld(true); const top = new THREE.Box3().setFromObject(fan.root).max.y, [x, z] = sv.at(sv.depth(top * 1.03, ty), lat); fan.root.position.set(x, hp0.y, z); } });
  }
  const fitItems: FitItem[] = [], cardItems: (FitItem & { sign: boolean })[] = [];   // Round 4: cards / signs draw over the set and held things, so they get their own face / thing avoidance
  const cardMs: THREE.Mesh[] = [];   // Nov 29 edit style
  (s.cards ?? []).forEach((c0) => {
    const c: AhCard = PROPS().tag && s.a < 135 && c0.kind === "paper" ? { ...c0, kind: "sign" } : c0;   // Dec 1 R3: a tall newspaper card in the first 4.4 s (name banner on top) is a short readable sign instead (101 "£155M" sat under the banner, tiny)
    const W = 1100, Hh = c.kind === "paper" || c.kind === "tomb" ? 1300 : 700, tex = drawCard(c, W, Hh);
    // far views: the card grows about the top of the hero's head so it stays readable on a phone (and stays above the head)
    const ck = s.view === "wide" ? 1.35 : s.view === "ws" ? 1.8 : 1, headTop = ((chars[s.subject ?? 0] as Char & { headY?: number } | undefined)?.headY ?? 1.55) + 0.42;
    const w = (c.w ?? 1.6) * (s.cam || s.act ? 1 : ck);
    const m = new THREE.Mesh(new THREE.PlaneGeometry(w, (w * Hh) / W), new THREE.MeshBasicMaterial({ map: tex, transparent: true, toneMapped: false, depthTest: true, depthFunc: THREE.AlwaysDepth, depthWrite: true })); m.renderOrder = 15;
    const p0 = spotOf(set, c.at ?? [1.2, 1.6, -0.6]), kk = s.cam || s.act ? 1 : ck;
    let p: V3 = [p0[0] * kk, headTop + (p0[1] - headTop) * kk, p0[2]];
    const bR = s.set === "buildroom" && !s.cam, hr0 = chars[s.subject ?? 0]?.root.position;
    if (bR && hr0) p = [hr0.x + (((s.a >> 1) & 1) ? 1 : -1) * (0.5 + w / 2), headTop - 0.35, hr0.z - 0.1];   // Dec 3 round 2: a card hangs in the air BESIDE the hero's head (like Montra's $15), not on rods above him
    m.position.set(p[0], p[1], p[2] + 0.02); m.rotation.y = c.rot ?? 0; root.add(m);
    m.userData.card = { c, W, Hh }; cardMs.push(m);   // Nov 29 edit style
    if (c.kind !== "tomb" && s.set !== "buildroom") m.userData.stand = addStand(m, w, (w * Hh) / W, undefined, INDOOR_CEIL[s.set]);   // Dec 1 world look: the card is a billboard standing in the street
    const hh = (w * Hh) / W;
    const fi = { pos: m.position, hw: w / 2, hh: hh / 2, set: (k2: number) => m.scale.multiplyScalar(k2), sign: (c.kind ?? "sign") === "sign", card: true };
    fitItems.push(fi); cardItems.push(fi);
  });
  const pops = buildPops(s.pops, root, chars[s.subject ?? 0]?.root.position.x ?? 0, ((chars[s.subject ?? 0] as Char & { headY?: number } | undefined)?.headY ?? 1.55) + 0.42, s.cam || s.act ? 1 : s.view === "wide" ? 1.35 : s.view === "ws" ? 1.8 : 1, fitItems, INDOOR_CEIL[s.set]);   // Nov 29 mention pops
  if (cardMs.some((m) => m.userData.stand)) pops.forEach((p) => { p.noStand = true; });   // round 2: one billboard per shot, a name beside a sign card is a flat tag
  const things: Thing[] = (s.things ?? []).map((t) => {
    const th = makeThing(t.name, { color: t.color, text: t.text }), p = spotOf(set, t.at ?? [1.0, 0, 0.4]);
    const fit = (t as AhThing & { fit?: number }).fit;
    const fitK = s.view === "wide" ? 1.3 : s.view === "ws" ? 1.6 : s.view === "hook" ? 0.7 : 1;   // held things read bigger in the far views (not so big they bury the hero)
    const sc = fit ? (fit * fitK) / Math.max(0.05, th.size) : (t.scale ?? 1);
    th.root.position.set(p[0] + (s.view === "hook" ? 0.2 : 0), p[1] - (s.view === "hook" ? 0.2 : 0), p[2]); th.root.rotation.y = t.rot ?? -0.35; th.root.scale.setScalar(sc);
    th.root.userData.base = sc; th.root.userData.pop = t.pop !== false;
    root.add(th.root);
    th.root.updateMatrixWorld(true);
    let bb = new THREE.Box3().setFromObject(th.root);   // the real extent (a tv / sign is wider than its nominal size)
    // Nov 17 (Ninja test: the grown cash stack / controller covered his face): a held thing never sits in front of the
    // hero's head or torso — slide it out to the hero's side until its box clears the body column
    const hero0 = chars[s.subject ?? 0];
    if (fit && hero0 && t.name !== "giantshovel" && !t.fg && !t.bg) {
      const hx = hero0.root.position.x, clear = 0.36 * (hero0.root.scale.x || 1);
      const left = bb.min.x - hx;
      if (left < clear) { th.root.position.x += clear - left; th.root.updateMatrixWorld(true); bb = new THREE.Box3().setFromObject(th.root); }
    }
    const bs = bb.getSize(new THREE.Vector3()), bc = bb.getCenter(new THREE.Vector3());
    const r = Math.max(0.1, (fit ? fit * fitK : th.size * sc) * 0.6), hw0 = bs.x / 2 + Math.abs(bc.x - th.root.position.x), hh0 = bs.y / 2 + Math.abs(bc.y - th.root.position.y);
    if (!s.act && !t.fg && !t.bg && t.name !== "giantshovel") fitItems.push({ held: !!hero0, pos: th.root.position, hw: Math.max(r, hw0), hh: Math.max(r, hh0), set: (k2) => { th.root.userData.base *= k2; th.root.scale.setScalar(th.root.userData.base); } });
    return th;
  });

  const pieces = s.build ? buildPieces(root, set.spots as Record<string, V3>, s.build) : undefined;   // Dec 3 BUILD: the room so far

  // the act: built once with the shot (props, opponents), ticked every frame
  let run: ActRun | undefined, view: string | undefined, hide: THREE.Object3D[] = [], instHide: InstHide[] = [];
  const def = s.act ? ACTS[s.act.kind] : undefined;
  if (def && chars.length) {
    const hero = chars[s.subject ?? 0] ?? chars[0];
    if (s.act?.at) hero.root.position.set(...s.act.at);
    const at: V3 = [hero.root.position.x, hero.root.position.y, hero.root.position.z];
    if (def.hideHat) hero.showHat(false);
    const V0 = zoomV(VIEWS[(def.view && VIEWS[def.view] ? def.view : s.view) ?? "ms"] ?? VIEWS.ms, s.act);
    let cam0: V3 = s.cam ? s.cam.from : [at[0] + (V0.from[0] + V0.to[0]) / 2, at[1] + (V0.from[1] + V0.to[1]) / 2, at[2] + (V0.from[2] + V0.to[2]) / 2];
    if (s.alt) { const al = s.alt, lk: V3 = s.cam ? s.cam.look : [at[0] + V0.look[0], at[1] + V0.look[1], at[2] + V0.look[2]], dx = cam0[0] - lk[0], dz = cam0[2] - lk[2], c = Math.cos(al.yaw), sn = Math.sin(al.yaw);
      cam0 = [lk[0] + (dx * c + dz * sn) * al.k + (al.dx ?? 0), cam0[1] + (cam0[1] - lk[1]) * (al.k - 1) + al.dy, lk[2] + (-dx * sn + dz * c) * al.k]; }   // same swing as camOf: hide what blocks THIS angle
    const ph = pickHidden(set.root, cam0, at, at[1] + 1.55); hide = ph.nodes; instHide = ph.inst;
    let ev = EVER_HIDDEN.get(set.root); if (!ev) EVER_HIDDEN.set(set.root, ev = new Set());
    hide.forEach((n) => ev!.add(n));
    let ei = EVER_INST.get(set.root); if (!ei) EVER_INST.set(set.root, ei = new Set());
    instHide.forEach((h) => ei!.add(h.mesh));
    ACT_BRAND.dark = s.build?.hq?.colors.dark; ACT_BRAND.accent = s.build?.hq?.colors.accent; ACT_BRAND.label = s.cards?.[0]?.sub; ACT_BRAND.name = s.build?.hq?.text; ACT_BRAND.value = s.cards?.[0]?.text; ACT_BRAND.kind = s.build?.hq?.kind; ACT_BRAND.town = !!s.build?.pieces?.some((q) => q.name === "mini_town"); ACT_BRAND.sign = [...(s.build?.pieces ?? [])].reverse().find((q) => q.name === "name_sign")?.text; ACT_BRAND.pins = !!s.act?.pins; ACT_BRAND.pinsH = s.cam ? 2 * Math.hypot(s.cam.from[0] - s.cam.look[0], s.cam.from[1] - s.cam.look[1], s.cam.from[2] - s.cam.look[2]) * Math.tan((fovOf(s) * Math.PI) / 360) : undefined; ACT_BRAND.body = s.chars[s.subject ?? 0]?.look?.body; ACT_BRAND.skin = s.chars[s.subject ?? 0]?.look?.skin; ACT_BRAND.shelf = (s.build?.pieces ?? []).map((q, i) => ({ name: q.name, isNew: (s.build?.add ?? -1) >= 0 && i >= (s.build?.add ?? 0) })).filter((q) => isProduct(q.name)); ACT_BRAND.product = [...(s.build?.pieces ?? [])].reverse().find((q) => isProduct(q.name))?.name; ACT_BRAND.food = [...(s.build?.pieces ?? [])].reverse().find((q) => isFood(q.name))?.name;
    const before = new Set<THREE.Object3D>(); root.traverse((o) => before.add(o));
    run = def.build({ root, hero, heroAt: at, set: s.set, spots: set.spots as Record<string, V3>, seed: k + 1, arg: s.act });
    if ((s.act as { zoned?: boolean } | undefined)?.zoned) {   // Dec 9 LIVE zones: an act in a backstage / studio / bus / gym ... zone brings no stage of its own: its floor paint / light pool / spot / fans are dropped, the zone's own floor, walls and light stay (audit of every act rig, one generic rule)
      const bb = new THREE.Box3(), sz = new THREE.Vector3();
      root.updateMatrixWorld(true);
      root.traverse((o) => {
        if (before.has(o) || o.userData.noZoneDrop) return;
        if ((o as THREE.SpotLight).isSpotLight || (o as THREE.DirectionalLight).isDirectionalLight || o.name === "crowd_fan") { o.visible = false; return; }
        if ((o as THREE.Mesh).isMesh) { bb.setFromObject(o); bb.getSize(sz); if (!bb.isEmpty() && sz.y < 0.15 && Math.max(sz.x, sz.z) >= 2.8) o.visible = false; }   // a floor patch / pool / road >= 2.8 m wide and flat
      });
    }
    view = def.view;
    if (s.act?.pins) chars.forEach((ch) => { ch.root.visible = false; });   // Dec 7: a product insert shows hands + product only: no other person's face may sit at its edge
  }
  {   // Nov 28 round 2: loose balls lying on a court / pitch are never shown (they read as dropped props mid-scene); an act or a ball thing brings its own ball
    let ev = EVER_HIDDEN.get(set.root); if (!ev) EVER_HIDDEN.set(set.root, ev = new Set());
    set.root.traverse((o) => { if (o.userData.setBall) { hide.push(o); ev!.add(o); } });
  }
  if (!s.act && chars.length) {   // camera round (Nov 26): the angles sit off to the side / low: whatever stands between the lens and the face (a taxi, a wall, a pie rack) is hidden for this shot
    const V1 = s.cam ?? VIEWS[(s.view && VIEWS[s.view]) ? s.view : "ms"] ?? VIEWS.ms, sj0 = chars[s.subject ?? 0] ?? chars[0], hp = sj0.root.position, hy0 = (sj0 as Char & { headY?: number }).headY ?? 1.55;
    const base: V3 = s.cam ? [0, 0, 0] : [hp.x, hp.y + hy0 - 1.55, hp.z], map = new Map<THREE.InstancedMesh, Set<number>>(), ev = EVER_HIDDEN.get(set.root) ?? new Set<THREE.Object3D>(), ei = EVER_INST.get(set.root) ?? new Set<THREE.InstancedMesh>();
    EVER_HIDDEN.set(set.root, ev); EVER_INST.set(set.root, ei);
    const look1: V3 = [base[0] + V1.look[0], base[1] + V1.look[1], base[2] + V1.look[2]];
    // Dec 2: also test the variety swing (s.alt, same maths as the act path above) and a pulled-back / far-slid lens: the camera that renders is not just the plain view
    const swing = (c: V3): V3 => { if (!s.alt) return c; const al = s.alt, dx = c[0] - look1[0], dz = c[2] - look1[2], co = Math.cos(al.yaw), sn = Math.sin(al.yaw);
      return [look1[0] + (dx * co + dz * sn) * al.k + (al.dx ?? 0), c[1] + (c[1] - look1[1]) * (al.k - 1) + al.dy, look1[2] + (-dx * sn + dz * co) * al.k]; };
    for (const [t, kk] of [[0, 1], [1, 1], [0, 0.7], [1, 0.7], [0, 1.3], [1, 1.3], [0.5, 1]]) {
      const q = lerp(V1.from, V1.to, t), c: V3 = [base[0] + q[0], base[1] + q[1], base[2] + q[2]];
      const c2: V3 = swing([look1[0] + (c[0] - look1[0]) * kk, look1[1] + (c[1] - look1[1]) * kk, look1[2] + (c[2] - look1[2]) * kk]);
      const ph = pickHidden(set.root, c2, [hp.x, hp.y, hp.z], hy0, true);
      for (const n of ph.nodes) if (!hide.includes(n)) { hide.push(n); ev.add(n); }
      for (const h of ph.inst) { let m = map.get(h.mesh); if (!m) map.set(h.mesh, m = new Set()); h.idx.forEach((i) => m!.add(i)); ei.add(h.mesh); }
    }
    for (const [mesh, ids] of map) instHide.push({ mesh, idx: [...ids] });
    if (s.set === "diner" && !(s.things ?? []).some((t) => /pie/.test(t.name))) {   // the diner's foreground pie racks are not what the line says (a pie in a cookie line)
      set.root.updateMatrixWorld(true);
      set.root.traverse((n) => { if (!(n as THREE.Mesh).isMesh) return; const bb2 = new THREE.Box3().setFromObject(n), c2 = bb2.getCenter(new THREE.Vector3()); if (!bb2.isEmpty() && Math.abs(Math.abs(c2.x) - 2.0) < 0.3 && Math.abs(c2.z - 4.2) < 0.3 && c2.y < 1.3) { hide.push(n); ev.add(n); } });
    }
  }
  { const sj = chars[s.subject ?? 0], sc0 = s.chars[s.subject ?? 0];
    if (sj) {
      const cams = fitInFrame(s, view && VIEWS[view] ? view : s.view, (sj as Char & { headY?: number }).headY ?? 1.55, sj.root.position, sc0?.pose === "sit", fitItems);
      {   // Round 4: cards / signs / pops sit over the set: off faces, held things and the act's raised trophy; a name is never dropped (second sign beside the brand sign)
        const heads = chars.map((ch, ci) => ({ pos: new THREE.Vector3(ch.root.position.x, ch.root.position.y + ((ch as Char & { headY?: number }).headY ?? 1.55) * (s.chars[ci]?.scale ?? 1), ch.root.position.z), r: 0.55 * (s.chars[ci]?.scale ?? 1) }));
        const isPop = (it: FitItem) => pops.some((p) => p.g.position === it.pos), isCard = (it: FitItem) => cardItems.some((c) => c === it);
        const held = fitItems.filter((it) => !isPop(it) && !isCard(it));
        const actBox = s.act ? [{ pos: new THREE.Vector3(sj.root.position.x, sj.root.position.y + ((sj as Char & { headY?: number }).headY ?? 1.55) + 0.5, sj.root.position.z), hw: 0.8, hh: 0.8 }, ...actPopupBoxes(root, pops)] : [];
        const sjx = sj.root.position, hyy = (sj as Char & { headY?: number }).headY ?? 1.55;
        const cardActBox = s.act ? [{ pos: new THREE.Vector3(sjx.x, sjx.y + hyy / 2, sjx.z), hw: 0.4, hh: hyy / 2 + 0.1 }, ...(["show_product", "play_game"].includes(s.act.kind) ? [] : [{ pos: new THREE.Vector3(sjx.x + 0.6, sjx.y + hyy + 0.5, sjx.z), hw: 0.7, hh: 0.75 }]), ...actPopupBoxes(root, pops, 1.15)] : [];   // Dec 4: a product held at chest height leaves the space above his head free for the card   // the raised trophy / prop (cards only need to clear what is really there)
        const sbSpec = s.set === "diamond" ? { n: "sign", hw: 2.9, hh: 1.2 } : s.set === "court" ? { n: "scoreboard", hw: 2.3, hh: 1.1 } : undefined;   // Dec 1 R1: a paper / stat card never sits on the stadium scoreboard (091 "HIS BIRTHDAY" over the score)
        const sbBox = sbSpec && (set.spots as Record<string, V3>)[sbSpec.n] ? [{ pos: new THREE.Vector3(...(set.spots as Record<string, V3>)[sbSpec.n]), hw: sbSpec.hw, hh: sbSpec.hh }] : [];
        layoutCards(cardItems, cams, [...held, ...cardActBox, ...(cardItems.some((c) => c.sign) ? [] : sbBox)], heads, !!s.act);
        cardItems.forEach((it, ci) => { if (it.hide && cardMs[ci]) cardMs[ci].userData.hide = true; });
        if (pops.length) layoutPops(pops, cams, [...fitItems.filter((it) => !isPop(it)), ...actBox], heads, !!s.act, cardItems.find((c) => c.sign));   // Nov 29 mention pops: free spot, no overlap
      }
    } }
  chars.forEach((ch, ci) => {   // contact shadow: a soft dark blob under every standing character (the shadow map alone does not read)
    if (s.chars[ci]?.pose === "sit") return;
    const mk = (r: number, op: number) => { const m = new THREE.Mesh(new THREE.CircleGeometry(r, 28), new THREE.MeshBasicMaterial({ color: "#10082a", transparent: true, opacity: op, depthWrite: false })); m.rotation.x = -Math.PI / 2; m.scale.set(1, 0.62, 1); m.position.set(0.12, 0.05, 0.05); m.renderOrder = 4; return m; };
    ch.root.add(mk(0.8, 0.45), mk(0.5, 0.55));
  });
  let coinGeo: THREE.InstancedMesh | undefined;
  if (s.coins) {
    coinGeo = new THREE.InstancedMesh(new THREE.CylinderGeometry(0.07, 0.07, 0.015, 16), new THREE.MeshStandardMaterial({ color: "#f2c230", metalness: 0.8, roughness: 0.3, emissive: "#f2c230", emissiveIntensity: 0.4 }), 60); coinGeo.name = "coin_rain";   // Dec 7: the big yellow "unnamed cylinder" in the MrBeast room was THIS: the 60 money-beat coins (one instanced mesh whose box spans every coin)
    root.add(coinGeo);
  }
  let conf: THREE.InstancedMesh | undefined;   // Nov 29 edit style: confetti behind the hero on a win
  if (s.fx === "confetti" && !s.act) { conf = makeConfetti(); root.add(conf); }
  const b: Built = { crowdG, root, chars, things, bg: set.bg, fog: set.fog, spots: set.spots as Record<string, V3>, coinGeo, cardMs, conf, run, view, setRoot: set.root, setLights: set.lights, hide, instHide, pops, pieces, bsol: pieces ? new Map() : undefined };
  BUILT.set(k, b); return b;
};

const Inner: React.FC = () => {
  const f = useCurrentFrame();
  const { camera, scene, gl } = useThree();
  const fx = useMemo(() => ({
    lens: new LensBlur({ maxCoC: 36, nearScale: 1.0 }),
    bloom: new BloomEffect({ blendFunction: BlendFunction.ADD, intensity: 0.4, luminanceThreshold: 0.95, luminanceSmoothing: 0.2, mipmapBlur: true, radius: 0.6 }),
    tone: new ToneMappingEffect({ mode: ToneMappingMode.NEUTRAL }),
    grade: new GradeEffect(),
    motion: new MotionBlurEffect(),
    ink: new InkEffect({ width: 16 }),
    vig: new VignetteEffect({ offset: 0.3, darkness: 0.5 }),
  }), []);
  // refgap round 5: a warm key spot (a real, toon-stepped pool of light on floor and character) + a cool violet fill from the other side (shadow tint)
  const rig = useMemo(() => {
    const key = new THREE.SpotLight("#fff1cf", 130, 26, 0.5, 0.5, 1.5), fill = new THREE.PointLight("#7a70ff", 16, 16, 1.5), win = new THREE.SpotLight("#d6e6ff", 60, 22, 0.3, 0.7, 1.5), rim = new THREE.SpotLight("#ffbf7a", 90, 24, 0.45, 0.8, 1.5), g = new THREE.Group();   // round 2: a warm rim from behind-left (cool "win" from behind-right)
    key.castShadow = true; key.shadow.mapSize.set(1024, 1024); key.shadow.bias = -0.0004; key.shadow.radius = 3; key.shadow.camera.near = 1; key.shadow.camera.far = 30;   // characters cast a ground shadow
    g.add(key, key.target, fill, win, win.target, rim, rim.target); return { g, key, fill, win, rim };
  }, []);
  const mp = useMemo(() => ({ pass: null as EffectPass | null }), []);
  const core = useMemo(() => {
    const c = new CoreComposer(gl, { multisampling: 4, frameBufferType: THREE.HalfFloatType });
    c.addPass(new RenderPass(scene, camera));
    c.addPass(new EffectPass(camera, fx.ink)); c.addPass(new EffectPass(camera, fx.lens.pre)); c.addPass(new EffectPass(camera, fx.lens.main));
    mp.pass = new EffectPass(camera, fx.motion); c.addPass(mp.pass);
    c.addPass(new EffectPass(camera, fx.bloom, fx.tone, fx.grade, fx.vig));
    const v = gl.getDrawingBufferSize(new THREE.Vector2()); c.setSize(v.x, v.y, false);
    return c;
  }, [gl, scene, camera, fx]);
  useFrame(() => { gl.toneMapping = THREE.NoToneMapping; gl.shadowMap.enabled = true; gl.shadowMap.type = THREE.PCFShadowMap; LATE_HIDE?.(); core.render(); }, 1);

  const k = Math.max(0, SHOTS_.findIndex((s) => f >= s.a && f < s.a + s.n)), s = SHOTS_[k], ts = (f - s.a) / 30, tl = ts + (s.t0 ?? 0) / 30 + (s.act?.off ?? 0), u = ease((f - s.a) / Math.max(1, s.n - 1));
  // refgap round 3: transitions are camera moves, not hard cuts. Same set: the camera glides from where the last shot ended (ease-out burst + motion blur).
  // Different set: a whip pan (the last/first 4 frames swing right, blurred) so the cut hides inside the blur. Acts, POV rigs and explicit cams keep their own motion.
  const prevS = k > 0 ? SHOTS_[k - 1] : undefined, nextS = SHOTS_[k + 1];
  const plain = (x?: AhShot) => !!x && !x.act && !x.units && !x.journey && !x.hud, whippable = (x?: AhShot) => !!x && !x.units && !x.journey && !x.hud;
  // Nov 29 edit style: a whip (5 frames out + 5 in) hides the cut between different sets AND between most views of one set; the rest keep the glide
  const pairWhip = (p: AhShot | undefined, q: AhShot | undefined, kq: number) => !!p && !!q && whippable(p) && whippable(q) && !(p.build && q.build) && p.n >= 24 && q.n >= 24 && (p.set !== q.set || whipSameSet(kq) || !!q.hit);   // Dec 3 round 3: never a whip or blur between two shots of one room; Dec 1: the cut after the hook title is always a whip
  const sinceA = f - s.a, whipIn = sinceA < WHIP_F && pairWhip(prevS, s, k);
  const glide = sinceA < GLIDE_F && plain(prevS) && plain(s) && prevS!.set === s.set && s.set !== "buildroom" && prevS!.n >= 20 && !pairWhip(prevS, s, k);
  const whipOut = f >= s.a + s.n - WHIP_F && pairWhip(s, nextS, k + 1);
  const bp = glide ? build(k - 1, prevS!) : undefined;
  const b = build(k, s);
  // the set objects are shared by every shot using that set: re-attach if a later shot took them, and reset what act shots hid
  if (b.setRoot.parent !== b.root) { b.root.add(b.setRoot); b.setLights.forEach((l) => b.root.add(l)); }
  EVER_HIDDEN.get(b.setRoot)?.forEach((n) => { n.visible = true; });
  b.hide.forEach((n) => { n.visible = false; });
  { const ei = EVER_INST.get(b.setRoot); if (ei) applyInstHide(b.instHide, k, ei); }
  // pose every character
  const hi = Math.min(s.subject ?? 0, s.chars.length - 1);
  let heroPoseNow: string | undefined;
  const poseAt = (tt: number) => {   // Dec 4: a function of the shot time, so the render probe can re-pose the hero at earlier times (idle detection) and then restore this frame
    if (hi >= 0) { const hr1 = b.chars[hi].root; hr1.position.x -= (hr1.userData.swayAdd as number) ?? 0; hr1.userData.swayAdd = 0; }   // Dec 12 (L27, jokic 15 jersey_colour / head_grey x4 rounds: a still of frame 708 / 717 drew the FIRST pass of the frame, the probe logged the LAST pass, and the two had a different hero x - the sway was added once, then "add - old add" cancelled it on the 2nd pass while the act's tick had reset his x: the probe saw a lens 6 m from the one drawn, its chest / head points sat on the wall): the old sway is taken off BEFORE the act ticks, the new one added after: the pose is the same function of the frame on every pass
    const ap = b.run?.tick(tt);   // the act may take over the hero's pose (and its own clock)
    const apo: ActPose | undefined = ap ? (typeof ap === "string" ? { pose: ap } : ap) : undefined;
    s.chars.forEach((c, i) => {
      let e: Expr = c.expr ?? "smile";
      for (const [at, ex] of c.exprAt ?? []) if (tt >= at) e = ex;
      const blink = ((f + i * 37) % 97) < 3;
      if (apo && i === hi) { b.chars[i].set(apo.t ?? tt, apo.pose, apo.expr ?? e, blink); heroPoseNow = apo.pose; }
      else { b.chars[i].set(tt + i * 0.7, c.pose ?? "stand", e, blink); if (i === hi) heroPoseNow = c.pose ?? "stand"; }
    });
    b.run?.tick(tt);   // again, now that the hero is posed: props that follow the hands read the current pose
    if (s.act?.sway && hi >= 0) { const hr0 = b.chars[hi].root, add = s.act.sway * Math.sin(tt * 7); hr0.position.x += add - ((hr0.userData.swayAdd as number) ?? 0); hr0.userData.swayAdd = add; }   // LIVE: acts that are mostly arm work get a body sway so he is never a held figure
  };
  poseAt(tl);
  tickExtras(b.setRoot, tl); if (b.crowdG) tickExtras(b.crowdG, tl);   // round 2: the background people breathe / gesture
  const hookF = Math.min(HOOK_F, s.n);   // the title leaves with the first cut (render.py _hook_dur = first shot - 0.05 s)
  if (k === 0) for (const p of b.pops ?? []) if (p.f < s.a + hookF) p.f = s.a + hookF;   // Round 5: pops wait for the hook title too
  tickPops(b.pops, f);   // Nov 29 mention pops (before the hook-title hide below)
  // Nov 29 (Sam): act popups ("NICE SHOT!", "ACE!", "CHA-CHING!") wait until the frame-0 hook title is gone (render.py _hook_dur <= 1.7 s)
  if (k === 0 && f < s.a + hookF && b.run) b.root.traverse((o) => { if (o.userData.popup) o.visible = false; });
  // things pop in on their line (back-eased overshoot) and run their own little motion
  b.things.forEach((th) => {
    const base = th.root.userData.base as number, u2 = Math.max(0, Math.min(1, (tl - 0.08) / 0.3));
    const k2 = th.root.userData.pop ? (u2 <= 0 ? 0.001 : 1 + 2.2 * (u2 - 1) ** 3 + 1.2 * (u2 - 1) ** 2) : 1;
    th.root.scale.setScalar(base * Math.max(0.001, k2)); th.tick?.(tl);
  });
  // Dec 3 BUILD: the new pieces pop in (a later shot of the same line already has them)
  if (b.pieces) tickPieces(b.pieces, s.build?.add ?? -1, !(prevS && prevS.a + prevS.n === s.a && prevS.set === s.set && prevS.build && prevS.build.add === s.build?.add && prevS.build.pieces.length === s.build?.pieces.length), ts);
  // Nov 29 edit style: cards pop in (back-eased), plain numbers tick up from 85% in ~1 s then hold, and the beat's ONE effect plays:
  // bloom = glow on the pop-in, slam = scale punch + small camera shake, confetti = chips falling behind the hero
  fx.bloom.intensity = 0.22;
  b.cardMs?.forEach((m) => {
    const { c, W, Hh } = m.userData.card as { c: AhCard; W: number; Hh: number }, t = ts - 0.08 - (whipIn ? WHIP_F / 30 : 0) - (k === 0 ? hookF / 30 : 0);   // the pop waits for the whip to land
    if (m.userData.base === undefined) m.userData.base = m.scale.x;
    m.visible = !m.userData.hide;
    const fresh = !!s.hit && k === 1 || !(prevS && prevS.a + prevS.n === s.a && prevS.cards?.some((pc) => pc.text === c.text)), bs = m.userData.base as number;
    let kk = 1, txt = c.text;
    if (fresh && !s.hud) {
      kk = s.fx === "slam" ? (t <= 0 ? 0.001 : (1 + 0.7 * (1 - Math.min(1, t / 0.2)) ** 2) * Math.min(1, t / 0.04)) : popK(t / 0.27);
      if (parseCount(c.text)) txt = countText(c.text, Math.floor(Math.max(0, Math.min(1, t / (s.set === "buildroom" ? 0.55 : 1.0))) * 14) / 14);
    }
    m.scale.setScalar(bs * Math.max(0.001, kk));
    const mat = m.material as THREE.MeshBasicMaterial;
    let shown: number | undefined;   // Dec 1: a sign writes itself letter by letter while it pops in
    if (fresh && !s.hud && (c.kind ?? "sign") === "sign" && !parseCount(c.text)) { const nn = c.text.replace(/\n/g, "").length, sh = typedCount(nn, Math.round(Math.max(0, t) * 30), 0); if (sh < nn) shown = sh; }
    const key = shown === undefined ? txt : `${txt}${shown}`;
    if (m.userData.txt !== key) {
      const old = m.userData.spec as CardSpec | undefined; if (old) forgetCard(old, W, Hh);
      const spec: CardSpec = shown !== undefined ? { ...c, shown } : txt === c.text ? c : { ...c, text: txt };
      mat.map = drawCard(spec, W, Hh); m.userData.txt = key; m.userData.spec = spec === c ? undefined : spec;
    }
        const pulse = s.fx === "bloom" && fresh && t > 0 ? Math.max(0, 1 - t / 0.5) : 0;
    mat.color.setScalar(1 + 1.4 * pulse); if (pulse) fx.bloom.intensity = 0.22 + 0.5 * pulse;
  });
  if (b.conf) tickConfetti(b.conf, tl, spotOf(b, s.chars[s.subject ?? 0]?.at));
  // falling coins (deterministic)
  if (b.coinGeo) {
    const m = new THREE.Matrix4(), q = new THREE.Quaternion(), sc = new THREE.Vector3(1, 1, 1);
    const c0 = spotOf(b, s.chars[s.subject ?? 0]?.at);
    for (let i = 0; i < 60; i++) {
      const ph = (i * 0.618) % 1, y = 4 - ((tl * 2.2 + ph * 4) % 4), x = c0[0] + ((i * 7.31) % 5) - 2.5, z = c0[2] - 1.1 - ((i * 3.17) % 3.2);   // behind the subject: never through the lens (Nov 16 frame check)
      q.setFromEuler(new THREE.Euler(tl * 3 + i, i, tl * 2)); m.compose(new THREE.Vector3(x, y, z), q, sc); b.coinGeo.setMatrixAt(i, m);
    }
    b.coinGeo.instanceMatrix.needsUpdate = true;
  }
  // camera: preset relative to the subject, or explicit
  // presets are written for a standing head at y 1.55; shift them to where this subject's head really is
  const camOf = (ss: AhShot, bb: Built, uu: number) => {
    const subj = ss.chars[ss.subject ?? 0], sp = ss.act?.at ?? (subj ? spotOf(bb, subj.at) : ([0, 0, 0] as V3));
    const hy = (bb.chars[ss.subject ?? 0] as Char & { headY?: number } | undefined)?.headY ?? 1.55;   // tall people (height 1.3) carry the head higher
    const rootY = subj?.pose === "sit" ? Math.max(0, sp[1] - 0.55) : sp[1], drop = rootY + (subj?.pose === "sit" ? 0 : hy - 1.55);
    const V = zoomV(ss.cam ? { ...ss.cam, blur: 4 } : VIEWS[(bb.view && VIEWS[bb.view] ? bb.view : ss.view) ?? "ms"] ?? VIEWS.ms, ss.act);
    if (ss.pic && subj && bb.chars[ss.subject ?? 0]) {      // Dec 7 LIVE picture cycle: five really different pictures of one moment, solved from the hero's real position (and the real piece for "prop")
      const ch0 = bb.chars[ss.subject ?? 0], rp = ch0.root.position, hx = rp.x, hz = rp.z, hb = rp.y, kind = ss.act?.kind ?? "", mo = ch0.mouth(), odd = (ss.pk ?? 0) % 2;
      let from: V3, look: V3;
      if (ss.pic === "wide" || ss.pic === "crowd" || ss.pic === "mid") {
        // Dec 11 (LIVE round 4, taylor 7 / 8 / 10, messi 4 / 7, jokic 8 / 12: the wide / mid camera orbited the WORLD z axis, so a hero turned by his act (a cheer, a turn, a walk) was filmed from behind, ang 69-100): the azimuth is measured from where his FACE points, the lens sits on the face side (wr.a stays a 3/4 offset). The crowd POV keeps its own rule (he sings to the crowd).
        const fxw = mo.x - rp.x, fzw = mo.z - rp.z, fyaw = ss.pic === "crowd" || !ss.wr ? 0 : Math.max(-1.0, Math.min(1.0, Math.hypot(fxw, fzw) > 0.03 ? Math.atan2(fxw, fzw) : ch0.root.rotation.y)), wrF = ss.wr ? { ...ss.wr, a: Math.max(-1.25, Math.min(1.25, Math.max(-PIC_A_MAX, Math.min(PIC_A_MAX, ss.wr.a ?? 0)) + fyaw)) } : ss.wr;      // Dec 11 (L13, taylor 6: a mid at a = 0.8 rad off his face, his body swaying: 33 - 57 deg off the lens, the frame shows hair and the back of her head): the picture camera never goes more than PIC_A_MAX round from where his face points
        const rg = picRig(ss.pic === "mid" ? "wide" : ss.pic, hx, hb, hz, (ss.pk ?? 0) % 2 ? -1 : 1, wrF, ss.pic === "wide" && ss.cards?.length ? CARD_LIFT : 0); from = rg.from; look = rg.look;
        { let wkP: THREE.Vector3 | null = null; bb.root.traverse((o) => { if (!wkP && o.userData.work) { o.updateWorldMatrix(true, false); wkP = o.getWorldPosition(new THREE.Vector3()); } });      // Dec 11 (L13, cloud 48770963313 messi 1: sit_idle, the signing paper 0.0% of a seated wide, the desk beside him off the frame edge): a shot whose act has a WORK piece trucks the picture camera sideways so the piece is in the frame beside him (hero and paper both inside +-0.8)
          if (wkP) { const px = (wkP as THREE.Vector3).x - hx, pz = (wkP as THREE.Vector3).z - hz, vx = look[0] - from[0], vz = look[2] - from[2], vl = Math.hypot(vx, vz) || 1, sh = 0.6 * (px * (vz / vl) + pz * (-vx / vl));
            // Dec 11 (L15, cloud 48784326267 jokic 13 no_person: a CLOSE mid (wr.k 0.45) trucked the full 0.6 x the piece offset, the lens slid past him and the frame showed two trophies, nobody in it): the truck is cut back until the whole skull box stays inside +-0.8 of the frame
            const skT = ch0.root.userData.skull as THREE.Object3D | undefined; let tt = 1;
            if (skT) { ch0.root.updateMatrixWorld(true); const sb = new THREE.Box3().setFromObject(skT), tc = new THREE.PerspectiveCamera(fovOf(ss), 1080 / 1920, 0.1, 400), pv = new THREE.Vector3();
              const okT = (t: number) => { const ox = (vz / vl) * sh * t, oz = (-vx / vl) * sh * t; tc.position.set(from[0] + ox, from[1], from[2] + oz); tc.lookAt(look[0] + ox, look[1], look[2] + oz); tc.updateProjectionMatrix(); tc.updateMatrixWorld(true);
                for (const X of [sb.min.x, sb.max.x]) for (const Y of [sb.min.y, sb.max.y]) for (const Z of [sb.min.z, sb.max.z]) { pv.set(X, Y, Z).project(tc); if (pv.z > 1 || Math.abs(pv.x) > 0.8) return false; } return true; };
              tt = 0; for (const t of [1, 0.8, 0.6, 0.4, 0.2]) if (okT(t)) { tt = t; break; } }
            const shT = sh * tt;
            from = [from[0] + (vz / vl) * shT, from[1], from[2] + (-vx / vl) * shT]; look = [look[0] + (vz / vl) * shT, look[1], look[2] + (-vx / vl) * shT]; } } }
      else if (ss.pic === "face") {      // Dec 7 (Sam, Taylor: the camera sat on the mic, the head cut at the top): the head sits FULLY inside the frame with headroom: solved from the real skull box (the camera follows him when he sways)
        ch0.root.updateMatrixWorld(true); const sk = ch0.root.userData.skull as THREE.Object3D | undefined, hbx = sk ? new THREE.Box3().setFromObject(sk) : new THREE.Box3();
        const hc = hbx.isEmpty() ? new THREE.Vector3(mo.x, mo.y + 0.25, mo.z) : hbx.getCenter(new THREE.Vector3()), hs = hbx.isEmpty() ? new THREE.Vector3(0.9, 0.9, 0.9) : hbx.getSize(new THREE.Vector3()), tf0 = Math.tan((fovOf(ss) * Math.PI) / 360);
        const fx = mo.x - rp.x, fz = mo.z - rp.z, fl = Math.hypot(fx, fz) || 1, an = ss.fr?.an ?? (odd ? -0.35 : 0.3), dd = (ss.fr?.dk ?? 1) * Math.max((Math.max(hs.x, hs.z) / 2) / (0.74 * tf0 * (1080 / 1920)), (hs.y / 2 + 0.1) / (0.62 * tf0)), cs = Math.cos(an), sn = Math.sin(an), dx = (fx / fl) * cs - (fz / fl) * sn, dz = (fx / fl) * sn + (fz / fl) * cs;
        const fsx = (ss.fr?.sx ?? 0) * dd * 0.3; look = [hc.x - dz * fsx, hc.y - 0.12, hc.z + dx * fsx]; from = [hc.x + dx * dd - dz * fsx, hc.y + 0.12, hc.z + dz * dd + dx * fsx]; }      // Dec 8: sx slides the whole camera sideways so the head sits left / right of centre
      else if (ss.pic === "hand") {      // a hand cut of a non-performance act (counting cash): the camera sits above and in front of his two hands, his head is out of the picture
        const hl = ch0.hand("l").getWorldPosition(new THREE.Vector3()), hr2 = ch0.hand("r").getWorldPosition(new THREE.Vector3()), mid = hl.clone().add(hr2).multiplyScalar(0.5), sg = odd ? -1 : 1;
        look = [mid.x, mid.y - 0.12, mid.z]; from = [mid.x + 0.35 * sg, mid.y + 0.62, mid.z + 1.05]; }
      else { const want0 = ss.pw ?? "", nm = [...new Set((bb.pieces ?? []).filter((q) => !q.hidden).map((q) => PROP_PICK[kind] ?? PROP_PICK.default).flatMap((w) => w).filter((w) => (bb.pieces ?? []).some((q) => q.name.includes(w))))], want = (want0 && (bb.pieces ?? []).some((q) => !q.hidden && q.name.includes(want0)) ? want0 : nm.filter((w) => w !== "trophy")[(ss.pk ?? 0) % Math.max(1, nm.filter((w) => w !== "trophy").length)]) ?? "mic", pc = (bb.pieces ?? []).find((q) => !q.hidden && q.name.includes(want));
        look = pc ? [pc.cx, hb + Math.max(0.5, pc.y1 * 0.6), pc.cz] : [hx - 1.3, hb + 0.9, hz + 0.2];
        // Dec 9 (Messi: a giant gold sphere filled 5 of 18 frames): the camera sits where the WHOLE piece fits (its real box, vertical fov, portrait width), not a fixed 2.3 m from its centre; a big arena trophy / statue is filmed from further back
        const tfp = Math.tan((fovOf(ss) * Math.PI) / 360), hw = pc ? Math.max(pc.x1 - pc.x0, pc.z1 - pc.z0) / 2 : 0.4, hh = pc ? Math.max(0.3, pc.y1) / 2 : 0.5, fit = Math.max(hw / (0.7 * tfp * (1080 / 1920)), hh / (0.7 * tfp)) + (pc ? Math.max(pc.x1 - pc.x0, pc.z1 - pc.z0) / 2 : 0), dpr = Math.max(2.3, Math.min(14, fit)), dn = Math.hypot(0.9, 0.35, 2.1);
        // nobody (the hero, a bystander, the deal partner) may stand between the lens and the piece (a giant head filled the frame): of the azimuths round the piece take the first whose line of sight keeps >= 1 m off every person and whose lens is >= 1.8 m from each, else the clearest one
        const ppl: { x: number; z: number }[] = []; bb.root.updateMatrixWorld(true); bb.root.traverse((o2) => { if (o2.userData.char) { const w2 = o2.getWorldPosition(new THREE.Vector3()); ppl.push({ x: w2.x, z: w2.z }); } }); (bb.chars as Char[]).forEach((c2) => ppl.push({ x: c2.root.position.x, z: c2.root.position.z }));
        const  hor = Math.hypot(0.9, 2.1) / dn * dpr, a0 = Math.atan2(0.9, 2.1);
        const rcp = new THREE.Raycaster(), occl: THREE.Mesh[] = []; bb.root.traverse((o3) => { const m3 = o3 as THREE.Mesh; if (!m3.isMesh || (m3 as unknown as { isInstancedMesh?: boolean }).isInstancedMesh) return; for (let q4: THREE.Object3D | null = o3; q4; q4 = q4.parent) if (!q4.visible) return; const mt3 = m3.material as THREE.MeshBasicMaterial | undefined; if (mt3 && !Array.isArray(mt3) && ((mt3.transparent && mt3.opacity < 0.9) || mt3.side === THREE.BackSide)) return; occl.push(m3); });
        const tcam = new THREE.PerspectiveCamera(fovOf(ss), 1080 / 1920, 0.1, 400), tv = new THREE.Vector3();
        // share of the frame a person (a 0.5 x 1.8 m box) would cover from this azimuth; a person within 1 m of the lens counts as a wall
        const clear = (th: number) => { tcam.position.set(look[0] + Math.sin(th) * hor, look[1] + 0.35 / dn * dpr, look[2] + Math.cos(th) * hor); tcam.lookAt(look[0], look[1], look[2]); tcam.updateProjectionMatrix(); tcam.updateMatrixWorld(true);
          const tgt2 = new THREE.Vector3(look[0], look[1], look[2]), dir2 = tgt2.clone().sub(tcam.position), len2 = dir2.length(); dir2.normalize();
          rcp.set(tcam.position, dir2); const hit = rcp.intersectObjects(occl, false).find((h2) => h2.distance < len2 - 0.6 && !(pc && ((): boolean => { for (let q3: THREE.Object3D | null = h2.object; q3; q3 = q3.parent) if (q3 === pc.g) return true; return false; })())); if (hit) return -1;      // a wall / desk / stand between the lens and the piece
          let worst = 0; for (const q of ppl) { let x0 = 9, x1 = -9, y0 = 9, y1 = -9, front = true; for (const dx2 of [-0.25, 0.25]) for (const dz2 of [-0.25, 0.25]) for (const y of [0, 1.8]) { tv.set(q.x + dx2, y + hb, q.z + dz2).project(tcam); if (tv.z > 1) front = false; x0 = Math.min(x0, tv.x); x1 = Math.max(x1, tv.x); y0 = Math.min(y0, tv.y); y1 = Math.max(y1, tv.y); }
            const ar = !front ? (Math.hypot(q.x - tcam.position.x, q.z - tcam.position.z) < 1.2 ? 1 : 0) : (Math.max(0, Math.min(1, x1) - Math.max(-1, x0)) * Math.max(0, Math.min(1, y1) - Math.max(-1, y0))) / 4; worst = Math.max(worst, ar); }
          return 0.1 - worst; };
        const ths = [0, 0.4, -0.4, 0.8, -0.8, 1.2, -1.2, 1.6, -1.6, 2.0, -2.0, 2.4, -2.4, 2.8, -2.8, Math.PI].map((o) => a0 + o); let th = ths[0], bc = -9; const okv: number[] = []; for (const c of ths) { const q2 = clear(c); if (q2 >= 0.04) okv.push(c); if (q2 > bc) { bc = q2; th = c; } } if (okv.length) th = okv[(ss.pv ?? 0) % okv.length];      // pv: the gate autofix asks for the next clean viewpoint (a sign cut by the frame edge, a repeat of another prop picture)
        from = [look[0] + Math.sin(th) * hor, look[1] + 0.35 / dn * dpr, look[2] + Math.cos(th) * hor]; }
      if (ss.pic === "wide" || ss.pic === "mid" || ss.pic === "face") { const cl = clearCam(bb.root, ch0.root, fovOf(ss), from, look, hx, hz, mo.x - rp.x, mo.z - rp.z, [1], new Set((bb.cardMs ?? []) as THREE.Object3D[])); from = cl.from; look = cl.look; }      // Dec 11 (L7): nothing stands between the lens and him
      const t = 0.06 * uu, pos: V3 = [from[0] + (look[0] - from[0]) * t, from[1] + (look[1] - from[1]) * t, from[2] + (look[2] - from[2]) * t];
      return { pos, look, blur: 4 };
    }
    if (bb.pieces && bb.bsol && !ss.cam && !ss.act && !ss.hud && subj && !subj.fg && subj.pose !== "sit") {   // Dec 3 BUILD: hero AND the newest piece in frame
      const bc = buildCam(bb.bsol, ss.view ?? "ms", ss.a, ss.build?.add ?? -1, [sp[0], rootY, sp[2]], hy, fovOf(ss), bb.pieces, uu);
      if (bc) return { pos: bc.pos, look: bc.look, blur: V.blur };
    }
    const off = (p: V3): V3 => (ss.cam ? p : [p[0] + sp[0], p[1] + drop, p[2] + sp[2]]);
    let pos = off(lerp(V.from, V.to, uu)), look = off(V.look);
    // refgap round 9: the reference camera never rests: every ordinary hold keeps a slow push-in plus a sideways truck (parallax), with an ease-out burst at the start
    if (!ss.cam && !ss.act && !ss.hud && !bb.pov3 && !bb.run) {
      const d = 0.55 * uu + 0.45 * (1 - (1 - uu) ** 3), dir = ((ss.a >> 1) & 1) ? 1 : -1;
      const dx = look[0] - pos[0], dz = look[2] - pos[2], L = Math.hypot(dx, dz) || 1, rx = dz / L, rz = -dx / L, side = NO_TRUCK.has(ss.view ?? "") ? 0 : dir * 1.0 * (d - 0.5);
      const mv = moveOf(ss), q = ss.arr && ss.n >= 36 ? Math.max(0, 1 - uu / ARR_FRAC) ** 2 : 0;
      let k = mv === "pull" ? 0.72 + 0.3 * d : mv === "crane" ? 1 - 0.1 * d : 1 - 0.3 * d, lift = mv === "crane" ? 1.3 * (d - 0.3) : 0;
      k += ARR_K * q; lift += ARR_LIFT * q;   // arrival: establishing view first
      if (q > 0) { const dist = Math.hypot(look[0] - pos[0], look[2] - pos[2]); if (dist * k > ARR_MAXD) k = Math.max(1 - 0.3 * d, ARR_MAXD / dist); }
      const fo = FAR_OFF.has(ss.view ?? "") ? dir * FAR_OFF_M : 0;
      pos = [look[0] - (look[0] - pos[0]) * k + rx * (side + fo), look[1] - (look[1] - pos[1]) * k + lift, look[2] - (look[2] - pos[2]) * k + rz * (side + fo)];
      look = [look[0] + rx * (side * 0.5 + fo), look[1], look[2] + rz * (side * 0.5 + fo)];
    }
    else if (ss.arr && ss.act && ss.n >= 36 && !ss.cam) {   // an act that arrives in a new place also opens on the establishing crane (the act's own framing guard runs after this)
      const q = Math.max(0, 1 - uu / ARR_FRAC) ** 2, dist = Math.hypot(look[0] - pos[0], look[2] - pos[2]), k = Math.min(1 + ARR_K * q, Math.max(1, ARR_MAXD / dist));
      pos = [look[0] - (look[0] - pos[0]) * k, look[1] - (look[1] - pos[1]) * k + ARR_LIFT * q, look[2] - (look[2] - pos[2]) * k];
    }
    if (ss.alt) { const al = ss.alt, dx = pos[0] - look[0], dz = pos[2] - look[2], c = Math.cos(al.yaw), sn = Math.sin(al.yaw);
      pos = [look[0] + (dx * c + dz * sn) * al.k + (al.dx ?? 0), pos[1] + (pos[1] - look[1]) * (al.k - 1) + al.dy, look[2] + (-dx * sn + dz * c) * al.k];
      look = [look[0] + (al.dx ?? 0), look[1], look[2]]; }   // Dec 1: swing round the hero / move in or up
    const rh = ROOM_HALF[ss.set];
    if (rh && !ss.cam && Math.abs(pos[0]) > rh) pos = [Math.sign(pos[0]) * rh, pos[1], pos[2]];
    if (!ss.cam && !ss.hud && ss.view !== "top" && !bb.pov3 && subj && !subj.fg && !(ss.act && RUN_ACTS.has(ss.act.kind))) {
      const sitS = subj.pose === "sit";
      pos = minSize(pos, look, fovOf(ss), sp, rootY, sitS ? 1.15 : hy, ss.arr ? MIN_HERO_ARR : ss.build ? MIN_HERO_LIVE : MIN_HERO);
    }
    if (ss.set === "buildroom" && subj && !subj.fg && !ss.hud && !ss.cam && !bb.pov3) {   // Dec 3 round 2: close, chest-high, small floor (acts and any shot buildCam did not frame)
      const rp = bb.chars[ss.subject ?? 0]?.root.position, hp: V3 = [rp ? rp.x : sp[0], rootY, rp ? rp.z : sp[2]];
      const ff = frameFix(pos, look, fovOf(ss), hp, subj.pose === "sit" ? 1.15 : hy, (ss.act ? ACT_FR[ss.act.kind] : undefined) ?? 0.42, ss.cards?.length ? -0.8 : undefined);   // Dec 7: a figure card needs the top band, so the hero stands lower in the frame
      const hrt = bb.chars[ss.subject ?? 0]?.root, pf = ss.act ? pairFix(ff.pos, ff.look, fovOf(ss), [sp[0], rootY, sp[2]], hy, ss.act.kind, undefined, hrt ? (pc) => bystanderFit(bb.root, hrt, pc, 0.18, 0.93) && subjectFit(bb.root, hrt, pc, 0.9) : undefined) : null;      // Dec 10 round 2: a two-person act is framed on the pair, last word on the camera
      const fin = pf ?? ff, hch = bb.chars[ss.subject ?? 0], hmo = hch?.mouth();      // Dec 11 (L7): the last word is the gate's own camera test: nobody between the lens and him, no face cut, no bystander over 17%
      if (hch && hmo && !ss.pic) { const cl = clearCam(bb.root, hch.root, fovOf(ss), fin.pos, fin.look, hch.root.position.x, hch.root.position.z, hmo.x - hch.root.position.x, hmo.z - hch.root.position.z, [1, 0.85, 0.72, 1.12, 1.25], new Set((bb.cardMs ?? []) as THREE.Object3D[])); return { pos: cl.from, look: cl.look, blur: V.blur }; }
      if (pf) return { pos: pf.pos, look: pf.look, blur: V.blur };
      return { pos: ff.pos, look: ff.look, blur: V.blur };
    }
    return { pos, look, blur: V.blur };
  };
  const cur = camOf(s, b, u);
  let pos = cur.pos, look = cur.look;
  let mx = 0, my = 0, yaw = 0;   // motion blur streak (uv) and whip yaw (rad)
  if (glide && bp) {
    const pe = camOf(prevS!, bp, 1), tt = (f - s.a) / GLIDE_F, e = 1 - (1 - tt) ** 3;
    const mk = (p: V3, l: V3) => { const c = new THREE.PerspectiveCamera(40, 1080 / 1920, 0.1, 400); c.position.set(...p); c.lookAt(...l); c.updateMatrixWorld(true); return c; };
    const pa = new THREE.Vector3(...cur.look).project(mk(pe.pos, pe.look)), pb = new THREE.Vector3(...cur.look).project(mk(cur.pos, cur.look));
    const w = (1 - tt) ** 2 * 0.5;
    mx = Math.max(-0.25, Math.min(0.25, (pa.x - pb.x) * 0.5 * w)); my = Math.max(-0.25, Math.min(0.25, (pa.y - pb.y) * 0.5 * w));
    pos = lerp(pe.pos, cur.pos, e); look = lerp(pe.look, cur.look, e);
  }
  if (whipOut) { const p = (f - (s.a + s.n - WHIP_F) + 1) / WHIP_F, e = p * p; yaw = -WHIP_YAW * e; mx = WHIP_BLUR * e; }
  if (whipIn) { const q = 1 - sinceA / WHIP_F, e = q * q; yaw = WHIP_YAW * e; mx = WHIP_BLUR * e; }
  const cam = camera as THREE.PerspectiveCamera;
  let blur = cur.blur;
  const ul = (f - s.a) / Math.max(1, s.n - 1);   // linear 0..1 inside the shot (the POV rigs ease for themselves)
  if (b.pov3) { const c3 = b.pov3.cam(ul); pos = [...c3.from] as V3; look = [...c3.look] as V3; blur = c3.blur; }
  cam.fov = fovOf(s); cam.near = 0.1; cam.far = 400; cam.updateProjectionMatrix();
  cam.position.set(...pos); cam.lookAt(...look);
  if (s.hud?.shift) {   // the math cards cover the top: pan the whole picture down by a fraction of the frame height
    const d = Math.hypot(look[0] - pos[0], look[1] - pos[1], look[2] - pos[2]), dy = s.hud.shift * 2 * d * Math.tan((cam.fov * Math.PI) / 360);
    pos = [pos[0], pos[1] + dy, pos[2]]; look = [look[0], look[1] + dy, look[2]];
    cam.position.set(...pos); cam.lookAt(...look);
  }
  if (b.pov3) b.pov3.tick(ul, cam.position);
  // act shots: the hero's whole head (jumps included) stays in frame: dolly back along the view ray until it is
  const hero = b.chars[hi];
  if (b.run && hero && !s.insert && !s.hud) {   // Dec 4 TRACKING camera for run / dribble acts: follow the runner, keep the planner's view angle, and solve the distance from the hero-size target (>= 30% of the frame height) with the ball kept in frame (autofix raises s.minHero)
    const rp = hero.root.position, mp0 = hero.mouth(), tgt = Math.min(0.7, s.minHero ?? 0.33);
    let ball: THREE.Object3D | undefined, bd = 3.5;
    b.root.traverse((o) => { const m = o as THREE.Mesh; if (!m.isMesh || !(m.geometry instanceof THREE.SphereGeometry) || (m.geometry as THREE.SphereGeometry).parameters.radius > 0.4) return; const d = o.getWorldPosition(new THREE.Vector3()).distanceTo(new THREE.Vector3(rp.x, rp.y + 0.3, rp.z)); if (d < bd && !hero.root.getObjectById(o.id)) { bd = d; ball = o; } });
    const cen = new THREE.Vector3(rp.x, rp.y + 0.85, rp.z), dir = new THREE.Vector3(cam.position.x - cen.x, cam.position.y - cen.y, cam.position.z - cen.z), d0 = Math.max(2.5, dir.length()); dir.normalize();
    const hh = () => { cam.updateMatrixWorld(true); const a = new THREE.Vector3(mp0.x, mp0.y + 0.8, mp0.z).project(cam), c2 = new THREE.Vector3(rp.x, rp.y, rp.z).project(cam); return Math.abs(a.y - c2.y) / 2; };
    let d = d0; const place = () => { cam.position.copy(cen).addScaledVector(dir, d); cam.lookAt(cen); };
    place(); let h = hh();
    for (let it = 0; it < 12 && h > 0.01 && Math.abs(h - tgt) > 0.01; it++) { if (h > tgt * 1.35) break; d = Math.min(40, Math.max(2.2, d * (h / tgt))); place(); h = hh(); }   // only dollies IN to reach the target (a closer authored view stays)
    if (ball) { const v = new THREE.Vector3(); for (let it = 0; it < 10; it++) { cam.updateMatrixWorld(true); v.copy((ball as THREE.Object3D).getWorldPosition(new THREE.Vector3())).project(cam); if (Math.abs(v.x) < 0.9 && v.y > -0.9 && v.y < 0.88) break; if (hh() < tgt * 0.93) { cen.lerp((ball as THREE.Object3D).getWorldPosition(new THREE.Vector3()), 0.25); } d *= 1.05; place(); } }
    look = [cen.x, cen.y, cen.z]; pos[0] = cam.position.x; pos[1] = cam.position.y; pos[2] = cam.position.z;
  }
  if (b.run && hero && !s.insert) {
    const mp = hero.mouth(), pts = [[0, 0.8, 0], [0.5, 0.2, 0], [-0.5, 0.2, 0], [0, -0.14, 0]].map(([x, y, z]) => new THREE.Vector3(mp.x + x, mp.y + y, mp.z + z)), v = new THREE.Vector3();
    for (let it = 0; it < 14; it++) {
      cam.updateMatrixWorld(true);
      const bad = pts.some((p) => { v.copy(p).project(cam); return Math.abs(v.x) > 0.9 || v.y > 0.86 || v.y < -0.9 || v.z > 1; });
      if (!bad) break;
      cam.position.set(look[0] + (cam.position.x - look[0]) * 1.07, look[1] + (cam.position.y - look[1]) * 1.07, look[2] + (cam.position.z - look[2]) * 1.07); cam.lookAt(...look);
    }
    pos[0] = cam.position.x; pos[1] = cam.position.y; pos[2] = cam.position.z;
  }
  if (hero && !b.pov3 && !s.chars[hi]?.fg && !s.insert) {   // Dec 1 (184 hockey: the hero stood at the right frame edge in far views): the whole hero (head width + body) stays inside the 12% side margins: pan the camera sideways (camera right axis) by the overshoot
    cam.updateMatrixWorld(true);
    const mp = hero.mouth(), rp = hero.root.position, hv = new THREE.Vector3(), SAFE = 0.76;
    let hx0 = 9, hx1 = -9;
    for (const [x, y, z] of [[mp.x - 0.5, mp.y + 0.1, mp.z], [mp.x + 0.5, mp.y + 0.1, mp.z], [rp.x - 0.4, rp.y + 0.3, rp.z], [rp.x + 0.4, rp.y + 0.3, rp.z]]) { hv.set(x, y, z).project(cam); if (hv.z > 1) continue; hx0 = Math.min(hx0, hv.x); hx1 = Math.max(hx1, hv.x); }
    if (hx1 > hx0) {
      const dx = hx1 - hx0 >= 2 * SAFE ? (Math.abs(hx0 + hx1) < 0.06 ? 0 : -(hx0 + hx1) / 2) : hx1 > SAFE ? SAFE - hx1 : hx0 < -SAFE ? -SAFE - hx0 : 0;   // too big for the margins (close hook / face view): centre him
      if (dx) { const rt = new THREE.Vector3().setFromMatrixColumn(cam.matrixWorld, 0), dd = hv.set(mp.x, mp.y, mp.z).sub(cam.position).dot(new THREE.Vector3(0, 0, -1).transformDirection(cam.matrixWorld)), sh = -dx * dd * Math.tan((cam.fov * Math.PI) / 360) * (1080 / 1920);
        cam.position.addScaledVector(rt, sh); look = [look[0] + rt.x * sh, look[1] + rt.y * sh, look[2] + rt.z * sh]; cam.lookAt(...look); pos = [cam.position.x, cam.position.y, cam.position.z]; }
    }
  }
  let yawDone = false;
  if (hero && !b.pov3 && !s.hud && !s.act?.pins && s.pic !== "prop" && s.pic !== "hand" && hero.root.visible && hero.root.userData.skull) {      // Dec 7 (Sam, Taylor: his head cut by the frame edge): the head is fully inside with headroom: pan, or dolly back when it is simply too big
    const sk = hero.root.userData.skull as THREE.Object3D, hb2 = new THREE.Box3(), v2 = new THREE.Vector3(), tf3 = Math.tan((cam.fov * Math.PI) / 360), lk = new THREE.Vector3(...look);
    cam.updateProjectionMatrix(); hero.root.updateMatrixWorld(true); yawDone = true; cam.lookAt(lk); if (yaw) cam.rotateY(yaw);      // the fit is measured through the FINAL aim (the swing yaw moved the head off the frame edge after the fit, shots 4 and 8)
    for (let it = 0; it < 16; it++) {
      cam.updateMatrixWorld(true); hb2.setFromObject(sk); hb2.max.y += 0.12; let x0 = 9, x1 = -9, y0 = 9, y1 = -9, fr = true;
      for (const x of [hb2.min.x, hb2.max.x]) for (const y of [hb2.min.y, hb2.max.y]) for (const z of [hb2.min.z, hb2.max.z]) { v2.set(x, y, z).project(cam); if (v2.z > 1) fr = false; x0 = Math.min(x0, v2.x); x1 = Math.max(x1, v2.x); y0 = Math.min(y0, v2.y); y1 = Math.max(y1, v2.y); }
      const inX = Math.min(1, x1) - Math.max(-1, x0), inY = Math.min(1, y1) - Math.max(-1, y0), share = fr && inX > 0 && inY > 0 ? (inX * inY) / Math.max(1e-6, (x1 - x0) * (y1 - y0)) : 0;
      if (share < 0.02 || (x0 >= -0.93 && x1 <= 0.93 && y1 <= 0.93 && share > 0.985 && y0 >= -1 && x1 - x0 <= 1.74 && y1 - y0 <= 1.74)) break;      // out of the picture on purpose (a hand cut) or already fine
      if (x1 - x0 > 1.74 || y1 - y0 > 1.74) {      // Dec 12 (L29): 1.74 (was 1.84): a head 90% of the frame width swings past the edge with its pose (messi 7 / oprah 16 face_cut) - back off before it does
       cam.position.set(lk.x + (cam.position.x - lk.x) * 1.08, lk.y + (cam.position.y - lk.y) * 1.08, lk.z + (cam.position.z - lk.z) * 1.08); cam.lookAt(lk); if (yaw) cam.rotateY(yaw); continue; }
      const dx = x1 > 0.93 ? 0.93 - x1 : x0 < -0.93 ? -0.93 - x0 : 0, dy = y1 > 0.93 ? 0.93 - y1 : 0, dist = Math.max(0.5, hb2.getCenter(v2).sub(cam.position).dot(new THREE.Vector3(0, 0, -1).transformDirection(cam.matrixWorld)));
      const rt = new THREE.Vector3().setFromMatrixColumn(cam.matrixWorld, 0), up = new THREE.Vector3().setFromMatrixColumn(cam.matrixWorld, 1), sx = -dx * dist * tf3 * (1080 / 1920), sy = -dy * dist * tf3;
      cam.position.addScaledVector(rt, sx).addScaledVector(up, sy); lk.addScaledVector(rt, sx).addScaledVector(up, sy); cam.lookAt(lk); if (yaw) cam.rotateY(yaw);
    }
    pos = [cam.position.x, cam.position.y, cam.position.z]; look = [lk.x, lk.y, lk.z];
  }
  if (hero && hero.root.visible && !b.pov3 && !s.hud && !s.cam && !s.act?.pins && !s.chars[hi]?.fg && (!s.insert || s.pic === "wide" || s.pic === "mid" || s.pic === "face")) {      // Dec 11 (L9, cloud 48757456625: subject_occluded oprah 4 / 13, occlusion messi 11, face_cut messi 5 although clearCam had run): the camera is changed AFTER clearCam (tracking camera of a run act, hero side-pan, head fit): the gate's camera test is the LAST word, on the pose the probe sees
    const hm2 = hero.mouth(), rp2 = hero.root.position, cl2 = clearCam(b.root, hero.root, fovOf(s), pos, look, rp2.x, rp2.z, hm2.x - rp2.x, hm2.z - rp2.z, s.pic ? [1, 1.12, 1.26] : [1, 0.9, 1.12], new Set((b.cardMs ?? []) as THREE.Object3D[]), "f" + s.a, true);      // Dec 12 (L29): a picture camera may back off (the head touched the frame edge) when the lens it planned is not clean
    if (cl2.from !== pos) { pos = cl2.from; look = cl2.look; cam.position.set(...pos); cam.lookAt(...look); if (yaw && yawDone) cam.rotateY(yaw); }
  }
  if (yaw && !yawDone) cam.rotateY(yaw);
  if (!b.run && !b.pov3 && !s.hud) cam.rotateZ(TILT[s.view ?? ""] !== undefined && !s.cam ? TILT[s.view!] * Math.min(1, 0.4 + (f - s.a) / 12) : (k % 2 ? 1 : -1) * 0.035 * Math.sin(Math.PI * Math.min(1, (f - s.a) / Math.max(1, s.n))));   // gentle dutch tilt that swings in and out within the shot   // whip pan: after the act framing guard, which re-aims the camera
  if (s.fx === "slam" && !b.run && !b.pov3) { const sk = shake(f - s.a - 1 - (pairWhip(prevS, s, k) ? WHIP_F : 0)); cam.translateX(sk.x); cam.translateY(sk.y); cam.rotateZ(sk.r); }   // Nov 29 edit style
  // camera staging: glued-to-the-lens bystanders / foreground props (after the final camera pose, tilt included)
  if (s.chars.some((c) => c.fg) || (s.things ?? []).some((t) => t.fg)) {
    cam.updateMatrixWorld(true);
    const rt = new THREE.Vector3().setFromMatrixColumn(cam.matrixWorld, 0), up = new THREE.Vector3().setFromMatrixColumn(cam.matrixWorld, 1), fw = new THREE.Vector3(0, 0, -1).transformDirection(cam.matrixWorld);
    const tf2 = Math.tan((cam.fov * Math.PI) / 360), spot = (g: FgSpot) => cam.position.clone().addScaledVector(fw, g.d).addScaledVector(rt, g.x * g.d * tf2 * (1080 / 1920)).addScaledVector(up, g.y * g.d * tf2);
    const hp = b.chars[hi]?.root.position;
    s.chars.forEach((c, i) => { if (!c.fg) return; const ch = b.chars[i], q = spot(c.fg); ch.root.position.x = q.x; ch.root.position.z = q.z; if (hp) ch.root.rotation.y = Math.atan2(hp.x - q.x, hp.z - q.z); });
    (s.things ?? []).forEach((t, i) => {
      if (!t.fg) return;
      const root = b.things[i].root; root.position.copy(spot(t.fg));
      // Nov 26: a foreground prop only frames the shot: never more than ~0.3 of the frame height across (about a fifth of the frame at most)
      root.scale.setScalar(root.userData.base ?? 1); root.updateMatrixWorld(true);
      const sz = new THREE.Box3().setFromObject(root).getSize(new THREE.Vector3()), cap = 0.3 * 2 * t.fg.d * tf2, mx = Math.max(sz.x, sz.y, sz.z);
      if (mx > cap) { root.scale.multiplyScalar(cap / mx); root.updateMatrixWorld(true); }
    });
  }
  // Dec 1 R3: the yellow name banner (render.py _name: top-left, y 205..~390 px, gone after 4.2 s) must stay clear: a card / popup box (NDC) that touches it moves right of it, else below it
  const tagFix = (x0: number, x1: number, y0: number, y1: number, xmax: number, ymax: number): [number, number] | null => {
    const tx = PROPS().tag; if (!tx || f / 30 > 4.3) return null;
    const bx = (2 * tx) / 1080 - 1, by1 = 1 - (2 * 190) / 1920, by0 = 1 - (2 * 405) / 1920;
    if (!(x0 < bx && y1 > by0 && y0 < by1)) return null;
    const opts: [number, number][] = [[bx + 0.02 - x0, 0], [0, by0 - 0.02 - y1]];
    const ok = opts.filter(([ox, oy]) => x1 + ox <= xmax && y0 + oy >= -0.85 && y1 + oy <= ymax);
    return ok.length ? ok.sort((a, b2) => Math.abs(a[0]) + Math.abs(a[1]) - Math.abs(b2[0]) - Math.abs(b2[1]))[0] : [0, by0 - 0.02 - y1];
  };
  const ovTag = (x0: number, x1: number, y0: number, y1: number) => { const tx = PROPS().tag; return !!tx && f / 30 <= 4.3 && x0 < (2 * tx) / 1080 - 1 && y1 > 1 - (2 * 405) / 1920 && y0 < 1 - (2 * 190) / 1920; };
  if (b.coinGeo || b.conf) {   // Dec 1: coins / confetti never over a scoreboard / sign / card (170): culled per instance on the final camera
    cam.updateMatrixWorld(true); cam.updateProjectionMatrix();
    const cr: { x0: number; x1: number; y0: number; y1: number }[] = [], vv = new THREE.Vector3();
    for (const m of b.cardMs ?? []) { if (!m.visible) continue; m.updateMatrixWorld(true); const bb = new THREE.Box3().setFromObject(m); let x0 = 9, x1 = -9, y0 = 9, y1 = -9;
      for (const sx of [0, 1]) for (const sy of [0, 1]) { vv.set(sx ? bb.max.x : bb.min.x, sy ? bb.max.y : bb.min.y, (bb.min.z + bb.max.z) / 2).project(cam); x0 = Math.min(x0, vv.x); x1 = Math.max(x1, vv.x); y0 = Math.min(y0, vv.y); y1 = Math.max(y1, vv.y); }
      cr.push({ x0, x1, y0, y1 }); }
    scene.traverse((o) => {   // act signs / text pops (END ZONE, SWISH, neon signs) are no-fly too: userData.noFly
      if (!o.userData.noFly || !(o as THREE.Mesh).isMesh) return;
      for (let p: THREE.Object3D | null = o; p; p = p.parent) if (!p.visible) return;
      o.updateMatrixWorld(true); const bb = new THREE.Box3().setFromObject(o); if (bb.isEmpty()) return; let x0 = 9, x1 = -9, y0 = 9, y1 = -9;
      for (const sx of [0, 1]) for (const sy of [0, 1]) for (const sz of [0, 1]) { vv.set(sx ? bb.max.x : bb.min.x, sy ? bb.max.y : bb.min.y, sz ? bb.max.z : bb.min.z).project(cam); x0 = Math.min(x0, vv.x); x1 = Math.max(x1, vv.x); y0 = Math.min(y0, vv.y); y1 = Math.max(y1, vv.y); }
      if (vv.z <= 1) cr.push({ x0, x1, y0, y1 });
    });
    const nf = noFlyOf(b.spots);
    if (b.coinGeo) cullFx(b.coinGeo, cam, nf, cr);
    if (b.conf) cullFx(b.conf, cam, nf, cr);
  }
  if (b.cardMs?.length && !s.hud) {   // Dec 1 R1 safety net: the real camera (act dolly, swings, runs) can differ from the one the cards were laid out for: a card never leaves the frame (170 "$330 MILLION" was cut by the right edge)
    cam.updateMatrixWorld(true);
    const rt = new THREE.Vector3().setFromMatrixColumn(cam.matrixWorld, 0), up = new THREE.Vector3().setFromMatrixColumn(cam.matrixWorld, 1), fw = new THREE.Vector3(0, 0, -1).transformDirection(cam.matrixWorld);
    const tf2 = Math.tan((cam.fov * Math.PI) / 360), asp = 1080 / 1920, v = new THREE.Vector3();
    for (const m of b.cardMs) {
      if (!m.visible) continue;
      if (!m.userData.p0) m.userData.p0 = m.position.clone(); else m.position.copy(m.userData.p0 as THREE.Vector3);
      m.updateMatrixWorld(true);
      const bb = new THREE.Box3().setFromObject(m); let x0 = 9, x1 = -9, y0 = 9, y1 = -9, ok = true;
      for (const sx of [0, 1]) for (const sy of [0, 1]) for (const sz of [0, 1]) {
        v.set(sx ? bb.max.x : bb.min.x, sy ? bb.max.y : bb.min.y, sz ? bb.max.z : bb.min.z).project(cam); if (v.z > 1) ok = false;
        x0 = Math.min(x0, v.x); x1 = Math.max(x1, v.x); y0 = Math.min(y0, v.y); y1 = Math.max(y1, v.y);
      }
      if (!ok || x1 - x0 > 1.76) continue;
      const d = v.copy(m.position).sub(cam.position).dot(fw), mv = (dx: number, dy: number) => { m.position.addScaledVector(rt, dx * d * tf2 * asp).addScaledVector(up, dy * d * tf2); x0 += dx; x1 += dx; y0 += dy; y1 += dy; };
      mv(x1 > 0.88 ? 0.88 - x1 : x0 < -0.88 ? -0.88 - x0 : 0, y1 > 0.8 ? 0.8 - y1 : y0 < CARD_FLOOR ? CARD_FLOOR - y0 : 0);   // Dec 1: never in the caption's lower band
      { const tg = tagFix(x0, x1, y0, y1, 0.88, 0.8); if (tg) mv(tg[0], tg[1]); }   // Dec 1 R3: never over the name banner (top-left, first 4.2 s)
      // faces are never covered: a card on any head box (the real camera moved the head under it) slides up / aside to the nearest clear spot, else it is not drawn on this frame
      const hr = b.chars.map((ch) => { const mp = ch.mouth(); let a0 = 9, a1 = -9, c0 = 9, c1 = -9;
        for (const [px, py] of [[-0.45, 0.6], [0.45, 0.6], [-0.45, -0.12], [0.45, -0.12]]) { v.set(mp.x + px, mp.y + py, mp.z).project(cam); a0 = Math.min(a0, v.x); a1 = Math.max(a1, v.x); c0 = Math.min(c0, v.y); c1 = Math.max(c1, v.y); }
        return { a0, a1, c0, c1 }; });
      for (let it = 0; it < 4; it++) {
        const h = hr.find((q) => x0 < q.a1 + 0.02 && x1 > q.a0 - 0.02 && y0 < q.c1 + 0.02 && y1 > q.c0 - 0.02);
        if (!h) break;
        const all3 = [[0, h.c1 + 0.03 - y0], [h.a0 - 0.03 - x1, 0], [h.a1 + 0.03 - x0, 0]].filter(([ox, oy]) => x1 + ox <= 0.9 && x0 + ox >= -0.9 && y1 + oy <= 0.84), byDist = (a: number[], b2: number[]) => Math.abs(a[0]) + Math.abs(a[1]) - Math.abs(b2[0]) - Math.abs(b2[1]);
        const clr = all3.filter(([ox, oy]) => !ovTag(x0 + ox, x1 + ox, y0 + oy, y1 + oy)).sort(byDist);
        const opts = clr.length ? clr : all3.sort(byDist);   // off the name banner when possible; else the stat card still shows (the banner may cover a corner of it) rather than vanish
        if (!opts.length) { m.visible = false; break; }
        mv(opts[0][0], opts[0][1]);
        if (it === 3) m.visible = false;
      }
    }
  }
  if (!s.hud) {   // Dec 1 R2: the act's own popups ("CHAMPION!", "TOUCHDOWN!") sit at a world spot: a swung / zoomed camera pushed them half out of the frame (170 f700): slide them back inside
    const pm: THREE.Object3D[] = ((b as unknown as { popMs?: THREE.Object3D[] }).popMs ??= (() => { const o: THREE.Object3D[] = []; b.root.traverse((q) => { if (q.userData.popup && (q as THREE.Mesh).isMesh) o.push(q); }); return o; })());
    if (pm.length) {
      cam.updateMatrixWorld(true);
      const rt = new THREE.Vector3().setFromMatrixColumn(cam.matrixWorld, 0), up = new THREE.Vector3().setFromMatrixColumn(cam.matrixWorld, 1), fw = new THREE.Vector3(0, 0, -1).transformDirection(cam.matrixWorld);
      const tf2 = Math.tan((cam.fov * Math.PI) / 360), asp = 1080 / 1920, v = new THREE.Vector3();
      for (const m of pm) {
        if (!m.userData.p0) m.userData.p0 = m.position.clone(); else m.position.copy(m.userData.p0 as THREE.Vector3);
        if (!m.visible) continue;
        m.updateMatrixWorld(true);
        const bb = new THREE.Box3().setFromObject(m); let x0 = 9, x1 = -9, y0 = 9, y1 = -9, ok = true;
        for (const sx of [0, 1]) for (const sy of [0, 1]) for (const sz of [0, 1]) {
          v.set(sx ? bb.max.x : bb.min.x, sy ? bb.max.y : bb.min.y, sz ? bb.max.z : bb.min.z).project(cam); if (v.z > 1) ok = false;
          x0 = Math.min(x0, v.x); x1 = Math.max(x1, v.x); y0 = Math.min(y0, v.y); y1 = Math.max(y1, v.y);
        }
        if (!ok || x1 - x0 > 1.76) continue;
        const d = v.copy(m.position).sub(cam.position).dot(fw), dx = x1 > 0.9 ? 0.9 - x1 : x0 < -0.9 ? -0.9 - x0 : 0, dy = y1 > 0.88 ? 0.88 - y1 : y0 < -0.85 ? -0.85 - y0 : 0;
        m.position.addScaledVector(rt, dx * d * tf2 * asp).addScaledVector(up, dy * d * tf2);
        x0 += dx; x1 += dx; y0 += dy; y1 += dy;
        { const tg = tagFix(x0, x1, y0, y1, 0.9, 0.88); if (tg) { m.position.addScaledVector(rt, tg[0] * d * tf2 * asp).addScaledVector(up, tg[1] * d * tf2); x0 += tg[0]; x1 += tg[0]; y0 += tg[1]; y1 += tg[1]; } }   // Dec 1 R3: popups stay off the name banner
        // a card ("YOUNGEST") outranks the popup: if they overlap the popup hops above the card, else it is not drawn on this frame
        for (const cm of b.cardMs ?? []) {
          if (!cm.visible) continue;
          const cb = new THREE.Box3().setFromObject(cm); let c0 = 9, c1 = -9, e0 = 9, e1 = -9;
          for (const sx of [0, 1]) for (const sy of [0, 1]) { v.set(sx ? cb.max.x : cb.min.x, sy ? cb.max.y : cb.min.y, cm.position.z).project(cam); c0 = Math.min(c0, v.x); c1 = Math.max(c1, v.x); e0 = Math.min(e0, v.y); e1 = Math.max(e1, v.y); }
          if (x0 < c1 + 0.02 && x1 > c0 - 0.02 && y0 < e1 + 0.02 && y1 > e0 - 0.02) {
            const up2 = e1 + 0.03 - y0;
            if (y1 + up2 <= 0.9) { m.position.addScaledVector(up, up2 * d * tf2); y0 += up2; y1 += up2; } else m.visible = false;
          }
        }
        if (m.visible && hero && hero.root.visible) {      // Dec 11 (L13, cloud 48770963313 taylor 4: the ERAS TOUR popup covered 10% of her face after the slide-back-into-the-frame above): the popup never sits on the face the gate measures (probe.faceNdc): it hops above the face, else beside it, else is not drawn on this frame
          const fb3 = faceNdc(hero, cam as THREE.PerspectiveCamera);
          if (fb3) { const fa3 = Math.max(1e-6, (fb3[2] - fb3[0]) * (fb3[3] - fb3[1])), ov3 = (a0: number, a1: number, b0: number, b1: number) => Math.max(0, Math.min(a1, fb3[2]) - Math.max(a0, fb3[0])) * Math.max(0, Math.min(b1, fb3[3]) - Math.max(b0, fb3[1])) / fa3;
            if (ov3(x0, x1, y0, y1) > 0.015) {
              const up3 = fb3[3] + 0.03 - y0, sd3 = (x0 + x1) / 2 >= (fb3[0] + fb3[2]) / 2 ? fb3[2] + 0.03 - x0 : fb3[0] - 0.03 - x1;
              if (y1 + up3 <= 0.9) m.position.addScaledVector(up, up3 * d * tf2);
              else if (x0 + sd3 >= -0.9 && x1 + sd3 <= 0.9) m.position.addScaledVector(rt, sd3 * d * tf2 * asp);
              else m.visible = false;
            } }
        }
      }
    }
    // Dec 11 (L17, cloud 48810300977 taylor 9: a model pop (skyscraper) covered 4.2% of her face while she walked along the map): the loop above moves each MESH by a world delta added to its LOCAL position, which is wrong inside a scaled / turned pop group (the pop did not move), and judges every piece alone (each under the limit). A mention pop is dodged as ONE group (its whole box against the gate's face rectangle), moved in world space: above the face, else beside it, else not drawn on this frame
    if (hero && hero.root.visible && b.pops?.length) {
      cam.updateMatrixWorld(true);
      const rt4 = new THREE.Vector3().setFromMatrixColumn(cam.matrixWorld, 0), up4 = new THREE.Vector3().setFromMatrixColumn(cam.matrixWorld, 1), fw4 = new THREE.Vector3(0, 0, -1).transformDirection(cam.matrixWorld);
      const tf4 = Math.tan((cam.fov * Math.PI) / 360), asp4 = 1080 / 1920, v4 = new THREE.Vector3(), fb4 = faceNdc(hero, cam as THREE.PerspectiveCamera);
      for (const pp of b.pops) {
        const g = pp.g; if (!g.userData.p0) g.userData.p0 = g.position.clone(); else g.position.copy(g.userData.p0 as THREE.Vector3);
        if (!fb4 || !g.visible) continue;
        g.updateMatrixWorld(true);
        const bb = new THREE.Box3().setFromObject(g); let x0 = 9, x1 = -9, y0 = 9, y1 = -9, ok = true;
        for (const sx of [0, 1]) for (const sy of [0, 1]) for (const sz of [0, 1]) { v4.set(sx ? bb.max.x : bb.min.x, sy ? bb.max.y : bb.min.y, sz ? bb.max.z : bb.min.z).project(cam); if (v4.z > 1) ok = false; x0 = Math.min(x0, v4.x); x1 = Math.max(x1, v4.x); y0 = Math.min(y0, v4.y); y1 = Math.max(y1, v4.y); }
        if (!ok) continue;
        const fa4 = Math.max(1e-6, (fb4[2] - fb4[0]) * (fb4[3] - fb4[1])), ov4 = Math.max(0, Math.min(x1, fb4[2]) - Math.max(x0, fb4[0])) * Math.max(0, Math.min(y1, fb4[3]) - Math.max(y0, fb4[1])) / fa4;
        if (ov4 <= 0.01) continue;
        const d4 = v4.copy(g.getWorldPosition(new THREE.Vector3())).sub(cam.position).dot(fw4), up4d = fb4[3] + 0.03 - y0, sd4 = (x0 + x1) / 2 >= (fb4[0] + fb4[2]) / 2 ? fb4[2] + 0.03 - x0 : fb4[0] - 0.03 - x1;
        const shift = (dxn: number, dyn: number) => { const w0 = g.getWorldPosition(new THREE.Vector3()), w1 = w0.clone().addScaledVector(rt4, dxn * d4 * tf4 * asp4).addScaledVector(up4, dyn * d4 * tf4); if (g.parent) { g.parent.updateMatrixWorld(true); g.position.copy(g.parent.worldToLocal(w1)); } else g.position.copy(w1); };
        if (y1 + up4d <= 0.9) shift(0, up4d); else if (x0 + sd4 >= -0.9 && x1 + sd4 <= 0.9) shift(sd4, 0); else g.visible = false;
      }
      // Dec 11 (L22, cloud 48884202825 messi 15 / taylor 7: a model pop box ran x 0.05 .. 1.43 NDC, half of it off the right edge = text_off_screen): AFTER the face dodge every mention pop is inside the frame - slid in when it fits, else not drawn in this picture (the line's other cuts carry it)
      for (const pp of b.pops) {
        const g = pp.g; if (!g.visible) continue;
        g.updateMatrixWorld(true);
        const bb = new THREE.Box3().setFromObject(g); let x0 = 9, x1 = -9, y0 = 9, y1 = -9, ok = true;
        for (const sx of [0, 1]) for (const sy of [0, 1]) for (const sz of [0, 1]) { v4.set(sx ? bb.max.x : bb.min.x, sy ? bb.max.y : bb.min.y, sz ? bb.max.z : bb.min.z).project(cam); if (v4.z > 1) ok = false; x0 = Math.min(x0, v4.x); x1 = Math.max(x1, v4.x); y0 = Math.min(y0, v4.y); y1 = Math.max(y1, v4.y); }
        if (!ok) { g.visible = false; continue; }
        if (x0 >= -0.97 && x1 <= 0.97 && y0 >= -0.97 && y1 <= 0.97) continue;
        const d5 = v4.copy(g.getWorldPosition(new THREE.Vector3())).sub(cam.position).dot(fw4), dx5 = x0 < -0.97 ? -0.97 - x0 : x1 > 0.97 ? 0.97 - x1 : 0, dy5 = y0 < -0.97 ? -0.97 - y0 : y1 > 0.97 ? 0.97 - y1 : 0;
        if (x1 - x0 > 1.94 || y1 - y0 > 1.94) { g.visible = false; continue; }
        const w0 = g.getWorldPosition(new THREE.Vector3()), w1 = w0.clone().addScaledVector(rt4, dx5 * d5 * tf4 * asp4).addScaledVector(up4, dy5 * d5 * tf4);
        if (g.parent) { g.parent.updateMatrixWorld(true); g.position.copy(g.parent.worldToLocal(w1)); } else g.position.copy(w1);
      }
    }
  }
  if (s.build && b.cardMs?.length && !s.hud) {   // Dec 4 (Nintendo v6: 7 of 8 figure cards never on screen): BUILD figure cards are a 2D OVERLAY, never a placard in the room: pinned in the upper third of the frame, popping on their own timing, never occluded, never fighting the camera; they only dodge his head
    cam.updateMatrixWorld(true);
    const rt = new THREE.Vector3().setFromMatrixColumn(cam.matrixWorld, 0), up = new THREE.Vector3().setFromMatrixColumn(cam.matrixWorld, 1), fw = new THREE.Vector3(0, 0, -1).transformDirection(cam.matrixWorld);
    const tf2 = Math.tan((cam.fov * Math.PI) / 360), asp = 1080 / 1920, hv = new THREE.Vector3(), n = b.cardMs.length;
    const DD = hero ? Math.min(9, Math.max(1.5, hero.mouth().clone().sub(cam.position).dot(fw))) : 4;   // at his depth: the lens / focus passes treat the card like him
    // Dec 7 (Sam, Taylor: "149 SHOWS" / "$2 BILLION" sat right over the singer's face in 8 shots): the card goes to a FREE screen area. Candidate slots in order: the top band, then the
    // side AWAY from his face (smaller card), each tested against the projected face rectangle (probe.faceNdc, the same rectangle the gate tests) and the cards already placed.
    const fb = hero && (!s.insert || s.pic) ? faceNdc(hero, cam, FACE_R + 0.08) : null, taken: number[][] = [];
    const hit = (a: number[], r: number[]) => Math.max(0, Math.min(a[2], r[2]) - Math.max(a[0], r[0])) * Math.max(0, Math.min(a[3], r[3]) - Math.max(a[1], r[1]));
    let top = 0.9;
    b.cardMs.forEach((m) => {
      const { c: c9, W, Hh } = m.userData.card as { c: AhCard; W: number; Hh: number }, ratio = Hh / W, wfMin = Math.min(c9.xl ? 0.97 : 0.94, CARD_TEXT_MIN / (ratio * asp * cardTextFrac(c9, W, Hh))), wf = Math.max(ratio > 1 ? 0.42 : n > 1 ? 0.5 : 0.62, wfMin);   // Dec 7 (Sam, Taylor: tiny cards): the number text is >= 6.2% of the frame height, so the plate is as wide as that needs
      const fcx = fb ? (fb[0] + fb[2]) / 2 : 0, away = fcx > 0 ? -1 : 1;       // the side away from the face
      const slots: [number, number, number][] = [];       // [centre x, centre y, half-width]
      { const hc = wf * ratio * asp; slots.push([0, Math.min(0.66, top - hc), wf], [0, 0.92 - hc, wf], [0, 0.97 - hc, wf]); }
      for (const sw of [wf, Math.max(wfMin, wf * 0.85)]) { const hc = sw * ratio * asp; for (const sd of [away, -away]) for (const y of [Math.min(0.66, top - hc), 0.92 - hc, 0.3]) slots.push([sd * (0.97 - sw), y, sw]); }
      const rectOf = (sl: [number, number, number]) => { const hc = sl[2] * ratio * asp; return [sl[0] - sl[2], sl[1] - hc, sl[0] + sl[2], sl[1] + hc]; };
      const cost = (sl: [number, number, number]) => { const r = rectOf(sl); return (fb ? hit(r, fb) : 0) * 4 + taken.reduce((a, q) => a + hit(r, q), 0) + (r[1] < CARD_FLOOR - 0.02 || r[3] > 0.97 || r[0] < -0.97 || r[2] > 0.97 ? 1 : 0); };
      const prev = m.userData.slot as number | undefined;      // hysteresis: keep last frame's slot while it is still free (no jumping between slots while he moves)
      let pick = prev !== undefined && prev < slots.length && cost(slots[prev]) < 1e-6 ? prev : slots.findIndex((sl) => cost(sl) < 1e-6);
      if (pick < 0) pick = slots.reduce((bi, sl, i) => (cost(sl) < cost(slots[bi]) ? i : bi), 0);
      m.userData.slot = pick;
      const [xc, yc, wfk] = slots[pick], hcc = wfk * ratio * asp;
      // Dec 11 (oprah 0, cloud 48717244822: card_hidden 2 frames): the card used to vanish HERE (no free slot beside the face) before the final card guard, which sinks the lens to make a band above the head, could see it (it skips hidden cards). Now the card stays at its least-bad slot and the guard decides: sink, slide up, or hide. Inserts / pins / POV have no guard: they still hide here.
      if (fb && hit(rectOf(slots[pick]), fb) / Math.max(1e-6, (fb[2] - fb[0]) * (fb[3] - fb[1])) > 0.03 && (s.act?.pins || b.pov3)) { m.userData.hide = true; m.visible = false; return; }      // Dec 7: a card big enough to read has no free spot in THIS picture: it is not drawn here (faces are never covered; the wide cuts of the line carry it)
      taken.push(rectOf(slots[pick])); top = yc - hcc - 0.03;
      const gw = (m.geometry as THREE.PlaneGeometry).parameters.width, kk = m.scale.x / ((m.userData.base as number) || 1);
      m.userData.hide = false; m.visible = true;
      m.position.copy(cam.position).addScaledVector(fw, DD).addScaledVector(up, yc * DD * tf2).addScaledVector(rt, xc * DD * tf2 * asp); m.quaternion.copy(cam.quaternion);
      m.scale.setScalar(((2 * wfk * DD * tf2 * asp) / gw) * kk);
      { cam.updateProjectionMatrix(); m.updateMatrixWorld(true); const bb = new THREE.Box3().setFromObject(m), cs = [bb.min.x, bb.max.x], ys = [bb.min.y, bb.max.y], zs = [bb.min.z, bb.max.z]; let ymx = -9, ymn = 9;   // LIVE (Taylor): the placed card must be inside the frame whatever the lens did to the fov: measure it and pull it down / up
        for (const x of cs) for (const y of ys) for (const z of zs) { hv.set(x, y, z).project(cam); ymx = Math.max(ymx, hv.y); ymn = Math.min(ymn, hv.y); }
        const dy = ymx > 0.95 ? 0.95 - ymx : ymn < -0.95 ? -0.95 - ymn : 0; if (dy) m.position.addScaledVector(up, dy * DD * tf2); }
    });
  }
  for (const m of b.cardMs ?? []) if (m.userData.stand) tickStand(m.userData.stand as Stand, m, (m.userData.base as number) ?? m.scale.x);   // Dec 1 world look: posts follow the plate after every safety net moved it
  if (s.set === "buildroom" && hero && !s.insert) {   // Dec 3 round 3 check: in the buildroom the hero is always fully in frame (head, feet, shoulders)
    cam.updateMatrixWorld(true); cam.updateProjectionMatrix();
    const hp = hero.root.position, hv = new THREE.Vector3(), mp = hero.mouth(); let bad = false;
    for (const [x, y, z] of [[hp.x, hp.y + 0.05, hp.z], [mp.x, mp.y + 0.55, mp.z], [mp.x - 0.4, mp.y - 0.4, mp.z], [mp.x + 0.4, mp.y - 0.4, mp.z]]) { hv.set(x, y, z).project(cam); if (hv.z > 1 || Math.abs(hv.x) > 0.97 || hv.y > 0.97 || hv.y < -0.97) bad = true; }
    if (bad) console.warn(`HEROCLIP f${f} shot ${s.a}`);
  }
  fx.lens.nearScale = (s.things ?? []).some((t) => t.fg) ? 0.3 : s.chars.some((c) => c.fg) ? 0.6 : 1.0;   // soft, never a smear
  fx.lens.focus = Math.hypot(look[0] - pos[0], look[1] - pos[1], look[2] - pos[2]);
  { const ph = SHOTS_.length > 1 ? k / (SHOTS_.length - 1) : 0, cx = look[0], cz = look[2];
    rig.key.position.set(cx - 2.4, 4.8, cz + 3.6); rig.key.target.position.set(cx, 0.7, cz); rig.key.target.updateMatrixWorld(true);
    const zk = s.build?.theme?.zone ? ZONE_KEY[s.build.theme.zone] : undefined, zm = zk ? zk[1] : 1;
    rig.key.color.set("#fff1cf").lerp(new THREE.Color("#9fb4ff"), ph * 0.7); if (zk) rig.key.color.lerp(new THREE.Color(zk[0]), 0.55); rig.key.intensity = (130 - 45 * ph) * zm;
    rig.fill.position.set(cx + 3.2, 1.8, cz + 2.2);
    { const pl = b.setLights.find((l) => (l as THREE.PointLight).isPointLight); const hl = b.setLights.find((l) => (l as THREE.HemisphereLight).isHemisphereLight);
      rig.fill.color.set("#7a70ff"); if (pl) rig.fill.color.lerp(pl.color, 0.35); if (hl) rig.fill.color.lerp((hl as THREE.HemisphereLight).color, 0.2); rig.fill.intensity = 26; }
    rig.rim.position.set(cx - 3.4, 3.4, cz - 4.6); rig.rim.target.position.set(cx + 0.2, 1.2, cz); rig.rim.target.updateMatrixWorld(true); rig.rim.intensity = (95 - 35 * ph) * (0.5 + 0.5 * zm);
    rig.win.position.set(cx + 4.2, 4.6, cz - 2.6); rig.win.target.position.set(cx - 1.6, 0, cz + 0.4); rig.win.target.updateMatrixWorld(true); rig.win.intensity = (70 - 25 * ph) * zm; }
  fx.lens.cInf = blur * 0.6;   // lighter background blur: crisp like the reference
  fx.motion.set(mx, my); if (mp.pass) mp.pass.enabled = Math.abs(mx) + Math.abs(my) > 0.002;
  fx.grade.beat = k;
  fx.grade.phase = SHOTS_.length > 1 ? k / (SHOTS_.length - 1) : 0;
  scene.background = new THREE.Color(b.bg);
  scene.fog = b.fog ? new THREE.Fog(b.fog.color, b.fog.near * 0.6, b.fog.far * 0.78) : null;   // round 4: cheap haze, the far hall / walls fade toward the fog colour sooner
  { const md = MOOD[s.set] ?? MOOD_NONE; fx.grade.mood = (s.build?.theme?.zone && ZONE_MOOD[s.build.theme.zone]) || md.t; fx.grade.beam = md.beam; }      // Dec 9: a LIVE zone has its own colour mood (studio = dim blue, bus = amber, backstage = bright rose ...), so two zones never share the same overall picture
  const hideNow = () => {
    INS_HID.forEach((o) => { o.visible = true; }); INS_HID.length = 0;   // whatever an earlier insert hid comes back for this frame
    if (s.pic && s.pic !== "wide" && s.pic !== "crowd") scene.traverse((o) => { if (o.userData.popup) o.visible = false; });   // Dec 7: a close picture never shows half of an act popup (also re-applied right before the draw, the act re-shows it per frame)
    if (s.act?.pins) {   // Dec 7 (ported from BUILD 2d8755a): an INSERT draws only its stage (the rig + what the act marked insertKeep) and the figure card: nothing of the room or its people is ever visible
      const keep = new Set<THREE.Object3D>(); (b.cardMs ?? []).forEach((m) => keep.add(m)); scene.traverse((o) => { if (o.userData.insertRig || o.userData.insertKeep) keep.add(o); });
      const kept = (o: THREE.Object3D) => { for (let q: THREE.Object3D | null = o; q; q = q.parent) if (keep.has(q)) return true; return false; };
      scene.traverse((o) => { const m = o as THREE.Mesh & THREE.Sprite & THREE.Line & THREE.Points; if ((m.isMesh || m.isSprite || m.isLine || m.isPoints) && o.visible && !kept(o)) { o.visible = false; INS_HID.push(o); } });
    }
  };
  hideNow(); LATE_HIDE = () => { hideNow(); hideClippedWallText(scene, cam); };      // (applied again right before the draw: the room's own per-frame updates re-show pieces; Dec 9: the clipped-text pass too, an act's flying paper / sign came back after it and was drawn half cut)
  if (s.noWallText) b.root.traverse((o) => { if (o.userData.walltext) o.visible = false; });      // the gate autofix hides a wall name a close shot can only show half of (Dec 9: BEFORE the clip pass: the old line ran after it and re-showed the half-hidden names, so Messi's cut signs reached the still and the probe)
  hideClippedWallText(scene, cam);   // wall text / badge plates are whole or absent
  if (s.pic && s.pic !== "wide" && s.pic !== "crowd") scene.traverse((o) => { if (o.userData.popup) o.visible = false; });      // Dec 7: a close picture never shows half of an act popup
  if (b.cardMs?.length && hero && !s.hud && !s.act?.pins && (!s.insert || s.pic) && !b.pov3) {   // Dec 10 final card guard (jokic 5 / 12, oprah 11: 11-55% of the face under a card in a wide): the gate's own face rectangle, measured AFTER every camera / pose change of this frame; a card that touches it slides up into the free band, else it is not drawn in this picture (the figure card stays on the line's other cuts)
    cam.updateMatrixWorld(true); cam.updateProjectionMatrix();
    const fbg = faceNdc(hero, cam, FACE_R + 0.03);
    if (fbg) {
      const fwg = new THREE.Vector3(0, 0, -1).transformDirection(cam.matrixWorld), upg = new THREE.Vector3().setFromMatrixColumn(cam.matrixWorld, 1), tfg = Math.tan((cam.fov * Math.PI) / 360), fag = Math.max(1e-6, (fbg[2] - fbg[0]) * (fbg[3] - fbg[1])), hvg = new THREE.Vector3();
      const rectG = (m: THREE.Object3D) => { m.updateMatrixWorld(true); const bb = new THREE.Box3().setFromObject(m); let x0 = 9, y0 = 9, x1 = -9, y1 = -9;
        for (const x of [bb.min.x, bb.max.x]) for (const y of [bb.min.y, bb.max.y]) for (const z of [bb.min.z, bb.max.z]) { hvg.set(x, y, z).project(cam); x0 = Math.min(x0, hvg.x); x1 = Math.max(x1, hvg.x); y0 = Math.min(y0, hvg.y); y1 = Math.max(y1, hvg.y); }
        return [x0, y0, x1, y1]; };
      const hitG = (a: number[]) => Math.max(0, Math.min(a[2], fbg[2]) - Math.max(a[0], fbg[0])) * Math.max(0, Math.min(a[3], fbg[3]) - Math.max(a[1], fbg[1])) / fag;
      for (const m of b.cardMs as THREE.Object3D[]) {
        if (!m.visible) continue;
        let r = rectG(m); if (hitG(r) <= 0.02) continue;
        const dep = Math.max(1, m.position.clone().sub(cam.position).dot(fwg));
        let dy = fbg[3] + 0.02 - r[1];
        if (r[3] + dy > 0.97) {      // Dec 10 round 2 (jokic 0 / oprah 0: the card had no free band above his head, so it was dropped = card_hidden): the whole picture sinks (the lens rises, the cards ride along) until the band exists; never below his feet at -0.9
          const hd = hero.root.position.clone().project(cam), hdep = Math.max(1, hero.root.position.clone().sub(cam.position).dot(fwg)), sink = Math.min(r[3] + dy - 0.97 + 0.02, Math.max(0, hd.y + 0.9));
          if (sink > 0.01) {
            const mv = upg.clone().multiplyScalar(sink * hdep * tfg);
            cam.position.add(mv); (b.cardMs as THREE.Object3D[]).forEach((q) => q.position.add(mv)); cam.updateMatrixWorld(true);
            const nf = faceNdc(hero, cam, FACE_R + 0.03); if (nf) { fbg[0] = nf[0]; fbg[1] = nf[1]; fbg[2] = nf[2]; fbg[3] = nf[3]; }
            r = rectG(m); dy = fbg[3] + 0.02 - r[1];
          }
        }
        if (r[3] + dy <= 0.97) { m.position.addScaledVector(upg, dy * dep * tfg); r = rectG(m); }
        if (hitG(r) > 0.02) { m.userData.hide = true; m.visible = false; }
      }
    }
  }
  if (PROPS().probe && !s.hud && !b.pov3 && f % Math.max(1, (PROPS() as { probeEvery?: number }).probeEvery ?? 1) === 0) {   // Dec 4 render probe: measured on the real scene + final camera of this frame
    probeFrame({ frame: f, shot: k, scene, cam: cam as THREE.PerspectiveCamera, hero: b.chars[hi], heroPose: heroPoseNow, tEnd: tl + Math.max(0, s.a + s.n - 1 - f) / 30, poseAt: (tt: number) => { poseAt(tt); if (s.pic && s.pic !== "wide" && s.pic !== "crowd") scene.traverse((o) => { if (o.userData.popup) o.visible = false; }); }, tl, cards: (b.cardMs ?? []) as THREE.Object3D[], insert: !!s.insert, pic: !!s.pic, picKind: s.pic, crowd: !!s.crowd, pins: !!s.act?.pins, scan: !!(s as { scan?: boolean }).scan, trace: !!(s as { trace?: boolean }).trace, scanTo: (s as { scan_to?: number }).scan_to });
  }
  return <><primitive object={b.root} dispose={null} /><primitive object={rig.g} dispose={null} /></>;
};

/** POV unit rows: the real figure ("114 billion pennies") on a yellow card above the row while the row is on screen */
const UnitLabel: React.FC = () => {
  const f = useCurrentFrame(), shots = PROPS().shots ?? [];
  const i = shots.findIndex((s) => f >= s.a && f < s.a + s.n && s.units);
  const lab = i >= 0 ? shots[i].units?.label : undefined;
  if (!lab) return null;
  let a0 = shots[i].a; for (let j = i - 1; j >= 0 && shots[j].units?.label === lab && shots[j].a + shots[j].n === a0; j--) a0 = shots[j].a;   // a row cut into views keeps one card
  const k = Math.min(1, (f - a0) / 8), sc = k >= 1 ? 1 : 1 + 2.2 * (k - 1) ** 3 + 1.2 * (k - 1) ** 2;
  return (
    <div style={{ position: "absolute", left: 0, right: 0, top: UNIT_LABEL_TOP, display: "flex", justifyContent: "center", pointerEvents: "none", opacity: Math.min(1, (f - a0) / 3) }}>
      <div style={{ transform: `scale(${Math.max(0.001, sc)})`, background: "#ffd23a", border: "6px solid #141018", borderRadius: 34, boxShadow: "0 7px 0 rgba(20,16,24,0.85)", padding: "10px 34px", fontFamily: '"Arial Black", Arial, sans-serif', fontWeight: 900, fontSize: 54, color: "#141018", whiteSpace: "nowrap", maxWidth: 960 }}>{lab}</div>
    </div>
  );
};
const UNIT_LABEL_TOP = 1180;

export const AhShort: React.FC = () => {
  const [ready, setReady] = useState(MODEL_NAMES.length === 0 && !USES_WORLD);
  const [handle] = useState(() => (MODEL_NAMES.length || USES_WORLD ? delayRender("afterhour models") : 0));
  useEffect(() => {
    if (!MODEL_NAMES.length && !USES_WORLD) return;
    Promise.all([loadModels(MODEL_NAMES), USES_WORLD ? loadWorldSky() : Promise.resolve()]).then(() => { setReady(true); continueRender(handle); });
  }, [handle]);
  const j = useCurrentFrame(), pe = PIX_.length ? PIX_[Math.min(j, PIX_.length - 1)] : undefined;   // plan-pixel mode: the clock inside is the REAL frame (a Sequence shifted by j - real), so camera, act phase, blink, pops are exactly those of the real render of that frame
  if (pe?.shot && PIX_ID.get(pe.k) !== (pe.id ?? String(j))) { SHOTS_[pe.k] = pe.shot; BUILT.delete(pe.k); PIX_ID.set(pe.k, pe.id ?? String(j)); }   // the candidate takes its slot (its scene is built on first use)
  const body = (<>
    {ready && <ThreeCanvas width={1080} height={1920} shadows gl={{ antialias: false, stencil: false, powerPreference: "high-performance" }} camera={{ fov: 40, near: 0.1, far: 400 }}>
      <Inner />
    </ThreeCanvas>}
    {ready && PROPS().pov && <PovOverlay hud={PROPS().pov!} />}
    {ready && PROPS().pov && <UnitLabel />}
  </>);
  return (
  <AbsoluteFill style={{ background: "#000" }}>
    {pe === undefined ? body : <Sequence from={j - pe.f} layout="none">{body}</Sequence>}
  </AbsoluteFill>
  );
};
