"""Dec 10: the calibrated look of a HANDS insert (pipeline/hands_look.py) and the planner / autofix that use it."""
import json
from pathlib import Path

from pipeline import hands, hands_look

ROOT = Path(__file__).resolve().parent.parent
TEA = json.loads((ROOT / "ci/gate_props/tea16.json").read_text(encoding="utf-8"))["plan"]["hands"]


def test_tea_theme_is_calibrated_and_fresh():
    lk = hands_look.Look(TEA)
    assert lk.ok, "pipeline/hands_look.json has no fresh calibration for the tea theme (python -m pipeline.hands_look calibrate <props>)"
    assert len(lk.cells) >= 200


def test_contrasting_surfaces_move_the_histogram_more_than_brand_ones():
    lk = hands_look.Look(TEA)
    base = lk.look("acthIf", "table", "mat", None)
    brand = max(hands_look.similarity(base, lk.look("acthIf", "table", s, None)) for s in ("cloth", "tray"))
    dark = min(hands_look.similarity(base, lk.look("acthIf", "table", s, None)) for s in ("darkwood", "slate", "steel", "redcloth", "navycloth"))
    assert dark < brand


def test_pick_ins_look_stays_under_the_target_against_the_window():
    lk = hands_look.Look(TEA)
    near, hist, seen, su, bu = [], [], [], {}, {}
    pal = [TEA["mat"], TEA["accent"], TEA["accent2"]]
    for k, v in enumerate(["acthIf", "acthIz", "acthLa", "acthIg", "acthIx"]):
        sp, lay, sf, bg, ms = hands.pick_ins_look(lk, v, near[-3:], seen, hist, [], su, bu, pal, adj=k == 1)
        assert ms <= hands.PLAN_SETUP_MAX, (k, ms)
        near.append(lk.look(v, sp, sf, bg))
        hist.append(sp)
        seen.append((sp, hands.LAY_CLASS[lay], hands.cam_side(v)))
        su[sf] = su.get(sf, 0) + 1
        bu[bg] = bu.get(bg, 0) + 1


def test_no_table_for_an_unknown_theme_falls_back():
    assert not hands_look.Look({"mat": "#123456", "seed": 1}).ok
    assert hands.pick_ins_look(hands_look.Look({"mat": "#123456", "seed": 1}), "acthIf", [], [], [], [], {}, {}, []) is None
