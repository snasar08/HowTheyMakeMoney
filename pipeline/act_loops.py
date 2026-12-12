"""Dec 12 (L32, new-topic test 48974605009: osaka / dolly / kelly = 61 idle frames, most of them a ONE-SHOT act - a swing, a kick, a throw - that moves for 1 - 3 s and then holds its last pose while the cut keeps going).
An act whose pose at time b is (nearly) the pose at time a REPEATS: acts/index.ts plays t' = a + (t - a) mod (b - a) for t >= a, so the hands keep doing the act's own work (the next stroke, the next kick) with no jump at the seam.
This module finds (a, b) from the act's own pose trace (probe.ts `trace`: both hands in the body frame + the root at 30 Hz, `python -m pipeline.act_motion calibrate` with CAL_TRACE=1) and checks that a table row says the loop is seamless:
  gap(a, b) = the largest distance between the two poses (each hand, the root) - under SEAM_MAX (0.12 m) no one sees the seam; the loop must also keep both hands working (arm path over every 0.6 s window >= ARM_MIN, the gate's own 0.18 m).
  find(trace) -> {"a", "b", "gap", "moving"} or None (no seamless loop: the act stays a one-shot and the planner avoids it for a long cut)"""
from __future__ import annotations

import math

FPS = 30
SEAM_MAX = 0.12      # m: the hands (body frame) and the root differ by less than this between the end and the start of a loop
ARM_MIN = 0.18       # m of hand path in every 0.6 s window of the loop (the gate's idle threshold)
MIN_LEN = 0.9        # s: a loop is at least this long (shorter ones read as a twitch)
MAX_LEN = 4.2


def _d(p, q, i) -> float:
    return math.dist(p[i:i + 3], q[i:i + 3])


def gap(row_a: list, row_b: list) -> float:
    """row = [t, lx, ly, lz, rx, ry, rz, px, py, pz]"""
    return max(_d(row_a, row_b, 1), _d(row_a, row_b, 4), _d(row_a, row_b, 7))


def arm_path(trace: list, i0: int, i1: int, step: int = 5) -> float:
    """hand path (the larger of the two hands) over trace rows i0..i1, sampled every `step` rows (0.15 s: the gate's five samples of a 0.6 s window)"""
    best = 0.0
    for j in (1, 4):
        path = sum(math.dist(trace[k][j:j + 3], trace[k - step][j:j + 3]) for k in range(i0 + step, i1 + 1, step))
        best = max(best, path)
    return best


def moving_share(trace: list, i0: int, i1: int) -> float:
    """share of the 0.6 s windows inside rows i0..i1 whose arm path is >= ARM_MIN (the loop's own idle share; windows wrap around the seam)"""
    n = i1 - i0
    if n < 18:
        return 0.0
    ok = tot = 0
    for k in range(0, n, 3):
        rows = [trace[i0 + (k + s) % n] for s in range(0, 19, 5)]
        a = max(sum(math.dist(rows[s][j:j + 3], rows[s - 1][j:j + 3]) for s in range(1, len(rows))) for j in (1, 4))
        tot += 1
        ok += a >= ARM_MIN
    return ok / tot if tot else 0.0


def find(trace: list, a_max: float = 1.6) -> dict | None:
    """the seamless loop with the best moving share (then the smallest gap, then the shortest): start a in [0, a_max], length MIN_LEN..MAX_LEN"""
    best = None
    ia_max = min(len(trace) - 1, int(a_max * FPS))
    for ia in range(0, ia_max + 1, 2):
        for ib in range(ia + int(MIN_LEN * FPS), min(len(trace), ia + int(MAX_LEN * FPS) + 1), 1):
            g = gap(trace[ia], trace[ib])
            if g > SEAM_MAX:
                continue
            ms = moving_share(trace, ia, ib)
            key = (round(ms, 2), -round(g, 2), -(ib - ia))
            if best is None or key > best[0]:
                best = (key, ia, ib, g, ms)
    if not best:
        return None
    _, ia, ib, g, ms = best
    return {"a": round(trace[ia][0], 2), "b": round(trace[ib][0], 2), "gap": round(g, 3), "moving": round(ms, 2)}
