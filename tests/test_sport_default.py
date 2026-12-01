"""Nov 28: athletes play their sport by default (pipeline/ah_actions sport families + toon.ah_default_blocked).
Run: python -m pytest -q tests/test_sport_default.py"""
import contextlib
import io
import json
import unittest
from pathlib import Path

from pipeline import ah_actions as A
from pipeline import toon

ROOT = Path(__file__).resolve().parent.parent
ALL_FAMILY = {a for fam in A.SPORT_FAMILY.values() for a in fam} | {"trophy_lift"}


class Approved:
    """context manager: pretend exactly these kinds are in approved.json"""
    def __init__(self, kinds):
        self.kinds = set(kinds)

    def __enter__(self):
        self.old = A._APPROVED
        A._APPROVED = self.kinds

    def __exit__(self, *a):
        A._APPROVED = self.old


def shots_for(slug_prefix, kinds):
    path = next((ROOT / "content" / "scripts").glob(slug_prefix + "-*.json"))
    script = json.loads(path.read_text(encoding="utf-8"))
    with Approved(kinds), contextlib.redirect_stdout(io.StringIO()):
        plan = toon.make_plan(script, None)
        shots = toon.ah_shots(plan)
    return plan, shots


class Names(unittest.TestCase):
    def test_family_names_are_exact(self):
        fam = A.SPORT_FAMILY
        self.assertEqual(fam["basketball"], ["dribble", "shoot", "dunk", "layup", "block"])
        self.assertEqual(fam["tennis"], ["tennis_serve", "tennis_forehand", "tennis_backhand"])
        self.assertEqual(fam["golf"], ["golf_swing", "golf_putt"])
        self.assertEqual(fam["soccer"], ["kick", "soccer_dribble", "header", "goal_celebrate"])
        self.assertEqual(fam["nfl"], ["qb_throw", "touchdown", "football_catch"])
        self.assertEqual(fam["baseball"], ["bat_swing", "pitch"])
        self.assertEqual(fam["hockey"], ["hockey_shot", "hockey_skate"])
        self.assertEqual(fam["boxing"], ["punch", "boxing_combo"])
        self.assertEqual(fam["racing"], ["race_car"])
        self.assertEqual(fam["gymnastics"], ["gym_flip"])
        self.assertEqual(fam["track"], ["sprint", "sprint_finish"])
        self.assertEqual(fam["swim"], ["swim"])
        self.assertEqual(A.ANY_SPORT_ACTS, ["trophy_lift"])

    def test_every_family_act_has_table_entries(self):
        for sport, acts in A.SPORT_FAMILY.items():
            for act in acts:
                self.assertIn(act, A.ACTS, act)
                self.assertIn(act, A.ACT_POSE, act)
                self.assertIn(act, A.ACT_OWN_PROPS, act)
                self.assertEqual(A.ACT_VIEW.get(act), "wide", act)
                allowed, default = A.ACT_SET[act]
                self.assertEqual(default, A.SPORT_SET[sport], act)
                self.assertIn(default, allowed, act)

    def test_sets_match_the_brief(self):
        self.assertEqual(A.ACT_SET["tennis_forehand"][1], "tennis")
        self.assertEqual(A.ACT_SET["golf_putt"][1], "golf")
        self.assertEqual(A.ACT_SET["hockey_shot"][1], "rink")
        self.assertEqual(A.ACT_SET["boxing_combo"][1], "ring")
        self.assertEqual(A.ACT_SET["gym_flip"][1], "gym")
        self.assertEqual(A.ACT_SET["swim"][1], "pool")
        self.assertEqual(A.ACT_SET["soccer_dribble"][1], "pitch")
        self.assertEqual(A.ACT_SET["football_catch"][1], "gridiron")

    def test_line_picker_never_returns_unapproved_family_acts(self):
        with Approved({"dribble"}):
            self.assertIsNone(A.pick_act("He dunks it.", [], "court", "happy", None, []))


class Detect(unittest.TestCase):
    def test_sports(self):
        d = A.detect_sport
        self.assertEqual(d("Coco Gauff US Open champion", ["coco", "gauff"]), "tennis")
        self.assertEqual(d("Alex Ovechkin Washington Capitals left winger"), "hockey")
        self.assertEqual(d("Canelo boxing champion"), "boxing")
        self.assertEqual(d("Simone Biles gymnast"), "gymnastics")
        self.assertEqual(d("Brock Purdy San Francisco 49ers quarterback"), "nfl")
        self.assertEqual(d("Scottie Scheffler PGA Tour golfer"), "golf")
        self.assertEqual(d("Max Verstappen four-time F1 champion"), "racing")
        self.assertEqual(d("Michael Phelps swimmer"), "swim")
        self.assertEqual(d("x", ["tiger", "woods"]), "golf")

    def test_not_athletes(self):
        d = A.detect_sport
        self.assertIsNone(d("Gordon Ramsay Chef and TV star", ["gordon", "ramsay"], "he tried out for Rangers football", {"pitch"}, True))
        self.assertIsNone(d("Jensen Huang Nvidia co-founder and CEO"))
        self.assertIsNone(d("IShowSpeed YouTuber and streamer"))

    def test_fallbacks_for_athletes_without_a_role_line(self):
        self.assertEqual(A.detect_sport("", [], "she hits a forehand", set(), True), "tennis")
        self.assertEqual(A.detect_sport("", [], "nothing sporty", {"court"}, True), "basketball")
        self.assertIsNone(A.detect_sport("", [], "nothing sporty", {"court"}, False))

    def test_roles(self):
        self.assertEqual(A.detect_role("Nvidia co-founder and CEO"), "coder")
        self.assertEqual(A.detect_role("YouTuber and streamer"), "gamer")
        self.assertEqual(A.detect_role("YouTuber"), "creator")
        self.assertEqual(A.detect_role("singer and founder"), "musician")
        self.assertIsNone(A.detect_role("Chef and TV star"))
        self.assertIsNone(A.detect_role("Amazon founder"))


class Rotation(unittest.TestCase):
    def run_seq(self, sport, kinds, n=10, line="He plays on."):
        used, prev, out = {}, None, []
        with Approved(kinds):
            for _ in range(n):
                prev = A.default_act(sport, None, prev, used, line)
                out.append(prev)
        return out

    def test_rotates_without_repeats(self):
        seq = self.run_seq("basketball", ALL_FAMILY, 10)
        self.assertNotIn(None, seq)
        self.assertTrue(all(a != b for a, b in zip(seq, seq[1:])))
        self.assertEqual(set(seq), set(A.SPORT_FAMILY["basketball"]))          # every family act shows up

    def test_one_approved_act_alternates_with_a_plain_scene(self):
        seq = self.run_seq("tennis", {"tennis_serve"}, 6)
        self.assertEqual(seq, ["tennis_serve", None, "tennis_serve", None, "tennis_serve", None])

    def test_unapproved_acts_drop_out(self):
        self.assertEqual(set(self.run_seq("hockey", {"dribble"}, 4)), {None})
        seq = self.run_seq("tennis", {"tennis_serve", "tennis_backhand"}, 6)
        self.assertNotIn("tennis_forehand", seq)
        self.assertNotIn(None, seq)

    def test_only_own_sport(self):
        seq = self.run_seq("tennis", ALL_FAMILY, 12)
        self.assertTrue(set(seq) <= set(A.SPORT_FAMILY["tennis"]))

    def test_trophy_line_gets_trophy_lift_when_approved(self):
        used = {}
        with Approved(ALL_FAMILY):
            self.assertEqual(A.default_act("golf", None, None, used, "Then in 1997, he wins the Masters at twenty-one."), "trophy_lift")
            # never back to back, never more than twice
            self.assertNotEqual(A.default_act("golf", None, "trophy_lift", used, "He won the title."), "trophy_lift")
            self.assertEqual(A.default_act("golf", None, None, used, "He won the title."), "trophy_lift")
            self.assertNotEqual(A.default_act("golf", None, None, used, "He won another title."), "trophy_lift")
        with Approved({"golf_swing"}):
            self.assertEqual(A.default_act("golf", None, None, {}, "He wins the Masters."), "golf_swing")   # not approved: plays instead

    def test_trophy_line_words(self):
        self.assertTrue(A.trophy_line("She won 11 Olympic medals."))
        self.assertTrue(A.trophy_line("That passed Gretzky for the most goals record."))
        self.assertFalse(A.trophy_line("He has won about 70 million dollars in prize money."))
        self.assertFalse(A.trophy_line("The money was never the trophies."))
        self.assertFalse(A.trophy_line("Imagine you win the title."))

    def test_role_acts_only_after_a_plain_scene(self):
        with Approved({"gaming", "post_video", "code_screens", "sing_stage", "guitar"}):
            used, prev, out = {}, None, []
            for _ in range(6):
                prev = A.default_act(None, "gamer", prev, used, "x")
                out.append(prev)
        self.assertEqual(out[1::2], [None, None, None])
        self.assertEqual(out[0::2][0], "gaming")
        self.assertNotEqual(out[0], out[2])
        with Approved({"gaming"}):
            self.assertIsNone(A.default_act(None, "chef", None, {}, "x"))     # a chef has no act family


class Blockers(unittest.TestCase):
    def blocked(self, line, things=(), want=None, sc=None):
        return toon.ah_default_blocked(line, list(things), want, sc or {})

    def test_the_hero_may_play(self):
        for line in ("Then at 19, you beat Aryna Sabalenka to win the US Open.", "Now he has 74 million dollars in prize money.",
                     "In 2026 he swings his golf club past Tiger's money record.", "He scored goal number 895.", "Then came April 2025."):
            self.assertIsNone(self.blocked(line), line)

    def test_numbers_dates_and_money_do_not_block(self):
        # round 2: a year, a ratio or a money figure is shown by a sign; the hero keeps playing
        for line in ("But under ten percent of his earnings is prize money.", "In 2019 she won again.",
                     "Simone Biles made 11 million dollars, zero from prizes.", "Turns out, the money was never the trophies."):
            self.assertIsNone(self.blocked(line), line)

    def test_pictures_the_line_names_win(self):
        for line in ("Alex Ovechkin's mom won 2 Olympic golds, in basketball.",
                     "But as a kid, he sold ice pops on a bus route.",
                     "Tiger Woods signs a 40 million dollar Nike deal at twenty.",
                     "So the 49ers gave him a five year extension.",
                     "He scrubbed plates there on the night shift.",
                     "Then he quit football for a frying pan.",
                     "She first tried gymnastics at age six, on a day-care trip.",
                     "Imagine you buy a house."):
            self.assertIsNotNone(self.blocked(line), line)

    def test_other_acts_and_script_flags(self):
        self.assertIsNotNone(self.blocked("x", want="film_camera"))
        self.assertIsNone(self.blocked("He plays.", want="tennis_serve"))
        self.assertIsNotNone(self.blocked("He plays.", sc={"act": "none"}))
        self.assertIsNotNone(self.blocked("He plays.", sc={"hide": True}))
        self.assertIsNotNone(self.blocked("He plays.", things=["laptop"]))


class Plans(unittest.TestCase):
    def acts(self, prefix, kinds):
        plan, shots = shots_for(prefix, kinds)
        res = []
        for c in plan["scenes"]:
            ss = [s for s in shots if c["a"] <= s["a"] < c["a"] + c["n"]]
            act = next(((s.get("act") or {}).get("kind") for s in ss if s.get("act")), None)
            res.append((act, ss[0]["set"], c.get("text") or c.get("line")))
        return res

    def test_tennis_hero_plays_tennis_in_most_scenes(self):
        res = self.acts("138", ALL_FAMILY | {"count_cash", "sign_contract"})
        n = sum(1 for a, _, _ in res if a)
        self.assertGreaterEqual(n / len(res), 0.6, res)
        for a, st, line in res:
            if a:
                self.assertIn(a, set(A.SPORT_FAMILY["tennis"]) | {"trophy_lift"}, line)
                self.assertEqual(st, "tennis", line)       # even the stage scene plays on the court
        self.assertTrue(all(x[0] != y[0] or x[0] is None for x, y in zip(res, res[1:])))

    def test_today_only_approved_acts_play(self):
        res = self.acts("138", {"tennis_serve"})
        # Nov 29 (85b351d): a stat line with a card or figure and no other act gets a number-reaction gesture, never a sport act
        self.assertTrue(set(a for a, _, _ in res) <= {None, "tennis_serve"} | set(A.REACT_ACTS))
        self.assertGreaterEqual(sum(1 for a, _, _ in res if a), 2)

    def test_no_foreign_sport_acts_and_no_acts_on_family_lines(self):
        for prefix, sport in (("168", "gymnastics"), ("184", "hockey"), ("182", "nfl"), ("173", "boxing"), ("183", "golf")):
            for a, st, line in self.acts(prefix, ALL_FAMILY | {"count_cash", "sign_contract"}):
                if A.act_sports(a):                                # a sport act must be the hero's own sport
                    self.assertIn(sport, A.act_sports(a), (a, line))
                if "mom" in line.lower().split() or "ice pops" in line:
                    # the hero never plays his sport on a family line; since Nov 29 he may only point / react at the line's number card
                    self.assertTrue(a is None or a in A.REACT_ACTS, line)

    def test_a_chef_and_a_ceo_stay_close_to_before(self):
        res = self.acts("186", ALL_FAMILY | {"count_cash"})
        self.assertEqual([a for a, _, _ in res if a and a not in A.REACT_ACTS], ["count_cash"])   # only the money line acts; stat lines (card/figure) get a reaction gesture (Nov 29)
        self.assertGreaterEqual([a for a, _, _ in res].count(None), 2)
        res = self.acts("185", ALL_FAMILY | {"count_cash", "code_screens"})
        self.assertLessEqual(sum(1 for a, _, _ in res if a and a not in A.REACT_ACTS), 3)
        self.assertFalse(any(a in ALL_FAMILY for a, _, _ in res))

    def test_non_famous_formats_are_untouched(self):
        ctx_formats = set()
        for p in (ROOT / "content" / "scripts").glob("0[0-4]*.json"):
            if json.loads(p.read_text(encoding="utf-8")).get("format") != "famous":
                with contextlib.redirect_stdout(io.StringIO()):
                    c = toon.ah_context(toon.make_plan(json.loads(p.read_text(encoding="utf-8")), None))
                self.assertIsNone(c["sport"], p.name)
                self.assertIsNone(c["role"], p.name)
                ctx_formats.add(p.name)
        self.assertTrue(ctx_formats)


if __name__ == "__main__":
    unittest.main()


class EveryFormat(unittest.TestCase):
    def test_plan_format_athlete_gets_sport_and_never_idles(self):
        import glob, os
        f = glob.glob(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "content", "scripts", "124-plan-*.json"))[0]
        script = json.load(open(f, encoding="utf-8"))
        with contextlib.redirect_stdout(io.StringIO()):
            plan = toon.make_plan(script, None)
            ctx = toon.ah_context(plan)
            shots = toon.ah_shots(plan)
        self.assertEqual(ctx["sport"], "basketball")
        hero_poses = [s["chars"][0]["pose"] for s in shots if s.get("chars")]
        self.assertTrue(hero_poses)
        self.assertLess(hero_poses.count("stand"), len(hero_poses) // 4)
