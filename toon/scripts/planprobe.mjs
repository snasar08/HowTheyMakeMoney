// usage: node scripts/planprobe.mjs <compositionId> <out.json> <propsJsonFile>
// WORLD plan-time framing (pipeline/world_plan.py): ONE tiny still of a props file whose ah.planProbe lists (shot, composition) candidates; Ah.tsx measures every candidate
// with the real scene + camera + probe (no pixels needed) and logs one AHPROBE line each; they are collected, with their `cand` ids, into <out.json>.
import fs from "node:fs";
import path from "node:path";
import { bundle } from "@remotion/bundler";
import { renderStill, selectComposition } from "@remotion/renderer";
import { acquire } from "./renderlock.mjs";
const release = await acquire();
const port = release.slot ? 41000 + release.slot * 10 : undefined;
const [id, out, propsFile] = process.argv.slice(2);
const inputProps = JSON.parse(fs.readFileSync(propsFile, "utf8"));
if (inputProps.ah) inputProps.ah.probe = true;
const probes = [], pix = new Map();
// Dec 13: GL=llvmpipe -> Chrome via ANGLE GL backend on Mesa llvmpipe (set LIBGL_ALWAYS_SOFTWARE=1 GALLIUM_DRIVER=llvmpipe LP_NUM_THREADS); llvmpipe-egl = ANGLE gl-egl; default stays swangle
const GLMAP = { llvmpipe: "angle", "llvmpipe-egl": "angle-egl" };
const chromiumOptions = { gl: GLMAP[process.env.GL] || process.env.GL || "swangle" };
const browserExecutable = process.env.CHROME || undefined;
const serveUrl = await bundle({ entryPoint: path.resolve("src/index.ts"), publicDir: path.resolve("public") });
const composition = await selectComposition({ serveUrl, id, port, inputProps, browserExecutable, chromiumOptions, timeoutInMilliseconds: 240000 });
const onBrowserLog = (l) => { if (l.text.startsWith("AHPROBE ")) { try { const j = JSON.parse(l.text.slice(8)); if (j.cand !== undefined) probes.push(j); } catch (e) { /* ignore */ } } else if (l.text.startsWith("PLANPIX ")) { try { const j = JSON.parse(l.text.slice(8)); pix.set(j.cand + ":" + j.f, j.px); } catch (e) { /* ignore */ } } else if (l.text.startsWith("PLANDBG")) console.log(l.text); else if (l.type === "error") console.log("[error]", l.text.slice(0, 400)); };
const t0 = Date.now();
const f0 = (inputProps.ah?.shots ?? []).find((s) => s.world)?.a ?? 0;
try {
  await renderStill({ composition, serveUrl, frame: f0, output: out.replace(/\.json$/, ".jpg"), imageFormat: "jpeg", jpegQuality: 50, scale: 0.05, inputProps, browserExecutable, chromiumOptions, port, timeoutInMilliseconds: 600000, onBrowserLog });
  console.log("planprobe", probes.length, "measurements", ((Date.now() - t0) / 1000).toFixed(1) + "s");
} catch (e) { console.log("FAILED", String(e).slice(0, 1500)); }
for (const p of probes) { const px = pix.get(p.cand + ":" + p.f); if (px) p.px = px; }      // the 32x57 grayscale of the candidate's frame (repeat check at plan time)
fs.writeFileSync(out, JSON.stringify(probes));
release();
