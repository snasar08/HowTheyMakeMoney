"""Dec 11 WORLD w11 (cloud 48773975685): the plan ran out of runs / time before its demotions, the insert fists hold the item."""
import re
from pathlib import Path

from pipeline import world_plan as wp
from tests.test_world_w10 import _small

ROOT = Path(__file__).resolve().parent.parent
SRC = (ROOT / "toon/src/videos/afterhour/worldpic.ts").read_text(encoding="utf-8")


def _props_wide():
    from tests.test_world_plan import lego_props
    props = lego_props()
    full = wp.share(props)
    pi = next(i for i, q in enumerate(full["parts"]) if q["kind"] == "wide")
    si = next(i for i, s in enumerate(props["ah"]["shots"]) if s["a"] == full["parts"][pi]["a"])
    return props, full, pi, si


def test_plan_run_cap_is_counted_in_runs_not_seconds():
    assert 40 <= wp.MAX_RUNS <= 48      # w52: tight() / phase reserve use run counts, so a slow runner plans exactly like a fast one (tabasco w50 vs w51)


def test_same_props_same_plan_whatever_the_clock(monkeypatch):
    import time as _t
    real = _t.time
    props, full, pi, si = _props_wide()
    def go(skew):
        tk = [0.0]
        def clock():
            tk[0] += skew      # skew 0 = a fast runner, 40 = every call costs 40 s (a slow one)
            return real() + tk[0]
        monkeypatch.setattr(wp.time, "time", clock)
        import copy as _c
        pr = _c.deepcopy(props)
        rep = wp.solve(pr, measure=_small(si), limit=6, max_runs=8, log=lambda *a: None, deadline=real() + 10 ** 6)
        return rep, [(s.get("comp"), s.get("a")) for s in pr["ah"]["shots"]], wp.share(pr)["parts"]
    a, b = go(0.0), go(40.0)
    assert repr(a) == repr(b)


def test_a_tight_plan_demotes_a_geometry_wide_instead_of_trying_more_act_phases():
    props, full, pi, si = _props_wide()
    logs = []
    rep = wp.solve(props, measure=_small(si), limit=6, max_runs=8, log=lambda *a: logs.append(" ".join(map(str, a))))      # half the runs used = tight
    assert [d["shot"] for d in rep.get("demoted", [])] == [si], rep
    assert full["parts"][pi]["kind"] == "act" and props["ah"]["shots"][si]["world"]["kind"] == "act"
    assert not any("trying" in l for l in logs)      # no further act phase was measured for the line


def test_the_wide_is_demoted_when_the_plan_ends_before_the_loop_reaches_it():
    props, full, pi, si = _props_wide()
    rep = wp.solve(props, measure=_small(si), limit=6, max_runs=4, log=lambda *a: None)      # out of runs with the wide's geometry failing everywhere
    assert [d["shot"] for d in rep["demoted"]] == [si]
    assert full["parts"][pi]["kind"] == "act" and props["ah"]["shots"][si]["world"]["kind"] == "act"


def test_insert_fists_sit_on_the_item_sides_and_the_fingers_curl_over_its_face():
    assert "const inw = fi ? -1 : 1" in SRC and "f.rotation.z = PI / 2" in SRC      # the four fingers lie horizontally across the item, inward from the fist
    assert "gx = clamp(gh > 0 ? gh + 0.02 : 0.3, 0.2, 0.44)" in SRC      # the fist centre sits on the item's edge, its inner half behind the item
    m = re.search(r"\[sl, cuff, band, hand, thumb\]\.forEach\(\(m\) => \{ m\.renderOrder = (\d+)", SRC)
    assert m and int(m.group(1)) < 990      # the fist is drawn behind the held item (990), the fingers (6000) over it
    assert "c.transparent = true" in SRC      # the held item is in the transparent pass with the arms, so renderOrder decides
