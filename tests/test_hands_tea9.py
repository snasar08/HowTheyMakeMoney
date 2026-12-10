"""Dec 9 (HANDS-ON, tea9 eye check of C:/tt33/tea9.jpg): faces cut by the frame edge in the mids (tiles 6, 16, 20 = shots 5, 15, 18) while the gate stayed green,
a tiny hero in tile 13 (shot 12). The probes are the real tea9 numbers (head circle, heroUp = head top to table top / frame height)."""
import json
from pathlib import Path

from pipeline import hands, quality_gates as qg

MIDS = json.loads((Path(__file__).parent / "fixtures" / "tea9" / "t9_mid_probes.json").read_text(encoding="utf-8"))


def test_face_cut_fires_on_the_tea9_mids_with_faces_at_the_edge():
    fl = [f for f in qg.check_face_cut(MIDS) if f["rule"] == "face_cut"]
    assert {5, 15, 18} <= {f["shot"] for f in fl}                       # the three tiles the eye check named
    assert not {1, 3, 9, 12} & {f["shot"] for f in fl}                  # heads well inside the frame stay clean


def test_hero_far_fires_on_the_tiny_hero():
    fl = [f for f in qg.check_face_cut(MIDS) if f["rule"] == "hero_far"]
    assert 12 in {f["shot"] for f in fl} and 5 not in {f["shot"] for f in fl}


def test_face_cut_runs_on_every_non_insert_shot_even_wides_and_not_on_rigs():
    base = {"shot": 0, "f": 1, "hands": True, "hero": {"box": [-0.5, -0.5, 0.5, 0.5]}, "head": {"cx": 0.95, "cy": 0.1, "r": 0.1}, "heroUp": 0.4}
    assert [f["rule"] for f in qg.check_face_cut([base])] == ["face_cut"]
    assert qg.check_face_cut([{**base, "rig": True}]) == [] and qg.check_face_cut([{**base, "insert": True}]) == []
    assert qg.check_face_cut([{**base, "head": {"cx": 0.2, "cy": 0.1, "r": 0.1}}]) == []


def test_planner_mid_cameras_keep_the_head_inside_and_big():
    for hs in (-1, 1):
        for v in hands.mid_cands(hs, []):
            cx, cy, r = hands.head_box(v, hs)
            assert abs(cx) + r / qg.FRAME_ASPECT <= hands.HEAD_X_PLAN and hands.hero_up(v, hs) >= qg.HERO_UP_MIN


def _ins(shot, **o):
    return {"shot": shot, "f": 20 + shot, "hands": True, "rig": True, "obj": {"share": 0.3, "full": True, "box": [-0.5, -0.4, 0.5, 0.3], "occ": [], "sleeve": 0, "colours": 5, "handsIn": 2, "handPen": 0.004,
            "handBoxes": [[-0.7, -0.5, -0.45, -0.2]], "handGap": 0.0, "unsup": [], "fore": 1.0, **o}}


def test_forearm_long_fires_on_a_tube_arm_and_not_on_a_short_one():
    shots = [{"act": {"kind": "hand_serve"}, "view": "x"}] * 3
    fl = qg.check_hands([_ins(0, fore=3.4, foreLen=0.45), _ins(1, fore=1.6), _ins(2, fore=0.9)], shots)
    assert {(f["rule"], f["shot"]) for f in fl} == {("forearm_long", 0)}


def test_hand_contact_wants_overlap_with_the_object_not_just_nearness():
    shots = [{"act": {"kind": "hand_serve"}, "view": "x"}] * 3
    fl = qg.check_hands([_ins(0, handPen=0.0, handGap=0.006), _ins(1, handPen=0.001), _ins(2, handPen=0.003)], shots)      # tea9 tiles 1 + 5: 6 mm away passed the old 4 cm rule
    assert {(f["rule"], f["shot"]) for f in fl} == {("hand_contact", 0), ("hand_contact", 1)}


def test_work_spots_follow_the_step_and_never_run_three_in_a_row():
    h: list = []
    for st in ["serve", "serve", "serve", "open", "pour", "pour", "pour", "write", "write", "write"]:
        h.append(hands.pick_spot(st, h))
    assert all(not (h[i] == h[i + 1] == h[i + 2]) for i in range(len(h) - 2)) and len(set(h)) == 3
    assert hands.pick_spot("open", []) == "shelf" and hands.pick_spot("pour", []) == "counter"       # the box of tea bags is on the shelf, the kettle on the counter


def test_hands_problems_flags_three_mids_at_one_spot():
    def mid(v, sp):
        return {"act": {"kind": "hand_serve_mid", "arg": {"spot": sp, "var": 0}}, "view": v}
    ps = hands.hands_problems([mid("actmidA", "table"), mid("actmidF", "table"), mid("actmidG", "table")])
    assert any("work spot" in x for x in ps)
    assert not any("work spot" in x for x in hands.hands_problems([mid("actmidA", "table"), mid("actmidF", "table"), mid("actmidG", "counter")]))
