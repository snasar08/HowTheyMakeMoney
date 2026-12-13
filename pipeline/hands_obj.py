"""Dec 10 plan-time OBJECT table of the HANDS inserts (hands2b / hands3b: most remaining fails were repeated_shot from the gate's "same object" rule, plus forearm_long).

The gate (repeat_check.repeated_objects) says two inserts of the same act kind show the SAME object when the probe's world box of the step object has the same height (within OBJ_HEIGHT_TOL = 5%) and nearly the same width (OBJ_WIDTH_TOL = 25%).
A planner that cannot SEE that size can only guess, so (like hands_look for the palette) the real renderer measures it:

    python -m pipeline.hands_obj calibrate <props.json> [--max-seconds 540]   one still per (act, hand step, package, target vessel) cell, probe on (resumable, cached in <tmp>/hands_obj/)
    python -m pipeline.hands_obj learn <props.json> <probe.json>               add the facts of any gate run (every run_loop does it): object size per cell, forearm ratio per (camera, act, step)

Stored in hands_obj.json: {"obj": {"pour|tilt|carton|mug": {"h": 0.31, "w": 0.4, "n": 3}, ...}, "fore": {"acthIz|serve|stir|": {"max": 2.57, "n": 2}, ...}}.
The planner (hands.ah_hands) asks `sig()` for every candidate (step, package, target) of an insert and keeps a margin (PRED_H / PRED_W) around the gate's tolerances: an insert that every hand step of its line would show as an object an earlier insert already showed
becomes a result shot (hero at the counter doing the act) instead. `fore_bad()` keeps a camera that measured a forearm longer than the gate allows for the same (act, step) out of the pool.
"""
from __future__ import annotations

import json
import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TABLE = Path(__file__).with_name("hands_obj.json")
PRED_H, PRED_W = 0.09, 0.35          # the planner's clash margin (gate: 5% height AND 25% width)
FORE_LIMIT = 1.5                     # the gate allows 1.6 (quality_gates.FOREARM_MAX)
POUR_PKGS = ("kettle", "jug", "carton", "pitcher", "lemon", "honey", "syrup", "tin", "bottle")
TARGETS = ("mug", "tumbler", "pitcher")
CAL_VIEW = "acthIf"


def load() -> dict:
    try:
        return json.loads(TABLE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def save(tab: dict) -> None:
    TABLE.write_text(json.dumps(tab, separators=(",", ":"), sort_keys=True), encoding="utf-8")


def cell_key(kind: str, sub: str = "", pkg: str = "", target: str = "") -> str:
    """The object a hand step shows: a pour 'cup' insert shows only the target vessel, a 'jug' insert only the package; every other step its own thing."""
    kind = kind.replace("hand_", "").replace("_mid", "")
    if kind == "pour":
        sub = sub or "tilt"
        return "|".join(("pour", sub, "*" if sub == "cup" else pkg, "*" if sub == "jug" else target))
    if kind == "serve":      # Dec 11: the vessel (glass / mug / cup on a saucer) is the object; the table used to average the three
        return "|".join(("serve", sub, "", target))
    return "|".join((kind, sub, "", ""))


def key_of_arg(kind: str, arg: dict) -> str:
    k = kind.replace("hand_", "").replace("_mid", "")
    return cell_key(kind, str(arg.get("sub") or ""), str(arg.get("pkg") or ""), str(arg.get("vessel") or "") if k == "serve" else str(arg.get("target") or ""))


_CACHE: dict = {}


def _tab() -> dict:
    if "t" not in _CACHE:
        _CACHE["t"] = load()
    return _CACHE["t"]


def reload() -> None:
    _CACHE.clear()


SAME_AS_HOLD = ("lift", "sip", "wrap", "hold")      # Dec 11 (cocoa230: serve lift / hold / wrap on a mug all measured 0.150 m, the planner knew only hold): a serve step with no extra part (spoon, straw, tea bag) shows the vessel alone, so an unmeasured one is the vessel's hold cell


class _Sig(tuple):
    """(height, width) with .n = how many renders the table's cell averages (H33)"""

    def __new__(cls, hw, n):
        o = super().__new__(cls, hw)
        o.n = n
        return o


LOW_N, LOW_MARGIN = 5, 2.0      # H33 (cold262 H29-H32: inserts 10 vs 6 and 14 vs 8 measured 5% / 3% apart in height while the table said 14% / 10% apart): a cell averaged over fewer than LOW_N renders is not trusted to 9% - its margins double (a camera moves a measured height by ~10%)


def sig(kind: str, sub: str = "", pkg: str = "", target: str = "") -> tuple | None:
    """(height, width) in metres of the object this insert shows, or None when never measured."""
    tab = _tab().get("obj") or {}
    e = tab.get(cell_key(kind, sub, pkg, target))
    if not e and kind.replace("hand_", "").replace("_mid", "") == "serve" and sub in SAME_AS_HOLD:
        e = tab.get(cell_key(kind, "hold", pkg, target))
    return _Sig((float(e["h"]), float(e["w"])), int(e.get("n") or 1)) if e else None


def clash(a: tuple | None, b: tuple | None) -> bool:
    """predicted 'same object' (the gate's rule with a margin); unknown sizes never clash"""
    if not a or not b:
        return False
    m = LOW_MARGIN if min(getattr(a, "n", LOW_N), getattr(b, "n", LOW_N)) < LOW_N else 1.0
    return abs(a[0] - b[0]) / max(a[0], b[0], 1e-6) <= PRED_H * m and abs(a[1] - b[1]) / max(a[1], b[1], 1e-6) <= PRED_W * m


def fore_key(view: str, kind: str, sub: str = "", pkg: str = "") -> str:
    return "|".join((view, kind.replace("hand_", "").replace("_mid", ""), sub, pkg if kind.replace("hand_", "").replace("_mid", "") == "pour" else ""))


def fore_bad(view: str, kind: str, sub: str = "", pkg: str = "") -> bool:
    """a measured forearm ratio for this (camera, act, step, package) above FORE_LIMIT: the gate's forearm_long (<= 1.6) would fail with a margin"""
    e = (_tab().get("fore") or {}).get(fore_key(view, kind, sub, pkg))
    return bool(e) and float(e["max"]) > FORE_LIMIT


HEAD_LIMIT = 0.07                    # the gate allows 10% (quality_gates.HEAD_OVER_MAX)


def head_key(view: str, hs: int, kind: str) -> str:
    return f"{view}|{int(hs)}|" + kind.replace("hand_", "").replace("_mid", "")


def head_bad(view: str, hs: int, kind: str) -> bool:
    """a mid camera whose measured picture had his head covering more of this act's work than the gate allows (work_hidden): never planned again for this (camera, side, act)"""
    e = (_tab().get("head") or {}).get(head_key(view, hs, kind))
    return bool(e) and float(e["max"]) > HEAD_LIMIT


OBJ_PULL = 1                         # Dec 11 (cocoa230: serve|lift|mug read 0.18 m from the calibration, the gate measured 0.150 = the hold / wrap cells, so three serve inserts clashed and the planner predicted none): what the GATE measured pulls the running median with the weight of at most this many old samples (1) (calibration data fills a cell, a real gate run corrects it)


def occ_key(view: str, spot: str) -> str:
    return f"{view}|{spot}"


def occ_bad(view: str, spot: str) -> bool:
    """Dec 11 (cocoa230 shot 12: three scenery boxes between the lens and the work, obj_occluded): a mid camera + work place the renderer measured with something in front of the step object is never planned again"""
    e = (_tab().get("occ") or {}).get(occ_key(view, spot))
    return bool(e) and int(e.get("n") or 0) > 0


NEAR_LIMIT = 0.02                    # the gate's NEAR_SHARE_MAX (quality_gates.check_near)


def near_bad(view: str, spot: str) -> bool:
    """Dec 11 (tea228 shot 6, cocoa230 shot 6: a scenery box 1.0 / 1.2 m from the lens covering 2-3% of an insert, near_intrusion): an insert camera + work place whose measured picture had a foreign thing near the lens (share > the gate's 2%) is never planned again"""
    e = (_tab().get("near") or {}).get(occ_key(view, spot))
    return bool(e) and float(e["max"]) > NEAR_LIMIT


def learn(probes: list, shots: list) -> int:
    """add the facts of one render (probe.json + the plan's shots) to the table; returns the number of samples"""
    tab = load()
    obj, fore, head, occ = tab.setdefault("obj", {}), tab.setdefault("fore", {}), tab.setdefault("head", {}), tab.setdefault("occ", {})
    near = tab.setdefault("near", {})
    n = 0
    samples: dict = {}
    for p in probes:
        sh = p.get("shot")
        if not p.get("hands") or not isinstance(sh, int) or not 0 <= sh < len(shots):
            continue
        a = shots[sh].get("act") or {}
        kind, arg = str(a.get("kind") or ""), a.get("arg") or {}
        if kind.startswith("hand_") and kind.endswith("_mid") and not p.get("rig") and arg.get("hs") is not None and (p.get("obj") or {}).get("headOver") is not None:
            samples.setdefault(("h", head_key(str(shots[sh].get("view") or ""), int(arg["hs"]), kind)), []).append(float((p.get("obj") or {})["headOver"]))
            if arg.get("spot") and arg.get("view"):      # the occluders of the step object (probe.obj.occ): the camera + place that showed scenery in front of the work
                samples.setdefault(("c", occ_key(str(arg["view"]), str(arg["spot"]))), []).append(1.0 if (p.get("obj") or {}).get("occ") else 0.0)
                if (p.get("near") or {}).get("share") is not None:      # Dec 11 (H11, lemonade229 shot 8: a store box 0.89 m from a mid lens, 12%): a mid camera + place that showed a foreign thing near the lens (near_intrusion) is never planned again (spot_ok), like an insert's
                    samples.setdefault(("n", occ_key(str(arg["view"]), str(arg["spot"]))), []).append(float(p["near"]["share"]))
            continue
        if not p.get("rig") or kind.endswith("_mid") or not kind.startswith("hand_"):
            continue
        o = p.get("obj") or {}
        base = kind.replace("hand_", "")
        if base == "pour" and not arg.get("pkg"):
            continue                                      # a pour planned before the packages existed: its box is not any package's
        ws = o.get("wsize")
        if ws and len(ws) == 3 and ws[1]:
            samples.setdefault(("o", key_of_arg(kind, arg)), []).append((float(ws[1]), max(float(ws[0]), float(ws[2]))))
        if arg.get("spot") and arg.get("view") and (p.get("near") or {}).get("share") is not None:      # the foreign-near share of this insert camera + place
            samples.setdefault(("n", occ_key(str(arg["view"]), str(arg["spot"]))), []).append(float(p["near"]["share"]))
        if o.get("fore") is not None and p.get("view_ok", True):
            samples.setdefault(("f", fore_key(str(shots[sh].get("view") or arg.get("view") or ""), kind, str(arg.get("sub") or ""), str(arg.get("pkg") or ""))), []).append(float(o["fore"]))
    for (what, key), vals in samples.items():
        n += len(vals)
        if what == "o":
            h, w = statistics.median(v[0] for v in vals), statistics.median(v[1] for v in vals)
            old = obj.get(key)
            if old:                                       # keep a running median: new data pulls, never replaces
                k = min(old["n"], OBJ_PULL)
                h, w = (old["h"] * k + h * len(vals)) / (k + len(vals)), (old["w"] * k + w * len(vals)) / (k + len(vals))
            obj[key] = {"h": round(h, 4), "w": round(w, 4), "n": (old["n"] if old else 0) + len(vals)}
        elif what == "n":
            old = near.get(key)
            near[key] = {"max": round(max(([float(old["max"])] if old else []) + vals), 3), "n": (old["n"] if old else 0) + len(vals)}
        elif what == "c":
            old = occ.get(key)
            occ[key] = {"n": (int(old["n"]) if old else 0) + int(sum(vals)), "seen": (int(old["seen"]) if old else 0) + len(vals)}
        elif what == "h":
            old = head.get(key)
            head[key] = {"max": round(max(([float(old["max"])] if old else []) + vals), 3), "n": (old["n"] if old else 0) + len(vals)}
        else:
            old = fore.get(key)
            fore[key] = {"max": round(max(([float(old["max"])] if old else []) + vals), 2), "n": (old["n"] if old else 0) + len(vals)}
    if n:
        save(tab)
        reload()
    return n


def learn_files(props_path: str, probe_path: str) -> int:
    props = json.loads(Path(props_path).read_text(encoding="utf-8"))
    probes = json.loads(Path(probe_path).read_text(encoding="utf-8"))
    return learn(probes, props["ah"]["shots"])


def cells() -> list:
    """(act kind, hand step, package, target) cells to measure: every package x target for a 'tilt', the target alone for 'cup', the package alone for 'jug', then the other acts' steps"""
    out = []
    for t in TARGETS:
        out.append(("pour", "cup", "kettle", t))
        for p in POUR_PKGS:
            out.append(("pour", "tilt", p, t))
    for p in POUR_PKGS:
        out.append(("pour", "jug", p, "mug"))
    out += [("serve", s, "", v) for v in ("glass", "mug", "cup") for s in ("lift", "stir", "dunk", "sip", "hold", "straw", "wrap") if not (v != "cup" and s == "dunk") and not (s == "straw" and v != "glass") and not (s == "wrap" and v == "glass")] + [("open", s, "", "") for s in ("lid", "bag")] + [("write", s, "", "") for s in ("write", "time")]
    return out


def _shot(base: dict, i: int, c: tuple, th: dict) -> dict:
    import copy
    from . import facemap, hands
    s = copy.deepcopy(base)
    n = 45
    s["a"], s["n"] = i * 60, n
    kind, sub, pkg, tgt = c
    a = s["act"]
    a["kind"] = "hand_" + kind
    a["off"] = hands.INS_OFF.get(kind, 0)
    a["at"] = list(hands.SPOT_AT["table"])
    ks, _d, _ok = hands.insert_setup(CAL_VIEW, kind)
    arg = a["arg"]
    obj = {"pour": pkg or "milk", "serve": "cup of tea", "open": "box", "write": "note"}[kind]
    arg.update(view=CAL_VIEW, cam=[list(p) for p in facemap.VIEWS[CAL_VIEW]], spot="table", surf="mat", lay=1, ks=ks, sub=sub, obj=hands.CAL_OBJ.get(pkg, obj) if kind == "pour" else obj, step=kind, dur=n / 30, t0=float(a["off"]), yaw=0.0, var=0, line="", **({"pkg": pkg, "target": tgt} if kind == "pour" else {}))
    if kind == "pour":
        arg["liquid"] = hands.liquid_of(arg["obj"])
        arg.pop("vessel", None)
    if kind == "serve":
        arg["vessel"] = tgt
    arg.pop("bg", None)
    s["view"] = CAL_VIEW
    s["sent"] = i
    return s


def calibrate(props_path: str, max_seconds: float = 540.0) -> int:
    """render the missing cells (resumable) and learn their sizes. Returns the number of cells still missing."""
    import os
    import subprocess
    import tempfile
    props = json.loads(Path(props_path).read_text(encoding="utf-8"))
    th = props["plan"].get("hands") or {}
    shots = props["ah"]["shots"]
    base = next(s for s in shots if str(s["act"]["kind"]).startswith("hand_") and not str(s["act"]["kind"]).endswith("_mid") and (s["act"].get("arg") or {}).get("surf"))
    work = Path(tempfile.gettempdir()) / "hands_obj"
    work.mkdir(parents=True, exist_ok=True)
    have = {k for k in (load().get("obj") or {})}
    allc = cells()
    todo = [c for c in allc if cell_key(c[0], c[1], c[2], c[3]) not in have]
    t0 = time.time()
    env = {**os.environ, "GL": os.environ.get("GL", "angle")}
    while todo and time.time() - t0 < max_seconds:
        chunk, todo = todo[:16], todo[16:]
        cs = [_shot(base, i, c, th) for i, c in enumerate(chunk)]
        pp = work / "props.json"
        pp.write_text(json.dumps({"plan": props["plan"], "ah": {"shots": cs}}), encoding="utf-8")
        frames = [x["a"] + int(x["n"] * 0.6) for x in cs]
        pre = str(work / "r_")
        cmd = ["deno", "run", "-A", "scripts/stills.mjs", "AhShort", pre, ",".join(map(str, frames)), "0.2", str(pp)]
        subprocess.run(cmd, cwd=ROOT / "toon", env=env, check=False)
        probes = json.loads(Path(pre + "probe.json").read_text(encoding="utf-8")) if Path(pre + "probe.json").exists() else []
        learn(probes, cs)
    reload()
    miss = [c for c in allc if cell_key(c[0], c[1], c[2], c[3]) not in (load().get("obj") or {})]
    print(f"[hands_obj] {len(allc) - len(miss)}/{len(allc)} cells", flush=True)
    return len(miss)


if __name__ == "__main__":
    if len(sys.argv) >= 3 and sys.argv[1] == "calibrate":
        ms = float(sys.argv[sys.argv.index("--max-seconds") + 1]) if "--max-seconds" in sys.argv else 540.0
        sys.exit(1 if calibrate(sys.argv[2], ms) else 0)
    if len(sys.argv) >= 4 and sys.argv[1] == "learn":
        print(learn_files(sys.argv[2], sys.argv[3]), "samples")
        sys.exit(0)
    print(__doc__)
