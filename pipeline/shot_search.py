"""Dec 10 shot_search for LIVE IT (ported from style-s4 e9debfe + build-room f757e5f, generic engine kept, LIVE gate adapter written): a PLAN-TIME render search that predicts the render gate on its OWN measures.

WHY. The LIVE autofix only learns about repeated_shot / face_hidden / occlusion / hero_small ... after a whole reel was rendered (a cloud round trip per fix). Proxy predictors never matched the gate's pixel verdicts.
HOW. Round 0 renders only the planner's own pick of every shot (BOTH gate frames, 25% / 60% of the cut, at the gate's quick scale; all shots in a few batched stills.mjs calls, RENDER_SLOTS chunks in parallel) and a greedy pass walks the shots
in order, judging each against the shots ALREADY CHOSEN with the gate's own functions (quality_gates.check / check_build / check_colour / check_product_pixels / check_blob_frame per shot, quality_gates.REPEAT_MAD
blurred-picture difference against ALL earlier shots, repeat_check.repeated_inserts for hand inserts) with a MARGIN (picture difference 36 against the gate's 34). A shot that fails gets K fresh candidates in the next round
(live_variants_fn: other zones of his world far in colour from its neighbours, other camera combinations of the place track: side x size x background x hero position, other face / mid sizes); the passing candidate with the largest difference wins.
Renders are cached by a candidate hash (shot + plan + scale + every afterhour source file), so a rerun costs nothing. The act, the line, the cards, the zone-run rule (<= 2 shots in a row in one zone) and the act's indoor rule stay.

    from pipeline import shot_search
    rep = shot_search.run_live(shots, plan)       # edits `shots` in place, returns the report (renders, cache hits, seconds, unresolved shots)
    python -m pipeline.shot_search props.json [out.json]      # the same on a props file
TIME (Dec 11, a cloud job must end <= 40 min; cloud 48717244822: messi hit the 60 min limit, taylor's search alone took 37 min = 113 candidate renders x 2 stills at 8-9 s on the software GL, one slot): the search is bounded by a DEADLINE (search(deadline=) / run_live(deadline=),
SHOT_SEARCH_BUDGET seconds from now when not given). Before every round and every chunk of candidates it checks that the render PLUS the final confirm render (reserve = confirm_frames x measured seconds a still / slots) still fit; when they do not, the candidates that
cannot be afforded are dropped and the best plan so far stays. The money goes to the WORST shots first (shots that fail the gate's own thresholds, then the ones failing most rules; the best-ranked candidate of every shot before a second of any). Later rounds try fewer candidates
(SHOT_SEARCH_K_LATE) and the search stops after a round that resolved nothing. The chunks are sized so RENDER_SLOTS processes all have work (a 19-candidate round used to be ONE process).
Env: SHOT_SEARCH=0 turns it off (toon.ah_shots; tests/conftest.py sets it); SHOT_SEARCH_K (candidates per shot, 5), SHOT_SEARCH_ROUNDS (3), SHOT_SEARCH_MAD (36), SHOT_SEARCH_BUDGET (seconds the search may run, none = unlimited), SHOT_SEARCH_K_LATE (round 2 on, 4), RENDER_SLOTS (parallel stills processes).
"""
from __future__ import annotations

import copy
import hashlib
import json
import re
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
SCALE = "0.2"               # the gate's quick scale (run_loop: 0.4 x QUICK_SCALE_FACTOR 0.5)
CHUNK = 24                  # candidates per stills.mjs call
SRC_GLOB = "toon/src/videos/afterhour"      # every source file of the afterhour renderer (acts, room, probe ...) is part of the render cache key
MAD_TARGET = 36.0           # the gate's REPEAT_MAD is 34: a candidate must clear it with this margin (a stricter test)
FRACS = (0.25, 0.6)         # the LIVE gate's two frames of a shot (ci/run_gate.py "auto"); the LAST is the middle frame the repeat rule compares


def _src() -> tuple:
    return tuple(sorted(str(f.relative_to(ROOT)).replace(chr(92), "/") for ext in ("*.ts", "*.tsx") for f in (ROOT / SRC_GLOB).rglob(ext)))


def enabled() -> bool:
    return os.environ.get("SHOT_SEARCH", "1") not in ("0", "false", "")


def plan_hash(plan: dict, src_files=None) -> str:
    h = hashlib.sha1(json.dumps(plan, sort_keys=True, default=str).encode())
    for f in (src_files if src_files is not None else _src()):
        try:
            h.update((ROOT / f).read_bytes().replace(bytes([13, 10]), bytes([10])))
        except OSError:
            pass
    return h.hexdigest()[:12]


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
    """seconds one still costs on ONE slot (measured over the renders so far; 12 s before the first: the cloud's software GL does 8-14 s). Each stills.mjs call also pays a ~4 s bundle, spread over its frames."""
    return stats["sec"] / stats["frames"] if stats.get("frames") else 12.0


def render_missing(plan: dict, cands: list, cache: Cache, render, scale: str, frames_of, slots: int, stats: dict, deadline: float | None = None, reserve: float = 0.0) -> None:
    """cands: [(key, shot)] not in the cache yet, IN PRIORITY ORDER. Chunks of at most CHUNK candidates (6 under a deadline: the clock is checked before every chunk), sized so up to `slots` stills processes all have work.
    frames_of(shot) -> the probed frames as offsets from the shot's start. A chunk that would end after deadline - reserve is not rendered (stats["skipped"])."""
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
    size = max(3, min(CHUNK if deadline is None else 6, -(-len(todo) // max(1, slots)))) if todo else CHUNK      # (a round of 19 candidates on 3 slots = 3 chunks of 7, not one chunk of 19 on one process)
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


# ---------------------------------------------------------------- the search

def search(shots: list, plan: dict, variants, gate=None, *, k: int | None = None, rounds: int | None = None, render=None, cache_dir=None, scale: str = SCALE,
           slots: int | None = None, src_files=None, lazy: bool = False, deadline: float | None = None, confirm_frames: int = 0, log=print) -> dict:
    """Edit `shots` in place: each searchable shot becomes its best passing candidate. variants(shots, i, k, rnd) -> up to k NEW shot dicts (copies with other levers) for shot i; [] = this shot is not searched.
    lazy: round 0 renders only the planner's own picks, later rounds only the shots that still fail (a reel costs one still set + the failing shots' candidates).
    deadline = time.time() by which the search AND the final confirm render (confirm_frames stills at the gate's scale) must be done (SHOT_SEARCH_BUDGET seconds from now when not given; None = no limit): what cannot be afforded is not rendered,
    the worst shots are served first, the best plan so far stays.
    Returns {"renders", "cached", "failed", "seconds", "shots": n searched, "changed": [...], "unresolved": [...], "stopped": why the clock ended the search (absent = ran to the end)}"""
    t0 = time.time()
    gate = gate or LiveGate(float(os.environ.get("SHOT_SEARCH_MAD", MAD_TARGET)))
    k = k or int(os.environ.get("SHOT_SEARCH_K", "8"))
    k_repeat = int(os.environ.get("SHOT_SEARCH_K_REPEAT", "12"))
    k_late = int(os.environ.get("SHOT_SEARCH_K_LATE", "4"))
    rounds = rounds or int(os.environ.get("SHOT_SEARCH_ROUNDS", "2"))
    render = render or stills_renderer
    slots = slots or int(os.environ.get("RENDER_SLOTS", "1") or 1)
    if deadline is None and os.environ.get("SHOT_SEARCH_BUDGET"):
        deadline = t0 + float(os.environ["SHOT_SEARCH_BUDGET"])
    cache = Cache(Path(cache_dir) if cache_dir else Path(tempfile.gettempdir()) / "shot_search" / plan_hash(plan, src_files))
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
        """seconds the confirm render needs (the gate's scale costs ~25% more a still than the search's quick scale; one bundle; the stills split over the slots)"""
        return 0.0 if not confirm_frames else 6.0 + 1.25 * per_frame(stats) * confirm_frames / max(1, min(slots, confirm_frames // 3 or 1))

    def afford() -> int:
        """how many stills the clock still allows the search to render (all `slots` busy); 10**9 without a deadline"""
        if deadline is None:
            return 10 ** 9
        return max(0, int((deadline - time.time() - reserve() - 6.0) * max(1, slots) / per_frame(stats)))

    def priority(i: int) -> tuple:
        """the worst shots first: fails the gate's OWN thresholds, then the most rules failing, then the earlier shot"""
        return (0 if i in hard else 1, -len(getattr(gate, "why", {}).get(i) or []), i)

    if hasattr(gate, "bind"):      # Dec 11 (L12): the plan-time pixel preview (plan_pix): the gate's repeat distance on every shot's middle frame drawn IN ITS SLOT, before the expensive renders
        gate.bind(plan, shots, slots, lambda: (deadline, reserve() if deadline is not None else 0.0))
    prev = None
    for rnd in range(rounds):
        want = range(n) if rnd == 0 else sorted(unresolved, key=priority)
        batch, added = [], set()
        by_rank: dict = {}
        kks: dict = {}
        vs_all: dict = {}
        for i in want:
            kk = k if rnd == 0 else (k_late if rnd >= 2 else k)
            if rnd > 0 and "repeated_shot" in (getattr(gate, "why", {}).get(i) or []):
                kk = max(k, k_repeat) if rnd == 1 else max(k_late, k_repeat // 2)      # (Dec 10 round 3: a shot that still looks like an earlier one gets MORE candidates, the repeat is the hardest verdict to clear; Dec 11: fewer in round 3)
            kks[i] = kk
            more = 2 if (rnd > 0 and getattr(gate, "can_preview", lambda: False)()) else 1      # (a preview costs ~2 s, a rendered candidate ~30 s: twice the candidates are asked for, the preview keeps the kk best and drops the ones that repeat an earlier shot)
            vs_all[i] = ([copy.deepcopy(shots[i])] if rnd == 0 else []) + (list(variants(shots, i, kk * more - 1 if rnd == 0 else kk * more, rnd)) if not (lazy and rnd == 0) else [])
        if rnd == 0 and hasattr(gate, "preview"):
            gate.preview([(i, pool_or(pool, i, vs_all[i])) for i in range(n)])      # the planner's own picks in their slots
        elif hasattr(gate, "prescreen") and vs_all:
            vs_all = gate.prescreen(vs_all, lambda j: (pool[j][pick.get(j, 0)] if pool.get(j) else shots[j]), kks)
        for i in want:
            kk, vs = kks[i], vs_all.get(i, [])
            for rank, v in enumerate(vs[:kk + 1]):
                key = cand_key(v, scale, tuple(frames_of(v)))
                if key in keys[i]:
                    continue
                pool[i].append(v)
                keys[i].append(key)
                by_rank.setdefault(rank, []).append((i, key, v))
                if rnd > 0 or len(pool[i]) > 1:
                    added.add(i)
        for rank in sorted(by_rank):      # the best-ranked candidate of every shot before a second one of any; inside a rank the worst shot first (round 0 renders everything: the order only decides what the clock cuts)
            batch += [(key, v) for i, key, v in sorted(by_rank[rank], key=lambda x: priority(x[0]) if rnd else (x[0],))]
        if rnd == 0 and not lazy and not any(len(pool[i]) > 1 for i in range(n)):
            break      # nothing to search (no lever for any shot)
        if rnd > 0 and not added:
            break      # the shots left have no fresh candidate: nothing more to render
        if rnd > 0 and deadline is not None:
            nf = max(1, len(frames_of(batch[0][1])))
            room = afford() // nf
            if room < 2:
                rep["stopped"] = f"deadline before round {rnd} ({max(0, deadline - time.time()):.0f} s left, confirm needs {reserve():.0f} s)"
                break
            if len(batch) > room:
                rep["stopped"] = f"deadline in round {rnd}: {room} of {len(batch)} candidates affordable (worst shots first)"
                batch = batch[:room]      # (a dropped candidate stays in the pool: the greedy pass only reads rendered ones)
        render_missing(plan, batch, cache, render, scale, frames_of, slots, stats, deadline, reserve())
        pick, unresolved, hard = _greedy(n, pool, keys, cache, gate, frames_of)
        rep["rounds"] = rnd + 1
        log(f"[shot_search] round {rnd}: {len(batch)} candidates ({stats['renders']} rendered, {stats['cached']} cached, {stats['failed']} failed, {stats.get('skipped', 0)} skipped by the clock; {time.time() - t0:.0f} s, {per_frame(stats):.1f} s a still), unresolved {sorted(unresolved)}")
        log("[shot_search]   why: " + json.dumps({i: getattr(gate, "why", {}).get(i) for i in sorted(unresolved)}))
        if not unresolved or rep.get("stopped") or stats.get("skipped"):
            if stats.get("skipped") and not rep.get("stopped"):
                rep["stopped"] = f"deadline in round {rnd}"
            break
        now = (len(hard), len(unresolved))
        if prev is not None and now >= prev:      # Dec 11: a round that resolved nothing (no fewer shots failing the gate, no fewer unresolved): another round of next-ranked candidates rarely pays for its renders
            rep["stopped"] = f"round {rnd} resolved nothing"
            break
        prev = now
    for i, c in pick.items():
        if c != 0:
            rep["changed"].append(i)
            shots[i].clear()
            shots[i].update(copy.deepcopy(pool[i][c]))
    rep["unresolved"] = sorted(unresolved)
    rep["failing"] = sorted(hard)
    rep.update({kk: vv for kk, vv in stats.items() if kk in ("renders", "cached", "failed", "skipped")}, seconds=round(time.time() - t0, 1), per_still=round(per_frame(stats), 1), shots=sum(1 for i in range(n) if len(pool[i]) > 1))
    return rep


def pool_or(pool: dict, i: int, vs: list) -> dict:
    """the planner's own pick of shot i (the first candidate of round 0)"""
    return vs[0] if vs else (pool[i][0] if pool.get(i) else {})


def _greedy(n: int, pool: dict, keys: dict, cache: Cache, gate, frames_of):
    """walk the shots in order; every shot takes its best candidate judged against the shots already taken. A candidate is GOOD when it passes with the margin (tight); a shot whose only candidates fail the margin but pass the gate's own
    thresholds keeps the best of them. -> ({shot: candidate index}, {shots left with no candidate that passes the margin: they get fresh candidates}, {shots that fail the gate's own thresholds})"""
    earlier: list = []
    pick, bad, hard = {}, set(), set()
    cur = [copy.deepcopy(pool[x][0]) if pool.get(x) else {} for x in range(n)]      # the plan as the walk has it so far: the picks taken + the planner's own pick of every shot still to come (Dec 11 L10: joint plan-rule check)
    joint_ok = getattr(gate, "joint_ok", None)
    for i in range(n):
        evs = []
        for c, key in enumerate(keys[i]):
            if not cache.has(key, len(frames_of(pool[i][c]))):
                continue
            if c and joint_ok is not None and not joint_ok(cur, i, pool[i][c]):      # Dec 11 L10 (cloud 48757456625: 6 of 9 search picks were reverted whole, their repeated_shot pairs came back): a candidate that is fine ALONE can break a plan rule together with the OTHER picks (look_repeat / act_type_repeat / wide_repeat); judged here against the picks already taken, it never gets chosen
                continue
            probes = cache.probes(key)
            sh = pool[i][c]
            nf = len(probes)
            imgs = [str(cache.img(key, j)) for j in range(nf)]
            rec = {"i": i, "shot": sh, "probes": probes, "img": imgs[-1], "imgs": imgs, "pix": (getattr(gate, "pix", None) or {}).get(id(sh))}      # pix = the preview of this candidate IN ITS SLOT (plan_pix), the picture the repeat verdict is read from
            rec["kind"] = gate.kind(sh, probes)
            sf = [x["rule"] for x in gate.shot_fails(probes, sh, cache.prefix(key), imgs)]
            rf_t, worst = gate.repeat(i, rec, earlier, True)
            rf_l, _w = gate.repeat(i, rec, earlier, False)
            tight, loose = sf + rf_t, sf + rf_l
            evs.append((c, not tight, len(loose), len(tight), round(worst, 3), rec, tight))
            if c == 0 and not tight:
                break      # the planner's own choice passes with the margin: keep it
        if not evs:
            continue
        good = [e for e in evs if e[1]]
        best = good[0] if good and good[0][0] == 0 else min(good, key=lambda e: (e[4], e[0])) if good else min(evs, key=lambda e: (e[2], e[3], e[4], e[0]))
        pick[i] = best[0]
        cur[i] = pool[i][best[0]]
        earlier.append(best[5])
        if isinstance(getattr(gate, "chosen", None), dict):
            gate.chosen[i] = best[5]["shot"]
            gate.like[i] = [e["i"] for e in earlier[:-1] if (gate.dist(best[5], e) if hasattr(gate, "dist") else qg_dist(best[5]["img"], e["img"])) < gate.target]      # the earlier shots this pick still resembles (the next round's candidates are told apart from THESE first)
        why = getattr(gate, 'why', None)
        if isinstance(why, dict):
            why[i] = best[6]      # the rules the chosen candidate still fails with the margin (the log says WHY a shot stays unresolved)
        if not best[1]:
            bad.add(i)
        if best[2]:
            hard.add(i)
    return pick, bad, hard      # hard = the shots that still fail the gate's OWN thresholds




def qg_dist(img_a, img_b) -> float:
    from . import quality_gates as qg
    return qg.repeat_score(qg._repeat_thumb(img_a), qg._repeat_thumb(img_b))


# ---------------------------------------------------------------- the gate adapter (LIVE IT)

class LiveGate:
    """What the LIVE render gate would say about one candidate room shot, from BOTH its gate frames (25% / 60%), against the shots already chosen. Every verdict comes from the gate's own functions:
    quality_gates.check (occlusion, face_hidden, hero_small, text_off_screen, idle, idle_unjudged, face_covered ...), check_build, check_colour (jersey colour), check_product_pixels, check_blob_frame per shot;
    quality_gates.REPEAT_MAD blurred-picture difference of the middle frames against EVERY earlier shot (the gate's repeated_shot), repeat_check.repeated_inserts for hand inserts. Margin: difference 36 (gate 34)."""

    def __init__(self, mad_target: float = MAD_TARGET):
        self.target = mad_target
        self.why: dict = {}
        self.chosen: dict = {}      # shot index -> the candidate shot dict the greedy pass took (the next round's variants are judged against THESE, not the planner's picks)
        self.like: dict = {}        # shot index -> the earlier shots its pick still looks like
        self.joint_ok = None        # (cur shots, i, candidate) -> False when taking the candidate breaks a PLAN rule together with the picks already taken (set by run_live)

    def frames_of(self, shot: dict) -> list:
        n = int(shot["n"])
        return [int(n * f) for f in FRACS]

    # ---- Dec 11 (L12): the plan-time PIXEL PREVIEW (pipeline/plan_pix.py). The gate's repeated_shot compares the middle frames of the SLOTS of the reel; a candidate rendered in a search chunk has another slot index / start frame (crowd + act seeds,
    # camera move) than in the reel, so its picture was not the reel's. The preview draws the candidate IN ITS SLOT, tiny, and many of them in one browser page.
    def bind(self, plan: dict, shots: list, slots: int, clock) -> None:
        self.plan, self.shots, self.slots, self.clock = plan, shots, slots, clock
        self.pix: dict = {}      # id(candidate shot dict) -> Path of its preview
        self.dropped = 0

    def can_preview(self) -> bool:
        from . import plan_pix as pp
        return pp.enabled() and getattr(self, "plan", None) is not None

    def preview(self, items: list) -> None:
        """items [(slot, candidate shot)]: draw the ones not drawn yet (the clock decides how many); a candidate with no picture keeps the old verdict (its search render)"""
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

    def dist(self, a: dict, b: dict) -> float:
        """picture difference of two candidates (records with img / pix): on their previews when both have one, else on the search renders"""
        from . import plan_pix as pp
        if a.get("pix") and b.get("pix"):
            return pp.dist(a["pix"], b["pix"])
        return qg_dist(a["img"], b["img"])

    def prescreen(self, cands: dict, picks, keep: dict) -> dict:
        """cands {slot: [candidate shots]} -> the same, each list cut to the candidates whose preview is >= the target (36) away from EVERY earlier shot's pick (the gate compares a shot with all earlier ones) and sorted farthest first
        (min distance to the earlier picks, then to the later picks: a candidate that copies a later shot's picture is worse than one that does not). At most keep[slot]. A candidate that could not be drawn stays, last. Costs ~2 s a candidate."""
        from . import plan_pix as pp
        if not self.can_preview():
            return cands
        n = len(self.shots)
        base = [(j, picks(j)) for j in range(n)]
        self.preview(base + [(i, c) for i, vs in cands.items() for c in vs])
        out: dict = {}
        for i, vs in cands.items():
            early = [self.pix[id(picks(j))] for j in range(i) if id(picks(j)) in self.pix]
            later = [self.pix[id(picks(j))] for j in range(i + 1, n) if id(picks(j)) in self.pix]
            ranked, blind = [], []
            for c in vs:
                pc = self.pix.get(id(c))
                if pc is None or not early:
                    blind.append(c)
                    continue
                d0 = min(pp.dist(pc, e) for e in early)
                if d0 < self.target:
                    self.dropped += 1
                    continue
                ranked.append((-min(d0, 60.0), -min([pp.dist(pc, x) for x in later] or [60.0]), c))
            ranked.sort(key=lambda t: (t[0], t[1]))
            out[i] = ([c for _a, _b, c in ranked] + blind)[:keep.get(i, len(vs)) + 1]
        return out

    def kind(self, shot: dict, probes: list) -> str:
        return "insert" if (shot.get("act") or {}).get("pins") else "mid"

    def shot_fails(self, probes: list, shot: dict, prefix: str, imgs: list | None = None) -> list:
        from . import quality_gates as qg
        pr = [dict(p, shot=0) for p in probes]
        sh = [shot]
        pr_last = pr + [{"shot": 1, "f": -1}]      # (a later shot exists: the "last shot shows his face" rule belongs to the real last shot of the reel)
        out = qg.check(pr_last)["fails"] + qg.check_build(pr, sh) + qg.check_colour(pr, prefix, sh) + qg.check_face_dark(pr, prefix, sh) + qg.check_head_grey(pr, prefix, sh) + qg.check_framing(pr_last, sh) + qg.check_product_pixels(pr, prefix) + qg.check_blob_frame(pr, prefix)
        return [x for x in out if x.get("shot") == 0]

    def repeat(self, i: int, rec: dict, earlier: list, tight: bool = True) -> tuple:
        """-> (fails [rule strings], similarity score: higher = more alike an earlier shot). tight = with the margin (the planner's target); False = the gate's own threshold (what really fails)"""
        from . import quality_gates as qg
        from . import repeat_check as rc
        fails, worst = [], 0.0
        dmin = min([self.dist(rec, e) for e in earlier] or [100.0])      # (Dec 11 L12: on the in-slot previews when there are some)
        worst = 1.0 - dmin / 100.0
        if dmin < (self.target if tight else qg.REPEAT_MAD):
            fails.append("repeated_shot")
        if rec["kind"] == "insert":
            box = ((rec["probes"][-1].get("product") or {}).get("box"))
            if box:
                es = [(e["i"], e["img"], (e["probes"][-1].get("product") or {}).get("box")) for e in earlier if e["kind"] == "insert" and (e["probes"][-1].get("product") or {}).get("box")]
                if any(x["shot"] == i for x in rc.repeated_inserts(es + [(i, rec["img"], box)])):
                    fails.append("repeated_insert")
        return fails, worst


# ---------------------------------------------------------------- LIVE levers

PLAN_RULES = ("zone_run", "zone_track", "act_zone_repeat", "act_run_look", "wide_repeat", "card_repeat", "hero_idle_act", "hero_act_line", "indoor_act_outdoors", "zone_face_dark", "card_framing", "pair_framing", "pic_framing", "act_idle_plan", "sit_window", "act_turn", "card_text", "look_repeat", "act_type_repeat", "act_adjacent", "act_cap")
PX_REPAIR_MIN = 35.0      # the plan check swaps a repeated shot for a candidate whose preview is at least this far (gate 34 + 1: the preview reads the gate's distance within ~1, mean error 0.85, max 5.6 on 648 pairs) from EVERY other shot of the reel
LIKE_NEED = 55.0      # a candidate should be predicted this far (toon.look_pred) from the shots its predecessor still looked like


def live_variants_fn(plan: dict, gate=None):
    """variants() for the LIVE planner: the levers of toon.live_levers (zone, zone TONE, camera combination, face / mid / wide / prop picture variant, a pitch shot's own camera; picture cuts included since round 3).
    Candidates that would break a PLAN rule (zone run, wide repeat, face too dark ...) are dropped BEFORE any render (they used to be rendered and then reverted whole). The order: the STRONGEST lever first = the smallest
    toon.look_deficit (calibrated on the gate's real pixel difference: zone colour / same place), judged against the shots the greedy pass really chose, plus the shots the failing pick still looked like (gate.like) counted double;
    then one candidate per zone before a second of any (a zone is the lever that moves the pixels, a camera nudge inside one zone does not)."""
    from . import quality_gates as qg
    from . import toon
    zones = plan.get("live_zones") or []
    nz = len(zones)
    seen: dict = {}
    base: dict = {}

    def broken(shots: list) -> set:
        return {(f["rule"], f["shot"]) for f in qg.check_plan(shots, True, nz) if f["rule"] in PLAN_RULES}

    def variants(shots: list, i: int, k: int, rnd: int) -> list:
        if "b" not in base:
            base["b"] = broken(shots)
        chosen = getattr(gate, "chosen", None) or {}
        like = (getattr(gate, "like", None) or {}).get(i) or []
        cands = toon.live_levers(shots, i, zones, max(k * 4, 12), rnd, seen, types=True)
        view = [chosen.get(j, shots[j]) if j < i else shots[j] for j in range(len(shots))]
        scored = []
        for c in cands:
            old, old_view = shots[i], view[i]
            shots[i] = view[i] = c
            try:
                if broken(shots) - base["b"]:
                    continue
                me = toon.look_of(c)
                extra = sum(max(0.0, LIKE_NEED - toon.look_pred(me, toon.look_of(view[j]))) for j in like if me and toon.look_of(view[j]))
                scored.append((toon.look_deficit(view, i) + 2.0 * extra, c))
            finally:
                shots[i], view[i] = old, old_view
        scored.sort(key=lambda x: x[0])
        per_zone: dict = {}
        for _s, c in scored:
            per_zone.setdefault(c.get("zi"), []).append(c)
        out: list = []
        while len(out) < k and any(per_zone.values()):      # round robin over the zones, the best candidate of a zone first
            for zi in sorted(per_zone, key=lambda z: scored_rank(scored, per_zone[z])):
                if per_zone[zi] and len(out) < k:
                    out.append(per_zone[zi].pop(0))
        return out

    def scored_rank(scored, lst):
        return next((n for n, (_s, c) in enumerate(scored) if lst and c is lst[0]), 10 ** 6)

    return variants


def run_live(shots: list, plan: dict, **kw) -> dict:
    """the LIVE shot search on a planned shot list (edits `shots`); never raises: a failure leaves the plan as it was. A pick that would break a PLAN rule (zone run, act / zone repeat, act run look ...) is reverted."""
    try:
        from . import quality_gates as qg
        from . import room_kits as _rk
        _rk.refresh_zone_faces(plan, shots)      # Dec 11: zone["face"] is the model of the day the props were planned
        before = copy.deepcopy(shots)
        nz = len(plan.get("live_zones") or [])
        base_fails = {(f["rule"], f["shot"]) for f in qg.check_plan(shots, True, nz) if f["rule"] in PLAN_RULES}
        gate = LiveGate(float(os.environ.get("SHOT_SEARCH_MAD", MAD_TARGET)))

        def joint_ok(cur: list, i: int, cand: dict) -> bool:
            old = cur[i]
            cur[i] = cand
            try:
                return not ({(f["rule"], f["shot"]) for f in qg.check_plan(cur, True, nz) if f["rule"] in PLAN_RULES} - base_fails)
            finally:
                cur[i] = old

        gate.joint_ok = joint_ok
        rep = search(shots, plan, live_variants_fn(plan, gate), gate, lazy=True, k=kw.pop("k", None) or int(os.environ.get("SHOT_SEARCH_K", "8")),
                     rounds=kw.pop("rounds", None) or int(os.environ.get("SHOT_SEARCH_ROUNDS", "3")), **kw)
        for _ in range(3):
            newf = [f for f in qg.check_plan(shots, True, nz) if f["rule"] in PLAN_RULES and (f["rule"], f["shot"]) not in base_fails]
            hit = {f["shot"] for f in newf}
            named = {int(m) for f in newf for m in re.findall(r"(?:shot|by shot|like shot) (\d+)", str(f.get("detail")))}      # Dec 10 round 2 (messi 13 act_zone_repeat "already played by shot 8": shot 8 was the changed one, 5 shots away, so the revert missed it): the shots a rule NAMES go back too
            changed = set(rep.get("changed") or [])
            bad = (hit | {i - 1 for i in hit} | named) & changed      # (a plan rule compares a shot with its neighbour: the changed one of the pair goes back, not only the one the rule names)
            if not bad:
                break
            for i in bad:
                shots[i].clear()
                shots[i].update(copy.deepcopy(before[i]))
            rep["changed"] = [i for i in rep["changed"] if i not in bad]
            rep["reverted"] = sorted(set(rep.get("reverted") or []) | bad)
        return rep
    except Exception as e:  # noqa: BLE001
        print(f"[shot_search] live search skipped: {type(e).__name__}: {e}", flush=True)
        return {"skipped": str(e)}


def partners_of(rep: dict, fails: list, limit: int = 3) -> list:
    """Dec 12 (L27, HANDS H20 port): the EARLIER shots the failing shots of a plan-time check look like (rep["px_pairs"] closer than PX_REPAIR_MIN, the nearest picture first), shots that fail themselves excluded; at most `limit`"""
    out: list = []
    for i in fails:
        near = sorted((x["d"], x["j"] if x["i"] == i else x["i"]) for x in rep.get("px_pairs", []) if i in (x["i"], x["j"]) and x["d"] < PX_REPAIR_MIN)
        for _d, j in near:
            if j not in fails and j not in out:
                out.append(j)
                break
    return sorted(out)[:limit]


def px_check(shots: list, plan: dict, deadline: float | None = None, confirm_frames: int = 0, slots: int | None = None, repair: bool = True, passes: int = 3, log=print) -> dict:
    """Dec 11 (L12) PLAN CHECK, run by ci/run_gate.py after the search and BEFORE the full render: the gate's repeated_shot on the tiny in-slot previews of the plan as it stands (plan_pix.check), the table of every close pair (`px_pairs`) logged.
    repair: a shot that repeats an earlier one gets candidates (the search's levers), the previews decide (the farthest from EVERY other shot of the reel, earlier AND later, and >= the search's target 36) and the plan is edited in place;
    then the check runs again (only the changed slots are drawn again). The clock: nothing is drawn when the page + the confirm render would pass the deadline. Never raises (a failure leaves the plan as it was).
    -> {"before": check, "after": check, "repaired": [{"shot", "from", "to"}], "px_pairs", "fails", ...}"""
    from . import plan_pix as pp
    out: dict = {"enabled": pp.enabled()}
    if not pp.enabled():
        return out
    try:
        slots = slots or max(1, int(os.environ.get("RENDER_SLOTS", "1") or 1))
        t0 = time.time()
        reserve = lambda: 0.0 if not confirm_frames else 6.0 + 1.25 * 3.0 * confirm_frames / max(1, min(slots, confirm_frames // 3 or 1))      # noqa: E731  (the confirm render at ~3 s a still when the search did not measure it)
        dl = None if deadline is None else deadline - reserve()
        rep = pp.check(plan, shots, slots=slots, deadline=dl)
        out["before"] = {k: rep.get(k) for k in ("fails", "near", "frames", "of", "seconds", "per_frame", "scale", "skipped")}
        out["px_pairs"], out["fails"] = rep.get("px_pairs", []), rep.get("fails", [])
        log(f"[plan_pix] {rep.get('frames')} previews of {rep.get('of')} shots in {rep.get('seconds')} s ({rep.get('per_frame')} s a frame): repeated_shot at plan time {[(f['shot']) for f in rep.get('fails', [])]}, near {[(x['i'], x['j'], x['d']) for x in rep.get('near', [])]}")
        out["repaired"] = []
        out["cand_stats"] = []
        if repair and rep.get("fails") and not rep.get("skipped"):
            gate = LiveGate(float(os.environ.get("SHOT_SEARCH_MAD", MAD_TARGET)))
            gate.bind(plan, shots, slots, lambda: (dl, 0.0))
            gate.chosen = {j: shots[j] for j in range(len(shots))}
            variants = live_variants_fn(plan, gate)
            from . import toon
            from . import quality_gates as qg
            palette0 = list(toon.FAR_PALETTE)
            far_ids, zones, nz, far_seen = set(), plan.get("live_zones") or [], len(plan.get("live_zones") or []), {}
            def broken_now(cur: list) -> set:
                return {(f["rule"], f["shot"]) for f in qg.check_plan(cur, True, nz) if f["rule"] in PLAN_RULES}
            base_b = broken_now(shots)      # (re-read at the start of every pass and before every pick: the picks of this repair move the baseline, two picks must not break look_repeat / act_type_repeat TOGETHER)

            def plan_ok(cur: list, i: int, c: dict) -> bool:      # a repair candidate may not newly break a PLAN rule (zone run, look_repeat, face too dark, framing ...)
                old = cur[i]
                cur[i] = c
                try:
                    return not (broken_now(cur) - base_b)
                finally:
                    cur[i] = old

            def far_budget(nbad: int, ps: int) -> int:      # far candidates a failing shot gets in this pass: what the clock allows (a preview ~per_frame s, one page for all), 14 .. 40
                if dl is None:
                    return 24
                left = dl - time.time() - 40
                return max(6, min(40, int(left / max(1.0, pp.per_frame()) / max(1, nbad) / (passes - ps) / 1.3)))
            def free_colours(exclude: set) -> list:
                """Dec 11 (L14 round 3): the wall colours NO other shot of the reel has - from the previews themselves (the top 5 of the 14 thumbnail rows = wall + ceiling, mean colour per shot): the grid of 125 colours, the ones farthest
                from every other shot's wall first, spaced >= 90 apart. They replace the fixed far palette (tones 8-15) in this repair, so the far candidates aim at the hole the reel left, not at a guess."""
                walls = []
                for j in range(len(shots)):
                    if j in exclude:
                        continue
                    pj = gate.pix.get(id(shots[j]))
                    if pj is not None:
                        th = pp.thumb(pj)[:40]
                        walls.append(tuple(sum(px[c] for px in th) / len(th) for c in range(3)))
                if not walls:
                    return []
                grid = [(r, g, b) for r in (20, 70, 128, 190, 235) for g in (20, 70, 128, 190, 235) for b in (20, 70, 128, 190, 235)]
                score = lambda col: min(sum(abs(col[c] - w[c]) for c in range(3)) / 3 for w in walls)      # noqa: E731  (the gate's own measure, on one cell)
                pick: list = []
                for col in sorted(grid, key=lambda c: -score(c)):
                    if all(sum(abs(col[c] - q[c]) for c in range(3)) / 3 >= 30 for q in pick):
                        pick.append(col)
                    if len(pick) == len(toon.FAR_PALETTE):
                        break
                return ["#%02x%02x%02x" % tuple(int(v) for v in c) for c in pick]
            for ps in range(passes):
                fails_now = sorted({f["shot"] for f in rep["fails"]})
                partners = partners_of(rep, fails_now) if ps >= 1 else []      # Dec 12 (L27, ported from HANDS H20 _joint): a repeat is a PAIR - a shot no candidate can pull away from the earlier shot it repeats (pass 0 found 27 - 35 of 36 for 5 / 12 / 16) is solved TOGETHER with that partner
                bad = sorted(set(fails_now) | set(partners))
                if not fails_now:
                    break
                if dl is not None:      # Dec 12 (L35, cloud 49000548993: 8 repeats x 12 candidate previews x 16 s did not fit the clock, so the repair NEVER ran on messi / osaka / dolly / kelly): a pass repairs as many of the failing shots as the clock allows (the earlier ones first) instead of none
                    room = int((dl - time.time() - 20 - pp.per_frame() * 4) / max(1.0, pp.per_frame()) / 12)
                    if room < 1:
                        break
                    bad = bad[:room]
                base_b = broken_now(shots)
                snap = {j: copy.deepcopy(shots[j]) for j in partners}
                pre = (len(fails_now), len(rep.get("near") or []))
                holes = free_colours(set(bad))
                if holes and holes != toon.FAR_PALETTE:
                    toon.FAR_PALETTE[:] = holes
                    far_seen.clear()      # (the tones 8-15 are other colours now: nothing of the old pick is "done")
                n_far = far_budget(len(bad), ps)
                cands = {}
                for i in bad:      # (every failing shot's candidates in ONE preview call: a page costs ~17 s before its first picture)
                    near_c = list(variants(shots, i, 6, 1 + ps))      # the search's one-lever candidates ...
                    far_c = toon.live_far_levers(shots, i, zones, n_far, ps, far_seen, accept=lambda c, i=i: plan_ok(shots, i, c))      # ... and the FAR ones (L14): zone x tone x framing together
                    cands[i] = near_c + far_c
                    far_ids.update(id(c) for c in far_c)
                gate.preview([(j, shots[j]) for j in range(len(shots))] + [(i, c) for i in bad for c in cands[i]])
                for i in bad:      # earlier shots first: a pick is judged against the shots as they stand now (picks already taken included), earlier AND later
                    others = [x for x in (gate.pix.get(id(shots[j])) for j in range(len(shots)) if j != i) if x]
                    best = None
                    ds = []
                    for c in cands[i]:
                        pc = gate.pix.get(id(c))
                        if pc is None or not others:
                            continue
                        d = min(pp.dist(pc, o) for o in others)
                        ds.append(d)
                        if d >= PX_REPAIR_MIN and (best is None or d > best[0]) and plan_ok(shots, i, c):      # (judged against the picks already taken in THIS pass)
                            best = (d, c)
                    out["cand_stats"].append({"pass": ps, "shot": i, "tried": len(cands[i]), "drawn": len(ds), "far": sum(1 for c in cands[i] if id(c) in far_ids), "best": round(max(ds), 1) if ds else None, "over_min": sum(1 for d in ds if d >= PX_REPAIR_MIN)})
                    if best is not None:
                        out["repaired"].append({"shot": i, **({"partner": ps} if i in partners else {}), "from": {"zi": shots[i].get("zi"), "view": shots[i].get("view"), "pic": shots[i].get("pic")}, "to": {"zi": best[1].get("zi"), "view": best[1].get("view"), "pic": best[1].get("pic")}, "min_distance": round(best[0], 1)})
                        shots[i].clear()
                        shots[i].update(copy.deepcopy(best[1]))
                        gate.pix[id(shots[i])] = gate.pix.get(id(best[1]))
                log(f"[plan_pix] pass {ps}: candidates {[(x['shot'], x['tried'], x['far'], x['best'], x['over_min']) for x in out['cand_stats'] if x['pass'] == ps]} (shot, tried, far, best distance, >= {PX_REPAIR_MIN:.0f}), partners {partners}")
                rep = pp.check(plan, shots, slots=slots, deadline=dl)
                moved = [j for j in partners if shots[j] != snap[j]]
                if moved and (len({f["shot"] for f in rep["fails"]}) >= pre[0] or len(rep.get("near") or []) > pre[1]):      # a partner move that cured no repeat goes back (its picture was judged on a preview only); Dec 12 (L28, repeated_shot 7 -> 9 after L27's partner solve): so does one that moved the partner into NEW near collisions (a preview distance 34 - 36 is a coin flip in the real render: oprah / jokic had 5 - 8 such pairs)
                    for j in moved:
                        shots[j].clear()
                        shots[j].update(snap[j])
                        gate.pix.pop(id(shots[j]), None)
                    out["repaired"] = [r for r in out["repaired"] if not (r["shot"] in moved and r.get("partner") == ps)]
                    log(f"[plan_pix] pass {ps}: partner move of {moved} cured nothing, undone")
                    rep = pp.check(plan, shots, slots=slots, deadline=dl)
            toon.FAR_PALETTE[:] = palette0
            out["after"] = {k: rep.get(k) for k in ("fails", "near", "frames", "of", "seconds", "per_frame", "scale", "skipped")}
            out["px_pairs"], out["fails"] = rep.get("px_pairs", []), rep.get("fails", [])
            log(f"[plan_pix] repaired {[r['shot'] for r in out['repaired']]}; repeated_shot at plan time now {[(f['shot']) for f in rep.get('fails', [])]}")
        out["seconds"] = round(time.time() - t0, 1)
        out["stats"] = dict(pp.STATS)
    except Exception as e:  # noqa: BLE001
        out["error"] = f"{type(e).__name__}: {e}"
        log(f"[plan_pix] plan check skipped: {out['error']}")
    return out


def main(argv: list) -> int:
    props = json.loads(Path(argv[0]).read_text(encoding="utf-8"))
    rep = run_live(props["ah"]["shots"], props["plan"])
    out = Path(argv[1] if len(argv) > 1 else argv[0])
    out.write_text(json.dumps(props), encoding="utf-8")
    print(json.dumps(rep))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
