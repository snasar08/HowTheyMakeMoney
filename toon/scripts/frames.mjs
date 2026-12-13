// usage: node scripts/frames.mjs <compositionId> <props.json> <outDir> <shard> <shards> [scale]
// Renders this shard's slice of the composition as JPEG frames into <outDir>/<shard>/ and writes range.json
// ({start, end}: composition frames, end exclusive), so the frames can be mapped back whatever Remotion names them.
import fs from "node:fs";
import path from "node:path";
import { bundle } from "@remotion/bundler";
import { renderFrames, selectComposition } from "@remotion/renderer";
import { acquire } from "./renderlock.mjs";
const release = await acquire("toon-start", 5 * 60 * 1000);   // parallel shards / Shorts start one after another (port clashes), then run together
const [id0, propsFile, outDir, shardS, shardsS, scale = "0.5"] = process.argv.slice(2);
const shard = Number(shardS), shards = Number(shardsS);
const inputProps = JSON.parse(fs.readFileSync(propsFile, "utf8"));
const id = inputProps.ah ? "AhShort" : id0;   // Nov 16: the afterhour look, chosen by the plan
// Dec 13: GL=llvmpipe -> Chrome via ANGLE GL backend on Mesa llvmpipe (set LIBGL_ALWAYS_SOFTWARE=1 GALLIUM_DRIVER=llvmpipe LP_NUM_THREADS); llvmpipe-egl = ANGLE gl-egl; default stays swangle
const GLMAP = { llvmpipe: "angle", "llvmpipe-egl": "angle-egl" };
const chromiumOptions = { gl: GLMAP[process.env.GL] || process.env.GL || "swangle" };
const probes = {};   // Dec 4 render probe (AH_PROBE=1): one AHPROBE line every 15 frames -> <shard dir>/probe.json (pipeline/quality_gates.py)
if (process.env.AH_PROBE === "1" && inputProps.ah) { inputProps.ah.probe = true; inputProps.ah.probeEvery = 15; }
const serveUrl = await bundle({ entryPoint: path.resolve("src/index.ts"), publicDir: path.resolve("public") });
const composition = await selectComposition({ serveUrl, id, inputProps, chromiumOptions, timeoutInMilliseconds: 300000 });
// films: props.split = frame boundaries weighted by render cost (pipeline/film2d.py split), used when it matches the shard count
const sp = Array.isArray(inputProps.split) && inputProps.split.length === shards + 1 ? inputProps.split : null;
release();
const total = composition.durationInFrames, start = sp ? sp[shard] : Math.floor((total * shard) / shards), end = sp ? Math.min(total, sp[shard + 1]) : Math.floor((total * (shard + 1)) / shards);
const dir = path.join(outDir, String(shard));
fs.mkdirSync(dir, { recursive: true });
fs.writeFileSync(path.join(dir, "range.json"), JSON.stringify({ start, end, total }));
if (end <= start) { console.log("empty shard"); process.exit(0); }
const t0 = Date.now();
let last = 0;
await renderFrames({
  composition, serveUrl, inputProps, outputDir: dir, imageFormat: "jpeg", jpegQuality: 90, frameRange: [start, end - 1], scale: Number(scale),
  concurrency: Number(process.env.CONCURRENCY || 2), chromiumOptions, timeoutInMilliseconds: 300000,
  onStart: () => console.log(`shard ${shard}: frames ${start}..${end - 1} of ${total}`),
  onFrameUpdate: (n) => { if (n - last >= 10) { last = n; console.log(`  ${n}/${end - start} (${((Date.now() - t0) / 1000 / n).toFixed(1)} s/frame)`); } },
  onBrowserLog: (l) => { if (l.text.startsWith("AHPROBE ")) { try { const j = JSON.parse(l.text.slice(8)); probes[j.f] = j; } catch (e) { /* ignore */ } return; } if (l.type === "error" && !/404/.test(l.text)) console.log("[error]", l.text.slice(0, 300)); },
});
if (process.env.AH_PROBE === "1") fs.writeFileSync(path.join(dir, "probe.json"), JSON.stringify(Object.values(probes).sort((a, b) => a.f - b.f)));
console.log(`done ${end - start} frames in ${((Date.now() - t0) / 1000).toFixed(0)} s`);
