"""Dec 10 plan-time ACT MOTION (Nintendo cloud 48588032593: idle on shots 9 / 20, build2 7 idle shots, build3 5; the autofix only REPORTED `idle`, and hero_idle_act judges act NAMES, not motion).

Why a shot is idle: a later cut of one line continues the act (`t0` = frames already played), so it samples the act's QUIET tail (cut_ribbon is dead after ~1.6 s, place_model hovers at the gate limit, hand_disc dips). The act's motion over its own time is a fact of
acts/build.ts, so it is MEASURED once by the real renderer (`python -m pipeline.act_motion calibrate`: one still per (act, act time), the probe's motion = hands + root + head travel over the last 0.6 s, the gate's own measure) and stored in act_motion.json.
The planner then gives every cut of a hero act the START TIME in the act whose two gate frames (25% and 60% of the cut) both sit where the act measurably moves (`pick_start`); the cuts of a line replay the action from other angles instead of
sampling its tail. The autofix answers an `idle` fail with the next untried start (`next_start`), then re-renders: a real feedback loop, never a swap of the act."""
from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TABLE = Path(__file__).with_name("act_motion.json")
FPS = 30
IDLE_MIN = 0.18      # the gate's limit (toon/src/videos/afterhour/idle.ts IDLE_MIN)
MOTION_OK = 0.30      # a start whose two gate frames both measure above this (the table is coarse: 0.7 s steps, the lower neighbour counts) clears the gate with air
# Dec 11 (B10, nintendo229 on cloud 48835734292: the eye saw him "stand smiling holding a card / behind the desk with an arm out / in front of the chart" on the LATER cuts of a line: those cuts continued the act past its beat, where only a clap / a held arm / a finished count is left and the idle gate passes the hand wiggle): the SHOW window of an act = the act time in which it plays the beat its line is about
# (carry_in: he carries the piece in and sets it down; hand_disc: the box slides over, he grabs and lifts it; watch_counter: the bars climb with his hand tapping the top). A later cut of the line REPLAYS the window from its start with another lens (the cuts of one line are cuts of ONE take) instead of sampling the tail.
SHOW = {"carry_in": (0.0, 2.6), "hand_disc": (0.0, 1.9), "watch_counter": (0.0, 3.0)}
SCAN_YAWS = (0.45, -0.45)      # the cameras of a calibration scan (alt.yaw: his right / his left); an insert has its own camera (one scan)


def a_pins(shot: dict) -> bool:
    return bool((shot.get("act") or {}).get("pins"))


GRID = (1.0, 1.7, 2.4, 3.1, 3.8, 4.5, 5.2, 6.0)
PROBE_AT = (0.25, 0.6)      # the gate's two frames of a shot (framing.PROBE_AT)
_cache: dict = {}


def load() -> dict:
    if not _cache:
        try:
            _cache.update(json.loads(TABLE.read_text(encoding="utf-8")))
        except Exception:
            _cache.update({})
    return _cache


def est(kind: str, t: float) -> float | None:
    """the motion (m / 0.6 s) the act shows at act time t: the LOWER of the two measured neighbours (the measure oscillates between grid points), None when the act was never measured. The first 0.65 s of a shot are not judged by the gate."""
    m = load().get(kind)
    if not m:
        return None
    pts = [(float(k), v) for k, v in sorted(m.items(), key=lambda kv: float(kv[0])) if v is not None]
    if not pts:
        return None
    if t <= pts[0][0]:
        return pts[0][1]
    for (t0, v0), (t1, v1) in zip(pts, pts[1:]):
        if t0 <= t <= t1:
            return min(v0, v1)
    return pts[-1][1]      # past the last sample: the act's tail value


def span(kind: str, shot: dict, start: float) -> float:
    """the lowest estimated motion at the shot's two gate frames when its act starts at act time `start` (seconds)"""
    n = int(shot["n"])
    vals = [est(kind, start + f * n / FPS) for f in PROBE_AT] + [est(kind, start + (n - 1) / FPS)]      # Dec 11: + the window that ENDS the cut (probe.ts judges it too: min of the frame's window and the cut's last 0.6 s)
    return min((v for v in vals if v is not None), default=9.0)


def start_of(shot: dict) -> float:
    return float((shot.get("act") or {}).get("off") or 0.0) + int(shot.get("t0") or 0) / FPS


def key(shot: dict) -> str | None:
    """the table row of a shot's act: the act name, or for a product INSERT (act.pins: two sleeved forearms hold the product) 'ins:<act>[:<product>]' (Dec 11, nintendo5: four inserts read idle, the table only knew the room shots)"""
    a = shot.get("act") or {}
    k = a.get("kind")
    if not k:
        return None
    if not a.get("pins"):
        return k
    from .room_kits import PRODUCT_PARTS
    prods = [q.get("name") for q in ((shot.get("build") or {}).get("pieces") or []) if q.get("name") in PRODUCT_PARTS]
    return f"ins:{k}:{prods[-1]}" if k == "show_product" and prods else f"ins:{k}"


def applies(shot: dict) -> bool:
    a = shot.get("act") or {}
    if a.get("pins"):      # an insert has its own camera (cam) and rig: its row is 'ins:...'
        return bool(shot.get("build")) and bool(shot.get("chars")) and key(shot) in load()
    return bool(shot.get("build")) and not shot.get("cam") and bool(shot.get("chars")) and a.get("kind") in load()


def apply(shot: dict, start: float) -> None:
    """play the act from `start` seconds: t0 carries it (the act's own `off` goes into it: the cuts of one line are cuts of ONE take, replayed)"""
    a = dict(shot.get("act") or {})
    a.pop("off", None)
    shot["act"] = a
    shot["t0"] = max(0, int(round(start * FPS)))


def candidates(kind: str, shot: dict, around: float, avoid: tuple = ()) -> list[float]:
    """starts to try, nearest to `around` first (0 = the act's own beginning is always a candidate), the shot's whole cut inside the measured range"""
    top = max((float(k) for k in (load().get(kind) or {})), default=0.0)
    out = sorted({round(x * 0.1, 1) for x in range(0, int(top * 10) + 1)} | {0.0}, key=lambda x: (abs(x - around), x))
    return [x for x in out if all(abs(x - v) > 0.45 for v in avoid)]      # (a retry means a different part of the act, not 0.1 s along)


def pick_start(shot: dict, around: float | None = None, avoid: tuple = ()) -> float | None:
    """the first start (nearest to `around`, else to the act's continuation) whose gate frames both move; else the best one measured"""
    kind = key(shot)
    if not applies(shot):
        return None
    around = start_of(shot) if around is None else around
    best = None
    w = show_window(shot)
    cands = candidates(kind, shot, around, avoid)
    if w:      # Dec 11 (B10): a retry stays inside the act's SHOW window (never the tail) when any start there is left
        inside = [c for c in cands if c + 0.6 * int(shot["n"]) / FPS <= w[1] + 0.05]
        cands = inside or cands
    last = _offsets(shot)[-1] / FPS
    cands = [c for c in cands if c + last > JUDGE_AFTER] or cands      # Dec 12 (B21, tesla242 final cut_ribbon: the 33-frame cut's start 0.13 had a quiet last window, the pick fell back to 0.0 = both gate frames in the first 0.65 s, never judged): a start must leave the LATER gate frame judged
    for c in cands:
        v = span(kind, shot, c)
        if v >= MOTION_OK:
            return c
        if best is None or v > best[0] + 1e-9:
            best = (v, c)
    return best[1] if best else None


JUDGE_AFTER = 0.65      # probe.ts: a probed frame is judged for idle only when its act time (tl = shot time + t0 + act.off) is above this; before it the probe reports motion 9 (not judged)
JUDGE_AIR = 0.12      # the start moves the LATER gate frame this far past it


def _offsets(shot: dict) -> list:
    from . import quality_gates as qg
    n = int(shot["n"])
    s = {k: shot.get(k) for k in ("cards", "set")}
    return [f - 1000 for f in qg.auto_frames([dict(s, a=0, n=n), dict(s, a=1000, n=n)])[2:4]]      # a shot after the first: the same two frames the gate samples


def unjudged(shot: dict) -> bool:
    """True when NEITHER gate frame of this hero shot is judged for idle (both at an act time <= 0.65 s): the shot may be a man standing and no gate looks. Only hero shots with an act."""
    a = shot.get("act") or {}
    if not shot.get("chars") or not a.get("kind") or shot.get("cam") or shot.get("pic") == "prop":
        return False
    st = start_of(shot)
    return all(st + o / FPS <= JUDGE_AFTER for o in _offsets(shot))


def fix_unjudged(shot: dict) -> float:
    """start the act so that the LATER gate frame is judged (a looping act / a continued act: the cut replays another part of the same take); returns the start (s)"""
    last = _offsets(shot)[-1] / FPS
    start = round(JUDGE_AFTER + JUDGE_AIR - last, 2)
    cur = start_of(shot)
    if start > cur:
        a = dict(shot.get("act") or {})
        a.pop("off", None)
        shot["act"] = a
        shot["t0"] = int(round(start * FPS))
    return start_of(shot)


def show_window(shot: dict) -> tuple | None:
    a = shot.get("act") or {}
    return SHOW.get(a.get("kind")) if shot.get("build") and not shot.get("cam") and not a.get("pins") and shot.get("chars") else None


def beat_missed(shot: dict) -> bool:
    """True when the cut's later gate frame sits past the act's SHOW window (the cut plays the tail: a clap, a held arm, a finished count)"""
    w = show_window(shot)
    if not w:
        return False
    return start_of(shot) + 0.6 * int(shot["n"]) / FPS > w[1] + 0.05


def replay_beat(shot: dict) -> float | None:
    """start the act at the beginning of its SHOW window (the latest start that keeps the later gate frame inside it) and return the start (s); a carry_in cut with no piece of its own takes the piece of the line's first cut (add) so the carry is replayed too"""
    w = show_window(shot)
    if not w:
        return None
    lo, hi = w
    cut = 0.6 * int(shot["n"]) / FPS
    top = max(lo, hi - cut)
    c = lo
    if applies(shot):      # the earliest start in the window whose gate frames both move (the first 0.65 s are not judged)
        for x in (round(lo + 0.1 * q, 1) for q in range(0, int(round((top - lo) * 10)) + 1)):
            if span(key(shot), shot, x) >= MOTION_OK:
                c = x
                break
    apply(shot, c)
    return c


def plan(shots: list) -> int:
    """give every hero act cut its start (planner pass after the continuation t0 is set): a cut that already moves keeps its start. Returns how many changed."""
    n = 0
    for s in shots:
        if unjudged(s):      # Dec 10: both gate frames inside the act's first 0.65 s (the short ending shots): replay the take from later
            fix_unjudged(s)
            n += 1
        if beat_missed(s):      # Dec 11 (B10): the cut would play the act's tail: replay the beat the line is about
            c = replay_beat(s)
            if c is not None:
                _carry_add(shots, s)
                n += 1
        if not applies(s):
            continue
        kind = key(s)
        cur = start_of(s)
        if span(kind, s, cur) >= MOTION_OK:
            continue
        c = pick_start(s, cur)
        if c is not None and abs(c - cur) > 0.05:
            apply(s, c)
            n += 1
    return n


def _carry_add(shots: list, shot: dict) -> None:
    """a later carry_in cut replays the carry: it takes the build.add of the line's first cut (the piece he carries in)"""
    if (shot.get("act") or {}).get("kind") != "carry_in" or int((shot.get("build") or {}).get("add", -1)) >= 0:
        return
    i = shots.index(shot)
    for q in reversed(shots[:i]):
        if (q.get("act") or {}).get("kind") != "carry_in":
            break
        if int((q.get("build") or {}).get("add", -1)) >= 0:
            shot["build"] = {**shot["build"], "add": q["build"]["add"]}
            return


def next_start(shot: dict) -> float | None:
    """the autofix's answer to `idle`: the best start not tried on this shot yet (the tried starts are kept in act.startTried)"""
    a = shot.get("act") or {}
    tried = tuple([*(a.get("startTried") or []), round(start_of(shot), 1)])
    c = pick_start(shot, start_of(shot), tried)
    if c is None:
        return None
    apply(shot, c)
    shot["act"]["startTried"] = [*tried]
    return c


# ---------------------------------------------------------------------------------------------------------------------------------------------------------------- calibration (renders)

def calibrate(props_files: list | None = None, props_dir: str = "act_motion_out", only: str | None = None) -> dict:
    """Dec 11: ONE still per act row (the probe's `scan` re-poses the hero at every 0.1 s of the ACT clock and measures the gate's own idle motion: his hands in his body frame + his ground travel, probe.ts idleMotion) from an example shot of that act in the
    given props (default ci/gate_props/*.json). Rows: the act name, or 'ins:<act>[:<product>]' for a product insert. The table keeps {act: {"0.7": motion, ..., "6.5": motion}} (m / 0.6 s)."""
    import glob
    from . import quality_gates as qg
    table = json.loads(TABLE.read_text(encoding="utf-8")) if TABLE.exists() else {}
    files = [str(x) for x in (props_files or sorted(glob.glob(str(ROOT / "ci" / "gate_props" / "*.json"))))]
    out = Path(props_dir)
    out.mkdir(parents=True, exist_ok=True)
    seen: set = set()
    for f in files:
        d = json.loads(Path(f).read_text(encoding="utf-8"))
        pick = {}
        for s in d["ah"]["shots"]:
            a = s.get("act") or {}
            k, kk = a.get("kind"), key(s)
            if s.get("build") and (a.get("pins") or not s.get("cam")) and s.get("chars") and k and kk not in seen and kk not in pick and k not in ("open_door", "door_wave") and (not only or kk == only or k == only or (isinstance(only, (set, list, tuple)) and (kk in only or k in only))):
                pick[kk] = s
        if not pick:
            continue
        shots, meta = [], []
        for k, s in pick.items():
            for yaw in (SCAN_YAWS if not a_pins(s) else SCAN_YAWS[:1]):      # Dec 11 (B11): the strict idle measure needs a camera (a hand counts only while seen): every row is scanned from a camera on each side, the table keeps the lower value
                q = copy.deepcopy(s)
                i = len(shots)
                q["a"], q["n"], q["t0"], q["scan"] = i * 10, 10, 0, True
                q["act"] = {x: v for x, v in (s.get("act") or {}).items() if x != "off"}
                for x in ("slots", "slot", "tried", "cards", "alt"):
                    q.pop(x, None)
                if yaw is not None and not a_pins(s):
                    q["alt"] = {"k": 1.0, "yaw": yaw, "dy": 0.0, "dx": 0.0, "fr": 0.42}
                shots.append(q)
                meta.append((k, i * 10 + 5))
        pj = out / f"{Path(f).stem}.json"
        d["ah"]["shots"] = shots
        pj.write_text(json.dumps(d), encoding="utf-8")
        prefix = str(out.resolve()) + f"/{Path(f).stem}_"
        qg.run_loop(str(pj.resolve()), prefix, ",".join(str(m[1]) for m in meta), rounds=1)
        pr = {p.get("f"): p for p in qg.load(f"{prefix}probe.json")}
        got: dict = {}
        for k, fr in meta:
            sc = (pr.get(fr) or {}).get("scan")
            if sc:
                row = {f"{r['t']:.1f}": r["m"] for r in sc}
                got[k] = row if k not in got else {t: min(v, row.get(t, v)) for t, v in got[k].items()}      # (the lower of the cameras)
        table.update(got)
        seen |= set(pick)
        TABLE.write_text(json.dumps(table, indent=1, sort_keys=True), encoding="utf-8")
        print(f"[act_motion] {Path(f).stem}: {sorted(pick)}", flush=True)
    return table


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "calibrate":
        _a = sys.argv[2:]
        calibrate([x for x in _a if x.endswith('.json')] or None, only=next((x for x in _a if not x.endswith('.json')), None))      # (a name without .json = only that act row, e.g. `calibrate cut_ribbon`)
    else:
        for k, v in sorted(load().items()):
            print(k, {t: m for t, m in v.items()})
