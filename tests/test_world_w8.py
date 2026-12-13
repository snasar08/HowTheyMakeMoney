"""Dec 11 WORLD w8 (cloud 48752237604: back_view / occlusion / presenting / head_edge / face_covered / hero_idle on redbull + switch): the process fixes are in worldpic.ts / char.ts source."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
AH = ROOT / "toon" / "src" / "videos" / "afterhour"
WP = (AH / "worldpic.ts").read_text(encoding="utf-8")
CH = (AH / "char.ts").read_text(encoding="utf-8")


def test_ringearth_hero_works_the_story_prop_not_an_arc_stroll():
    i = WP.index('act: "walk_ring"')
    seg = WP[i - 400: i + 400]
    assert "workStack(" in seg and "arcWalk" not in seg and "tools: ws.tools" in seg      # presenting / back_view at every act phase came from the stroll


def test_camera_swing_never_leaves_his_front_half():
    i = WP.index("swing: for")
    seg = WP[i: i + 900]
    assert "wrapA(Math.atan2(cand[0] - px, cand[2] - pz) - h.face)" in seg and "continue" in seg


def test_wide_and_act_cameras_follow_the_face_within_46_degrees():
    assert "ph = followFace(ph, h.face, part.off, 0.8)" in WP
    assert not re.search(r"followFace\(ph, h\.face, part\.off, 1\.0\)", WP)


def test_handheld_hero_holds_the_prop_and_steers_fast():
    assert '"play_pad" as Hero["pose"], held: 1' in WP
    assert "Math.sin(t * 3.6)" in CH and "Math.sin(t * 3.6)" in WP


def test_act_fit_holds_the_heads_sides():
    i = WP.index("round 11 (hero_off_frame / face_cut): a bent")
    assert "for (const sx of [-1.5, 1.5])" in WP[i: i + 2200]      # w18: the head circle is 1.22 round its centre, +-1.5 with the lean (was +-1.1)
