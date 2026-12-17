// Coded reel (pilot): render one shard of a composition to a silent mp4.
// usage: node scripts/coded_render.mjs <compositionId> <props.json> <out.mp4> <shard> <shards>
// Shards are contiguous frame ranges, so the parts concat in order (ffmpeg concat demuxer, same codec settings).
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { bundle } from "@remotion/bundler";
import { renderMedia, selectComposition } from "@remotion/renderer";
const [id, propsFile, out, shard = "0", shards = "1"] = process.argv.slice(2);
const inputProps = JSON.parse(fs.readFileSync(propsFile, "utf8"));
const chromiumOptions = { gl: process.env.GL || "swangle" };
const browserExecutable = process.env.CHROME || undefined;
const t0 = Date.now();
const serveUrl = await bundle({ entryPoint: path.resolve("src/index.ts"), publicDir: path.resolve("public") });
const composition = await selectComposition({ serveUrl, id, inputProps, browserExecutable, chromiumOptions, timeoutInMilliseconds: 240000 });
const N = composition.durationInFrames, k = Number(shard), K = Number(shards);
const a = Math.floor((N * k) / K), b = Math.floor((N * (k + 1)) / K) - 1;
if (b < a) { console.log("empty shard"); process.exit(0); }
fs.mkdirSync(path.dirname(path.resolve(out)), { recursive: true });
let last = 0;
await renderMedia({ composition, serveUrl, codec: "h264", crf: 14, pixelFormat: "yuv420p", imageFormat: "jpeg", jpegQuality: 95, frameRange: [a, b], outputLocation: out, inputProps, muted: true,
  chromiumOptions, browserExecutable, concurrency: Number(process.env.CONCURRENCY || Math.max(1, Math.min(4, os.cpus().length))), timeoutInMilliseconds: 240000,
  onProgress: ({ renderedFrames }) => { if (renderedFrames - last >= 25) { last = renderedFrames; console.log(`shard ${k}: ${renderedFrames}/${b - a + 1} frames, ${((Date.now() - t0) / 1000).toFixed(0)} s`); } } });
console.log(`shard ${k}: frames ${a}-${b} in ${((Date.now() - t0) / 1000).toFixed(0)} s -> ${out}`);
