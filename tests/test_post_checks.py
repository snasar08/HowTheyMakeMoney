"""Dec 15: pipeline/post_checks (the post-time audio + timeline checks the style gate now runs) and the breath gap between scenes."""
import json
import tempfile
import unittest
from pathlib import Path

import numpy as np

from pipeline import audio_check, post_checks as pc


class TailSilence(unittest.TestCase):
    def test_tail(self):
        sr = 24000
        t = np.arange(sr * 2) / sr
        a = (0.3 * np.sin(2 * np.pi * 200 * t)).astype(np.float32)
        a[int(1.5 * sr):] = 0
        self.assertAlmostEqual(audio_check.tail_silence(a, sr), 0.5, delta=0.05)
        self.assertEqual(audio_check.tail_silence(a[: int(1.4 * sr)], sr), 0.0)

    def test_gap_makes_a_breath(self):
        """two 5 s lines joined with BREATH_GAP of silence are two runs for audio_check (was one 9.5 s run with 0.06 s)"""
        from pipeline.render import BREATH_GAP
        sr = 24000
        t = np.arange(int(sr * 5)) / sr
        line = (0.3 * np.sin(2 * np.pi * 200 * t)).astype(np.float32)

        def longest(gap):
            v = np.concatenate([line, np.zeros(int(gap * sr), np.float32), line])
            sil, fr = audio_check._silence_mask(v, sr)
            breaks = np.zeros_like(sil)
            for a, b in audio_check._runs(sil, True):
                if b - a >= max(1, int(round(audio_check.PAUSE_MIN / fr))):
                    breaks[a:b] = True
            return max((b - a) * fr for a, b in audio_check._runs(breaks, False))
        self.assertGreater(longest(0.06), 8.0)
        self.assertLess(longest(BREATH_GAP), 6.0)


class Checks(unittest.TestCase):
    def test_audio_fails(self):
        self.assertEqual(pc.audio_fails({"longest_breath": 7.9, "clipped_pct": 0.0}), [])
        self.assertEqual([x["rule"] for x in pc.audio_fails({"longest_breath": 9.52, "clipped_pct": 0.1})], ["one_breath", "audio_clipping"])

    def test_timeline(self):
        self.assertEqual(pc.timeline_fails([146, 129, 132], [148, 131, 135]), [])      # the by-design +2..3 pad
        self.assertEqual(len(pc.timeline_fails([150], [140])), 1)
        f = pc.timeline_fails([135, 146, 139, 99, 269], [150, 148, 142, 103, 258])
        self.assertEqual(len(f), 2)
        self.assertEqual(pc.timeline_fails([1, 2], [1])[0]["rule"], "plan_timeline")

    def test_merge(self):
        with tempfile.TemporaryDirectory() as d:
            pre = str(Path(d) / "g_")
            (Path(d) / "g_gates.json").write_text(json.dumps({"ok": True, "fails": [], "summary": {}}))
            v = {"ok": True, "fails": [], "summary": {}}
            self.assertEqual(pc.merge(pre, {"name": "x"}, v), [])                      # no voice key: nothing to merge
            add = pc.merge(pre, {"name": "x", "voice": "281"}, v)                     # voiced reel, no file: fails
            self.assertEqual(add[0]["rule"], "post_checks_missing")
            self.assertFalse(v["ok"])
            v2 = {"ok": True, "fails": [], "summary": {}}
            Path(pre + "post_checks.json").write_text(json.dumps({"fails": [{"rule": "one_breath", "detail": "9.5s"}]}))
            self.assertEqual([x["rule"] for x in pc.merge(pre, {"name": "x", "voice": "281"}, v2)], ["one_breath"])
            self.assertFalse(json.loads((Path(d) / "g_gates.json").read_text())["ok"])
            Path(pre + "post_checks.json").write_text(json.dumps({"fails": []}))
            v3 = {"ok": True, "fails": [], "summary": {}}
            self.assertEqual(pc.merge(pre, {"name": "x", "voice": "281"}, v3), [])
            self.assertTrue(v3["ok"])


if __name__ == "__main__":
    unittest.main()
