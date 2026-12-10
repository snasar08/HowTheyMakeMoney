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


def render_missing(plan: dict, cands: list, cache: Cache, render, scale: str, fracs: tuple, slots: int, stats: dict) -> None:
    """cands: [(key, shot)] not in the cache yet. Chunks of CHUNK candidates, up to `slots` stills processes at once."""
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
    chunks = [todo[i:i + CHUNK] for i in range(0, len(todo), CHUNK)]

    def one(ci_chunk):
        ci, chunk = ci_chunk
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
        return n_ok, len(chunk)

    if chunks:
        with ThreadPoolExecutor(max_workers=max(1, slots)) as ex:
            for n_ok, n in ex.map(one, list(enumerate(chunks))):
                stats["renders"] += n_ok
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

    def kind(self, shot: dict, probes: list) -> str:
        return "insert" if any(p.get("rig") for p in probes) else "mid"

    def shot_fails(self, probes: list, shot: dict, prefix: str) -> list:
        from . import quality_gates as qg
        pr = [dict(p, shot=0) for p in probes]
        sh = [shot]
        return qg.check_hands(pr, sh) + qg.check_held(pr, sh) + qg.check_props(pr, sh) + qg.check_face_cut(pr) + qg.check_person_cut(pr) + qg.check_object_pixels(pr, prefix)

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
            if rc.repeated_shots([(e["i"], e["img"]) for e in es] + [(i, rec["img"])], thresh=self.target):
                fails.append("repeated_shot")
            prev = [dict(p, shot=e["i"]) for e in es[-qg.FRAME_LOOKBACK:] for p in e["probes"]]
            with _tight(qg, rc):
                fr = [f for f in qg.check_framing(prev + [dict(p, shot=i) for p in rec["probes"]]) if f["rule"] == "same_framing" and f["shot"] == i]
            if fr:
                fails.append("same_framing")
        else:
            es = [e for e in earlier if e["kind"] == "insert"]
            box = (mine.get("obj") or {}).get("box")
            ins = [(e["i"], e["img"], (e["probes"][-1].get("obj") or {}).get("box")) for e in es] + [(i, rec["img"], box)]
            if rc.repeated_inserts(ins, thresh=self.target):
                fails.append("repeated_shot")
            if box:
                a = rc._crop_gray(rec["img"], box)
                for e in es:
                    eb = (e["probes"][-1].get("obj") or {}).get("box")
                    if eb:
                        worst = max(worst, rc.ssim(a, rc._crop_gray(e["img"], eb)))
            kind = lambda sh: str((sh.get("act") or {}).get("kind") or "")
            sz = [(e["i"], kind(e["shot"]), (e["probes"][-1].get("obj") or {}).get("wsize")) for e in es] + [(i, kind(rec["shot"]), (mine.get("obj") or {}).get("wsize"))]
            if rc.repeated_objects(sz, h_tol=rc.OBJ_HEIGHT_TOL * OBJ_MARGIN, w_tol=rc.OBJ_WIDTH_TOL * OBJ_MARGIN):
                fails.append("repeated_object")
            if rc.repeated_insert_setups([(e["i"], e["img"]) for e in es] + [(i, rec["img"])], thresh=rc.SETUP_MAX - SETUP_MARGIN):
                fails.append("repeated_setup")
        return fails, worst


# ---------------------------------------------------------------- the search

def search(shots: list, plan: dict, variants, gate=None, *, k: int | None = None, rounds: int | None = None, render=None, cache_dir=None, scale: str = SCALE, fracs: tuple = FRACS,
           slots: int | None = None, src_files=SRC_FILES, log=print) -> dict:
    """Edit `shots` in place: each searchable shot becomes its best passing candidate. variants(shots, i, k, rnd) -> up to k NEW shot dicts (copies with other levers) for shot i; [] = this shot is not searched.
    Returns {"renders", "cached", "failed", "seconds", "shots": n searched, "changed": [...], "unresolved": [...]}"""
    t0 = time.time()
    gate = gate or HandsGate(float(os.environ.get("SHOT_SEARCH_SSIM", SSIM_TARGET)))
    k = k or int(os.environ.get("SHOT_SEARCH_K", "5"))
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
    for rnd in range(rounds):
        want = range(n) if rnd == 0 else sorted(unresolved)
        batch = []
        for i in want:
            vs = ([copy.deepcopy(shots[i])] if rnd == 0 else []) + list(variants(shots, i, k - 1 if rnd == 0 else k, rnd))
            for v in vs[:k + 1]:
                key = cand_key(v, scale, fracs)
                if key in keys[i]:
                    continue
                pool[i].append(v)
                keys[i].append(key)
                batch.append((key, v))
        if rnd == 0 and not any(len(pool[i]) > 1 for i in range(n)):
            break      # nothing to search (no lever for any shot)
        render_missing(plan, batch, cache, render, scale, fracs, slots, stats)
        pick, unresolved = _greedy(n, pool, keys, cache, gate, fracs)
        rep["rounds"] = rnd + 1
        log(f"[shot_search] round {rnd}: {len(batch)} candidates ({stats['renders']} rendered, {stats['cached']} cached, {stats['failed']} failed), unresolved {sorted(unresolved)}")
        if not unresolved:
            break
    for i, c in pick.items():
        if c != 0:
            rep["changed"].append(i)
            shots[i].clear()
            shots[i].update(copy.deepcopy(pool[i][c]))
    rep["unresolved"] = sorted(unresolved)
    rep.update(stats, seconds=round(time.time() - t0, 1), shots=sum(1 for i in range(n) if len(pool[i]) > 1))
    return rep


def _greedy(n: int, pool: dict, keys: dict, cache: Cache, gate, fracs: tuple):
    """walk the shots in order; every shot takes its best candidate judged against the shots already taken. -> ({shot: candidate index}, {shots left with no passing candidate})"""
    earlier: list = []
    pick, bad = {}, set()
    for i in range(n):
        evs = []
        for c, key in enumerate(keys[i]):
            if not cache.has(key, fracs):
                continue
            probes = cache.probes(key)
            sh = pool[i][c]
            rec = {"i": i, "shot": sh, "probes": probes, "img": str(cache.img(key, fracs[-1]))}
            rec["kind"] = gate.kind(sh, probes)
            sf = gate.shot_fails(probes, sh, cache.prefix(key))
            rf, worst = gate.repeat(i, rec, earlier)
            fails = [x["rule"] for x in sf] + rf
            evs.append((c, not fails, len(fails), round(worst, 3), rec))
            if c == 0 and not fails:
                break      # the planner's own choice passes with the margin: keep it
        if not evs:
            continue
        good = [e for e in evs if e[1]]
        best = good[0] if good and good[0][0] == 0 else min(good, key=lambda e: (e[3], e[0])) if good else min(evs, key=lambda e: (e[2], e[3], e[0]))
        pick[i] = best[0]
        earlier.append(best[4])
        if not best[1]:
            bad.add(i)
    return pick, bad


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


def main(argv: list) -> int:
    props = json.loads(Path(argv[0]).read_text(encoding="utf-8"))
    rep = run_hands(props["ah"]["shots"], props["plan"])
    out = Path(argv[1] if len(argv) > 1 else argv[0])
    out.write_text(json.dumps(props), encoding="utf-8")
    print(json.dumps(rep))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
