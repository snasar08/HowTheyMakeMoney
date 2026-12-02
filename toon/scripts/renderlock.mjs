// Round 2 (Dec 2): one Remotion bundle / render start at a time (parallel starts clashed on ports and lost stills).
// acquire(name) waits for the lock dir, steals it when its owner pid is gone (or it is older than maxAge ms); release() is also called on exit.
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
export const acquire = async (name = "toon-render", maxAge = 40 * 60 * 1000) => {
  const dir = path.join(os.tmpdir(), name + ".lock");
  for (let i = 0; ; i++) {
    try { fs.mkdirSync(dir); fs.writeFileSync(path.join(dir, "pid"), String(process.pid)); break; }
    catch {
      let stale = false;
      try {
        const pid = Number(fs.readFileSync(path.join(dir, "pid"), "utf8"));
        let alive = true; try { process.kill(pid, 0); } catch { alive = false; }
        stale = !alive || Date.now() - fs.statSync(dir).mtimeMs > maxAge;
      } catch { stale = Date.now() - (fs.existsSync(dir) ? fs.statSync(dir).mtimeMs : 0) > 15000; }
      if (stale) { try { fs.rmSync(dir, { recursive: true, force: true }); } catch {} continue; }
      if (i % 20 === 0) console.log("waiting for the render lock ...");
      await sleep(1500);
    }
  }
  let done = false;
  const release = () => { if (done) return; done = true; try { fs.rmSync(dir, { recursive: true, force: true }); } catch {} };
  process.on("exit", release); process.on("SIGINT", () => { release(); process.exit(130); }); process.on("SIGTERM", () => { release(); process.exit(143); });
  return release;
};
