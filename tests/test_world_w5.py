"""Dec 11 WORLD w5 (cloud 48732954845: payoff_small / payoff_cropped / repeated_shot left after w3 / w4): a distance ladder replaces the step-by-step dolly, the planner judges repeated_shot on the raw 32x57 picture of every candidate."""
import math

from pipeline import repeat_check as rc, world_plan as wp
from tests.test_world_plan import fake_probe, lego_props


def _wide(props):
    full = wp.share(props)
    wide = next(q for q in full["parts"] if q["kind"] == "wide")
    si = next(i for i, s in enumerate(props["ah"]["shots"]) if s["a"] == wide["a"])
    return full, wide, si


def test_ladder_finds_a_window_the_bisect_could_not():
    """small above 0.98, cropped below 0.86: the ladder measures 0.88 / 0.95 in the same wave"""
    props = lego_props()
    full, wide, si = _wide(props)
    ln = full["lines"][wide["line"]]
    asked = []

    def measure(pr, cs):
        out = []
        for c in cs:
            for p in fake_probe(c, pr, {}):
                if p["shot"] == si and p["kind"] == "wide":
                    wk = float(c.get("wk", 1.0))
                    asked.append(wk)
                    r = 0.40 / wk ** 6      # the box half-size: 0.40 at 1.0 (small, area < 20%), >= 0.98 below 0.86 (cropped)
                    p["payoff"] = [-r, -r, r, r]
                out.append(p)
        return out
    rep = wp.solve(props, measure=measure, log=lambda *a: None)
    assert not any(u["shot"] == si for u in rep["unsolvable"]), rep["unsolvable"]
    assert 0.86 < float(ln.get("wk", 1.0)) < 0.98
    assert len(set(asked)) > 8      # one wave measured the whole ladder


def test_candidates_carry_their_camera_distance():
    props = lego_props()
    full, wide, si = _wide(props)
    full["lines"][wide["line"]]["wk"] = 0.77
    seen = []
    wp.solve(props, measure=lambda pr, cs: (seen.extend(cs), [p for c in cs for p in fake_probe(c, pr, {})])[1], max_runs=2, log=lambda *a: None)
    assert seen and all("wk" in c for c in seen)
    assert any(c["wk"] == 0.77 and c["part"] is not None for c in seen)


def _px(h: str, pos: str) -> str:
    """a fake 32x57 picture: horizon by the camera height, a dark blob (the hero) at the place of the frame"""
    W, H = rc.SIZE
    hor = {"low": 0.30, "eye": 0.55, "high": 0.8}[h]
    cx = {"L": 9, "C": 16, "R": 23}[pos]
    s = ""
    for y in range(H):
        for x in range(W):
            v = 200 if y / H < hor else 70
            if abs(x - cx) < 5 and 0.35 < y / H < 0.8:
                v = 20
            s += chr(33 + round(v / 255 * 90))
    return s


def test_planner_never_picks_a_picture_that_looks_like_an_earlier_shot():
    props = lego_props()
    full = wp.share(props)
    shots = props["ah"]["shots"]

    def measure(pr, cs):
        out = []
        for c in cs:
            for p in fake_probe(c, pr, {}):
                p["px"] = _px(c["comp"]["h"], c["comp"]["pos"])
                out.append(p)
        return out
    rep = wp.solve(props, measure=measure, log=lambda *a: None)
    assert rep["ok"], rep["unsolvable"]
    pics, late = [], []
    for pi, q in enumerate(full["parts"]):
        si = next((i for i, x in enumerate(shots) if x["a"] == q["a"]), None)
        if q.get("comp") and si is not None:
            a = rc.decode_px(_px(q["comp"]["h"], q["comp"]["pos"]))
            if any(rc.ssim_px(a, rc.mask_of(None), b, rc.mask_of(None)) > wp.PX_MAX + 1e-9 for b in pics):
                late.append(si)
            pics.append(a)
    assert len(pics) > 4
    assert set(late) <= {int(k) for k in rep["repeat_risk"]}      # a shot that looks like an earlier one is only ever the one the planner reported as a risk


def test_a_repeat_never_makes_a_part_unsolvable_it_is_reported():
    """every composition renders the same picture: the planner takes the least similar one after SOFT_AFTER measured and reports the risk"""
    props = lego_props()
    same = _px("eye", "C")

    def measure(pr, cs):
        out = []
        for c in cs:
            for p in fake_probe(c, pr, {}):
                p["px"] = same
                out.append(p)
        return out
    rep = wp.solve(props, measure=measure, log=lambda *a: None)
    assert rep["ok"], rep["unsolvable"]
    assert rep["repeat_risk"] and all(v[0] > wp.PX_MAX for v in rep["repeat_risk"].values())


def test_decode_px_roundtrip():
    a = rc.decode_px(_px("low", "L"))
    assert a.shape == (57, 32) and math.isclose(rc.ssim_px(a, rc.mask_of(None), a, rc.mask_of(None)), 1.0)
    assert rc.decode_px("short") is None


def test_pile_carry_path_stays_inside_the_heap_so_the_heap_binds_the_wide_fit():
    """source-level: the fit frames the hero's path too (84% of the frame vs 96% for the heap): from a side camera (+-0.55 rad) both carry stops must lie within 0.9 of the heap's 4.9 m half-width, else the hero, not the heap, sets the distance (cloud 48732954845: best pile fill 15-17%)"""
    import re
    from pathlib import Path
    src = (Path(__file__).resolve().parent.parent / "toon/src/videos/afterhour/worldpic.ts").read_text(encoding="utf-8")
    m = re.search(r'if \(base === "pile"\) \{.*?const A: V3 = \[([-\d.]+), 0, ([-\d.]+)\], B: V3 = \[([-\d.]+), 0, ([-\d.]+)\]', src, re.S)
    assert m, "pile A / B not found"
    ax, az, bx, bz = map(float, m.groups())
    for ph in (0.55, -0.55):
        for x, z in ((ax, az), (bx, bz)):
            lateral = x * math.cos(ph) - z * math.sin(ph)
            assert abs(lateral) <= 0.9 * 4.9, (ph, x, z, lateral)
