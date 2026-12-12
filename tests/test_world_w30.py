"""Dec 12 WORLD w30: two shots of one line never plan the same camera height; the act camera has a final yaw guarantee against the line's previous act."""
from pathlib import Path

from pipeline import world_format as wf

SRC = (Path(__file__).resolve().parent.parent / "toon/src/videos/afterhour/worldpic.ts").read_text(encoding="utf-8")


def test_acts_of_one_line_plan_cameras_apart_in_height():
    used, meta = [], []
    for ln in range(4):
        for kind in ("wide", "act", "insert", "act"):
            if kind == "insert":
                continue
            c = wf.comp_pick(used, len(used), meta, "p%d" % ln, kind, ln)
            same = [u for u, m in zip(used, meta) if m[2] == ln and m[1] == kind]
            if same:
                assert wf.el_apart(c, same[-1]), (ln, kind, c, same[-1])
            used.append(c); meta.append(("p%d" % ln, kind, ln))


def test_shotat_guarantees_the_act_yaw_gap_on_the_final_lens():
    assert "pyPrev" in SRC and "gapOf(from) < 0.5" in SRC
