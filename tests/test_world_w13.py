"""Dec 11 w13: WORLD clutter caps (owner taste: dozens of copies flying / strewn / piled in front of him)."""
import re
from pathlib import Path

SRC = (Path(__file__).resolve().parent.parent / "toon/src/videos/afterhour/worldpic.ts").read_text(encoding="utf-8")


def test_heap_is_a_small_compact_cluster():
    assert re.search(r"const HEAP_N = (\d+)", SRC) and int(re.search(r"const HEAP_N = (\d+)", SRC).group(1)) <= 4
    assert "k < 7; k++) { const p = unit(pr, th.cols, k + 2" not in SRC and "k < 5; k++) { const p = unit(th.prop, th.cols, k + 2" not in SRC


def test_stack_never_rises_past_his_shoulders():
    assert "STACK_TOP" in SRC and SRC.count("maxN") >= 6


def test_flying_and_ring_copies_are_capped():
    assert "for (let k = 0; k < 4; k++) { const p = unit(pr, th.cols, 0, 1.2)" in SRC      # moon delivery
    assert "ln.variant >= 4 ? 2 : 1" in SRC and "26 + r * 4" in SRC      # at most 2 rings of ~30 copies
    assert "const N = 100, R = 5.5" in SRC      # the pile
