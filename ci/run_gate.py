"""Cloud / local gate job: reads ci/gate_job.json {"props": "...", "prefix": "gate_out/g_", "frames": "1,2,3" or "auto", "rounds": 1, "quick": false, "search": false, "plan": false}
and runs `pipeline.quality_gates.run_loop` on that props file, then tiles the stills into <prefix>sheet.jpg (170x302, 8 per row).
Stills only: no voice / TTS (the props carry the shot timings), no upload, no posting, no secrets.
Exit code is always 0 when the job RAN (the verdict is in <prefix>gates.json); 2 only when the job file is bad.
Several reels (Dec 10, parallel cloud gates): {"reels": [{"name": "a", "props": "...", "frames": "auto", ...}, ...], "prefix": "gate_out/g_", "frames": "auto", "rounds": 1, "quick": false}
  top-level keys are the defaults of every reel; a reel may override props / prefix / frames / rounds / quick; "name" defaults to the props file name. The single-reel format above is one reel.
usage: python ci/run_gate.py [ci/gate_job.json] [--reel N]    run reel N (default 0)
       python ci/run_gate.py [ci/gate_job.json] --matrix      print the GitHub Actions matrix {"include": [{"idx": 0, "name": "..."}, ...]}
       python ci/run_gate.py [ci/gate_job.json] --prefix N    print reel N's prefix"""
import json
import os
import re
import sys
from pathlib import Path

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
    if job.get("plan"):      # Dec 10 (WORLD): the plan-time framing (world_plan.solve: measuring runs of the real camera, ~7 tiny renders) runs in the job, for props written with WORLD_PLAN=0 (no local render needed)
        from pipeline import world_plan as wpl
        pj = json.loads(Path(props).read_text(encoding="utf-8"))
        if wpl.available():
            r0 = wpl.solve(pj)
            Path(props).write_text(json.dumps(pj), encoding="utf-8")
            Path(prefix).parent.mkdir(parents=True, exist_ok=True)
            Path(f"{prefix}world_plan.json").write_text(json.dumps(r0, indent=1, default=str), encoding="utf-8")
            print("[world_plan]", json.dumps({k: r0.get(k) for k in ("ok", "runs", "unsolvable", "phase")}, default=str), flush=True)
        else:
            print("[world_plan] not available in this job (no node_modules): plan skipped", flush=True)
        shots = pj["ah"]["shots"]
    if job.get("search"):      # Dec 10 (WORLD): the plan-time render search (pipeline/shot_search.py) runs on the props first, exactly as the planner does at plan time; the searched props are kept as <prefix>props_searched.json
        from pipeline import shot_search as ss
        pj = json.loads(Path(props).read_text(encoding="utf-8"))
        Path(prefix).parent.mkdir(parents=True, exist_ok=True)
        if job.get("quick"):
            os.environ["QG_QUICK"] = "1"
        rep = ss.run_world(pj, cache_dir=Path(prefix).parent / "search_cache")
        Path(props).write_text(json.dumps(pj), encoding="utf-8")
        Path(f"{prefix}props_searched.json").write_text(json.dumps(pj), encoding="utf-8")
        Path(f"{prefix}search.json").write_text(json.dumps(rep, indent=1, default=str), encoding="utf-8")
        print("[shot_search]", json.dumps({k: v for k, v in rep.items() if k in ("baseline", "final", "accepted", "unresolved", "why", "renders", "cached", "failed", "seconds", "rounds", "skipped")}, default=str), flush=True)
        shots = pj["ah"]["shots"]
    frames = job.get("frames", "auto")
    if frames == "auto":      # two frames per shot (25% and 60%), the same set the local gate runs use
        frames = ",".join(str(f) for f in qg.auto_frames(shots))      # qg.auto_frames: the same two frames the local loops, the planner and the shot search use
    if job.get("quick"):
        os.environ["QG_QUICK"] = "1"
    Path(prefix).parent.mkdir(parents=True, exist_ok=True)
    v = qg.run_loop(props, prefix, str(frames), rounds=int(job.get("rounds", 1)))
    fl = qg.quick_frames(qg.parse_frames(frames), shots) if v.get("quick") else qg.parse_frames(frames)
    n = sheet(prefix, fl, f"{prefix}sheet.jpg")
    print(json.dumps({"ok": v["ok"], "quick": v.get("quick"), "stills": n, "fails": v["fails"][:30], "summary": v["summary"]}, indent=1, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())
