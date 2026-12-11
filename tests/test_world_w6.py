"""Dec 11 WORLD w6 (cloud 48732954845, Sam's eye check of the mms / switch / redbull sheets): back_view (head pointing away / bowed), a held item that covers his face, a broken insert rig."""
import json
from pathlib import Path

from pipeline import quality_gates as qg
from tests.test_world_gates import probe

ROOT = Path(__file__).resolve().parent.parent
HEAD = [0.0, 0.3, 0.1, 0.06, 1]


def rules(**kw):
    return {x["rule"] for x in qg.check([probe(head=HEAD, **kw)])["fails"]}


def test_head_turned_away_fails_back_view_in_every_pose():
    for pose in ("walk", "carry", "pickup"):
        assert "back_view" in rules(pose=pose, fdir={"ang": 75, "a3": 78, "el": 10, "top": 80})


def test_walk_away_is_not_exempt_and_neither_is_the_ending():
    assert "back_view" in rules(pose="walk", fdir={"ang": 120, "a3": 125, "el": 8, "top": 95})


def test_bowed_head_shows_the_crown_and_fails():
    assert "back_view" in rules(pose="pickup", fdir={"ang": 20, "a3": 62, "el": 12, "top": 25})      # crown towards the lens
    assert "back_view" in rules(pose="pickup", fdir={"ang": 20, "a3": 70, "el": 12, "top": 50})      # face bowed away in 3D


def test_w19_bent_pickups_from_a_high_lens_fail():
    assert "back_view" in rules(pose="pickup", fdir={"ang": 27, "a3": 35, "el": 21, "top": 67, "pitch": -2})      # switch w18 cloud 48835695974 row 1 tile 8: crown, no face, passed every older bar
    assert "back_view" in rules(pose="pickup", fdir={"ang": 32, "a3": 38, "el": 19, "top": 69, "pitch": -2})      # row 2 tile 6
    assert "back_view" in rules(pose="pickup", fdir={"ang": 35, "a3": 39, "el": 16, "top": 72, "pitch": -2})      # row 4 tile 6
    assert "back_view" not in rules(fdir={"ang": 32, "a3": 36, "el": 14, "top": 74, "pitch": -3})      # the play-pad face that reads stays clean


def test_a_face_that_reads_passes_back_view():
    assert "back_view" not in rules(fdir={"ang": 45, "a3": 50, "el": 10, "top": 80})      # Dec 11 w19: the crown bar is 73 (was 50): a lens 10 deg above him on an upright head is top 80
    assert "back_view" not in rules(fdir={"ang": 49, "a3": 53.5, "el": 12, "top": 78, "pitch": -4})      # Dec 11 w18: the bars are 50 deg / 54 in 3D (63 / 58 before)
    assert "back_view" in rules(fdir={"ang": 57, "a3": 57.5, "el": 15, "top": 60})      # w17's passing frame is a back view now
    assert "back_view" in rules(fdir={"ang": 25, "a3": 28, "el": 3, "top": 78, "pitch": -9})      # switch w17 row 1 tile 4: a bowed head (hair) passed every older bar
    assert "back_view" in rules(fdir={"ang": 45, "a3": 51, "el": 17, "top": 67, "pitch": -9})      # switch w17 shot 14 pickup
    assert "back_view" in rules(fdir={"ang": 16, "a3": 33, "el": 14, "top": 62, "pitch": -15})      # switch w17 play pad: head bowed over the console
    assert "back_view" in rules(fdir={"ang": 44, "a3": 60, "el": 35, "top": 48})      # switch w16 shot 3: crown / back of the head from a high lens
    assert "back_view" in rules(fdir={"ang": 50, "a3": 62, "el": 43, "top": 48})      # switch w16 shot 14
    assert "back_view" in rules(fdir={"ang": 29, "a3": 54, "el": 41, "top": 44})      # head bowed: top 44 < 50


def test_tiny_dollhouse_hero_is_not_judged():
    assert "back_view" not in rules(hero={"hPct": 9.0, "fullH": 9.0, "inFrame": True, "box": [-0.1, -0.1, 0.1, 0.1]}, fdir={"ang": 120, "a3": 120, "el": 8, "top": 90})


def test_old_probe_without_fdir_does_not_crash():
    assert "back_view" not in rules()


def ins(**kw):
    p = probe(kind="insert", insert=True, hero=None, face=None, facing=None, fa=[{"len": 0.3, "touch": True}] * 2, ha=[{"gap": 0}, {"gap": 0}], **kw)
    return {x["rule"] for x in qg.check([p])["fails"]}


def test_hands_beside_the_picture_fail_insert_arms():
    """the mms conveyor insert: the item at y -0.22..-0.02, the hands at y -0.4: they hold nothing (the 3D box gate passed it)"""
    assert "insert_arms" in ins(hb={"box": [-0.3, -0.22, 0.3, -0.02], "n": 1}, hp=[[-0.28, -0.4], [0.28, -0.4]])


def test_hands_on_the_lower_sides_of_the_item_pass():
    assert "insert_arms" not in ins(hb={"box": [-0.3, -0.4, 0.3, -0.1], "n": 1}, hp=[[-0.33, -0.37], [0.33, -0.37]])


def test_old_probe_without_hand_boxes_does_not_crash():
    assert "insert_arms" not in ins()


def test_head_hidden_by_a_held_item_fails_face_covered():
    assert "face_covered" in rules(headHidden=0.6, headBy="SphereGeometry")


def test_back_view_autofix_flips_the_act_side_then_moves_the_act_clock():
    from tests.test_world_plan import lego_props
    props = lego_props()
    shots = props["ah"]["shots"]
    full = shots[0]["world"]["full"]
    q = next(x for x in full["parts"] if x["kind"] == "act")
    sh = next(i for i, s in enumerate(shots) if s["a"] == q["a"])
    off0, ph0 = q["off"], full["lines"][q["line"]].get("ph", 0.0)
    v = {"fails": [{"rule": "back_view", "shot": sh, "frame": q["a"], "detail": "x"}]}
    done = qg.autofix(shots, v)
    assert any("back view" in d for d in done) and q["off"] == -off0
    qg.autofix(shots, v)      # the second round: the act clock moves on
    assert full["lines"][q["line"]].get("ph", 0.0) != ph0


def test_world_plan_scores_act_phases_on_back_view():
    from pipeline import world_plan as wp
    assert "back_view" in wp.ACT_RULES


def test_w17_cover_fails_demote_a_wide():
    import pipeline.world_plan as wp
    assert {"body_covered", "face_covered", "face_dark", "wide_unreadable"} <= wp.DEMOTE
    assert {"body_covered", "face_covered", "wide_unreadable"} <= wp.DEMOTE      # redbull / switch shot 11 (cloud 48821670145)
