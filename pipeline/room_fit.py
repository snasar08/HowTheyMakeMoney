"""Dec 10 plan-time BACKGROUND PALETTE of a room-shot slot (Nintendo cloud 48542053653: shot 10 vs shot 4 = same_zone, background palette 0.74 > 0.7 although the planner's slot model (size class, side, zone, position) kept them apart:
two different slots can look onto the same colours). The slot's palette is measured ONCE per room (the set's hq key) by the real renderer (`python -m pipeline.room_fit calibrate`: one still per framing slot, 60% of the shot = the gate's
mid frame, the hero's box and the card region blanked exactly as quality_gates.check_zone does) and stored in room_fit.json, so the planner can compare any two slots with the gate's own measure (repeat_check.zone_distance) before a render.
`clash(a, b)` = the gate would call two shots with these slots the same zone (head size and facing aside): palette intersection above ZONE_BG - MARGIN (the model: one room state, the gate sees the grown room)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TABLE = Path(__file__).with_name("room_fit.json")
MARGIN = 0.07      # Dec 12 (B18): the table is ONE room state: it read HIGH on one pair (model 0.85, gate 0.74) and LOW on others (cloud 48946569671: nintendo229 14 vs 18 model 0.642 / gate 0.74, spotify231 9 vs 13 model 0.663 / gate 0.71 = same_zone), so a pair within MARGIN under the gate limit is a clash too
CALIB_AT = 0.6
_cache: dict = {}


def slot_id(alt: dict | None) -> str:
    a = alt or {}
    return "|".join(str(a.get(k)) for k in ("fr", "camY", "yaw", "dx", "k", "dy"))


def room_key(shot: dict) -> str | None:
    return (((shot.get("build") or {}).get("hq")) or {}).get("key")


def load() -> dict:
    if not _cache:
        try:
            _cache.update(json.loads(TABLE.read_text(encoding="utf-8")))
        except Exception:
            _cache.update({"rooms": {}})
    return _cache


def _hist(sparse: dict):
    import numpy as np
    h = np.zeros(108)
    for k, v in sparse.items():
        h[int(k)] = v
    return h


def palette_of(shot: dict, alt: dict) -> "object | None":
    """the measured background palette (108-bin histogram) of this room with this slot, None when the room / slot was never measured"""
    r = (load().get("rooms") or {}).get(room_key(shot) or "")
    p = (r or {}).get(slot_id(alt))
    if not p and r:      # Dec 10: a FINE slot (toon.fine_pool, between the measured lenses) reads the palette of its nearest measured slot (same camera side + low angle, nearest swing, size and position)
        p = r.get(nearest_id(alt, r))
    return _hist(p) if p else None


def _parse(sid: str):
    try:
        fr, camy, yaw, dx, k, dy = (None if x == "None" else float(x) for x in sid.split("|"))
        return fr, camy, yaw, dx
    except Exception:
        return None


def nearest_id(alt: dict, table: dict) -> str | None:
    a = _parse(slot_id(alt))
    if not a or a[2] is None:
        return None
    best, bd = None, 9e9
    for sid in table:
        b = _parse(sid)
        if not b or b[2] is None or (a[1] is None) != (b[1] is None) or (a[2] > 0) != (b[2] > 0):
            continue
        d = 2.0 * abs(a[2] - b[2]) + 3.0 * abs((a[0] or 0) - (b[0] or 0)) + abs((a[3] or 0) - (b[3] or 0))
        if d < bd:
            best, bd = sid, d
    return best


def overlap(shot_a: dict, alt_a: dict, shot_b: dict, alt_b: dict) -> float | None:
    import numpy as np
    a, b = palette_of(shot_a, alt_a), palette_of(shot_b, alt_b)
    if a is None or b is None:
        return None
    return float(np.minimum(a, b).sum())


def clash(shot_a: dict, alt_a: dict, shot_b: dict, alt_b: dict) -> bool:
    from .repeat_check import ZONE_BG
    s = overlap(shot_a, alt_a, shot_b, alt_b)
    return s is not None and s > ZONE_BG - MARGIN


def missing_keys(shots: list) -> list[str]:
    """the room keys (hq key) of these shots that were never measured (pipeline/calibrate_auto.py measures them)"""
    t = (load().get("rooms") or {})
    return [k for k in dict.fromkeys(room_key(s) for s in shots if s.get("build") and not s.get("cam") and room_key(s)) if not t.get(k)]


def missing(shots: list) -> list[str]:
    """Dec 10 (cloud 48588032593: IKEA + Spotify had no measured room palette, so the planner never saw their repeated backgrounds: 41 + 20 fails): the rooms of these shots (hq key) that were never measured. plan_check --strict and the gate rule `uncalibrated` fail on them"""
    return [f"room {k}: no measured palette in pipeline/room_fit.json: run `python -m pipeline.room_fit calibrate <script stem>` for this brand's script (the cloud gate job and `plan_check --calibrate` do it automatically: pipeline/calibrate_auto.py)" for k in missing_keys(shots)]


def calibrate(stem: str = "229-build-nintendo", props_dir: str = "room_fit_out") -> dict:
    """one still per framing slot of the room, measured by the real renderer; merged into room_fit.json"""
    import copy
    from . import quality_gates as qg, toon
    from .repeat_check import _palette
    d = json.loads((ROOT / "content" / "scripts" / f"{stem}.json").read_text(encoding="utf-8"))
    plan = toon.make_plan(d)
    base = toon.ah_shots(plan)
    from . import ah_actions
    rooms = [s for s in base if s.get("build") and not s.get("cam") and not (s.get("act") or {}).get("pins") and s.get("chars") and (s.get("act") or {}).get("kind") in ("show_product", "play_game")]
    if not rooms:      # Dec 10 (IKEA / Spotify have no product lines): any act where he STANDS (not sit / walk / door) is the template
        rooms = [s for s in base if s.get("build") and not s.get("cam") and not (s.get("act") or {}).get("pins") and s.get("chars") and ah_actions.ACT_POSE.get((s.get("act") or {}).get("kind")) == "stand" and (s.get("act") or {}).get("kind") not in ("door_wave", "open_door")]
    if not rooms:
        raise SystemExit(f"[room_fit] {stem}: no standing room shot to measure the room with")
    rooms.sort(key=lambda s: len(s["build"]["pieces"]))
    tpl = rooms[len(rooms) // 2]      # a standing act in the half-built room
    key = room_key(tpl)
    out = Path(props_dir)
    out.mkdir(parents=True, exist_ok=True)
    pool = [toon.slot_alt(c) for c in toon.framing_pool()]
    shots = []
    for n, alt in enumerate(pool):
        t = copy.deepcopy(tpl)
        t.pop("slots", None); t.pop("slot", None); t.pop("tried", None)
        t["a"], t["n"], t["alt"] = n * 44, 44, alt
        shots.append(t)
    pj = out / "calib.json"
    pj.write_text(json.dumps({"plan": plan, "ah": {"shots": shots}}), encoding="utf-8")
    frames = ",".join(str(s["a"] + int(44 * CALIB_AT)) for s in shots)
    prefix = str(out.resolve()) + "/r_"
    qg.run_loop(str(pj.resolve()), prefix, frames, rounds=1)
    probes = qg.load(f"{prefix}probe.json")
    table = load()
    r = {}
    for p in probes:
        sh = p.get("shot")
        if not isinstance(sh, int) or not p.get("hero") or p.get("insert") or p.get("pins"):
            continue
        masks = [qg.CARD_MASK] if shots[sh].get("cards") else []
        b = (p.get("hero") or {}).get("box")
        if b:
            masks.append([b[0] - 0.05, b[1] - 0.05, b[2] + 0.05, b[3] + 0.05])
        img = f"{prefix}{p.get('f')}.jpg"
        if not Path(img).exists():
            continue
        h = _palette(img, masks or None)
        r[slot_id(pool[sh])] = {str(i): round(float(v), 4) for i, v in enumerate(h) if v > 0}
    table.setdefault("rooms", {})[key] = r
    TABLE.write_text(json.dumps(table), encoding="utf-8")
    print(f"[room_fit] {key}: {len(r)} of {len(pool)} slots measured", flush=True)
    return table


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "calibrate":
        calibrate(*(sys.argv[2:3]))
    else:
        t = load()
        for k, v in (t.get("rooms") or {}).items():
            print(k, len(v), "slots")
