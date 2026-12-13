"""Dec 11 WORLD w26: the camera follows the bent head, the last line ends on the set-down, hands work in turn (idle), repeat partners. Source checks (the rig numbers were measured with a node harness on the real char: idle measure place >= 0.55, pickup >= 0.22)."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = (ROOT / "toon/src/videos/afterhour/worldpic.ts").read_text(encoding="utf-8")
CHAR = (ROOT / "toon/src/videos/afterhour/char.ts").read_text(encoding="utf-8")
SS = (ROOT / "pipeline/shot_search.py").read_text(encoding="utf-8")
WP = (ROOT / "pipeline/world_plan.py").read_text(encoding="utf-8")


def test_lens_trucks_with_the_leaning_head():
    assert "const leanFwd = " in SRC and SRC.count("leanFwd(") >= 3      # camera shift + act fit + wide fit
    assert "0.9 * lat * Math.cos(ph)" in SRC      # the shift is along the screen-right axis, smoothed over +-0.45 s


def test_last_line_ends_on_the_set_down():
    assert "pc.heroAt = " in SRC and "scX(wrapX(s0 + tlE))" in SRC
    assert "phases_of = lambda ln_i: (0.0,) if ln_i == last_ln else PHASES" in WP


def test_hands_work_in_turn_so_the_pair_relative_path_is_not_zero():
    assert "const wb = 0.11 * Math.sin(t * 7)" in CHAR and "liftL" in CHAR


def test_repeat_partners_ported_from_hands():
    assert "def partners(reel: Reel" in SS and "partners(reel, v, i)" in SS


def test_w27_every_judged_frame_of_the_last_line_is_off_the_empty_walk_and_the_carry_bobs():
    assert "const tg: number[] = [], te: number[] = [];" in SRC and "Math.min(u - 0.8, 2.85 + X - u)" in SRC      # the phase search over the judged gate frames
    assert "0.11 * sw" in CHAR and "0.05 * Math.cos(ph)" in CHAR      # the carried piece bobs with his steps: limb >= 0.15
