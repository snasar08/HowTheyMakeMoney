"""Cloud / local gate job: reads ci/gate_job.json {"props": "...", "prefix": "gate_out/g_", "frames": "1,2,3" or "auto", "rounds": 1, "quick": false, "search": false}
and runs `pipeline.quality_gates.run_loop` on that props file, then tiles the stills into <prefix>sheet.jpg (170x302, 8 per row).
Stills only: no voice / TTS (the props carry the shot timings), no upload, no posting, no secrets.
Exit code is always 0 when the job RAN (the verdict is in <prefix>gates.json); 2 only when the job file is bad.
Several reels (Dec 10, parallel cloud gates): {"reels": [{"name": "a", "props": "...", "frames": "auto", ...}, ...], "prefix": "gate_out/g_", "frames": "auto", "rounds": 1, "quick": false}
  top-level keys are the defaults of every reel; a reel may override props / prefix / frames / rounds / quick; "name" defaults to the props file name. The single-reel format above is one reel.
Job time + plan + search (Dec 11, HANDS, ported from BUILD): {"budget_min": 32, "plan": true, "search": true}
  "script": "content/scripts/NNN-x.json" on a reel: the job PLANS the reel itself with the CURRENT hands planner (toon.make_plan + ah_shots(search=False): the hands planner incl. the mid cap and the hands_obj table) and writes the props to the reel's "props" path before anything else;
    the committed props file is then only the fallback when the planner raises. "plan": the plan checks (plan_check.run(script, "hands"): wrong_vessel / wrong_stock / mids_over_slots / no_hand_act / no_hand_model / unknown_object / planner_error ...)
    run BEFORE any render and are written to <prefix>plan.json ([plan] lines); every one is a BLOCKING fail of the reel (merged into <prefix>gates.json), the render still runs so the sheet shows the picture.
  "search": the plan-time render search (shot_search.run_hands) runs first under the budget: it stops when its next chunk of candidates plus the confirm render would pass the budget, the best plan so far stays.
  The gate's autofix rounds (rounds) run after it and stop before a round that would pass the budget. RENDER_SLOTS (set by the workflow, 3) = parallel stills.mjs processes of the search.
  Writes <prefix>search.json, <prefix>props_searched.json, <prefix>plan.json; the log prints [budget] lines with the time each phase took.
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
        plan_fails: list = []
        plan_notes: list = []
        if job.get("script"):      # plan with the current hands planner (search-free: the search below is the render step)
            try:
                from pipeline import toon
                d = json.loads(Path(job["script"]).read_text(encoding="utf-8"))
                pl = toon.make_plan(d)
                sh = toon.ah_shots(pl, search=False)
                Path(props).parent.mkdir(parents=True, exist_ok=True)
                Path(props).write_text(json.dumps({"plan": pl, "ah": {"shots": sh}}), encoding="utf-8")
                print(f"[plan] {job['script']}: planned with the current planner ({len(sh)} shots)", flush=True)
            except Exception as e:  # noqa: BLE001
                print(f"[plan] planner failed ({type(e).__name__}: {e}); the committed props stay", flush=True)
        if job.get("plan") and job.get("script"):      # the plan rules (no render): a missing piece / wrong vessel / wrong stock / mids over slots is a blocking fail of the reel
            try:
                from pipeline import plan_check
                res = plan_check.run(job["script"], "hands")
                plan_fails = [{"rule": m.get("kind"), "shot": -1, "frame": -1, "detail": f"{m.get('name')} ({m.get('where', '')}) {m.get('why', '')}".strip()} for m in res.get("missing") or []]
                from pipeline import hands      # the planner's own plan lint on the props' shots (wrong_vessel, wrong_stock, repeated pictures, camera rules)
                pj0 = json.loads(Path(props).read_text(encoding="utf-8"))
                for p in hands.hands_problems(pj0["ah"]["shots"]):      # wrong_* (the recipe's own vessel / stock) block; cadence notes (the mid cap turns excess mids into inserts, so a sentence may end on a close-up) are advisory, kept in plan.json
                    m = re.search(r"(wrong_\w+)", p)
                    if m:
                        plan_fails.append({"rule": m.group(1), "shot": int(re.match(r"shot (\d+)", p).group(1)) if re.match(r"shot (\d+)", p) else -1, "frame": -1, "detail": p})
                    else:
                        plan_notes.append(p)
            except Exception as e:  # noqa: BLE001
                plan_fails = [{"rule": "plan_check_error", "shot": -1, "frame": -1, "detail": f"{type(e).__name__}: {e}"}]
            print(f"[plan] {len(plan_fails)} plan-rule fails " + " ".join(sorted({str(f['rule']) for f in plan_fails})), flush=True)
        assert Path(props).is_file(), f"props file not found: {props}"
        props, prefix = str(Path(props).resolve()), str(Path(prefix).resolve()) + ("/" if prefix.endswith("/") else "")      # stills.mjs runs in toon/: relative paths would not resolve
        shots = json.loads(Path(props).read_text(encoding="utf-8"))["ah"]["shots"]
    except Exception as e:  # noqa: BLE001
        print(f"bad job file {job_file}: {e}")
        return 2
    bm = job.get("budget_min") or os.environ.get("GATE_BUDGET_MIN") or 32
    if job.get("budget_scale"):      # Dec 12 (H22, paperplane226: 30 shots, plan_pix 802 s + search 1190 s, the autofix round needing 823 s never ran under budget_min 50): budget_min is the FLOOR, the wall time grows with the shot count (plan_pix ~11 s + search ~13 s + confirm ~13 s a shot: 28 + 0.75 min a shot), capped at 53 min (the workflow's job limit is 60: setup + collect ~6 min)
        bm = min(53.0, max(float(bm), 28.0 + 0.75 * len(shots)))
    budget = float(bm) * 60
    slots = max(1, int(os.environ.get("RENDER_SLOTS", "1") or 1))
    tick = lambda what: print(f"[budget] {what}: {time.time() - T0:.0f} s of {budget:.0f} s", flush=True)      # noqa: E731
    Path(prefix).parent.mkdir(parents=True, exist_ok=True)
    if job.get("plan"):
        Path(f"{prefix}plan.json").write_text(json.dumps({"fails": plan_fails, "notes": plan_notes}, indent=1, default=str), encoding="utf-8")
        tick("plan done")
    frames = job.get("frames", "auto")
    if job.get("plan_pix", True) and job.get("script"):      # Dec 11 (H5, ported from LIVE L12): the PLAN CHECK before the render search: both gate frames of every shot drawn tiny IN THEIR SLOT with their probe (pipeline/plan_pix.py), the gate's probe + repeat rules on them, failing shots repaired from the search's levers; <prefix>plan.json gets px_fails
        try:
            from pipeline import plan_pix as pp
            pj = json.loads(Path(props).read_text(encoding="utf-8"))
            dl = T0 + min(budget * 0.5, 1400.0)      # (H10, cloud 48823853707: pass 1 never ran, -4 s / -128 s left after a ~650 s pass 0: the repair gets half of the 44 min budget, the check ~200 s + pass 0 ~700 s + re-check ~150 s + pass 1 ~300 s; the search keeps the rest)
            rep = pp.check(pj["plan"], pj["ah"]["shots"], slots=slots, deadline=dl)
            print(f"[plan_pix] {rep.get('frames')} of {rep.get('of')} shots drawn in {rep.get('seconds')} s: plan-time fails {sorted((f['shot'], f['rule']) for f in rep.get('fails', []))}", flush=True)
            done = pp.repair(pj["ah"]["shots"], pj["plan"], rep, deadline=dl, slots=slots) if rep.get("fails") else []
            if done:
                Path(props).write_text(json.dumps(pj), encoding="utf-8")
                Path(f"{prefix}props_searched.json").write_text(json.dumps(pj), encoding="utf-8")
            Path(f"{prefix}px.json").write_text(json.dumps({"check": rep, "repaired": done}, indent=1, default=str), encoding="utf-8")
        except Exception as e:  # noqa: BLE001
            print(f"[plan_pix] skipped: {type(e).__name__}: {e}", flush=True)
        tick("plan_pix done")
    if job.get("search"):      # the plan-time render search (pipeline/shot_search.py) runs on the props first, exactly as the planner does at plan time; the searched props are kept as <prefix>props_searched.json
        from pipeline import shot_search as ss
        pj = json.loads(Path(props).read_text(encoding="utf-8"))
        sh0 = pj["ah"]["shots"]
        n_conf = len(qg.parse_frames(",".join(str(f) for f in qg.auto_frames(sh0)))) if frames == "auto" else len(qg.parse_frames(str(frames)))
        reserve = min(0.4 * budget, 2.1 * 13.0 * n_conf + 200.0)      # H35 (shake263 / card264 / toast265 H34: the search ran to the job's end and "deadline before autofix round 1 (224 s left, a round takes 388 s)": the verify of a repeated shot never ran): the gate keeps what it needs: the first render (13 s a frame) + autofix + verify (~150 s) + the re-render
        rep = ss.run_hands(sh0, pj["plan"], deadline=T0 + budget - 60 - reserve, confirm_frames=n_conf, slots=slots)      # 60 s left for the verdict, the sheet and the collect step
        Path(props).write_text(json.dumps(pj), encoding="utf-8")
        Path(f"{prefix}props_searched.json").write_text(json.dumps(pj), encoding="utf-8")
        Path(f"{prefix}search.json").write_text(json.dumps(rep, indent=1, default=str), encoding="utf-8")
        print("[shot_search]", json.dumps({k: v for k, v in rep.items() if k in ("changed", "unresolved", "renders", "cached", "failed", "seconds", "rounds", "skipped", "stopped", "per_still")}, default=str), flush=True)
        shots = pj["ah"]["shots"]
        tick("search done")
    if frames == "auto":      # two frames per shot (25% and 60%), the same set the local gate runs use (quality_gates.auto_frames)
        frames = ",".join(str(f) for f in qg.auto_frames(shots))
    if job.get("quick"):
        os.environ["QG_QUICK"] = "1"
    v = qg.run_loop(props, prefix, str(frames), rounds=int(job.get("rounds", 1)), deadline=T0 + budget - 60)
    tick("gate done")
    fl = qg.quick_frames(qg.parse_frames(frames), shots) if v.get("quick") else qg.parse_frames(frames)
    n = sheet(prefix, fl, f"{prefix}sheet.jpg")
    try:      # a renderer exception made every still fail once (WORLD run 48730037269), the probe was empty and the gate said 0 fails: a reel whose stills or probe are missing FAILS
        pr = json.loads(Path(f"{prefix}probe.json").read_text(encoding="utf-8"))
    except Exception:
        pr = None
    extra = list(plan_fails) + ([{"rule": "render_failed", "shot": -1, "stills": n, "expected": len(fl), "probe": len(pr or [])}] if (n < len(fl) or not pr) else [])
    if extra:
        v["ok"] = False
        v["fails"] = extra + list(v.get("fails") or [])
        gp = Path(f"{prefix}gates.json")
        g = {}
        if gp.exists():
            try:
                g = json.loads(gp.read_text(encoding="utf-8"))
            except Exception:
                g = {}
        if not isinstance(g, dict):
            g = {}
        g.update(v, ok=False, fails=v["fails"])
        gp.write_text(json.dumps(g, indent=1, default=str), encoding="utf-8")
        if n < len(fl) or not pr:
            print(f"[gate] render_failed: {n}/{len(fl)} stills, probe {len(pr or [])}", flush=True)
    print(json.dumps({"ok": v["ok"], "quick": v.get("quick"), "stills": n, "fails": v["fails"][:30], "summary": v["summary"]}, indent=1, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())
