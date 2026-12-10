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
