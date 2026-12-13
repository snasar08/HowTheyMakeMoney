// Round 2 (Dec 2): one Remotion bundle / render start at a time (parallel starts clashed on ports and lost stills).
// acquire(name) waits for the lock dir, steals it when its owner pid is gone (or it is older than maxAge ms); release() is also called on exit.
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
// Dec 9: COUNTING lock (measured on Nintendo stills, 16 GB PC: 1 / 2 / 3 sets at once = 58 / 60 / 65 s wall, RAM peak 77 / 82 / 91 %). RENDER_SLOTS=N (default 1 = the old one-at-a-time behaviour) lets N renders run at once. Slot 0 keeps the old dir name, so an older copy of this
// file (other worktrees) still excludes / is excluded by slot 0; each slot is stolen on its own when its owner pid is gone or it is older than maxAge.
export const acquire = async (name = "toon-render", maxAge = 40 * 60 * 1000) => {
  const slots = Math.max(1, Math.min(8, Number(process.env.RENDER_SLOTS) || 1));
  let dir = "", slot = 0;
  for (let i = 0; !dir; i++) {
    for (let k = 0; k < slots && !dir; k++) {
      if (k && (1 - os.freemem() / os.totalmem()) * 100 > (Number(process.env.RENDER_RAM_MAX) || 80)) break;      // an extra slot only while RAM use is under RENDER_RAM_MAX % (default 80)
      const d = path.join(os.tmpdir(), name + (k ? "." + k : "") + ".lock");
      try { fs.mkdirSync(d); fs.writeFileSync(path.join(d, "pid"), String(process.pid)); dir = d; slot = k; break; }
      catch {
        let stale = false;
        try {
          const pid = Number(fs.readFileSync(path.join(d, "pid"), "utf8"));
          let alive = true; try { process.kill(pid, 0); } catch { alive = false; }
          stale = !alive || Date.now() - fs.statSync(d).mtimeMs > maxAge;
        } catch { stale = Date.now() - (fs.existsSync(d) ? fs.statSync(d).mtimeMs : 0) > 15000; }
        if (stale) { try { fs.rmSync(d, { recursive: true, force: true }); } catch {} k--; }
      }
    }
    if (!dir) { if (i % 20 === 0) console.log("waiting for a render slot ..."); await sleep(1500); }
  }
  let done = false;
  const release = () => { if (done) return; done = true; try { fs.rmSync(dir, { recursive: true, force: true }); } catch {} };
  process.on("exit", release); process.on("SIGINT", () => { release(); process.exit(130); }); process.on("SIGTERM", () => { release(); process.exit(143); });
  release.slot = slot;      // slot 0 = the default; stills.mjs gives slots > 0 their own Remotion port (two renders choosing the same port lost stills)
  return release;
};
