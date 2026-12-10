"""Dec 9 planning-time framing (Nintendo tt52: same_framing on 5 shots, the autofix never converged).
The head box the gate measures (quality_gates.check_framing: centre + size of his head in the frame) is computed HERE from the plan, with the Python mirror of the room camera
(facemap._camof + buildroom.frameFix), so the planner can give every room shot a framing slot that does not clash with the 3 shots before it, and the gate is only the confirmation."""
from __future__ import annotations

import statistics

from . import facemap

PROBE_AT = (0.25, 0.6)      # the two gate frames of a shot (ci/run_gate.py "auto")
SIT_HEAD = 1.45      # his head centre above the root when seated (the probe measures root + headY; the camera lens fits 1.15)


def head_at(s: dict, frac: float) -> tuple[float, float, float] | None:
    """(cx, cy, r) of the hero's head in NDC at `frac` of the shot: the probe's definition (centre of the head, r = the half height of a 0.42 m span above it as a share of the frame half height)"""
    chars = s.get("chars") or []
    if not chars:
        return None
    hero = chars[min(s.get("subject") or 0, len(chars) - 1)]
    at = (s.get("act") or {}).get("at") or hero.get("at")
    if hero.get("fg") or not isinstance(at, (list, tuple)):
        return None
    n = max(1, int(s.get("n") or 1))
    u = facemap._ease(frac * n / max(1, n - 1)) if False else facemap._ease(frac)
    pos, look, fov = facemap._camof(s, u)
    sc = float(hero.get("scale") or 1)
    height = float((hero.get("look") or {}).get("height") or 1)
    sit = hero.get("pose") == "sit"
    ry = max(0.0, at[1] - 0.55) if sit else at[1]
    hy = ry + ((SIT_HEAD if sit else 1.55 + (height - 1) * 1.55) * sc)
    rx, rz = facemap.root_of(s, at)
    c = facemap._ndc(pos, look, fov, (rx, hy, rz))
    t = facemap._ndc(pos, look, fov, (rx, hy + 0.42 * sc, rz))
    return c[0], c[1], abs(t[1] - c[1])


def _measured(alt: dict, h: tuple) -> tuple:
    """What the renderer was MEASURED to do where the camera model above is not exact (Nintendo tt52 / tt53, every sample of these configurations agreed): a camera on his RIGHT (yaw > 0) at the close size (fr .58) frames him
    at (cx -0.18, cy 0.23, r 0.18) whatever its dx / yaw (5 of 5 renders; the model said r 0.25); at the medium size with no pan (dx 0) his head sits at cx -0.26 (model -0.42; 2 of 2); at the full size panned right (dx .5) at cx -0.33 (model -0.44; 3 of 3)."""
    yaw, fr, dx = float(alt.get("yaw") or 0.0), alt.get("fr"), float(alt.get("dx") or 0.0)
    if yaw <= 0 or fr is None:
        return h
    if fr > 0.5:
        return (-0.18, 0.23, 0.18)
    if abs(fr - 0.42) < 1e-6 and dx == 0.0 and not alt.get("camY"):
        return (-0.26, h[1], h[2])
    if abs(fr - 0.3) < 1e-6 and dx >= 0.5:
        return (-0.33, h[1], h[2])
    return h


def head_box(s: dict) -> tuple[float, float, float] | None:
    """median over the gate's two frames, the way check_framing medians a shot's probed frames"""
    hs = [h for h in (head_at(s, f) for f in PROBE_AT) if h]
    if not hs:
        return None
    box = tuple(statistics.median(h[i] for h in hs) for i in range(3))
    return _measured(s.get("alt") or {}, box) if (s.get("act") or {}).get("kind") in ("show_product", "play_game") else box


CLASH_MARGIN = 1.5      # the planner wants every head box this many gate-thresholds away from the 3 before it (the gate's own limit is 1.0): room for the model's small error
LOOKBACK = 3            # quality_gates.FRAME_LOOKBACK
DOOR_HEAD = {"open_door": (0.0, 0.15, 0.15), "door_wave": (0.22, 0.15, 0.15)}      # measured (Nintendo tt50-52): the door acts walk him in / out, so the room camera model does not apply to them


def distance(a, b) -> float:
    from .quality_gates import framing_distance
    return framing_distance(a, b)


def shot_head(s: dict) -> tuple[float, float, float] | None:
    """the head box the gate will measure for this shot, None for shots the gate skips (inserts, explicit cameras) or that have no hero"""
    act = s.get("act") or {}
    if s.get("cam") or s.get("insert") or act.get("pins"):
        return None
    if act.get("kind") in DOOR_HEAD:
        return DOOR_HEAD[act["kind"]]
    if not s.get("build"):
        return None
    return head_box(s)


def neighbours(shots: list, i: int, heads: dict | None = None) -> list[tuple[int, tuple]]:
    """the head boxes of the LOOKBACK shots before shot i and the LOOKBACK after it (shots the gate compares with): measured ones (heads[j]) win over the planner's model"""
    out = []
    for rng in (range(i - 1, -1, -1), range(i + 1, len(shots))):
        n = 0
        for j in rng:
            h = (heads or {}).get(j) or shot_head(shots[j])
            if h is None:
                continue
            out.append((j, h))
            n += 1
            if n >= LOOKBACK:
                break
    return out


def clearance(shots: list, i: int, alt: dict, heads: dict | None = None, before_only: bool = False) -> float:
    """the smallest gate distance between shot i (with `alt`) and its neighbours (9.0 when it has none)"""
    h = head_box(dict(shots[i], alt=alt))
    if h is None:
        return 9.0
    ds = [distance(h, hn) for j, hn in neighbours(shots, i, heads) if not (before_only and j > i)]
    return min(ds) if ds else 9.0


def facing_key(alt: dict | None) -> tuple:
    """(size class, camera side, background zone) of an alt: the gate's same_zone fails two shots within 4 that share all three"""
    a = alt or {}
    yaw = float(a.get("yaw") or 0.0)
    return (a.get("fr"), a.get("camY"), (yaw > 0) - (yaw < 0), round(abs(yaw), 2))


def acceptable(shots: list, i: int, alt: dict) -> bool:
    """a slot shot i may take: not the look of its 2 neighbours either side (similar_shot) and not the size class + side + zone of any room shot within 4 either side (same_zone)"""
    from . import toon
    s = shots[i]
    hero = [j for j, o in enumerate(shots) if j == i or (o.get("build") and not o.get("cam") and not (o.get("act") or {}).get("pins"))]      # the gate counts HERO shots (inserts are not): 4 before / 4 after in that list
    k = hero.index(i)
    for j in hero[max(0, k - 4):k] + hero[k + 1:k + 5]:
        o = shots[j]
        if o.get("alt") and o["alt"].get("fr") is not None and facing_key(o["alt"]) == facing_key(alt):
            return False
    for j in (i - 2, i - 1, i + 1, i + 2):
        if 0 <= j < len(shots) and toon._similar(dict(s, alt=alt), shots[j]):
            return False
    return True


def ranked_slots(shots: list, i: int, heads: dict | None = None, before_only: bool = False, limit: int = 8) -> list[dict]:
    """the planner's slot list for shot i: every (size class, camera side, background zone, hero position) whose head box clears the neighbours, widest clearance first"""
    from . import toon
    out = []
    for c in toon.framing_pool():
        alt = toon.slot_alt(c)
        d = clearance(shots, i, alt, heads, before_only)
        if d >= CLASH_MARGIN and acceptable(shots, i, alt):
            out.append((d, alt))
    out.sort(key=lambda x: -x[0])
    return [a for _d, a in out[:limit]]


YAW_DOUBT = 0.8      # measured (Nintendo tt52 / tt53): the model's head box is exact for a camera on his left (yaw < 0) and off by up to ~2 gate units for a camera on his right close in (yaw > 0, fr .58): that side's clearance counts this much less


def next_slot(shots: list, i: int, heads: dict | None = None) -> dict | None:
    """the NEXT unused slot of shot i's planner list (the list is made now when the plan has none): slots already tried on this shot are never taken again; the first untried slot that clears both neighbours' boxes
    (the measured ones where known) wins, else the widest-clearing untried one; a list with nothing left is rebuilt against the measured boxes"""
    s = shots[i]
    slots = list(s.get("slots") or [])
    tried = set(s.get("tried") or [])
    cur = int(s.get("slot", 0)) if slots else -1
    if not slots:
        slots = [s.get("alt") or {}] + ranked_slots(shots, i, heads)
        cur = 0
    tried.add(cur)
    eff = lambda alt: clearance(shots, i, alt, heads) - (YAW_DOUBT if float(alt.get("yaw") or 0) > 0 and (alt.get("fr") or 0) > 0.5 else 0.0)
    best = None
    for k in list(range(cur + 1, len(slots))) + list(range(0, cur)):
        if k in tried or not acceptable(shots, i, slots[k]):
            continue
        d = eff(slots[k])
        if d >= CLASH_MARGIN:
            return {"alt": slots[k], "slots": slots, "slot": k, "tried": sorted(tried | {k})}
        if best is None or d > best[0]:
            best = (d, k)
    if best is None or best[0] <= 1.0:      # nothing left in the list clears: a fresh list against the measured boxes
        fresh = [a for a in ranked_slots(shots, i, heads) if a != s.get("alt") and float(a.get("yaw") or 0) <= 0 or a != s.get("alt") and (a.get("fr") or 0) <= 0.5]
        if fresh:
            return {"alt": fresh[0], "slots": [fresh[0]] + fresh[1:], "slot": 0, "tried": []}
        return {"alt": slots[best[1]], "slots": slots, "slot": best[1], "tried": sorted(tried | {best[1]})} if best else None
    return {"alt": slots[best[1]], "slots": slots, "slot": best[1], "tried": sorted(tried | {best[1]})}


def clashes(shots: list, heads: dict | None = None) -> list[tuple[int, int]]:
    """(shot, earlier shot) pairs the gate's same_framing would fail, from the planner's model: the head box of a shot within the thresholds of any of the 3 non-insert shots before it"""
    hs = [(i, (heads or {}).get(i) or shot_head(s)) for i, s in enumerate(shots)]
    hs = [(i, h) for i, h in hs if h is not None]
    out = []
    for n, (i, h) in enumerate(hs):
        for j, h2 in hs[max(0, n - LOOKBACK):n]:
            if distance(h, h2) <= 1.0:
                out.append((i, j))
                break
    return out
