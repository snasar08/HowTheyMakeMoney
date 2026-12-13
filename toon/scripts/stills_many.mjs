// usage: node scripts/stills_many.mjs <compositionId> <jobsJsonFile> [scale]
// W63: many renders in ONE process. jobsJson = [{"prefix": ".../r_", "frames": [f, ...], "props": "<props file>"}, ...]. Bundles ONCE, starts the browser ONCE (puppeteerInstance reused by every still),
// selects the composition ONCE (the jobs differ in camera / composition props only, never in length), then renders every job's frames and writes <prefix>probe.json per job.
// Same stills / probes as stills.mjs (one job each), minus the per-call bundle + browser + composition start-up.
import fs from "node:fs";
import path from "node:path";
import { bundle } from "@remotion/bundler";
import { renderStill, selectComposition, openBrowser } from "@remotion/renderer";
import { acquire } from "./renderlock.mjs";
const release = await acquire();
const port = release.slot ? 41000 + release.slot * 10 : undefined;
const [id, jobsFile, scale = "0.5"] = process.argv.slice(2);
const jobs = JSON.parse(fs.readFileSync(jobsFile, "utf8"));
const browserExecutable = process.env.CHROME || undefined;
const chromiumOptions = { gl: process.env.GL || "swangle" };
const t00 = Date.now();
const serveUrl = await bundle({ entryPoint: path.resolve("src/index.ts"), publicDir: path.resolve("public") });
console.log("bundle", ((Date.now() - t00) / 1000).toFixed(1) + "s");
const puppeteerInstance = await openBrowser("chrome", { browserExecutable, chromiumOptions, forceDeviceScaleFactor: undefined });
const load = (j) => { const p = JSON.parse(fs.readFileSync(j.props, "utf8")); if (p.ah) p.ah.probe = true; return p; };
let composition = null;
for (const j of jobs) {
  const inputProps = load(j);
  const probes = {};
  const seen = new Set();
  const onBrowserLog = (l) => { if (l.text.startsWith("AHPROBE ")) { try { const o = JSON.parse(l.text.slice(8)); probes[o.f] = o; } catch (e) { /* ignore */ } return; } const t = l.text.slice(0, 500); if (/404|Clock|swiftshader/.test(t) || seen.has(t)) return; seen.add(t); if (l.type === "error") console.log(`[${l.type}]`, t); };
  try {
    if (!composition) composition = await selectComposition({ serveUrl, id, port, inputProps, browserExecutable, chromiumOptions, puppeteerInstance, timeoutInMilliseconds: 240000 });
  } catch (e) { console.log("FAILED composition", String(e).slice(0, 800)); continue; }
  fs.mkdirSync(path.dirname(j.prefix), { recursive: true });
  for (const f of j.frames) {
    const t0 = Date.now();
    try {
      await renderStill({ composition, serveUrl, frame: f, output: `${j.prefix}${f}.jpg`, imageFormat: "jpeg", jpegQuality: 88, scale: Number(scale),
        inputProps, puppeteerInstance, browserExecutable, chromiumOptions, port, timeoutInMilliseconds: 240000, onBrowserLog });
      console.log("still", f, ((Date.now() - t0) / 1000).toFixed(1) + "s");
    } catch (e) { console.log("FAILED", f, String(e).slice(0, 1500)); }
  }
  fs.writeFileSync(`${j.prefix}probe.json`, JSON.stringify(Object.values(probes).sort((a, b) => a.f - b.f), null, 1));
}
try { await puppeteerInstance.close({ silent: true }); } catch (e) { /* ignore */ }
release();
