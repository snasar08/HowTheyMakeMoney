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
BUILD (Dec 10, build-room): BuildGate + build_variants_fn(): the candidates of a room shot are the other camera slots (size class x side x zone x hero position), BOTH gate frames (25% / 60%, qg.auto_frames' rule) are rendered, the verdict
comes from check() / check_build() / check_framing() (occlusion, back_only, face_covered, face_hidden, text ...) plus repeated_shots / repeated_samples / same_zone / same_framing against the shots already chosen. LAZY: round 0 renders only the planner's own picks, the later rounds
render K fresh candidates for the shots that still fail (a reel costs ~50 stills + 10 per failing shot, not 5 per shot).
Env: SHOT_SEARCH=0 turns it off (toon.ah_shots); SHOT_SEARCH_K (candidates per shot, 5), SHOT_SEARCH_ROUNDS (2), SHOT_SEARCH_SSIM (0.40), RENDER_SLOTS (parallel stills processes).
"""
from __future__ import annotations

import copy
import hashlib
import json
import os
import random
import statistics
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager, nullcontext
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
HOPELESS = 0.8             # a candidate lens whose predicted head box is closer than this (gate units; 1.0 = the gate's own limit) to a neighbour's is the same picture: never rendered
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


def cand_key(shot: dict, scale: str, offs: tuple) -> str:
    s = {k: v for k, v in shot.items() if k not in ("a", "sent")}
    return hashlib.sha1((json.dumps(s, sort_keys=True, default=str) + f"|{scale}|{offs}").encode()).hexdigest()[:16]


class Cache:
    """<dir>/<key>_<j>.jpg (j = the candidate's j-th probed frame) + <key>.json (the probes, frame field = j). Missing = not rendered."""

    def __init__(self, root: Path):
        self.root = root
        root.mkdir(parents=True, exist_ok=True)

    def img(self, key: str, j) -> Path:
        return self.root / f"{key}_{j}.jpg"

    def has(self, key: str, n: int) -> bool:
        return (self.root / f"{key}.json").exists() and all(self.img(key, j).exists() for j in range(n))

    def probes(self, key: str) -> list:
        return json.loads((self.root / f"{key}.json").read_text(encoding="utf-8"))

    def prefix(self, key: str) -> str:
        return str(self.root / f"{key}_")


def per_frame(stats: dict) -> float:
    """seconds one still costs on ONE slot (measured over the renders so far; 12 s before the first: the cloud's software GL does 8-14 s)"""
    return stats["sec"] / stats["frames"] if stats.get("frames") else 12.0


def render_missing(plan: dict, cands: list, cache: Cache, render, scale: str, frames_of, slots: int, stats: dict, deadline: float | None = None, reserve: float = 0.0) -> None:
    """cands: [(key, shot)] not in the cache yet, IN PRIORITY ORDER. Chunks of CHUNK candidates (6 under a deadline: the clock is checked before every chunk), up to `slots` stills processes at once. frames_of(shot) -> the probed frames as offsets from the shot's start.
    A chunk that would end after deadline - reserve is not rendered (stats["skipped"]). (Dec 11: ported from style-s2, a cloud job must end < 45 min)"""
    todo = []
    seen = set()
    for key, sh in cands:
        if key in seen:
            continue
        seen.add(key)
        if cache.has(key, len(frames_of(sh))):
            stats["cached"] += 1
        else:
            todo.append((key, sh))
    size = max(3, min(CHUNK if deadline is None else 6, -(-len(todo) // max(1, slots)))) if todo else CHUNK
    chunks = [todo[i:i + size] for i in range(0, len(todo), size)]

    def one(ci_chunk):
        ci, chunk = ci_chunk
        nfr = sum(len(frames_of(sh)) for _k, sh in chunk)
        if deadline is not None and time.time() + 4.0 + per_frame(stats) * nfr + reserve > deadline:      # this chunk and the confirm render would end after the deadline: leave it (the best plan so far stays)
            return 0, len(chunk), True
        t0 = time.time()
        a, laid, fr, offs = 0, [], [], []
        for key, sh in chunk:
            s = copy.deepcopy(sh)
            s["a"] = a
            laid.append(s)
            offs.append([int(o) for o in frames_of(s)])
            fr.append([a + o for o in offs[-1]])
            a += int(s["n"])
        pre = str(Path(tempfile.gettempdir()) / "shot_search_run" / f"{os.getpid()}_{ci}_{int(time.time())}" / "r_")
        probes = render(plan, laid, [f for g in fr for f in g], pre, scale)
        by = {p.get("f"): p for p in probes}
        n_ok = 0
        for (key, _sh), frames, off in zip(chunk, fr, offs):
            imgs = [Path(f"{pre}{f}.jpg") for f in frames]
            if all(i.exists() for i in imgs) and all(f in by for f in frames):
                for j, i in enumerate(imgs):
                    i.replace(cache.img(key, j))
                (cache.root / f"{key}.json").write_text(json.dumps([dict(by[f], f=j, off=o) for j, (f, o) in enumerate(zip(frames, off))]), encoding="utf-8")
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

    def __init__(self, ssim_target: float = SSIM_TARGET):
        self.target = ssim_target

    def frames_of(self, shot: dict) -> list:
        return [int(shot["n"] * f) for f in FRACS]

    def kind(self, shot: dict, probes: list) -> str:
        return "insert" if any(p.get("rig") for p in probes) else "mid"

    def shot_fails(self, probes: list, shot: dict, prefix: str, imgs: list | None = None) -> list:
        from . import quality_gates as qg
        pr = [dict(p, shot=0) for p in probes]
        sh = [shot]
        return qg.check_hands(pr, sh) + qg.check_held(pr, sh) + qg.check_props(pr, sh) + qg.check_face_cut(pr) + qg.check_person_cut(pr) + qg.check_object_pixels(pr, prefix)

    def repeat(self, i: int, rec: dict, earlier: list, tight: bool = True) -> tuple:
        """-> (fails [rule strings], worst SSIM against the earlier shots of its kind). tight = with the margin (the planner's target); False = the gate's own thresholds (what really fails)"""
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
            if rc.repeated_shots([(e["i"], e["img"]) for e in es] + [(i, rec["img"])], thresh=self.target if tight else rc.SSIM_MAX):
                fails.append("repeated_shot")
            prev = [dict(p, shot=e["i"]) for e in es[-qg.FRAME_LOOKBACK:] for p in e["probes"]]
            with (_tight(qg, rc) if tight else nullcontext()):
                fr = [f for f in qg.check_framing(prev + [dict(p, shot=i) for p in rec["probes"]]) if f["rule"] == "same_framing" and f["shot"] == i]
            if fr:
                fails.append("same_framing")
        else:
            es = [e for e in earlier if e["kind"] == "insert"]
            box = (mine.get("obj") or {}).get("box")
            ins = [(e["i"], e["img"], (e["probes"][-1].get("obj") or {}).get("box")) for e in es] + [(i, rec["img"], box)]
            if rc.repeated_inserts(ins, thresh=self.target if tight else rc.SSIM_MAX):
                fails.append("repeated_shot")
            if box:
                a = rc._crop_gray(rec["img"], box)
                for e in es:
                    eb = (e["probes"][-1].get("obj") or {}).get("box")
                    if eb:
                        worst = max(worst, rc.ssim(a, rc._crop_gray(e["img"], eb)))
            kind = lambda sh: str((sh.get("act") or {}).get("kind") or "")
            sz = [(e["i"], kind(e["shot"]), (e["probes"][-1].get("obj") or {}).get("wsize")) for e in es] + [(i, kind(rec["shot"]), (mine.get("obj") or {}).get("wsize"))]
            if rc.repeated_objects(sz, h_tol=rc.OBJ_HEIGHT_TOL * (OBJ_MARGIN if tight else 1), w_tol=rc.OBJ_WIDTH_TOL * (OBJ_MARGIN if tight else 1)):
                fails.append("repeated_object")
            if rc.repeated_insert_setups([(e["i"], e["img"]) for e in es] + [(i, rec["img"])], thresh=rc.SETUP_MAX - (SETUP_MARGIN if tight else 0)):
                fails.append("repeated_setup")
        return fails, worst


# ---------------------------------------------------------------- the search

def search(shots: list, plan: dict, variants, gate=None, *, k: int | None = None, rounds: int | None = None, render=None, cache_dir=None, scale: str = SCALE,
           slots: int | None = None, src_files=SRC_FILES, lazy: bool = False, deadline: float | None = None, confirm_frames: int = 0, log=print) -> dict:
    """Edit `shots` in place: each searchable shot becomes its best passing candidate. variants(shots, i, k, rnd) -> up to k NEW shot dicts (copies with other levers) for shot i; [] = this shot is not searched.
    lazy: round 0 renders only the planner's own picks, later rounds only the shots that still fail (a reel costs one still set + the failing shots' candidates).
    deadline = time.time() by which the search AND the final confirm render (confirm_frames stills) must be done (SHOT_SEARCH_BUDGET seconds from now when not given; None = no limit): what cannot be afforded is not rendered, the best plan so far stays.
    Returns {"renders", "cached", "failed", "seconds", "stopped": why the clock ended the search, "shots": n searched, "changed": [...], "unresolved": [...]}"""
    t0 = time.time()
    gate = gate or HandsGate(float(os.environ.get("SHOT_SEARCH_SSIM", SSIM_TARGET)))
    k = k or int(os.environ.get("SHOT_SEARCH_K", "5"))
    rounds = rounds or int(os.environ.get("SHOT_SEARCH_ROUNDS", "2"))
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
    hard: set = set()
    frames_of = gate.frames_of

    def reserve() -> float:
        """seconds the confirm render needs (one bundle; the stills split over the slots)"""
        return 0.0 if not confirm_frames else 6.0 + 1.25 * per_frame(stats) * confirm_frames / max(1, min(slots, confirm_frames // 3 or 1))

    def afford() -> int:
        """how many stills the clock still allows the search to render (all `slots` busy); 10**9 without a deadline"""
        if deadline is None:
            return 10 ** 9
        return max(0, int((deadline - time.time() - reserve() - 6.0) * max(1, slots) / per_frame(stats)))

    if hasattr(gate, "bind"):      # Dec 11 (B5): the plan-time pixel preview (plan_pix): both gate frames + the probe of every candidate drawn IN ITS SLOT, before the expensive renders
        gate.bind(plan, shots, slots, lambda: (deadline, reserve() if deadline is not None else 0.0))
    cur = shots      # what the variants see: the planner's list, from round 1 on (variants.wants_current) the list WITH the picks so far + their measured head boxes (variants.heads)
    for rnd in range(rounds):
        want = range(n) if rnd == 0 else sorted(unresolved)
        batch, added, per = [], set(), {}
        order = list(want if rnd == 0 else sorted(want, key=lambda x: (x not in hard, x)))      # Dec 11: the shots that still fail the gate's OWN thresholds are served first, the rest by index
        more = 2 if (rnd > 0 and getattr(gate, "can_preview", lambda: False)()) else 1      # (a preview costs ~3 s, a rendered candidate ~30 s: twice the candidates are asked for, the preview keeps the k best and drops the ones that repeat a neighbour)
        vs_all = {i: ([copy.deepcopy(shots[i])] if rnd == 0 else []) + (list(variants(cur, i, k * more - 1 if rnd == 0 else k * more, rnd)) if not (lazy and rnd == 0) else []) for i in order}
        if rnd == 0 and hasattr(gate, "preview"):
            gate.preview([(i, vs_all[i][0]) for i in range(n) if vs_all.get(i)])      # the planner's own picks in their slots (all of them: a pick is judged against its neighbours' pictures as the reel has them)
        elif rnd > 0 and hasattr(gate, "prescreen") and vs_all:
            vs_all = gate.prescreen(vs_all, lambda j: (pool[j][pick[j]] if j in pick and pool.get(j) else (pool[j][0] if pool.get(j) else shots[j])), k)
        for i in order:
            vs = vs_all.get(i, [])
            for v in vs[:k + 1]:
                key = cand_key(v, scale, tuple(frames_of(v)))
                if key in keys[i]:
                    continue
                pool[i].append(v)
                keys[i].append(key)
                batch.append((key, v))
                per.setdefault(i, []).append((key, v))
                if rnd > 0 or len(pool[i]) > 1:
                    added.add(i)
        if rnd == 0 and not lazy and not any(len(pool[i]) > 1 for i in range(n)):
            break      # nothing to search (no lever for any shot)
        if rnd > 0 and not added:
            break      # the shots left have no fresh candidate: nothing more to render
        if rnd > 0 and deadline is not None and batch:
            room = afford() // max(1, len(frames_of(batch[0][1])))
            if room < 2:
                rep["stopped"] = f"deadline before round {rnd} ({max(0, deadline - time.time()):.0f} s left, confirm needs {reserve():.0f} s)"
                break
            if len(batch) > room:
                rep["stopped"] = f"deadline in round {rnd}: {room} of {len(batch)} candidates affordable"
                batch = fair_share(per, room)      # Dec 11 (cloud 48761807554, IKEA: 21 of 65 candidates unaffordable, ALL of them the last shots' - 19, 20, 21 stayed failing): every shot gets one candidate before any gets a second (the batch used to be cut at the index where the money ran out)
                # (a dropped candidate stays in the pool: the greedy pass only reads rendered ones)
        render_missing(plan, batch, cache, render, scale, frames_of, slots, stats, deadline, reserve())
        pick, unresolved, hard = _greedy(n, pool, keys, cache, gate, frames_of, shots)
        if getattr(variants, "wants_current", False):
            cur = [copy.deepcopy(pool[i][pick[i]]) if i in pick else shots[i] for i in range(n)]
            variants.heads = _measured_heads(pick, keys, cache)
        rep["rounds"] = rnd + 1
        log(f"[shot_search] round {rnd}: {len(batch)} candidates ({stats['renders']} rendered, {stats['cached']} cached, {stats['failed']} failed), unresolved {sorted(unresolved)}")
        if not unresolved or rep.get("stopped") or stats.get("skipped"):
            if stats.get("skipped") and not rep.get("stopped"):
                rep["stopped"] = f"deadline in round {rnd}"
            break
    for i, c in pick.items():
        if c != 0:
            rep["changed"].append(i)
            shots[i].clear()
            shots[i].update(copy.deepcopy(pool[i][c]))
    rep["unresolved"] = sorted(unresolved)
    rep["failing"] = sorted(hard)
    rep.update({kk: vv for kk, vv in stats.items() if kk in ("renders", "cached", "failed", "skipped")}, seconds=round(time.time() - t0, 1), per_still=round(per_frame(stats), 1), shots=sum(1 for i in range(n) if len(pool[i]) > 1))
    return rep


def fair_share(per: dict, room: int) -> list:
    """per = {shot: [(key, candidate)] best first, shots in priority order}: `room` candidates, taken round-robin (every shot's best first, then every shot's second ...), so a short budget is spread over every failing shot instead of served to the first few"""
    out, depth = [], 0
    while len(out) < room and any(len(v) > depth for v in per.values()):
        for v in per.values():
            if len(v) > depth and len(out) < room:
                out.append(v[depth])
        depth += 1
    return out


def _measured_heads(pick: dict, keys: dict, cache: Cache) -> dict:
    """{shot: (cx, cy, r)}: the head box the renderer MEASURED for every shot's pick (the planner's model is off by up to 0.1 NDC on acts where he moves; quality_gates.shot_heads, the gate's own median)"""
    from . import quality_gates as qg
    out = {}
    for i, c in pick.items():
        try:
            h = qg.shot_heads([dict(p, shot=i) for p in cache.probes(keys[i][c])]).get(i)
        except Exception:  # noqa: BLE001
            h = None
        if h:
            out[i] = h
    return out


REPEAT_RULES = ("repeated_shot", "same_framing", "repeated_composition", "repeated_object", "repeated_setup", "repeated_crop")


def _repeats(fails: list) -> int:
    """how many of a candidate's failed rules are repeat rules (Dec 11, B15 from HANDS H18: a repeated picture is the one fault no later stage can mend blind)"""
    return sum(1 for f in fails if f in REPEAT_RULES)


def _greedy(n: int, pool: dict, keys: dict, cache: Cache, gate, frames_of, base: list | None = None):
    """walk the shots in order; every shot takes its best candidate judged against the shots already taken. A candidate is GOOD when it passes with the margin (tight); a shot whose only candidates fail the margin but pass the gate's own
    thresholds keeps the best of them. -> ({shot: candidate index}, {shots left with no candidate that passes the margin: they get fresh candidates}, {shots that fail the gate's own thresholds})"""
    earlier: list = []
    pick, bad, hard = {}, set(), set()
    reel = list(base) if base is not None else None      # the reel as it stands: the planner's shots, each replaced by its pick as the walk goes (reel-wide rules: faces_lens)
    joint = getattr(gate, "joint_fails", None)

    def rec_of(j: int, c: int):
        if c >= len(keys[j]) or not cache.has(keys[j][c], len(frames_of(pool[j][c]))):
            return None
        pr = cache.probes(keys[j][c])
        im = [str(cache.img(keys[j][c], q)) for q in range(len(pr))]
        r = {"i": j, "shot": pool[j][c], "probes": pr, "img": im[-1], "imgs": im, "px": gate.px_of(pool[j][c]) if hasattr(gate, "px_of") else None}      # px = the in-slot preview of this candidate (plan_pix): the repeat verdicts read it
        r["kind"] = gate.kind(pool[j][c], pr)
        return r

    for i in range(n):
        evs = []
        later = [r for r in (rec_of(j, 0) for j in range(i + 1, min(n, i + 5))) if r] if joint else []      # the planner's own picks of the shots after this one (measured in round 0)
        base_j = None
        for c, key in enumerate(keys[i]):
            if not cache.has(key, len(frames_of(pool[i][c]))):
                continue
            probes = cache.probes(key)
            sh = pool[i][c]
            nf = len(probes)
            imgs = [str(cache.img(key, j)) for j in range(nf)]
            rec = {"i": i, "shot": sh, "probes": probes, "img": imgs[-1], "imgs": imgs, "px": gate.px_of(sh) if hasattr(gate, "px_of") else None}
            rec["kind"] = gate.kind(sh, probes)
            if joint and later:      # Dec 11 (ported from LIVE f0f121fe: a candidate that is fine against the picks BEHIND it can break a rule with the shots AHEAD, which the walk reaches later and can no longer cure): judged against the planner's picks of the next shots too; a candidate may not add a failing pair the planner's own pick did not have
                if c == 0:
                    base_j = set(joint(rec, later))
                elif set(joint(rec, later)) - (base_j or set()):
                    continue
            sf = [x["rule"] for x in gate.shot_fails(probes, sh, cache.prefix(key), imgs)]
            if reel is not None and hasattr(gate, "reel_fails"):
                sf += gate.reel_fails(reel[:i] + [sh] + reel[i + 1:], i)
            rf_t, worst = gate.repeat(i, rec, earlier, True)
            rf_l, _w = gate.repeat(i, rec, earlier, False)
            tight, loose = sf + rf_t, sf + rf_l
            rec["_fails"] = loose
            evs.append((c, not tight, len(loose), len(tight), round(worst, 3), rec))
            if os.environ.get("SHOT_SEARCH_DEBUG"):
                a = sh.get("alt") or {}
                print(f"[shot_search.debug] shot {i} cand {c} alt fr={a.get('fr')} yaw={a.get('yaw')} dx={a.get('dx')} camY={a.get('camY')} head={[round(x, 3) for x in (probes[-1].get('head') and (probes[-1]['head']['cx'], probes[-1]['head']['cy'], probes[-1]['head']['r'])) or []]} tight={tight} loose={loose} ssim={worst:.2f}", flush=True)
            if c == 0 and not tight:
                break      # the planner's own choice passes with the margin: keep it
        if not evs:
            continue
        good = [e for e in evs if e[1]]
        best = good[0] if good and good[0][0] == 0 else min(good, key=lambda e: (e[4], e[0])) if good else min(evs, key=lambda e: (_repeats(e[5].get("_fails") or []), e[2], e[3], e[4], e[0]))
        pick[i] = best[0]
        if reel is not None:
            reel[i] = best[5]["shot"]
        earlier.append(best[5])
        if not best[1]:
            bad.add(i)
        if best[2]:
            hard.add(i)
    return pick, bad, hard      # hard = the shots that still fail the gate's OWN thresholds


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
    """variants() for the HANDS-ON planner: a result (_mid) shot varies camera + his side + place + table layout + surface; an insert varies camera + place + layout + surface + backdrop colour (the hand step and the object stay)."""
    from . import hands, hands_obj
    pal = _pal(plan)

    def variants(shots: list, i: int, k: int, rnd: int) -> list:
        s = shots[i]
        a = s.get("act") or {}
        kind = str(a.get("kind") or "")
        if not kind.startswith(hands.ACT_PREFIX) or kind.startswith("hand_throw") or not a.get("arg"):
            return []
        mid = kind.endswith("_mid")
        base = (kind[:-4] if mid else kind)[len(hands.ACT_PREFIX):]
        rng = random.Random(f"{i}:{rnd}:{kind}:{hashlib.sha1(json.dumps(a.get('arg', {}).get('line', '')).encode()).hexdigest()[:6]}")
        spots = list(hands.STEP_SPOTS.get(base) or hands.SPOT_AT)
        if mid:
            views = [(v, hs) for hs in (-1, 1) for v in hands.mid_cands(hs, [], (), base)]
        else:
            arg0 = a["arg"]
            sub = str(arg0.get("sub") or "")
            pkg = str(arg0.get("pkg") or "")
            views = [(v, 0) for v in hands._views_for(kind, False) if hands.view_ok(v) and hands.insert_ok(v, base) and not (sub and hands_obj.fore_bad(v, base, sub, pkg))]
            if base == "pour":
                views = [(v, h) for v, h in views if hands.pour_side_ok(v)] or views
        cur_v = (a["arg"].get("view"), a["arg"].get("hs") if mid else 0)
        views = [x for x in views if x != cur_v]
        rng.shuffle(views)
        out, used_v = [], set()
        for n in range(k):
            if not views:
                break
            # a different camera each time while any is left; the place / layout / surface / backdrop vary at random
            v, hs = next((x for x in views if x[0] not in used_v), views[n % len(views)])
            used_v.add(v)
            sp = rng.choice(spots)
            lay = rng.choice(hands.LAYS[sp])
            sf = rng.choice(hands.SURFS)
            c = copy.deepcopy(s)
            ca = c["act"]
            arg = ca["arg"]
            arg.update(view=v, cam=[list(p) for p in _facemap().VIEWS[v]], spot=sp, lay=lay, surf=sf)
            ca["at"] = list(hands.SPOT_AT[sp])
            c["view"] = v
            if mid:
                arg["hs"] = hs
            else:
                arg["ks"] = hands.insert_setup(v, base)[0]
                bg = rng.choice(pal) if pal else None
                if bg:
                    arg["bg"] = bg
                else:
                    arg.pop("bg", None)
            out.append(c)
        return out

    return variants


def run_hands(shots: list, plan: dict, **kw) -> dict:
    """the HANDS-ON shot search on a planned shot list (edits `shots`); never raises: a failure leaves the plan as it was"""
    try:
        return search(shots, plan, hands_variants_fn(plan), HandsGate(float(os.environ.get("SHOT_SEARCH_SSIM", SSIM_TARGET))), **kw)
    except Exception as e:  # noqa: BLE001
        print(f"[shot_search] skipped: {type(e).__name__}: {e}", flush=True)
        return {"skipped": str(e)}


# ---------------------------------------------------------------- the gate adapter (BUILD)

ZONE_MARGIN = 0.05          # same_zone: background palette threshold lowered by this much
BUILD_SRC_GLOB = "toon/src/videos/afterhour"      # every source file of the afterhour renderer (acts, room, probe ...) is part of the render cache key


def _build_src() -> tuple:
    return tuple(sorted(str(f.relative_to(ROOT)).replace("\\", "/") for ext in ("*.ts", "*.tsx") for f in (ROOT / BUILD_SRC_GLOB).rglob(ext)))


class BuildGate:
    """What the BUILD render gate would say about one candidate room shot, from BOTH its gate frames (25% / 60%, quality_gates.auto_frames), against the shots already chosen. Every verdict comes from the gate's own functions:
    check() (occlusion, face_hidden, hero_small, text_off_screen, idle ...), check_build() (face_cut ...), check_cards(), check_framing() (back_only, face_covered; same_framing against the 3 shots before), repeat_check.repeated_shots (previous 2 shots),
    repeated_samples (the shot against itself), same_zone (previous 4 hero shots). Margins: SSIM 0.40 (gate 0.45), framing windows x1.25, zone palette 0.65 (gate 0.70)."""

    def __init__(self, ssim_target: float = SSIM_TARGET):
        self.target = ssim_target
        self.plan = None
        self.pix: dict = {}      # id(candidate shot dict) -> its in-slot preview (plan_pix)
        self.dropped = 0

    # ---- Dec 11 (B5): the plan-time PIXEL PREVIEW (pipeline/plan_pix.py). The gate's repeated_shot / same_framing / same_zone compare the pictures + probes of the SLOTS of the reel; a candidate rendered in a search chunk has another slot index / start frame
    # (crowd + act seeds, camera move, act phase) than in the reel, so its picture was not the reel's. The preview draws both gate frames of the candidate IN ITS SLOT, tiny, with the probe, many of them in one browser page.
    def bind(self, plan: dict, shots: list, slots: int, clock) -> None:
        self.plan, self.shots, self.slots, self.clock = plan, shots, slots, clock

    def can_preview(self) -> bool:
        from . import plan_pix as pp
        return pp.enabled() and self.plan is not None

    def preview(self, items: list) -> None:
        """items [(slot, candidate shot)]: draw the ones not drawn yet (the clock decides how many); a candidate with no picture keeps the verdict of its search render"""
        from . import plan_pix as pp
        if not self.can_preview():
            return
        need = [(sl, sh) for sl, sh in items if sh and id(sh) not in self.pix]
        if not need:
            return
        dl, rs = self.clock()
        got = pp.render(self.plan, self.shots, need, slots=self.slots, deadline=dl, reserve=rs)
        for j, (_sl, sh) in enumerate(need):
            if got.get(j):
                self.pix[id(sh)] = got[j]

    def px_of(self, shot: dict):
        """the preview of a candidate as the pieces a verdict reads (probes, imgs, img), or None"""
        pv = self.pix.get(id(shot))
        return None if not pv else {"probes": pv["probes"], "imgs": [str(x) for x in pv["imgs"]], "img": str(pv["imgs"][-1])}

    @staticmethod
    def view(rec: dict) -> dict:
        """a record on its in-slot preview when it has one (the repeat rules read the reel's own pictures), else on its search render"""
        return {**rec, **rec["px"]} if rec.get("px") else rec

    def prescreen(self, cands: dict, picks, keep: int) -> dict:
        """cands {slot: [candidate shots]} -> the same, each list cut to the candidates whose preview passes the TIGHT repeat rules (repeated_shot / same_framing / same_zone) against the 4 shots before it as they stand (picks(j)) and adds no failing pair
        with the 3 shots after it, best (lowest picture likeness) first; at most keep + 1. A candidate that could not be drawn stays, last. The planner's own pick (the first candidate of round 0) is never dropped."""
        from . import plan_pix as pp
        if not self.can_preview():
            return cands
        n = len(self.shots)
        base = [(j, picks(j)) for j in range(n)]
        self.preview(base + [(i, c) for i, vs in cands.items() for c in vs])
        px = lambda j: (lambda pv: pp.record(j, picks(j), pv) if pv else None)(self.pix.get(id(picks(j))))      # noqa: E731
        out: dict = {}
        for i, vs in cands.items():
            early = [px(j) for j in range(max(0, i - 4), i)]
            later = [px(j) for j in range(i + 1, min(n, i + 5))]
            me = px(i)
            if any(e is None for e in early) or not vs:
                out[i] = vs
                continue
            base_j = set(self.joint_fails(me, [x for x in later if x])) if me else set()
            ranked, blind = [], []
            for c in vs:
                pv = self.pix.get(id(c))
                if pv is None:
                    blind.append(c)
                    continue
                rec = pp.record(i, c, pv)
                rf, worst = self.repeat(i, rec, early, True)
                jf = set(self.joint_fails(rec, [x for x in later if x])) - base_j
                if rf or jf:
                    self.dropped += 1
                    continue
                ranked.append((worst, c))
            ranked.sort(key=lambda t: t[0])
            out[i] = ([c for _w, c in ranked] + blind)[:keep + 1]
        return out

    def frames_of(self, shot: dict) -> list:
        from . import quality_gates as qg
        n = int(shot["n"])
        s = {k: shot.get(k) for k in ("cards", "set")}
        return [f - 1000 for f in qg.auto_frames([dict(s, a=0, n=n), dict(s, a=1000, n=n)])[2:4]]      # as the second shot of a reel (a whip before it), the offsets from its start

    def kind(self, shot: dict, probes: list) -> str:
        if not any(p.get("hero") for p in probes):
            return "other"
        return "insert" if any(p.get("pins") or p.get("insert") for p in probes) else "mid"

    def shot_fails(self, probes: list, shot: dict, prefix: str, imgs: list | None = None) -> list:
        from . import quality_gates as qg
        from . import repeat_check as rc
        pr = [dict(p, shot=0) for p in probes]
        sh = [shot]
        out = qg.check(pr)["fails"] + qg.check_build(pr, sh) + qg.check_cards(pr, sh) + qg.check_card_sign(pr) + qg.check_near(pr) + qg.check_slab(pr)      # Dec 11: a card over an in-room sign, a thing beside the lens
        out += [f for f in qg.check_framing(pr) if f["rule"] == "face_covered" or (f["rule"] == "back_only" and "every probed frame" in str(f["detail"]))]      # (the "Short ends on his back" rule belongs to the real last shot)
        if imgs and len(pr) > 1 and not any(p.get("pins") for p in pr):
            own = [(0, [(p.get("off", p.get("f")), imgs[j], p) for j, p in enumerate(pr)], qg.CARD_MASK if shot.get("cards") else None)]
            out += rc.repeated_samples(own)      # (frame numbers = offsets in the shot: only the gap between the two samples matters)
        return out

    @staticmethod
    def reel_fails(reel: list, i: int) -> list:
        """the reel-wide rules a single shot's pixels cannot show: faces_lens (more than half of the hero shots facing the lens). Dec 11 (Spotify build3d 11 of 21): the search used to take any camera that cleared the neighbours and the quota was never asked"""
        from . import framing
        return ["faces_lens"] if framing.front_over(reel, i) else []

    @staticmethod
    def _items(es: list) -> tuple:
        from . import quality_gates as qg
        shot_items, zone_items = [], []
        for e in es:
            pr = e["probes"]
            mid = pr[len(pr) // 2]
            img = e["imgs"][len(pr) // 2]
            has_card = bool(e["shot"].get("cards"))
            shot_items.append((e["i"], img, qg.CARD_MASK if has_card else None, f"insert{e['i']}" if mid.get("pins") else None))
            hp = [p for p in pr if p.get("hero") and p.get("head") and not p.get("insert") and not p.get("pins")]
            if hp:
                m = hp[len(hp) // 2]
                masks = [qg.CARD_MASK] if has_card else []
                b = (m.get("hero") or {}).get("box")
                if b:
                    masks.append([b[0] - 0.05, b[1] - 0.05, b[2] + 0.05, b[3] + 0.05])
                ang = [(q.get("face") or {}).get("ang") for q in hp]
                ang = [a for a in ang if a is not None]
                zone_items.append((e["i"], e["imgs"][pr.index(m)], masks or None, statistics.median(q["head"]["r"] for q in hp), statistics.median(ang) if ang else None))
        return shot_items, zone_items

    def repeat(self, i: int, rec: dict, earlier: list, tight: bool = True) -> tuple:
        from . import quality_gates as qg
        from . import repeat_check as rc
        fails, worst = [], 0.0
        rec, earlier = self.view(rec), [self.view(e) for e in earlier]      # (Dec 11 B5: on the in-slot previews where there are some)
        recent = earlier[-rc.LOOKBACK:] + [rec]
        shot_items, _z = self._items(recent)
        if any(x["shot"] == i for x in rc.repeated_shots(shot_items, thresh=self.target if tight else rc.SSIM_MAX, lookback=rc.LOOKBACK)):
            fails.append("repeated_shot")
        mine = shot_items[-1]
        a = rc._gray(mine[1], mine[2])
        for it in shot_items[:-1]:
            if it[3] is None or mine[3] is None:
                b = rc._gray(it[1], it[2])
                worst = max(worst, rc.ssim(a[0], b[0], ~(a[1] | b[1])))
        if rec["kind"] == "mid":
            hero = [e for e in earlier if e["kind"] == "mid"][-qg.FRAME_LOOKBACK:]
            prev = [dict(p, shot=e["i"]) for e in hero for p in e["probes"]]
            with (_tight(qg, rc) if tight else nullcontext()):
                fr = [f for f in qg.check_framing(prev + [dict(p, shot=i) for p in rec["probes"]]) if f["rule"] == "same_framing" and f["shot"] == i]
            if fr:
                fails.append("same_framing")
            hz = [e for e in earlier if e["kind"] == "mid"][-rc.ZONE_LOOKBACK:] + [rec]
            _s, zi = self._items(hz)
            if any(x["shot"] == i for x in rc.same_zone(zi, thresh=rc.ZONE_BG - (ZONE_MARGIN if tight else 0), lookback=rc.ZONE_LOOKBACK)):
                fails.append("same_zone")
        return fails, worst


def _partners(self, i: int, rec: dict, earlier: list, margin: float = 0.05) -> list:
    """Dec 11 (B13, ported from HANDS H14 HandsGate.partners; ikea230 14 vs 13 = 0.66, spotify231 10 vs 8 = 0.61, nintendo229 14 vs 12 = 0.49 stayed after the repair): the earlier shots this preview REALLY looks like, not only the 2 nearest ones. The gate compares a shot with the previous 2
    (repeated_shot), the previous 4 hero shots (same_zone) and the previous 3 mids (same_framing): of the earlier previews within 4 shots those whose middle frame scores within `margin` of the target (the gate's own SSIM, card masked), the most alike first; then the mids whose head box is
    within 1.5 x the gate's same_framing window of this one. -> shot indices, nearest the problem first"""
    from . import quality_gates as qg
    from . import repeat_check as rc
    rec, earlier = self.view(rec), [self.view(e) for e in earlier if 0 < i - e["i"] <= rc.ZONE_LOOKBACK]
    out: list = []
    try:
        items, _z = self._items(earlier + [rec])
        a = rc._gray(items[-1][1], items[-1][2])
        for it in items[:-1]:
            if it[3] is None or items[-1][3] is None:
                b = rc._gray(it[1], it[2])
                out.append((rc.ssim(a[0], b[0], ~(a[1] | b[1])), it[0]))
        got = [j for s_, j in sorted(out, reverse=True) if s_ >= self.target - margin]
        if rec["kind"] == "mid":
            h = qg.shot_heads([dict(p, shot=0) for p in rec["probes"]]).get(0)
            for e in earlier:
                if e["kind"] != "mid" or e["i"] in got:
                    continue
                h2 = qg.shot_heads([dict(p, shot=0) for p in e["probes"]]).get(0)
                if h and h2 and qg.framing_distance(h, h2) <= FRAMING_MARGIN * 1.5:
                    got.append(e["i"])
        return got
    except Exception:  # noqa: BLE001
        return []


BuildGate.partners = _partners


def _joint_fails(self, rec: dict, later: list) -> list:
    """Dec 11 (the joint check, ported from LIVE f0f121fe): the rules a candidate for shot i breaks together with the planner's picks of the shots AFTER it (measured in round 0), as (rule, later shot) pairs:
    same_framing against the next 3 hero shots (the gate compares every shot with the 3 before it; the tight windows) and repeated_shot against the next 2 shots' middle frames (inserts included)"""
    from . import quality_gates as qg
    from . import repeat_check as rc
    out = []
    rec, later = self.view(rec), [self.view(r) for r in later]
    mids = [r for r in later if r["kind"] == "mid"][:qg.FRAME_LOOKBACK]
    if rec["kind"] == "mid" and mids:
        h = qg.shot_heads([dict(p, shot=0) for p in rec["probes"]]).get(0)
        for r in mids:
            h2 = qg.shot_heads([dict(p, shot=0) for p in r["probes"]]).get(0)
            if h and h2 and qg.framing_distance(h, h2) <= FRAMING_MARGIN:
                out.append(("same_framing", r["i"]))
    nxt = later[:rc.LOOKBACK]
    if nxt:
        items, _z = self._items([rec] + nxt)
        out += [("repeated_shot", x["shot"]) for x in rc.repeated_shots(items, thresh=self.target, lookback=rc.LOOKBACK) if x["shot"] != rec["i"]]
    return out


BuildGate.joint_fails = _joint_fails


def _spread(rest: list, k: int) -> list:
    """the repair's candidate list: the ranked lenses (rest: sort keys x[:9], lens x[9]) cut to k that DIFFER. Within each quality tier (the 5 gate-risk flags of the ranking, best tier first) the lenses are dealt out in turns: one per SIZE class (alt.fr / k) in turn, and within a size
    one per (side, swing, position) bucket in turn, the best ranked first; a worse tier is only reached when the better ones are spent. (The ranking by head-box clearance alone put 12 lenses of one size class / one side beside each other.)"""
    def size(al: dict) -> float:
        return round(float(al.get("fr") or al.get("k") or 1.0), 2) + (0.001 if al.get("camY") else 0.0)

    def bucket(al: dict) -> tuple:
        return (1 if float(al.get("yaw") or 0) > 0 else -1, round(abs(float(al.get("yaw") or 0)), 1), round(float(al.get("dx") or 0), 1))
    tiers: dict = {}
    for x in rest:
        tiers.setdefault(tuple(x[:5]), []).append(x[9])
    out: list = []
    for t in sorted(tiers):
        sizes: dict = {}
        for al in tiers[t]:
            sizes.setdefault(size(al), {}).setdefault(bucket(al), []).append(al)
        lanes = [list(b.values()) for b in sizes.values()]      # per size class: its buckets (best ranked first)
        while len(out) < k and any(lanes):
            for bl in lanes:
                while bl and not bl[0]:
                    bl.pop(0)
                if bl and len(out) < k:
                    out.append(bl[0].pop(0))
                    bl.append(bl.pop(0))      # (the next turn of this size class takes the next bucket)
        if len(out) >= k:
            break
    return out


def build_variants_fn(plan: dict):
    """variants() for the BUILD planner: a room shot (act shot in the build room, not an insert, not a door shot, with a camera slot list) is tried with other camera slots: first the planner's own ranked list, then every other
    (size class x side x zone x hero position) whose act text is fully in frame and a carried piece reads, the widest head-box clearance first. The act, the line, the cards stay."""
    from . import framing, insert_fit, toon
    tried: dict = {}

    def eligible(s: dict) -> bool:
        a = s.get("act") or {}
        return bool(s.get("build") and not s.get("cam") and not a.get("pins") and a.get("kind") and a["kind"] not in toon.DOOR_ACTS and isinstance(s.get("alt"), dict) and s.get("slots"))

    def insert_variants(shots: list, i: int, k: int) -> list:
        """Dec 11 (B12, nintendo229 shot 6: the Famicom insert 'does not read', 35% of its pixels differ from the backdrop; the plan repair had NO lever on an insert, 'made 0'): an insert (act.pins) is tried on the OTHER table tone and in every other composition that fits its
        product (insert_fit), each also on the other tone. The previews judge them with the gate's own rules (product_unreadable / small / cut / generic, repeated_inserts), the repair takes the best one."""
        s = shots[i]
        a = s.get("act") or {}
        seen = tried.setdefault(("ins", i), {(a.get("comp"), a.get("pinsTop"))})
        from . import quality_gates as qg
        flip = lambda t: qg.next_tone(t)
        cur_t = a.get("pinsTop") or "dark"
        combos, avoid = [(a.get("comp"), t) for t in ("slate", "cream", "pale", "dark") if t != cur_t], [a.get("comp")]      # Dec 11 (B15): the neutral surfaces first (a brand-colour table is the colour of the product that fails to read)
        for _ in range(6):
            nc = toon.next_insert_comp(shots, i, avoid=tuple(avoid))
            if nc in avoid:
                break
            avoid.append(nc)
            combos += [(nc, a.get("pinsTop")), (nc, flip(a.get("pinsTop")))]
        out = []
        for comp, top in combos:
            if len(out) >= k:
                break
            if (comp, top) in seen:
                continue
            seen.add((comp, top))
            c = copy.deepcopy(s)
            c["act"] = {**(insert_fit.apply(s, comp) if comp != a.get("comp") else dict(a)), "pinsTop": top}
            out.append(c)
        return out

    def variants(shots: list, i: int, k: int, rnd: int) -> list:
        s = shots[i]
        if getattr(variants, "inserts", False) and (s.get("act") or {}).get("pins") and s.get("build") and (s.get("act") or {}).get("kind") == "show_product":
            return insert_variants(shots, i, k)
        if not eligible(s):
            return []
        acts_ = list(toon.act_swap_candidates(shots, i, getattr(variants, "forbid", {}).get(i, ()))) if getattr(variants, "acts", False) else []      # Dec 12 (B17): the plan-level re-solve's candidates (another act), appended after the lens ones
        dump = lambda al: json.dumps(al, sort_keys=True)
        seen = tried.setdefault(i, {dump(s["alt"])})
        hard = lambda al: framing.act_text_ok(dict(s, alt=al)) and framing.carry_framed(dict(s, alt=al))
        base = {dump(toon.slot_alt(c)) for c in toon.framing_pool()}
        grid = toon.aisle_pool() if s.get("aisle") else [toon.slot_alt(c) for c in (toon.framing_pool() + toon.fine_pool())]      # (a down-the-aisle shot keeps its lens look: only its size class / swing side change)
        base = {dump(a) for a in grid} if s.get("aisle") else base
        own_ids = {dump(al) for al in s["slots"]}
        heads = getattr(variants, "heads", None) or None      # the neighbours' MEASURED head boxes (round 1 on): the planner's model is off by up to 0.1 NDC where he moves
        rest = []
        # Dec 11 (IKEA build2d: 15 candidates for shot 13 were all close-ups beside a close-up, shot 20's all the same two head sizes): ONE joint ranking of the planner's own list and every other lens, in the order that matters to the gate:
        # his face hidden / a close-up beside a close-up (repeated_shot) / the reel over the faces_lens quota / the measured background palette of a neighbour (same_zone) are last; then the head box clearing the neighbours with margin (measured boxes where known), widest first.
        for n, al in enumerate(grid):
            if dump(al) in seen or not hard(al):
                continue
            d = framing.clearance(shots, i, al, heads)
            if d < HOPELESS:      # Dec 11: a lens whose head box is the SAME picture as a neighbour's (measured boxes where known) never passes the tight gate: it is not rendered (the budget goes to lenses that can)
                continue
            rest.append((framing.face_ok(dict(s, alt=al)) is False, framing.near_close(shots, i, al), framing.front_over(framing.with_alt(shots, i, al), i), framing.palette_clash(shots, i, al), d < framing.CLASH_MARGIN,
                         dump(al) not in base, dump(al) not in own_ids, -d, n, al))
        for al in s["slots"]:      # (a slot of the planner's list that is not in the pool grid keeps its place after the grid ones)
            if dump(al) not in seen and hard(al) and not any(dump(al) == dump(x[9]) for x in rest):
                d = framing.clearance(shots, i, al, heads)
                if d < HOPELESS:
                    continue
                rest.append((framing.face_ok(dict(s, alt=al)) is False, framing.near_close(shots, i, al), framing.front_over(framing.with_alt(shots, i, al), i), framing.palette_clash(shots, i, al), d < framing.CLASH_MARGIN, False, False, -d, 999, al))
        rest.sort(key=lambda x: x[:9])
        ordered = [x[9] for x in rest]
        if getattr(variants, "spread", False):      # Dec 11 (B7): the PLAN REPAIR asks for candidates that DIFFER (the widest head-box clearance first gave k near-twins: one size class, one side, one zone); see _spread
            ordered = _spread(rest, k)
        out = []
        for al in ordered:
            if len(out) >= k:
                break
            seen.add(dump(al))
            c = copy.deepcopy(s)
            c["alt"] = dict(al)
            out.append(c)
        # Dec 10: a repeat that no camera cures (the same room, the same act, the same pose: repeated_shot 0.64 between two cuts of one line) is also tried at ANOTHER START of the act (act_motion: where both gate frames still move)
        from . import act_motion
        if getattr(variants, "spread", False) and act_motion.applies(s):      # (B7: the plan repair also tries ANOTHER POSE of the act: other starts of the take >= 1 s away from the one in use, on the shot's own camera and on the best other one)
            cur0, got = act_motion.start_of(s), []
            for st in act_motion.candidates(s["act"]["kind"], s, cur0, tuple(s["act"].get("startTried") or []) + (round(cur0, 1),)):
                if abs(st - cur0) >= 1.0 and all(abs(st - g) >= 0.9 for g in got) and act_motion.span(s["act"]["kind"], s, st) >= act_motion.MOTION_OK:
                    got.append(st)
                if len(got) >= 2:
                    break
            for n_, st in enumerate(got):
                for base_c in ([s] + ([out[0]] if out else []))[: 1 + (n_ == 0)]:
                    c = copy.deepcopy(base_c)
                    act_motion.apply(c, st)
                    out.append(c)
        elif out and act_motion.applies(s) and rnd >= 1:
            for st in act_motion.candidates(s["act"]["kind"], s, act_motion.start_of(s), tuple(s["act"].get("startTried") or []) + (round(act_motion.start_of(s), 1),)):
                if act_motion.span(s["act"]["kind"], s, st) >= act_motion.MOTION_OK:
                    c = copy.deepcopy(out[0])
                    act_motion.apply(c, st)
                    if len(out) >= k:
                        out[-1] = c
                    else:
                        out.append(c)
                    break
        out += acts_
        return out

    variants.wants_current = True
    variants.heads = {}
    variants.spread = False
    variants.inserts = False      # (B12: the PLAN REPAIR turns it on: inserts get table-tone / composition candidates)
    variants.acts = False         # (B17: the PLAN REPAIR turns it on: a shot whose measured repeat no lens cures also gets another ACT, toon.act_swap_candidates)
    variants.forbid = {}          # (B17: shot -> the acts of the earlier shots the preview measured it to look like; the re-solve never picks one of them)
    return variants


def _plan_rules(shots: list, plan: dict) -> set:
    from . import quality_gates as qg
    try:
        return {(f["rule"], f["shot"]) for f in list(qg.check_hero_acts(shots, plan.get("scenes") or [])) + list(qg.check_calibration(shots))}
    except Exception:  # noqa: BLE001
        return set()


def _revert_plan_breaks(shots: list, orig: list, plan: dict) -> list:
    """Dec 11 (ported from LIVE f0f121fe): after the search, a PLAN rule (hero_idle_act / carry_far / idle_unjudged / uncalibrated: no render needed) that the planner's own shots kept and a search pick broke sends THAT shot back to the planner's pick. -> the shots reverted"""
    base = _plan_rules(orig, plan)
    now = _plan_rules(shots, plan)
    bad = sorted({i for rule, i in now - base if isinstance(i, int) and 0 <= i < len(shots)})
    for i in bad:
        shots[i].clear()
        shots[i].update(copy.deepcopy(orig[i]))
    return bad


def _sync_slots(shots: list) -> None:
    for s in shots:      # the shot's slot list starts with the slot IN USE (the autofix walks the list from it)
        if s.get("slots") and isinstance(s.get("alt"), dict) and s["slots"][0] != s["alt"]:
            s["slots"], s["slot"], s["tried"] = [dict(s["alt"])] + [a for a in s["slots"] if a != s["alt"]], 0, []


def run_build(shots: list, plan: dict, **kw) -> dict:
    """the BUILD shot search on a planned shot list (edits `shots`); never raises: a failure leaves the plan as it was"""
    try:
        before = [copy.deepcopy(x.get("alt")) for x in shots]
        orig = copy.deepcopy(shots)
        rep = search(shots, plan, build_variants_fn(plan), BuildGate(float(os.environ.get("SHOT_SEARCH_SSIM", SSIM_TARGET))), lazy=True, k=kw.pop("k", None) or int(os.environ.get("SHOT_SEARCH_K", "5")),
                     rounds=kw.pop("rounds", None) or int(os.environ.get("SHOT_SEARCH_ROUNDS", "4")), src_files=_build_src(), **kw)
        rep["reverted"] = _revert_plan_breaks(shots, orig, plan)      # (only the shots whose pick breaks a PLAN rule the planner's own pick kept: never the whole search)
        _sync_slots(shots)
        rep["alts_changed"] = sum(1 for x, b in zip(shots, before) if x.get("alt") != b)
        return rep
    except Exception as e:  # noqa: BLE001
        print(f"[shot_search] build search skipped: {type(e).__name__}: {e}", flush=True)
        return {"skipped": str(e)}


def _px_summary(rep: dict) -> dict:
    return {k: rep.get(k) for k in ("fails", "frames", "of", "seconds", "per_frame", "scale", "skipped")}


VARIANTS_S = float(os.environ.get("PLAN_PIX_VARIANTS_S", "5"))
_COST_SCALE = [1.0]      # Dec 12 (B16): measured seconds of the first preview page / plan_pix.est_seconds for it (cloud ikea230: 240 s measured against ~41 s estimated, so repair pass 0 overran its deadline by 446 s): the repair's clock uses it
REPLAN_PAIRS = 3           # B17 (from HANDS H21): earlier shots a measured repeat is forbidden to look like (the acts of the most alike ones are barred from the act re-solve)
PX_RULES = ("repeated_shot", "same_framing", "same_zone")
PX_WINDOW = 8      # shots either side of a changed shot the repeat rules can reach (repeated_shot 2 shots, same_framing 3 hero shots, same_zone 4 hero shots; inserts between them)


def _px_fail_set(shots: list, pvs: dict, i: int | None = None) -> set:
    """{(rule, shot)} the gate's repeat rules flag on the previews (only the window around shot i when given)"""
    from . import plan_pix as pp
    if i is None:
        return {(f["rule"], f["shot"]) for f in pp.gate_fails(shots, pvs, PX_RULES)}
    pvs = {j: p for j, p in pvs.items() if i - PX_WINDOW - 5 <= j <= i + PX_WINDOW}      # (5 more shots before the window: its first shots are judged against the shots before THEM, not against nothing)
    return {(f["rule"], f["shot"]) for f in pp.gate_fails(shots, pvs, PX_RULES) if abs(f["shot"] - i) <= PX_WINDOW}


def _px_probe_rules(shots: list, pv: dict | None, i: int, cache: dict | None = None) -> set:
    """Dec 11 (B9) {rule} the gate's per-shot probe rules (occlusion, card_over_sign, edge_on_slab, product_generic, idle, ...) flag on ONE shot's preview, the shot at slot i being shots[i]. A candidate that adds any rule here its current shot does not fail is out."""
    from . import plan_pix as pp
    if not pv:
        return set()
    key = (id(shots[i]), id(pv))
    if cache is not None and key in cache:
        return cache[key]
    try:
        got = {f["rule"] for f in pp.probe_fails(shots, {i: pv}) if f.get("shot") == i}
    except Exception:  # noqa: BLE001
        got = set()
    if cache is not None:
        cache[key] = got
    return got


def _px_probe_count(shots: list, rep: dict) -> int:
    """how many (probe rule, shot) pairs the previews of the plan fail"""
    return sum(len(_px_probe_rules(shots, pv, j)) for j, pv in (rep.get("pv") or {}).items() if 0 <= j < len(shots))


def _px_repair(shots: list, plan: dict, rep: dict, orig: list, slots: int, dl, passes: int, log) -> tuple:
    """Dec 11 (B7) the plan repair. Cloud run 48785860190 (B5): the previews predicted every repeated_shot / same_framing / same_zone fail and the repair took NOTHING (px_repaired [] in all reels). WHY: (1) the clock: it priced a page at the page's measured seconds a frame
    (6 s: the page start-up is in it) x 12 candidates x 2 frames x every failing shot = 1200 s against the ~300 s left after the search, so the loop broke before the first candidate was drawn (no [planpix] page ran after the check); (2) it only ever changed the FAILING
    shot, one camera list ranked by head-box clearance (near-twins), and took a candidate only when it was clean against the 4 shots before AND added no failing pair after it; two neighbours that fail TOGETHER were never both on the table.
    NOW: the cost of a page is estimated from page + frames (plan_pix.est_seconds) and the candidates a shot gets are sized to the time that is left (3..12); the candidates DIFFER (variants.spread: one lens per size class / side / swing in turns, plus other starts of the act's take);
    the targets are the failing shots AND the shots before them they fail against (joint repair: either one may change); every candidate is judged by the gate's own rules on the whole window of previews around it with the candidate swapped in: it must leave FEWER failing
    (rule, shot) pairs than the plan has now (a cure that creates a new fail elsewhere only counts when the total goes down); the best one is taken, the rest re-judged against the new plan, until nothing improves. What every shot tried is logged and returned.
    -> (rep after, [{"shot", "from", "to"}], [one log row per target])"""
    from . import plan_pix as pp
    from . import framing
    gate = BuildGate(float(os.environ.get("SHOT_SEARCH_SSIM", SSIM_TARGET)))
    gate.bind(plan, shots, slots, lambda: (dl, 0.0))
    variants = build_variants_fn(plan)
    variants.spread = True
    variants.inserts = True
    variants.acts = True
    base_rules = _plan_rules(orig, plan)
    repaired, rlog = [], []
    for ps in range(passes):
        fails = rep.get("fails") or []
        prules: dict = {}      # (the per-shot probe rules of a preview do not depend on the neighbours: judged once)
        for j, pv in rep["pv"].items():
            if 0 <= j < len(shots):
                gate.pix[id(shots[j])] = pv
        cur_probe = {j: _px_probe_rules(shots, pv, j, prules) for j, pv in rep["pv"].items() if 0 <= j < len(shots)}      # (B9: a shot the previews show failing a probe rule is a target too: its candidates are judged by the same rules)
        bad = sorted({f["shot"] for f in fails if isinstance(f.get("shot"), int) and 0 <= f["shot"] < len(shots)} | {j for j, r in cur_probe.items() if r})
        if not bad:
            break
        partners = []
        for b in bad:      # (the shots a failing shot is compared with, at most 8: a partner costs ~5 s of lens maths and 24 preview frames)
            like: list = []
            if hasattr(gate, "partners") and b in rep["pv"]:      # Dec 11 (B13, from HANDS H14): the earlier shots its preview REALLY looks like come first (the gate's SSIM within 0.05 of the target, same_framing's near heads), then the 2 nearest
                try:
                    like = list(gate.partners(b, pp.record(b, shots[b], rep["pv"][b]), [pp.record(j, shots[j], rep["pv"][j]) for j in sorted(rep["pv"]) if j < b and rep["pv"].get(j)]))
                except Exception:  # noqa: BLE001
                    like = []
            variants.forbid[b] = {(shots[j].get("act") or {}).get("kind") for j in like[:REPLAN_PAIRS] if 0 <= j < len(shots)} - {None}      # (B17: the measured pairs are forbidden to the act re-solve)
            for j in like[:2] + list(range(b - 1, max(-1, b - 3), -1)):
                if 0 <= j < len(shots) and j not in bad and j not in partners and len(partners) < 8:
                    partners.append(j)
        targets = bad + partners
        left = None if dl is None else dl - time.time() - 8.0
        cost = lambda n_t, k_: pp.est_seconds(n_t * (k_ + 2), slots) * _COST_SCALE[0] + VARIANTS_S * n_t      # noqa: E731  (the lens list of a shot costs ~5 s of framing maths, the previews the rest)
        k = 12
        while k > 3 and left is not None and cost(len(targets), k) > left:
            k -= 1
        if left is not None and cost(len(targets), 3) > left:
            tg = bad
            if cost(len(tg), 3) > left:
                rlog.append({"pass": ps, "shot": None, "status": f"no time: {left:.0f} s left, a preview page of {len(tg)} shots x 3 candidates needs {cost(len(tg), 3):.0f} s"})
                log(f"[plan_pix] repair pass {ps}: {rlog[-1]['status']}")
                break
            targets, k = tg, 3
        for j, pv in rep["pv"].items():
            gate.pix[id(shots[j])] = pv
        variants.heads = pp.heads_of(rep["pv"])
        cands = {i: list(variants(shots, i, k, 1 + ps)) for i in targets}
        rows = {i: {"pass": ps, "shot": i, "role": "fails" if i in bad else "partner", "fails": sorted({f["rule"] for f in fails if f["shot"] == i} | cur_probe.get(i, set())), "asked": k, "made": len(cands[i]), "drawn": 0, "cures": 0, "no_gain": 0, "worse": 0, "taken": None} for i in targets}
        gate.preview([(i, c) for i in targets for c in cands[i]])
        for i in targets:
            rows[i]["drawn"] = sum(1 for c in cands[i] if gate.pix.get(id(c)) is not None)
        judged: dict = {}
        first = True      # (the counts of the log are of the first judging: the later ones re-judge the same candidates against a changed plan)
        while True:
            pvs = {j: gate.pix.get(id(shots[j])) for j in range(len(shots))}
            pvs = {j: p for j, p in pvs.items() if p}
            cur = _px_fail_set(shots, pvs)
            if not cur and not any(_px_probe_rules(shots, pvs.get(j), j, prules) for j in pvs):
                break
            best = None
            for i in targets:
                for c in cands[i]:
                    pv = gate.pix.get(id(c))
                    if pv is None:
                        continue
                    if (i, id(c)) not in judged:      # (a candidate is judged again only when a pick changed a shot near it: the window of the rules)
                        if framing.face_ok(c) is False and framing.face_ok(shots[i]) is not False:      # Dec 12 (B16, spotify231 shot 10: the repair took a lens that turned his face 73 deg off the camera, face_hidden + back_only): a candidate never hides a face the shot showed
                            judged[(i, id(c))] = (9, set(), True, 9.0, ["face_hidden"])
                            continue
                        sh2 = shots[:i] + [c] + shots[i + 1:]
                        own, mine = _px_probe_rules(sh2, pv, i, prules), _px_probe_rules(shots, pvs.get(i), i, prules)
                        added = own - mine      # (B9: a rule the swapped-in shot fails and the shot it replaces did not = rejected, whatever it cures)
                        if added:
                            judged[(i, id(c))] = (9, set(), True, 9.0, sorted(added))
                            continue
                        new = _px_fail_set(sh2, {**pvs, i: pv}, i)
                        old = {x for x in cur if abs(x[1] - i) <= PX_WINDOW}
                        rt, worst = (False, 9.0)
                        if len(new) < len(old):
                            early = [pp.record(j, shots[j], pvs[j]) for j in range(max(0, i - 4), i) if pvs.get(j)]
                            rt, worst = gate.repeat(i, pp.record(i, c, pv), early, True) if early else ([], 0.0)
                        judged[(i, id(c))] = (len(new) - len(old) + len(own) - len(mine), new, bool(rt), worst, [])
                    d, new, rt, worst, added = judged[(i, id(c))]
                    if added:
                        if first:
                            rows[i]["probe_rejected"] = rows[i].get("probe_rejected", 0) + 1
                            rows[i]["probe_rules"] = sorted(set(rows[i].get("probe_rules", [])) | set(added))
                        continue
                    if d >= 0:
                        if first:
                            rows[i]["no_gain" if d == 0 else "worse"] += 1
                        continue
                    if first:
                        rows[i]["cures"] += 1
                    key = (d, rt, worst)
                    if best is None or key < best[0]:
                        best = (key, i, c, pv, new)
            first = False
            if best is None:
                break
            key, i, c, pv, new = best
            keep = copy.deepcopy(shots[i])
            shots[i].clear()
            shots[i].update(copy.deepcopy(c))
            if {r for r, _s in _plan_rules(shots, plan) - base_rules}:      # (a PLAN rule the planner's own shot kept: this candidate is out, the next best is looked for)
                shots[i].clear()
                shots[i].update(keep)
                cands[i] = [x for x in cands[i] if x is not c]
                continue
            repaired.append({"shot": i, "from": {"alt": keep.get("alt"), "act": (keep.get("act") or {}).get("startTried")}, "to": {"alt": c.get("alt"), "act": (c.get("act") or {}).get("startTried")}, "tight": not key[1], "likeness": round(key[2], 3), "fails_after": len(new)})
            gate.pix[id(shots[i])] = pv
            for kk in [kk for kk in judged if abs(kk[0] - i) <= 2 * PX_WINDOW + 5]:
                judged.pop(kk)
            rows[i]["taken"] = {"alt": c.get("alt"), "t0": c.get("t0")}
            cands[i] = []
        for i in targets:
            log(f"[plan_pix] repair pass {ps} shot {i} ({rows[i]['role']} {rows[i]['fails']}): {rows[i]['made']} candidates, {rows[i]['drawn']} drawn, {rows[i]['cures']} cut the window's fails, {rows[i]['no_gain']} no gain, {rows[i]['worse']} worse, {rows[i].get('probe_rejected', 0)} rejected for new probe rules {rows[i].get('probe_rules', [])}; taken {rows[i]['taken']}")
        rlog += list(rows.values())
        if not any(r.get("taken") for r in rows.values()):      # Dec 12 (B25, cloud 49000056149: subway pass 1 + 2 took NOTHING in ~1100 s, pixar / spotify / tesla the same): a pass that changed no shot ends the repair; the seconds go to the full render's verify step (real renders, which can also move the EARLIER shot of a pair)
            log(f"[plan_pix] repair pass {ps} took nothing: the repair ends here (the clock is kept for the verify step)")
            break
        rep = pp.check(plan, shots, slots=slots, deadline=dl)      # (only the changed slots are drawn again: the rest is cached)
        if rep.get("skipped"):
            break
    return rep, repaired, rlog


def px_check(shots: list, plan: dict, deadline: float | None = None, confirm_frames: int = 0, slots: int | None = None, repair: bool = True, passes: int = 2, log=print) -> dict:
    """Dec 11 (B5) PLAN CHECK, run by ci/run_gate.py after the search and BEFORE the full render: the gate's repeated_shot / same_framing / same_zone (quality_gates.check_repeat / check_zone / check_framing) on the in-slot previews of the plan as it stands
    (plan_pix.check: both gate frames of every shot + the probe, drawn tiny in ONE page per chunk); the table of every close pair (`px_pairs`) is logged and returned.
    repair: a shot that fails gets candidates (the search's levers: other camera slots / act starts), the previews decide (no tight fail against the 4 shots before it, no new failing pair with the 3 after it, the lowest picture likeness first; a candidate that
    only clears the gate's own thresholds is the fallback) and the plan is edited in place; then the check runs again (only the changed slots are drawn again). A repair never leaves the reel with MORE failing shots than it had, and never breaks a PLAN rule the
    planner's pick kept. The clock: nothing is drawn when a page + the confirm render would pass the deadline. Never raises (a failure leaves the plan as it was).
    -> {"before": check, "after": check, "repaired": [{"shot", "from", "to"}], "px_pairs", "fails", ...}"""
    from . import plan_pix as pp
    out: dict = {"enabled": pp.enabled()}
    if not pp.enabled():
        return out
    orig = copy.deepcopy(shots)
    try:
        slots = slots or max(1, int(os.environ.get("RENDER_SLOTS", "1") or 1))
        t0 = time.time()
        reserve = lambda: 0.0 if not confirm_frames else 6.0 + 1.25 * 3.0 * confirm_frames / max(1, min(slots, confirm_frames // 3 or 1))      # noqa: E731  (the confirm render at ~3 s a still when the search did not measure it)
        dl = None if deadline is None else deadline - reserve()
        rep = pp.check(plan, shots, slots=slots, deadline=dl)
        try:
            if rep.get("frames") and rep.get("seconds"):
                _COST_SCALE[0] = max(1.0, min(8.0, float(rep["seconds"]) / max(1.0, pp.est_seconds(int(rep["frames"]), slots))))
        except (TypeError, ValueError):
            pass
        out["before"] = _px_summary(rep)
        out["px_pairs"], out["fails"] = rep.get("px_pairs", []), rep.get("fails", [])
        log(f"[plan_pix] {rep.get('frames')} previews of {rep.get('of')} shots in {rep.get('seconds')} s ({rep.get('per_frame')} s a frame): gate rules at plan time {[(f['rule'], f['shot']) for f in rep.get('fails', [])]}")
        out["repaired"] = []
        if repair and not rep.get("skipped"):
            n0 = len({(f["rule"], f["shot"]) for f in out["fails"]}) + _px_probe_count(shots, rep)
            rep, out["repaired"], out["repair_log"] = _px_repair(shots, plan, rep, orig, slots, dl, passes, log)
            reverted = _revert_plan_breaks(shots, orig, plan)      # (a PLAN rule the planner's own shot kept and a repair broke: that shot goes back)
            if reverted:
                rep = pp.check(plan, shots, slots=slots, deadline=dl)
            n1 = len({(f["rule"], f["shot"]) for f in rep.get("fails", [])}) + (_px_probe_count(shots, rep) if rep.get("pv") else 0)
            if n1 > n0 or rep.get("skipped"):      # never worse than the plan we were given
                shots[:] = copy.deepcopy(orig)
                out["repaired"], rep = [], {"fails": out["fails"], "px_pairs": out["px_pairs"]}
                log(f"[plan_pix] the repair left {n1} failing shots against {n0}: the plan stays as it was")
            _sync_slots(shots)
            out["after"] = _px_summary(rep)
            out["px_pairs"], out["fails"] = rep.get("px_pairs", []), rep.get("fails", [])
            out["reverted"] = reverted
            log(f"[plan_pix] repaired {[r['shot'] for r in out['repaired']]}; gate rules at plan time now {[(f['rule'], f['shot']) for f in out['fails']]}")
        out["seconds"] = round(time.time() - t0, 1)
        out["stats"] = dict(pp.STATS)
    except Exception as e:  # noqa: BLE001
        shots[:] = copy.deepcopy(orig)
        out["error"] = f"{type(e).__name__}: {e}"
        log(f"[plan_pix] plan check skipped: {out['error']}")
    return out


def main(argv: list) -> int:
    props = json.loads(Path(argv[0]).read_text(encoding="utf-8"))
    rep = (run_build if props["plan"].get("build") else run_hands)(props["ah"]["shots"], props["plan"])
    out = Path(argv[1] if len(argv) > 1 else argv[0])
    out.write_text(json.dumps(props), encoding="utf-8")
    print(json.dumps(rep))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
