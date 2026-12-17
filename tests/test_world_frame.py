"""Dec 16 WORLD frame fixes (postfix 49930781951): billy shot 10 hero_small, bigmac shot 6 back_view + wide_unreadable."""
from pathlib import Path

from pipeline import world_plan as wp
from tests.test_world_w11 import _props_wide

ROOT = Path(__file__).resolve().parent.parent
SRC = (ROOT / "toon/src/videos/afterhour/worldpic.ts").read_text(encoding="utf-8")


def _speck_behind(si):
    """the wide of shot si shows him as a 12% speck AND bowed away (back_view) at every composition"""
    from tests.test_world_plan import fake_probe

    def measure(pr, cs):
        out = []
        for c in cs:
            for p in fake_probe(c, pr, {}):
                if p["shot"] == si and p["kind"] == "wide":
                    p["hero"]["hPct"] = p["hero"]["fullH"] = 20.5
                    p["fdir"] = {"ang": 70.0, "a3": 70.0}
                    p["head"] = [0.0, 0.2, 0.1, 0.1, 1]
                out.append(p)
        return out
    return measure


def test_a_wide_that_fails_distance_and_back_view_everywhere_is_an_act_when_the_plan_ends():
    """bigmac 49930781951 shot 6: the stack wide failed back_view + wide_unreadable at all 107 compositions; back_view is a work rule, so its line walked act phases and the plan ended before the distance ladder ever ran (zoom never 'done'): the wide reached the gate as a wide"""
    props, full, pi, si = _props_wide()
    rep = wp.solve(props, measure=_speck_behind(si), limit=6, max_runs=3, log=lambda *a: None)
    assert [d["shot"] for d in rep.get("demoted", [])] == [si], rep
    assert full["parts"][pi]["kind"] == "act" and props["ah"]["shots"][si]["world"]["kind"] == "act"


def test_a_far_lens_never_fits_him_past_the_distance_where_he_is_31_percent():
    """billy 49930781951 shot 10: far lens (1.25 x) + the +40% of the static fit = hero 23-25% (< 30). The fit is capped at 1.4 x the base distance of a mid shot; past that he is followed"""
    assert "DCAM * 1.4" in SRC and "capped && mm > 1" in SRC
