"""Dec 11 (B5) BUILD plan-time PIXEL PREVIEW: the gate's repeated_shot / same_framing / same_zone on pictures + probes drawn in each shot's OWN slot, before the full render (ported from LIVE IT L12, add5e8e2).

WHY. Cloud run 48777038898 (build-room): repeated_shot IKEA 5 / Spotify 3, same_framing IKEA 3 / Spotify 1, same_zone 1 / 1. The plan rules and the head-box model (framing.py) cannot predict them, and the search's own renders were NOT the pictures of
the reel: a candidate rendered in a chunk of the search has another slot index k (crowd seed, act seed) and another start frame a (camera move push / pull / crane, act phase, card side) than in its slot of the plan.
HOW. Both gate frames of every shot (quality_gates.auto_frames: 25 % / 60 %, the first of a card shot after its count-up settles) are drawn TINY (scale 0.1 = 108x192) by toon/scripts/planpix.mjs IN THEIR OWN SLOT of the plan (Ah.tsx planPix: the real frame f of
slot k with the candidate swapped in), ALL of them in ONE browser page (models, shaders, clock paid once), WITH the render probe (ah.planProbe: head box, facing, hero box, insert / pins per frame, f = the REAL frame). The verdict is the gate's own functions on that
data: quality_gates.check_repeat (repeated_shot SSIM on 32x57 grey, repeated_samples, repeated_inserts), check_zone (background palette), check_framing (same_framing); and, for one candidate against the shots around it, shot_search.BuildGate.repeat / joint_fails.

    from pipeline import plan_pix
    pv = plan_pix.render(plan, shots, [(slot, candidate_shot), ...])        # -> {index in the list: {"imgs": [2 jpg paths], "probes": [2 probe dicts], "frames": [f1, f2]} or None}
    rep = plan_pix.check(plan, shots)                                       # the whole plan: {"px_pairs": [...], "fails": [...], "near": [...]}

Env: PLAN_PIX=0 turns the preview off (tests/conftest.py sets it with SHOT_SEARCH=0), PLAN_PIX_SCALE (0.1), PLAN_PIX_CHUNK (candidates a page, 24 = 48 frames).
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOON = ROOT / "toon"
SCALE = os.environ.get("PLAN_PIX_SCALE", "0.1")
CHUNK = int(os.environ.get("PLAN_PIX_CHUNK", "24"))
STATS = {"frames": 0, "sec": 0.0, "pages": 0, "cached": 0}      # measured cost of this process (the log prints it)


def enabled() -> bool:
    return os.environ.get("PLAN_PIX", "1") not in ("0", "false", "")


def gate_frames(shot: dict, slot: int) -> list:
    """the two REAL frames the gate takes of this shot in slot `slot` (quality_gates.auto_frames, the one function every runner calls)"""
    from . import quality_gates as qg
    dummy = [{"a": 0, "n": 1}] * int(slot) + [{k: shot.get(k) for k in ("a", "n", "cards", "set")}]
    return list(qg.auto_frames(dummy)[-2:])


PAGE_S = float(os.environ.get("PLAN_PIX_PAGE_S", "17"))      # a browser page before its first picture (cloud run 48785860190: 12 frames in 32.8 s = 17 s + ~1.3 s a frame)
FRAME_S = float(os.environ.get("PLAN_PIX_FRAME_S", "1.5"))


def est_seconds(n_cands: int, slots: int = 1) -> float:
    """wall seconds to draw n_cands candidates (2 frames each) the way render() chunks them: pages of >= 6 over `slots` parallel pages. (per_frame() is page seconds / frames, the start-up included: x frames x candidates overstated a repair 4x and the clock refused every one.)"""
    if n_cands <= 0:
        return 0.0
    slots = max(1, slots)
    size = max(6, min(CHUNK, -(-n_cands // slots)))
    pages = -(-n_cands // size)
    return -(-pages // slots) * (PAGE_S + FRAME_S * 2 * min(size, n_cands))


def per_frame() -> float:
    """seconds one preview frame costs (measured over this process; 3 s before the first one)"""
    return STATS["sec"] / STATS["frames"] if STATS["frames"] else 3.0


def _key(plan_h: str, slot: int, shot: dict, scale: str) -> str:
    s = {k: v for k, v in shot.items() if k != "sent"}
    return hashlib.sha1((plan_h + json.dumps(s, sort_keys=True, default=str) + f"|{slot}|{scale}").encode()).hexdigest()[:16]


def _plan_hash(plan: dict) -> str:
    from . import shot_search as ss
    return ss.plan_hash(plan, ss._build_src())


def _cache_dir(ph: str) -> Path:
    d = Path(tempfile.gettempdir()) / "plan_pix_b" / ph
    d.mkdir(parents=True, exist_ok=True)
    return d


def _run_page(plan: dict, shots: list, chunk: list, scale: str) -> list:
    """one planpix.mjs call (one browser page): chunk = [(key, slot, shot)] -> [(imgs, probes) or None] in the same order (2 frames a candidate)"""
    work = Path(tempfile.mkdtemp(prefix="planpix_"))
    pix, fr = [], []
    for key, slot, sh in chunk:
        f1, f2 = gate_frames(sh, slot)
        fr.append((f1, f2))
        pix += [{"f": f1, "k": int(slot), "id": key, "shot": sh}, {"f": f2, "k": int(slot), "id": key, "shot": sh}]
    pp = work / "props.json"
    pp.write_text(json.dumps({"plan": plan, "ah": {"shots": shots, "planPix": pix, "planProbe": True}}), encoding="utf-8")
    env = {**os.environ, "GL": os.environ.get("GL", "angle")}
    t0, page = time.time(), None
    try:
        r = subprocess.run(["node", "scripts/planpix.mjs", "AhShort", str(work / "p_"), scale, str(pp)], cwd=TOON, env=env, check=False, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")
        m = re.search(r"page\+frames ([\d.]+)s", r.stdout or "")
        page = float(m.group(1)) if m else None      # (the page's own time: waiting for the render lock and the bundle are not a frame's cost)
        for ln in (r.stdout or "").splitlines():
            if ln.startswith(("planpix", "FAILED", "[error]")):
                print(ln, flush=True)
    except OSError:
        pass
    STATS["sec"] += page if page is not None else time.time() - t0
    STATS["frames"] += len(pix)
    STATS["pages"] += 1
    try:
        by = {p.get("f"): p for p in json.loads((work / "p_probe.json").read_text(encoding="utf-8"))}
    except (OSError, ValueError):
        by = {}
    out = []
    for c, (key, slot, sh) in enumerate(chunk):
        imgs = [work / f"p_{2 * c + q}.jpg" for q in (0, 1)]
        if all(i.exists() for i in imgs) and all((2 * c + q) in by for q in (0, 1)):
            probes = [dict(by[2 * c + q], f=fr[c][q], off=fr[c][q] - int(sh["a"])) for q in (0, 1)]      # f = the REAL frame (the gate's own frame numbers: repeated_samples measures the gap between them)
            out.append((imgs, probes))
        else:
            out.append(None)
    return work, out


def render(plan: dict, shots: list, items: list, scale: str = SCALE, slots: int | None = None, deadline: float | None = None, reserve: float = 0.0) -> dict:
    """items: [(slot, candidate shot dict)] -> {position in items: preview or None (could not be drawn: no node / the clock)}; a preview = {"imgs": [Path, Path], "probes": [dict, dict], "frames": [f1, f2]} (the gate's 25 % / 60 % frames in the slot).
    `shots` is the plan as it stands (its neighbours are the candidate's context). Cached by (plan + renderer source, candidate, slot, scale); a chunk that would end after deadline - reserve is not drawn."""
    if not enabled() or not items:
        return {j: None for j in range(len(items))}
    ph = _plan_hash(plan)
    cdir = _cache_dir(ph)
    out: dict = {}
    todo = []
    for j, (slot, sh) in enumerate(items):
        key = _key(ph, slot, sh, scale)
        jp = cdir / f"{key}.json"
        if jp.exists() and all((cdir / f"{key}_{q}.jpg").exists() for q in (0, 1)):
            try:
                d = json.loads(jp.read_text(encoding="utf-8"))
                out[j] = {"imgs": [cdir / f"{key}_{q}.jpg" for q in (0, 1)], "probes": d["probes"], "frames": d["frames"]}
                STATS["cached"] += 1
                continue
            except (OSError, ValueError):
                pass
        todo.append((j, key, slot, sh))
    slots = slots or max(1, int(os.environ.get("RENDER_SLOTS", "1") or 1))
    size = max(6, min(CHUNK, -(-len(todo) // slots))) if todo else CHUNK      # (a page costs ~17 s before its first frame: no pages of 2)
    chunks = [todo[i:i + size] for i in range(0, len(todo), size)]

    def one(ch):
        if deadline is not None and time.time() + PAGE_S + FRAME_S * 2 * len(ch) + reserve > deadline:
            return [None] * len(ch)
        work, got = _run_page(plan, shots, [(k, s, sh) for _j, k, s, sh in ch], scale)
        res = []
        for (_j, key, _s, _sh), g in zip(ch, got):
            if g is None:
                res.append(None)
                continue
            imgs, probes = g
            dst = [cdir / f"{key}_{q}.jpg" for q in (0, 1)]
            for a, b in zip(imgs, dst):
                Path(a).replace(b)
            fr = [p["f"] for p in probes]
            (cdir / f"{key}.json").write_text(json.dumps({"probes": probes, "frames": fr}), encoding="utf-8")
            res.append({"imgs": dst, "probes": probes, "frames": fr})
        shutil.rmtree(work, ignore_errors=True)
        return res

    if chunks:
        with ThreadPoolExecutor(max_workers=max(1, slots)) as ex:
            for ch, res in zip(chunks, ex.map(one, chunks)):
                for (j, *_r), p in zip(ch, res):
                    out[j] = p
    return {j: out.get(j) for j in range(len(items))}


# ---------------------------------------------------------------- the gate's own rules on the previews

def record(i: int, shot: dict, pv: dict) -> dict:
    """a preview as the search's record of a candidate (what BuildGate.repeat / joint_fails read: i, shot, probes, imgs, img, kind)"""
    from . import shot_search as ss
    rec = {"i": i, "shot": shot, "probes": pv["probes"], "imgs": [str(x) for x in pv["imgs"]], "img": str(pv["imgs"][-1])}
    rec["kind"] = ss.BuildGate().kind(shot, pv["probes"])
    return rec


ZONE_PAD = 0.08      # Dec 12 (B18): the preview's background palette is the PLAN's picture, the gate's is the final render's (cards, act time): nintendo229 14 vs 18 and spotify231 9 vs 13 passed the previews and measured 0.74 / 0.71 (> 0.70) at the gate. The plan repair judges same_zone this far under the gate limit (the gate itself is untouched)


def gate_fails(shots: list, pvs: dict, rules: tuple = ("repeated_shot", "same_framing", "same_zone"), zone_pad: float = ZONE_PAD) -> list:
    """the BUILD gate's own checks (quality_gates.check_repeat, check_zone, check_framing's same_framing) on the previews {slot: preview}: the pictures are copied under their REAL frame numbers, the probes are the previews' (shot = the slot)"""
    from . import quality_gates as qg
    from . import repeat_check as rc
    tmp = Path(tempfile.mkdtemp(prefix="pxgate_"))
    try:
        probes = []
        for i in sorted(pvs):
            pv = pvs[i]
            if not pv:
                continue
            for img, p in zip(pv["imgs"], pv["probes"]):
                shutil.copyfile(img, tmp / f"{p['f']}.jpg")
                probes.append(dict(p, shot=i))
        prefix = str(tmp) + os.sep
        out = qg.check_repeat(probes, prefix, shots) + qg.check_zone(probes, prefix, shots, thresh=rc.ZONE_BG - zone_pad) + [f for f in qg.check_framing(probes) if f["rule"] == "same_framing"]
        return [f for f in out if f["rule"] in rules]
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def probe_fails(shots: list, pvs: dict) -> list:
    """Dec 11 (B9) every OTHER probe-based rule of the gate on the previews {slot: preview} (the previews carry the full render probe): quality_gates.check (occlusion, idle, hero size / frame, face_hidden, text_off_screen ...), check_overlays, check_card_sign, check_slab, check_near, check_build (product_generic, face_cut, camera_inside ...),
    check_cards, check_product_pixels, check_colour: the same functions, run on the previews' probes (shot = the slot) and the pictures copied under their real frame numbers. Cloud run 48817928180 (B7): the repair judged only the repeat rules and the swapped-in shots brought occlusion 12, card_over_sign 2, edge_on_slab 1, product_generic 2.
    Per-shot rules only: the repeat rules stay in gate_fails. -> [{rule, shot, frame, detail}]"""
    from . import quality_gates as qg
    tmp = Path(tempfile.mkdtemp(prefix="pxprobe_"))
    try:
        probes = []
        for i in sorted(pvs):
            pv = pvs[i]
            if not pv:
                continue
            for img, p in zip(pv["imgs"], pv["probes"]):
                shutil.copyfile(img, tmp / f"{p['f']}.jpg")
                probes.append(dict(p, shot=i))
        prefix = str(tmp) + os.sep
        out: list = []
        for fn in (lambda: qg.check(probes)["fails"], lambda: qg.check_overlays(probes), lambda: qg.check_card_sign(probes), lambda: qg.check_slab(probes), lambda: qg.check_near(probes),
                   lambda: qg.check_build(probes, shots), lambda: qg.check_cards(probes, shots), lambda: qg.check_product_pixels(probes, prefix), lambda: qg.check_colour(probes, prefix, shots)):
            try:
                out += list(fn())
            except Exception:  # noqa: BLE001  (a rule that cannot read a preview judges nothing: never a reason to drop the repair)
                continue
        return out
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def pair_table(shots: list, pvs: dict, upto_ssim: float = 0.2) -> list:
    """every pair the gate compares, with its measures: [{"i", "j", "ssim" (previous 2 shots), "frame" (head-box distance in the gate's units, <= 1.0 fails; previous 3 hero shots), "zone" (background palette, previous 4 hero shots of one size / facing)}]
    (only pairs with some measure near its limit are kept: ssim > upto_ssim, frame < 2.0, zone > 0.5)"""
    from . import quality_gates as qg
    from . import repeat_check as rc
    from . import shot_search as ss
    gate = ss.BuildGate()
    recs = {i: record(i, shots[i], pvs[i]) for i in sorted(pvs) if pvs.get(i)}
    rows = []
    for i in sorted(recs):
        for j in sorted(recs):
            if not (i - 4 <= j < i):
                continue
            row = {"i": i, "j": j}
            a, b = recs[i], recs[j]
            if i - j <= rc.LOOKBACK:
                ia, _z = gate._items([a])
                ib, _z = gate._items([b])
                ga, gb = rc._gray(ia[0][1], ia[0][2]), rc._gray(ib[0][1], ib[0][2])
                row["ssim"] = round(rc.ssim(ga[0], gb[0], ~(ga[1] | gb[1])), 3)
            if a["kind"] == "mid" and b["kind"] == "mid":
                ha = qg.shot_heads([dict(p, shot=0) for p in a["probes"]]).get(0)
                hb = qg.shot_heads([dict(p, shot=0) for p in b["probes"]]).get(0)
                if ha and hb:
                    row["frame"] = round(qg.framing_distance(ha, hb), 3)
                _s, za = gate._items([a])
                _s, zb = gate._items([b])
                if za and zb:
                    pa, pb = rc._palette(za[0][1], za[0][2]), rc._palette(zb[0][1], zb[0][2])
                    import numpy as np
                    row["zone"] = round(float(np.minimum(pa, pb).sum()), 3)
                    row["dr"] = round(abs(za[0][3] - zb[0][3]) / max(za[0][3], zb[0][3], 1e-6), 3)
                    row["dang"] = None if za[0][4] is None or zb[0][4] is None else round(abs(za[0][4] - zb[0][4]), 1)
            if row.get("ssim", 0) > upto_ssim or row.get("frame", 9) < 2.0 or row.get("zone", 0) > 0.5:
                rows.append(row)
    return rows


def check(plan: dict, shots: list, scale: str = SCALE, **kw) -> dict:
    """the PLAN CHECK: draw both gate frames of every shot in its slot (one page per chunk) and run the gate's repeat rules on them.
    -> {"px_pairs": [...], "fails": [the gate's repeated_shot / same_framing / same_zone fails], "frames", "of", "seconds", "per_frame", "pv": {slot: preview}}; "skipped" when fewer than 2 shots could be drawn"""
    t0 = time.time()
    got = render(plan, shots, [(i, sh) for i, sh in enumerate(shots)], scale, **kw)
    pvs = {i: p for i, p in got.items() if p}
    rep: dict = {"frames": len(pvs), "of": len(shots), "seconds": round(time.time() - t0, 1), "per_frame": round(per_frame(), 2), "scale": scale, "pv": pvs}
    if len(pvs) < 2:
        rep.update(skipped="no previews", px_pairs=[], fails=[])
        return rep
    rep["fails"] = gate_fails(shots, pvs)
    rep["px_pairs"] = pair_table(shots, pvs)
    return rep


def heads_of(pvs: dict) -> dict:
    """{slot: (cx, cy, r)}: the head box the preview MEASURED (what the planner's variants rank the next shots' lenses against)"""
    from . import quality_gates as qg
    out = {}
    for i, pv in pvs.items():
        if pv:
            h = qg.shot_heads([dict(p, shot=i) for p in pv["probes"]]).get(i)
            if h:
                out[i] = h
    return out


__all__ = ["enabled", "render", "record", "gate_fails", "probe_fails", "pair_table", "check", "heads_of", "gate_frames"]
