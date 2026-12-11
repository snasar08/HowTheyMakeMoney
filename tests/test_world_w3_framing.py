"""Dec 11 WORLD framing causes (cloud run 48721335520): payoff_small on pile / earth wides, scale_order on an orbit line whose earlier number is the bigger one, vignette on the street backdrop.
Source-level plan-time checks (no render): the shapes and colours the gates need are properties of the pieces, so they are asserted where they are defined."""
import colorsys
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WP = (ROOT / "toon/src/videos/afterhour/worldpic.ts").read_text(encoding="utf-8")
BD = (ROOT / "toon/src/videos/afterhour/worldbd.ts").read_text(encoding="utf-8")
ENV_MIN_LUMA = 85
RENDER_K = 0.69      # measured: the street asphalt #5d616c (luma 97) rendered ~67 in the cloud gate


def luma(hexc: str) -> float:
    r, g, b = (int(hexc[i:i + 2], 16) for i in (1, 3, 5))
    return 0.299 * r + 0.587 * g + 0.114 * b


def test_every_backdrop_ground_renders_above_the_vignette_floor():
    grounds = re.findall(r'disc\(g, 560, "(#[0-9a-fA-F]{6})", -0\.5\d*\)', BD)
    assert len(grounds) >= 4
    for c in grounds:
        assert luma(c) * RENDER_K >= ENV_MIN_LUMA, f"backdrop ground {c} would render under the corner luma floor {ENV_MIN_LUMA}"


def test_pile_heap_is_taller_than_wide():
    m = re.search(r'const N = (\d+), R = ([\d.]+), heap.*?r0 = \(1 - h\) \* R \* \(([\d.]+) \+ rnd\(\) \* ([\d.]+)\).*?h \* R \* ([\d.]+)', WP, re.S)
    assert m, "pile heap block not found"
    R, base, jit, hk = float(m.group(2)), float(m.group(3)), float(m.group(4)), float(m.group(5))
    width = 2 * R * (base + jit) * 0.85
    height = R * hk
    assert height / width >= 0.9, "a landscape heap cannot fill 20% of a 9:16 frame next to the hero's carry path"


def test_orbit_tower_line_leans_up_and_a_bigger_earlier_number_gets_a_pole():
    t = float(re.search(r"OTR_TILT = ([\d.]+)", WP).group(1))
    assert t >= 0.5
    assert "ln.qratio < 1 / 1.5" in WP and "Math.max(ln.qratio, 0.5)" in WP


def test_planner_keeps_dollying_when_the_first_step_gains_only_a_little(monkeypatch):
    """redbull ringearth: the best composition at wk 1.0 was within 10% of every composition at 0.8, the old stall bar ended the line's dolly after ONE step and the wide stayed at 18%.
    Here the fill grows as 1 / wk^0.4 from 16% (+9% for the first step): the planner must go on past 0.8 until the wide fills 20%."""
    import copy
    import json
    from pipeline import toon, world_plan as wp
    from tests.test_world_plan import LEGO, fake_probe, lego_props
    props = lego_props()
    full = wp.share(props)
    wide_lines = {q["line"] for q in full["parts"] if q["kind"] == "wide"}
    ln0 = sorted(wide_lines)[0]

    def measure(pr, cs):
        out = []
        for c in cs:
            ps = fake_probe(c, pr, {})
            f = pr["ah"]["shots"][0]["world"]["full"]
            wk = c.get("wk", f["lines"][f["parts"][c["part"]]["line"]].get("wk", 1.0))      # the candidate carries the distance it is measured at
            for p in ps:
                if p["kind"] == "wide":
                    area = 0.16 / (wk ** 0.4) * 4      # NDC box area (4 = whole frame)
                    s = area ** 0.5
                    p["payoff"] = [-s / 2 * 1.0, -s / 2, s / 2, s / 2]
            out += ps
        return out
    rep = wp.solve(props, measure=measure, log=lambda *a: None)
    full = props["ah"]["shots"][0]["world"]["full"]
    assert full["lines"][ln0].get("wk", 1.0) < 0.79, "the dolly stopped after the first 0.8 step"
    assert not any("payoff_small" in u["rules"] for u in rep["unsolvable"])
