"""Dec 10 (ported from build-room e1821db act_motion.unjudged / fix_unjudged, LIVE IT frames): a hero shot whose BOTH gate frames (25% / 60% of the cut) sit inside the act's first 0.65 s is never judged for idle
(probe.ts reports motion 9 for an act time under 0.65 s), so a man standing still passes. The planner / autofix replays the take from later (shot t0) so the LATER gate frame is judged."""
from __future__ import annotations

FPS = 30
JUDGE_AFTER = 0.65      # probe.ts: a probed frame is judged for idle only when its act time (tl = shot time + t0 + act.off) is above this
JUDGE_AIR = 0.12      # the start moves the LATER gate frame this far past it
PROBE_AT = (0.25, 0.6)      # the LIVE gate's two frames of a shot (ci/run_gate.py "auto")


def offsets(shot: dict) -> list:
    n = int(shot.get("n") or 40)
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
        if sit_unseen(s):      # Dec 11 (L7): a seated act is sampled while he signs or after he stood up
            fix_sit(s)
            n += 1
    return n


# ---- Dec 11 (L7, cloud 48743494597: sit_idle jokic 13 x2, messi 0): a SEATED hero with no work in the picture is idle. sign_at_desk (acts/live.ts): walks in until 1.0 s, signs on the slanted paper 1.0 - 3.0 s (the paper is in the frame, facing the lens), the paper flies to the wall 3.0 - 3.9 s
# while he rises (he stands from 3.4 s). A cut that samples the act at 3.0 - 3.4 s (paper gone / flying, still seated, arms up) or in the first 0.3 s of the sit (paper blank, outside a close frame) reads "sitting, nothing seen being done".
# SIT_WORK[act] = (walk_until, sign_from, sign_to, stand_from) in act seconds: both gate frames of every cut must be walking, signing or standing.
SIT_WORK = {"sign_at_desk": (0.95, 1.3, 2.8, 3.5)}


def _sit_ok(kind: str, t: float) -> bool:
    w, lo, hi, st = SIT_WORK[kind]
    return t <= w or lo <= t <= hi or t >= st


def sit_unseen(shot: dict) -> bool:
    """True when a gate frame of this seated-act cut falls where he sits with no work seen (see SIT_WORK)"""
    a = shot.get("act") or {}
    if not shot.get("chars") or a.get("kind") not in SIT_WORK or a.get("pins") or shot.get("cam") or shot.get("pic") or shot.get("insert"):
        return False
    st = start_of(shot)
    return not all(_sit_ok(a["kind"], st + o / FPS) for o in offsets(shot))


def fix_sit(shot: dict) -> float:
    """replay the cut from the nearest act time where both gate frames are walking, signing or standing; returns the start (s)"""
    if not sit_unseen(shot):
        return start_of(shot)
    a = dict(shot["act"])
    kind, cur = a["kind"], start_of(shot)
    offs = [o / FPS for o in offsets(shot)]
    for c in sorted((round(x * 0.05, 2) for x in range(0, 161)), key=lambda x: (abs(x - cur), x)):
        if all(_sit_ok(kind, c + o) for o in offs) and c + offs[-1] > JUDGE_AFTER:
            a.pop("off", None)
            shot["act"] = a
            shot["t0"] = max(0, int(round(c * FPS)))
            break
    return start_of(shot)


def sit_errors(shots: list) -> list:
    return [{"rule": "sit_window", "shot": i, "frame": s.get("a"), "detail": f"seated act {s['act']['kind']!r} sampled at act time {[round(start_of(s) + o / FPS, 2) for o in offsets(s)]} s: he sits with no work seen (the paper is gone or not yet on it); start the take where both gate frames sign or stand (act_judge.fix_sit)"}
            for i, s in enumerate(shots) if sit_unseen(s)]
