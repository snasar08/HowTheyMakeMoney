"""Cloud / local gate job: reads ci/gate_job.json {"props": "...", "prefix": "gate_out/g_", "frames": "1,2,3" or "auto", "rounds": 1, "quick": false, "search": false}
and runs `pipeline.quality_gates.run_loop` on that props file, then tiles the stills into <prefix>sheet.jpg (170x302, 8 per row).
Stills only: no voice / TTS (the props carry the shot timings), no upload, no posting, no secrets.
Exit code is always 0 when the job RAN (the verdict is in <prefix>gates.json); 2 only when the job file is bad.
Several reels (Dec 10, parallel cloud gates): {"reels": [{"name": "a", "props": "...", "frames": "auto", ...}, ...], "prefix": "gate_out/g_", "frames": "auto", "rounds": 1, "quick": false}
  top-level keys are the defaults of every reel; a reel may override props / prefix / frames / rounds / quick; "name" defaults to the props file name. The single-reel format above is one reel.
Dec 12 (L32): {"calibrate": false} turns the automatic act_motion calibration of a reel's unmeasured hero acts off (default on; pipeline/act_motion.ensure, 30% of the job budget at most).
Dec 11 (L25): {"scan_fix": false} turns the exact act-time scan + repair (pipeline/scan_fix.py) off (default on).
Job time (Dec 11, LIVE): {"plan_pix": false} turns the plan-time pixel check off (default on: pipeline/shot_search.px_check -> <prefix>plan.json). {"budget_min": 32} - the render search (run_live) stops when its next chunk of candidates plus the confirm render would pass the budget (the worst shots are served first, the best plan so far stays), RENDER_SLOTS (set by the workflow, 3) = parallel
  stills.mjs processes for the search AND the confirm render. The log prints [budget] lines with the time each phase took.
usage: python ci/run_gate.py [ci/gate_job.json] [--reel N]    run reel N (default 0)
       python ci/run_gate.py [ci/gate_job.json] --matrix      print the GitHub Actions matrix {"include": [{"idx": 0, "name": "..."}, ...]}
       python ci/run_gate.py [ci/gate_job.json] --prefix N    print reel N's prefix"""
import json
import os
import re
import sys
import time
from pathlib import Path

T0 = time.time()      # the job's clock: "budget_min" (default 32) is the wall time of THIS script; the runner's setup (checkout, npm cache, apt, browser) and the collect step take ~6 more, so a job stays under 40 min

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from pipeline import quality_gates as qg  # noqa: E402


def sheet(prefix: str, frames: list[int], out: str) -> int:
    from PIL import Image
    got = [f for f in frames if Path(f"{prefix}{f}.jpg").exists()]
    if not got:
        return 0
    w, h = 170, 302
    rows = (len(got) + 7) // 8
    sh = Image.new("RGB", (w * 8, h * rows), (20, 20, 20))
    for i, f in enumerate(got):
        sh.paste(Image.open(f"{prefix}{f}.jpg").convert("RGB").resize((w, h)), ((i % 8) * w, (i // 8) * h))
    sh.save(out, quality=88)
    return len(got)


def reels(job: dict) -> list[dict]:
    """every reel of a job file as a flat job dict (defaults from the top level); the single-reel format gives one"""
    base = {k: v for k, v in job.items() if k != "reels"}
    out = []
    for r in job.get("reels") or [{}]:
        d = {**base, **r}
        nm = str(d.get("name") or Path(str(d.get("props", "reel"))).stem)
        d["name"] = re.sub(r"[^A-Za-z0-9_.-]+", "-", nm).strip("-") or "reel"
        out.append(d)
    names = [d["name"] for d in out]
    if len(set(names)) != len(names):
        raise ValueError(f"reel names must be unique: {names}")
    return out


def matrix(job: dict) -> dict:
    return {"include": [{"idx": i, "name": d["name"]} for i, d in enumerate(reels(job))]}


def main() -> int:
    args = [a for a in sys.argv[1:] if not a.startswith("--") and not a.isdigit()]
    job_file = args[0] if args else "ci/gate_job.json"
    num = next((int(a) for a in sys.argv[1:] if a.isdigit()), 0)
    try:
        job = json.loads(Path(job_file).read_text(encoding="utf-8"))
        rl = reels(job)
        if "--matrix" in sys.argv:
            print(json.dumps(matrix(job), separators=(",", ":")))
            return 0
        job = rl[num]
        if "--prefix" in sys.argv:
            print(job["prefix"])
            return 0
        props, prefix = job["props"], job["prefix"]
        assert Path(props).is_file(), f"props file not found: {props}"
        props, prefix = str(Path(props).resolve()), str(Path(prefix).resolve()) + ("/" if prefix.endswith("/") else "")      # stills.mjs runs in toon/: relative paths would not resolve
        shots = json.loads(Path(props).read_text(encoding="utf-8"))["ah"]["shots"]
    except Exception as e:  # noqa: BLE001
        print(f"bad job file {job_file}: {e}")
        return 2
    budget = float(job.get("budget_min") or os.environ.get("GATE_BUDGET_MIN") or 32) * 60
    slots = max(1, int(os.environ.get("RENDER_SLOTS", "1") or 1))
    hard = float(job.get("hard_min") or os.environ.get("GATE_HARD_MIN") or 49) * 60      # Dec 12 (L33, run 48982310001: osaka CANCELLED at the runner's 60 min limit, no verdict): the gate loop (rounds + verify renders) must be DONE this many minutes after the job started (runner setup ~5 + collect ~1 more)
    os.environ["QG_DEADLINE"] = str(T0 + hard)
    tick = lambda what: print(f"[budget] {what}: {time.time() - T0:.0f} s of {budget:.0f} s", flush=True)      # noqa: E731
    Path(prefix).parent.mkdir(parents=True, exist_ok=True)
    if job.get("calibrate", True):      # Dec 12 (L32, ported from BUILD B21 calibrate_auto): the hero acts of this reel that act_motion never measured are measured FIRST, with the same renderer (the tables are the job output <prefix>act_motion*.json), so the planner never plans a new person's acts blind
        try:
            from pipeline import act_motion as am
            rep = am.ensure(props, deadline=T0 + budget * 0.2, out_prefix=prefix)
            print("[act_motion]", json.dumps(rep), flush=True)
        except Exception as e:  # noqa: BLE001
            print(f"[act_motion] ensure skipped: {type(e).__name__}: {e}", flush=True)
        tick("act calibration done")
    if job.get("search"):      # Dec 10 (LIVE IT): the plan-time render search (pipeline/shot_search.py) runs on the props first, exactly as the planner does at plan time; the searched props are kept as <prefix>props_searched.json
        from pipeline import shot_search as ss
        pj = json.loads(Path(props).read_text(encoding="utf-8"))
        sh0 = pj["ah"]["shots"]
        n_conf = len(qg.parse_frames(",".join(str(s["a"] + int(s["n"] * k)) for s in sh0 for k in (0.25, 0.6)))) if job.get("frames", "auto") == "auto" else len(qg.parse_frames(str(job["frames"])))
        rep = ss.run_live(sh0, pj["plan"], deadline=T0 + min(budget - 60, budget * float(job.get("search_share") or 0.45)), confirm_frames=n_conf, slots=slots)      # 60 s left for the verdict, the sheet and the collect step
        Path(props).write_text(json.dumps(pj), encoding="utf-8")
        Path(f"{prefix}props_searched.json").write_text(json.dumps(pj), encoding="utf-8")
        print("[shot_search]", json.dumps({k: v for k, v in rep.items() if k in ("changed", "unresolved", "failing", "reverted", "renders", "cached", "failed", "seconds", "rounds", "skipped", "stopped", "per_still")}), flush=True)
        shots = pj["ah"]["shots"]
        tick("search done")
    if job.get("plan_pix", True):      # Dec 11 (L12): the PLAN CHECK before the full render: the gate's repeated_shot on tiny in-slot previews of every shot (pipeline/plan_pix.py), repaired by the previews when it fails; the pair table goes to <prefix>plan.json
        from pipeline import shot_search as ss
        pj = json.loads(Path(props).read_text(encoding="utf-8"))
        n_conf = len(qg.parse_frames(",".join(str(s["a"] + int(s["n"] * k)) for s in pj["ah"]["shots"] for k in (0.25, 0.6)))) if job.get("frames", "auto") == "auto" else len(qg.parse_frames(str(job["frames"])))
        px = ss.px_check(pj["ah"]["shots"], pj["plan"], deadline=T0 + min(budget - 60, budget * float(job.get("px_share") or 0.55)), confirm_frames=0, slots=slots)      # Dec 12 (L35): the plan-time repair gets up to 55% of the clock (the scan fix, the gate round and the verify renders keep the rest)
        if px.get("repaired"):
            Path(props).write_text(json.dumps(pj), encoding="utf-8")
            Path(f"{prefix}props_searched.json").write_text(json.dumps(pj), encoding="utf-8")
            shots = pj["ah"]["shots"]
        Path(f"{prefix}plan.json").write_text(json.dumps(px, indent=1, default=str), encoding="utf-8")
        tick("plan check done")
    if job.get("scan_fix", True) and time.time() - T0 < budget - 420:      # Dec 11 (L25): the EXACT act-time scan of every hero cut in its own camera (pipeline/scan_fix.py): the take starts where both gate frames are clean (idle / insert product rules), a cut with no clean start takes another camera; never fatal
        try:
            from pipeline import scan_fix as sf
            pj = json.loads(Path(props).read_text(encoding="utf-8"))
            import tempfile
            rep = sf.repair(pj, work=Path(tempfile.mkdtemp(prefix="scan_fix_")))
            Path(props).write_text(json.dumps(pj), encoding="utf-8")
            Path(f"{prefix}props_searched.json").write_text(json.dumps(pj), encoding="utf-8")
            Path(f"{prefix}scan_fix.json").write_text(json.dumps(rep, indent=1), encoding="utf-8")
            shots = pj["ah"]["shots"]
        except Exception as e:  # noqa: BLE001
            print(f"[scan_fix] skipped: {type(e).__name__}: {e}", flush=True)
        tick("scan fix done")
    frames = job.get("frames", "auto")
    if frames == "auto":      # two frames per shot (25% and 60%), the same set the local gate runs use
        frames = ",".join(str(s["a"] + int(s["n"] * k)) for s in shots for k in (0.25, 0.6))
    if job.get("quick"):
        os.environ["QG_QUICK"] = "1"
    Path(prefix).parent.mkdir(parents=True, exist_ok=True)
    v = qg.run_loop(props, prefix, str(frames), rounds=int(job.get("rounds", 1)))
    tick("gate done")
    fl = qg.quick_frames(qg.parse_frames(frames), shots) if v.get("quick") else qg.parse_frames(frames)
    n = sheet(prefix, fl, f"{prefix}sheet.jpg")
    print(json.dumps({"ok": v["ok"], "quick": v.get("quick"), "stills": n, "fails": v["fails"][:30], "summary": v["summary"]}, indent=1, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())
