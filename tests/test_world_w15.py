"""Dec 11 w15: presenting (w14 cloud 48806308318: 1 -> 5) and loose controllers."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = (ROOT / "toon/src/videos/afterhour/worldpic.ts").read_text(encoding="utf-8")
TH = (ROOT / "toon/src/videos/afterhour/things3d.ts").read_text(encoding="utf-8")


def test_carry_cycle_has_the_short_empty_walk_and_turns_at_the_end_of_the_place():
    assert "else if (u < 3.0) { pos = B; pose = \"place\"" in SRC and "sm((u - 3.0) / 0.8)" in SRC and "placed: u >= 2.6" in SRC


def test_pile_stands_on_the_block_and_the_truck_parks_clear():
    assert "truckIn(g, -(hw + 10.4), 1.5)" in SRC and "zf = hb.max.z + 0.5" in SRC


def test_console_copies_carry_no_loose_pad():
    assert 'o.name = "pad"' in TH and 'o.name === "pad"' in SRC
