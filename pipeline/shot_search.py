"""Dec 10 shot_search: a PLAN-TIME render search that predicts the render gate on its OWN measures (generic: HANDS-ON now, BUILD / LIVE IT can plug a gate adapter in).

WHY. Proxy predictors (palette histograms, camera rules) never matched the gate's real pixel verdicts: the autofix cycled (table layout L -> rect -> round -> L) on repeated_shot (32x57 grayscale SSIM > 0.45 against EVERY earlier shot) and same_framing.
HOW. For every shot, in order, K candidate variants come from the planner's own levers (camera, side, place, table layout, surface, backdrop). ONLY the gate's middle frame of each candidate is rendered, at the gate's quick scale
(QG_QUICK: 0.2), all candidates of the reel in a few batched stills.mjs calls (RENDER_SLOTS chunks in parallel); rendering a candidate does not depend on the other shots, so one batch serves every shot. A greedy pass then walks the shots in
order and judges each candidate against the shots ALREADY CHOSEN with the gate's own functions (repeat_check.repeated_shots / repeated_inserts / repeated_objects / repeated_insert_setups, quality_gates.check_framing and the per-shot probe
gates check_hands / check_held / check_props / check_face_cut / check_person_cut / check_object_pixels, imported, never copied), with a MARGIN: SSIM target 0.40 against the gate's 0.45, framing 25% tighter, object-size tolerances 20% tighter.
The planner's own choice is kept when it passes; otherwise the passing candidate with the lowest SSIM; shots with no passing candidate get a second round of fresh candidates. What is left is the autofix's job.
Renders are cached by a candidate hash (shot + plan + scale + rendering source), so a rerun costs nothing.

    from pipeline import shot_search
    rep = shot_search.run_hands(shots, plan)          # edits `shots` in place, returns the report (renders, cache hits, seconds, unresolved shots)
    python -m pipeline.shot_search props.json [out.json]      # the same on a props file
Env: SHOT_SEARCH=0 turns it off (toon.ah_shots); SHOT_SEARCH_K (candidates per shot, 5), SHOT_SEARCH_ROUNDS (2), SHOT_SEARCH_SSIM (0.40), RENDER_SLOTS (parallel stills processes).
"""
from __future__ import annotations

import copy
import hashlib
import json
import os
import random
import re
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOON = ROOT / "toon"
SSIM_TARGET = 0.40          # the gate's SSIM_MAX is 0.45: a candidate must clear it with this margin
FRAMING_MARGIN = 1.25       # same_framing: the 10% position / size windows widened by this factor (a stricter test)
OBJ_MARGIN = 1.2            # repeated_objects tolerances widened by this factor (a stricter test)
SETUP_MARGIN = 0.04         # repeated_insert_setups threshold lowered by this much
FRACS = (0.6,)              # the shot's probed frame(s), as a fraction of its length: the gate's middle frame is the later of its 25% / 60% pair. The LAST fraction is the picture the repeat rules compare
SCALE = "0.2"               # the gate's quick scale (run_loop: 0.4 x QUICK_SCALE_FACTOR 0.5)
CHUNK = 24                  # candidates per stills.mjs call (hands_look.calibrate renders 24 at a time too)
SRC_FILES = ("toon/src/videos/afterhour/acts/hands.ts", "toon/src/videos/afterhour/Ah.tsx", "toon/src/videos/afterhour/probe.ts")   # a change in what is drawn makes the cached renders stale


def enabled() -> bool:
    return os.environ.get("SHOT_SEARCH", "1") not in ("0", "false", "")


# ---------------------------------------------------------------- rendering

def stills_renderer(plan: dict, shots: list, frames: list, prefix: str, scale: str) -> list:
    """the real renderer: node scripts/stills.mjs AhShort (the one run_loop uses), probe on; returns the probe list ([] when it did not run)"""
    work = Path(prefix).parent
    work.mkdir(parents=True, exist_ok=True)
    pp = work / "props.json"
    pp.write_text(json.dumps({"plan": plan, "ah": {"shots": shots}}), encoding="utf-8")
    env = {**os.environ, "GL": os.environ.get("GL", "angle")}
    try:
        subprocess.run(["node", "scripts/stills.mjs", "AhShort", prefix, ",".join(str(f) for f in frames), scale, str(pp)], cwd=TOON, env=env, check=False)
        return json.loads(Path(f"{prefix}probe.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []


def plan_hash(plan: dict, src_files=SRC_FILES) -> str:
    h = hashlib.sha1(json.dumps(plan, sort_keys=True, default=str).encode())
    for f in src_files:
        try:
            h.update((ROOT / f).read_bytes().replace(b"\r\n", b"\n"))
        except OSError:
            pass
    return h.hexdigest()[:12]


def cand_key(shot: dict, scale: str, fracs: tuple) -> str:
    s = {k: v for k, v in shot.items() if k not in ("a", "sent")}
    return hashlib.sha1((json.dumps(s, sort_keys=True, default=str) + f"|{scale}|{fracs}").encode()).hexdigest()[:16]


class Cache:
    """<dir>/<key>_<pct>.jpg + <key>.json (the probes, frame field = pct). Missing = not rendered."""

    def __init__(self, root: Path):
        self.root = root
        root.mkdir(parents=True, exist_ok=True)

    def img(self, key: str, frac: float) -> Path:
        return self.root / f"{key}_{round(frac * 100)}.jpg"

    def has(self, key: str, fracs: tuple) -> bool:
        return (self.root / f"{key}.json").exists() and all(self.img(key, f).exists() for f in fracs)

    def probes(self, key: str) -> list:
        return json.loads((self.root / f"{key}.json").read_text(encoding="utf-8"))

    def prefix(self, key: str) -> str:
        return str(self.root / f"{key}_")


def per_frame(stats: dict) -> float:
    """seconds one still costs on ONE slot (measured over the renders so far; 12 s before the first: the cloud's software GL does 8-14 s)"""
    return stats["sec"] / stats["frames"] if stats.get("frames") else 12.0


def render_missing(plan: dict, cands: list, cache: Cache, render, scale: str, fracs: tuple, slots: int, stats: dict, deadline: float | None = None, reserve: float = 0.0) -> None:
    """cands: [(key, shot)] not in the cache yet, IN PRIORITY ORDER. Chunks of CHUNK candidates (6 under a deadline: the clock is checked before every chunk), up to `slots` stills processes at once.
    A chunk that would end after deadline - reserve is not rendered (stats["skipped"]). (Dec 11: ported from BUILD, a cloud job must end < 45 min)"""
    todo = []
    seen = set()
    for key, sh in cands:
        if key in seen:
            continue
        seen.add(key)
        if cache.has(key, fracs):
            stats["cached"] += 1
        else:
            todo.append((key, sh))
    size = max(3, min(CHUNK if deadline is None else 6, -(-len(todo) // max(1, slots)))) if todo else CHUNK
    chunks = [todo[i:i + size] for i in range(0, len(todo), size)]

    def one(ci_chunk):
        ci, chunk = ci_chunk
        nfr = len(chunk) * len(fracs)
        if deadline is not None and time.time() + 4.0 + per_frame(stats) * nfr + reserve > deadline:      # this chunk and the confirm render would end after the deadline: leave it (the best plan so far stays)
            return 0, len(chunk), True
        t0 = time.time()
        a, laid, fr = 0, [], []
        for key, sh in chunk:
            s = copy.deepcopy(sh)
            s["a"] = a
            laid.append(s)
            fr.append([a + int(s["n"] * f) for f in fracs])
            a += int(s["n"])
        pre = str(Path(tempfile.gettempdir()) / "shot_search_run" / f"{os.getpid()}_{ci}_{int(time.time())}" / "r_")
        probes = render(plan, laid, [f for g in fr for f in g], pre, scale)
        by = {p.get("f"): p for p in probes}
        n_ok = 0
        for (key, _sh), frames in zip(chunk, fr):
            imgs = [Path(f"{pre}{f}.jpg") for f in frames]
            if all(i.exists() for i in imgs) and all(f in by for f in frames):
                for frac, i in zip(fracs, imgs):
                    i.replace(cache.img(key, frac))
                (cache.root / f"{key}.json").write_text(json.dumps([dict(by[f], f=round(fr_ * 100)) for f, fr_ in zip(frames, fracs)]), encoding="utf-8")
                n_ok += 1
        stats["sec"] = stats.get("sec", 0.0) + (time.time() - t0)
        stats["frames"] = stats.get("frames", 0) + nfr
        return n_ok, len(chunk), False

    if chunks:
        with ThreadPoolExecutor(max_workers=max(1, slots)) as ex:
            for n_ok, n, skipped in ex.map(one, list(enumerate(chunks))):
                stats["renders"] += n_ok
                if skipped:
                    stats["skipped"] = stats.get("skipped", 0) + n
                else:
                    stats["failed"] += n - n_ok


# ---------------------------------------------------------------- the gate adapter (HANDS-ON)

@contextmanager
def _tight(qg, rc):
    """the gate's same_framing windows widened for the margin (a stricter test); restored afterwards"""
    old = qg.FRAME_POS, qg.FRAME_SIZE
    qg.FRAME_POS, qg.FRAME_SIZE = old[0] * FRAMING_MARGIN, old[1] * FRAMING_MARGIN
    try:
        yield
    finally:
        qg.FRAME_POS, qg.FRAME_SIZE = old


class HandsGate:
    """What the HANDS-ON render gate would say about one candidate, from its probe + middle frame, against the shots already chosen. Every verdict comes from the gate's own functions."""

    REPAIR = {"wall_text_partial": ("nosign", 1), "person_cut_edge": ("noextra", 1), "peek_head": ("noextra", 1)}      # rule -> the arg flag the autofix would set (the sign / the bystanders of THIS shot go; the room keeps the rest)

    COMP_MARGIN = 1.1      # repeat_check.comp_dist units: the gate fails at <= 1.0 (his head box + camera height + table class, mirror-folded, against EVERY earlier mid)

    def __init__(self, ssim_target: float = SSIM_TARGET):
        self.target = ssim_target
        self.joint_ok = None      # (cur shots, i, candidate) -> False when the candidate breaks a PLAN rule together with the picks already taken (set by run_hands)

    @staticmethod
    def composition(shot: dict, probes: list):
        """(cx, cy, r, camera elevation, table class, camera) of a rendered mid: the median of its probed head, the gate's own row (quality_gates.hero_compositions); None without a head"""
        import statistics
        from . import quality_gates as qg
        ps = [p for p in probes if p.get("head") and not p.get("rig") and p.get("camEl") is not None]
        if not ps:
            return None
        arg = (shot.get("act") or {}).get("arg") or {}
        return (*(statistics.median(p["head"][k] for p in ps) for k in ("cx", "cy", "r")), statistics.median(p["camEl"] for p in ps), qg.TABLE_CLASS.get(arg.get("lay"), "rect"), shot.get("view"))

    def repaired(self, shot: dict, rules: list) -> dict | None:
        """a copy of the shot with the flag of every rule it failed set, when ALL its fails are repairable that way (None otherwise or when the flags were set already)"""
        if not rules or any(r not in self.REPAIR for r in rules):
            return None
        c = copy.deepcopy(shot)
        arg = (c.get("act") or {}).get("arg")
        if arg is None or all(arg.get(self.REPAIR[r][0]) for r in rules):
            return None
        for r in rules:
            arg[self.REPAIR[r][0]] = self.REPAIR[r][1]
        return c

    def kind(self, shot: dict, probes: list) -> str:
        ps = sorted(probes, key=lambda q: q.get("f", 0))      # Dec 11 (H13): the gate's own frame (quality_gates.check_repeat_hands: ps[len(ps) // 2], the shot's middle probe). A mid carries rig=True in its 25% frame and an insert rig=False there, so "any frame has the rig" made 7 of 9 mids of tea228 INSERTS: the plan-time preview never compared them with each other (tea 9 vs 1 = 0.47 and 18 vs 5 = 0.47 read clean in all 6 cloud runs)
        return "insert" if ps and ps[len(ps) // 2].get("rig") else "mid"

    def shot_fails(self, probes: list, shot: dict, prefix: str) -> list:
        from . import quality_gates as qg
        pr = [dict(p, shot=0) for p in probes]
        sh = [shot]
        return qg.check_hands(pr, sh) + qg.check_held(pr, sh) + qg.check_props(pr, sh) + qg.check_face_cut(pr) + qg.check_person_cut(pr) + qg.check_object_pixels(pr, prefix)

    def partners(self, i: int, rec: dict, earlier: list, margin: float = 0.05) -> list:
        """Dec 11 (H14, lemonade229 shots 11 + 12 vs 3 + 1, cocoa230 16 vs 15: the repair only offered the 2 NEAREST earlier shots of the kind as partners, never the shot the picture really repeats): the earlier shots of its kind this preview looks like
        (mids: the gate's global SSIM; inserts: the object-crop SSIM) within `margin` of the target, the most alike first"""
        from . import repeat_check as rc
        out: list = []
        try:
            if rec["kind"] == "mid":
                a = rc._gray(rec["img"])
                for e in earlier:
                    if e["kind"] == "mid":
                        b = rc._gray(e["img"])
                        out.append((rc.ssim(a[0], b[0], ~(a[1] | b[1])), e["i"]))
            else:
                box = (rec["probes"][-1].get("obj") or {}).get("box")
                if box:
                    a = rc._crop_gray(rec["img"], box)
                    for e in earlier:
                        eb = (e["probes"][-1].get("obj") or {}).get("box")
                        if e["kind"] == "insert" and eb:
                            out.append((rc.ssim(a, rc._crop_gray(e["img"], eb)), e["i"]))
        except Exception:  # noqa: BLE001
            return []
        like = [j for s_, j in sorted(out, reverse=True) if s_ >= self.target - margin]
        if rec["kind"] == "mid":      # H20 (cocoa230 15 / 16: repeated_composition refused every candidate): the earlier mids whose composition (head box + camera height + table class) is within reach of this one's, nearest first
            from .repeat_check import comp_dist
            a_ = rec.get("comp") or self.composition(rec["shot"], rec["probes"])
            near = []
            for e in earlier:
                b_ = e.get("comp") if e["kind"] == "mid" else None
                if a_ and b_:
                    d = comp_dist(tuple(a_[:5]), (*b_[:4], a_[4]) if a_[5] == b_[5] else tuple(b_[:5]))
                    if d <= self.COMP_MARGIN + 0.5:
                        near.append((d, e["i"]))
            like += [j for _d, j in sorted(near) if j not in like]
        return like

    def repeat(self, i: int, rec: dict, earlier: list) -> tuple:
        """-> (fails [rule strings], worst SSIM against the earlier shots of its kind)"""
        from . import quality_gates as qg
        from . import repeat_check as rc
        fails, worst = [], 0.0
        mine = rec["probes"][-1]
        if rec["kind"] == "mid":
            es = [e for e in earlier if e["kind"] == "mid"]
            a = rc._gray(rec["img"])
            for e in es:
                b = rc._gray(e["img"])
                worst = max(worst, rc.ssim(a[0], b[0], ~(a[1] | b[1])))
            if any(f["shot"] == i for f in rc.repeated_shots([(e["i"], e["img"]) for e in es] + [(i, rec["img"])], thresh=self.target)):      # Dec 11 (H13): THIS shot's fail only (the call also returns the fails among the earlier shots: after one repeated pair every later shot was flagged too, plan_pix.repair chased the innocent ones: "plan fails now (13..17 repeated_shot)" in all 6 cloud runs)
                fails.append("repeated_shot")
            prev = [dict(p, shot=e["i"]) for e in es[-qg.FRAME_LOOKBACK:] for p in e["probes"]]
            with _tight(qg, rc):
                fr = [f for f in qg.check_framing(prev + [dict(p, shot=i) for p in rec["probes"]]) if f["rule"] == "same_framing" and f["shot"] == i]
            if fr:
                fails.append("same_framing")
            from .repeat_check import comp_dist      # Dec 11: the gate's composition rule against EVERY earlier mid (the search judged only SSIM + the 3 neighbours, so its picks made repeated_composition fails: cocoa230 12 / 15 / 16), the same camera ignoring the table class (lemonade229 18 vs 13)
            rec["comp"] = self.composition(rec["shot"], rec["probes"])
            for e in es:
                a_, b_ = rec["comp"], e.get("comp")
                if a_ and b_:
                    b5 = (*b_[:4], a_[4]) if a_[5] == b_[5] else tuple(b_[:5])
                    if comp_dist(tuple(a_[:5]), b5) <= self.COMP_MARGIN:
                        fails.append("repeated_composition")
                        break
        else:
            es = [e for e in earlier if e["kind"] == "insert"]
            box = (mine.get("obj") or {}).get("box")
            ins = [(e["i"], e["img"], (e["probes"][-1].get("obj") or {}).get("box")) for e in es] + [(i, rec["img"], box)]
            if any(f["shot"] == i for f in rc.repeated_inserts(ins, thresh=self.target)):      # (this shot's fail only, as the mids above)
                fails.append("repeated_shot")
            if box:
                a = rc._crop_gray(rec["img"], box)
                for e in es:
                    eb = (e["probes"][-1].get("obj") or {}).get("box")
                    if eb:
                        worst = max(worst, rc.ssim(a, rc._crop_gray(e["img"], eb)))
            kind = lambda sh: str((sh.get("act") or {}).get("kind") or "")
            sz = [(e["i"], kind(e["shot"]), (e["probes"][-1].get("obj") or {}).get("wsize")) for e in es] + [(i, kind(rec["shot"]), (mine.get("obj") or {}).get("wsize"))]
            if any(f["shot"] == i for f in rc.repeated_objects(sz, h_tol=rc.OBJ_HEIGHT_TOL * OBJ_MARGIN, w_tol=rc.OBJ_WIDTH_TOL * OBJ_MARGIN)):
                fails.append("repeated_object")
            if any(f["shot"] == i for f in rc.repeated_insert_setups([(e["i"], e["img"]) for e in es] + [(i, rec["img"])], thresh=rc.SETUP_MAX - SETUP_MARGIN)):
                fails.append("repeated_setup")
        return fails, worst


# ---------------------------------------------------------------- the search

def search(shots: list, plan: dict, variants, gate=None, *, k: int | None = None, rounds: int | None = None, render=None, cache_dir=None, scale: str = SCALE, fracs: tuple = FRACS,
           slots: int | None = None, src_files=SRC_FILES, deadline: float | None = None, confirm_frames: int = 0, log=print) -> dict:
    """Edit `shots` in place: each searchable shot becomes its best passing candidate. variants(shots, i, k, rnd) -> up to k NEW shot dicts (copies with other levers) for shot i; [] = this shot is not searched.
    deadline = time.time() by which the search AND the final confirm render (confirm_frames stills) must be done (SHOT_SEARCH_BUDGET seconds from now when not given; None = no limit): what cannot be afforded is not rendered, the best plan so far stays.
    Returns {"renders", "cached", "failed", "seconds", "stopped": why the clock ended the search, "shots": n searched, "changed": [...], "unresolved": [...]}"""
    t0 = time.time()
    gate = gate or HandsGate(float(os.environ.get("SHOT_SEARCH_SSIM", SSIM_TARGET)))
    k = k or int(os.environ.get("SHOT_SEARCH_K", "5"))
    rounds = rounds or int(os.environ.get("SHOT_SEARCH_ROUNDS", "4"))      # H19: round 0 renders ONLY the planner's own pick of every shot, rounds 1.. the variants of the shots still unresolved (3 rounds of candidates)
    render = render or stills_renderer
    slots = slots or int(os.environ.get("RENDER_SLOTS", "1") or 1)
    cache = Cache(Path(cache_dir) if cache_dir else Path(tempfile.gettempdir()) / "shot_search" / plan_hash(plan, src_files))
    if deadline is None and os.environ.get("SHOT_SEARCH_BUDGET"):
        deadline = t0 + float(os.environ["SHOT_SEARCH_BUDGET"])
    stats = {"renders": 0, "cached": 0, "failed": 0, "sec": 0.0, "frames": 0}
    n = len(shots)
    pool: dict = {i: [] for i in range(n)}      # shot index -> [candidate shot dicts], the planner's own first
    keys: dict = {i: [] for i in range(n)}
    unresolved: set = set()
    rep = {"changed": [], "unresolved": [], "rounds": 0}
    pick: dict = {}
    info: dict = {"fails": {}, "pred": {}}

    def reserve() -> float:
        """seconds the confirm render needs (one bundle; the stills split over the slots)"""
        return 0.0 if not confirm_frames else 6.0 + 1.25 * per_frame(stats) * confirm_frames / max(1, min(slots, confirm_frames // 3 or 1))

    def afford() -> int:
        """how many stills the clock still allows the search to render (all `slots` busy); 10**9 without a deadline"""
        if deadline is None:
            return 10 ** 9
        return max(0, int((deadline - time.time() - reserve() - 6.0) * max(1, slots) / per_frame(stats)))

    for rnd in range(rounds):
        want = range(n) if rnd == 0 else sorted(unresolved)
        batch = []
        for i in want:
            vs = [copy.deepcopy(shots[i])] if rnd == 0 else list(variants(shots, i, k, rnd))      # H19 (cocoa230, cloud 48927472942: 85 of the 100 renders of round 0 were variants of shots whose own pick the real render passes (tea228 / lemonade229 changed nothing), 1154 s, then round 1 could pay 15 of 19 candidates and shots 7 / 15 / 16 stayed repeated): the first round draws the planner's picks only, the budget goes to the shots that really fail
            for v in vs[:k + 1]:
                key = cand_key(v, scale, fracs)
                if key in keys[i]:
                    continue
                pool[i].append(v)
                keys[i].append(key)
                batch.append((key, v))
        if rnd >= 1 and not batch:
            break      # nothing left to search (no lever for the unresolved shots, or every candidate was tried)
        if deadline is not None and batch:
            room = afford() // max(1, len(fracs))
            if room < 2:
                rep["stopped"] = f"deadline before round {rnd} ({max(0, deadline - time.time()):.0f} s left, confirm needs {reserve():.0f} s)"
                break
            if len(batch) > room:
                rep["stopped"] = f"deadline in round {rnd}: {room} of {len(batch)} candidates affordable"
                batch = batch[:room]      # (a dropped candidate stays in the pool: the greedy pass only reads rendered ones)
        render_missing(plan, batch, cache, render, scale, fracs, slots, stats, deadline, reserve())
        pick, unresolved, info = _greedy(n, pool, keys, cache, gate, fracs)
        if hasattr(gate, "repaired"):      # Dec 10: a pick that fails ONLY a rule the autofix answers with a flag of its own (wall sign half cut -> sign hidden, bystander cut -> bystanders hidden) gets the flag now, is re-rendered and judged again
            fix = []
            for i in sorted(unresolved):
                c = pick.get(i)
                rp = gate.repaired(pool[i][c], info["fails"].get(i, [])) if c is not None else None
                if rp is not None:
                    key = cand_key(rp, scale, fracs)
                    if key not in keys[i]:
                        pool[i].append(rp)
                        keys[i].append(key)
                        fix.append((key, rp))
                        rep.setdefault("repaired", []).append(i)
            if fix:
                render_missing(plan, fix, cache, render, scale, fracs, slots, stats, deadline, reserve())
                pick, unresolved, info = _greedy(n, pool, keys, cache, gate, fracs)
        rep["pred"] = info["pred"]
        rep["rounds"] = rnd + 1
        log(f"[shot_search] round {rnd}: {len(batch)} candidates ({stats['renders']} rendered, {stats['cached']} cached, {stats['failed']} failed), unresolved {sorted(unresolved)}")
        if not unresolved or rep.get("stopped") or stats.get("skipped"):
            if stats.get("skipped") and not rep.get("stopped"):
                rep["stopped"] = f"deadline in round {rnd}"
            break
    if unresolved and hasattr(gate, "partners"):
        pick, unresolved, info = _joint(shots, variants, gate, n, pool, keys, cache, fracs, plan, render, scale, slots, stats, k, rounds, rep, pick, unresolved, info, afford, reserve, deadline, log)
        if unresolved:
            pick, unresolved, info = _replan(shots, gate, n, pool, keys, cache, fracs, plan, render, scale, slots, stats, rep, pick, unresolved, info, afford, reserve, deadline, log)
    for i, c in pick.items():
        if c != 0:
            rep["changed"].append(i)
            shots[i].clear()
            shots[i].update(copy.deepcopy(pool[i][c]))
    rep["unresolved"] = sorted(unresolved)
    rep.update({kk: vv for kk, vv in stats.items() if kk in ("renders", "cached", "failed", "skipped")}, seconds=round(time.time() - t0, 1), per_still=round(per_frame(stats), 1), shots=sum(1 for i in range(n) if len(pool[i]) > 1))
    return rep


def _score(bad: set, inf: dict) -> tuple:
    """(shots left unresolved, their repeat fails, all their fails): smaller is better"""
    return (len(bad), sum(_repeats(inf["fails"].get(x, [])) for x in bad), sum(len(inf["fails"].get(x, [])) for x in bad))


JOINT_PARTNERS_MAX = 6     # H25: with more unresolved shots the joint solve may pay for up to this many partners (the clock still limits it: afford())
JOINT_PARTNERS = 3         # earlier shots a still-repeated shot may drag into the joint solve (nearest picture first)


def _joint(shots, variants, gate, n, pool, keys, cache, fracs, plan, render, scale, slots, stats, k, rounds, rep, pick, unresolved, info, afford, reserve, deadline, log):
    """H20 (cocoa230, cloud 48933304400: shots 15 + 16 looked like shot 5 in every candidate, the search never moved shot 5 because the walk keeps an earlier shot's pick once it passes ALONE; the gate's autofix refused all 8 candidates of 15 / 16 by plan rules; 900 s of the budget stayed unused).
    A repeat is a PAIR: when shots stay unresolved, the earlier shots they repeat (HandsGate.partners: picture SSIM / composition) get candidates of their own, rendered with the time left, and the walk is re-run with a partner FORCED to each of its candidates (the rest picks as before, so every later shot is re-judged against the changed partner,
    joint_ok = no plan rule breaks). A forced candidate stays when it leaves fewer shots unresolved (then fewer repeat fails); partners are tried one after another, each on top of the ones kept. Generic: any kind of shot, any reel. -> (pick, unresolved, info)"""
    score = _score
    base = score(unresolved, info)
    if not base[1]:
        return pick, unresolved, info      # what is left is no repeat: a partner cannot cure it
    lists: list = []
    for u in sorted(unresolved):
        rec = info["recs"].get(u)
        if rec is None:
            continue
        try:
            like = gate.partners(u, rec, [info["recs"][j] for j in sorted(info["recs"]) if j < u])
        except Exception:  # noqa: BLE001
            like = []
        lists.append([j for j in like if j not in unresolved])
    part: list = []
    for rank in range(max((len(x) for x in lists), default=0)):      # H25 (fortune232: shots 9 / 11 / 13 took all 3 partner places with their partners 0 / 5 / 3, shot 19's partners 8 / 14 never got candidates): the most alike partner of EVERY unresolved shot first, then the second most alike...
        for x in lists:
            if rank < len(x) and x[rank] not in part:
                part.append(x[rank])
    part = part[:max(JOINT_PARTNERS, min(JOINT_PARTNERS_MAX, len(lists) + 1))]
    if not part:
        return pick, unresolved, info
    batch = []
    for p in part:
        for v in list(variants(shots, p, k, rounds + 1))[:k + 1]:
            key = cand_key(v, scale, fracs)
            if key not in keys[p]:
                pool[p].append(v)
                keys[p].append(key)
                batch.append((key, v))
    if deadline is not None and batch:
        room = afford() // max(1, len(fracs))
        if room < 2:
            rep["joint"] = f"partners {part}: no time ({max(0, deadline - time.time()):.0f} s left)"
            return pick, unresolved, info
        batch = batch[:room]
    render_missing(plan, batch, cache, render, scale, fracs, slots, stats, deadline, reserve())
    force: dict = {}
    best = (base, pick, unresolved, info)
    for p in part:
        tried = None
        for c in range(len(pool[p])):
            if c == pick.get(p, 0) or not cache.has(keys[p][c], fracs):
                continue
            jok = getattr(gate, "joint_ok", None)
            if jok is not None:      # H25 (fortune232, cloud 48971653059: the joint solve "moved" shots 0 / 3 / 5 and reported 9 / 11 / 13 resolved, but the walk REFUSED the forced candidates by a plan rule, dropped the shots, compared the later ones with nothing, and the final props kept the planner's own shot 0: changed [] and the gate saw 9 and 11 repeat shot 0 at 0.53 / 0.57): a partner candidate that breaks a plan rule in the running plan is not a move
                run = [copy.deepcopy(pool[x][force.get(x, pick.get(x, 0))]) if pool.get(x) else {} for x in range(n)]
                if not jok(run, p, pool[p][c]):
                    continue
            pk, bd, inf = _greedy(n, pool, keys, cache, gate, fracs, {**force, p: c})
            sc = score(bd, inf)
            if sc < best[0] and (tried is None or sc < tried[0]):
                tried = (sc, c, pk, bd, inf)
        if tried:
            force[p] = tried[1]
            best = (tried[0], tried[2], tried[3], tried[4])
            log(f"[shot_search] joint: partner {p} -> candidate {tried[1]}: unresolved {sorted(tried[3])}")
            if not tried[3]:
                break
    rep["joint"] = {"partners": part, "moved": sorted(force), "unresolved": sorted(best[2])}
    return best[1], best[2], best[3]


REPLAN_ROUNDS = 3          # H21: re-plans with the measured repeat pairs as forbidden constraints (each round adds the pairs the last render still shows)
REPLAN_PAIRS = 3           # earlier shots a still-repeated shot is forbidden to look like (HandsGate.partners, the most alike first)


def _replan(shots, gate, n, pool, keys, cache, fracs, plan, render, scale, slots, stats, rep, pick, unresolved, info, afford, reserve, deadline, log):
    """H21 (cocoa230, cloud 48937222524: shots 15 / 16 stayed repeats of 7 / 5 after the search and the joint stage had rendered 14 partner candidates; ~1500 s of the budget unused; the local levers cannot cure a cluster whose plan leaves no legal non-repeating combination).
    The repair is at the PLAN level: the pairs the render MEASURED as one picture (a still-repeated shot + the earlier shots it looks like, HandsGate.partners) become forbidden pairs of the allocator (framing_slots.assign_global(forbid=...): a pair must differ in size tier, measured camera height >= CELL_EL, or table class on another camera; mirror and head side ignored),
    the mids are re-allocated (first only the pair members free, then their neighbours, then every mid), ONLY the shots that changed are rendered, the walk is re-run with the new picks FORCED and judged with the gate's own checks; the re-plan stays only when it leaves fewer fails (_score), else the picks stay as they were. Generic: any reel, any style of mid. -> (pick, unresolved, info)"""
    from . import framing_slots as fsl
    from . import hands
    forbid: list = []
    for rnd in range(REPLAN_ROUNDS):
        base = _score(unresolved, info)
        if not base[1]:
            log(f"[shot_search] replan {rnd} skipped: no repeat fail is left among the unresolved shots {sorted(unresolved)}")
            break      # no repeat is left: a re-plan cannot cure the rest
        cur = [copy.deepcopy(pool[i][pick.get(i, 0)]) for i in range(n)]
        mids = fsl.mids_of(cur)
        for u in sorted(unresolved):
            rec = info["recs"].get(u)
            if rec is None or rec.get("kind") != "mid" or u not in mids:
                continue
            try:
                like = gate.partners(u, rec, [info["recs"][j] for j in sorted(info["recs"]) if j < u])
            except Exception:  # noqa: BLE001
                like = []
            forbid += [(j, u) for j in like[:REPLAN_PAIRS] if j in mids and (j, u) not in forbid]
        if not forbid:
            why = "no repeated MID to forbid: the unresolved shots are " + ", ".join(f"{u} ({(info['recs'].get(u) or {}).get('kind', '?')}/{str((cur[u].get('act') or {}).get('kind') or '')[len('hand_'):]})" for u in sorted(unresolved)[:12])      # H23 (paperplane226: no replan line at all, the 18 unresolved shots were throw wides + inserts, not mids): say why the re-plan did not run
            rep["replan"] = {"round": rnd, "result": why}
            log(f"[shot_search] replan {rnd} skipped: {why}")
            break
        pos = {i: k_ for k_, i in enumerate(mids)}
        seeds = {x for p in forbid for x in p}
        base_rules = getattr(gate, "plan_base", None)
        trial, changed = None, []
        for reach_ in (0, 2, len(mids)):      # who may move: the pair members only, + the mids 2 places around them, then every mid
            free = {i for i in mids if any(abs(pos[i] - pos[s]) <= reach_ for s in seeds)}
            t = copy.deepcopy(cur)
            if not fsl.assign_global(t, forbid=forbid, free=free):
                continue
            if base_rules is not None and hands.plan_rule_fails(t) - base_rules:
                continue      # the allocator keeps its own rules; a plan rule the original plan did not break is a worse plan
            ch = [i for i in mids if any(t[i]["act"]["arg"].get(x) != cur[i]["act"]["arg"].get(x) for x in ("view", "slot", "lay"))]
            if ch:
                trial, changed = t, ch
                break
        if trial is None:
            rep["replan"] = {"round": rnd, "pairs": forbid, "result": "no legal allocation"}
            break
        batch = []
        for i in changed:
            v = trial[i]
            key = cand_key(v, scale, fracs)
            if key not in keys[i]:
                pool[i].append(v)
                keys[i].append(key)
                batch.append((key, v))
        if deadline is not None and batch:
            room = afford() // max(1, len(fracs))
            if room < len(batch):
                rep["replan"] = {"round": rnd, "pairs": forbid, "changed": changed, "result": f"no time ({max(0, deadline - time.time()):.0f} s left, {len(batch)} shots to draw)"}
                break
        render_missing(plan, batch, cache, render, scale, fracs, slots, stats, deadline, reserve())
        force = {i: pick.get(i, 0) for i in range(n)}
        for i in changed:
            force[i] = keys[i].index(cand_key(trial[i], scale, fracs))
        joint_ok, gate.joint_ok = getattr(gate, "joint_ok", None), None      # (the plan rules were checked on the whole re-plan above)
        try:
            pk, bd, inf = _greedy(n, pool, keys, cache, gate, fracs, force)
        finally:
            gate.joint_ok = joint_ok
        sc = _score(bd, inf)
        log(f"[shot_search] replan {rnd}: forbidden pairs {forbid}, shots moved {changed}: unresolved {sorted(unresolved)} -> {sorted(bd)} (score {base} -> {sc})")
        rep["replan"] = {"round": rnd, "pairs": forbid, "changed": changed, "unresolved": sorted(bd), "kept": sc < base}
        if sc < base:
            pick, unresolved, info = pk, bd, inf
            if not unresolved:
                break
    return pick, unresolved, info


REPEAT_RULES = ("repeated_shot", "same_framing", "repeated_composition", "repeated_object", "repeated_setup", "repeated_crop")


def _repeats(fails: list) -> int:
    """how many of a candidate's failed rules are repeat rules (a repeated picture is the one fault no later stage can mend blind)"""
    return sum(1 for f in fails if f in REPEAT_RULES)


def _greedy(n: int, pool: dict, keys: dict, cache: Cache, gate, fracs: tuple, force: dict | None = None):
    """walk the shots in order; every shot takes its best candidate judged against the shots already taken. -> ({shot: candidate index}, {shots left with no passing candidate}, {"fails": {shot: [rules of its pick]}, "pred": {shot: the slot prediction check}})"""
    from . import framing_slots
    earlier: list = []
    pick, bad = {}, set()
    info: dict = {"fails": {}, "pred": {}, "recs": {}}      # recs: the picked candidate's record per shot (partners() reads them)
    force = force or {}      # H20: shot -> candidate index the walk MUST take there (the joint solve of a repeated shot and the earlier shot it repeats)
    cur = [copy.deepcopy(pool[x][0]) if pool.get(x) else {} for x in range(n)]      # Dec 11 (ported from LIVE f0f121fe): the plan as the walk has it so far = the picks taken + the planner's own pick of every shot still to come
    joint_ok = getattr(gate, "joint_ok", None)
    for i in range(n):
        evs = []
        for c, key in enumerate(keys[i]):
            if not cache.has(key, fracs):
                continue
            if i in force and c != force[i] and cache.has(keys[i][force[i]], fracs):
                continue
            if c and joint_ok is not None and i not in force and not joint_ok(cur, i, pool[i][c]):      # (H25: a FORCED shot is checked by the caller; refusing it here dropped the shot from the walk and the later shots were never compared with it) a candidate that is fine ALONE can break a PLAN rule together with the other picks (cocoa230: mids 12 / 15 / 16 repeated compositions of mids 5 / 1, inserts repeated objects): refused here, never picked and reverted later
                continue
            probes = cache.probes(key)
            sh = pool[i][c]
            rec = {"i": i, "shot": sh, "probes": probes, "img": str(cache.img(key, fracs[-1]))}
            rec["kind"] = gate.kind(sh, probes)
            sf = gate.shot_fails(probes, sh, cache.prefix(key))
            rf, worst = gate.repeat(i, rec, earlier)
            fails = [x["rule"] for x in sf] + rf
            rec["fails"] = fails
            evs.append((c, not fails, len(fails), round(worst, 3), rec))
            if c == 0 and not fails:
                break      # the planner's own choice passes with the margin: keep it
        if not evs:
            continue
        good = [e for e in evs if e[1]]
        best = good[0] if good and good[0][0] == 0 else min(good, key=lambda e: (e[3], e[0])) if good else min(evs, key=lambda e: (_repeats(e[4]["fails"]), e[2], e[3], e[0]))      # H18: no candidate passes everything: the one with NO repeat rule failed wins before the one with the fewest fails (cocoa230: shots 7 / 15 / 16 stayed unresolved with their repeat, a candidate with one preview-noise fail more but no repeat lost to it)
        pick[i] = best[0]
        cur[i] = pool[i][best[0]]
        earlier.append(best[4])
        info["fails"][i] = best[4]["fails"]
        info["recs"][i] = best[4]
        pc = framing_slots.check_predicted(best[4]["shot"], best[4]["probes"])
        if pc:
            info["pred"][i] = pc
        if not best[1]:
            bad.add(i)
    return pick, bad, info


# ---------------------------------------------------------------- HANDS-ON levers

def _facemap():
    from . import facemap
    return facemap


def _pal(plan: dict) -> list:
    th = plan.get("hands") or {}
    out = []
    for q in (th.get("mat"), th.get("accent"), th.get("accent2"), th.get("table"), th.get("top")):
        if q and q not in out:
            out.append(q)
    return out


def hands_variants_fn(plan: dict):
    """variants() for the HANDS-ON planner.
    A result (_mid) shot: candidates SPAN DIFFERENT HEAD SLOTS (framing_slots.candidates: size tier x height x x, each reached by arg.dolly / arg.pan from a camera of his side, unlike the 3 mids the gate compares with); the place, table layout and surface vary too.
    An insert: other cameras AND other hand steps (arg.sub: the next step whose object no earlier insert showed; the gate's repeated_objects cannot be cured by a camera); in round 2 a result shot instead (the hero doing the act at the counter, another kind of picture)."""
    from . import framing_slots as fsl
    from . import hands, hands_obj
    pal = _pal(plan)
    tried: dict = {}

    def room(c: dict, rng, view: str, spots: list) -> None:
        a = c["act"]
        sp = rng.choice([x for x in spots if hands.spot_ok(x, view)] or spots)
        a["arg"].update(spot=sp, lay=rng.choice(hands.LAYS[sp]), surf=rng.choice(hands.SURFS))
        a["at"] = list(hands.SPOT_AT[sp])

    def sub_off(base: str, sub: str) -> float:
        return float(hands.INS_OFF_SUB.get((base, sub), hands.INS_OFF.get(base, 0)))

    from . import hands_look
    look = hands_look.Look(plan.get("hands") or {})
    ins_tried: dict = {}

    def ins_room(c: dict, shots: list, i: int, view: str, base: str, rng, spots: list) -> None:
        """Dec 11 (cocoa230 9 vs 6 / 11 vs 9, histogram intersection 0.66 > 0.62): an insert's place + table layout + surface + backdrop come from the CALIBRATED look (hands.pick_ins_look: the gate's own histogram metric against every insert inside the repeat window), never a random draw;
        every candidate of one shot excludes the looks the earlier candidates took. No calibrated look for this brand = the random draw."""
        near, seen, hist = [], [], []
        for j, sj in enumerate(shots):
            kj = str((sj.get("act") or {}).get("kind") or "")
            aj = (sj.get("act") or {}).get("arg") or {}
            if j == i or not kj.startswith(hands.ACT_PREFIX) or kj.endswith("_mid") or not aj.get("spot"):
                continue
            seen.append(hands.ins_key(aj, sj["view"]))
            if j < i:
                hist.append(aj["spot"])
            if abs(j - i) < hands.INS_WINDOW:
                h = look.look(sj["view"], aj["spot"], aj.get("surf"), aj.get("bg"))
                if h is not None:
                    near.append(h)
        ex = ins_tried.setdefault(i, set())
        pl = hands.pick_ins_look(look, view, near, seen, hist, list(hands.STEP_SPOTS.get(base) or hands.SPOT_AT), {}, {}, pal, False, tuple(ex))
        if pl is None:
            room(c, rng, view, spots)
            return
        sp, lay, sf, bg, _ms = pl
        ex.add((sp, sf, bg))
        a = c["act"]
        a["arg"].update(spot=sp, lay=lay, surf=sf)
        a["at"] = list(hands.SPOT_AT[sp])
        if bg:
            a["arg"]["bg"] = bg
        else:
            a["arg"].pop("bg", None)

    def variants(shots: list, i: int, k: int, rnd: int) -> list:
        s = shots[i]
        a = s.get("act") or {}
        kind = str(a.get("kind") or "")
        if not kind.startswith(hands.ACT_PREFIX) or not a.get("arg"):
            return []
        if kind == "hand_throw_mid":      # H23 (paperplane226: 14 of 30 shots were throws and NONE had a lever, so 15 repeats stayed): a throw's wide result moves to another camera + head slot (the allocator's own rows: every mid and throw), and in a later round it may become a glide close-up
            return wide_variants(shots, i, k, rnd)
        mid = kind.endswith("_mid")
        base = (kind[:-4] if mid else kind)[len(hands.ACT_PREFIX):]
        rng = random.Random(f"{i}:{rnd}:{kind}:{hashlib.sha1(json.dumps(a.get('arg', {}).get('line', '')).encode()).hexdigest()[:6]}")
        spots = list(hands.STEP_SPOTS.get(base) or hands.SPOT_AT)
        mids = fsl.mids_of(shots)

        def box(j):
            ar = shots[j]["act"]["arg"]
            return tuple(ar["slot"]) if ar.get("slot") else hands.head_box(ar["view"], int(ar["hs"]), ar.get("dolly") or 1.0, ar.get("pan"))

        def slot_choices(hs: int, kk: int, avoid: set) -> list:
            views = [v for v in hands.mid_cands(hs, [], (), base) if hands.pour_side_ok(v) or base != "pour"]
            rng.shuffle(views)
            return fsl.candidates(views, hs, [box(j) for j in mids if j < i], kk, [box(j) for j in mids if j > i][:fsl.LOOKBACK], avoid)

        out = []
        if mid:
            hs0 = int(a["arg"].get("hs", -1))
            av = tried.setdefault(i, {(a["arg"].get("view"), tuple(a["arg"].get("slot") or ()))})
            own_s = tuple(a["arg"].get("slot") or ())      # Dec 11: with more mid cameras several reach the shot's OWN head slot: the same composition, so the same verdict: never a candidate
            chs = [(hs0, ch) for ch in slot_choices(hs0, k + 2, av) if tuple(ch["slot"]) != own_s]
            chs += [(-hs0, ch) for ch in slot_choices(-hs0, 1, av)][:max(0, k - len(chs)) or 1]
            for hs, ch in chs[:k]:
                av.add((ch["view"], tuple(ch["slot"])))
                c = copy.deepcopy(s)
                fsl.apply(c, ch)
                c["act"]["arg"]["hs"] = hs
                room(c, rng, ch["view"], spots)
                out.append(c)
            return out
        arg0 = a["arg"]
        sub0 = str(arg0.get("sub") or "")
        pkg = str(arg0.get("pkg") or "")
        txt = (str(arg0.get("line") or "") + " " + str(arg0.get("obj") or "")).lower()
        subs = [x for x in hands.subs_for(base, txt, str(arg0.get("vessel") or "")) if x and x != sub0]
        used_subs = {str((shots[j]["act"].get("arg") or {}).get("sub") or "") for j in range(len(shots)) if j != i and str(shots[j]["act"]["kind"]) == kind}
        subs.sort(key=lambda x: (x in used_subs, rng.random()))      # the step no other insert of this act showed first
        cur_v = (arg0.get("view"), 0)

        def views_for(sub: str) -> list:
            vs = [(v, 0) for v in hands._views_for(kind, False, sub or "") if hands.view_ok(v) and hands.insert_ok(v, base) and not (sub and hands_obj.fore_bad(v, base, sub, pkg))]
            if base == "pour":
                vs = [(v, h) for v, h in vs if hands.pour_side_ok(v)] or vs
            vs = [x for x in vs if x != cur_v]
            rng.shuffle(vs)
            return vs

        views, used_v = views_for(sub0), set()
        for n in range(k):
            sub = subs[(n // 2) % len(subs)] if (subs and n % 2 == 1) else sub0
            vs = views_for(sub) if sub != sub0 else views
            if not vs:
                continue
            v, hs = next((x for x in vs if x[0] not in used_v), vs[n % len(vs)])
            used_v.add(v)
            c = copy.deepcopy(s)
            ca = c["act"]
            arg = ca["arg"]
            arg.update(view=v, cam=[list(p) for p in _facemap().VIEWS[v]], ks=hands.insert_setup(v, base)[0])
            arg.pop("pan", None)
            arg.pop("dolly", None)
            if sub != sub0:
                arg["sub"] = sub
                ca["off"] = sub_off(base, sub)
                arg["t0"] = float(ca["off"])
            c["view"] = v
            if look.ok:
                ins_room(c, shots, i, v, base, rng, spots)
            else:
                room(c, rng, v, spots)
                bg = rng.choice(pal) if pal else None
                if bg:
                    arg["bg"] = bg
                else:
                    arg.pop("bg", None)
            if base in hands.INS_PHASE and sub != "glide" and n >= 1:      # H23: the same object at another PHASE of the act (another pose = another crop and extent: repeated_shot / repeated_object of a run of inserts of one object)
                ph_step, ph_n = hands.INS_PHASE[base]
                off0_ = sub_off(base, sub)
                cur_ph = round(float(a.get("off") or 0) / ph_step) % ph_n
                ca["off"] = round(min(off0_ + ph_step * ((cur_ph + n) % ph_n), max(off0_, 2.9 - s["n"] / 30)), 3)
                arg["t0"] = float(ca["off"])
            out.append(c)
        if rnd >= 1 and base != "throw":      # every hand step of this piece shows an object an earlier insert showed: the piece is a result shot (the hero at the counter doing the act)
            prev = [j for j in mids if j < i]
            hs0 = -int(shots[prev[-1]]["act"]["arg"].get("hs", 1)) if prev else -1
            for ch in slot_choices(hs0, 1, tried.setdefault(i, set()))[:1]:
                c = copy.deepcopy(s)
                ca = c["act"]
                ca["kind"] = hands.ACT_PREFIX + base + "_mid"
                ca["off"] = 0
                for q in ("ks", "bg", "size", "pan", "dolly"):
                    ca["arg"].pop(q, None)
                ca["arg"]["sub"] = hands.MID_SUB.get(sub0, sub0)
                ca["arg"]["hs"] = hs0
                ca["arg"]["noextra"] = 1
                fsl.apply(c, ch)
                room(c, rng, ch["view"], spots)
                out.append(c)
        return out

    def wide_variants(shots: list, i: int, k: int, rnd: int) -> list:
        s = shots[i]
        a = s["act"]
        rng = random.Random(f"w{i}:{rnd}:{hashlib.sha1(json.dumps(a.get('arg', {}).get('line', '')).encode()).hexdigest()[:6]}")
        rows = sorted(set(fsl.mids_of(shots)) | set(fsl.throws_of(shots)))

        def box(j):
            ar = shots[j]["act"]["arg"]
            return tuple(ar["slot"]) if ar.get("slot") else hands.head_box(ar["view"], int(ar.get("hs", -1)), ar.get("dolly") or 1.0, ar.get("pan"))

        views = list(hands.WIDE_VIEWS)
        rng.shuffle(views)
        av = tried.setdefault(i, {(a["arg"].get("view"), tuple(a["arg"].get("slot") or ()))})
        own = tuple(a["arg"].get("slot") or ())
        chs = [ch for ch in fsl.candidates(views, -1, [box(j) for j in rows if j < i], k + 2, [box(j) for j in rows if j > i][:fsl.LOOKBACK], av, kind="throw") if tuple(ch["slot"]) != own]
        out = []
        for ch in chs[:k]:
            av.add((ch["view"], tuple(ch["slot"])))
            c = copy.deepcopy(s)
            fsl.apply(c, ch)
            out.append(c)
        nxt = shots[i + 1]["act"].get("arg") if i + 1 < len(shots) and (shots[i + 1].get("act") or {}).get("arg") else None
        if rnd >= 1 and nxt is not None and nxt.get("line") == a["arg"].get("line"):      # not the sentence's last piece: it may be the plane gliding alone (a close-up) instead of one more wide of the same flight
            vs = [v for v in hands._views_for("hand_throw", False, "") if hands.view_ok(v) and hands.insert_ok(v, "throw")]
            rng.shuffle(vs)
            for v in vs[:1]:
                c = copy.deepcopy(s)
                ca = c["act"]
                ca["kind"] = "hand_throw"
                ca["off"] = 0
                for q in ("slot", "dolly", "pan", "hs", "noextra"):
                    ca["arg"].pop(q, None)
                ca["arg"].update(view=v, cam=[list(p) for p in _facemap().VIEWS[v]], ks=hands.insert_setup(v, "throw")[0], sub="glide", t0=0.0, dur=round(s["n"] / 30, 3), size="wide")
                c["view"] = v
                if look.ok:
                    ins_room(c, shots, i, v, "throw", rng, list(hands.STEP_SPOTS.get("throw") or hands.SPOT_AT))
                else:
                    room(c, rng, v, list(hands.STEP_SPOTS.get("throw") or hands.SPOT_AT))
                out.append(c)
        return out

    return variants


def run_hands(shots: list, plan: dict, **kw) -> dict:
    """the HANDS-ON shot search on a planned shot list (edits `shots`); never raises: a failure leaves the plan as it was"""
    try:
        from . import hands
        gate = HandsGate(float(os.environ.get("SHOT_SEARCH_SSIM", SSIM_TARGET)))
        base = hands.plan_rule_fails(shots)      # what the planner's own plan breaks already (not the search's fault)

        def joint_ok(cur: list, i: int, cand: dict) -> bool:
            """Dec 11 (ported from LIVE f0f121fe): the candidate in the running plan (picks taken + the planner's later picks) breaks no plan rule the planner's own plan did not break: object clashes between inserts, composition repeats of mids, hands_problems"""
            old = cur[i]
            cur[i] = cand
            try:
                return not (hands.plan_rule_fails(cur) - base)
            except Exception:  # noqa: BLE001
                return True
            finally:
                cur[i] = old

        gate.joint_ok = joint_ok
        gate.plan_base = base
        return search(shots, plan, hands_variants_fn(plan), gate, **kw)
    except Exception as e:  # noqa: BLE001
        print(f"[shot_search] skipped: {type(e).__name__}: {e}", flush=True)
        return {"skipped": str(e)}


def main(argv: list) -> int:
    props = json.loads(Path(argv[0]).read_text(encoding="utf-8"))
    rep = run_hands(props["ah"]["shots"], props["plan"])
    out = Path(argv[1] if len(argv) > 1 else argv[0])
    out.write_text(json.dumps(props), encoding="utf-8")
    print(json.dumps(rep))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
