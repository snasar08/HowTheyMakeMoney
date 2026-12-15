"""Dec 15 (practice post 49631596639, billy 281): a camera that jumps inside one plan cut (fit / swing switches, follow whip) is read by guard_frames as a hard cut and
leaves 7-12 frame 'short shots'. The same total move spread over several frames (worldpic.ts camAt averages the raw camera over +-6 frames of one cut) is not a cut.
The detector and its thresholds are untouched: this pins what it does with a jump and with a smoothed jump."""
import unittest

import numpy as np

from pipeline import guard_frames as G
from tests.test_guard_frames import picture


def pan(a, b, k):
    """picture a slid toward b by share k (a camera moving between two framings)"""
    return ((1 - k) * a + k * b).astype(np.float32)


def seq(ramp):
    A, B = picture(1), picture(2)
    fr = [A] * 40
    if ramp == 1:
        fr += [B] * 40
    else:
        fr += [pan(A, B, (i + 1) / ramp) for i in range(ramp)] + [B] * (40 - ramp)
    return np.stack([np.clip(f + (0.002 if i % 2 else 0), 0, 1) for i, f in enumerate(fr)])


class CameraJump(unittest.TestCase):
    def test_one_frame_jump_is_a_cut(self):
        spans, shots = G.segments(seq(1))
        self.assertEqual(len(spans), 1)

    def test_smoothed_jump_is_not_a_cut(self):
        spans, shots = G.segments(seq(10))
        self.assertEqual(spans, [])
        self.assertEqual(len(shots), 1)

    def test_two_jumps_nine_frames_apart_leave_a_short_shot(self):
        A, B, C = picture(1), picture(2), picture(3)
        fr = np.stack([A] * 30 + [B] * 9 + [C] * 30)
        spans, shots = G.segments(fr)
        self.assertTrue(any(b - a < G.MIN_SHOT for a, b in shots))


if __name__ == "__main__":
    unittest.main()
