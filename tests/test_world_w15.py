"""Dec 11 w15: presenting (w14 cloud 48806308318: 1 -> 5) and loose controllers."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = (ROOT / "toon/src/videos/afterhour/worldpic.ts").read_text(encoding="utf-8")
TH = (ROOT / "toon/src/videos/afterhour/things3d.ts").read_text(encoding="utf-8")


def test_carry_cycle_has_the_short_empty_walk_and_turns_at_the_end_of_the_place():
    # w16 cycle (3.5 s): pickup 0-0.9, carry 0.9-1.9, place 1.9-2.9 (copy set down at 2.5), a 0.6 s walk back; the turn is at the end of the place
    assert "else if (u < 2.9 + X) { pos = B; pose = \"place\"" in SRC and "sm((u - 2.9 - X) / 0.6)" in SRC and "placed: u >= 2.5 + X" in SRC and "sm((u - 2.9 - X) / 0.4)" in SRC      # w41: X = 0 is the plain 3.5 s cycle


def test_pile_stands_on_the_block_and_the_truck_parks_clear():
    assert "truckIn(g, -(hw + 10.4), 1.5)" in SRC and "zf = hb.max.z + 0.3" in SRC


def test_console_copies_carry_no_loose_pad():
    assert 'o.name = "pad"' in TH and 'o.name === "pad"' in SRC


def test_w18_stacked_copies_lie_flat_and_the_walk_turns_only_three_quarters():
    assert "opts.flat" in TH and "unit(th.prop, th.cols, k + 5, 1.2, true)" in SRC and "unit(pr, th.cols, r * 7 + c * 3 + e, 1.2, true)" in SRC and "const propH" in SRC
    assert "dk * 0.6" in SRC and "followFace(ph, h.face, part.off, 0.6)" in SRC


def test_w18_work_shown_at_the_start_reel_in_both_hands_wide_floor_and_head_fit():
    PR = (ROOT / "toon/src/videos/afterhour/probe.ts").read_text(encoding="utf-8")
    QG = (ROOT / "pipeline/quality_gates.py").read_text(encoding="utf-8")
    assert "out.gapNow" in PR and 'p.get("gapNow")' in QG and "WIDE_HERO_FLOOR = 24.0" in QG
    assert "workRowAt(" in SRC and "reel.scale.setScalar" not in SRC      # w37: a distance line is LAID OUT in the story prop (the reel / tape stroll is gone)
    assert "for (const sx of [-1.5, 1.5])" in SRC and "workSpots(A, B, phi)" in SRC      # w25: the crate / tower stand where his hands land (was: supply crate 1.4 from the pickup stand)
