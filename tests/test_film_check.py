"""Script check for films (pipeline/film_check.py): angle, reveal, no template moves (Dec 10)."""
import copy
import json
import unittest
from pathlib import Path

from pipeline import film_check as C
from pipeline import films as F

ANGLE = "Follows one coin through a bakery to show who is paid when a child buys a loaf, not how to save."
REVEAL = "The coin ends in the wages of the buyer's own mother, so the spend comes home."


def beats(n=10, s=10.0):
    return [{"s": s, "set": "street", "say": [{"t": "plain line"}]} for _ in range(n)]


def good(**kw):
    f = {"id": "110-x", "status": "ready", "title": "Where The Coin Went", "description": "A coin travels.", "angle": ANGLE, "reveal": REVEAL,
         "reveal_beat": 8, "beats": beats()}
    f.update(kw)
    return f


class Rules(unittest.TestCase):
    def test_good_film_passes(self):
        self.assertEqual(C.problems(good()), [])

    def test_angle_and_reveal_required(self):
        f = good()
        del f["angle"], f["reveal"]
        p = " ".join(C.problems(f))
        self.assertIn("angle missing", p)
        self.assertIn("reveal missing", p)

    def test_reveal_beat_in_last_third(self):
        self.assertTrue(any("last third" in e for e in C.problems(good(reveal_beat=2))))
        self.assertTrue(any("reveal_beat missing" in e for e in C.problems(good(reveal_beat=None))))
        self.assertEqual(C.problems(good(reveal_beat=6)), [])

    def test_day_counter_spine_and_runs(self):
        b = beats()
        for i in range(0, 6):
            b[i]["day"] = f"DAY {i}"
        e = C.problems(good(beats=b))
        self.assertTrue(any("never the spine" in x for x in e))
        b = beats()
        b[1]["day"] = "DAY 1"
        b[4]["day"] = "DAY 9"
        self.assertTrue(any("separate day-counter runs" in x for x in C.problems(good(beats=b))))
        b = beats()
        b[2]["day"] = "DAY 1"
        b[3]["day"] = "DAY 5"
        self.assertEqual(C.problems(good(beats=b)), [])   # one short run is allowed

    def test_inner_critic_limit(self):
        b = beats()
        for i in range(4):
            b[i]["say"] = [{"t": "why start?", "red": True}]
        self.assertTrue(any("inner-critic" in x for x in C.problems(good(beats=b))))
        b = beats()
        b[0]["say"] = [{"t": "why start?", "red": True}]
        self.assertEqual(C.problems(good(beats=b)), [])

    def test_turning_card_cliche(self):
        b = beats()
        b[3]["say"] = [{"t": "ONE COIN.", "white": True, "size": 90}]
        self.assertTrue(any("turning-point" in x for x in C.problems(good(beats=b))))
        b = beats()
        b[9] = {"s": 5, "set": "black", "card": {"big": "TEN MINUTES."}}
        self.assertTrue(any("turning-point" in x for x in C.problems(good(beats=b))))
        b = beats()
        b[3]["say"] = [{"t": "one coin on the counter"}]   # plain narration is fine
        self.assertEqual(C.problems(good(beats=b)), [])

    def test_poster_ending(self):
        b = beats()
        b[9] = {"s": 5, "set": "black", "card": {"big": "THE STALL", "cmd": "Drop one today."}}
        self.assertTrue(any("poster" in x for x in C.problems(good(beats=b))))

    def test_title_patterns(self):
        t = "The Quiet Jar: He Never Spent Big. He Just Never Noticed."
        self.assertTrue(any("banned pattern" in x for x in C.problems(good(title=t))))
        self.assertTrue(any("banned pattern" in x for x in C.problems(good(title="A Film: Nobody Is Waiting For Your First Try."))))

    def test_subtitle_not_repeated(self):
        other = good(id="109-y", title="Other: Where Did It Go")
        e = C.problems(good(title="Mine: Where Did It Come From"), [other])
        self.assertTrue(any("subtitle starts like 109-y" in x for x in e))

    def test_distinct_angle(self):
        other = good(id="109-y")
        e = C.problems(good(), [other])
        self.assertTrue(any("angle too close" in x for x in e))
        self.assertEqual(C.problems(good(angle="A lemonade stand that is always busy yet its jar stays empty because every cup costs more than it earns.",
                                         reveal="One empty slot in a row of coins: nothing is left for her."), [other]), [])

    def test_only_last_six_compared(self):
        old = [good(id=f"{100 + i}-o", angle="zebra " * 10, reveal="zebra " * 10) for i in range(1, 2)]
        close = good(id="102-c")
        others = [close] + [good(id=f"{103 + i}-n", angle=f"unrelated topic number {i} about vegetables and winter", reveal=f"other twist {i} about boats and rain") for i in range(6)]
        e = C.problems(good(id="110-x"), others + old)
        self.assertEqual([x for x in e if "too close" in x], [])   # 102 is older than the last 6

    def test_numbers_need_sources(self):
        b = beats()
        b[2]["say"] = [{"t": "90 percent fail"}]
        self.assertTrue(any("sources" in x for x in C.problems(good(beats=b))))
        self.assertEqual(C.problems(good(beats=b, sources=["https://example.org/fact"])), [])

    def test_legacy_waiver_only_for_101_102(self):
        b = beats()
        for i in range(6):
            b[i]["day"] = f"DAY {i}"
        f = good(id="101-a", beats=b, legacy_template=True, reveal_beat=None)
        self.assertEqual(C.problems(f), [])
        f["angle"] = ""
        self.assertTrue(any("angle" in x for x in C.problems(f)))   # angle is never waived
        g = good(id="110-a", beats=b, legacy_template=True)
        self.assertTrue(any("never the spine" in x for x in C.problems(g)))


class Queue(unittest.TestCase):
    def test_next_ready_skips_a_blocked_film(self):
        a = good(id="110-a", reveal="")
        b = good(id="111-b", angle="A film about a lemonade stand whose long queue hides that each cup costs more than it earns.", reveal="A row of coins with one empty slot at the end of each cup.")
        items = [(110, Path("110-a.json"), a), (111, Path("111-b.json"), b)]
        self.assertEqual(F.next_ready(items)[0], 111)
        self.assertIsNone(F.next_ready(items[:1]))

    def test_draft_is_not_picked_and_real_queue_ready_films_pass(self):
        items = F.queue()
        for n, p, f in items:
            if f.get("status") == "ready":
                self.assertEqual(F.script_problems(items, n, f), [], p.name)

    def test_every_non_delivered_film_has_angle_and_reveal(self):
        for n, p, f in F.queue():
            if f.get("status") != "delivered":
                self.assertTrue(f.get("angle") and f.get("reveal"), p.name)


if __name__ == "__main__":
    unittest.main()
