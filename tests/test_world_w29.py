"""w29: the repeat search reads the MEASURED lens height (H18) and ranks by repeat rules first"""
from pipeline import shot_search as ss
from pipeline import world_format as wf


def c(bg, h, pos="C", size="mid"):
    return {"bg": bg, "h": h, "pos": pos, "size": size}


def test_el_measured_reads_the_lens_after_the_move():
    flat = wf.el_measured([20, 1.0, 0], [0, 0, 0])
    high = wf.el_measured([20, 8.0, 0], [0, 0, 0])
    assert abs(flat) < 0.1 and 18 < high < 21
    assert wf.el_measured(None, [0, 0, 0]) is None


def test_spread_uses_the_measured_height_of_the_twin_and_of_the_tiers():
    ranked = [c("a", "eye", "L"), c("a", "high", "R"), c("a", "low", "R")]
    avoid = [c("tower", "eye", "C")]
    # nominal: high is 15 deg above eye = apart; measured: the twin's eye shot was dollied up to 14 deg and a high tier measures 16 -> NOT apart, low (measured -1) is
    out = ss.spread(ranked, avoid, 3, [14.0], {"eye": 14.0, "high": 16.0, "low": -1.0})
    assert out[0]["h"] == "low"
    nominal = ss.spread(ranked, avoid, 3)
    assert nominal[0]["h"] == "high"


def test_repeats_counts_only_repeat_rules():
    assert ss._repeats([{"rule": "similar_shot"}, {"rule": "repeated_shot"}, {"rule": "idle"}]) == 2
