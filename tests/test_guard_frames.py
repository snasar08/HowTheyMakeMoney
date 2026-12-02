"""Dec 1: pipeline/guard_frames.check on synthetic arrays (the video decode is monkeypatched)."""
import unittest
from unittest import mock

import numpy as np

from pipeline import guard_frames as G

FPS = 30.0
H, W = G.H, G.W


def picture(seed):
    """a detailed still: random blocks"""
    r = np.random.RandomState(seed)
    return np.kron(r.rand(H // 4, W // 3), np.ones((4, 3))).astype(np.float32)


def video(parts):
    """parts: list of (array_or_still, frames); stills get a tiny wobble so inner diff is small"""
    fr = []
    for pic, n in parts:
        for i in range(n):
            fr.append(np.clip(pic + (0.002 if i % 2 else 0), 0, 1) if pic.ndim == 2 else pic)
    return np.stack(fr)


def run(arr):
    with mock.patch.object(G, "read_frames", return_value=(arr, FPS)):
        return G.check("x.mp4")


class Guard(unittest.TestCase):
    def test_clean(self):
        v = video([(picture(1), 40), (picture(2), 40), (picture(3), 40), (picture(4), 40)])
        self.assertEqual(run(v), [])

    def test_short_shot(self):
        v = video([(picture(1), 40), (picture(2), 8), (picture(3), 40)])
        self.assertTrue(any(p.startswith("short shot") for p in run(v)))

    def test_empty_run(self):
        flat = np.full((H, W), 0.2, np.float32)
        v = video([(picture(1), 40), (flat, 12), (picture(2), 40)])
        self.assertTrue(any(p.startswith("empty") for p in run(v)))

    def test_short_blur_is_a_whip(self):
        flat = np.full((H, W), 0.2, np.float32)
        v = video([(picture(1), 40), (flat, 4), (picture(2), 40)])
        self.assertFalse(any(p.startswith("empty") for p in run(v)))

    def test_repeat(self):
        v = video([(picture(1), 40), (picture(2), 40), (picture(3), 40), (picture(1), 40)])
        self.assertTrue(any(p.startswith("repeat") for p in run(v)))

    def test_no_repeat_when_close(self):
        v = video([(picture(1), 20), (picture(2), 20), (picture(1), 40)])
        self.assertFalse(any(p.startswith("repeat") for p in run(v)))


if __name__ == "__main__":
    unittest.main()
