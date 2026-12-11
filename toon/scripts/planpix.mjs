// usage: node scripts/planpix.mjs <compositionId> <outPrefix> <scale> <propsJsonFile>
// Dec 11 (L12) PLAN-TIME PIXEL PREVIEW. The props' ah.planPix = [{f, k, id, shot}, ...]: physical frame j of this render is the REAL frame f of slot k with the candidate `shot` standing in the slot
// (Ah.tsx AhShort). ONE page (renderFrames, concurrency 1) draws all of them: the models, the shaders and the clock are paid once and every candidate scene is built once, instead of a page + a scene + a bundle per still.
// Writes <outPrefix><j>.jpg for j = 0 .. planPix.length - 1 (the picture the gate would take, caption and cards included), tiny (scale 0.1 = 108x192).
// Dec 11 (B5, BUILD): with ah.planProbe the render probe (probe.ts) runs on every frame too and its lines (f = j, shot = the slot) go to <outPrefix>probe.json: the head box / face angle / hero box the BUILD gate's same_framing and same_zone read.
import crypto from "node:crypto";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { bundle } from "@remotion/bundler";
import { renderFrames, selectComposition } from "@remotion/renderer";
import { acquire } from "./renderlock.mjs";
const release = await acquire();
const port = release.slot ? 41000 + release.slot * 10 : undefined;
const [id, prefix, scale = "0.1", propsFile] = process.argv.slice(2);
const inputProps = JSON.parse(fs.readFileSync(propsFile, "utf8"));
const n = (inputProps.ah?.planPix ?? []).length;
if (inputProps.ah?.planProbe) inputProps.ah.probe = true;
const probes = {};
const chromiumOptions = { gl: process.env.GL || "swangle" };
const browserExecutable = process.env.CHROME || undefined;
const t0 = Date.now();
const seen = new Set();
const onBrowserLog = (l) => { if (l.text.startsWith("AHPROBE ")) { try { const j = JSON.parse(l.text.slice(8)); probes[j.f] = j; } catch (e) { /* ignore */ } return; } const t = l.text.slice(0, 400); if (/404|Clock|swiftshader/.test(t) || seen.has(t)) return; seen.add(t); if (l.type === "error") console.log("[error]", t); };
try {
  // the bundle is cached by the size + mtime of every source file (a search / plan check calls this several times; a bundle costs 10-30 s): <tmp>/planpix_bundle/<hash>, built in a private dir and renamed into place
  const h = crypto.createHash("sha1");
  const walk = (d) => { for (const e of fs.readdirSync(d, { withFileTypes: true }).sort((a, b) => a.name.localeCompare(b.name))) { const p = path.join(d, e.name); if (e.isDirectory()) walk(p); else { const st = fs.statSync(p); h.update(`${p}|${st.size}|${Math.floor(st.mtimeMs)}`); } } };
  walk(path.resolve("src")); h.update(fs.readFileSync(path.resolve("package.json")));
  const root = path.join(os.tmpdir(), "planpix_bundle"), dir = path.join(root, h.digest("hex").slice(0, 16));
  fs.mkdirSync(root, { recursive: true });
  if (!fs.existsSync(path.join(dir, "index.html"))) {
    const mine = `${dir}.tmp${process.pid}`;
    await bundle({ entryPoint: path.resolve("src/index.ts"), publicDir: path.resolve("public"), outDir: mine });
    try { fs.renameSync(mine, dir); } catch { fs.rmSync(mine, { recursive: true, force: true }); }      // (another process won the race: its bundle is the same)
  }
  const serveUrl = dir;
  const composition = await selectComposition({ serveUrl, id, port, inputProps, browserExecutable, chromiumOptions, timeoutInMilliseconds: 240000 });
  const t1 = Date.now();
  fs.mkdirSync(path.dirname(prefix), { recursive: true });
  const tmp = prefix + "tmp_";
  fs.mkdirSync(tmp, { recursive: true });
  await renderFrames({ composition, serveUrl, inputProps, outputDir: tmp, imageFormat: "jpeg", jpegQuality: 85, scale: Number(scale), frameRange: [0, Math.max(0, n - 1)], concurrency: 1, port, browserExecutable, chromiumOptions, timeoutInMilliseconds: 240000, onBrowserLog, onStart: () => {}, onFrameUpdate: () => {} });
  for (const f of fs.readdirSync(tmp)) { const m = f.match(/(\d+)\.jpe?g$/); if (m) fs.renameSync(path.join(tmp, f), `${prefix}${Number(m[1])}.jpg`); }
  fs.rmSync(tmp, { recursive: true, force: true });
  if (inputProps.ah?.planProbe) fs.writeFileSync(`${prefix}probe.json`, JSON.stringify(Object.values(probes).sort((a, b) => a.f - b.f)));
  console.log(`planpix ${n} frames: bundle ${((t1 - t0) / 1000).toFixed(1)}s, page+frames ${((Date.now() - t1) / 1000).toFixed(1)}s`);
} catch (e) { console.log("FAILED", String(e).slice(0, 1500)); }
release();
