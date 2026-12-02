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


if __name__ == "__main__":
    unittest.main()
