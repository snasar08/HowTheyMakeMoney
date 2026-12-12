"""BUILD B14: the held product is added to the scene again (B13 let a // comment swallow `it.userData.product = true; G.add(it)`: product_small 12 in nintendo229), and the hand_disc clerk's whole person box is modelled."""
import re
from pathlib import Path

from pipeline import framing

ROOT = Path(__file__).resolve().parent.parent


def _shot(alt):
    return {"a": 575, "n": 49, "t0": 0, "set": "buildroom", "build": {"pieces": []}, "act": {"kind": "hand_disc"}, "chars": [{"at": [0, 0, 0], "pose": "stand"}], "alt": alt, "view": "wide"}


def test_held_product_is_added_to_the_scene():
    src = (ROOT / "toon/src/videos/afterhour/acts/build.ts").read_text(encoding="utf-8")
    for line in src.splitlines():
        if "it.userData.product = true; G.add(it);" in line:
            code, _, comment = line.partition("//")
            assert "it.userData.product = true" in code      # in code, not swallowed by a trailing comment
            break
    else:
        raise AssertionError("show_product never adds its product")
    assert not re.search(r"//[^\n]*it\.userData\.product = true; G\.add\(it\);", src)


def test_no_code_hides_in_a_build_ts_comment_after_const_tilt():
    src = (ROOT / "toon/src/videos/afterhour/acts/build.ts").read_text(encoding="utf-8")
    m = re.search(r"const TILT = [^\n]*", src)
    assert m and "G.add" not in m.group(0)


def test_hand_disc_clerk_box_rejects_the_close_lens_that_cut_him():
    assert "hand_disc" in framing.ACT_PEOPLE_AABB
    assert not framing.act_text_ok(_shot({"k": 1.0, "yaw": -0.6, "dy": 0.12, "dx": 0.0, "fr": 0.46}))      # nintendo229 shot 12 / ikea230 shot 19 (cloud 48912023924)
    assert framing.act_text_ok(_shot({"k": 1.4, "yaw": -0.6, "dy": 0.0, "dx": 0.0, "fr": 0.3}))


def test_partner_lens_is_searched_before_the_partner_is_hidden():
    s = {"a": 978, "n": 33, "t0": 63, "set": "buildroom", "build": {"pieces": []}, "act": {"kind": "high_five"}, "chars": [{"at": [0, 0, 0], "pose": "stand"}],
         "alt": {"k": 1.4, "yaw": 0.5, "dy": 0.0, "dx": 0.0, "fr": 0.3}, "view": "ms"}
    assert not framing.act_text_ok(s)      # spotify231 shot 19: the planner's lens cut the partner, so it hid him (he high-fived nobody)
    assert framing.lens_keeping_partner(s) and framing.act_text_ok(s)
