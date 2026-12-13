"""Dec 12 WORLD w37 (crayola w36 sheet, the distance lines): he DOES the line, never holds a reel / jumps arms-out. Source checks of worldpic.ts + the python verbs."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = (ROOT / "toon/src/videos/afterhour/worldpic.ts").read_text(encoding="utf-8")


def test_globe_lines_lay_the_prop_end_to_end_and_the_moon_line_builds_a_tower():
    i = SRC.index("const workRowAt")
    seg = SRC[i: i + 1900]
    assert "carryCycle(t, A, B, phi)" in seg and "tools: [heap, ...near]" in seg and "PAD_R - 1.2" in seg      # hands on a copy at every phase, the row ends at the pad's edge
    assert 'act: "lay_row"' in SRC and SRC.count("workRowAt(g, th, phi") == 2      # orbit view + the wrapped globe both work the row
    j = SRC.index("const moonPart")
    mp = SRC[j: j + 3200]
    assert "workStackAt(" in mp and "towerOf(th, 80, true)" in mp and 'act: "stack"' in mp and "pose: \"jump\"" not in mp      # no bounding across the Moon
    assert "measureWalk(phi" not in SRC.split("const makePiece0")[1]      # nobody paces with a measuring reel any more


def test_moon_camera_tilts_up_enough_to_show_the_moon_and_the_python_tables_match():
    assert "ln.tilt ? 0.2 * d : 0" in SRC
    from pipeline import world_format as wf
    assert wf.PART_ACTS["moon"] == "stack" and wf.piece_of("thing:moon")[2] and "tape" not in wf.piece_of("earth")[2]
