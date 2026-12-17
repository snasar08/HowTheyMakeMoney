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
PHASES = (0.0, 0.6, 1.2, 1.8, 2.4, 3.0, 3.6)      # seconds added to a line's act clock (the carry cycle is 3.5 s)
ACT_RULES = {"ending_presenting", "presenting", "pose_idle", "hero_idle", "arms_out", "unsupported", "hero_missing", "idle", "back_view"}      # fails of the hero's WORK, not of the camera
TOON = Path(__file__).resolve().parent.parent / "toon"
BATCH = 8                # compositions measured per part and run
LIMIT = 117              # ranking depth before a part is declared unsolvable (the whole composition space)
MAX_RUNS = 44            # Dec 11 (w11, cloud 48773975685: redbull stopped at 38 runs with parts 8 / 10 / 13 out_of_runs, mms at 39 with its wide never demoted): the plan's DEADLINE is the real limit (every run ~25 s); 40 runs ended a plan that still had time
TIGHT_FRAC = 0.3         # Dec 11 (w11): once this share of the plan window (or half of the runs) is used, no further act phase is tried for a wide that fails only by geometry: it is demoted to an act at once (cloud 48773975685: those phase tries re-measured every part of the line, redbull 8 / 10 / 13 never got a measuring run, switch 5 / 14 ended out_of_time)
PHASE_RESERVE = 0.4      # Dec 11 (w24): a line moves to its 3rd+ act phase only while this share of the plan window is left
PHASE_TRIES = 4          # act phases a line may try (best first) before its parts are declared unsolvable
STRETCH_PH = (11.5, 12.5)      # Dec 12 (w41, cloud 48999635472 crayola line 1: a 4.8 s line with three judged shots, 3.8 s apart, has no plain phase: a 3.5 s carry cycle has 2.05 s of work): a ph >= 10 is a STRETCHED cycle for the line (worldpic.ts: X = ph - 10 s of extra work at the tower, the cycle aligned so every judged moment of the line is work). A line whose two best plain phases fail the hero's work rules tries these two before its 3rd / 4th plain phase
GEOM = {"payoff_small", "payoff_cropped", "wide_unreadable"}      # fails of the wide's DISTANCE (wk) only: the act phase does not change them, so they never move a line to its next phase
ZOOM_GAIN = 1.03         # a dolly step must raise the best payoff fill by 3% or the line's camera is fitted (a no-op: the hero path / the box binds), the steps end
COVER = {"body_covered", "face_covered", "face_dark"}      # Dec 11 (w17, cloud 48821670145: redbull / switch shot 11, the earth wide: body_covered + face_covered + wide_unreadable at all ~100 compositions, never demoted because the demotion needed EVERY rule to be GEOM / EDGE): a scenery mesh between the lens and him, or the lit side turned away, is a fault of the wide's camera too: it demotes like a distance fail
DEMOTE = GEOM | COVER | {"head_edge", "face_cut", "back_view"}      # Dec 11 (w20, cloud 48843209857 redbull shot 4: the load_truck pile wide failed back_view at all 111 compositions (head 47-52 deg off the lens, 3D 51-56, carry / place at the truck): a wide whose face cannot reach the lens at any composition is an act shot (its own camera frames his face) instead of a wide that cannot pass)
DEMOTE_WIDE = DEMOTE | ACT_RULES      # Dec 11 (w23, cloud 48883753786 mms shots 7 / 10, switch shot 0: wide_unreadable + hero_idle / presenting at all ~105 compositions, never demoted because hero_idle was not in the set; mms 13: presenting alone at all 97): ANY work-rule fail may ride along with a distance fail, and a wide that only presents / idles at every composition is an act as well. Before: DEMOTE | {"presenting"}      # Dec 11 (w21, cloud 48866694459 mms shot 7: the walk_row wide failed wide_unreadable AND presenting at all 104 compositions, never demoted because presenting is not a camera rule, so it reached the gate as a 9% speck): once the act phases are spent, a wide that fails a demotable rule at every composition becomes an act shot whatever else it fails; the act's own camera judges the work
DEMOTE_TRIGGER = DEMOTE | {"presenting", "hero_idle"}      # Dec 11 (w23): the rules of which at least one must be among a wide's fails for it to become an act
EDGE = {"head_edge", "face_cut"}      # Dec 11 (mms clock wide, switch pile wide: no composition of 108-112 keeps his head inside +-0.9): the hero is pinned beside the thing by the fit, so only a longer camera distance (wk) brings his head in: these fail like "cropped" (go out), then payoff_small bounds it from the other side
LADDER = (0.5, 0.57, 0.65, 0.72, 0.76, 0.8, 0.84, 0.88, 0.92, 0.95, 0.98, 1.0, 1.03, 1.06, 1.1, 1.14, 1.22, 1.32, 1.45, 1.6)      # Dec 11 (w5): camera distances measured in ONE wave for a wide no composition solves (the step-by-step dolly stopped between "small" and "cropped": redbull ringearth 0.84 cropped / 0.89 small)
LADDER_AFTER = 24        # Dec 11 (w7, cloud 48752237604: redbull / switch / mms plans ended out_of_time at 580 s: a wide was declared unsolvable only after ALL 117 compositions were measured, the distance ladder came after 11 waves of 100-450 candidates): a wide whose best 24 measured compositions fail ONLY by distance (small / cropped / head at the edge) goes to the ladder at once
LADDER_COMPS = 8        # best compositions (distinct height / place / side) of a part measured at every ladder distance
PX_PAIRS = ((0.37, 0.48), (0.23, 0.38), (0.32, 0.42), (0.33, 0.33), (0.31, 0.30), (0.33, 0.29), (0.22, 0.08), (0.37, 0.38), (0.36, 0.39), (0.30, 0.31), (0.17, 0.39), (0.25, 0.18), (0.26, 0.37), (0.10, 0.41), (0.15, 0.36), (0.28, 0.40), (0.29, 0.51), (0.19, 0.35), (0.39, 0.69), (0.39, 0.36), (0.34, 0.66), (0.25, 0.22))      # Dec 11 (w10, cloud 48762743109: mms + redbull + switch, every shot with both numbers): (plan-time raw SSIM, the gate's graded SSIM against the earlier shots). The gate was HIGHER by +0.08 on average and by up to +0.32 (switch 10: 0.39 -> 0.69, 13: 0.34 -> 0.66, 4: 0.10 -> 0.41): the raw picture has no grade / bloom / caption, so a raw 0.30-0.39 is NOT safe
PX_MAX = 0.28            # Dec 11 (w10): was 0.40 (a 0.05 margin under the gate's 0.45 assumed the two numbers agree). Every gate repeat of that run (0.48 / 0.51 / 0.66 / 0.69) had a raw score of 0.29-0.39: no raw score above 0.28 is trusted (tightening only: the gate's bar stays 0.45; a part that no composition under 0.28 serves takes the least similar one after SOFT_AFTER measured, as before)
SOFT_AFTER = 24          # a part whose measured compositions ALL look like an earlier shot takes the least similar one after this many were measured (a repeat never makes a part unsolvable: the render search / gate judge it)
GEO_PHASES = 3          # Dec 11 (w10): a line whose wide fails only by geometry at every composition (and every distance of the ladder) may try this many act phases in all (the hero's path inside the shot decides how big the fitted frame is)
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


PAR_MIN = 160      # Dec 11 (w23, cloud 48883753786: redbull's plan ended out_of_time at 41 runs, 1350 s, with 5 parts never measured; a run costs ~13 s of start-up + ~15 ms a measurement, so the big waves of 200-1700 candidates were most of it): a run of at least this many candidates is split over RENDER_SLOTS node processes (the candidates are independent: each carries its own context)


def measure_par(props: dict, cands: list, slots: int | None = None) -> list:
    """measure_node, the candidates dealt round-robin to `slots` (RENDER_SLOTS) parallel processes when there are at least PAR_MIN of them; same probes, same order within a candidate"""
    n = int(slots if slots is not None else (os.environ.get("RENDER_SLOTS", "1") or 1))
    n = max(1, min(n, len(cands) // 40))
    if n <= 1 or len(cands) < PAR_MIN:
        return measure_node(props, cands)
    from concurrent.futures import ThreadPoolExecutor
    chunks = [cands[i::n] for i in range(n)]
    with ThreadPoolExecutor(max_workers=n) as ex:
        parts = list(ex.map(lambda ch: measure_node(props, ch), chunks))
    return [p for ps in parts for p in ps]


def _by_cand(probes: list) -> dict:
    d: dict = {}
    for p in probes:
        d.setdefault(p["cand"], []).append(p)
    return d


_END = [None]      # Dec 13 w53 (tabasco w52 part 6 "unsolvable" ending_presenting at line 2 of 5): the reel's real last line, set by solve(); qg.check on one part's probes took that part's own line as the ending


def _fails(probes: list, shot: int | None = None) -> list:
    out = qg.check(probes, end_line=_END[0])["fails"]
    return [f for f in out if shot is None or f["shot"] == shot]


def _pic(probes: list, shot: int):
    """(picture, caption mask) of the shot's middle probed frame as the gate takes it (check_repeat: the later of the two), or None when the probe carries no pixels"""
    from . import repeat_check as rc
    ps = sorted([p for p in probes if p.get("shot") == shot and p.get("px")], key=lambda q: q.get("f", 0))
    if not ps:
        return None
    mid = ps[len(ps) // 2]
    a = rc.decode_px(mid["px"])
    return None if a is None else (a, rc.mask_of((mid.get("label") or {}).get("rect")))


def repeat_ssim(shot: int, probes: list, done: dict) -> tuple[float, int | None]:
    """the highest SSIM of this candidate's picture against the chosen shots before it (plan-time repeated_shot): (ssim, that shot)"""
    from . import repeat_check as rc
    me = _pic(probes, shot)
    if me is None:
        return 0.0, None
    best, like = 0.0, None
    for sj in sorted(done):
        if sj >= shot:
            continue
        other = _pic(done[sj], sj)
        if other is None:
            continue
        v = rc.ssim_px(me[0], me[1], other[0], other[1])
        if v > best:
            best, like = v, sj
    return best, like


def verify(props: dict, measure=None) -> list:
    """ONE measuring run of the plan as it stands (every wide / act part at its own composition and act phase): the gate functions' fails, [] when the plan passes at plan time"""
    measure = measure or measure_par
    full = share(props)
    shot_of = {s["a"]: i for i, s in enumerate(props["ah"]["shots"])}
    cs = []
    for pi, q in enumerate(full["parts"]):
        if q.get("comp") and q["a"] in shot_of:
            cs.append({"id": pi + 1, "part": pi, "shot": shot_of[q["a"]], "comp": q["comp"], "fracs": list(qg.gate_fracs(props["ah"]["shots"][shot_of[q["a"]]]["n"], qg.shot_tail(props["ah"]["shots"][shot_of[q["a"]]]))), "ph": full["lines"][q["line"]].get("ph", 0.0), "wk": float(full["lines"][q["line"]].get("wk", 1.0))})
    return _fails([p for pr in _by_cand(measure(props, cs)).values() for p in pr])


def solve(props: dict, measure=None, batch: int = BATCH, limit: int = LIMIT, max_runs: int = MAX_RUNS, log=print, deadline: float | None = None, demote: bool = True) -> dict:
    """(deadline = time.time() after which no further measuring run starts: the plan so far is kept, the unmeasured parts are reported as out_of_time) choose the act phase of every line and the composition of every wide / act part so the gate functions pass at plan time. Edits `props` in place; returns the report."""
    measure = measure or measure_par
    full = share(props)
    parts, lines, shots = full["parts"], full["lines"], [s for s in props["ah"]["shots"]]
    _END[0] = len(lines) - 1
    shot_of = {s["a"]: i for i, s in enumerate(shots)}
    ps = [(pi, q, shot_of[q["a"]]) for pi, q in enumerate(parts) if q["a"] in shot_of]
    comp_ps = [(pi, q, si) for pi, q, si in ps if q.get("comp")]
    fixed_ps = [(pi, q, si) for pi, q, si in ps if not q.get("comp")]
    runs, cid = [0], [0]
    t_start = time.time()

    def tight() -> bool:
        """the plan has used its share of the time / runs: only work that settles a part may start (no further geometry phase tries)"""
        return runs[0] >= max_runs // 2 or runs[0] >= TIGHT_FRAC * max_runs      # Dec 13 (w52): counted in measuring runs, never in wall-clock seconds: the same props must give the same plan on a fast and a slow runner (tabasco w50 33 runs / 887 s vs w51 41 runs / 1192 s, same inputs, different tight() moments); `deadline` stays only as the hard backstop

    def cand(pi: int, q: dict, si: int, comp, ctx=None, ph=None, off=None, wk=None) -> dict:
        cid[0] += 1
        return {"id": cid[0], "part": pi, "shot": si, "comp": comp, "fracs": list(qg.gate_fracs(shots[si]["n"], qg.shot_tail(shots[si]))), "ph": ph if ph is not None else lines[q["line"]].get("ph", 0.0), "wk": float(wk if wk is not None else lines[q["line"]].get("wk", 1.0)), **({"off": off} if off is not None else {}), **({"ctx": ctx} if ctx else {})}

    def run(cs: list) -> dict:
        runs[0] += 1
        log(f"[world_plan] run {runs[0]}: measuring {len(cs)} candidate(s)")
        return _by_cand(measure(props, cs))

    # ---- 1. the act phase of every line: fewest work-rule fails over the line's parts (a phase of 0 wins ties)
    phase = {}
    pc = []
    last_ln = len(lines) - 1      # Dec 11 (w26): the renderer times the LAST line's work cycle so the reel's final frame is the set-down (worldpic.ts), whatever the phase: one phase is enough there
    phases_of = lambda ln_i: (0.0,) if ln_i == last_ln else PHASES
    for ln_i in sorted({q["line"] for _, q, _ in comp_ps}):
        for ph in phases_of(ln_i):
            for pi, q, si in comp_ps:
                if q["line"] == ln_i:
                    c = cand(pi, q, si, q["comp"], ph=ph)
                    c["_line"], c["_ph"] = ln_i, ph
                    pc.append(c)
    got = run([{k: v for k, v in c.items() if not k.startswith("_")} for c in pc])
    score: dict = {}
    geo: dict = {}      # Dec 11 (w10, mms line 0: ph 1.8 won on work-rule fails, every one of its 36 measured pile-wide compositions then failed payoff_small at 4-15%; the same compositions at ph 0 filled 27%): the hero's path inside the shot is part of the fitted frame, so the act phase DOES change the wide's geometry. Second key of the phase choice: the wide's distance fails
    for c in pc:
        pr = got.get(c["id"], [])
        n = sum(1 for f in _fails(pr, c["shot"]) if f["rule"] in ACT_RULES) if pr else 99
        score[(c["_line"], c["_ph"])] = score.get((c["_line"], c["_ph"]), 0) + n
        if parts[c["part"]]["kind"] == "wide":
            g = (sum(1 for f in _fails(pr, c["shot"]) if f["rule"] in GEOM | EDGE) if pr else 9) * 100 - min(100, int(100 * max([qg.payoff_fill(p["payoff"], p.get("sg"), raw=True) for p in pr if p.get("payoff")] or [0.0])))
            geo[(c["_line"], c["_ph"])] = geo.get((c["_line"], c["_ph"]), 0) + g
    order: dict = {}      # line -> the phases best first: a line whose parts no composition can solve at its best phase moves on to the next one (lego13: the wide of the pile line passed payoff_small at 1.8 s only)
    pidx: dict = {}
    sx: dict = {}      # line -> stretched phases (STRETCH_PH) tried so far
    for ln_i in sorted({q["line"] for _, q, _ in comp_ps}):
        order[ln_i] = sorted(phases_of(ln_i), key=lambda ph: (score.get((ln_i, ph), 99), geo.get((ln_i, ph), 0), ph))
        pidx[ln_i] = 0
        best = order[ln_i][0]
        phase[ln_i] = best
        lines[ln_i]["ph"] = best
    log(f"[world_plan] act phase per line {phase} (work-rule fails {{line, phase}}: { {k: v for k, v in score.items() if k[1] == phase[k[0]]} })")

    # ---- 2. + 3. compositions
    M: dict = {}      # (part, comp key, previous-act comp key) -> probes
    bad: set = set()      # (part, comp key) the real final run rejected
    report: dict = {"unsolvable": [], "phase": phase}
    early_geo: set = set()      # lines whose wide fails by distance at every composition measured so far (the ladder need not wait for the whole ranking)
    pxs: dict = {}      # Dec 11 (w7): shot -> (plan-time raw SSIM, that shot) of EVERY picked shot (the gate's graded SSIM is logged next to it: PX_MAX is calibrated from the pairs)
    risk: dict = {}      # shot -> (ssim, like shot) of the shots the planner could only give a picture that looks like an earlier one
    fixed_probes: dict = {}      # the forearm inserts have no composition to choose: the render gate judges them (their rig is placed by the real frame loop)
    off0 = {pi: q.get("off", 0.0) for pi, q, _ in comp_ps}

    def prev_act(pi: int, q: dict, chosen: dict):
        for pj, qj, _ in reversed(comp_ps):
            if pj < pi and qj["line"] == q["line"] and qj["kind"] == "act":
                return pj, (chosen[pj][0] if pj in chosen else None)
        return None, None

    comp_ps_line = {pi: q["line"] for pi, q, _ in comp_ps}

    def mkey(pi: int, v: tuple, pj, pcomp, wk=None) -> tuple:
        return (pi, key(v[0]), v[1], key(pcomp) if pj is not None else None, lines[comp_ps_line[pi]].get("ph", 0.0), lines[comp_ps_line[pi]].get("wk", 1.0) if wk is None else wk)

    def variants(pi: int, q: dict, ranked: list) -> list:
        """(composition, camera side): a wide shot keeps its side first; the other side of the pad (its offset flipped) is tried for the best-ranked compositions when the first side fails (the hero stands behind the thing)"""
        o = off0[pi]
        vs = [(c, o) for c in ranked]
        if q["kind"] == "act" and o:      # Dec 13 w60 (cloud 49123656941: rubiks / spam acts 2 and 15 "unsolvable: similar_shot" after 50-65 compositions, camera 11-19 deg from the neighbour's): an act's camera is its hero's facing + off * 0.5, so no composition moves it; a wider swing (same side) is the only option that changes the angle
            return vs + [(c, max(-1.1, min(1.1, o * 1.9))) for c in ranked[:24]]
        return vs + ([(c, -o) for c in ranked[:24]] if q["kind"] == "wide" and o else [])

    def walk() -> tuple[dict, list, list]:
        """reel order: the best-ranked composition whose measured camera passes the gate functions next to the shots chosen before it"""
        chosen: dict = {}
        used, meta, keys, pkeys = [], [], set(), set()
        need, unsolv = [], []
        risk.clear(); pxs.clear(); early_geo.clear()
        done = dict(fixed_probes)      # shot -> the probes of the choice (the gate's neighbours)
        for pi, q, si in comp_ps:
            pic = str(lines[q["line"]].get("pic", ""))
            ranked = [c for c in wf.comp_rank(used, len(used), meta, pic, q["kind"], int((full.get("theme") or {}).get("cseed", 0))) if repeat_key(c, q) not in keys and not any(k in pkeys for k in same_pic_keys(c, q, pic)) and (pi, key(c)) not in bad][:limit]
            pj, pcomp = prev_act(pi, q, chosen)
            near = [x for sj in sorted(done) if si - 3 <= sj < si for x in done[sj]]
            pick, unmeasured, best, softs, measured = None, [], None, [], 0
            for v in variants(pi, q, ranked):
                mk = mkey(pi, v, pj, pcomp)
                if mk not in M:
                    if len(unmeasured) < batch * 2 ** min(tries.get(pi, 0), 2):
                        unmeasured.append(v)
                    continue
                measured += 1
                fl = _fails(near + M[mk], si) if M[mk] else [{"rule": "no_probe", "shot": si}]
                if not fl:
                    sv, like = repeat_ssim(si, M[mk], done)      # Dec 11 (w5): the same picture as an earlier chosen shot is a plan-time fail too (the raw 32x57 picture, the gate's SSIM)
                    if sv > PX_MAX:
                        softs.append((sv, v, mk, like))
                        continue
                    pick = (v, mk); pxs[si] = (round(sv, 2), like)
                    break
                if best is None or len(fl) < best[0]:
                    best = (len(fl), v, mk, sorted({f["rule"] for f in fl}))
            if pick is None and softs and (not unmeasured or measured >= SOFT_AFTER):
                sv, v, mk, like = min(softs, key=lambda t: t[0])
                pick = (v, mk)
                risk[si] = (round(sv, 2), like); pxs[si] = risk[si]
            if pick is None and unmeasured and q["kind"] == "wide" and measured >= LADDER_AFTER and best and set(best[3]) <= (GEOM | EDGE):
                early_geo.add(q["line"])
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

    def demote_part(pi: int, si: int, pic: str, rules: list, late: bool = False) -> None:
        """a wide becomes an ACT shot: the hero works at the thing, big (the act's own gates judge it); the line's acts stand at +-0.55 rad, 0 is 31 degrees from both"""
        q = parts[pi]
        side = [qj.get("side", 1) for qj in parts if qj["line"] == q["line"] and qj["kind"] == "act"]
        q["kind"], q["off"], q["side"] = "act", 0.0, (-side[0] if side else 1) or 1
        shots[si]["world"]["kind"] = "act"
        acts = [pj for pj, qj in enumerate(parts) if qj["line"] == q["line"] and qj["kind"] == "act"]      # Dec 16: re-lay ALL the line's acts (the demoted one included) so no act stands within 29 deg of the 2 before it; off 0.0 was 16 deg from the +-0.55 acts
        for pj, o in zip(acts, wf.act_offs(len(acts))):
            if pj == pi or parts[pj].get("off") != o:
                parts[pj]["off"], off0[pj] = o, o
                for k in [k for k in M if k[0] == pj]:
                    del M[k]
                bad.difference_update({b for b in bad if b[0] == pj})
        report.setdefault("demoted", []).append({"part": pi, "shot": si, "line": q["line"], "pic": pic, "rules": rules, **({"late": True} if late else {})})
        log(f"[world_plan] shot {si} (line {q['line']}, {pic}): " + ("the plan ran out before a camera framed the wide" if late else "no camera frames the wide") + f" ({','.join(rules)}): it becomes an act shot")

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
        if (not need and unsolv) or early_geo:      # Dec 11 (w5, cloud 48732954845: redbull ringearth cropped at 0.84 / small at 0.89, the bisect stopped inside an 8% window; every step was a 5-run wave): ONE wave measures the best compositions of every geometry-failing wide at a whole ladder of distances
            lad = sorted(({u["line"] for u in unsolv if u["kind"] == "wide" and set(u["rules"]) & (GEOM | EDGE)} | early_geo) - {k for k, z in zoom.items() if z.get("ladder")})
            if lad:
                cs = []
                for ln_i in lad:
                    zoom.setdefault(ln_i, {"n": 0})["ladder"] = True
                    cur = lines[ln_i].get("wk", 1.0)
                    for pi, q, si in comp_ps:
                        if q["line"] != ln_i or q["kind"] != "wide":
                            continue
                        scored = sorted(((len(_fails(prs, si)) if prs else 99, mk[1], mk[2]) for mk, prs in M.items() if mk[0] == pi and mk[3] is None and mk[4] == lines[ln_i].get("ph", 0.0) and mk[5] == cur), key=lambda t: t[0])
                        seen, picks = set(), []
                        for _, ck, off in scored:
                            if (ck[1], ck[2], off) in seen:      # one per camera height, place in the frame and side (the geometry does not depend on the background)
                                continue
                            seen.add((ck[1], ck[2], off))
                            picks.append((ck, off))
                            if len(picks) >= LADDER_COMPS:
                                break
                        for ck, off in picks:
                            comp = dict(zip(("bg", "h", "pos", "size"), ck))
                            for wk in LADDER:
                                c = cand(pi, q, si, comp, off=off, wk=wk)
                                c["_mk"], c["_line"] = mkey(pi, (comp, off), None, None, wk=wk), ln_i
                                cs.append(c)
                if cs:
                    got = run([{k: v for k, v in c.items() if not k.startswith("_")} for c in cs])
                    for c in cs:
                        M[c["_mk"]] = got.get(c["id"], [])
                    for ln_i in lad:
                        by_wk: dict = {}
                        for c in cs:
                            if c["_line"] == ln_i:
                                nf = len(_fails(M[c["_mk"]], c["shot"])) if M[c["_mk"]] else 99
                                d = by_wk.setdefault(c["wk"], [0, 99])
                                d[0] += nf == 0
                                d[1] = min(d[1], nf)
                        cur = float(lines[ln_i].get("wk", 1.0))
                        ok = sorted(w for w, d in by_wk.items() if d[0])
                        if ok:      # a distance at least half as many compositions pass at as at the best one; its ladder neighbours passing too (a plateau, the real camera differs a little from the probe) first, then the nearest to the natural distance 1.0
                            top = max(by_wk[w][0] for w in ok)
                            near_ok = [w for w in ok if by_wk[w][0] * 2 >= top]
                            rungs = sorted(by_wk)
                            plateau = lambda w: sum(1 for x in rungs[max(0, rungs.index(w) - 1): rungs.index(w) + 2] if by_wk[x][0])
                            new = min(near_ok, key=lambda w: (-plateau(w), abs(w - 1.0)))
                        else:
                            new = min(by_wk, key=lambda w: (by_wk[w][1], abs(w - cur)))
                        zoom[ln_i]["done"] = True
                        if demote:      # Dec 11 (w24, cloud 48891598723: EVERY wide that was ever demoted had a ladder with no passing composition at any of the 20 distances, yet it was demoted only after 18-25 more runs (act-phase tries, the whole 117-composition ranking): the acts at the end of the reel ran out_of_time). A wide that no distance of the ladder frames, and whose fails are all demotable, is an act at once
                            for pi, q, si in comp_ps:
                                mks = [c["_mk"] for c in cs if c["_line"] == ln_i and c["part"] == pi]
                                if q["line"] != ln_i or q["kind"] != "wide" or not mks:
                                    continue
                                fl = [f for mk in mks for f in (_fails(M[mk], si) if M[mk] else [{"rule": "no_probe"}])]
                                rs = sorted({f["rule"] for f in fl})
                                if fl and all(M[mk] and _fails(M[mk], si) for mk in mks) and set(rs) <= DEMOTE_WIDE and set(rs) & DEMOTE_TRIGGER:
                                    demote_part(pi, si, str(lines[ln_i].get("pic", "")), rs)
                            if not any(q["line"] == ln_i and q["kind"] == "wide" for _, q, _ in comp_ps):
                                new = 1.0
                        log(f"[world_plan] line {ln_i}: camera distance ladder {sorted((w, d[0], d[1]) for w, d in by_wk.items())} -> x{new}")
                        lines[ln_i]["wk"] = round(float(new), 2)
                    tries.clear()
                    bad.clear()
                    continue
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
            act_lines = {u["line"] for u in unsolv if set(u["rules"]) & ACT_RULES}      # Dec 10: a line that fails the hero's WORK moves its act phase (mms: the payoff_small / covered lines walked 6 phases = 24 runs for nothing and the clock line ran out of runs)
            cam_lines = {u["line"] for u in unsolv if u["kind"] == "act" and u["rules"] and not set(u["rules"]) <= {"out_of_time", "out_of_runs"}} - act_lines      # Dec 12 (w39, cloud 48981487337: 8 of 8 reels' last fails were ACT parts no composition solved by a camera rule - redbull 6 / heinz 10 / crayola 4, 9 similar_shot, switch 7 repeated_shot, hersheys 2 head_edge, crayola 2 hero_small - and only the hero's WORK rules ever moved a line to its next act phase): the hero's path inside the shot (where he walks, which way his face turns = the act camera's yaw, his head at the frame edge, his size) is a function of the phase, so an act part that fails at ALL ~60-115 compositions tries the line's next-best phase too. At most GEO_PHASES phases in all (a line with no work-rule fail does not walk every phase).
            geo_lines = {u["line"] for u in unsolv if u["kind"] == "wide" and u["rules"] and set(u["rules"]) <= DEMOTE and zoom.get(u["line"], {}).get("done") and not (demote and tight())} - act_lines      # Dec 11 (w10): ... and a wide that fails only by distance at every composition AND every ladder distance: the hero's path inside the shot is part of the fitted frame, so another phase is another frame (at most GEO_PHASES in all)
            for ln_i in sorted(act_lines | geo_lines | cam_lines):
                if pidx[ln_i] >= 1 and runs[0] > (1.0 - PHASE_RESERVE) * max_runs:      # Dec 11 (w24): a third / fourth act phase re-measures the whole line (10-12 runs) and left the last acts of the reel never measured
                    continue
                if ln_i in act_lines and ln_i != last_ln and pidx[ln_i] >= 1 and sx.get(ln_i, 0) < len(STRETCH_PH):      # Dec 12 (w41): the two best plain phases failed the hero's work rules: the line's cycle gets a longer work part (STRETCH_PH) before its 3rd plain phase
                    phase[ln_i] = lines[ln_i]["ph"] = STRETCH_PH[sx.get(ln_i, 0)]
                    sx[ln_i] = sx.get(ln_i, 0) + 1
                    moved = True
                    log(f"[world_plan] line {ln_i}: no plain act phase works, trying the stretched work cycle ph {phase[ln_i]}")
                    continue
                if pidx[ln_i] + 1 < min(PHASE_TRIES if ln_i in act_lines else GEO_PHASES, len(order[ln_i])):
                    pidx[ln_i] += 1
                    phase[ln_i] = lines[ln_i]["ph"] = order[ln_i][pidx[ln_i]]
                    moved = True
                    if ln_i in geo_lines:      # the old distance belonged to the old path: the ladder measures this phase again
                        zoom.pop(ln_i, None)
                        lines[ln_i]["wk"] = 1.0
                    log(f"[world_plan] line {ln_i}: no composition passes at the best act phase, trying {phase[ln_i]}")
            if moved:
                tries.clear()
                bad.clear()
                continue
        if demote and unsolv and (not need or tight()):      # Dec 11 (w11: also while other parts still need measuring once the plan is tight) (w10, "the line gets a closer shot type"): a wide that no composition, no distance and no act phase can frame (the named thing stays under 20% of the frame whatever the camera) becomes an ACT shot: the hero works at the thing, big (the act's own gates judge it)
            dem = [u for u in unsolv if u["kind"] == "wide" and u["rules"] and set(u["rules"]) <= DEMOTE_WIDE and set(u["rules"]) & DEMOTE_TRIGGER and (zoom.get(u["line"], {}).get("done") or not set(u["rules"]) & (GEOM | EDGE))]      # a wide with no distance fail has no ladder to wait for
            for u in dem:
                demote_part(u["part"], u["shot"], u["pic"], u["rules"])
            if dem:
                tries.clear()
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
    if not settled and demote:      # Dec 11 (w11, cloud 48773975685 mms: shot 7 wide_unreadable at all 104 compositions, the plan ended before the demotion ran): a wide the plan could not frame by geometry is an act shot for the gate / the shot search, never left as a wide that cannot pass
        for u in list(unsolv):
            if u["kind"] == "wide" and u["rules"] and set(u["rules"]) <= DEMOTE_WIDE and set(u["rules"]) & DEMOTE_TRIGGER and (zoom.get(u["line"], {}).get("done") or not set(u["rules"]) & (GEOM | EDGE) or set(u["rules"]) & ACT_RULES) and parts[u["part"]]["kind"] == "wide":      # Dec 16 (bigmac 49930781951 shot 6: back_view + wide_unreadable at all 107 compositions; back_view moves the line's act phases, the distance ladder never ran, the plan ended and the wide reached the gate as a wide): a wide that also fails the hero's WORK at every composition is not saved by a distance
                demote_part(u["part"], u["shot"], u["pic"], u["rules"], late=True)
    if not settled and demote:      # Dec 13 w62 (w61 bigmac: shot 14's stack wide was demoted for wide_unreadable, shot 17's stack wide of the same line type ended out_of_time never measured and failed wide_unreadable in the gate): an UNMEASURED wide whose picture already had a wide demoted for geometry in this reel (same pic: the same tall / long thing, the same fit) is an act at once, not left to run out of time
        dem_pics = {d["pic"] for d in report.get("demoted", []) if set(d["rules"]) & DEMOTE_TRIGGER}
        for pi, q, si, *_ in list({x[0]: x for x in walk()[1]}.values()):
            if q["kind"] == "wide" and parts[pi]["kind"] == "wide" and str(lines[q["line"]].get("pic", "")) in dem_pics:
                demote_part(pi, si, str(lines[q["line"]].get("pic", "")), ["wide_unreadable"], late=True)
    if not settled:      # out of measuring runs (or time) before the plan settled: never report a half-measured plan as solved. The parts that DID get a measured passing composition keep it (the search / the gate judge the rest)
        chosen, need, unsolv = walk()
        open_parts = {x[0] for x in need} | {u["part"] for u in unsolv}
        for pi, q, si in comp_ps:
            if pi not in open_parts and pi in chosen:
                q["comp"] = dict(chosen[pi][0])
                if q["kind"] == "wide" and off0[pi]:
                    q["off"] = chosen[pi][1]
        # Dec 11 (w24, cloud 48891598723: the parts that stayed open kept their DEFAULT composition: mms 12 / 14, redbull 4 / 12 / 15, switch 12 ended out_of_time and idled / lost the head at the edge; the unsolvable acts kept it too): an open part takes the measured composition with the fewest gate fails at its line's phase + distance (never worse than the default, which nothing measured)
        taken = {repeat_key(q["comp"], q) for pi, q, si in comp_ps if pi not in open_parts and pi in chosen}
        for pi, q, si in comp_ps:
            if pi not in open_parts:
                continue
            ln_ph, ln_wk = lines[q["line"]].get("ph", 0.0), lines[q["line"]].get("wk", 1.0)
            opts = sorted(((len(_fails(prs, si)), n, mk) for n, (mk, prs) in enumerate(M.items()) if mk[0] == pi and prs and mk[4] == ln_ph and mk[5] == ln_wk), key=lambda t: t[:2])
            for nf, _, mk in opts:
                comp = dict(zip(("bg", "h", "pos", "size"), mk[1]))
                if repeat_key(comp, q) in taken:
                    continue
                q["comp"] = comp
                if q["kind"] == "wide" and off0[pi]:
                    q["off"] = mk[2]
                taken.add(repeat_key(comp, q))
                break
        seen = {u["part"] for u in unsolv}
        unsolv = unsolv + [{"part": pi, "shot": si, "kind": q["kind"], "line": q["line"], "pic": str(lines[q["line"]].get("pic", "")), "rules": ["out_of_time" if timed_out else "out_of_runs"], "tried": 0} for pi, q, si, *_ in {x[0]: x for x in need if x[0] not in seen}.values()]
    rules_of = lambda si: sorted({f["rule"] for f in final if f["shot"] == si})
    report["unsolvable"] = [dict(u, rules=rules_of(u["shot"]) or u["rules"]) for u in unsolv] + [
        {"part": pi, "shot": si, "kind": q["kind"], "line": q["line"], "pic": str(lines[q["line"]].get("pic", "")), "rules": rules_of(si), "tried": "all"}
        for pi, q, si in comp_ps if si in {f["shot"] for f in final} and si not in {u["shot"] for u in unsolv}]
    report["final_fails"] = [{"rule": f["rule"], "shot": f["shot"], "frame": f["frame"]} for f in final]
    report["px_scores"] = {str(k): list(v) for k, v in sorted(pxs.items())}
    report["repeat_risk"] = {str(k): list(v) for k, v in risk.items()}      # shots whose picture looks like an earlier one at every composition measured (SSIM, that shot)
    report["inserts"] = "left to the render gate"
    report["runs"] = runs[0]
    report["ok"] = not report["unsolvable"]
    for s in shots:
        s["world"]["full"] = full
    props["world_plan"] = report
    return report
