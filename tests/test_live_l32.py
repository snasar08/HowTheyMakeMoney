"""Dec 12 (L32): ONE live act list, the space field + rocket part, the cloud calibration hook, loops."""
import re
from pathlib import Path

from pipeline import act_loops, act_motion, lint, plan_check, room_kits

ROOT = Path(__file__).resolve().parent.parent


def test_one_list_is_consistent():
    usable = room_kits.live_usable_acts()
    assert set(room_kits.LIVE_ACTION_ACTS) <= set(usable)
    assert "trophy_lift" in room_kits.LIVE_ACTION_ACTS
    assert "goal_celebrate" not in room_kits.LIVE_ACTION_ACTS
    assert not ({"stack_boxes", "sort_records", "build_model"} & set(room_kits.LIVE_ACTION_ACTS))


def test_plan_check_defined_acts_regex_finds_acts():
    assert len(plan_check._defined_acts()) > 90


def test_guide_line_lists_exactly_the_live_acts():
    g = (ROOT / "content" / "WRITER_GUIDE.md").read_text(encoding="utf-8")
    line = next(x for x in g.splitlines() if "The live act list (ONE list" in x)
    got = set(re.findall(r"[a-z][a-z_0-9]+", line.split("ONE list", 1)[1]))
    for a in room_kits.LIVE_ACTION_ACTS:
        assert a in got, a


def test_space_field_and_rocket_part():
    assert room_kits.LIVE_PARTS["rocket_launch"] == "launch_rocket"
    assert "space" in room_kits.LIVE_ZONES
    assert set(room_kits.LIVE_SPACE_ACTS) == {"space_experiment", "space_float", "spacewalk", "launch_rocket"}


def test_pic_dead_and_missing_exist():
    assert callable(act_motion.pic_dead) and callable(act_motion.missing) and callable(act_motion.ensure)
    assert act_motion.pic_dead("no_such_act_xyz", "face") in (True, False)


def test_run_gate_has_calibrate_hook_and_workflow_copies_tables():
    assert "act_motion" in (ROOT / "ci" / "run_gate.py").read_text(encoding="utf-8")
    assert "act_calib.json" in (ROOT / ".github" / "workflows" / "style-gate.yml").read_text(encoding="utf-8")


def _walk(n, speed=0.5):
    rows = []
    for i in range(0, 200):
        t = i / 30
        s = __import__("math").sin(t * 2 * 3.14159 / 1.2)
        rows.append([t, 0.3 * s, 1.0, 0.3, -0.3 * s, 1.0, 0.3, 0, 0, 0])
    return rows


def test_act_loops_finds_seamless_moving_loop():
    r = act_loops.find(_walk(0))
    assert r and r["gap"] <= act_loops.SEAM_MAX and r["moving"] > 0.8


def test_act_loops_rejects_one_shot():
    rows = [[i / 30, 0.0 + min(i / 60, 1) * 0.8, 1.0, 0.3, 0, 1.0, 0.3, 0, 0, 0] for i in range(200)]
    assert act_loops.find(rows) is None
