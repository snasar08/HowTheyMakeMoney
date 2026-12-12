"""Dec 10 plan-time camera distance for a product INSERT (Nintendo tt54: 6 of 6 inserts failed object_cut / product_small, the compositions' distances were guesses with a narrow window between "cut by the frame edge" and "under 15%").

What decides the window is the product's REAL box in the frame for one (product, composition): its size, where the two sleeved forearms push it (rig.set), how it moves in its use stroke. Re-deriving the hands' reach in Python
would drift from insertrig.ts, so the real renderer measures it once (`python -m pipeline.insert_fit calibrate`: one insert shot per (product, composition) at a FAR camera where nothing is cut, 3 probe frames across the shot
= the act's motion range, the push-in included) and stores the tight visible box + visible share (the numbers the gate reads) in insert_fit.json. The planner then does plain geometry with them:
the camera distance is a factor k of the product's base distance, the product's box in the frame scales with 1/k, its visible share with 1/k^2 (9:16 frame, centred look-at, FOV fixed by the act: only the distance moves), so
    cut:    max |box| * k0 / k <= CUT_LIM      (gate: 0.97)   -> k >= lo
    small:  vis * (k0 / k)^2   >= SMALL_LIM    (gate: 0.15)   -> k <= hi
over the gate's two frames (the late frame only has to stay inside the frame). A composition whose window is narrower than MIN_RATIO (or whose sleeve covers the product, or whose forearm is too long) is excluded from that product's slot list; k = the geometric middle of the window.
`next_insert_comp` (toon.py) only ever offers the compositions that fit; the autofix still bisects inside the window when a render disagrees."""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TABLE = Path(__file__).with_name("insert_fit.json")
SRC = ("toon/src/videos/afterhour/insertrig.ts", "toon/src/videos/afterhour/products.ts")      # what the table was measured on: a change to either makes the table stale (tests/test_insert_fit.py)
COMPS = ("two_hands", "side34", "shelf", "shoulder", "overhead")
KINDS = ("prod_deck", "prod_console", "prod_handheld", "prod_tablet", "prod_cartridge", "prod_fleet", "prod_car", "prod_phone", "prod_shoe", "tv")
CUT_LIM = 0.955      # the gate fails at 0.97 (quality_gates object_cut): 4 points of air for the model's error (perspective: the product's near face grows a little faster than 1 / k) and the cloud's software-GL difference
SMALL_LIM = 0.155    # the gate fails under 0.15 (MIN_PINS): 10% margin in area
LATE_LIM = 1.0       # the late frame (90%) is not a gate frame: the product must still be inside the frame there (not cut off), not 4 points inside it
LEARNED_RATIO = 1.03      # (see window(): the narrowest window a cloud-corrected combo may keep)
MIN_RATIO = 1.05     # a window narrower than hi / lo = this is not "the middle with margin": the composition is left out
SLEEVE_MAX = 0.08    # gate 0.10
FLAT_MAX = 0.42      # the gate (product_generic) fails above 0.50 of one flat colour in the product's box: a composition whose measured share in a gate frame is above this reads as a blank face and is left out
ARM_MAX = 0.42       # gate 0.45
K_MIN, K_MAX = 0.25, 2.0
PROBE_AT = (0.25, 0.6, 0.9)      # the two gate frames of a shot (the gate's "auto" frames) + one late frame (the act's motion range: the use stroke and the push-in are at their furthest)
GATE_FRAMES = 2      # the first two of PROBE_AT are the gate's


def source_hash() -> str:
    h = hashlib.sha256()
    for p in SRC:
        h.update((ROOT / p).read_bytes().replace(b"\r\n", b"\n"))
    return h.hexdigest()[:16]


def product_key(shot: dict) -> str:
    """what the insert shows: the TV for a game line, else the newest product piece of the room (Ah.tsx picks it the same way)"""
    if (shot.get("act") or {}).get("kind") == "play_game":
        return "tv"
    names = [q.get("name") for q in (shot.get("build") or {}).get("pieces", []) if str(q.get("name")) in KINDS]
    return names[-1] if names else "prod_console"


def load() -> dict:
    try:
        return json.loads(TABLE.read_text(encoding="utf-8"))
    except Exception:
        return {"src": "", "combos": {}}


def window(key: str, comp: str, table: dict | None = None, strict: bool = True) -> tuple[float, float] | None:
    """(lo, hi) of the camera factor k that keeps the product inside the frame and >= 15% of it, None when this composition does not fit this product (or was never measured).
    strict=False keeps a window that is narrower than MIN_RATIO or closed (hi < lo): the planner's last resort for a product no composition fits (the gate will say which of the two rules it breaks)"""
    t = table if table is not None else load()
    c = (t.get("combos") or {}).get(f"{key}|{comp}")
    if not c or not c.get("frames"):
        return None
    fr = c["frames"]
    g = fr[:GATE_FRAMES]
    if any(float(f["vis"]) <= 0 for f in g) or max(float(f.get("sleeve") or 0) for f in g) > SLEEVE_MAX or max(float(f.get("arm") or 0) for f in fr) > ARM_MAX:
        return None
    if strict and max((float(f.get("flat") or 0) for f in g), default=0.0) > FLAT_MAX:      # Dec 10 (Nintendo cloud: the deck in side34 = 52% one flat colour): measured per product x composition (python -m pipeline.insert_fit flat)
        return None
    lo, hi = estimate(c)
    if strict and (hi / lo < (LEARNED_RATIO if c.get("learned") else MIN_RATIO) or lo > K_MAX or hi < K_MIN):      # Dec 11: a combo whose window was corrected by a CLOUD measurement at its real gate frames ("learned") needs less air: the numbers are the truth, not a model
        return None
    return max(lo, K_MIN), min(hi, K_MAX) if hi >= lo else max(lo, K_MIN)


def fitting(key: str, table: dict | None = None) -> list[str]:
    """the compositions that fit this product, the widest window first"""
    t = table if table is not None else load()
    ws = [(w[1] / w[0], c) for c in COMPS if (w := window(key, c, t))]
    return [c for _r, c in sorted(ws, reverse=True)]


def best_effort(key: str, table: dict | None = None) -> list[str]:
    """no composition fits this product: every measured one with a usable sleeve / forearm, the widest (least closed) window first"""
    t = table if table is not None else load()
    ws = []
    for c in COMPS:
        cc = (t.get("combos") or {}).get(f"{key}|{c}")
        w = window(key, c, t, strict=False)
        if w and cc:
            lo, hi = estimate(cc)
            ws.append((hi / lo, c))
    return [c for _r, c in sorted(ws, reverse=True)]


def k_for(key: str, comp: str, table: dict | None = None) -> float | None:
    """the geometric middle of the window (equal margin to 'cut' and to 'small'); a closed one (last resort) its middle too"""
    t = table if table is not None else load()
    cc = (t.get("combos") or {}).get(f"{key}|{comp}")
    if not cc or not cc.get("frames"):
        return None
    lo, hi = estimate(cc)
    if window(key, comp, t, strict=False) is None:
        return None
    return round(max(K_MIN, min(K_MAX, (lo * hi) ** 0.5)), 3)


def missing_keys(shots: list) -> dict:
    """what is not measured for the INSERT products of these shots: {"stale": the table was measured on another insertrig.ts / products.ts (every kind must be measured again),
    "unmeasured": product keys with no composition, "noflat": product keys with a composition lacking the flat share} (pipeline/calibrate_auto.py measures them)"""
    t = load()
    keys = list(dict.fromkeys(product_key(s) for s in shots if (s.get("act") or {}).get("pins") and s.get("build")))
    out: dict = {"stale": bool(keys) and t.get("src") != source_hash(), "unmeasured": [], "noflat": []}
    for k in keys:
        fr = [c for c in COMPS if (t.get("combos") or {}).get(f"{k}|{c}", {}).get("frames")]
        if not fr:
            out["unmeasured"].append(k)
        elif any(not all("flat" in f for f in t["combos"][f"{k}|{c}"]["frames"][:GATE_FRAMES]) for c in fr):
            out["noflat"].append(k)
    return out


def missing(shots: list) -> list[str]:
    """Dec 10: every product an INSERT shot of this reel shows must have a measured window (and a measured flat share) in insert_fit.json, and the table must be measured on the current insertrig.ts / products.ts. plan_check --strict and the gate rule `uncalibrated` fail otherwise"""
    m = missing_keys(shots)
    out = []
    if m["stale"]:
        out.append("insert_fit.json was measured on another insertrig.ts / products.ts: run `python -m pipeline.insert_fit calibrate` and `python -m pipeline.insert_fit flat` (the cloud gate job and `plan_check --calibrate` do it automatically: pipeline/calibrate_auto.py)")
    for k in m["unmeasured"]:
        out.append(f"product {k}: no measured insert compositions in insert_fit.json: add it to insert_fit.KINDS and run `python -m pipeline.insert_fit calibrate` + `flat` (automatic in the cloud gate job: pipeline/calibrate_auto.py)")
    for k in m["noflat"]:
        out.append(f"product {k}: insert_fit.json has no flat-colour share for it: run `python -m pipeline.insert_fit flat`")
    return out


def apply(shot: dict, comp: str) -> dict:
    """the act of an insert shot with composition `comp` and the planned distance k (no stale gate bounds); the unmeasured case keeps the old default distance"""
    act = {x: v for x, v in (shot.get("act") or {}).items() if x not in ("pinsK", "pinsLo", "pinsHi")}
    act["comp"] = comp
    k = k_for(product_key(shot), comp)
    if k is not None:
        act["pinsK"] = k
    return act


# ---------------------------------------------------------------------------------------------------------------------------------------------------------------- calibration (renders)

def _template(shots: list, tv: bool) -> dict:
    import copy
    s = next(q for q in shots if (q.get("act") or {}).get("pins") and ((q["act"].get("kind") == "play_game") == tv))
    t = copy.deepcopy(s)
    t.pop("pops", None); t.pop("hit", None)
    t["things"] = []
    return t


def estimate(c: dict) -> tuple[float, float]:
    """(lo, hi) of one measured combo without the exclusion tests (pass 1 of the calibration: where to look closely)"""
    k0, fr = float(c["k0"]), c["frames"]
    lo = max([k0 * float(f["m"]) / CUT_LIM for f in fr[:GATE_FRAMES]] + [k0 * float(f["m"]) / LATE_LIM for f in fr[GATE_FRAMES:]])
    hi = min(k0 * (max(float(f["vis"]), 1e-4) / SMALL_LIM) ** 0.5 for f in fr[:GATE_FRAMES])
    return lo, hi


def refine_ks(min_ratio: float = 0.9, only: tuple | None = None) -> dict:
    """pass 2: every measured combo whose pass-1 window is nearly open is measured AGAIN at its own middle k (the 1 / k scaling then only has to carry a few percent, not a factor of two)"""
    t = load()
    out = {}
    for key, c in (t.get("combos") or {}).items():
        if not c.get("frames") or (only is not None and key.split("|")[0] not in only):
            continue
        lo, hi = estimate(c)
        if hi / lo >= min_ratio:
            out[key] = round(max(K_MIN, min(K_MAX, (lo * hi) ** 0.5)), 3)
    return out


def calibrate(kinds=KINDS, comps=COMPS, k0: float = 1.3, props_dir: str = "insert_fit_out", ks: dict | None = None) -> dict:
    """render one insert shot per (product, composition) at camera factor k0 (or its own k in `ks`: pass 2, only those combos) and merge the measured boxes into insert_fit.json"""
    import copy
    from . import quality_gates as qg, toon
    d = json.loads((ROOT / "content" / "scripts" / "229-build-nintendo.json").read_text(encoding="utf-8"))
    plan = toon.make_plan(d)
    base = toon.ah_shots(plan)
    out = Path(props_dir)
    out.mkdir(parents=True, exist_ok=True)
    table = load()
    if table.get("src") != source_hash():
        table = {"src": source_hash(), "fov": 44, "aspect": "9:16", "combos": {}}
    shots, meta, a = [], [], 0
    for key in kinds:
        for comp in comps:
            if ks is not None and f"{key}|{comp}" not in ks:
                continue
            kk = float((ks or {}).get(f"{key}|{comp}", k0))
            t = _template(base, key == "tv")
            if key != "tv":
                pcs = t["build"]["pieces"]
                pcs[-1] = {**pcs[-1], "name": key}
            t["a"], t["n"] = a, 44
            t["act"] = {"kind": "play_game" if key == "tv" else "show_product", "pins": 1, "comp": comp, "pinsK": kk}
            t.pop("cam", None); t.pop("insert", None)
            shots.append(t); meta.append((key, comp, a, kk)); a += 44
    pj = out / "calib.json"
    pj.write_text(json.dumps({"plan": plan, "ah": {"shots": shots}}), encoding="utf-8")
    frames = ",".join(str(m[2] + int(44 * f)) for m in meta for f in PROBE_AT)
    prefix = str(out.resolve()) + "/c_"
    v = qg.run_loop(str(pj.resolve()), prefix, frames, rounds=1)
    probes = qg.load(f"{prefix}probe.json")
    by: dict = {}
    for p in probes:
        by.setdefault(p["shot"], []).append(p)
    for i, (key, comp, _a, kk) in enumerate(meta):
        fr = []
        for p in by.get(i, []):
            pr = p.get("product") or {}
            box = pr.get("vbox") or pr.get("box")
            if not box:
                continue
            fr.append({"m": round(max(abs(x) for x in box), 3), "vis": round(float(pr["vis"] if pr.get("vis") is not None else pr.get("area", 0)), 4), "sleeve": round(float(pr.get("sleeve") or 0), 3), "arm": round(float(pr.get("arm") or 0), 3)})
        table["combos"][f"{key}|{comp}"] = {"k0": kk, "frames": fr}
        print(f"[insert_fit] {key:14s} {comp:9s} frames {fr}  window {window(key, comp, table)}", flush=True)
    TABLE.write_text(json.dumps(table, indent=1), encoding="utf-8")
    return table


def calibrate_flat(kinds=KINDS, comps=COMPS, props_dir: str = "insert_fit_out") -> dict:      # (kinds: only those products are measured; the other numbers stay)
    """the flat-colour share (the gate's product_generic measure, quality_gates.flat_share) of every product x composition: one render each at the combo's PLANNED distance (the middle of its window, k0 when it has none), the two gate frames;
    merged into insert_fit.json as `flat` on those two frames (the other numbers stay)"""
    from . import quality_gates as qg, toon
    d = json.loads((ROOT / "content" / "scripts" / "229-build-nintendo.json").read_text(encoding="utf-8"))
    plan = toon.make_plan(d)
    base = toon.ah_shots(plan)
    out = Path(props_dir)
    out.mkdir(parents=True, exist_ok=True)
    table = load()
    shots, meta, a = [], [], 0
    for key in kinds:
        for comp in comps:
            cc = (table.get("combos") or {}).get(f"{key}|{comp}")
            if not cc or not cc.get("frames"):
                continue
            kk = k_for(key, comp, table) or float(cc["k0"])
            t = _template(base, key == "tv")
            if key != "tv":
                pcs = t["build"]["pieces"]
                pcs[-1] = {**pcs[-1], "name": key}
            t["a"], t["n"] = a, 44
            t["act"] = {"kind": "play_game" if key == "tv" else "show_product", "pins": 1, "comp": comp, "pinsK": kk}
            t.pop("cam", None); t.pop("insert", None)
            shots.append(t); meta.append((key, comp, a)); a += 44
    pj = out / "flat.json"
    pj.write_text(json.dumps({"plan": plan, "ah": {"shots": shots}}), encoding="utf-8")
    frames = ",".join(str(m[2] + int(44 * f)) for m in meta for f in PROBE_AT[:GATE_FRAMES])
    prefix = str(out.resolve()) + "/f_"
    qg.run_loop(str(pj.resolve()), prefix, frames, rounds=1)
    probes = qg.load(f"{prefix}probe.json")
    by: dict = {}
    for p in probes:
        by.setdefault(p["shot"], []).append(p)
    for i, (key, comp, _a) in enumerate(meta):
        fr = table["combos"][f"{key}|{comp}"]["frames"]
        ps = sorted(by.get(i, []), key=lambda q: q.get("f", 0))
        for n, p in enumerate(ps[:GATE_FRAMES]):
            box = (p.get("product") or {}).get("box")
            sh = qg.flat_share(f"{prefix}{p.get('f')}.jpg", box) if box else None
            if sh is not None and n < len(fr):
                fr[n]["flat"] = round(sh, 3)
        print(f"[insert_fit] {key:14s} {comp:9s} flat {[f.get('flat') for f in fr[:GATE_FRAMES]]}  window {window(key, comp, table)}", flush=True)
    TABLE.write_text(json.dumps(table, indent=1), encoding="utf-8")
    return table


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "flat":
        calibrate_flat()
    elif len(sys.argv) > 1 and sys.argv[1] == "calibrate":
        ks = tuple(sys.argv[2].split(",")) if len(sys.argv) > 2 else KINDS
        calibrate(ks)
    elif len(sys.argv) > 1 and sys.argv[1] == "refine":
        calibrate(KINDS, COMPS, ks=refine_ks())
    else:
        t = load()
        for k in KINDS:
            print(k, {c: (lambda w: (round(w[0], 2), round(w[1], 2)) if w else None)(window(k, c, t)) for c in COMPS})
