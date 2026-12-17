"""Dec 16 WORLD idle: the carry and the pickup dwell are WORK at every phase of the gate's 0.6 s window (barbie shot 10 hero_idle, spam shot 15 idle).
Source checks; measured locally with the probe on the failing frames (spam f759 idleEnd 0.126 -> 0.359, barbie f486 limb 0.113 -> 0.167)."""
from pathlib import Path

CHAR = (Path(__file__).resolve().parent.parent / "toon/src/videos/afterhour/char.ts").read_text(encoding="utf-8")


def test_carry_hands_take_the_crate_in_turn():
    # both hands bobbing together = pair-relative path ~0 = the idle measure; they alternate fore-aft and up-down
    assert "hand(armR, 0.2, SHOULDER_Y - 0.5 + 0.11 * sw + hc, 0.42 + 0.05 * Math.cos(ph) + hs" in CHAR
    assert "hand(armL, 0.2, SHOULDER_Y - 0.5 + 0.11 * sw - hc, 0.42 + 0.05 * Math.cos(ph) - hs" in CHAR


def test_pickup_dwell_grip_works_the_piece():
    assert "gw = 0.2 * Math.sin(t * 7), gz = 0.12 * Math.sin(t * 7 + 1.2)" in CHAR
    assert "+ gz, 1, -0.6, -0.4)" in CHAR and "- gz, 1, -0.6, -0.4)" in CHAR
