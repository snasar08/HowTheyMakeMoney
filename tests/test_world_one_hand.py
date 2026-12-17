"""Dec 17 WORLD one-handed acts (pf10, bigmac shot 2 hero_idle limb 0.044 / ending_presenting): source checks;
measured locally with the probe on bigmac frames 11 27 57 73 102 115 (f115 limb 0.044 -> 0.353, no new fails)."""
from pathlib import Path

D = Path(__file__).resolve().parent.parent / "toon/src/videos/afterhour"
CHAR = (D / "char.ts").read_text(encoding="utf-8")
WP = (D / "worldpic.ts").read_text(encoding="utf-8")


def test_one_handed_pose_mirrors_its_arms():
    # eat / phone swap the working arm when the shot's camera stands on the other side; hand() maps armR <-> armL
    assert 'mirror = !!root.userData.mirrorArms && (pose === "eat" || pose === "phone");' in CHAR
    assert "const a = mirror ? (a0 === armR ? armL : armR) : a0;" in CHAR


def test_eat_free_hand_keeps_moving():
    # the working hand hides over his face in a front view: the free hand rubs his belly so a seen hand always moves
    assert "const ph = t * 9.4; hand(armL, 0.1 + 0.07 * Math.cos(ph), SY - 0.5 + 0.1 * Math.sin(ph)" in CHAR


def test_side_is_decided_once_per_part_from_the_planned_camera():
    # never per frame: the key is the part (and the planner's setters), the camera is the part's middle frame
    assert "mirrorCache" in WP and "const fm = part.a + Math.floor(part.n / 2)" in WP
    assert 'userData.mirrorArms = h.pose === "eat" ? oneHandMirror(i, partAt(f, i)) : false;' in WP
    assert "dx * Math.cos(hm.face) - dz * Math.sin(hm.face) < 0" in WP
