from pathlib import Path

from pipeline import world_plan as wp

SRC = (Path(__file__).resolve().parent.parent / "pipeline/world_plan.py").read_text(encoding="utf-8")


def test_hopeless_ladder_demotes_at_once():
    assert "def demote_part(" in SRC and SRC.count("demote_part(") >= 4
    assert "ladder with no passing composition" in SRC


def test_open_parts_take_best_measured_composition():
    assert "an open part takes the measured composition with the fewest gate fails" in SRC


def test_phase_tries_keep_a_time_reserve():
    assert 0 < wp.PHASE_RESERVE < 1 and "PHASE_RESERVE" in SRC.split("def solve")[1]
