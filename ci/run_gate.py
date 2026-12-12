"""Cloud / local gate job: reads ci/gate_job.json {"props": "...", "prefix": "gate_out/g_", "frames": "1,2,3" or "auto", "rounds": 1, "quick": false, "search": false}
and runs `pipeline.quality_gates.run_loop` on that props file, then tiles the stills into <prefix>sheet.jpg (170x302, 8 per row).
Stills only: no voice / TTS (the props carry the shot timings), no upload, no posting, no secrets.
Exit code is always 0 when the job RAN (the verdict is in <prefix>gates.json); 2 only when the job file is bad.
Several reels (Dec 10, parallel cloud gates): {"reels": [{"name": "a", "props": "...", "frames": "auto", ...}, ...], "prefix": "gate_out/g_", "frames": "auto", "rounds": 1, "quick": false}
  top-level keys are the defaults of every reel; a reel may override props / prefix / frames / rounds / quick; "name" defaults to the props file name. The single-reel format above is one reel.
Job time + plan + search (Dec 11, BUILD, ported from LIVE / WORLD): {"budget_min": 32, "plan": true, "search": true}
  AUTOMATIC CALIBRATION (Dec 12, B21): a reel with a "script" whose brand room (room_fit.json) or insert product (insert_fit.json) was never measured is measured first (pipeline/calibrate_auto.py, same renderer), then planned again with the tables;
    the tables go to <prefix>room_fit.json / <prefix>insert_fit.json / <prefix>calib.json (job output: commit them to the branch). A phase that does not fit the clock is skipped and the reel fails `uncalibrated` as before. "calibrate": false turns it off. The rule is never relaxed.
  "script": "content/scripts/NNN-x.json" on a reel: the job PLANS the reel itself with the CURRENT planner (toon.make_plan + ah_shots(search=False), the way the local gate does) and writes the props to the reel's "props" path before anything else;
    the committed props file is then only the fallback when the planner raises. "plan": the BUILD plan rules (quality_gates.check_hero_acts + check_calibration: no render needed) run on the props BEFORE any render and are written to <prefix>plan.json
    ([plan] lines); the gate's run_loop applies the same rules to the verdict. Props are written with SHOT_SEARCH=0 (no render at plan time).
  "search": the plan-time render search (shot_search.run_build) runs first under the budget: it stops when its next chunk of candidates plus the confirm render would pass the budget (the worst shots are served first, the best plan so far stays),
  RENDER_SLOTS (set by the workflow, 3) = parallel stills.mjs processes for the search AND the confirm render. Writes <prefix>search.json and <prefix>props_searched.json; the log prints [budget] lines with the time each phase took.
  "plan_pix" (default true; false turns it off): the PLAN CHECK before the full render (Dec 11, B5, ported from LIVE L12): shot_search.px_check draws both gate frames + the probe of every shot IN ITS OWN SLOT, tiny (108x192, one browser page per chunk: pipeline/plan_pix.py),
    runs the gate's own repeated_shot / same_framing / same_zone on them and repairs a failing shot from the previews' verdict; the pair table + repairs go to <prefix>plan.json ("px_pairs", "px_fails", "px_repaired", "px_stats"). The same previews prescreen the search's candidates.
  A reel whose stills are missing or whose probe is empty FAILS (rule render_failed), it never passes as "0 fails".
usage: python ci/run_gate.py [ci/gate_job.json] [--reel N]    run reel N (default 0)
       python ci/run_gate.py [ci/gate_job.json] --matrix      print the GitHub Actions matrix {"include": [{"idx": 0, "name": "..."}, ...]}
       python ci/run_gate.py [ci/gate_job.json] --prefix N    print reel N's prefix"""
import json
import os
import re
import sys
import time
from pathlib import Path

T0 = time.time()      # the job's clock: "budget_min" (default 32) is the wall time of THIS script; the runner's setup and the collect step take ~6 more, so a job stays under 40 min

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
        def plan_it(why: str) -> None:
            try:
                from pipeline import toon
                d = json.loads(Path(job["script"]).read_text(encoding="utf-8"))
                pl = toon.make_plan(d)
                sh = toon.ah_shots(pl, search=False)
                Path(props).parent.mkdir(parents=True, exist_ok=True)
                Path(props).write_text(json.dumps({"plan": pl, "ah": {"shots": sh}}), encoding="utf-8")
                print(f"[plan] {job['script']}: {why} with the current planner ({len(sh)} shots)", flush=True)
            except Exception as e:  # noqa: BLE001
                print(f"[plan] planner failed ({type(e).__name__}: {e}); the committed props stay", flush=True)
        if job.get("script"):      # plan with the current planner (search-free: the search below is the render search step)
            plan_it("planned")
        assert Path(props).is_file(), f"props file not found: {props}"
        props, prefix = str(Path(props).resolve()), str(Path(prefix).resolve()) + ("/" if prefix.endswith("/") else "")      # stills.mjs runs in toon/: relative paths would not resolve
        shots = json.loads(Path(props).read_text(encoding="utf-8"))["ah"]["shots"]
    except Exception as e:  # noqa: BLE001
        print(f"bad job file {job_file}: {e}")
        return 2
    budget = float(job.get("budget_min") or os.environ.get("GATE_BUDGET_MIN") or 32) * 60
    slots = max(1, int(os.environ.get("RENDER_SLOTS", "1") or 1))
    tick = lambda what: print(f"[budget] {what}: {time.time() - T0:.0f} s of {budget:.0f} s", flush=True)      # noqa: E731
    Path(prefix).parent.mkdir(parents=True, exist_ok=True)
    # Dec 12 (B16, cloud 48931319571: ikea230 was CANCELLED at the workflow's 60 min: plan check ended at 2832 s of 2520, the full render took 736 s more, the verify renders ~120 s): ONE clock. The confirm render (run_loop, serial, ~13 s a still on the runner) and the
    # verify renders are reserved BEFORE the plan stages spend anything: they stop at T0 + budget - gate_s; the verify step of run_loop gets the absolute QG_DEADLINE (T0 + budget) and only renders what still fits.
    try:
        n_gate = len(qg.parse_frames(",".join(str(f) for f in qg.auto_frames(shots)))) if job.get("frames", "auto") == "auto" else len(qg.parse_frames(str(job["frames"])))
    except Exception:  # noqa: BLE001
        n_gate = 48
    gate_s = float(job.get("gate_s_per_still", 13.0)) * n_gate + 30.0
    os.environ["QG_DEADLINE"] = f"{T0 + budget:.0f}"
    if job.get("script") and job.get("calibrate", True):      # Dec 12 (B21): a brand never measured (room_fit.json / insert_fit.json) is measured HERE, before planning (the `uncalibrated` rule is never skipped: it only passes once the tables exist); then the plan is made again with them
        try:
            from pipeline import calibrate_auto
            pj0 = json.loads(Path(props).read_text(encoding="utf-8"))
            rep = calibrate_auto.ensure(job["script"], pj0["ah"]["shots"], deadline=T0 + budget - 60 - gate_s - float(job.get("calib_reserve_s", 600)), out_prefix=prefix)
            print("[calibrate]", json.dumps({k: rep.get(k) for k in ("ran", "rooms", "inserts", "skipped", "seconds")}, default=str), flush=True)
            if rep.get("ran"):
                plan_it("planned again after the calibration")
                shots = json.loads(Path(props).read_text(encoding="utf-8"))["ah"]["shots"]
            tick("calibration done")
        except Exception as e:  # noqa: BLE001
            print(f"[calibrate] skipped: {type(e).__name__}: {e}", flush=True)
    plan_fails: list = []
    if job.get("plan"):      # the plan rules on the props' own plan + shots (no render): a fail is reported in <prefix>plan.json and stays in the verdict
        try:
            pj = json.loads(Path(props).read_text(encoding="utf-8"))
            plan_fails = list(qg.check_hero_acts(pj["ah"]["shots"], (pj.get("plan") or {}).get("scenes") or [])) + list(qg.check_calibration(pj["ah"]["shots"]))
        except Exception as e:  # noqa: BLE001
            print(f"[plan] skipped: {type(e).__name__}: {e}", flush=True)
        Path(f"{prefix}plan.json").write_text(json.dumps({"fails": plan_fails}, indent=1, default=str), encoding="utf-8")
        print(f"[plan] {len(plan_fails)} plan-rule fails", flush=True)
        tick("plan done")
    if job.get("search"):      # the plan-time render search (pipeline/shot_search.py) runs on the props first, exactly as the planner does at plan time; the searched props are kept as <prefix>props_searched.json
        from pipeline import shot_search as ss
        pj = json.loads(Path(props).read_text(encoding="utf-8"))
        sh0 = pj["ah"]["shots"]
        n_conf = len(qg.parse_frames(",".join(str(f) for f in qg.auto_frames(sh0)))) if job.get("frames", "auto") == "auto" else len(qg.parse_frames(str(job["frames"])))
        px_reserve = float(job.get("px_reserve_s", 420)) if job.get("plan_pix", True) and job.get("plan_pix_repair", True) else 0.0      # Dec 11 (B7): the search used the whole clock (cloud 48785860190: 1394 s of 1920) and the plan repair found ~300 s left: the repair has its own seconds
        rep = ss.run_build(sh0, pj["plan"], deadline=T0 + budget - 60 - px_reserve - gate_s, confirm_frames=0, slots=slots)      # 60 s left for the verdict, the sheet and the collect step
        Path(props).write_text(json.dumps(pj), encoding="utf-8")
        Path(f"{prefix}props_searched.json").write_text(json.dumps(pj), encoding="utf-8")
        Path(f"{prefix}search.json").write_text(json.dumps(rep, indent=1, default=str), encoding="utf-8")
        print("[shot_search]", json.dumps({k: v for k, v in rep.items() if k in ("changed", "unresolved", "failing", "renders", "cached", "failed", "seconds", "rounds", "skipped", "stopped", "per_still", "alts_changed")}, default=str), flush=True)
        shots = pj["ah"]["shots"]
        tick("search done")
    if job.get("plan_pix", True):      # Dec 11 (B5): the PLAN CHECK before the full render (pipeline/plan_pix.py): the gate's repeat rules on tiny in-slot previews of every shot, repaired by the previews when they fail
        try:
            from pipeline import shot_search as ss
            pj = json.loads(Path(props).read_text(encoding="utf-8"))
            n_conf = len(qg.parse_frames(",".join(str(f) for f in qg.auto_frames(pj["ah"]["shots"])))) if job.get("frames", "auto") == "auto" else len(qg.parse_frames(str(job["frames"])))
            px = ss.px_check(pj["ah"]["shots"], pj["plan"], deadline=T0 + budget - 60 - gate_s, confirm_frames=0, slots=slots, repair=bool(job.get("plan_pix_repair", True)), passes=int(job.get("plan_pix_passes", 3)))      # Dec 11 (B11): 3 repair passes (B10 ikea: pass 1 had "no time": the render search had used the clock)      # "plan_pix_repair": false = measure only (the validation runs: the gate then judges the plan the previews judged)
            if px.get("repaired"):
                Path(props).write_text(json.dumps(pj), encoding="utf-8")
                Path(f"{prefix}props_searched.json").write_text(json.dumps(pj), encoding="utf-8")
                shots = pj["ah"]["shots"]
            pp_path = Path(f"{prefix}plan.json")
            try:
                base = json.loads(pp_path.read_text(encoding="utf-8")) if pp_path.exists() else {}
            except ValueError:
                base = {}
            base.update({"px_pairs": px.get("px_pairs", []), "px_fails": px.get("fails", []), "px_repaired": px.get("repaired", []), "px_repair_log": px.get("repair_log", []), "px_stats": {k: px.get(k) for k in ("enabled", "before", "after", "seconds", "stats", "error", "reverted")}})
            pp_path.write_text(json.dumps(base, indent=1, default=str), encoding="utf-8")
        except Exception as e:  # noqa: BLE001
            print(f"[plan_pix] skipped: {type(e).__name__}: {e}", flush=True)
        tick("plan check done")
    frames = job.get("frames", "auto")
    if frames == "auto":      # two frames per shot (25% and 60%; the first of a card shot after its count-up settles: quality_gates.auto_frames), the same set the local gate runs use
        frames = ",".join(str(f) for f in qg.auto_frames(shots))
    if job.get("quick"):
        os.environ["QG_QUICK"] = "1"
    Path(prefix).parent.mkdir(parents=True, exist_ok=True)
    v = qg.run_loop(props, prefix, str(frames), rounds=int(job.get("rounds", 1)))
    tick("gate done")
    fl = qg.quick_frames(qg.parse_frames(frames), shots) if v.get("quick") else qg.parse_frames(frames)
    n = sheet(prefix, fl, f"{prefix}sheet.jpg")
    try:      # (WORLD run 48730037269: a renderer exception made every still fail, the probe was empty and the gate said 0 fails): a reel whose stills or probe are missing FAILS
        pr = json.loads(Path(f"{prefix}probe.json").read_text(encoding="utf-8"))
    except Exception:
        pr = None
    extra = ([{"rule": "render_failed", "shot": -1, "stills": n, "expected": len(fl), "probe": len(pr or [])}] if (n < len(fl) or not pr) else [])      # (the plan rules are already in run_loop's verdict)
    if extra:
        v["ok"] = False
        v["fails"] = extra + list(v.get("fails") or [])
        gp = Path(f"{prefix}gates.json")
        if gp.exists():
            try:
                g = json.loads(gp.read_text(encoding="utf-8"))
                if isinstance(g, dict):
                    g["ok"] = False
                    g["fails"] = v["fails"]
                    gp.write_text(json.dumps(g, indent=1, default=str), encoding="utf-8")
            except Exception:
                pass
        if n < len(fl) or not pr:
            print(f"[gate] render_failed: {n}/{len(fl)} stills, probe {len(pr or [])}", flush=True)
    print(json.dumps({"ok": v["ok"], "quick": v.get("quick"), "stills": n, "fails": v["fails"][:30], "summary": v["summary"]}, indent=1, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())
