// usage (in toon/): node scripts/campath.mjs <props.json> <out.json>   -> per-frame camera path of a WORLD reel (scripts/campath.ts), see pipeline/camera_path.py
import { spawnSync } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
const [props, out, frames, flags] = process.argv.slice(2);
const tmp = fs.mkdtempSync(path.join(os.tmpdir(), "campath-")), bundle = path.join(tmp, "campath.mjs");
const bins = [path.resolve("node_modules/.bin/esbuild"), path.resolve("node_modules/@esbuild/../.bin/esbuild")];
const bin = bins.find((b) => fs.existsSync(b)) ?? "esbuild";
const args = ["scripts/campath.ts", "--bundle", "--platform=node", "--format=esm", `--outfile=${bundle}`, "--log-level=error", "--loader:.png=dataurl", "--loader:.jpg=dataurl", "--loader:.glb=dataurl"];
let r = spawnSync(bin, args, { stdio: "inherit", shell: process.platform === "win32" });
if (r.status !== 0) { console.error("campath: esbuild failed"); process.exit(1); }
r = spawnSync(process.execPath, [bundle, path.resolve(props), path.resolve(out), ...(frames ? [frames] : []), ...(flags ? [flags] : [])], { stdio: "inherit", cwd: path.resolve("."), env: { ...process.env, NODE_PATH: path.resolve("node_modules") } });
fs.rmSync(tmp, { recursive: true, force: true });
process.exit(r.status ?? 1);
