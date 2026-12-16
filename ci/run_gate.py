"""Cloud / local gate job: reads ci/gate_job.json {"props": "...", "prefix": "gate_out/g_", "frames": "1,2,3" or "auto", "rounds": 1, "quick": false, "search": false, "plan": false}
and runs `pipeline.quality_gates.run_loop` on that props file, then tiles the stills into <prefix>sheet.jpg (170x302, 8 per row).
Stills only: no voice / TTS (the props carry the shot timings), no upload, no posting, no secrets.
Exit code is always 0 when the job RAN (the verdict is in <prefix>gates.json); 2 only when the job file is bad.
Several reels (Dec 10, parallel cloud gates): {"reels": [{"name": "a", "props": "...", "frames": "auto", ...}, ...], "prefix": "gate_out/g_", "frames": "auto", "rounds": 1, "quick": false}
  top-level keys are the defaults of every reel; a reel may override props / prefix / frames / rounds / quick; "name" defaults to the props file name. The single-reel format above is one reel.
Job time (Dec 10): {"budget_min": 32, "confirm": "reuse" | "full"} - the plan-time framing gets at most 50% of the budget (was 30%: redbull parts out_of_time), the shot search stops (keeping its best plan so far) when its next render plus the confirm would pass the budget, the confirm render redoes only the gate
  frames whose line changed after the search rendered them ("full" renders them all); RENDER_SLOTS (set by the workflow) = parallel stills.mjs processes. The log prints [budget] lines with the time each phase took.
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


def _hard_stop(prefix: str, shots: list, why: str) -> None:
    """Dec 12 (w40, cloud 48987686209: crayola was CANCELLED at the workflow's 60 min and left NO verdict): the job's hard clock. Called from a timer thread when the job is still running at hard_min; it writes an honest FAILING verdict
    (rule out_of_time, never a pass) + the sheet of the stills that exist, kills the render children and ends the process with exit 0, so the collect step always has g_gates.json / g_sheet.jpg to publish. Every reel gets a verdict."""
    try:
        try:
            fl = [f for f in qg.auto_frames(shots)]
        except Exception:  # noqa: BLE001
            fl = []
        n = sheet(prefix, fl, f"{prefix}sheet.jpg") if fl else 0
        v = {"ok": False, "round": 0, "quick": False, "fails": [{"rule": "out_of_time", "why": why, "stills": n, "expected": len(fl)}], "summary": {"out_of_time": 1}}
        Path(f"{prefix}gates.json").write_text(json.dumps(v, indent=1, default=str), encoding="utf-8")
        print(f"[budget] HARD STOP: {why}; verdict out_of_time written ({n}/{len(fl)} stills)", flush=True)
    except Exception as e:  # noqa: BLE001
        print(f"[budget] hard stop failed: {type(e).__name__}: {e}", flush=True)
    try:
        if os.name != "nt":
            import subprocess
            subprocess.run(["pkill", "-9", "-P", str(os.getpid())], timeout=20, check=False)
    except Exception:  # noqa: BLE001
        pass
    sys.stdout.flush()
    os._exit(0)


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
    return {"include": [{"idx": i, "name": d["name"], "voice": str(d.get("voice") or "")} for i, d in enumerate(reels(job))]}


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
        pj0 = json.loads(Path(props).read_text(encoding="utf-8"))
        shots = pj0["ah"]["shots"]
        try:      # Dec 11: props cut by an older WORLD planner (a judged gate frame out of reach) are re-cut with the current one before anything is gated
            from pipeline import world_format as _wf
            if _wf.recut(pj0):
                Path(props).write_text(json.dumps(pj0), encoding="utf-8")
                shots = pj0["ah"]["shots"]
                print(f"[recut] {props}: cuts re-derived by the current planner ({len(shots)} shots)", flush=True)
        except Exception as e:  # noqa: BLE001
            print(f"[recut] skipped: {type(e).__name__}: {e}", flush=True)
    except Exception as e:  # noqa: BLE001
        print(f"bad job file {job_file}: {e}")
        return 2
    budget = float(job.get("budget_min") or os.environ.get("GATE_BUDGET_MIN") or 32) * 60
    try:      # Dec 13 w57 (jellybelly w56 run 49104356192: 819 frames, plan 879 s + search cut at the 2640 s deadline before round 5, 42 min against 11 for the 3-5 shorter reels): the plan and the search work per frame, so a reel longer than the 700-frame reference gets its share of the job clock in proportion (same clock: the job's 60 min, setup and collect keep their 6 min -> at most 46 min)
        nfr = sum(int(sh.get("n") or 0) for sh in shots)
        budget = min(budget * max(1.0, nfr / 700.0), 96 * 60.0) if budget < 96 * 60.0 else budget
    except Exception:  # noqa: BLE001
        pass
    slots = max(1, int(os.environ.get("RENDER_SLOTS", "1") or 1))
    tick = lambda what: print(f"[budget] {what}: {time.time() - T0:.0f} s of {budget:.0f} s", flush=True)      # noqa: E731
    hard = float(job.get("hard_min") or os.environ.get("GATE_HARD_MIN") or 0) * 60 or budget + 360.0      # the workflow gives the job 60 min, its setup (checkout, npm, apt, browser) ~5 and the collect step ~1: the script's hard end is hard_min (default budget + 6 min, never past 52 min)
    hard = min(max(hard, budget + 360.0), 135 * 60.0)      # Dec 15 (postfix 49570042882: bigmac + maersk were killed by the workflow's 115 min before this clock fired, no verdict): the workflow gives the job 200 min (voice step <= 25, setup 6, collect 2)
    import threading
    Path(prefix).parent.mkdir(parents=True, exist_ok=True)
    _t = threading.Timer(max(1.0, T0 + hard - time.time()), _hard_stop, args=(prefix, shots, f"still running at {hard:.0f} s (budget {budget:.0f} s)"))
    _t.daemon = True
    _t.start()
    reuse = None
    if job.get("plan"):      # Dec 10 (WORLD): the plan-time framing (world_plan.solve: measuring runs of the real camera, ~7 tiny renders) runs in the job, for props written with WORLD_PLAN=0 (no local render needed)
        from pipeline import world_plan as wpl
        pj = json.loads(Path(props).read_text(encoding="utf-8"))
        if wpl.available():
            r0 = wpl.solve(pj, deadline=T0 + min(budget * 0.50, 1560.0))      # measuring runs stop at half of the budget, at most 1400 s (Dec 11 w20 from HANDS H10: w19 run 48843209857 ended the plan at 963-986 s = the 32 min budget's half with redbull part 4 / mms parts 7, 8, 11, 12 out_of_time or unsolved, and the search then ran out of time (deadline in round 2) with repeats left; budget_min 44 gives the plan 1320 s and the search ~1260 s) (Dec 11 w10, cloud 48762743109: redbull stopped at 30% = 591 s with parts 10 / 13 / 15 never measured (out_of_time, tried 0 = the face_covered 3 + similar_shot 1 fails) while the shot search then used 800 s and accepted nothing in all three reels; a plan that settles sooner stops sooner): the part it has not solved is left to the shot search / the gate
            Path(props).write_text(json.dumps(pj), encoding="utf-8")
            Path(prefix).parent.mkdir(parents=True, exist_ok=True)
            Path(f"{prefix}world_plan.json").write_text(json.dumps(r0, indent=1, default=str), encoding="utf-8")
            print("[world_plan]", json.dumps({k: r0.get(k) for k in ("ok", "runs", "unsolvable", "phase")}, default=str), flush=True)
        else:
            print("[world_plan] not available in this job (no node_modules): plan skipped", flush=True)
        shots = pj["ah"]["shots"]
        tick("plan done")
    if job.get("search"):      # Dec 10 (WORLD): the plan-time render search (pipeline/shot_search.py) runs on the props first, exactly as the planner does at plan time; the searched props are kept as <prefix>props_searched.json
        from pipeline import shot_search as ss
        pj = json.loads(Path(props).read_text(encoding="utf-8"))
        Path(prefix).parent.mkdir(parents=True, exist_ok=True)
        if job.get("quick"):
            os.environ["QG_QUICK"] = "1"
        picks = None
        pk = job.get("picks") or f"ci/search_picks/{job['name']}.json"      # Dec 15: a reel's committed picks (keyed by line + place, so a retimed voice keeps them) warm-start its search by default
        if pk and Path(pk).exists():      # Dec 15: the accepted picks of an earlier run of this reel = the search's warm start
            picks = json.loads(Path(pk).read_text(encoding="utf-8"))
        rep = ss.run_world(pj, picks=picks, cache_dir=Path(prefix).parent / "search_cache", deadline=T0 + budget - 60)      # 60 s left for the verdict, the sheet and the collect step
        reuse = rep.pop("_reuse", None) if job.get("confirm", "reuse") != "full" else None
        rep.pop("_reuse", None)
        Path(props).write_text(json.dumps(pj), encoding="utf-8")
        Path(f"{prefix}props_searched.json").write_text(json.dumps(pj), encoding="utf-8")
        Path(f"{prefix}search.json").write_text(json.dumps(rep, indent=1, default=str), encoding="utf-8")
        if rep.get("picks") is not None and "skipped" not in rep:      # Dec 15: the best plan's choices, collected with the results: copy <prefix>search_picks.json to ci/search_picks/<reel>.json and the next gate warm-starts from it
            Path(f"{prefix}search_picks.json").write_text(json.dumps(rep["picks"], indent=1), encoding="utf-8")
        print("[shot_search]", json.dumps({k: v for k, v in rep.items() if k in ("baseline", "final", "accepted", "unresolved", "why", "renders", "cached", "failed", "seconds", "rounds", "skipped", "stopped", "per_still")}, default=str), flush=True)
        shots = pj["ah"]["shots"]
        tick("search done")
    frames = job.get("frames", "auto")
    if frames == "auto":      # two frames per shot (25% and 60%), the same set the local gate runs use
        frames = ",".join(str(f) for f in qg.auto_frames(shots))      # qg.auto_frames: the same two frames the local loops, the planner and the shot search use
    if job.get("quick"):
        os.environ["QG_QUICK"] = "1"
    Path(prefix).parent.mkdir(parents=True, exist_ok=True)
    v = None
    if reuse and int(job.get("rounds", 0)) == 0:      # the search rendered the gate frames of this plan already: only the frames whose line changed afterwards are rendered again
        scale = f"{0.4 * qg.QUICK_SCALE_FACTOR:g}" if qg.quick_on() else "0.4"
        fl0 = qg.quick_frames(qg.parse_frames(str(frames)), shots) if qg.quick_on() else qg.parse_frames(str(frames))
        v = ss.confirm_reuse(props, prefix, fl0, reuse, scale, slots=slots)
        if v:
            print(f"[shot_search] confirm: {v.get('reused')} stills reused, {v.get('rendered')} rendered", flush=True)
    if v is None:
        v = qg.run_loop(props, prefix, str(frames), rounds=int(job.get("rounds", 1)))
    tick("gate done")
    try:      # Dec 13: save the FINAL props these stills were rendered from (+ script hash): the post path renders exactly this plan (pipeline/gate_plan.py)
        from pipeline import gate_plan as _gp
        print("[gate_plan] saved", json.dumps({k: v for k, v in _gp.write_meta(props, prefix).items() if k != "timing"}), flush=True)
    except Exception as e:  # noqa: BLE001
        print(f"[gate_plan] NOT saved: {type(e).__name__}: {e}", flush=True)
    fl = qg.quick_frames(qg.parse_frames(frames), shots) if v.get("quick") else qg.parse_frames(frames)
    n = sheet(prefix, fl, f"{prefix}sheet.jpg")
    try:      # Dec 11 (WORLD run 48730037269: worldpic.ts threw "detail is not defined", every still failed, the probe was empty and the gate said 0 fails): a reel whose stills or probe are missing FAILS
        pr = json.loads(Path(f"{prefix}probe.json").read_text(encoding="utf-8"))
    except Exception:
        pr = None
    if n < len(fl) or not pr:
        v["ok"] = False
        v["fails"] = [{"rule": "render_failed", "stills": n, "expected": len(fl), "probe": len(pr or [])}] + list(v.get("fails") or [])
        gp = Path(f"{prefix}gates.json")
        if gp.exists():
            try:
                g = json.loads(gp.read_text(encoding="utf-8"))
                if isinstance(g, dict):
                    g["ok"] = False; g["fails"] = v["fails"]
                    gp.write_text(json.dumps(g, indent=1, default=str), encoding="utf-8")
            except Exception:
                pass
        print(f"[gate] render_failed: {n}/{len(fl)} stills, probe {len(pr or [])}", flush=True)
    try:      # Dec 13 (Sam: no Short may look like another Short): BLOCKING like_other_short = this reel against the last N reels of the committed ledger (content/look_ledger.json); <prefix>look.json = its fingerprint, which ci/look_check.py (the workflow's `look` job) judges against the OTHER reels of this job
        from pipeline import look_ledger as ll
        fp, lk = ll.check_reel(props, prefix, fl, job["name"], str(job.get("style") or "world"))
        if lk:
            v["ok"] = False
            v["fails"] = list(v.get("fails") or []) + lk
            v.setdefault("summary", {})["like_other_short"] = len(lk)
            gp = Path(f"{prefix}gates.json")
            g = json.loads(gp.read_text(encoding="utf-8")) if gp.exists() else {}
            if isinstance(g, dict):
                g["ok"] = False; g["fails"] = v["fails"]; g.setdefault("summary", {})["like_other_short"] = len(lk)
                gp.write_text(json.dumps(g, indent=1, default=str), encoding="utf-8")
        print(f"[look] {job['name']}: {len(lk)} like_other_short vs the ledger", flush=True)
    except Exception as e:  # noqa: BLE001
        print(f"[look] skipped: {type(e).__name__}: {e}", flush=True)
    try:      # Dec 15 (practice post 49541667209: one-breath + guard_frames held a reel this gate passed): the post-time audio + timeline checks of the gated voice (pipeline/post_checks.py, run in the voice step), blocking
        from pipeline import post_checks as pc
        added = pc.merge(prefix, job, v)
        print(f"[post_checks] {job['name']}: {len(added)} fail(s) {[x['rule'] for x in added]}", flush=True)
    except Exception as e:  # noqa: BLE001
        print(f"[post_checks] skipped: {type(e).__name__}: {e}", flush=True)
    try:      # Dec 15 (post 49671457290, billy 281: guard_frames 'short shot 13 frames' that no gated still shows): the camera of EVERY frame of a WORLD reel (no pixels), blocking
        from pipeline import camera_path as cp
        added = cp.merge(prefix, props, v)
        print(f"[camera_path] {job['name']}: {len(added)} fail(s) {[x['rule'] for x in added]}", flush=True)
    except Exception as e:  # noqa: BLE001
        print(f"[camera_path] skipped: {type(e).__name__}: {e}", flush=True)
    _t.cancel()
    print(json.dumps({"ok": v["ok"], "quick": v.get("quick"), "stills": n, "fails": v["fails"][:30], "summary": v["summary"]}, indent=1, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())
