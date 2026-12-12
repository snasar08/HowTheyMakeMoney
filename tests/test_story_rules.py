"""Dec 10 story-first script rules (pipeline.script_check.story_problems) + the retention comparison line."""
import json
import unittest
from pathlib import Path

from pipeline.script_check import check, story_problems, headline_number

ROOT = Path(__file__).resolve().parent.parent
ANGLE = "Shows the draft-night TV ad that hid the pick, not the usual contract story."


def story(sentences, **kw):
    """One scene per sentence; scene 2 is the twist unless overridden."""
    s = {"id": "300", "title": "A Taco Bell Ad Hid Pick 41: Now $264 Million", "name_card": "Nikola Jokic", "angle": ANGLE,
         "story_rules": "dec10", "loop": "So next time someone says no, remember:", "description": "Pick 41. 264 million dollars.",
         "sources": [], "scenes": [{"narration": t} for t in sentences]}
    s["scenes"][2]["twist"] = True
    s.update(kw)
    return s


GOOD = ["A Taco Bell ad hid a future MVP.", "But the TV showed a burrito commercial.", "His name was a tiny ticker.",
        "Denver took him 41st.", "The ad is forgotten. The MVP is not."]


class StoryRules(unittest.TestCase):
    def test_good_script_passes(self):
        self.assertEqual(story_problems(story(GOOD)), [])

    def test_angle_required(self):
        self.assertTrue(any("angle" in p for p in story_problems(story(GOOD, angle=""))))

    def test_hook_must_not_give_title_number(self):
        s = story(["A 264 million dollar deal hid a future MVP, but nobody saw it."] + GOOD[1:])
        self.assertTrue(any("title's number" in p for p in story_problems(s)))
        self.assertEqual(headline_number("Pick 41: Now $264 Million"), 264e6)
        self.assertEqual(headline_number("Why the Mets Pay Skubal Until 2046"), 2046)

    def test_hook_needs_open_loop(self):
        s = story(["A Taco Bell ad aired during a draft."] + GOOD[1:])
        self.assertTrue(any("opens no loop" in p for p in story_problems(s)))
        s = story(["Did the Taco Bell ad air during the draft?"] + GOOD[1:])
        self.assertFalse(any("opens no loop" in p for p in story_problems(s)))

    def test_quiz_template_hooks_banned(self):
        for hook in ("What if a Taco Bell ad hid a future MVP?", "What makes a cadet worth a record?", "Have you ever seen a pick hidden?", "Imagine a Taco Bell ad that hid an MVP, but why?"):
            self.assertTrue(any("quiz template" in p for p in story_problems(story([hook] + GOOD[1:]))), hook)

    def test_banned_templates_in_hook_and_title(self):
        for hook in ("From a grocery bagger to a star, but why?", "Did you know he was a cadet?", "Meet the man who hid it, but how?",
                     "Here's why he hid it, but nobody asks.", "This is how he hid it, yet nobody saw.", "He is worth $5 million, but why?"):
            self.assertTrue(any("banned template" in p for p in story_problems(story([hook] + GOOD[1:]))), hook)
        for title in ("From Bagging Groceries to $232.5 Million", "How Nike Makes Money", "Jokic's Net Worth Explained", "Nike Is Worth $46 Billion"):
            self.assertTrue(any("title uses the banned" in p for p in story_problems(story(GOOD, title=title))), title)

    def test_subject_name_plus_number_opening(self):
        s = story(["Nikola Jokic went 41st, but nobody cared."] + GOOD[1:])
        self.assertTrue(any("name + a number" in p for p in story_problems(s)))
        s = story(["You're Nikola Jokic, picked 41st, but nobody cared."] + GOOD[1:])
        self.assertTrue(any("name + a number" in p for p in story_problems(s)))

    def test_one_then_max(self):
        s = story(GOOD[:3] + ["Then he won MVP.", "Then he signed. The ad is forgotten, the MVP is not."])
        self.assertTrue(any("'Then'" in p for p in story_problems(s)))
        s = story(GOOD[:3] + ["Then he won MVP.", "Next he signed. The ad is forgotten, the MVP is not."])
        self.assertFalse(any("'Then'" in p for p in story_problems(s)))

    def test_exactly_one_twist_not_first(self):
        s = story(GOOD)
        s["scenes"][3]["twist"] = True
        self.assertTrue(any("need exactly 1" in p for p in story_problems(s)))
        s = story(GOOD)
        s["scenes"][2].pop("twist")
        self.assertTrue(any("need exactly 1" in p for p in story_problems(s)))
        s = story(GOOD)
        s["scenes"][2].pop("twist")
        s["scenes"][0]["twist"] = True
        self.assertTrue(any("first scene" in p for p in story_problems(s)))

    def test_ending_loops_back_or_is_twist(self):
        s = story(GOOD[:4] + ["Denver is happy."])
        self.assertTrue(any("ending shares no key word" in p for p in story_problems(s)))
        s["scenes"][2].pop("twist")
        s["scenes"][4]["twist"] = True          # a twist ending is allowed
        self.assertEqual(story_problems(s), [])

    def test_sentence_cap_and_filler_ending(self):
        long = "The ad ran while the " + " ".join(["draft"] * 14) + " went on."
        self.assertTrue(any("over 14 words" in p for p in story_problems(story(GOOD[:3] + [long, GOOD[4]]))))
        for end in ("Not bad for a kid from Serbia.", "And the rest is history, as the ad faded."):
            self.assertTrue(any("filler ending" in p for p in story_problems(story(GOOD[:4] + [end]))), end)

    def test_blocking_only_when_tagged(self):
        bad = story(GOOD, angle="")
        sc, issues = check(bad)
        self.assertLess(sc, 75)
        self.assertTrue(any("STORY RULE" in i for i in issues))
        bad.pop("story_rules")
        self.assertFalse(any("STORY RULE" in i for i in check(bad)[1]))

    def test_tagged_ready_scripts_pass(self):
        bad = {}
        for p in sorted((ROOT / "content" / "scripts").glob("*.json")):
            s = json.loads(p.read_text(encoding="utf-8"))
            if s.get("story_rules") == "dec10" and s.get("status") in ("ready", "delivered"):
                probs = story_problems(s) + [i for i in check(s)[1] if i.startswith("numbers said")]
                if probs:
                    bad[p.name] = probs
        self.assertEqual(bad, {})


class RetentionCompare(unittest.TestCase):
    def test_dec10_line(self):
        from pipeline.retention import story_compare_lines
        rows = [{"video": "a", "stayed_pct": 70.0, "tags": {"story_rules": "dec10"}}, {"video": "b", "stayed_pct": 66.0, "tags": {"story_rules": "dec10"}},
                {"video": "c", "stayed_pct": 50.0, "tags": {}}]
        line = story_compare_lines(rows)[0]
        self.assertIn("68.0", line)
        self.assertIn("58", line)
        self.assertEqual(story_compare_lines([rows[2]])[0].count("no dec10"), 1)


if __name__ == "__main__":
    unittest.main()
