// Coded reel 303 "Super Saturday" (copied from the Potter cost reel 302 Reel.tsx). Seven hand-made worlds (worlds.ts), one per spoken line, 2 camera shots per line.
// Timing comes from the real voice (props.lines: line start/length in frames + word times), so every pop lands on its word.
// The render probe (afterhour/probe.ts, shared with the WORLD engine) measures every probed frame for pipeline/quality_gates.py.
import React, { useMemo } from "react";
import * as THREE from "three";
import { AbsoluteFill, getInputProps, useCurrentFrame } from "remotion";
import { ThreeCanvas } from "@remotion/three";
import { useThree, useFrame } from "@react-three/fiber";
import { BlendFunction, BloomEffect, ToneMappingEffect, ToneMappingMode, EffectComposer as CoreComposer, RenderPass, EffectPass } from "postprocessing";
import { InkEffect } from "../../afterhour/ink";
import { probeFrame } from "../../afterhour/probe";
import { WorldCaption, capLayout } from "../../afterhour/worldcap";
import { WORLDS, SHOTS_PER_LINE, type World, type Ctx } from "./worlds";

export type Word = { w: string; t: number };
export type Line = { a: number; n: number; text: string; label: string; words: Word[] };
export type ReelProps = { lines: Line[]; frames: number; probe?: boolean; shotsPerLine?: number[] };
const FPS = 30;
const P = () => getInputProps() as unknown as ReelProps;

export const SHOT_COUNTS = SHOTS_PER_LINE;
type ShotRef = { line: number; j: number; a: number; n: number };
export const shotTable = (lines: Line[]): ShotRef[] => {
  const out: ShotRef[] = [];
  lines.forEach((ln, i) => {
    // Dec 19 (303): the last line's shots split up to the reel's end (props.frames), the same table as pipeline/coded_reel.stills / mkshots.py and worlds.ts cut();
    // with ln.a + ln.n the last cut came ~0.4 s earlier than cut() said, so the last hero was hidden for the first frames of the final shot
    const c = SHOT_COUNTS[i] ?? 2, end = i + 1 < lines.length ? lines[i + 1].a : P().frames;
    const a0 = i === 0 ? 0 : ln.a, span = end - a0;
    for (let j = 0; j < c; j++) { const a = a0 + Math.floor((span * j) / c), b = a0 + Math.floor((span * (j + 1)) / c); out.push({ line: i, j, a, n: b - a }); }
  });
  const last = out[out.length - 1]; if (last) last.n = Math.max(last.n, P().frames - last.a);
  return out;
};

const norm = (s: string) => s.toLowerCase().replace(/[^a-z0-9]/g, "");
/** line time (s) when the word starting with `key` is said: the voice's word timings when they line up with the script, else its place in the text */
const wordAt = (ln: Line, key: string): number => {
  const k = norm(key), toks = ln.text.split(/\s+/).filter(Boolean);
  const wi = ln.words.findIndex((w) => norm(w.w).startsWith(k)); if (wi >= 0) return ln.words[wi].t;
  const ti = toks.findIndex((w) => norm(w).startsWith(k)); if (ti < 0) return 0;
  const before = toks.slice(0, ti).join(" ").length, all = Math.max(1, ln.text.length);
  return ((before / all) * ln.n) / FPS;
};
const popK = (x: number) => (x <= 0 ? 0 : x >= 1 ? 1 : 1 + 2.2 * (x - 1) ** 3 + 1.2 * (x - 1) ** 2);

const BUILT = new Map<number, World>();
const world = (i: number) => { let w = BUILT.get(i); if (!w) { w = WORLDS[i](); BUILT.set(i, w); } return w; };

const Inner: React.FC = () => {
  const f = useCurrentFrame();
  const { camera, scene, gl } = useThree();
  const props = P(), lines = props.lines;
  const shots = useMemo(() => shotTable(lines), [lines]);
  const fx = useMemo(() => ({ ink: new InkEffect({ width: 10, strength: 0.75 }), bloom: new BloomEffect({ blendFunction: BlendFunction.ADD, intensity: 0.35, luminanceThreshold: 0.92, luminanceSmoothing: 0.2, mipmapBlur: true, radius: 0.6 }), tone: new ToneMappingEffect({ mode: ToneMappingMode.NEUTRAL }) }), []);
  const core = useMemo(() => {
    const c = new CoreComposer(gl, { multisampling: 4, frameBufferType: THREE.HalfFloatType });
    c.addPass(new RenderPass(scene, camera)); c.addPass(new EffectPass(camera, fx.ink)); c.addPass(new EffectPass(camera, fx.bloom));
    const v = gl.getDrawingBufferSize(new THREE.Vector2()); c.setSize(v.x, v.y, false); return c;
  }, [gl, scene, camera, fx]);
  useFrame(() => { gl.toneMapping = THREE.NoToneMapping; gl.shadowMap.enabled = true; gl.shadowMap.type = THREE.PCFShadowMap; core.render(); }, 1);

  const fill = useMemo(() => new THREE.DirectionalLight("#ffffff", 4.5), []);
  const k = Math.max(0, shots.findIndex((s) => f >= s.a && f < s.a + s.n)), sh = shots[k] ?? shots[0];
  const li = sh.line, ln = lines[li], w = world(li);
  const lineStart = li === 0 ? 0 : ln.a, lineEnd = li + 1 < lines.length ? lines[li + 1].a : props.frames;
  const dur = (lineEnd - lineStart) / FPS;
  const ctxAt = (t: number): Ctx => ({ t, dur, at: (key) => wordAt(ln, key) + (ln.a - lineStart) / FPS, pop: (key, lead = 0) => popK((t - (wordAt(ln, key) + (ln.a - lineStart) / FPS) + lead + 0.05) / 0.32) });
  const tLine = (f - lineStart) / FPS;
  // Dec 18 (302): hideCut() hid a cut sign for the REST of a sequential render (the CI renders frames in order; local stills start fresh,
  // so they never showed it): the HARRY POTTER sign of render 2 never came back. Un-hide what hideCut hid last frame, then judge again.
  for (const s of w.signs) if (s.userData.cutHidden) { s.visible = true; s.userData.cutHidden = false; }
  w.tick(ctxAt(tLine));
  // camera: the shot's own move (eased, never still), plus a short settle on every cut
  const spec = w.shots[sh.j] ?? w.shots[w.shots.length - 1];
  const uRaw = (f - sh.a) / Math.max(1, sh.n - 1), u = 0.12 * uRaw + 0.88 * (uRaw * uRaw * (3 - 2 * uRaw));
  let cm: { p: [number, number, number]; l: [number, number, number]; fov?: number };
  if (spec.rel) {   // follow the hero: orbit his current spot
    const r = spec.rel, hp0 = w.chars[spec.hero].root.position, o = r.off ?? [0, 0, 0], az = ((r.az[0] + (r.az[1] - r.az[0]) * u) * Math.PI) / 180, d = r.d[0] + (r.d[1] - r.d[0]) * u, hh = r.h[0] + (r.h[1] - r.h[0]) * u;
    const cx = hp0.x + o[0], cz = hp0.z + o[2], gy = hp0.y;
    const sx = (r.sx ?? 0) * d * Math.tan((((r.fov ?? 40) / 2) * Math.PI) / 180) * (9 / 16), rx = Math.cos(az), rz = -Math.sin(az);   // the lens's right vector: the aim moves right so the hero sits left (sx < 0) or the other way
    cm = { p: [cx + Math.sin(az) * d - rx * sx, gy + hh, cz + Math.cos(az) * d - rz * sx], l: [cx - rx * sx, gy + (r.ly ?? 1.2), cz - rz * sx], fov: r.fov };
  } else cm = spec.cam!(u);
  const cam = camera as THREE.PerspectiveCamera, since = f - sh.a;
  cam.fov = (cm.fov ?? 40) * (since < 6 ? 1 + 0.05 * (1 - since / 6) ** 2 : 1); cam.near = 0.1; cam.far = 400;
  cam.position.set(...cm.p); cam.lookAt(...cm.l); cam.rotateZ((((k * 37) % 3) - 1) * 0.11 * (0.6 + 0.4 * u)); cam.updateProjectionMatrix(); cam.updateMatrixWorld(true);   // a slight dutch tilt that differs shot to shot (-6, 0, +6 deg) and grows with the move
  scene.background = new THREE.Color(w.bg); scene.fog = null;
  fill.position.copy(cam.position).add(new THREE.Vector3(0, 1.5, 0)); fill.target.position.set(...cm.l); fill.target.updateMatrixWorld(true);
  // named things beside the hero: in the empty side of the frame, at his distance, facing the lens (their pop scale comes from the world's tick)
  const placePops = () => { const hero = w.chars[spec.hero], hp = hero.root.getWorldPosition(new THREE.Vector3()), D = Math.max(3, cam.position.distanceTo(hp.setY(hp.y + 1))), th = Math.tan(((cam.fov / 2) * Math.PI) / 180), sx0 = spec.rel?.sx ?? 0;
    const fw = new THREE.Vector3(), rt = new THREE.Vector3(), up = new THREE.Vector3(); cam.getWorldDirection(fw); rt.setFromMatrixColumn(cam.matrixWorld, 0); up.setFromMatrixColumn(cam.matrixWorld, 1);
    for (const sp of w.screen) { if (!sp.shots.includes(sh.j)) { sp.obj.visible = false; continue; }
      // the empty side: from the frame edge (0.95) to 0.42 short of the hero's centre; a centred hero gets the pop above his head
      const side = sx0 > 0.05 ? -1 : sx0 < -0.05 ? 1 : 0, inner = side ? sx0 + side * 0.42 : 0, span = side ? Math.abs(side * 0.95 - inner) : 1.3;
      const wN = Math.min(sp.wNdc, span), nx = sp.nx ?? (side ? (side * 0.95 + inner) / 2 : 0), ny = side ? sp.ny : Math.max(sp.ny, 0.46);
      const k = sp.obj.scale.x, bb = new THREE.Box3(), o = sp.obj; o.scale.setScalar(1); o.quaternion.copy(cam.quaternion); o.position.set(0, 0, 0); o.updateMatrixWorld(true); bb.setFromObject(o);
      const w0 = (o.userData.w0 as number | undefined) ?? Math.max(0.01, bb.max.x - bb.min.x), wantW = wN * D * th * cam.aspect; o.position.copy(cam.position).addScaledVector(fw, D).addScaledVector(rt, nx * D * th * cam.aspect).addScaledVector(up, ny * D * th);
      o.scale.setScalar(Math.max(0.001, k) * (wantW / w0)); } };
  placePops();
  const hideCut = () => { w.root.updateMatrixWorld(true);
  for (const s of w.signs) { if (!s.visible) continue; const bb = new THREE.Box3().setFromObject(s); if (bb.isEmpty()) continue; let x0 = 9, x1 = -9, y0 = 9, y1 = -9, front = true; const v = new THREE.Vector3();
    for (const x of [bb.min.x, bb.max.x]) for (const y of [bb.min.y, bb.max.y]) for (const z of [bb.min.z, bb.max.z]) { v.set(x, y, z).project(cam); if (v.z > 1) front = false; x0 = Math.min(x0, v.x); x1 = Math.max(x1, v.x); y0 = Math.min(y0, v.y); y1 = Math.max(y1, v.y); }
    const inside = x0 >= -1 && x1 <= 1 && y0 >= -1 && y1 <= 1, touches = x1 > -1 && x0 < 1 && y1 > -1 && y0 < 1; if (front && touches && !inside) { s.visible = false; s.userData.cutHidden = true; } } };
  hideCut();
  if (props.probe) {
    const hero = w.chars[spec.hero], tl = (f - sh.a) / FPS, shotT0 = (sh.a - lineStart) / FPS, cl = capLayout(ln.label);
    const hp = hero.root.getWorldPosition(new THREE.Vector3()), yaw = Math.atan2(cam.position.x - hp.x, cam.position.z - hp.z);
    probeFrame({ frame: f, shot: k, n: sh.n, scene, cam, hero, heroPose: w.pose[spec.hero], poseAt: (tt) => { w.tick(ctxAt(shotT0 + tt)); placePops(); hideCut(); }, tl, cards: [], insert: false,
      world: { cap: { rect: cl.rect, capH: cl.capH }, signs: w.signs.filter((s) => s.visible), line: li, kind: "act", act: spec.act, yaw, payoff: [], tools: w.tools[spec.hero] ?? [], ground: w.ground } });
    w.tick(ctxAt(tLine)); placePops(); hideCut();
  }
  return <><primitive object={w.root} dispose={null} /><primitive object={fill} dispose={null} /><primitive object={fill.target} dispose={null} /></>;
};

/** word captions (lower third): 3 words at a time, the spoken word in gold */
const Words: React.FC = () => {
  const f = useCurrentFrame(), t = f / FPS, lines = P().lines;
  if ((P() as { noWords?: boolean }).noWords) return null;      // the stills gate judges the picture (the WORLD stills carry no burned-in word captions either)
  // chunks of up to 3 words that never cross a line (a chunk shows from its first word until the next chunk starts)
  type W = { w: string; t: number; e?: number }; const chunks: W[][] = [];
  lines.forEach((ln, li) => { const ws: W[] = ln.words.length ? ln.words.map((w) => ({ w: w.w, t: ln.a / FPS + w.t })) : ln.text.split(/\s+/).map((w, i, arr) => ({ w, t: (ln.a + (i / arr.length) * ln.n) / FPS }));
    const mw: W[] = []; for (const w of ws) { if (mw.length && /^[.\-,'%]/.test(w.w)) mw[mw.length - 1] = { ...mw[mw.length - 1], w: mw[mw.length - 1].w + w.w }; else mw.push({ ...w }); }      // the voice splits "$2.05" / "19-year-old" into pieces: one caption word
    // Dec 18 (302): a caption never lingers into the next line's shot (UPS / Potter: the last word stayed 0.3 s over the cut)
    const end = Math.min((ln.a + ln.n) / FPS + 0.3, li + 1 < lines.length ? lines[li + 1].a / FPS - 0.03 : 1e9);
    // Dec 18 (Dunesday): up to 3 words, never wider than one row, a chunk ends at a comma / sentence end; no lone 1-word tail (ci/coded_review.py caption_chunks)
    const bare = (x: W) => x.w.replace(/[.,!?]$/, "").length * 60, wide = (xs: W[]) => xs.reduce((s, x) => s + bare(x), 0) + 18 * Math.max(0, xs.length - 1);
    const mine: W[][] = []; let cur: W[] = [];
    for (const w of mw) {
      if (cur.length && (cur.length >= 3 || wide([...cur, w]) > 1000)) { mine.push(cur); cur = []; }
      cur.push(w);
      if (/[.,!?;:]$/.test(w.w)) {
        const prev = mine.length ? mine[mine.length - 1] : null;
        if (cur.length === 1 && prev && prev.length < 3 && !/[.,!?;:]$/.test(prev[prev.length - 1].w) && wide([...prev, ...cur]) <= 1000) mine[mine.length - 1] = [...prev, ...cur];
        else if (cur.length === 1 && prev && prev.length >= 3 && !/[.,!?;:]$/.test(prev[prev.length - 1].w)) { const k = /\d/.test(prev[prev.length - 2].w) && /^(million|billion|thousand|trillion|percent)$/.test(prev[prev.length - 1].w.toLowerCase().replace(/[^a-z]/g, "")) ? 2 : 1; const mv = prev.splice(prev.length - k, k); mine.push([...mv, ...cur]); }      // Dec 18 (302): never split "25 | million" (ci/coded_review.py _num_unit)
        else mine.push(cur);
        cur = [];
      }
    }
    if (cur.length) mine.push(cur);
    mine.forEach((c) => chunks.push(c.map((w) => ({ ...w, e: end })))); });
  let ci = -1; chunks.forEach((c, i) => { if (t >= c[0].t - 0.04) ci = i; });
  if (ci < 0) return null;
  const lastLn = lines[lines.length - 1]; if (t > (lastLn.a + lastLn.n) / FPS + 0.25) return null;
  const chunk = chunks[ci]; if (t > (chunk[0].e ?? 1e9)) return null; let cw = 0; chunk.forEach((w, i) => { if (t >= w.t - 0.04) cw = i; });
  return (
    <div style={{ position: "absolute", left: 40, right: 40, top: 1450, display: "flex", justifyContent: "center", flexWrap: "wrap", gap: 18, pointerEvents: "none" }}>
      {chunk.map((w, i) => <span key={i} style={{ fontFamily: '"Arial Black", Arial, sans-serif', fontWeight: 900, fontSize: 82, color: i === cw ? "#ffd23f" : "#ffffff", WebkitTextStroke: "10px #0b0b10", paintOrder: "stroke fill", textTransform: "uppercase", letterSpacing: 1 }}>{w.w.replace(/[.,!?]$/, "")}</span>)}
    </div>
  );
};

export const CodedSuperSat: React.FC = () => {
  const lines = P().lines ?? [];
  return (
    <AbsoluteFill style={{ background: "#000" }}>
      <ThreeCanvas width={1080} height={1920} shadows gl={{ antialias: false, stencil: false, powerPreference: "high-performance" }} camera={{ fov: 40, near: 0.1, far: 400 }}>
        <Inner />
      </ThreeCanvas>
      <WorldCaption lines={lines.map((l, i) => ({ a: i === 0 ? 0 : l.a, n: l.n, label: l.label }))} />
      <Words />
    </AbsoluteFill>
  );
};
