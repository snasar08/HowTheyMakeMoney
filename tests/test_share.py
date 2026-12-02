import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from pipeline import run as R


class ShareRule(unittest.TestCase):
    def test_boost_shares_not_starves(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            for i in range(10):
                for fmt, score in (("famous", 95), ("whatif", 85), ("story", 86)):
                    (d / f"{fmt}{i:02}.json").write_text(json.dumps(
                        {"status": "ready", "format": fmt, "score": score - i, "visual_style": "lowpoly"}))
            with mock.patch.object(R, "SCRIPTS", d), \
                 mock.patch.object(R, "_weights", return_value={"famous": 1.4, "whatif": 0.3}):
                order = [p.stem.rstrip("0123456789") for p in R.ready_scripts([("famous", "lowpoly")] * 6)]
        first = order[:12]
        self.assertIn("whatif", first[:3])                      # starved format comes back fast
        self.assertGreaterEqual(first.count("whatif"), 3)       # weak format still gets love (floor)
        self.assertGreater(first.count("famous"), first.count("whatif"))  # boost still counts
        self.assertTrue(all(a != b for a, b in zip(first, first[1:])))   # never twice in a row

    def test_pov_posts_soon_without_starving_others(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            for i in range(8):
                for fmt, score in (("famous", 95), ("whatif", 85), ("story", 86), ("pov", 80)):
                    (d / f"{fmt}{i:02}.json").write_text(json.dumps(
                        {"status": "ready", "format": fmt, "score": score - i, "visual_style": "lowpoly"}))
            with mock.patch.object(R, "SCRIPTS", d),                  mock.patch.object(R, "_weights", return_value={"famous": 1.4}):
                order = [p.stem.rstrip("0123456789") for p in R.ready_scripts([("famous", "lowpoly")] * 6)]
        first = order[:12]
        self.assertIn("pov", first[:3])                          # new format comes in fast
        self.assertGreaterEqual(first.count("pov"), 2)
        self.assertGreaterEqual(first.count("whatif"), 2)        # and nobody is starved
        self.assertTrue(all(a != b for a, b in zip(first, first[1:])))
        self.assertEqual(R.STARTING_WEIGHT["pov"], 1.0)
        self.assertIn("pov", R.FORMATS)

    def test_athlete_money_gets_half_nobody_starved(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            for i in range(12):
                for fmt, mode, outfit, score in (("famous", None, "kit", 90), ("story", "plan", "kit", 88), ("famous", None, "tee", 92),
                                                 ("whatif", None, None, 85), ("story", "history", None, 86), ("pov", None, None, 80)):
                    (d / f"{fmt}{mode or ''}{outfit or ''}{i:02}.json").write_text(json.dumps(
                        {"status": "ready", "format": fmt, "story_mode": mode, "score": score - i, "visual_style": "lowpoly",
                         "hero": {"outfit": outfit} if outfit else {}}))
            with mock.patch.object(R, "SCRIPTS", d), mock.patch.object(R, "_weights", return_value={"famous": 1.4, "whatif": 0.7}):
                order = [p.stem.rstrip("0123456789") for p in R.ready_scripts([("whatif", "lowpoly")])][:28]
        ath = sum(1 for x in order if x.endswith("kit"))
        self.assertGreaterEqual(ath, 11)  # ~half; a few under 14 because two formats never repeat back to back
        self.assertLessEqual(ath, 15)
        for lane in ("whatif", "pov", "storyhistory", "famoustee"):
            self.assertGreaterEqual(order.count(lane), 2, lane)    # every lane keeps a share

    def test_lane_of_finds_athletes_and_dry_pools_do_not_stall(self):
        self.assertEqual(R.lane_of({"format": "famous", "hero": {"outfit": "kit"}}), "famous-athlete")
        self.assertEqual(R.lane_of({"format": "famous", "hero": {"outfit": "tee"}, "slug": "famous-scottie-scheffler",
                                    "name_card": "Scottie Scheffler", "name_sub": "PGA Tour golfer"}), "famous-athlete")
        self.assertEqual(R.lane_of({"format": "famous", "hero": {"outfit": "suit"}, "name_card": "Oprah Winfrey"}), "famous")
        self.assertEqual(R.lane_of({"format": "story", "story_mode": "history", "hero": {"outfit": "kit"}}), "story")
        for fmts in (("famous",), ("whatif", "pov"), ("famous", "whatif")):   # athlete-only, no athlete, both: all scripts come out once
            with tempfile.TemporaryDirectory() as d:
                d = Path(d)
                n = 0
                for i, fmt in enumerate(fmts * 3):
                    (d / f"{fmt}{i}.json").write_text(json.dumps({"status": "ready", "format": fmt, "score": 80 - i, "visual_style": "lowpoly",
                                                                  "hero": {"outfit": "kit"} if fmt == "famous" else {}}))
                    n += 1
                with mock.patch.object(R, "SCRIPTS", d), mock.patch.object(R, "_weights", return_value={}):
                    self.assertEqual(len(R.ready_scripts([])), n)


if __name__ == "__main__":
    unittest.main()
