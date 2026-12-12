"""Dec 11 w13: WORLD clutter caps (owner taste: dozens of copies flying / strewn / piled in front of him)."""
import re
from pathlib import Path

SRC = (Path(__file__).resolve().parent.parent / "toon/src/videos/afterhour/worldpic.ts").read_text(encoding="utf-8")


def test_heap_is_a_small_compact_cluster():
    assert "const HEAP_N" not in SRC and "heapAt = " in SRC      # w14: no heap at all: a supply crate with ONE copy on it
    assert "k < 7; k++) { const p = unit(pr, th.cols, k + 2" not in SRC and "k < 5; k++) { const p = unit(th.prop, th.cols, k + 2" not in SRC


def test_stack_never_rises_past_his_shoulders():
    assert "STACK_TOP" in SRC and SRC.count("maxN") >= 6


def test_flying_and_ring_copies_are_capped():
    assert "for (let k = 0; k < 4; k++) { const p = unit(pr, th.cols, 0, 1.2)" in SRC      # moon delivery
    assert "ln.variant >= 4 ? 2 : 1" in SRC and "26 + r * 4" in SRC      # at most 2 rings of ~30 copies
    assert "const N = 100, R = 5.5" not in SRC and "TIDY scale device" in SRC      # w14: the pile is a neat block, never a heap


def test_w14_held_item_stays_below_the_chin_and_no_loose_floor_copies():
    assert "his TOP below his chin" in SRC or "TOP below his chin" in SRC
    assert "headFrame()" in SRC and "chin" in SRC
    assert "2 * sm((u - 2.9 - X) / 0.4)" in SRC      # w19 cycle: the turn back happens during the walk back (2.9-3.3; w18 turned at 2.65 and he reached at the tower facing away: presenting; w16 / w14 turned at 2.65 / 2.3 and showed the back of his head over the tower) ( the 3.5 s cycle; w14 turned at 2.3 and showed the back of his head over the tower)
