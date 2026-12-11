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
Env: SHOT_SEARCH=0 turns it off (toon.ah_shots; tests/conftest.py sets it); SHOT_SEARCH_K (candidates per shot, 5), SHOT_SEARCH_ROUNDS (3), SHOT_SEARCH_MAD (36), RENDER_SLOTS (parallel stills processes).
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


def render_missing(plan: dict, cands: list, cache: Cache, render, scale: str, frames_of, slots: int, stats: dict) -> None:
    """cands: [(key, shot)] not in the cache yet. Chunks of CHUNK candidates, up to `slots` stills processes at once. frames_of(shot) -> the probed frames as offsets from the shot's start."""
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
    chunks = [todo[i:i + CHUNK] for i in range(0, len(todo), CHUNK)]

    def one(ci_chunk):
        ci, chunk = ci_chunk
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
        return n_ok, len(chunk)

    if chunks:
        with ThreadPoolExecutor(max_workers=max(1, slots)) as ex:
            for n_ok, n in ex.map(one, list(enumerate(chunks))):
                stats["renders"] += n_ok
                stats["failed"] += n - n_ok


# ---------------------------------------------------------------- the search

def search(shots: list, plan: dict, variants, gate=None, *, k: int | None = None, rounds: int | None = None, render=None, cache_dir=None, scale: str = SCALE,
           slots: int | None = None, src_files=None, lazy: bool = False, log=print) -> dict:
    """Edit `shots` in place: each searchable shot becomes its best passing candidate. variants(shots, i, k, rnd) -> up to k NEW shot dicts (copies with other levers) for shot i; [] = this shot is not searched.
    lazy: round 0 renders only the planner's own picks, later rounds only the shots that still fail (a reel costs one still set + the failing shots' candidates).
    Returns {"renders", "cached", "failed", "seconds", "shots": n searched, "changed": [...], "unresolved": [...]}"""
    t0 = time.time()
    gate = gate or LiveGate(float(os.environ.get("SHOT_SEARCH_MAD", MAD_TARGET)))
    k = k or int(os.environ.get("SHOT_SEARCH_K", "8"))
    k_repeat = int(os.environ.get("SHOT_SEARCH_K_REPEAT", "12"))
    rounds = rounds or int(os.environ.get("SHOT_SEARCH_ROUNDS", "2"))
    render = render or stills_renderer
    slots = slots or int(os.environ.get("RENDER_SLOTS", "1") or 1)
    cache = Cache(Path(cache_dir) if cache_dir else Path(tempfile.gettempdir()) / "shot_search" / plan_hash(plan, src_files))
    stats = {"renders": 0, "cached": 0, "failed": 0}
    n = len(shots)
    pool: dict = {i: [] for i in range(n)}      # shot index -> [candidate shot dicts], the planner's own first
    keys: dict = {i: [] for i in range(n)}
    unresolved: set = set()
    rep = {"changed": [], "unresolved": [], "rounds": 0}
    pick: dict = {}
    hard: set = set()
    frames_of = gate.frames_of
    for rnd in range(rounds):
        want = range(n) if rnd == 0 else sorted(unresolved)
        batch, added = [], set()
        for i in want:
            kk = k if rnd == 0 or "repeated_shot" not in (getattr(gate, "why", {}).get(i) or []) else max(k, k_repeat)      # (Dec 10 round 3: a shot that still looks like an earlier one gets MORE candidates, the repeat is the hardest verdict to clear)
            vs = ([copy.deepcopy(shots[i])] if rnd == 0 else []) + (list(variants(shots, i, kk - 1 if rnd == 0 else kk, rnd)) if not (lazy and rnd == 0) else [])
            for v in vs[:kk + 1]:
                key = cand_key(v, scale, tuple(frames_of(v)))
                if key in keys[i]:
                    continue
                pool[i].append(v)
                keys[i].append(key)
                batch.append((key, v))
                if rnd > 0 or len(pool[i]) > 1:
                    added.add(i)
        if rnd == 0 and not lazy and not any(len(pool[i]) > 1 for i in range(n)):
            break      # nothing to search (no lever for any shot)
        if rnd > 0 and not added:
            break      # the shots left have no fresh candidate: nothing more to render
        render_missing(plan, batch, cache, render, scale, frames_of, slots, stats)
        pick, unresolved, hard = _greedy(n, pool, keys, cache, gate, frames_of)
        rep["rounds"] = rnd + 1
        log(f"[shot_search] round {rnd}: {len(batch)} candidates ({stats['renders']} rendered, {stats['cached']} cached, {stats['failed']} failed), unresolved {sorted(unresolved)}")
        log("[shot_search]   why: " + json.dumps({i: getattr(gate, "why", {}).get(i) for i in sorted(unresolved)}))
        if not unresolved:
            break
    for i, c in pick.items():
        if c != 0:
            rep["changed"].append(i)
            shots[i].clear()
            shots[i].update(copy.deepcopy(pool[i][c]))
    rep["unresolved"] = sorted(unresolved)
    rep["failing"] = sorted(hard)
    rep.update(stats, seconds=round(time.time() - t0, 1), shots=sum(1 for i in range(n) if len(pool[i]) > 1))
    return rep


def _greedy(n: int, pool: dict, keys: dict, cache: Cache, gate, frames_of):
    """walk the shots in order; every shot takes its best candidate judged against the shots already taken. A candidate is GOOD when it passes with the margin (tight); a shot whose only candidates fail the margin but pass the gate's own
    thresholds keeps the best of them. -> ({shot: candidate index}, {shots left with no candidate that passes the margin: they get fresh candidates}, {shots that fail the gate's own thresholds})"""
    earlier: list = []
    pick, bad, hard = {}, set(), set()
    for i in range(n):
        evs = []
        for c, key in enumerate(keys[i]):
            if not cache.has(key, len(frames_of(pool[i][c]))):
                continue
            probes = cache.probes(key)
            sh = pool[i][c]
            nf = len(probes)
            imgs = [str(cache.img(key, j)) for j in range(nf)]
            rec = {"i": i, "shot": sh, "probes": probes, "img": imgs[-1], "imgs": imgs}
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
        earlier.append(best[5])
        if isinstance(getattr(gate, "chosen", None), dict):
            gate.chosen[i] = best[5]["shot"]
            gate.like[i] = [e["i"] for e in earlier[:-1] if qg_dist(best[5]["img"], e["img"]) < gate.target]      # the earlier shots this pick still resembles (the next round's candidates are told apart from THESE first)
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

    def frames_of(self, shot: dict) -> list:
        n = int(shot["n"])
        return [int(n * f) for f in FRACS]

    def kind(self, shot: dict, probes: list) -> str:
        return "insert" if (shot.get("act") or {}).get("pins") else "mid"

    def shot_fails(self, probes: list, shot: dict, prefix: str, imgs: list | None = None) -> list:
        from . import quality_gates as qg
        pr = [dict(p, shot=0) for p in probes]
        sh = [shot]
        pr_last = pr + [{"shot": 1, "f": -1}]      # (a later shot exists: the "last shot shows his face" rule belongs to the real last shot of the reel)
        out = qg.check(pr_last)["fails"] + qg.check_build(pr, sh) + qg.check_colour(pr, prefix, sh) + qg.check_face_dark(pr, prefix, sh) + qg.check_product_pixels(pr, prefix) + qg.check_blob_frame(pr, prefix)
        return [x for x in out if x.get("shot") == 0]

    def repeat(self, i: int, rec: dict, earlier: list, tight: bool = True) -> tuple:
        """-> (fails [rule strings], similarity score: higher = more alike an earlier shot). tight = with the margin (the planner's target); False = the gate's own threshold (what really fails)"""
        from . import quality_gates as qg
        from . import repeat_check as rc
        fails, worst = [], 0.0
        mine = qg._repeat_thumb(rec["img"])
        dmin = min([qg.repeat_score(mine, qg._repeat_thumb(e["img"])) for e in earlier] or [100.0])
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

PLAN_RULES = ("zone_run", "zone_track", "act_zone_repeat", "act_run_look", "wide_repeat", "card_repeat", "hero_idle_act", "indoor_act_outdoors", "zone_face_dark", "card_framing", "pair_framing", "pic_framing", "act_idle_plan", "card_text")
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
        cands = toon.live_levers(shots, i, zones, max(k * 4, 12), rnd, seen)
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
        before = copy.deepcopy(shots)
        nz = len(plan.get("live_zones") or [])
        base_fails = {(f["rule"], f["shot"]) for f in qg.check_plan(shots, True, nz) if f["rule"] in PLAN_RULES}
        gate = LiveGate(float(os.environ.get("SHOT_SEARCH_MAD", MAD_TARGET)))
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


def main(argv: list) -> int:
    props = json.loads(Path(argv[0]).read_text(encoding="utf-8"))
    rep = run_live(props["ah"]["shots"], props["plan"])
    out = Path(argv[1] if len(argv) > 1 else argv[0])
    out.write_text(json.dumps(props), encoding="utf-8")
    print(json.dumps(rep))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
