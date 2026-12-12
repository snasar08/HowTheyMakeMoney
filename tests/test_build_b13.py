"""BUILD B13: the high_five partner's whole person box (the gate's face_cut reads the TOP 30% of the AABB, arms included), the carried armful stays under the occlusion limit, partners the preview really looks like."""
import re
from pathlib import Path

from pipeline import framing

ROOT = Path(__file__).resolve().parent.parent


def _shot(alt):
    return {"a": 977, "n": 33, "t0": 4, "set": "buildroom", "build": {"pieces": []}, "act": {"kind": "high_five"}, "chars": [{"at": [0, 0, 0], "pose": "walk"}], "alt": alt, "view": "ms"}


def test_high_five_partner_box_is_time_aware():
    bb = framing.ACT_PEOPLE_AABB["high_five"]
    assert bb["x"](0.0) > bb["x"](0.4) > bb["x"](0.5) - 1e-9      # he walks in
    assert abs(bb["x"](2.0) - bb["x"](0.5)) < 1e-9                  # and stands once there


def test_high_five_far_lens_keeps_partner_whole_near_lens_does_not():
    far = _shot({"k": 1.2, "yaw": -0.4, "dy": 0.0, "dx": 0, "fr": 0.3})
    near = _shot({"k": 0.6, "yaw": 0.4, "dy": 0.0, "dx": 0.5, "fr": 0.7})
    assert framing.act_text_ok(far)
    assert not framing.act_text_ok(near)


def test_carry_armful_is_capped_under_the_occlusion_area():
    src = (ROOT / "toon/src/videos/afterhour/acts/build.ts").read_text(encoding="utf-8")
    assert "sc = Math.min(1, 0.85 / W, 0.45 / H)" in src       # ikea230 shot 2: 1.05 m was 9.5% of the frame (limit 8%)


def test_mate_walks_the_distance_the_planner_models():
    src = (ROOT / "toon/src/videos/afterhour/acts/build.ts").read_text(encoding="utf-8")
    m = re.search(r"mate\.root\.position\.x = c\.heroAt\[0\] \+ mix\(([\d.]+), ([\d.]+), k\)", src)
    bb = framing.ACT_PEOPLE_AABB["high_five"]
    assert m and abs(float(m.group(1)) - bb["x"](0.0)) < 1e-6 and abs(float(m.group(2)) - bb["x"](0.5)) < 1e-6


def test_build_gate_offers_look_alike_partners():
    from pipeline import shot_search as ss
    assert hasattr(ss.BuildGate, "partners")
