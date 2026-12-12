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
    def trial(self, i: int, d: Path, probes: list):
        """substitute the candidate's stills + probes of shot i, restore afterwards"""
        fs = self.of[i]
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


def fails_of(v: dict) -> dict:
    out: dict = {}
    for x in v["fails"]:
        out.setdefault(x["shot"], []).append(x["rule"])
    return out


# ---------------------------------------------------------------- levers

def apply(props: dict, assign: dict) -> dict:
    """a copy of props with the candidates written into the shared world: {part index: {"comp"?, "off"?}}"""
    p = copy.deepcopy(props)
    full = wp.share(p)
    for pi, c in assign.items():
        q = full["parts"][pi]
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


def spread(ranked: list, avoid: list, k: int, avoid_el: list | None = None, tier_el: dict | None = None) -> list:
    """Dec 11 (cloud 48721335520: the first 5 ranked candidates of a repeated shot looked alike, no round took one): candidates for a shot the SSIM gate calls a repeat of `avoid` (the compositions of the shots it looks like):
    never the same camera height + hero place as one of them, and the first k cover k DIFFERENT (height, place, size) cells (the planner's ranking is by background first, which the 32x57 grayscale frame hardly sees).
    Dec 12 (w29, from HANDS H18): the height is the MEASURED one: `avoid_el` = the lens elevation (degrees, probe camP / heroP after the move) of each shot in `avoid` (None = nominal), `tier_el` = the measured median of each
    nominal tier (low / eye / high / sky) in this reel, the estimate for a candidate that was not rendered yet"""
    bad = {(a["h"], a["pos"]) for a in avoid}
    bgs = {a["bg"] for a in avoid}      # Dec 11 (w22, switch w21 shot 2 vs 0: both stood in front of the same red tower, 33 renders never left that backdrop): a repeat takes ANOTHER backdrop first (the 32x57 grayscale SSIM is mostly the backdrop's light / dark layout)
    pool = [c for c in ranked if (c["h"], c["pos"]) not in bad and c["bg"] not in bgs] or [c for c in ranked if (c["h"], c["pos"]) not in bad] or list(ranked)
    if avoid:      # Dec 11 (w28, from HANDS H17): the camera HEIGHT separates look-alikes (>= 12 degrees apart never repeated, < 9 did); every one of the 5 w27 repeats stood 0.3-7 degrees from its twin. Cameras 12+ degrees from ALL the shots it looks like come first
        tier_el, avoid_el = tier_el or {}, list(avoid_el or [])
        ev = [avoid_el[n] if n < len(avoid_el) and avoid_el[n] is not None else wf.el_deg(a) for n, a in enumerate(avoid)]
        est = lambda c: tier_el.get(wf.tier_key(c), wf.el_deg(c))
        apart = [c for c in pool if all(abs(est(c) - e) >= wf.EL_APART for e in ev)]
        pool = apart + [c for c in pool if c not in apart]
    out, seen = [], set()
    for c in pool:
        cell = (c["h"], c["pos"])
        if cell not in seen:
            seen.add(cell)
            out.append(c)
    rest = [c for c in pool if c not in out]
    return (out + rest) if avoid else list(ranked)


REPEAT_RULES = ("repeated_shot", "similar_shot")


def _repeats(fails: list) -> int:
    """how many of a verdict's fails are repeat rules (a repeated picture is the one fault no later stage can mend blind: H18)"""
    return sum(1 for x in fails if x.get("rule") in REPEAT_RULES)


def measured_els(reel: "Reel") -> tuple:
    """-> ({shot: median measured lens elevation (deg) over its probed frames}, {nominal tier: median measured elevation of the shots that took it}) from the probes of the plan as rendered"""
    import statistics
    per: dict = {}
    for p in reel.probes():
        e = wf.el_measured(p.get("camP"), p.get("heroP")) if p.get("world") and not p.get("insert") else None
        if e is not None and reel.shot_of.get(p.get("f")) is not None:
            per.setdefault(reel.shot_of[p["f"]], []).append(e)
    el = {i: statistics.median(v) for i, v in per.items()}
    tiers: dict = {}
    for i, e in el.items():
        pi = reel.part(i)
        c = reel.full["parts"][pi].get("comp") if pi is not None else None
        if c:
            tiers.setdefault(wf.tier_key(c), []).append(e)
    return el, {k: statistics.median(v) for k, v in tiers.items()}


def variants(reel: Reel, pi: int, k: int, tried: set, like: list | None = None, rules: set | None = None, part_el: dict | None = None, tier_el: dict | None = None) -> list:      # part_el = {part index: measured lens elevation (deg)}, tier_el = {tier: measured median}: w29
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
        pic = str(lines[q["line"]].get("pic", ""))
        before = [x for x in parts[:pi] if x.get("comp")]
        used = [x["comp"] for x in before]
        meta = [(str(lines[x["line"]].get("pic", "")), x["kind"], x["line"]) for x in before]
        others = [x for j, x in enumerate(parts) if j != pi and x.get("comp")]
        keys = {wp.repeat_key(x["comp"], x) for x in others}
        pkeys = {kk for x in before for kk in wp.same_pic_keys(x["comp"], x, str(lines[x["line"]].get("pic", "")))}
        nxt = next((x["comp"] for x in parts[pi + 1:] if x.get("comp")), None)
        ranked = [c for c in wf.comp_rank(used, len(used), meta, pic, q["kind"], q["line"])
                  if wp.repeat_key(c, q) not in keys and not any(kk in pkeys for kk in wp.same_pic_keys(c, q, pic))
                  and not (nxt and c["bg"] == nxt["bg"] and c["h"] == nxt["h"] and c["pos"] == nxt["pos"]) and wp.key(c) != wp.key(q["comp"])][:60]
        pres = q["kind"] == "act" and bool(rules and rules & {"presenting", "ending_presenting"})      # Dec 11 (w22, mms w21 shot 7: presenting at all 108 compositions, the act camera follows his face so every candidate was a front view): a presenting act also takes the far views, a side view makes him face the lens < 0.6
        far = (bool(like) and q["kind"] == "act" and bool(off)) or pres
        # Dec 11 (w21, from LIVE's live_far_levers; w19 / w20: switch 2 vs 0 and 7 vs 6, mms 12 vs 1 stayed repeats after 3 rounds: every candidate was ONE lever, another backdrop, with the same tower, the same camera side and the same yaw): a repeated ACT shot takes FAR candidates, the composition
        # together with the other side of the ring (the side flips with the sign of off: the hero comes from the other side) or a doubled camera yaw (the camera follows his face, so +-1.1 swings it ~30 degrees off the first view): 4 views of the composition in turn
        views = [off, -off, max(-1.2, min(1.2, 2 * off)), max(-1.2, min(1.2, -2 * off))] if far and off else [0.8, -0.8, 1.1, -1.1] if far else [off]
        lk = [j for j in (like or []) if 0 <= j < len(parts) and parts[j].get("comp")]
        sp = spread(ranked, [parts[j]["comp"] for j in lk], k, [(part_el or {}).get(j) for j in lk], tier_el)
        if like and q["kind"] == "wide":      # Dec 11 (w22, redbull w21 shot 13: a wide of the same ring round the globe as the opener, 10 rounds of other wides stayed 0.47 > 0.45): the act shot of the line is a different picture (big hero at the work), tried first
            for c in sp[:2]:
                add({"comp": c, "off": 0.0, "kind": "act"})
        for r in range(len(views)):
            for n, c in enumerate(sp[:60]):
                add({"comp": c, "off": views[(n + r) % len(views)]})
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


JOINT_PARTNERS = 3         # w31 (from HANDS H20): earlier shots a still-repeated shot may drag into the partner round (the most alike picture first)
JOINT_K = 3                # candidates rendered per partner
JOINT_ROUNDS = 3           # rounds of the second search after a partner moved
JOINT_MIN_ROUNDS = 4       # rounds of the first search before the partner round may claim its share of the time
JOINT_FRAC = 0.40          # share of the search window kept for the partner round + the re-plan while a repeat is open (w32: was 0.30; the three cloud runs w29-w31 ended their search with 500-1000 s of the 3000 s budget unused, the re-plan needs a few renders)
REPLAN_ROUNDS = 3          # w32 (from HANDS H21 _replan): re-plan rounds after the search + the partner round, each with the measured repeat pairs forbidden
REPLAN_REACH = (0, 2, 99)  # who may move: the parts of the pairs only, then the comp parts 2 places around them, then every comp part
REPLAN_CANDS = 12          # compositions per free part the allocator may choose from (the planner's own ranking, filtered)
REPLAN_NODES = 30000       # search nodes of one allocation
PAIR_EL = 4.0              # w32: a pair is told apart by the gate when the MEASURED lens heights differ by this much. Measured on the 164 (shot, most alike earlier shot) pairs of the cloud runs w28-w31 (redbull / switch / mms): 27 of the 30 pairs with SSIM > 0.41 stood < 4 deg apart in height, none of the 9 above 0.45 stood >= 4 deg apart, while the camera YAW differed by 27-158 deg in all of them (yaw is no lever of the SSIM repeat)


def replan_alloc(parts: list, forbid: list, seeds: set, reach: int, part_el: dict, tier_el: dict, tried: set | None = None, lines: list | None = None) -> dict | None:
    """w32 (the plan-level repair, ported in spirit from HANDS H21 framing_slots.assign_global(forbid=, free=)): re-allocate the compositions of the comp parts so every FORBIDDEN pair (part a, part b: the render measured them as one picture) stands >= PAIR_EL degrees apart in measured lens height
    (a part that stays keeps its measured height, a part that moves is estimated by its tier's measured median), with the plan rules the original plan met kept (the repeat keys unique, the height gap to the same-line same-kind shots next to it, not the same background + height + place as the next part).
    Only the parts within `reach` comp parts of a seed may move, the fewest changes first (a pair member must move). -> {part index: new composition} or None when no legal allocation exists. Pure: no render."""
    cp = [i for i, q in enumerate(parts) if q.get("comp")]
    pos = {i: n for n, i in enumerate(cp)}
    seeds = {x for x in seeds if x in pos}
    free = [i for i in cp if any(abs(pos[i] - pos[x]) <= reach for x in seeds)]
    if not free or not forbid:
        return None
    tried = tried if tried is not None else set()
    cur = {i: dict(parts[i]["comp"]) for i in cp}

    def est(i: int, comp: dict, moved: bool) -> float:
        if not moved and part_el.get(i) is not None:
            return part_el[i]
        return (tier_el or {}).get(wf.tier_key(comp), wf.el_deg(comp))

    meta_all = [(str((lines[parts[i]["line"]] if lines else {}).get("pic", "")), parts[i]["kind"], parts[i]["line"]) for i in cp]
    cands: dict = {}
    for i in free:
        n = pos[i]
        used = [cur[j] for j in cp[:n]]
        pic = meta_all[n][0]
        keys = {wp.repeat_key(cur[j], parts[j]) for j in cp if j != i}
        pkeys = {kk for j in cp[:n] for kk in wp.same_pic_keys(cur[j], parts[j], meta_all[pos[j]][0])}
        cands[i] = [c for c in wf.comp_rank(used, len(used), meta_all[:n], pic, parts[i]["kind"], parts[i]["line"])
                    if wp.repeat_key(c, parts[i]) not in keys and not any(kk in pkeys for kk in wp.same_pic_keys(c, parts[i], pic)) and wp.key(c) != wp.key(cur[i])][:REPLAN_CANDS]

    def near(i: int) -> list:
        same = [j for j in cp if j != i and parts[j].get("line") == parts[i].get("line") and parts[j].get("kind") == parts[i].get("kind")]
        return [j for j in same if j < i][-2:] + [j for j in same if j > i][:2]

    apart0 = {(i, j): wf.el_apart(cur[i], cur[j]) for i in free for j in near(i)}
    nodes = [0]

    def legal(i: int, c: dict, asg: dict) -> bool:
        comp = {j: asg.get(j, cur[j]) for j in cp}
        comp[i] = c
        if any(apart0[(i, j)] and not wf.el_apart(c, comp[j]) for j in near(i)):      # the plan's own height gap to the neighbours of its line stays
            return False
        if any(wp.repeat_key(c, parts[i]) == wp.repeat_key(comp[j], parts[j]) for j in cp if j != i):
            return False
        nxt = next((comp[j] for j in cp if j > i), None)
        prv = next((comp[j] for j in reversed(cp) if j < i), None)
        if any(o_ and (c["bg"], c["h"], c["pos"]) == (o_["bg"], o_["h"], o_["pos"]) for o_ in (nxt, prv)):
            return False
        for a_, b_ in forbid:      # a forbidden pair whose members are both settled must stand apart in measured height
            if i in (a_, b_) and a_ in comp and b_ in comp:
                o = b_ if i == a_ else a_
                if o in asg or o not in free:
                    ei = est(i, c, True)
                    eo = est(o, comp[o], o in asg)
                    if abs(ei - eo) < PAIR_EL:
                        return False
        return True

    def leaf_ok(asg: dict) -> bool:
        return all(a_ in asg or b_ in asg for a_, b_ in forbid if a_ in cur and b_ in cur) and all(
            abs(est(a_, asg.get(a_, cur[a_]), a_ in asg) - est(b_, asg.get(b_, cur[b_]), b_ in asg)) >= PAIR_EL for a_, b_ in forbid if a_ in cur and b_ in cur)

    def dfs(k: int, asg: dict, left: int) -> dict | None:
        nodes[0] += 1
        if nodes[0] > REPLAN_NODES:
            return None
        if k == len(free):
            return dict(asg) if asg and leaf_ok(asg) and tuple(sorted((j, wp.key(c)) for j, c in asg.items())) not in tried else None
        i = free[k]
        r = dfs(k + 1, asg, left)      # keep first: the fewest parts move
        if r:
            return r
        if left:
            for c in cands[i]:
                if legal(i, c, asg):
                    asg[i] = c
                    r = dfs(k + 1, asg, left - 1)
                    del asg[i]
                    if r:
                        return r
        return None

    for budget in range(1, min(len(free), 5) + 1):
        out = dfs(0, {}, budget)
        if out:
            return out
    return None




def _plan_ok(reel: Reel, pi: int, c: dict) -> bool:
    """a partner candidate keeps the plan rules the plan met before: the height gap (wf.EL_APART) to the same-line same-kind parts next to it (2 before, 2 after) it was apart from, and the repeat keys no other part uses"""
    parts = reel.full["parts"]
    q = parts[pi]
    if not q.get("comp") or not c.get("comp"):
        return True
    same = [j for j, x in enumerate(parts) if j != pi and x.get("comp") and x.get("line") == q.get("line") and x.get("kind") == q.get("kind")]
    near = [j for j in same if j < pi][-2:] + [j for j in same if j > pi][:2]
    if any(wf.el_apart(q["comp"], parts[j]["comp"]) and not wf.el_apart(c["comp"], parts[j]["comp"]) for j in near):
        return False
    kq = {wp.repeat_key(x["comp"], x) for j, x in enumerate(parts) if j != pi and x.get("comp")}
    return wp.repeat_key(c["comp"], dict(q, **{k2: c[k2] for k2 in ("side",) if k2 in c})) not in kq


def run_world(props: dict, *, k: int | None = None, rounds: int | None = None, render=None, cache_dir=None, scale: str | None = None, slots: int | None = None, deadline: float | None = None, log=print) -> dict:
    """search the WORLD props in place; never raises (a failure leaves the plan as it was). Returns the report.
    deadline = time.time() by which the search AND the confirm render of the stale frames must be done (SHOT_SEARCH_BUDGET seconds from now when not given); None = no limit. rep["_reuse"] (not JSON: the caller pops it) feeds confirm_reuse."""
    t0 = time.time()
    try:
        k = k or int(os.environ.get("SHOT_SEARCH_K", "5"))
        k_late = int(os.environ.get("SHOT_SEARCH_K_LATE", "3"))
        rounds = rounds or int(os.environ.get("SHOT_SEARCH_ROUNDS") or (10 if (deadline is not None or os.environ.get("SHOT_SEARCH_BUDGET")) else 3))      # Dec 11 (w21: switch w20 ended its 3 rounds at 1343 s of 2640 with 2 repeats open): under a deadline the TIME ends the search, not a round count
        scale = scale or os.environ.get("SHOT_SEARCH_SCALE") or (f"{0.4 * qg.QUICK_SCALE_FACTOR:g}" if qg.quick_on() else "0.4")
        render = render or stills_render
        slots = slots or int(os.environ.get("RENDER_SLOTS", "1") or 1)
        if deadline is None and os.environ.get("SHOT_SEARCH_BUDGET"):
            deadline = t0 + float(os.environ["SHOT_SEARCH_BUDGET"])
        src = src_hash()
        work = Path(cache_dir) if cache_dir else Path(tempfile.gettempdir()) / "shot_search_world" / src
        cache = Cache(work / "cache")
        stats = {"renders": 0, "cached": 0, "failed": 0, "sec": 0.0, "frames": 0}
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
        tried: dict = {}

        def confirm_cost(extra=()) -> float:
            """seconds the final confirm render needs: one bundle + the stale frames (plus `extra`, the frames a candidate would add) over the slots"""
            n = len(set(reel.stale_frames()) | set(extra))
            return 0.0 if not n else 5.0 + per_frame(stats) * n / max(1, min(slots, n // 3 or 1))

        def fits(frames) -> bool:
            """a render of `frames` (one slot) and then the confirm still end before the deadline"""
            return deadline is None or time.time() + 4.0 + per_frame(stats) * len(frames) + confirm_cost(frames) <= deadline

        def joint_stage() -> bool:
            """w31 (ported from HANDS H20 _joint): a repeat is a PAIR. The rounds above only ever move the LATER shot of a pair; when its twin (an earlier shot) pins every candidate down, the twin gets candidates of its own.
            -> True when a partner moved (the shots still repeated get a short second search against the new picture)"""
            nonlocal v
            by = fails_of(v)
            rep_shots = [i for i in sorted(by) if i is not None and 0 <= i < len(reel.shots) and any(r in by[i] for r in REPEAT_RULES)]
            if not rep_shots or rep.get("stopped"):
                return False
            like = looks_like(v)
            part: list = []
            for i in rep_shots:
                for j in dict.fromkeys(like.get(i, []) + partners(reel, v, i)):
                    if j < i and j not in part and reel.part(j) is not None:
                        part.append(j)
            part = part[:JOINT_PARTNERS]
            els, tier_el = measured_els(reel)
            part_el = {reel.part(j): e for j, e in els.items() if reel.part(j) is not None}
            moved = []
            for p_ in part:
                twins = [i for i in rep_shots if p_ in dict.fromkeys(like.get(i, []) + partners(reel, v, i))]
                if not twins or not fits(reel.of[p_]):
                    continue
                pi = reel.part(p_)
                avoid = [reel.part(i) for i in twins] + [reel.part(j) for j in like.get(p_, []) if reel.part(j) is not None]
                cs = [c for c in variants(reel, pi, JOINT_K + 3, tried.setdefault(("p", p_), set()), avoid, set(fails_of(v).get(p_, [])), part_el, tier_el) if _plan_ok(reel, pi, c)][:JOINT_K]
                if not cs:
                    continue
                cur = reel.props

                def one(c, cur=cur, fr=sorted(reel.of[p_]), pi=pi):
                    if not fits(fr):
                        rep["stopped"] = f"deadline in the partner round (shot {p_})"
                        return None, []
                    return render_cached(apply(cur, {pi: c}), fr, cache, render, scale, src, stats)

                with ThreadPoolExecutor(max_workers=max(1, slots)) as ex:
                    res = list(ex.map(one, cs))
                cur_total, cur_rep, cur_p = len(v["fails"]), _repeats(v["fails"]), len(fails_of(v).get(p_, []))
                best = None
                for c, (d, probes) in zip(cs, res):
                    if d is None or not all(any(q.get("f") == f for q in probes) for f in reel.of[p_]):
                        continue
                    with reel.trial(p_, d, probes):
                        vj = reel.verdict()
                    if _new_fail_keys(vj, v):      # a partner that adds ANY fail (a rule, or a shot that passed before) is rejected
                        continue
                    score = (_repeats(vj["fails"]), len(vj["fails"]), len(fails_of(vj).get(p_, [])))
                    if best is None or score < best[0]:
                        best = (score, d, probes, c)
                if best and (best[0][0] < cur_rep or (best[0][0] == cur_rep and best[0][1] < cur_total)):
                    _, d, probes, c = best
                    reel.props = apply(reel.props, {pi: c})
                    reel.full, reel.shots = wp.share(reel.props), reel.props["ah"]["shots"]
                    was = fails_of(v).get(p_, [])
                    reel.put(d, probes, reel.of[p_])
                    v = reel.verdict()
                    moved.append(p_)
                    rep["accepted"].append({"shot": p_, "part": pi, "pick": c, "fails": f"{cur_total}->{len(v['fails'])}", "was": was, "partner_of": twins})
                    log(f"[shot_search] partner: shot {p_} (twin of {twins}) takes {json.dumps(c)} ({cur_total} -> {len(v['fails'])} fails)")
            rep["partners"] = {"tried": part, "moved": moved}
            return bool(moved) and not rep.get("stopped")

        def replan_stage() -> None:
            """w32 (ported in spirit from HANDS H21 shot_search._replan): the search + the partner round could not cure a repeat, so the repair moves to the PLAN. The pairs the render MEASURED as one picture (a still-repeated shot + the earlier shots it looks like) are FORBIDDEN pairs of
            replan_alloc (they must stand >= PAIR_EL degrees apart in measured lens height; the pair members move, then their neighbours, then every comp part); only the shots whose composition changed (+ the later acts of their lines, whose camera reads the earlier acts) are rendered, the whole gate judges the result,
            and the re-plan stays ONLY when it leaves fewer repeats (or as many with fewer fails) and no new non-repeat fail; a rejected re-plan adds the pairs it showed to the forbidden set of the next round"""
            nonlocal v
            from contextlib import ExitStack
            forbid: list = []
            tried_sig: set = set()
            for rnd in range(REPLAN_ROUNDS):
                by = fails_of(v)
                rep_shots = [i for i in sorted(by) if i is not None and 0 <= i < len(reel.shots) and any(r in by[i] for r in REPEAT_RULES)]
                if not rep_shots or rep.get("stopped"):
                    return
                like = looks_like(v)
                parts = reel.full["parts"]
                for i in rep_shots:
                    for j in dict.fromkeys(like.get(i, []) + partners(reel, v, i)):
                        pj, pi_ = reel.part(j), reel.part(i)
                        if j < i and pj is not None and pi_ is not None and parts[pj].get("comp") and parts[pi_].get("comp") and (pj, pi_) not in forbid:
                            forbid.append((pj, pi_))
                if not forbid:
                    return
                els, tier_el = measured_els(reel)
                part_el = {reel.part(j): e for j, e in els.items() if reel.part(j) is not None}
                seeds = {x for pr_ in forbid for x in pr_}
                alloc = None
                for reach in REPLAN_REACH:
                    alloc = replan_alloc(parts, forbid, seeds, reach, part_el, tier_el, tried_sig, reel.full["lines"])
                    if alloc:
                        break
                if not alloc:
                    rep.setdefault("replan", []).append({"round": rnd, "pairs": [list(x) for x in forbid], "result": "no legal allocation"})
                    return
                tried_sig.add(tuple(sorted((j, wp.key(c)) for j, c in alloc.items())))
                assign = {pi: {"comp": dict(c), "off": parts[pi].get("off", 0.0)} for pi, c in alloc.items()}
                changed = sorted(i for i in range(len(reel.shots)) if reel.part(i) in assign)
                lines_ch = {reel.shots[i]["world"]["line"]: i for i in reversed(changed)}      # the first changed shot of each line: its later acts read its camera (similar_shot)
                follow = [i for i in range(len(reel.shots)) if reel.shots[i]["world"]["line"] in lines_ch and i > lines_ch[reel.shots[i]["world"]["line"]] and reel.part(i) is not None and reel.full["parts"][reel.part(i)].get("kind") == "act"]
                shots_r = sorted(set(changed) | set(follow))
                frames = sorted({f for i in shots_r for f in reel.of[i]})
                if not fits(frames):
                    rep["stopped"] = f"deadline in the re-plan (round {rnd})"
                    return
                cur_rep, cur_total = _repeats(v["fails"]), len(v["fails"])
                d, probes = render_cached(apply(reel.props, assign), frames, cache, render, scale, src, stats, par=slots)
                if d is None or not all(any(q.get("f") == f for q in probes) for f in frames):
                    rep.setdefault("replan", []).append({"round": rnd, "pairs": [list(x) for x in forbid], "changed": changed, "result": "render incomplete"})
                    return
                with ExitStack() as es:
                    for i in shots_r:
                        es.enter_context(reel.trial(i, d, probes))
                    vj = reel.verdict()
                    seen = looks_like(vj)
                score = (_repeats(vj["fails"]), len(vj["fails"]))
                worse = {k_ for k_ in _new_fail_keys(vj, v) if k_[1] not in REPEAT_RULES}
                kept = score < (cur_rep, cur_total) and not worse
                log(f"[shot_search] replan {rnd}: forbidden pairs {forbid}, parts moved {sorted(assign)} (shots {changed}, +{len(follow)} followers): repeats {cur_rep} -> {score[0]}, fails {cur_total} -> {score[1]}{'' if kept else ' (not kept)'}")
                rep.setdefault("replan", []).append({"round": rnd, "pairs": [list(x) for x in forbid], "changed": changed, "picks": {str(pi): c["comp"] for pi, c in assign.items()}, "fails": f"{cur_total}->{score[1]}", "repeats": f"{cur_rep}->{score[0]}", "kept": kept})
                if kept:
                    reel.props = apply(reel.props, assign)
                    reel.full, reel.shots = wp.share(reel.props), reel.props["ah"]["shots"]
                    reel.put(d, probes, frames)
                    v = reel.verdict()
                    rep["accepted"].append({"shot": changed[0], "part": sorted(assign)[0], "pick": {str(pi): c["comp"] for pi, c in assign.items()}, "fails": f"{cur_total}->{len(v['fails'])}", "was": [], "replan": True})
                else:
                    for i, js in seen.items():      # what the rejected plan showed: those pairs are forbidden from now on too
                        for j in js:
                            pj, pi_ = reel.part(j), reel.part(i)
                            if j < i and pj is not None and pi_ is not None and parts[pj].get("comp") and parts[pi_].get("comp") and (pj, pi_) not in forbid:
                                forbid.append((pj, pi_))

        for stage in (0, 1):      # w31 (from HANDS H20): stage 1 = the partner round (a repeat is a PAIR), then a short second search of the shots still repeated
            if stage == 1:
                if not joint_stage():
                    break
            for rnd in (range(rounds) if stage == 0 else range(rounds, rounds + JOINT_ROUNDS)):
                by = fails_of(v)
                todo = [i for i in sorted(by) if i is not None and 0 <= i < len(reel.shots) and reel.part(i) is not None and not set(by[i]) <= SKIP_RULES]
                if not todo:
                    break
                if stage == 0 and rnd >= JOINT_MIN_ROUNDS and deadline is not None and any(r in REPEAT_RULES for i in todo for r in by.get(i, [])) and deadline - time.time() < JOINT_FRAC * (deadline - t0):      # w31: the last share of the time is the partner round's (redbull w30: 10 rounds took nothing after round 1, then no time was left)
                    break
                if not fits(reel.of[todo[0]]):
                    rep["stopped"] = f"deadline before round {rnd}"
                    break
                rep["rounds"] = rnd + 1
                kr = k if rnd == 0 else min(k, k_late)      # later rounds: fewer candidates per shot (the best-ranked ones are spent)
                like = looks_like(v)
                for i in todo:      # Dec 11 (w26): + every earlier shot the middle frame is within 0.05 SSIM of (H14 partners), not only the first one the gate names
                    if any(r in by.get(i, []) for r in ("repeated_shot", "similar_shot")):
                        like[i] = list(dict.fromkeys(like.get(i, []) + partners(reel, v, i)))
                els, tier_el = measured_els(reel)      # w29 (H18): the lens height as the gate measures it, after the move's dolly + pan
                part_el = {reel.part(j): e for j, e in els.items() if reel.part(j) is not None}
                cands = {i: variants(reel, reel.part(i), kr, tried.setdefault(i, set()), [reel.part(j) for j in like.get(i, []) if reel.part(j) is not None], set(by.get(i, [])), part_el, tier_el) for i in todo}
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
                        return render_cached(apply(cur, batches[j]), fr, cache, render, scale, src, stats)

                    with ThreadPoolExecutor(max_workers=max(1, slots)) as ex:
                        res = list(ex.map(one, range(nb)))
                    for i in g:
                        cur_total, cur_i, cur_rep = len(v["fails"]), len(by.get(i, [])), _repeats(v["fails"])
                        best = None
                        for j, (d, probes) in enumerate(res):
                            if d is None or i not in owners[j] or not all(any(p.get("f") == f for p in probes) for f in reel.of[i]):
                                continue
                            with reel.trial(i, d, probes):
                                vj = reel.verdict()
                            tot, mine = len(vj["fails"]), len(fails_of(vj).get(i, []))
                            if _new_fail_keys(vj, v):      # Dec 11 (w20, from BUILD B9): a candidate that adds ANY fail (a rule or a shot that passed before) is rejected, whatever its total (w19 redbull shot 13 took '5 -> 5': one repeat traded for another)
                                continue
                            score = (_repeats(vj["fails"]), tot, mine)      # w29 (H18 _greedy): fewest REPEAT rules first, then fewest fails
                            if best is None or score < best[0]:
                                best = (score, j, d, probes, cands[i][j])
                        if best and (best[0][0] < cur_rep or (best[0][0] == cur_rep and (best[0][1] < cur_total or (best[0][1] == cur_total and best[0][2] < cur_i)))):
                            _, j, d, probes, c = best
                            reel.props = apply(reel.props, {reel.part(i): c})
                            reel.full, reel.shots = wp.share(reel.props), reel.props["ah"]["shots"]
                            reel.put(d, probes, reel.of[i])
                            v = reel.verdict()
                            took += 1
                            rep["accepted"].append({"shot": i, "part": reel.part(i), "pick": c, "fails": f"{cur_total}->{len(v['fails'])}", "was": by.get(i, [])})
                            log(f"[shot_search] round {rnd}: shot {i} takes {json.dumps(c)} ({cur_total} -> {len(v['fails'])} fails)")
                    if rep.get("stopped"):
                        break
                if rep.get("stopped"):
                    break
                if not took and not any(by[i] and any(r in by[i] for r in REPEAT_RULES) for i in todo if i in by):      # a whole round took nothing: another round of the next-ranked candidates rarely pays, except for a repeat (Dec 11: mms round 0 took nothing, 3 repeats stayed; the next candidates span other cells)
                    break
        if _repeats(v["fails"]) and not rep.get("stopped"):      # w32: a repeat that survived the search and the partner round is repaired at the plan level
            replan_stage()
        final = fails_of(v)
        rep["unresolved"] = sorted(i for i in final if i is not None)
        rep["final"] = _count(v)
        rep["why"] = {str(i): sorted(set(r)) for i, r in final.items()}
        if reel.props is not props:
            props.clear()
            props.update(reel.props)
        rep.update({kk: vv for kk, vv in stats.items() if kk in ("renders", "cached", "failed")}, seconds=round(time.time() - t0, 1), per_still=round(per_frame(stats), 1))
        log(f"[shot_search] done: {rep['baseline']} -> {rep['final']}; accepted {[a['shot'] for a in rep['accepted']]}; unresolved {rep['unresolved']} ({stats['renders']} rendered, {stats['cached']} cached, {stats['failed']} failed, {rep['seconds']} s{', ' + rep['stopped'] if rep.get('stopped') else ''})")
        props["shot_search"] = {k2: v2 for k2, v2 in rep.items() if k2 not in ("why", "_reuse")}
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
