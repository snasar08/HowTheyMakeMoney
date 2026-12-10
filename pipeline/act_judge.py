"""Dec 10 (ported from build-room e1821db act_motion.unjudged / fix_unjudged, LIVE IT frames): a hero shot whose BOTH gate frames (25% / 60% of the cut) sit inside the act's first 0.65 s is never judged for idle
(probe.ts reports motion 9 for an act time under 0.65 s), so a man standing still passes. The planner / autofix replays the take from later (shot t0) so the LATER gate frame is judged."""
from __future__ import annotations

FPS = 30
JUDGE_AFTER = 0.65      # probe.ts: a probed frame is judged for idle only when its act time (tl = shot time + t0 + act.off) is above this
JUDGE_AIR = 0.12      # the start moves the LATER gate frame this far past it
PROBE_AT = (0.25, 0.6)      # the LIVE gate's two frames of a shot (ci/run_gate.py "auto")


def offsets(shot: dict) -> list:
    n = int(shot["n"])
    return [int(n * k) for k in PROBE_AT]


def start_of(shot: dict) -> float:
    return float((shot.get("act") or {}).get("off") or 0.0) + int(shot.get("t0") or 0) / FPS


def unjudged(shot: dict) -> bool:
    """True when NEITHER gate frame of this hero act shot is judged for idle (both at an act time <= 0.65 s). Only hero shots with a (non-insert) act."""
    a = shot.get("act") or {}
    if not shot.get("chars") or not a.get("kind") or a.get("pins") or shot.get("cam") or shot.get("pic") or shot.get("insert"):
        return False
    st = start_of(shot)
    return all(st + o / FPS <= JUDGE_AFTER for o in offsets(shot))


def fix_unjudged(shot: dict) -> float:
    """start the act so that the LATER gate frame is judged (the cut replays another part of the same take); returns the start (s)"""
    last = offsets(shot)[-1] / FPS
    start = round(JUDGE_AFTER + JUDGE_AIR - last, 2)
    if start > start_of(shot):
        a = dict(shot.get("act") or {})
        a.pop("off", None)
        shot["act"] = a
        shot["t0"] = int(round(start * FPS))
    return start_of(shot)


def plan(shots: list) -> int:
    """planner pass: every unjudged hero act cut starts later. Returns how many changed."""
    n = 0
    for s in shots:
        if unjudged(s):
            fix_unjudged(s)
            n += 1
    return n
