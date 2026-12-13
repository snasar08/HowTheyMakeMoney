"""WORLD look variety (Dec 13 w58, Sam: no Short may look like another; the like_other_short gate failed all 6 reels of run 49112354159 because they shared ONE template:
the same "N a year -> per day -> per second -> row -> times round the Earth" lines mapped to the SAME pictures (pile / factory / clock / row / ring), the same backdrop ladder
(street / room / street / orbit / fields), the same act sequence (load_truck / tour / use / walk_row / walk_ring), the same camera moves and the same factory + globe stage).

The planner now CHOOSES, per script, from what the library already has, AWAY from the other reels:
  * the picture of each line (pile / tower / row / factory / clock ...) among the pictures that still show what the line counts (number_honesty / KIND_OK / DERIVED_PICS rules kept: a distance stays a row / tower / Earth of the story prop, a lap count stays the ring),
  * the camera move of each line, the backdrop step of each line (ladder steps near the line's size), and the stage (building shape, time of day, landmarks, scenery).
It scores candidate plans with pipeline/look_ledger.compare on a cheap fingerprint of the plan (no render), against the last reels of content/look_ledger.json AND the earlier WORLD scripts
(lower id, last KEEP), seeded by the script id (deterministic: same script, same plan). Thresholds are never touched; a script with "picture_lock": true (or an id before FIRST_VARIED) keeps its own pictures."""
from __future__ import annotations

import json
import random
import re
from pathlib import Path

from . import look_ledger as ll
from . import world_format as wf

FIRST_VARIED = 274           # scripts before this id keep the pictures their writers chose (already rendered / posted)
N_CAND = 3000                 # random candidate plans scored per script
WINDOW = ll.KEEP             # the earlier world scripts a script is judged against
SCRIPTS = Path(__file__).resolve().parent.parent / "content" / "scripts"
LAND_POOL = ["globe", "factory", "rocket", "stadium", "house", "eiffeltower", "plane", "yacht", "satellite", "rollercoaster", "truck", "bus", "fountain", "horse"]
HQ_POOL = list(wf.HQ_KINDS)      # w59: the building kind and its details also vary per script (colours stay the brand's own)
DETAIL_POOL = sorted(wf.HQ_DETAILS)
DECO_POOL = ["lollipops", "cones", "clouds", "neon", "crystals", "buildings", "trees"]
ACT_OF = {"pile": "load_truck", "stack": "stack_bricks", "line": "walk_row", "earth": "walk_ring", "ringearth": "walk_ring", "thing:mountain": "patrol"}
COUNT_POOL = ["pile", "stack", "line", "thing:factory"]
DIST_POOL = ["line", "stack", "earth"]            # derived pictures only (number_honesty: count x one prop's size)
RING = {"ringearth", "earth"}
SET_POOL = ["factory", "kitchen", "diner", "street", "stall", "classroom", "track", "store", "garage", "space", "lab", "office"]      # the places the world scripts already use (the world renderer draws its own stage; the scene set only labels the line)
_memo: dict = {}


def _sid(script: dict) -> int:
    return int(re.sub(r"\D", "", str(script.get("id", ""))) or 0)


def enabled(script: dict) -> bool:
    if script.get("format") != "world" or script.get("picture_lock"):
        return False
    return script.get("vary") is True or _sid(script) >= FIRST_VARIED


def _plural(w: str) -> str:
    w = (w or "").strip() or "thing"
    if w.endswith(("ch", "sh", "x", "ss")):      # Dec 13 w61: boxes, not "boxs"
        return w + "es"
    return w[:-1] + "ies" if w.endswith("y") and w[-2:-1] not in "aeiou" else (w if w.endswith("s") else w + "s")


def _word(key: str, prop: str, orig: str) -> str:
    """a picture word that pic_key() maps back to `key`"""
    p = _plural(prop)
    return {"pile": f"pile of {p}", "stack": f"tower of {p} stacked up", "line": f"row of {p} stretching away", "thing:factory": f"factory making more {p}",
            "thing:clock": "giant clock", "earth": f"{p} laid end to end across the Earth"}.get(key, orig)


def slots(script: dict) -> list:
    """one slot per sentence entry of the script (toon entries in order): label, kind, distance, the writer's picture key + move"""
    out = []
    for sc in script.get("scenes") or []:
        if (sc.get("visual") or {}).get("type") != "lowpoly":
            continue
        for d in sc.get("toon") or [{}]:
            lab = wf._label(d, sc.get("narration", ""))
            pic = d.get("picture") or sc.get("narration", "")
            out.append({"label": lab, "kind": wf.label_kind(lab), "qv": wf.dist_metres(lab), "pic": pic, "key0": wf.pic_key(pic), "move": d.get("move"),
                        "place": d.get("place") or (sc.get("visual") or {}).get("set") or "", "gag": d.get("gag") or ""})
    return out


def _pool(s: dict, ring_later: bool = False) -> list:
    k0 = s["key0"]
    if s.get("gag"):      # Dec 13 w61: a GAG line keeps the piece the writer chose (the tower / heap / truck the gag happens to)
        return [k0]
    if k0 in RING or k0.startswith("missing:"):
        return [k0]
    if s["qv"]:      # (a later lap line owns the Earth / ring pictures: a distance is then a row or a tower, never a second Earth)
        return (DIST_POOL[:2] if ring_later else DIST_POOL) if k0 in ("line", "stack", "pile", "earth") else [k0]
    if s["kind"] == "money":
        return ["pile"] if k0 in ("pile", "stack", "line") else [k0]
    if k0 in ("pile", "stack", "line", "thing:factory", "thing:clock", "thing:chart"):
        return COUNT_POOL + (["thing:clock", "thing:chart"] if (k0 in ("thing:clock", "thing:chart") and not s["kind"]) else [])      # a plain rate ("1,600 every second") may be a clock or a chart; a counted line stays a heap / tower / row / factory
    return [k0]


def _bd_options(ln: dict, prev: str | None) -> list:
    import math
    sz = math.log10(max(1e-4, wf.line_size_m(ln)))
    sc = sorted((abs(math.log10(c) - sz), n) for n, c in wf.LADDER)
    near = [n for d, n in sc if d <= 1.4] or [sc[0][1]]
    if len(near) < 2:
        near = [n for _, n in sc[:2]]
    return [n for n in near if n != prev]


def _fp(script: dict, th: dict, sl: list, keys: list, moves: list, bds: list, sets: list | None = None) -> dict:
    return {"name": str(script.get("slug") or script.get("id")), "style": "world",
            "stage": {"shape": th.get("shape"), "hq": th.get("hq"), "center": th.get("center"), "body": th.get("body"), "land": sorted(th.get("land") or []), "deco": sorted(th.get("deco") or []),
                      "details": sorted(th.get("details") or []), "tod": th.get("tod")},
            "zones": list(bds), "sets": list(sets) if sets is not None else [s["place"] for s in sl if s["place"]], "props": sorted({p for p in list(keys) + [th.get("prop"), th.get("center")] + list(th.get("decor") or []) if p}),
            "acts": [ACT_OF.get(k) or (wf.PART_ACTS.get(k.split(":")[1]) if k.startswith("thing:") else "tour") for k in keys], "cams": ["ws"] * (len(sl) * 3 - 1) + list(moves), "thumbs": []}


THUMB_EST = 0.4      # typical key-frame similarity of two WORLD reels with different pictures (W56 pairs 0.29-0.47); the real frames are only known after the render


def _est(fp: dict, o: dict) -> float:
    """look_ledger score of two fingerprints with a thumbs estimate in place of the (not yet rendered) key frames"""
    s = ll.compare(fp, o)
    if o.get("thumbs"):
        return s["score"]
    w = ll.WEIGHTS
    return (sum(s[k] * w[k] for k in ("stage", "zones", "props", "acts", "cams")) + THUMB_EST * w["thumbs"]) / sum(w.values())


def _others(script: dict) -> list:
    """the fingerprints this script must differ from: the last reels of the committed ledger + the earlier world scripts' own (varied) plans"""
    me = _sid(script)
    out = [e for e in ll.recent("world") if e.get("name") != str(script.get("slug"))]
    have = {e.get("name") for e in out}
    sibs = []
    for p in sorted(SCRIPTS.glob("*-world-*.json")):
        try:
            s = json.loads(p.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            continue
        if s.get("format") == "world" and 0 < _sid(s) < me:
            sibs.append(s)
    for s in sorted(sibs, key=_sid)[-WINDOW:]:
        short = str(s.get("slug", "")).replace("world-", "").split("-")[0]
        if short in have or s.get("slug") in have:
            continue
        out.append(choose(s)["fp"])
    return out


def choose(script: dict) -> dict:
    """{"keys", "words", "moves", "bd", "theme", "fp", "on"} for the script (memoised per process)"""
    ck = (str(script.get("id")), str(script.get("slug")))
    if ck not in _memo:
        _memo[ck] = _choose(script)
    return _memo[ck]


def _choose(script: dict) -> dict:
    sl = slots(script)
    th0 = wf.world_theme(script, vary=False)
    prop = th0.get("prop") or "box"
    base_moves, prev = [], "push"
    for s in sl:
        mv = s["move"] if s["move"] in wf.MOVES else wf.MOVES[(wf.MOVES.index(prev) + 1) % 4]
        base_moves.append(mv)
        prev = mv
    if not enabled(script) or not sl:
        keys = [s["key0"] for s in sl]
        bds = [ln["bd"] for ln in wf.assign_backdrops([{"qv": s["qv"], "pic": k} for s, k in zip(sl, keys)])]
        return {"keys": keys, "words": None, "moves": base_moves, "bd": bds, "theme": th0, "fp": _fp(script, th0, sl, keys, base_moves, bds), "on": False}
    others = _others(script)
    rng = random.Random(_sid(script) * 7919 + 13)
    pools = [_pool(s, any(x["key0"] in RING for x in sl[i + 1:])) for i, s in enumerate(sl)]
    text = " ".join(str(sc.get("narration", "")) for sc in script.get("scenes", [])).lower()
    lm = [t for rx, t in wf.LANDMARKS if re.search(rx, text)]
    best = None
    for _ in range(N_CAND):
        keys, used = [], set()
        for pl in pools:
            k = rng.choice([x for x in pl if x not in used and not (x in RING and used & RING)] or pl)
            keys.append(k)
            used.add(k)
        if len(set(keys)) < len(keys):      # no picture twice in a reel (lint_world: picture shown twice)
            continue
        moves = []
        for k in keys:
            moves.append(rng.choice(["push"] if k in wf.TILT_KEYS else [m for m in wf.MOVES if not moves or m != moves[-1]]))
        bds, pv = [], None
        for s, k in zip(sl, keys):
            op = _bd_options({"qv": s["qv"], "pic": k}, pv) or [n for n, _ in wf.LADDER if n != pv]
            pv = rng.choice([n for n in op if n not in bds] or op)      # Dec 13 w60 (spam w59: street / room / street / room / street = three shots of one backdrop, repeated_shot 7): a backdrop not yet used in the reel first
            bds.append(pv)
        sets = rng.sample(SET_POOL, len(sl)) if len(sl) <= len(SET_POOL) else [rng.choice(SET_POOL) for _ in sl]
        th = dict(th0)
        th["shape"] = rng.choice([0, 1, 2, 3])
        th["tod"] = rng.choice(["day", "dusk"]) if th0.get("tod") != "night" else "night"
        land = list(lm)
        for x in rng.sample(LAND_POOL, len(LAND_POOL)):
            if len(land) >= 3:
                break
            if x not in land:
                land.append(x)
        th["land"] = land[:3]
        th["deco"] = rng.sample(DECO_POOL, 3)
        th["hq"] = rng.choice(HQ_POOL)
        th["details"] = rng.sample(DETAIL_POOL, 3)
        fp = _fp(script, th, sl, keys, moves, bds, sets)
        sc = [_est(fp, o) for o in others] or [0.0]
        obj = (max(sc), sum(sc) / len(sc))
        if best is None or obj < best[0]:
            best = (obj, keys, moves, bds, th, fp, sets)
    obj, keys, moves, bds, th, fp, sets = best
    words = [s["pic"] if k == s["key0"] and not k.startswith("thing:") else _word(k, prop, s["pic"]) for s, k in zip(sl, keys)]
    return {"keys": keys, "words": words, "moves": moves, "bd": bds, "sets": sets, "theme": th, "fp": fp, "on": True, "score": obj[0]}


def apply_plan(script: dict, plan: dict) -> dict:
    """make_plan hook: write the chosen pictures / moves / backdrops into the world scenes of the plan (same order as the script's sentence entries)"""
    if not enabled(script):
        return plan
    ch = choose(script)
    ws = [s for s in plan.get("scenes", []) if s.get("world")]
    if not ch.get("on") or len(ws) != len(ch["keys"]):
        return plan
    for s, w, mv, bd, st in zip(ws, ch["words"], ch["moves"], ch["bd"], ch["sets"]):
        s["set"] = s["place"] = st
        s["world"]["picture"] = w
        s["world"]["bd"] = bd
        s["move"] = mv
    return plan


def apply_theme(script: dict, th: dict) -> dict:
    if not enabled(script):
        return th
    ch = choose(script)
    th["cseed"] = th.get("seed", 0) % 9973      # w59: the composition tie-break (world_format.comp_rank) is seeded by the script, varied scripts only
    if ch.get("on"):
        for k in ("shape", "tod", "land", "deco", "hq", "details"):
            th[k] = ch["theme"][k]
    return th
