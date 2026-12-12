"""Dec 12 (B24): guards for the B23 cloud findings (run 48987553959)."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BUILD = (ROOT / "toon/src/videos/afterhour/acts/build.ts").read_text(encoding="utf-8")


def test_eat_bite_food_stays_below_the_face_rays():      # B23: the food held AT the mouth hid 80-100% of his head (face_covered 3) and moved along the line of sight (idle 0.01)
    i = BUILD.index("const eat_bite: ActDef")
    body = BUILD[i:i + 4000]
    assert "BITE_UP" in body and "STROKE" in body and "nibble" not in body


def test_carried_piece_is_an_armful_and_grows_late():      # B23 subway240 shots 1 / 2: occlusion 0.092 on the walk frame, 80% of the head behind the set-down piece
    assert "0.7 / W, 0.38 / H" in BUILD
    assert "u * u * u" in BUILD


def test_act_motion_table_has_the_b23_measured_rows():
    t = json.loads((ROOT / "pipeline/act_motion.json").read_text(encoding="utf-8"))
    for row in ("eat_bite", "hang_sign", "point_map", "mould_bricks", "carry_box", "ins:show_product:prod_car"):
        assert t.get(row), row


def test_lens_keeping_face_replaces_a_lens_that_turns_his_face_away():      # ikea230 shot 21: hand_disc at yaw -0.6 / dx -0.5 = 73 deg
    from pipeline import framing
    d = json.loads((ROOT / "content/scripts/230-build-ikea.json").read_text(encoding="utf-8"))
    from pipeline import toon
    shots = toon.ah_shots(toon.make_plan(d), search=False)
    for s in shots:
        if s.get("alt") and (s.get("act") or {}).get("kind") == "hand_disc":
            assert all((a := framing.face_angle(s, f)) is None or a <= framing.FACE_LIMIT for f in framing.PROBE_AT)
