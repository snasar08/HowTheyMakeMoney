"""Dec 10 shot_search for WORLD (ported in spirit from style-s4 e9debfe / build-room f757e5f / style-s2 51da08e): a PLAN-TIME render search that judges every shot on the gate's OWN measures.

WHY. WORLD's plan-time framing (world_plan.py) measures the real camera with the probe rules, but the PIXEL gates (SSIM repeat against every earlier shot, face luma, caption ink, environment luma) and the cross-shot
probe rules only run after a whole reel was rendered; the autofix then guesses (move / R / swing) one round per cloud trip. Here the real renderer judges candidates before the gate does.
HOW. The WORLD is one shared object (one camera track, parts with a composition + a side), so a candidate is not a shot laid out in a mini reel: it is the same props with ONE part changed (composition / camera side), rendered at THAT shot's two gate
frames (qg.auto_frames). Round 0 renders the planner's own plan at every gate frame (what the cloud gate renders) and runs quality_gates.full_verdict on it (the gate's own function: probe rules + pixel gates + SSIM repeat). Each shot that fails
gets K fresh candidates (the planner's composition ranking: the next compositions whose repeat key no other part uses, the other side of the pad, camera-side offsets for inserts); candidates of shots on DIFFERENT lines are rendered together
(one stills.mjs call = one bundle: parts of one line depend on each other's composition, parts of other lines do not); every candidate is substituted into the reel's probes + stills and the WHOLE gate is run again, so a candidate that cures
shot i but breaks shot i+1 (the SSIM repeat compares every shot with the earlier ones) is seen. A candidate is taken only when the reel's fail count drops (or stays and shot i has fewer). Renders are cached by a hash of the props + every afterhour source file.

    from pipeline import shot_search
    rep = shot_search.run_world(props)          # edits props in place (the parts of ah.shots[*].world.full), returns the report
    python -m pipeline.shot_search props.json [out.json]
TIME (Dec 10, job <= 40 min): every render is ~6.5 s per still on the cloud's software GL, so the search is bounded by a DEADLINE (run_world deadline= / SHOT_SEARCH_BUDGET seconds): before every round, group and candidate render it checks that the render plus the final
confirm still fit, stops when they do not and keeps the best plan so far (accepted candidates are kept one by one). The final confirm render is cut to the frames whose line changed after they were rendered (confirm_reuse; the search already rendered the rest at the
plan's final state), and the baseline / the confirm render split their frames over RENDER_SLOTS parallel stills.mjs processes. Later rounds try fewer candidates (SHOT_SEARCH_K_LATE) and the search stops after a round that took nothing.
Env: SHOT_SEARCH=0 turns it off (toon plan, ci/run_gate.py; tests/conftest.py sets it); SHOT_SEARCH_K (candidates per shot and round, 5), SHOT_SEARCH_ROUNDS (3), SHOT_SEARCH_BUDGET (seconds the search may run, none = unlimited), SHOT_SEARCH_K_LATE (candidates per shot in rounds after the first, 3), SHOT_SEARCH_SCALE (the gate's 0.4; QG_QUICK halves it), RENDER_SLOTS (batches rendered at once).
"""
from __future__ import annotations

import copy
import hashlib
import json
import os
import random
import shutil
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from pathlib import Path

from . import quality_gates as qg
from . import world_format as wf
from . import world_plan as wp

ROOT = Path(__file__).resolve().parent.parent
TOON = ROOT / "toon"
SRC_GLOB = "toon/src/videos/afterhour"      # every source file of the afterhour renderer (world, acts, probe ...) is part of the render cache key
SKIP_RULES = {"label_over_sign", "text_off_screen", "caption_small", "caption_occluded", "hero_missing"}      # fails no composition / camera side of a part can fix (caption height is the line's, the label is the line's)
OFFS = (0.8, -0.8, 0.4, -0.4, 1.2, -1.2)      # camera-side offsets tried for a part with no composition (an insert) besides the flipped current one


def enabled() -> bool:
    return os.environ.get("SHOT_SEARCH", "1") not in ("0", "false", "")


def _src() -> list:
    return sorted(str(f.relative_to(ROOT)).replace(chr(92), "/") for ext in ("*.ts", "*.tsx") for f in (ROOT / SRC_GLOB).rglob(ext))


def src_hash(files=None) -> str:
    h = hashlib.sha1()
    for f in (files if files is not None else _src()):
        try:
            h.update((ROOT / f).read_bytes().replace(bytes([13, 10]), bytes([10])))
        except OSError:
            pass
    return h.hexdigest()[:12]


def props_key(props: dict, frames: list, scale: str, src: str) -> str:
    """cache key of one render: the world once (the shots share it), every shot without its copy of the world, the frames, the scale, the renderer sources"""
    shots = props["ah"]["shots"]
    full = next((s["world"]["full"] for s in shots if s.get("world")), None)
    slim = [{k: v for k, v in s.items() if k != "world"} | {"wl": (s.get("world") or {}).get("line"), "wk": (s.get("world") or {}).get("kind")} for s in shots]
    blob = json.dumps({"full": full, "shots": slim, "plan": props.get("plan"), "frames": frames, "scale": scale, "src": src}, sort_keys=True, default=str)
    return hashlib.sha1(blob.encode()).hexdigest()[:16]


# ---------------------------------------------------------------- rendering

def _stills_one(props: dict, frames: list, outdir: Path, scale: str) -> list:
    outdir.mkdir(parents=True, exist_ok=True)
    pf = (outdir / "props.json").resolve()
    pf.write_text(json.dumps(props), encoding="utf-8")
    prefix = str(outdir.resolve()) + "/r_"
    env = {**os.environ, "GL": os.environ.get("GL", "angle")}
    try:
        subprocess.run([*qg.node_cmd(), "scripts/stills.mjs", "AhShort", prefix, ",".join(str(f) for f in frames), scale, str(pf)], cwd=TOON, env=env, check=False)
        return json.loads(Path(f"{prefix}probe.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []


def stills_render(props: dict, frames: list, outdir: Path, scale: str, par: int = 1) -> list:
    """the real renderer (the same stills.mjs run_loop uses, probe on): writes outdir/r_<frame>.jpg, returns the probe list ([] when it did not run).
    par > 1 (the baseline and the confirm render, when RENDER_SLOTS allows): the frames are split over par stills.mjs processes at once (each pays its own ~3.5 s bundle; each still costs the same, so it is ~par x faster)"""
    par = max(1, min(par, len(frames) // 3 or 1))
    if par <= 1:
        return _stills_one(props, frames, outdir, scale)
    chunks = [frames[i::par] for i in range(par)]      # interleaved: every chunk holds early and late frames (equal work)
    outdir.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(max_workers=par) as ex:
        res = list(ex.map(lambda ic: _stills_one(props, ic[1], outdir / f"part{ic[0]}", scale), enumerate(chunks)))
    probes: list = []
    for i, r in enumerate(res):
        for f in chunks[i]:
            if (outdir / f"part{i}" / f"r_{f}.jpg").exists():
                shutil.move(str(outdir / f"part{i}" / f"r_{f}.jpg"), str(outdir / f"r_{f}.jpg"))
        probes += r
    for i in range(par):
        shutil.rmtree(outdir / f"part{i}", ignore_errors=True)
    return sorted(probes, key=lambda p: p.get("f", 0))


class Cache:
    """<root>/<key>/ holds r_<frame>.jpg + probes.json of one render; has() = every frame image and the probes are there"""

    def __init__(self, root: Path):
        self.root = root
        root.mkdir(parents=True, exist_ok=True)

    def dir(self, key: str) -> Path:
        return self.root / key

    def has(self, key: str, frames: list) -> bool:
        d = self.dir(key)
        return (d / "probes.json").exists() and all((d / f"r_{f}.jpg").exists() for f in frames)

    def probes(self, key: str) -> list:
        return json.loads((self.dir(key) / "probes.json").read_text(encoding="utf-8"))


def render_cached(props: dict, frames: list, cache: Cache, render, scale: str, src: str, stats: dict, par: int = 1) -> tuple:
    """-> (cache dir, probes of the frames) ; a missing frame (render failed) is simply absent from the probes"""
    key = props_key(props, frames, scale, src)
    d = cache.dir(key)
    if cache.has(key, frames):
        stats["cached"] += 1
        return d, cache.probes(key)
    tmp = cache.root / f"tmp_{os.getpid()}_{key}"
    shutil.rmtree(tmp, ignore_errors=True)
    t0 = time.time()
    par = par if render is stills_render else 1      # a stub render (tests) has no parallel mode
    probes = render(props, frames, tmp, scale, par) if par > 1 else render(props, frames, tmp, scale)
    stats["sec"] = stats.get("sec", 0.0) + (time.time() - t0) * (1 if par <= 1 else par)      # worker-seconds: per_frame() is the cost of one still on one slot
    stats["frames"] = stats.get("frames", 0) + len(frames)
    got = {p.get("f") for p in probes}
    ok = [f for f in frames if (tmp / f"r_{f}.jpg").exists() and f in got]
    if len(ok) < len(frames):
        stats["failed"] += 1
    else:
        stats["renders"] += 1
    shutil.rmtree(d, ignore_errors=True)
    tmp.rename(d) if tmp.exists() else d.mkdir(parents=True, exist_ok=True)
    (d / "probes.json").write_text(json.dumps([p for p in probes if p.get("f") in ok]), encoding="utf-8")
    return d, [p for p in probes if p.get("f") in ok]


def per_frame(stats: dict) -> float:
    """seconds one still costs on one slot (measured over the renders so far, 8 s before the first); each render call also pays a ~4 s bundle, spread over its frames"""
    return stats["sec"] / stats["frames"] if stats.get("frames") else 8.0


# ---------------------------------------------------------------- the reel under search

class Reel:
    """the current best plan + the probes and stills of its gate frames (view/<frame>.jpg: quality_gates reads <prefix><frame>.jpg)"""

    def __init__(self, props: dict, work: Path):
        self.props = props
        self.full = wp.share(props)
        self.shots = props["ah"]["shots"]
        self.frames = qg.auto_frames(self.shots)
        self.of = [self.frames[2 * i:2 * i + 2] for i in range(len(self.shots))]      # the two gate frames of shot i
        self.view = work / "view"
        shutil.rmtree(self.view, ignore_errors=True)
        self.view.mkdir(parents=True, exist_ok=True)
        self.by: dict = {}
        self.part_of = {q["a"]: pi for pi, q in enumerate(self.full["parts"])}
        self.shot_of = {f: i for i, fs in enumerate(self.of) for f in fs}
        self.stamp: dict = {}      # gate frame -> signature of its line's parts when the frame was rendered (stale_frames)

    @property
    def prefix(self) -> str:
        return str(self.view) + "/"

    def part(self, i: int) -> int | None:
        return self.part_of.get(self.shots[i]["a"])

    def sig(self, i: int) -> str:
        """the framing of every part of shot i's LINE (parts of one line depend on each other's composition, the parts of other lines do not: the search's own assumption)"""
        ln = self.shots[i]["world"]["line"]
        return json.dumps([[q.get("comp"), q.get("off"), q.get("side")] for q in self.full["parts"] if q.get("line") == ln], sort_keys=True)

    def scope(self, i: int) -> list:
        """Dec 13 (w49, tabasco w48: shot 10's move was judged on shot 10's frames alone, then the confirm re-rendered its line-mates (sig covers the whole line) and shot 12 shipped with body_covered / occlusion x4 / similar_shot nobody had judged): the gate frames a move of shot i can change = shot i's own AND every other shot of its line"""
        ln = self.shots[i]["world"]["line"]
        return [f for k, sh in enumerate(self.shots) if (sh.get("world") or {}).get("line") == ln for f in self.of[k]]

    def stale_frames(self) -> list:
        """gate frames whose line changed after they were rendered: the confirm render must redo these (the rest is what the final plan renders)"""
        return [f for f in self.frames if self.stamp.get(f) != self.sig(self.shot_of[f])]

    def put(self, d: Path, probes: list, frames: list, stamp: bool = True) -> None:
        for f in frames:
            shutil.copyfile(d / f"r_{f}.jpg", self.view / f"{f}.jpg")
            if stamp:
                self.stamp[f] = self.sig(self.shot_of[f])
        for p in probes:
            if p.get("f") in frames:
                self.by[p["f"]] = p

    def probes(self) -> list:
        return [self.by[f] for f in sorted(self.by)]

    def verdict(self) -> dict:
        return qg.full_verdict(self.probes(), self.prefix, self.shots)

    @contextmanager
    def trial(self, i: int, d: Path, probes: list, wide: bool = False):
        """substitute the candidate's stills + probes of shot i, restore afterwards"""
        fs = self.scope(i) if wide else self.of[i]      # w50: the screening judges shot i's own 2 frames; only the candidate about to be taken is judged on its whole line (wide)
        keep = Path(tempfile.mkdtemp(prefix="ss_keep_"))
        old = {f: self.by.get(f) for f in fs}
        oldst = {f: self.stamp.get(f) for f in fs}
        try:
            for f in fs:
                if (self.view / f"{f}.jpg").exists():
                    shutil.copyfile(self.view / f"{f}.jpg", keep / f"{f}.jpg")
            self.put(d, probes, fs, stamp=False)
            yield
        finally:
            for f in fs:
                if (keep / f"{f}.jpg").exists():
                    shutil.copyfile(keep / f"{f}.jpg", self.view / f"{f}.jpg")
                if old[f] is None:
                    self.by.pop(f, None)
                else:
                    self.by[f] = old[f]
                self.stamp[f] = oldst[f]
            shutil.rmtree(keep, ignore_errors=True)


def looks_like(v: dict) -> dict:
    """shot -> the earlier shots the gate says it looks like (repeated_shot / similar_shot details: "looks like shot N")"""
    import re
    out: dict = {}
    for x in v["fails"]:
        m = re.search(r"looks like shot (\d+)", str(x.get("detail", "")))
        if m and x.get("shot") is not None:
            out.setdefault(x["shot"], []).append(int(m.group(1)))
    return out


def partners(reel: Reel, v: dict, i: int, margin: float = 0.05) -> list:
    """Dec 11 (w26, ported from HANDS H14 HandsGate.partners): the earlier shots shot i's middle frame REALLY looks like. The gate names only the FIRST earlier shot over the threshold ("looks like shot N"); a candidate that leaves that
    one but lands on another earlier shot (mms shot 8 vs 1 then 6, switch 7 vs 6 then 3) stays a repeat. Every earlier shot within `margin` of the gate's SSIM threshold (the gate's own _gray + ssim, caption masks as the gate), the most alike first"""
    from . import repeat_check as rc
    out: list = []
    try:
        mid, pr = {}, reel.probes()
        for sh in range(len(reel.of)):
            ps = sorted((p for p in pr if reel.shot_of.get(p.get("f")) == sh and p.get("world")), key=lambda q: q.get("f", 0))
            if ps:
                m = ps[len(ps) // 2]
                mid[sh] = rc._gray(f"{reel.prefix}{m.get('f')}.jpg", (m.get("label") or {}).get("rect"))
        if i in mid:
            a, ma = mid[i]
            for j, (b, mb) in mid.items():
                if j < i:
                    out.append((rc.ssim(a, b, ~(ma | mb)), j))
    except Exception:  # noqa: BLE001
        return []
    return [j for s_, j in sorted(out, reverse=True) if s_ >= rc.SSIM_MAX - margin]


def _new_fail_keys(vj: dict, v: dict) -> set:
    """(shot, rule) pairs the trial verdict `vj` fails that the current verdict `v` does not"""
    return {(x["shot"], x["rule"]) for x in vj["fails"]} - {(x["shot"], x["rule"]) for x in v["fails"]}


def blocking_new(nk: set, i: int) -> set:
    """Dec 13 w55 (cloud 49094300093, skittles shot 5: 30+ candidates cured its repeat of shot 2 but each made a LATER shot (12, 13, 7, 9) repeat shot 5, 'new fail' rejected them all for 18 rounds): a new repeated_shot on a LATER shot is not blocking, that shot is searched next (it moves against the now fixed shot i, and a candidate that makes an EARLIER shot fail is still rejected, so the picks only move forward); the count never rises (the caller still needs tot <= cur and mine < cur_i)"""
    return {k for k in nk if not (k[1] in ("repeated_shot", "similar_shot") and k[0] is not None and k[0] > i)}      # Dec 15 (postfix 49607178281 barbie 9 -> '10:similar_shot'): a LATER shot that now looks like shot i is searched next too, whichever look-alike rule names it


def fails_of(v: dict) -> dict:
    out: dict = {}
    for x in v["fails"]:
        out.setdefault(x["shot"], []).append(x["rule"])
    return out


# ---------------------------------------------------------------- levers

def line_ok(vw: dict, nkw: set, i: int, cur_total: int, cur_i: int) -> bool:
    """Dec 14 (postfix billy 49219268952, shots 4 / 5: the screening judged shot 4's candidates on its own 2 frames with the line-mates' OLD stills, total 1; the whole-line judgement, the only one that sees the mates under the new camera track, said 2 and 'total > screening' rejected all 7 of them although 2 < the 3 fails the reel had).
    The screening total is optimistic by construction, so the whole-line verdict is held to the SAME acceptance test as the screening (fewer fails than the reel has now, or as many with fewer on shot i), not to the screening's number."""
    if blocking_new(nkw, i):
        return False
    tot, mine = len(vw["fails"]), len(fails_of(vw).get(i, []))
    return tot < cur_total or (tot == cur_total and mine < cur_i)


def apply(props: dict, assign: dict) -> dict:
    """a copy of props with the candidates written into the shared world: {part index: {"comp"?, "off"?}}"""
    p = copy.deepcopy(props)
    full = wp.share(p)
    for pi, c in assign.items():
        q = full["parts"][pi]
        if c.get("ph") is not None and q.get("line") is not None:      # Dec 15 (maersk shot 1 hero_idle at all 96 compositions: the hero's motion is a function of the LINE's act clock, no camera changes it): the act clock of the line
            full["lines"][q["line"]]["ph"] = float(c["ph"])
        if c.get("comp"):
            q["comp"] = dict(c["comp"])
        if c.get("kind") == "act" and q["kind"] == "wide":      # Dec 11 (w22): a wide that stays a repeat of an earlier wide / act of the same place becomes an ACT shot (the planner's demotion: the line's acts stand at +-0.55 rad, 0 is 31 degrees from both)
            side = [qj.get("side", 1) for qj in full["parts"] if qj["line"] == q["line"] and qj["kind"] == "act"]
            q["kind"], q["off"], q["side"] = "act", float(c.get("off", 0.0)), (-side[0] if side else 1) or 1
            for s_ in p["ah"]["shots"]:
                if s_.get("world") and s_["world"].get("line") == q["line"] and s_["a"] == q["a"]:
                    s_["world"]["kind"] = "act"
            continue
        if "off" in c:
            if q["kind"] == "act" and (c["off"] < 0) != (q.get("off", 0.0) < 0):
                q["side"] = -(q.get("side", 1) or 1)
            q["off"] = c["off"]
    return p


def spread(ranked: list, avoid: list, k: int) -> list:
    """Dec 11 (cloud 48721335520: the first 5 ranked candidates of a repeated shot looked alike, no round took one): candidates for a shot the SSIM gate calls a repeat of `avoid` (the compositions of the shots it looks like):
    never the same camera height + hero place as one of them, and the first k cover k DIFFERENT (height, place, size) cells (the planner's ranking is by background first, which the 32x57 grayscale frame hardly sees)"""
    bad = {(a["h"], a["pos"]) for a in avoid}
    bgs = {a["bg"] for a in avoid}      # Dec 11 (w22, switch w21 shot 2 vs 0: both stood in front of the same red tower, 33 renders never left that backdrop): a repeat takes ANOTHER backdrop first (the 32x57 grayscale SSIM is mostly the backdrop's light / dark layout)
    pool = [c for c in ranked if (c["h"], c["pos"]) not in bad and c["bg"] not in bgs] or [c for c in ranked if (c["h"], c["pos"]) not in bad] or list(ranked)
    if avoid:      # Dec 11 (w28, from HANDS H17): the camera HEIGHT separates look-alikes (>= 12 degrees apart never repeated, < 9 did); every one of the 5 w27 repeats stood 0.3-7 degrees from its twin. Cameras 12+ degrees from ALL the shots it looks like come first
        apart = [c for c in pool if all(wf.el_apart(c, a) for a in avoid)]
        pool = apart + [c for c in pool if c not in apart]
        sizes = {a.get("size") for a in avoid}      # Dec 15 (postfix 49570042882: repeated / similar shots dominated after the retime): a repeat jumps the SIZE class (near / mid / far) of the shots it looks like first, within each group; the sort is stable
        pool = sorted(pool, key=lambda c: (c not in apart, c.get("size") in sizes))
    out, seen = [], set()
    for c in pool:
        cell = (c["h"], c["pos"])
        if cell not in seen:
            seen.add(cell)
            out.append(c)
    rest = [c for c in pool if c not in out]
    return (out + rest) if avoid else list(ranked)


def partner_moves(todo: list, by: dict, like: dict, moved: set, has_own: set, n_shots: int) -> list:
    """Dec 13 (w48): the partner shots to move this round: only for a shot whose OWN candidates are spent (not in has_own), ONE partner per such shot (the first of `like[i]`, the most alike), never a failing shot, a shot already in the round or one moved before; `moved` is updated"""
    out: list = []
    for i in list(todo):
        if i in has_own:
            continue
        for j in like.get(i, []):
            if j not in todo and j not in out and j not in by and j not in moved and 0 <= j < n_shots:
                out.append(j)
                moved.add(j)
                break
    return out


EXTRA_OFFS = (0.0, 0.3, -0.3, 0.7, -0.7, 0.45, -0.45, 1.0, -1.0)


PH_ALL = tuple(wp.PHASES) + tuple(wp.STRETCH_PH)      # the act clocks of a line the planner knows (plain phases, then the stretched work cycles)
WORK_RULES = frozenset(wp.ACT_RULES) - {"back_view"}      # fails of the hero's WORK: no camera cures them, the line's act clock does (back_view: both, camera first)
YAW0 = (0.55, -0.55, 0.9, -0.9)      # the camera yaws a look-alike / back view / too-big hero takes when its own offset is 0 (views = [off] left it at 0 for 20 rounds: postfix 49607178281 barbie shot 17)
SIZE_PULL = {"hero_big": {"far": 0, "mid": 1, "near": 2}, "hero_small": {"near": 0, "mid": 1, "far": 2}}      # a hero too big pulls the camera back first, one too small comes in


def size_order(sp: list, rules: set | None, shun: set | None = None) -> list:
    """Dec 15 (postfix 49607178281 barbie shot 17 hero_big 65%: 14 candidates, 10 of them 'near'): candidates of a shot whose hero is too big take the farther size classes first (too small: the nearer), and a size class that gave hero_big at 2+ trials of this reel
    with no clean one (`shun`) goes last. Stable: the spread's order stays inside each group"""
    rl = rules or set()
    for r, rank in SIZE_PULL.items():
        if r in rl:
            sp = sorted(sp, key=lambda c: rank.get(c.get("size"), 1))
            break
    if shun:
        sp = sorted(sp, key=lambda c: c.get("size") in shun)
    return sp


def learn_shun(stat: dict) -> set:
    """size classes whose candidates produced a hero_big on their own shot at least twice and never a clean one (stat: size -> [hero_big trials, clean trials])"""
    return {sz for sz, (big, ok) in stat.items() if big >= 2 and ok == 0}


def variants(reel: Reel, pi: int, k: int, tried: set, like: list | None = None, rules: set | None = None, shun: set | None = None) -> list:
    """up to k fresh candidates for part pi: the planner's composition ranking (compositions whose repeat key no other part uses, not the neighbour's background + height + place), a wide also from the other side of the pad; a part with no
    composition (an insert) steps its camera-side offset"""
    full, parts, lines = reel.full, reel.full["parts"], reel.full["lines"]
    q = parts[pi]
    off = q.get("off", 0.0)
    out: list = []

    def add(c: dict) -> None:
        key = json.dumps(c, sort_keys=True)
        if key not in tried and len(out) < k:
            tried.add(key)
            out.append(c)

    if q.get("comp"):
        if rules and rules & WORK_RULES and q.get("line") is not None and q["kind"] != "insert":      # Dec 15 (maersk shot 1 hero_idle: 96 compositions, the planner's act clock 0.0 never changed in the search): the line's act clock first, half the candidates of a call
            cur_ph = float(lines[q["line"]].get("ph", 0.0))
            for p_ in PH_ALL:
                if abs(p_ - cur_ph) > 1e-6 and len(out) < max(1, (k + 1) // 2):
                    add({"ph": p_})
        pic = str(lines[q["line"]].get("pic", ""))
        before = [x for x in parts[:pi] if x.get("comp")]
        used = [x["comp"] for x in before]
        meta = [(str(lines[x["line"]].get("pic", "")), x["kind"]) for x in before]
        others = [x for j, x in enumerate(parts) if j != pi and x.get("comp")]
        keys = {wp.repeat_key(x["comp"], x) for x in others}
        pkeys = {kk for x in before for kk in wp.same_pic_keys(x["comp"], x, str(lines[x["line"]].get("pic", "")))}
        nxt = next((x["comp"] for x in parts[pi + 1:] if x.get("comp")), None)
        ranked = [c for c in wf.comp_rank(used, len(used), meta, pic, q["kind"], int((full.get("theme") or {}).get("cseed", 0)))
                  if wp.repeat_key(c, q) not in keys and not any(kk in pkeys for kk in wp.same_pic_keys(c, q, pic))
                  and not (nxt and c["bg"] == nxt["bg"] and c["h"] == nxt["h"] and c["pos"] == nxt["pos"]) and wp.key(c) != wp.key(q["comp"])][:60]
        pres = q["kind"] == "act" and bool(rules and rules & {"presenting", "ending_presenting"})      # Dec 11 (w22, mms w21 shot 7: presenting at all 108 compositions, the act camera follows his face so every candidate was a front view): a presenting act also takes the far views, a side view makes him face the lens < 0.6
        far = (bool(like) and q["kind"] == "act" and bool(off)) or pres
        # Dec 11 (w21, from LIVE's live_far_levers; w19 / w20: switch 2 vs 0 and 7 vs 6, mms 12 vs 1 stayed repeats after 3 rounds: every candidate was ONE lever, another backdrop, with the same tower, the same camera side and the same yaw): a repeated ACT shot takes FAR candidates, the composition
        # together with the other side of the ring (the side flips with the sign of off: the hero comes from the other side) or a doubled camera yaw (the camera follows his face, so +-1.1 swings it ~30 degrees off the first view): 4 views of the composition in turn
        views = [off, -off, max(-1.2, min(1.2, 2 * off)), max(-1.2, min(1.2, -2 * off))] if far and off else [0.8, -0.8, 1.1, -1.1] if far else [off]
        sp = size_order(spread(ranked, [parts[j]["comp"] for j in (like or []) if 0 <= j < len(parts) and parts[j].get("comp")], k), rules, shun)
        yaw0 = not off and q["kind"] == "act" and bool(like or (rules and rules & {"similar_shot", "repeated_shot", "back_view", "hero_big"}))
        if yaw0:
            views = list(YAW0)
        if like and q["kind"] == "wide":      # Dec 11 (w22, redbull w21 shot 13: a wide of the same ring round the globe as the opener, 10 rounds of other wides stayed 0.47 > 0.45): the act shot of the line is a different picture (big hero at the work), tried first
            for c in sp[:2]:
                add({"comp": c, "off": 0.0, "kind": "act"})
        if like and (off or yaw0):      # Dec 13: a similar / repeated shot first tries the views whose camera yaw is >= the gate's similar_shot angle from every shot it looks like (same size class)
            nb = [(parts[j]["kind"], parts[j].get("off", 0.0)) for j in like if 0 <= j < len(parts)]
            kd = q["kind"]
            good = [o for o in dict.fromkeys(views + [0.9, -0.9, 1.2, -1.2, 0.55, -0.55]) if wf.yaw_apart_ok(kd, o, nb)]
            views = good + [o for o in views if o not in good] if good else views
        for r in range(len(views)):
            for n, c in enumerate(sp[:60]):
                add({"comp": c, "off": views[(n + r) % len(views)]})
        for o in EXTRA_OFFS:      # Dec 14 (postfix billy 49415971020: the search ended at 1822 s of 5000 s with shots 3 / 5 open, their own pool spent: every candidate left was head_edge / face_cut at the 4 stock yaws): when the stock views are spent the same compositions are tried at finer camera yaws
            for c in sp[:60]:
                add({"comp": c, "off": o})
        if q["kind"] == "wide" and off:
            for c in [q["comp"]] + ranked[:24]:
                add({"comp": c, "off": -off})
    else:
        for o in [-off] + [x for x in OFFS if abs(x - off) > 1e-6]:
            if o:
                add({"off": o})
    return out


# ---------------------------------------------------------------- the search

def _lines_groups(todo: list, reel: Reel) -> list:
    """shots grouped so no two of a group lie on one line (parts of one line depend on each other's composition; other lines do not)"""
    groups: list = []
    for i in todo:
        ln = reel.shots[i]["world"]["line"]
        for g in groups:
            if all(reel.shots[j]["world"]["line"] != ln for j in g):
                g.append(i)
                break
        else:
            groups.append([i])
    return groups


SEARCH_ROUNDS_TIMED = 150      # Dec 13 w54 (cloud 49090896817: skittles shot 5 / tabasco shot 11 stayed repeats, "rounds": 10 = the old cap, search ended at 1608 / 1911 s of a 2580 s deadline, 37 candidates judged): under a deadline the clock ends the search; the round count is only a runaway guard      # Dec 14 (postfix billy 49424188102: 40 rounds hit at 1865 s of 5000 s, shot 10 still open, 3 candidates a round): raised, the deadline ends the search


def search_seed(props: dict) -> int:
    """Dec 15 (postfix billy 49424188102 / 49431873091: a different last fail each run): every choice of the search is a function of the reel id + the line (PYTHONHASHSEED, the global `random`, set iteration order must not matter)"""
    sc = (props.get("plan") or {}).get("script") or props.get("script") or {}
    key = str(sc.get("id", "")) + "|" + str(sc.get("slug", "")) + "|" + str(len((props.get("ah") or {}).get("shots") or []))
    return int(hashlib.sha1(key.encode("utf-8")).hexdigest()[:8], 16)


def part_key(full: dict, pi: int) -> dict:
    """Dec 15 (postfix 49570042882: the 0.16 s breath gaps retimed every scene, part numbers and frame ranges moved): a pick is keyed by the LINE and the part's place inside the line, which a timing change does not move"""
    parts = full["parts"]
    ln = parts[pi].get("line")
    return {"line": ln, "nth": sum(1 for q in parts[:pi] if q.get("line") == ln), "kind": parts[pi].get("kind")}


def picks_to_parts(full: dict, picks: list) -> dict:
    """{part index: pick} for earlier picks: by (line, nth) when the pick has them, else by the old part index; a pick whose line / place is gone is dropped"""
    parts, out = full["parts"], {}
    for x in picks or []:
        if x.get("line") is not None and x.get("nth") is not None:
            idx = [pi for pi, q in enumerate(parts) if q.get("line") == x["line"]]
            pi = idx[int(x["nth"])] if int(x["nth"]) < len(idx) else None
            if pi is not None and x.get("kind") and parts[pi].get("kind") != x["kind"] and x["pick"].get("kind") != "act":
                pi = None      # that place is another kind of shot now (a wide / an act): the pick no longer fits
        else:
            pi = int(x["part"]) if 0 <= int(x.get("part", -1)) < len(parts) else None
        if pi is not None and (parts[pi].get("comp") or not x["pick"].get("comp")):
            out[pi] = {**out.get(pi, {}), **x["pick"]}      # a line's act-clock pick and a part's camera pick can share a part
    return out


SPENT_CAP = 12      # candidates judged for one shot with none taken before the shots that still have fresh ones go first


def order_todo(todo: list, spent: dict, cap: int = SPENT_CAP) -> list:
    """Dec 15 (postfix 49607178281: barbie spent 44 rounds / 533 candidates on 4 shots that took none, bigmac 103 rounds, rubiks 57; each round gave the unfixable shot the same 3-5 renders as the fixable ones): the shots whose candidates are not
    spent come first, the one with the fewest judged first; a shot that has used `cap` candidates without a taker waits until no other shot has fresh ones"""
    fresh = [i for i in todo if spent.get(i, 0) < cap]
    return sorted(fresh, key=lambda i: (spent.get(i, 0), i)) if fresh else list(todo)


def picks_of(base: dict, final: dict) -> list:
    """Dec 15: every camera / act-clock choice of `final` that differs from `base` (the props the search started from), in the picks format the warm start reads (keyed by line + place): ci/search_picks/<reel>.json"""
    try:
        fb, ff = wp.share(base), wp.share(final)
        if len(fb["parts"]) != len(ff["parts"]):
            return []
        out = []
        for pi, (a, b) in enumerate(zip(fb["parts"], ff["parts"])):
            pick: dict = {}
            if b.get("comp") and b["comp"] != a.get("comp"):
                pick["comp"] = dict(b["comp"])
            if b.get("off") != a.get("off"):
                pick["off"] = b.get("off")
            if b.get("kind") != a.get("kind") and b.get("kind") == "act":
                pick["kind"] = "act"
            if pick:
                out.append({"part": pi, **part_key(ff, pi), "pick": pick})
        for ln, (a, b) in enumerate(zip(fb["lines"], ff["lines"])):
            if a.get("ph") != b.get("ph") and b.get("ph") is not None:
                out.append({"line": ln, "nth": 0, "pick": {"ph": b["ph"]}})
        return out
    except Exception:  # noqa: BLE001
        return []


def plan_score(v: dict) -> tuple:
    """the whole-reel rank of a plan: fewer fails, then fewer failing shots (lower = better)"""
    return (len(v["fails"]), len({x.get("shot") for x in v["fails"]}))


def screen_enabled() -> bool:
    return os.environ.get("SHOT_SEARCH_CAMSCREEN", "1") != "0"


def cam_keys(fails: list) -> set:
    return {(f["rule"], f.get("shot")) if f["rule"] == "similar_shot" else (f["rule"], f.get("frame")) for f in fails}


def cam_screen(cand: dict, cur: dict, owners: list, base: dict, stats: dict, lock, screen=None) -> str | None:
    """Dec 16 (billy 49719361239 / 49758021620 / 49783300134: each round of camera changes moved the similar_shot to another pair; every candidate cost ~4 stills to be judged and the search ran out of time): the camera-path rules on the CANDIDATE plan
    before any still is rendered (camera_path.screen: only the frames the move can change). Returns why the candidate is dropped (a camera-path fail the plan did not have, or a look-alike of the owner shot itself), None = render it. A screen that cannot run drops nothing.
    The gate's verdict still decides; this only filters. `base` caches the screen of the unmoved plan per owner set"""
    from . import camera_path as cp
    screen = screen or cp.screen
    t = time.time()
    try:
        key = (hashlib.sha1(json.dumps([[q.get("comp"), q.get("off"), q.get("side"), q.get("kind")] for q in wp.share(cur)["parts"]], sort_keys=True, default=str).encode()).hexdigest(), tuple(owners))
        with lock:
            have = base.get(key)
        if have is None:
            have = screen(cur, owners)
            with lock:
                base[key] = have
        got = screen(cand, owners)
    except Exception:  # noqa: BLE001
        got, have = None, None
    with lock:
        stats["screen_sec"] = stats.get("screen_sec", 0.0) + time.time() - t
        stats["screened"] = stats.get("screened", 0) + 1
    if got is None:
        with lock:
            stats["screen_failed"] = stats.get("screen_failed", 0) + 1
        return None
    seen = cam_keys(have or [])
    # Dec 16 (postfix 49847807345: rubiks 904 / 904, bigmac 274 / 274, maersk 473 / 474 dropped): every similar_shot of the owners was a drop, also the ones the UNMOVED plan already had. A wide shot's camera ignores comp / off, a joint candidate of 3-6 owner shots always
    # kept the unfixable one (wide 2 vs wide 0, 0 deg apart in the baseline too) and every candidate died. Now: a drop is a fail the plan did not have, or a candidate that fixes NONE of the look-alikes the plan had (the render then judges the rest)
    # Dec 16 (postfix 49878147886: billy 20 / 20, maersk 20 / 20 dropped, the screen turned itself off and the gate got worse): "fixes none of the plan's look-alikes" also dropped every candidate
    # whose owners hold one unfixable look-alike (a wide whose camera ignores comp / off) and candidates aimed at other fails. Only a fail the plan did not have is a drop now
    bad = [f for f in got if cam_keys([f]) - seen]
    return f"{bad[0]['rule']} {bad[0]['detail'][:90]}" if bad else None


SCREEN_PROBE = 20          # the first candidates the screen is judged on
SCREEN_MAX_DROP = 0.8      # a screen that drops more than this share of them is turned off for the reel (the render + gate decide)


def screen_verdict(stats: dict, lock, dropped: bool, log=print) -> bool:
    """count one screened candidate; True = the screen must be turned off for this reel (logged): it dropped > SCREEN_MAX_DROP of the first SCREEN_PROBE candidates, or it could not give a verdict for any of the first ones (yaw data missing / degenerate)"""
    with lock:
        stats["screen_seen"] = n = stats.get("screen_seen", 0) + 1
        stats["screen_probe_dropped"] = d = stats.get("screen_probe_dropped", 0) + (1 if dropped and n <= SCREEN_PROBE else 0)
        if stats.get("screen_off"):
            return True
        why = None
        if n >= SCREEN_PROBE and d > SCREEN_MAX_DROP * SCREEN_PROBE:
            why = f"it dropped {d} of the first {SCREEN_PROBE} candidates"
        elif stats.get("screen_failed", 0) >= 5 and stats.get("screen_failed", 0) >= n:
            why = f"it gave no verdict for the first {n} candidates"
        if why:
            stats["screen_off"] = why
            log(f"[shot_search] camera-path screen OFF for this reel: {why} (not a believable screen); candidates are rendered, the gate decides")
            return True
    return False


def run_world(props: dict, *, picks: list | None = None, k: int | None = None, rounds: int | None = None, render=None, cache_dir=None, scale: str | None = None, slots: int | None = None, deadline: float | None = None, log=print, screen=None) -> dict:
    """search the WORLD props in place; never raises (a failure leaves the plan as it was). Returns the report.
    deadline = time.time() by which the search AND the confirm render of the stale frames must be done (SHOT_SEARCH_BUDGET seconds from now when not given); None = no limit. rep["_reuse"] (not JSON: the caller pops it) feeds confirm_reuse."""
    t0 = time.time()
    try:
        k = k or int(os.environ.get("SHOT_SEARCH_K", "5"))
        k_late = int(os.environ.get("SHOT_SEARCH_K_LATE", "3"))
        rounds = rounds or int(os.environ.get("SHOT_SEARCH_ROUNDS") or (SEARCH_ROUNDS_TIMED if (deadline is not None or os.environ.get("SHOT_SEARCH_BUDGET")) else 3))      # Dec 11 (w21: switch w20 ended its 3 rounds at 1343 s of 2640 with 2 repeats open): under a deadline the TIME ends the search, not a round count
        scale = scale or os.environ.get("SHOT_SEARCH_SCALE") or (f"{0.4 * qg.QUICK_SCALE_FACTOR:g}" if qg.quick_on() else "0.4")
        render = render or stills_render
        slots = slots or int(os.environ.get("RENDER_SLOTS", "1") or 1)
        if deadline is None and os.environ.get("SHOT_SEARCH_BUDGET"):
            deadline = t0 + float(os.environ["SHOT_SEARCH_BUDGET"])
        src = src_hash()
        work = Path(cache_dir) if cache_dir else Path(tempfile.gettempdir()) / "shot_search_world" / src
        cache = Cache(work / "cache")
        stats = {"renders": 0, "cached": 0, "failed": 0, "sec": 0.0, "frames": 0}
        base_props = copy.deepcopy(props)      # the plan the search started from: rep["picks"] = what the best plan changed (the next gate's warm start)
        reel = Reel(props, work)
        d0, p0 = render_cached(props, reel.frames, cache, render, scale, src, stats, par=slots)
        got = {p.get("f") for p in p0}
        if not all(f in got for f in reel.frames):
            return {"skipped": f"the baseline render is missing {len(set(reel.frames) - got)} of {len(reel.frames)} frames"}
        reel.put(d0, p0, reel.frames)
        v = reel.verdict()
        base = fails_of(v)
        rep: dict = {"baseline": _count(v), "accepted": [], "unresolved": [], "rounds": 0, "scale": scale}
        log(f"[shot_search] baseline: {len(v['fails'])} fails {rep['baseline']} ({stats['sec'] / max(1, slots):.0f} s, {per_frame(stats):.1f} s a still)")
        best_plan = (plan_score(v), copy.deepcopy(reel.props))      # Dec 15: the best plan found so far (whole-reel fails); the search ends with it
        if picks:
            try:
                asg = picks_to_parts(reel.full, picks)
                pw = apply(reel.props, asg)
                fw = sorted({f for pi_ in asg for i_ in range(len(reel.shots)) if reel.part(i_) == pi_ for f in reel.scope(i_)})
                keep_by, keep_st, keep_props = dict(reel.by), dict(reel.stamp), reel.props
                dw, pw_pr = render_cached(pw, fw, cache, render, scale, src, stats, par=slots)
                if dw is not None and all(any(p.get("f") == f for p in pw_pr) for f in fw):
                    reel.props = pw
                    reel.full, reel.shots = wp.share(pw), pw["ah"]["shots"]
                    reel.put(dw, pw_pr, fw)
                    vw0 = reel.verdict()
                    if plan_score(vw0) < plan_score(v):
                        v = vw0
                        best_plan = (plan_score(v), copy.deepcopy(reel.props))
                        rep["warm"] = {"picks": len(asg), "fails": best_plan[0][0]}
                        log(f"[shot_search] warm start: {len(asg)} earlier picks -> {best_plan[0][0]} fails")
                    else:
                        reel.props = keep_props
                        reel.full, reel.shots = wp.share(keep_props), keep_props["ah"]["shots"]
                        reel.by, reel.stamp = keep_by, keep_st
                        for f in fw:
                            shutil.copyfile(d0 / f"r_{f}.jpg", reel.view / f"{f}.jpg")
                        log(f"[shot_search] warm start rejected: {plan_score(vw0)[0]} fails vs {plan_score(v)[0]}")
            except Exception as e:  # noqa: BLE001
                log(f"[shot_search] warm start skipped: {type(e).__name__}: {e}")
        import threading
        cam_lock, cam_base = threading.Lock(), {}
        tried: dict = {}
        spent: dict = {}      # shot -> candidates judged without a taker (order_todo)
        size_stat: dict = {}      # size class -> [candidates whose own shot got hero_big, clean ones] (learn_shun)
        moved: set = set()      # w48: the partner shots already moved (each once)

        def confirm_cost(extra=()) -> float:
            """seconds the final confirm render needs: one bundle + the stale frames (plus `extra`, the frames a candidate would add) over the slots"""
            n = len(set(reel.stale_frames()) | set(extra))
            return 0.0 if not n else 5.0 + per_frame(stats) * n / max(1, min(slots, n // 3 or 1))

        def fits(frames) -> bool:
            """a render of `frames` (one slot) and then the confirm still end before the deadline"""
            return deadline is None or time.time() + 4.0 + per_frame(stats) * len(frames) + confirm_cost(frames) <= deadline

        for rnd in range(rounds):
            by = fails_of(v)
            todo = [i for i in sorted(by) if i is not None and 0 <= i < len(reel.shots) and reel.part(i) is not None and not set(by[i]) <= SKIP_RULES]
            if not todo:
                break
            if not fits(reel.of[todo[0]]):
                rep["stopped"] = f"deadline before round {rnd}"
                break
            todo = order_todo(todo, spent)
            if not fits(reel.of[todo[0]]):
                rep["stopped"] = f"deadline before round {rnd}"
                break
            shun = learn_shun(size_stat)
            rep["rounds"] = rnd + 1
            kr = k if rnd == 0 else min(k, k_late)      # later rounds: fewer candidates per shot (the best-ranked ones are spent)
            like = looks_like(v)
            for i in todo:      # Dec 11 (w26): + every earlier shot the middle frame is within 0.05 SSIM of (H14 partners), not only the first one the gate names
                if any(r in by.get(i, []) for r in ("repeated_shot", "similar_shot")):
                    like[i] = list(dict.fromkeys(like.get(i, []) + partners(reel, v, i)))
            if rnd >= 2:      # Dec 12 (w40, hotwheels w39 shot 10 vs shot 0: 10 rounds / 50 candidates of the LATER shot, all still SSIM > 0.45 against the opener): when the later shot's own cameras are spent, the EARLIER shot it looks like is moved instead (a wide / act the repeat check names, never a shot that is failing itself)
                # Dec 13 (w48, tabasco w47: shot 12 got 8 own candidates, then rounds 2-8 moved the partners 6 / 4 / 11 / 8 ALL AT ONCE, 23 of 26 trials rejected, deadline in round 8): the repeated shot keeps its OWN remaining candidates first;
                # only a shot whose own cameras are spent moves a partner, ONE partner per shot per round (the most alike first: `like` is ordered by SSIM), each partner once
                for j in partner_moves(todo, by, like, moved, {i for i in todo if variants(reel, reel.part(i), 1, set(tried.get(i, ())), [reel.part(q) for q in like.get(i, []) if reel.part(q) is not None], set(by.get(i, [])), shun)}, len(reel.shots)):
                    if reel.part(j) is not None:
                        todo.append(j)
            cands = {i: variants(reel, reel.part(i), kr, tried.setdefault(i, set()), [reel.part(j) for j in like.get(i, []) if reel.part(j) is not None], set(by.get(i, [])), shun) for i in todo}
            todo = [i for i in todo if cands[i]]
            if not todo:
                break
            took = 0
            for g in _lines_groups(todo, reel):
                nb = max(len(cands[i]) for i in g)
                batches = [{reel.part(i): cands[i][j] for i in g if j < len(cands[i])} for j in range(nb)]
                owners = [[i for i in g if j < len(cands[i])] for j in range(nb)]
                cur = reel.props

                def one(j, cur=cur, batches=batches, owners=owners):
                    fr = sorted({f for i in owners[j] for f in reel.of[i]})
                    if not fits(fr):      # not enough time left for this candidate AND the confirm render: skip it, the best plan so far stays
                        rep["stopped"] = f"deadline in round {rnd}"
                        return None, []
                    cand = apply(cur, batches[j])
                    if screen_enabled() and not stats.get("screen_off"):      # Dec 16: the camera-path rules before any still is rendered
                        why = cam_screen(cand, cur, owners[j], cam_base, stats, cam_lock, screen)
                        screen_verdict(stats, cam_lock, bool(why), log)
                        if why:
                            stats["screen_dropped"] = stats.get("screen_dropped", 0) + 1
                            if len(rep.setdefault("screen_log", [])) < 40:
                                rep["screen_log"].append({"shot": owners[j], "round": rnd, "cand": batches[j], "why": why})
                            return None, []
                    return render_cached(cand, fr, cache, render, scale, src, stats)

                with ThreadPoolExecutor(max_workers=max(1, slots)) as ex:
                    res = list(ex.map(one, range(nb)))
                for i in g:
                    cur_total, cur_i = len(v["fails"]), len(by.get(i, []))
                    ranked_ok = []
                    for j, (d, probes) in enumerate(res):
                        if d is None or i not in owners[j] or not all(any(p.get("f") == f for p in probes) for f in reel.of[i]):
                            continue
                        rep["trials"] = rep.get("trials", 0) + 1
                        spent[i] = spent.get(i, 0) + 1
                        with reel.trial(i, d, probes):
                            vj = reel.verdict()
                        sz = (cands[i][j].get("comp") or {}).get("size")
                        if sz:
                            size_stat.setdefault(sz, [0, 0])[0 if "hero_big" in fails_of(vj).get(i, []) else 1] += 1
                        tot, mine = len(vj["fails"]), len(fails_of(vj).get(i, []))
                        nk = _new_fail_keys(vj, v)
                        if len(rep.setdefault("rejected", [])) < 60:      # Dec 12 (w39): WHY a candidate was not taken (the w38 logs showed only the accepted ones: 8 shots stayed open with no trace of what was tried)
                            rep["rejected"].append({"shot": i, "round": rnd, "cand": cands[i][j], "fails_now": sorted(set(fails_of(vj).get(i, []))), "new": sorted(f"{a}:{b}" for a, b in nk), "total": tot})
                        if blocking_new(nk, i):      # Dec 11 (w20, from BUILD B9): a candidate that adds ANY fail (a rule or a shot that passed before) is rejected, whatever its total (w19 redbull shot 13 took '5 -> 5': one repeat traded for another)
                            continue
                        if tot < cur_total or (tot == cur_total and mine < cur_i):
                            ranked_ok.append(((tot, mine), j, cands[i][j]))
                    # Dec 13 (w50; w48 tabasco shot 12 shipped unjudged after shot 10's move, w49 judged every candidate on its whole line: 4x the renders, the search ended in round 1): the screening above costs shot i's own 2 frames, as before;
                    # only the BEST candidate is then judged on its whole line (shot i + the line-mates, one render of the line's frames): a line-mate that gains a fail rejects it and the next best is tried
                    best = None
                    for score, j, c in sorted(ranked_ok, key=lambda x: x[0]):
                        mates = [f for f in reel.scope(i) if f not in reel.of[i]]
                        if mates:
                            if not fits(reel.scope(i)):
                                rep["stopped"] = f"deadline in round {rnd}"
                                break
                            d2, pr2 = render_cached(apply(reel.props, {reel.part(i): c}), reel.scope(i), cache, render, scale, src, stats)
                            if d2 is None or not all(any(p.get("f") == f for p in pr2) for f in reel.scope(i)):
                                continue
                            with reel.trial(i, d2, pr2, wide=True):
                                vw = reel.verdict()
                            nkw = _new_fail_keys(vw, v)
                            rep["line_judged"] = rep.get("line_judged", 0) + 1
                            if not line_ok(vw, nkw, i, cur_total, cur_i):
                                if len(rep.setdefault("rejected", [])) < 60:
                                    rep["rejected"].append({"shot": i, "round": rnd, "cand": c, "line_mates": True, "new": sorted(f"{a}:{b}" for a, b in nkw), "total": len(vw["fails"])})
                                continue
                            best = (score, j, d2, pr2, c)
                        else:
                            d, probes = res[j]
                            best = (score, j, d, probes, c)
                        break
                    if best:
                        _, j, d, probes, c = best
                        reel.props = apply(reel.props, {reel.part(i): c})
                        reel.full, reel.shots = wp.share(reel.props), reel.props["ah"]["shots"]
                        reel.put(d, probes, [f for f in reel.scope(i) if any(p.get("f") == f for p in probes)])
                        v = reel.verdict()
                        took += 1
                        spent[i] = 0
                        rep["accepted"].append({"shot": i, "part": reel.part(i), **part_key(reel.full, reel.part(i)), "pick": c, "fails": f"{cur_total}->{len(v['fails'])}", "was": by.get(i, [])})
                        if plan_score(v) < best_plan[0]:
                            best_plan = (plan_score(v), copy.deepcopy(reel.props))
                        log(f"[shot_search] round {rnd}: shot {i} takes {json.dumps(c)} ({cur_total} -> {len(v['fails'])} fails)")
                if rep.get("stopped"):
                    break
            if rep.get("stopped"):
                break
            if not took and rnd >= 2 and deadline is None:      # Dec 12 (w39, cloud 48981487337: redbull / hersheys / heinz ended after 630-720 s of a 3000 s job because ONE round of a similar_shot / head_edge shot took nothing; 1700 s were never used and 5 shots stayed open): under a deadline the TIME ends the search (every round draws fresh candidates until the pool is empty); without one, three empty rounds
                break
        if plan_score(v) > best_plan[0]:      # never end on a plan worse than the best one seen: restore it and re-judge from the stills
            reel.props = best_plan[1]
            reel.full, reel.shots = wp.share(reel.props), reel.props["ah"]["shots"]
            rep["restored_best"] = True
        final = fails_of(v)
        rep["unresolved"] = sorted(i for i in final if i is not None)
        rep["spent"] = {str(i): n for i, n in sorted(spent.items())}
        rep["size_stat"] = size_stat
        rep["final"] = _count(v)
        rep["why"] = {str(i): sorted(set(r)) for i, r in final.items()}
        if reel.props is not props:
            props.clear()
            props.update(reel.props)
        rep["picks"] = picks_of(base_props, props)      # Dec 15: the best plan's choices = ci/search_picks/<reel>.json (the next gate's warm start)
        rep.update({kk: vv for kk, vv in stats.items() if kk in ("renders", "cached", "failed")}, seconds=round(time.time() - t0, 1), per_still=round(per_frame(stats), 1))
        rep.update({kk: round(vv, 1) if isinstance(vv, float) else vv for kk, vv in stats.items() if kk in ("screened", "screen_dropped", "screen_sec", "screen_off", "screen_failed")})
        if stats.get("screened"):
            log(f"[shot_search] camera-path screen: {stats['screened']} candidates screened in {stats.get('screen_sec', 0):.0f} s ({stats.get('screen_sec', 0) / stats['screened']:.1f} s each), {stats.get('screen_dropped', 0)} dropped before any render")
        rep["stills_per_candidate"] = round(stats["renders"] / max(1, rep.get("trials", 0)), 2)      # w50: rendered stills per judged candidate (w47 ~2, w49 whole-line ~4+)
        log(f"[shot_search] {rep.get('trials', 0)} candidates judged, {stats['renders']} stills rendered ({rep['stills_per_candidate']} per candidate), {rep.get('line_judged', 0)} whole-line judgements")
        log(f"[shot_search] done: {rep['baseline']} -> {rep['final']}; accepted {[a['shot'] for a in rep['accepted']]}; unresolved {rep['unresolved']} ({stats['renders']} rendered, {stats['cached']} cached, {stats['failed']} failed, {rep['seconds']} s{', ' + rep['stopped'] if rep.get('stopped') else ''})")
        props["shot_search"] = {k2: v2 for k2, v2 in rep.items() if k2 not in ("why", "_reuse", "rejected", "screen_log")}
        stale = reel.stale_frames()
        rep["_reuse"] = {"dir": str(reel.view), "frames": list(reel.frames), "stale": stale, "probes": reel.probes(), "scale": scale}
        log(f"[shot_search] confirm: {len(stale)} of {len(reel.frames)} gate frames changed since they were rendered")
        return rep
    except Exception as e:  # noqa: BLE001
        print(f"[shot_search] world search skipped: {type(e).__name__}: {e}", flush=True)
        return {"skipped": f"{type(e).__name__}: {e}"}


def confirm_reuse(props_path: str, prefix: str, frames: list, reuse: dict, scale: str, slots: int = 1, render=None, log=print) -> dict | None:
    """the confirm gate of a searched plan WITHOUT re-rendering what the search already rendered: the stills + probes of every gate frame whose line did not change since (rep["_reuse"]) are copied to <prefix><frame>.jpg, only the stale frames are
    rendered (split over `slots` processes), then quality_gates.full_verdict judges all of it, exactly as run_loop does (rounds 0). -> the verdict (written to <prefix>gates.json), or None when it cannot be done (a different frame set / scale: the caller renders everything)"""
    try:
        if not reuse or str(reuse.get("scale")) != str(scale) or not set(frames) <= set(reuse.get("frames") or []):
            return None
        shots = json.loads(Path(props_path).read_text(encoding="utf-8"))["ah"]["shots"]
        stale = sorted(set(reuse.get("stale") or []) & set(frames))
        have = {p.get("f"): p for p in reuse["probes"]}
        view = Path(reuse["dir"])
        keep = [f for f in frames if f not in stale and f in have and (view / f"{f}.jpg").exists()]
        stale = sorted(set(frames) - set(keep))      # a missing frame is rendered too
        Path(prefix).parent.mkdir(parents=True, exist_ok=True)
        probes = [have[f] for f in keep]
        for f in keep:
            shutil.copyfile(view / f"{f}.jpg", f"{prefix}{f}.jpg")
        if stale:
            props = json.loads(Path(props_path).read_text(encoding="utf-8"))
            tmp = Path(prefix).parent / "confirm_tmp"
            shutil.rmtree(tmp, ignore_errors=True)
            t0 = time.time()
            render = render or stills_render
            pr = render(props, stale, tmp, scale, slots) if render is stills_render else render(props, stale, tmp, scale)
            log(f"[shot_search] confirm render: {len(stale)} stale frame(s) in {time.time() - t0:.0f} s ({len(keep)} reused)")
            for f in stale:
                if (tmp / f"r_{f}.jpg").exists():
                    shutil.copyfile(tmp / f"r_{f}.jpg", f"{prefix}{f}.jpg")
            probes += pr
            shutil.rmtree(tmp, ignore_errors=True)
        probes.sort(key=lambda p: p.get("f", 0))
        Path(f"{prefix}probe.json").write_text(json.dumps(probes), encoding="utf-8")
        v = qg.full_verdict(probes, prefix, shots)
        v.update(round=0, quick=qg.quick_on(), reused=len(keep), rendered=len(stale))
        Path(f"{prefix}gates.json").write_text(json.dumps(v, indent=1), encoding="utf-8")
        return v
    except Exception as e:  # noqa: BLE001
        print(f"[shot_search] confirm_reuse skipped: {type(e).__name__}: {e}", flush=True)
        return None


def _count(v: dict) -> dict:
    out: dict = {}
    for x in v["fails"]:
        out[x["rule"]] = out.get(x["rule"], 0) + 1
    return dict(sorted(out.items(), key=lambda kv: -kv[1]))


def main(argv: list) -> int:
    props = json.loads(Path(argv[0]).read_text(encoding="utf-8"))
    rep = run_world(props)
    out = Path(argv[1] if len(argv) > 1 else argv[0])
    out.write_text(json.dumps(props), encoding="utf-8")
    print(json.dumps({k: v for k, v in rep.items() if k != "why"}, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
