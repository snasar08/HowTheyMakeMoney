"""Dec 9 WORLD plan-time framing (lego11: every render swapped one gate fail for another: payoff_small, presenting, a truck box beside the head, hero_big, hero_small, repeated_shot).
The renderer's camera of a shot depends on its composition (background, height, hero place, size class: world_format.comp_rank) and on the hero's act clock. This planner measures the REAL camera:
planprobe.mjs renders ONE tiny still of the props whose `ah.planProbe` lists (shot, composition) candidates; Ah.tsx places the camera of each candidate at the gate frames of its shot (25% / 60%)
and logs the same probe the render gate reads (hero box, payoff box, head rays, hands on the object ...). The SAME gate functions (quality_gates.check) then judge every candidate, and the planner walks
down the composition ranking of each part (the repeat key background + height + size + side never repeats for a kind of picture) until one passes. Nothing is rendered per candidate.
  1. act phase per line: the hero's act clock is shifted until the shots of the line cut onto his WORK (no presenting / idle pose)
  2. composition per wide / act part, in reel order, each judged with the shots chosen before it (repeated_shot / similar_shot / back_only see the same neighbours as the gate)
  3. a final run measures the chosen plan from scratch; a shot that fails there loses that composition and the walk continues
A part no composition can solve is returned in report["unsolvable"] with the rules that fail (for example the thing is too big for the hero to share the frame: the act choice must change).
The pixel gates (face_dark, caption ink, vignette, SSIM repeat) stay with the render gate: quality_gates.run_loop.
"""
from __future__ import annotations

import copy
import json
import os
import subprocess
import tempfile
import time
from pathlib import Path

from . import quality_gates as qg
from . import world_format as wf

FRACS = (0.25, 0.6)      # the default two frames of a shot; the real set per shot is qg.gate_fracs(n) (the later frame is moved past the 0.65 s the probe needs to judge his work)
PHASES = (0.0, 0.6, 1.2, 1.8, 2.4, 3.0, 3.6)      # seconds added to a line's act clock (the carry cycle is 3.8 s)
ACT_RULES = {"ending_presenting", "presenting", "pose_idle", "hero_idle", "arms_out", "unsupported", "hero_missing", "idle", "back_view"}      # fails of the hero's WORK, not of the camera
TOON = Path(__file__).resolve().parent.parent / "toon"
BATCH = 8                # compositions measured per part and run
LIMIT = 117              # ranking depth before a part is declared unsolvable (the whole composition space)
MAX_RUNS = 40
PHASE_TRIES = 7          # act phases a line may try (best first) before its parts are declared unsolvable
GEOM = {"payoff_small", "payoff_cropped", "wide_unreadable"}      # fails of the wide's DISTANCE (wk) only: the act phase does not change them, so they never move a line to its next phase
ZOOM_GAIN = 1.03         # a dolly step must raise the best payoff fill by 3% or the line's camera is fitted (a no-op: the hero path / the box binds), the steps end
EDGE = {"head_edge", "face_cut"}      # Dec 11 (mms clock wide, switch pile wide: no composition of 108-112 keeps his head inside +-0.9): the hero is pinned beside the thing by the fit, so only a longer camera distance (wk) brings his head in: these fail like "cropped" (go out), then payoff_small bounds it from the other side
ZOOM_STEPS = 4           # distance (wk) steps a line may take; every step is one wave of measuring runs


def available() -> bool:
    """the renderer tooling (node_modules + node / deno) is there"""
    import shutil
    return (TOON / "node_modules").exists() and bool(shutil.which("node") or shutil.which("deno"))


def share(props: dict) -> dict:
    """every world shot of a freshly loaded props file carries its own copy of the world: make them ONE object again (the planner edits it in place)"""
    shots = [s for s in props["ah"]["shots"] if s.get("world")]
    full = shots[0]["world"]["full"]
    for s in shots:
        s["world"]["full"] = full
    return full


def key(c: dict | None) -> tuple:
    return tuple((c or {}).get(k) for k in ("bg", "h", "pos", "size"))


def repeat_key(c: dict, part: dict) -> tuple:
    """the BUILD same_framing key: background + height + size + side of the frame the hero stands on"""
    return (c["bg"], c["h"], c["size"], part.get("side", 0), part.get("kind"))


def same_pic_keys(c: dict, part: dict, pic: str) -> list:
    """the same picture (a tower line after a tower line) must not come back from the same side at the same camera height and hero place, nor at the same height and size from any side:
    both look like the same frame to the SSIM repeat gate (lego12 shots 2 and 11: stack, high, near / from the other side)"""
    return [(pic, part.get("kind"), part.get("side", 0), c["h"], c["pos"]), (pic, part.get("kind"), c["h"], c["size"]),
            (pic, part.get("kind"), "place", c["pos"], c["size"])]      # round 11: the same act with the hero on the same place of the frame and the same pad coverage is one picture from any height / side (lego12 shots 2 / 11)


def measure_node(props: dict, cands: list) -> list:
    """run planprobe.mjs on `props` + the candidates; returns the probe dicts (each carries "cand")"""
    p = copy.copy(props)
    p["ah"] = dict(props["ah"], planProbe=cands)
    with tempfile.TemporaryDirectory() as td:
        pf, out = str(Path(td) / "props.json"), str(Path(td) / "pp.json")
        Path(pf).write_text(json.dumps(p), encoding="utf-8")
        env = {**os.environ, "GL": os.environ.get("GL", "angle")}
        subprocess.run([*qg.node_cmd(), "scripts/planprobe.mjs", "AhShort", out, pf], cwd=TOON, env=env, check=False)
        return json.loads(Path(out).read_text(encoding="utf-8")) if Path(out).exists() else []


def _by_cand(probes: list) -> dict:
    d: dict = {}
    for p in probes:
        d.setdefault(p["cand"], []).append(p)
    return d


def _fails(probes: list, shot: int | None = None) -> list:
    out = qg.check(probes)["fails"]
    return [f for f in out if shot is None or f["shot"] == shot]


def verify(props: dict, measure=None) -> list:
    """ONE measuring run of the plan as it stands (every wide / act part at its own composition and act phase): the gate functions' fails, [] when the plan passes at plan time"""
    measure = measure or measure_node
    full = share(props)
    shot_of = {s["a"]: i for i, s in enumerate(props["ah"]["shots"])}
    cs = []
    for pi, q in enumerate(full["parts"]):
        if q.get("comp") and q["a"] in shot_of:
            cs.append({"id": pi + 1, "part": pi, "shot": shot_of[q["a"]], "comp": q["comp"], "fracs": list(qg.gate_fracs(props["ah"]["shots"][shot_of[q["a"]]]["n"], qg.shot_tail(props["ah"]["shots"][shot_of[q["a"]]]))), "ph": full["lines"][q["line"]].get("ph", 0.0)})
    return _fails([p for pr in _by_cand(measure(props, cs)).values() for p in pr])


def solve(props: dict, measure=None, batch: int = BATCH, limit: int = LIMIT, max_runs: int = MAX_RUNS, log=print, deadline: float | None = None) -> dict:
    """(deadline = time.time() after which no further measuring run starts: the plan so far is kept, the unmeasured parts are reported as out_of_time) choose the act phase of every line and the composition of every wide / act part so the gate functions pass at plan time. Edits `props` in place; returns the report."""
    measure = measure or measure_node
    full = share(props)
    parts, lines, shots = full["parts"], full["lines"], [s for s in props["ah"]["shots"]]
    shot_of = {s["a"]: i for i, s in enumerate(shots)}
    ps = [(pi, q, shot_of[q["a"]]) for pi, q in enumerate(parts) if q["a"] in shot_of]
    comp_ps = [(pi, q, si) for pi, q, si in ps if q.get("comp")]
    fixed_ps = [(pi, q, si) for pi, q, si in ps if not q.get("comp")]
    runs, cid = [0], [0]

    def cand(pi: int, q: dict, si: int, comp, ctx=None, ph=None, off=None) -> dict:
        cid[0] += 1
        return {"id": cid[0], "part": pi, "shot": si, "comp": comp, "fracs": list(qg.gate_fracs(shots[si]["n"], qg.shot_tail(shots[si]))), "ph": ph if ph is not None else lines[q["line"]].get("ph", 0.0), **({"off": off} if off is not None else {}), **({"ctx": ctx} if ctx else {})}

    def run(cs: list) -> dict:
        runs[0] += 1
        log(f"[world_plan] run {runs[0]}: measuring {len(cs)} candidate(s)")
        return _by_cand(measure(props, cs))

    # ---- 1. the act phase of every line: fewest work-rule fails over the line's parts (a phase of 0 wins ties)
    phase = {}
    pc = []
    for ln_i in sorted({q["line"] for _, q, _ in comp_ps}):
        for ph in PHASES:
            for pi, q, si in comp_ps:
                if q["line"] == ln_i:
                    c = cand(pi, q, si, q["comp"], ph=ph)
                    c["_line"], c["_ph"] = ln_i, ph
                    pc.append(c)
    got = run([{k: v for k, v in c.items() if not k.startswith("_")} for c in pc])
    score: dict = {}
    for c in pc:
        pr = got.get(c["id"], [])
        n = sum(1 for f in _fails(pr, c["shot"]) if f["rule"] in ACT_RULES) if pr else 99
        score[(c["_line"], c["_ph"])] = score.get((c["_line"], c["_ph"]), 0) + n
    order: dict = {}      # line -> the phases best first: a line whose parts no composition can solve at its best phase moves on to the next one (lego13: the wide of the pile line passed payoff_small at 1.8 s only)
    pidx: dict = {}
    for ln_i in sorted({q["line"] for _, q, _ in comp_ps}):
        order[ln_i] = sorted(PHASES, key=lambda ph: (score.get((ln_i, ph), 99), ph))
        pidx[ln_i] = 0
        best = order[ln_i][0]
        phase[ln_i] = best
        lines[ln_i]["ph"] = best
    log(f"[world_plan] act phase per line {phase} (work-rule fails {{line, phase}}: { {k: v for k, v in score.items() if k[1] == phase[k[0]]} })")

    # ---- 2. + 3. compositions
    M: dict = {}      # (part, comp key, previous-act comp key) -> probes
    bad: set = set()      # (part, comp key) the real final run rejected
    report: dict = {"unsolvable": [], "phase": phase}
    fixed_probes: dict = {}      # the forearm inserts have no composition to choose: the render gate judges them (their rig is placed by the real frame loop)
    off0 = {pi: q.get("off", 0.0) for pi, q, _ in comp_ps}

    def prev_act(pi: int, q: dict, chosen: dict):
        for pj, qj, _ in reversed(comp_ps):
            if pj < pi and qj["line"] == q["line"] and qj["kind"] == "act":
                return pj, (chosen[pj][0] if pj in chosen else None)
        return None, None

    comp_ps_line = {pi: q["line"] for pi, q, _ in comp_ps}

    def mkey(pi: int, v: tuple, pj, pcomp) -> tuple:
        return (pi, key(v[0]), v[1], key(pcomp) if pj is not None else None, lines[comp_ps_line[pi]].get("ph", 0.0), lines[comp_ps_line[pi]].get("wk", 1.0))

    def variants(pi: int, q: dict, ranked: list) -> list:
        """(composition, camera side): a wide shot keeps its side first; the other side of the pad (its offset flipped) is tried for the best-ranked compositions when the first side fails (the hero stands behind the thing)"""
        o = off0[pi]
        vs = [(c, o) for c in ranked]
        return vs + ([(c, -o) for c in ranked[:24]] if q["kind"] == "wide" and o else [])

    def walk() -> tuple[dict, list, list]:
        """reel order: the best-ranked composition whose measured camera passes the gate functions next to the shots chosen before it"""
        chosen: dict = {}
        used, meta, keys, pkeys = [], [], set(), set()
        need, unsolv = [], []
        done = dict(fixed_probes)      # shot -> the probes of the choice (the gate's neighbours)
        for pi, q, si in comp_ps:
            pic = str(lines[q["line"]].get("pic", ""))
            ranked = [c for c in wf.comp_rank(used, len(used), meta, pic, q["kind"]) if repeat_key(c, q) not in keys and not any(k in pkeys for k in same_pic_keys(c, q, pic)) and (pi, key(c)) not in bad][:limit]
            pj, pcomp = prev_act(pi, q, chosen)
            near = [x for sj in sorted(done) if si - 3 <= sj < si for x in done[sj]]
            pick, unmeasured, best = None, [], None
            for v in variants(pi, q, ranked):
                mk = mkey(pi, v, pj, pcomp)
                if mk not in M:
                    if len(unmeasured) < batch * 2 ** tries.get(pi, 0):
                        unmeasured.append(v)
                    continue
                fl = _fails(near + M[mk], si) if M[mk] else [{"rule": "no_probe", "shot": si}]
                if not fl:
                    pick = (v, mk)
                    break
                if best is None or len(fl) < best[0]:
                    best = (len(fl), v, mk, sorted({f["rule"] for f in fl}))
            if pick is None and unmeasured:
                tries[pi] = tries.get(pi, 0) + 1
                need += [(pi, q, si, v, pj, pcomp) for v in unmeasured]
                pick = (unmeasured[0], mkey(pi, unmeasured[0], pj, pcomp))
            elif pick is None:
                unsolv.append({"part": pi, "shot": si, "kind": q["kind"], "line": q["line"], "pic": pic, "rules": best[3] if best else ["no composition left"], "tried": len(ranked)})
                pick = (best[1], best[2]) if best else ((q["comp"], off0[pi]), mkey(pi, (q["comp"], off0[pi]), pj, pcomp))
            v, mk = pick
            chosen[pi] = v
            used.append(v[0])
            meta.append((pic, q["kind"]))
            keys.add(repeat_key(v[0], q))
            pkeys.update(same_pic_keys(v[0], q, pic))
            done[si] = M.get(mk, [])
        return chosen, need, unsolv

    zoom: dict = {}      # line -> {"n": steps taken, "small": the nearest wk that was too small, "crop": the farthest wk that cropped, "fill": best payoff fill at the last step, "done"}

    def best_fill(ln_i: int, wk: float) -> float:
        """the largest share of the frame the named thing fills over every measured wide of the line at this distance"""
        best = 0.0
        for mk, prs in M.items():
            if comp_ps_line.get(mk[0]) == ln_i and mk[5] == lines[ln_i].get("wk", 1.0) == wk:
                for pr in prs:
                    if pr.get("payoff"):
                        best = max(best, qg.payoff_fill(pr["payoff"], pr.get("sg"), raw=True))
        return best

    tries: dict = {}      # part -> measuring rounds it needed: the batch doubles each time (the composition that passes may sit far down the ranking)
    final: list = []
    unsolv: list = []
    settled = timed_out = False
    for _ in range(max_runs):
        if deadline is not None and time.time() > deadline:
            timed_out = True
            break
        chosen, need, unsolv = walk()
        if not need and unsolv:      # a wide whose named thing is too small whatever the composition: dolly the line's camera in (lego13: the pile line's wide needed the 0.64 the old autofix gave it); one whose named thing is cropped: dolly out (the old autofix's 1.25).
            # Dec 10 (WORLD job time + payoff_small / payoff_cropped): a line that is small at one distance and cropped at the next (a truck: 0.8 cut it, 1.0 left it small) takes the geometric middle of the two, and a dolly that changed nothing ends the line's steps
            # (a fitted wide frames the hero path too: closer than its fit is a no-op, and every no-op step cost a 5-run wave and a whole act phase pass: 37 runs, 7-10 minutes)
            zoomed = False
            for ln_i in sorted({u["line"] for u in unsolv if u["kind"] == "wide" and set(u["rules"]) & (GEOM | EDGE)}):
                z = zoom.setdefault(ln_i, {"n": 0})
                wk = float(lines[ln_i].get("wk", 1.0))
                rl = {r for u in unsolv if u["line"] == ln_i and u["kind"] == "wide" for r in u["rules"]}
                fill = best_fill(ln_i, wk)
                if rl & {"payoff_small", "wide_unreadable"}:
                    z["small"] = min(z.get("small", 9.0), wk)
                if rl & (EDGE | {"payoff_cropped"}):
                    z["crop"] = max(z.get("crop", 0.0), wk)
                if z.get("done") or z["n"] >= ZOOM_STEPS or ("fill" in z and "crop" not in z and fill < z["fill"] * ZOOM_GAIN):
                    z["done"] = True
                    continue
                z["fill"] = fill
                if "small" in z and "crop" in z:
                    new = (z["crop"] * z["small"]) ** 0.5 if z["small"] / max(z["crop"], 1e-6) > 1.08 else None
                elif "small" in z:
                    # Dec 11 (cloud run 48721335520: redbull ringearth 18%): the next step is the one the measured fill asks for (area goes with 1 / wk^2 on an unfitted wide), at least the old 0.8, and a first step that gained 5-10% still counts as a working dolly
                    # (the old 10% bar stopped the line after ONE 0.8 step because the best composition at 1.0 was already within 10% of every composition at 0.8)
                    need_k = (qg.PAYOFF_FILL * 1.12 / max(fill, 1e-3)) ** 0.5
                    new = max(0.5, wk * max(0.7, min(0.8, 1.0 / max(need_k, 1.0)))) if wk > 0.52 else None      # a step of 0.7-0.8 (a no-op line must not fall far)
                else:
                    new = min(2.0, wk * 1.25) if wk < 1.99 else None
                if new is None or abs(new - wk) < 0.02:
                    z["done"] = True
                    continue
                lines[ln_i]["wk"] = round(new, 2)
                z["n"] += 1
                zoomed = True
                log(f"[world_plan] line {ln_i}: the wide is {'cropped' if 'crop' in z and 'small' not in z else 'too small'} at every composition: camera distance x{lines[ln_i]['wk']}")
            if zoomed:
                tries.clear()
                bad.clear()
                continue
        if not need and unsolv:      # nothing passes at this act phase: the next phase of those lines (the measurements of the old phase stay under their own key)
            moved = False
            for ln_i in sorted({u["line"] for u in unsolv if set(u["rules"]) & ACT_RULES}):      # Dec 10: only a line that fails the hero's WORK moves its act phase (mms: the payoff_small / covered lines walked 6 phases = 24 runs for nothing and the clock line ran out of runs)
                if pidx[ln_i] + 1 < min(PHASE_TRIES, len(order[ln_i])):
                    pidx[ln_i] += 1
                    phase[ln_i] = lines[ln_i]["ph"] = order[ln_i][pidx[ln_i]]
                    moved = True
                    log(f"[world_plan] line {ln_i}: no composition passes at the best act phase, trying {phase[ln_i]}")
            if moved:
                tries.clear()
                bad.clear()
                continue
        if need:      # measure the next compositions of the parts that still have none that passes, then walk again
            cs = []
            for pi, q, si, v, pj, pcomp in need:
                cc = cand(pi, q, si, v[0], ctx=[[pj, pcomp]] if pj is not None else None, off=v[1] if q["kind"] == "wide" else None)
                cc["_mk"] = mkey(pi, v, pj, pcomp)
                cs.append(cc)
            got = run([{k: v for k, v in c.items() if not k.startswith("_")} for c in cs])
            for c in cs:
                M[c["_mk"]] = got.get(c["id"], [])
            continue
        for pi, q, si in comp_ps:      # the plan is chosen: write it and measure it from scratch (the init the renderer really has)
            q["comp"] = dict(chosen[pi][0])
            if q["kind"] == "wide" and off0[pi]:
                q["off"] = chosen[pi][1]
        got = run([cand(pi, q, si, q["comp"]) for pi, q, si in comp_ps])
        allp = [p for v in got.values() for p in v]
        final = _fails(allp)
        failing = {f["shot"] for f in final}
        known = {u["shot"] for u in unsolv}
        retry = [(pi, q, si) for pi, q, si in comp_ps if si in failing and si not in known]
        if not retry:
            settled = True
            break
        for pi, q, si in retry:      # the real run rejects this composition: remember its probes (and never take it again when it fails alone too)
            pj, pcomp = prev_act(pi, q, chosen)
            mk = mkey(pi, chosen[pi], pj, pcomp)
            M[mk] = [p for p in allp if p["shot"] == si]
            if _fails(M[mk], si):
                bad.add((pi, key(q["comp"])))
    if not settled:      # out of measuring runs (or time) before the plan settled: never report a half-measured plan as solved. The parts that DID get a measured passing composition keep it (the search / the gate judge the rest)
        chosen, need, unsolv = walk()
        open_parts = {x[0] for x in need} | {u["part"] for u in unsolv}
        for pi, q, si in comp_ps:
            if pi not in open_parts and pi in chosen:
                q["comp"] = dict(chosen[pi][0])
                if q["kind"] == "wide" and off0[pi]:
                    q["off"] = chosen[pi][1]
        seen = {u["part"] for u in unsolv}
        unsolv = unsolv + [{"part": pi, "shot": si, "kind": q["kind"], "line": q["line"], "pic": str(lines[q["line"]].get("pic", "")), "rules": ["out_of_time" if timed_out else "out_of_runs"], "tried": 0} for pi, q, si, *_ in {x[0]: x for x in need if x[0] not in seen}.values()]
    rules_of = lambda si: sorted({f["rule"] for f in final if f["shot"] == si})
    report["unsolvable"] = [dict(u, rules=rules_of(u["shot"]) or u["rules"]) for u in unsolv] + [
        {"part": pi, "shot": si, "kind": q["kind"], "line": q["line"], "pic": str(lines[q["line"]].get("pic", "")), "rules": rules_of(si), "tried": "all"}
        for pi, q, si in comp_ps if si in {f["shot"] for f in final} and si not in {u["shot"] for u in unsolv}]
    report["final_fails"] = [{"rule": f["rule"], "shot": f["shot"], "frame": f["frame"]} for f in final]
    report["inserts"] = "left to the render gate"
    report["runs"] = runs[0]
    report["ok"] = not report["unsolvable"]
    for s in shots:
        s["world"]["full"] = full
    props["world_plan"] = report
    return report
