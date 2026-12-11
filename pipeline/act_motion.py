"""Dec 10 round 2 (LIVE cloud 48707446678: idle on taylor 17, jokic 1 / 9, oprah 2 although every act got a tail "celebration" last round): the gate's idle test is a fact of the act's own time line
(probe.ts: motion over 0.6 s < 0.18 m, OR body moved < 0.3 m and no hand within 0.5 m of any prop), so it is MEASURED once per act by the real renderer and read at PLAN time.

`python -m pipeline.act_motion calibrate <props.json> [...]` renders ONE still per act kind (an example shot of that act from the props, 200 frames long, probe `scan`: the gate's own idle measure at every 0.1 s of act time) and
stores act_motion.json {kind: {"0.7": 0|1, ...}} (1 = the gate calls that act time idle). Planner pass `plan(shots)` + gate plan rule `act_idle_plan` (quality_gates.check_plan, shot_search.PLAN_RULES) + autofix `idle`:
every cut of a hero act starts (t0) where BOTH gate frames (25% / 60% of the cut) and their 0.1 s neighbours are not idle; a table with no entry for the act = no opinion (the rule never fires)."""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TABLE = Path(__file__).with_name("act_motion.json")
FPS = 30
PROBE_AT = (0.25, 0.6)      # the LIVE gate's two frames of a shot (ci/run_gate.py "auto")
STEP = 0.1
SHOWS_HERO = ("wide", "mid", "face")
_cache: dict = {}


def load() -> dict:
    if not _cache:
        try:
            _cache.update(json.loads(TABLE.read_text(encoding="utf-8")))
        except Exception:
            _cache.update({})
    return _cache


def idle_at(kind: str, t: float, margin: bool = True) -> bool | None:
    """True when the gate would call the act idle at act time t (a neighbour 0.1 s either side counts too with margin), None = the act was never measured / t is outside the table"""
    m = load().get(kind)
    if not m:
        return None
    ks = sorted(float(k) for k in m)
    if not ks or t < ks[0] - 1e-6:
        return None
    if t > ks[-1] + 1e-6:      # past the scan: the act's tail value (the last sample)
        t = ks[-1]
    def at(x: float) -> int:
        j = min(ks, key=lambda q: abs(q - x))
        return int(m[f"{j:.1f}"] if f"{j:.1f}" in m else m[str(j)])
    return any(at(t + d) for d in ((-STEP, 0.0, STEP) if margin else (0.0,)))


def start_of(shot: dict) -> float:
    return float((shot.get("act") or {}).get("off") or 0.0) + int(shot.get("t0") or 0) / FPS


def applies(shot: dict) -> bool:
    a = shot.get("act") or {}
    cut = not shot.get("insert") or shot.get("pic") in SHOWS_HERO      # Dec 11 (L8): a picture-cycle cut that shows him (wide / mid / face) plays the act's clock like a plain shot and is gated for idle too (jokic 10 / 11: shoot at 1.5 s / 3 s, arms hanging); a prop close-up (hero off the frame) is not
    return bool(shot.get("chars")) and bool(a.get("kind")) and not a.get("pins") and not shot.get("cam") and cut and (not shot.get("pic") or shot.get("pic") in SHOWS_HERO) and a["kind"] in load()


def frames_at(shot: dict, start: float) -> list:
    n = int(shot["n"])
    return [start + int(n * k) / FPS for k in PROBE_AT] + [start + (n - 1) / FPS]      # Dec 11 (L18, ported from BUILD B8): + the window that ENDS the cut (probe.ts judges it too: min of the frame's window and the cut's last 0.6 s)


def bad(shot: dict, start: float | None = None) -> bool:
    if not applies(shot):
        return False
    st = start_of(shot) if start is None else start
    from . import act_judge as _aj
    return any(idle_at(shot["act"]["kind"], t) for t in frames_at(shot, st)) or _aj.turn_bad(shot, st)      # (Dec 11 L9: a start where he spins with his back to the lens is no better than an idle one)


def fix(shot: dict, avoid: tuple = ()) -> bool:
    """start the take at the nearest act time where both gate frames are clear of idle (the cut replays that part of the act); True when the shot changed"""
    if not bad(shot):
        return False
    kind = shot["act"]["kind"]
    top = max(float(k) for k in load()[kind])
    around = start_of(shot)
    for st in sorted({round(x * STEP, 1) for x in range(0, int(top / STEP) + 1)}, key=lambda x: (abs(x - around), x)):
        if any(abs(st - v) < 0.45 for v in avoid) or bad(shot, st):
            continue
        a = dict(shot["act"])
        a.pop("off", None)
        shot["act"] = a
        shot["t0"] = max(0, int(round(st * FPS)))
        return True
    return False


def plan(shots: list) -> int:
    """planner pass: every cut of a hero act starts where the act measurably moves. Returns how many changed."""
    return sum(1 for s in shots if fix(s))


def errors(shots: list) -> list:
    return [{"rule": "act_idle_plan", "shot": i, "frame": s.get("a"), "detail": f"act {s['act']['kind']!r} measures idle at act time {[round(t, 2) for t in frames_at(s, start_of(s))]} s (the gate's idle test): start the take at another act time (act_motion.fix)"}
            for i, s in enumerate(shots) if bad(s)]


# ---------------------------------------------------------------- calibrate (renders)

def calibrate(props_files: list, scale: str = "0.2") -> dict:
    kinds: dict = {}
    only = {k for k in os.environ.get("ACT_KINDS", "").split(",") if k}      # ACT_KINDS=guitar,shoot: measure only these acts (the others keep their table rows)
    base = None
    for pf in props_files:
        pj = json.loads(Path(pf).read_text(encoding="utf-8"))
        for s in pj["ah"]["shots"]:
            a = s.get("act") or {}
            if s.get("chars") and a.get("kind") and not a.get("pins") and not s.get("cam") and not s.get("pic") and not s.get("insert") and a["kind"] not in kinds and (not only or a["kind"] in only):
                kinds[a["kind"]] = (pf, s)
        base = base or pj
    import copy
    pj = copy.deepcopy(base)
    shots, frames = [], []
    for i, (k, (pf, s)) in enumerate(sorted(kinds.items())):
        c = copy.deepcopy(s)
        c["a"], c["n"], c["t0"], c["cards"], c["scan"] = i * 200, 200, 0, [], True
        c["act"] = {x: y for x, y in c["act"].items() if x != "off"}
        c.pop("alt", None)
        shots.append(c)
        frames.append(i * 200 + 2)
    pj["ah"]["shots"] = shots
    pj["plan"]["total"] = len(shots) * 200
    tmp = ROOT / "act_motion_calib"
    tmp.mkdir(exist_ok=True)
    props, prefix = tmp / "props.json", str(tmp / "c_")
    props.write_text(json.dumps(pj), encoding="utf-8")
    env = {**os.environ, "GL": os.environ.get("GL", "angle")}
    subprocess.run(["node", "scripts/stills.mjs", "AhShort", prefix, ",".join(map(str, frames)), scale, str(props)], cwd=ROOT / "toon", env=env, check=False)
    probes = json.loads(Path(f"{prefix}probe.json").read_text(encoding="utf-8"))
    probes = probes if isinstance(probes, list) else probes.get("probes", [])
    table = load()
    for p in probes:
        sc = p.get("scan")
        if sc:
            kind = sorted(kinds)[p["shot"]]
            table[kind] = {f"{r['t']:.1f}": int(r["i"]) for r in sc}
    TABLE.write_text(json.dumps(table, indent=1, sort_keys=True), encoding="utf-8")
    return table


if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "calibrate":
        t = calibrate(sys.argv[2:])
        print({k: "".join(str(v[x]) for x in sorted(v, key=float)) for k, v in t.items()})
    else:
        print(__doc__)
