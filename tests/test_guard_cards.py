import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from pipeline import guard_cards  # noqa: E402


class GuardCards(unittest.TestCase):
    def test_all_ready_scripts_have_no_problems(self):
        bad = {}
        for p in sorted((ROOT / "content" / "scripts").glob("*.json")):
            s = json.loads(p.read_text(encoding="utf-8"))
            if s.get("status") != "ready" or not isinstance(s.get("scenes"), list):
                continue
            try:
                probs = guard_cards.check(guard_cards.plan_for_script(s))
            except Exception as e:  # noqa: BLE001
                probs = [f"plan failed: {e}"]
            if probs:
                bad[p.name] = probs
        self.assertEqual(bad, {})

    def test_detects_duplicates_and_early_comment(self):
        shots = [{"a": 0, "n": 30, "cards": [{"text": "1989"}], "pops": [{"text": "1989"}], "things": []},
                 {"a": 30, "n": 30, "cards": [{"text": "COMMENT BELOW"}], "things": []}]
        probs = guard_cards.check({"plan": {"scenes": []}, "ah": {"shots": shots}})
        self.assertTrue(any("2x" in x for x in probs) and any("comment" in x for x in probs))

    def test_motif_callback_only_in_last_end_shot(self):
        ball = {"name": "baseball", "at": [0.55, 0.85, 0.55]}
        shots = [{"a": 0, "n": 40, "things": []},
                 {"a": 40, "n": 40, "outro": True, "things": [dict(ball)]},
                 {"a": 80, "n": 40, "outro": True, "things": [dict(ball, motif=True)]}]
        probs = guard_cards.check({"plan": {"scenes": []}, "ah": {"shots": shots}})
        self.assertTrue(any("shot 1" in x and "end shot" in x for x in probs))
        self.assertFalse(any("shot 2" in x and "end shot" in x for x in probs))


if __name__ == "__main__":
    unittest.main()
