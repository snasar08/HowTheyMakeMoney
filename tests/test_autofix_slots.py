"""Dec 10: every autofix rule that moves a build-room shot's camera takes the next slot of the planner's ranked list (never a free yaw / k edit)."""
import copy
import json
import re
from pathlib import Path

import pytest

from pipeline import quality_gates as qg, toon

ROOT = Path(__file__).resolve().parent.parent


def _plan():
    d = json.loads((ROOT / "content" / "scripts" / "229-build-nintendo.json").read_text(encoding="utf-8"))
    return toon.ah_shots(toon.make_plan(d))


CAMERA_RULES = ["repeated_shot", "face_hidden", "back_only", "face_covered", "faces_lens", "hero_small", "hero_off_frame", "hero_huge", "occlusion", "text_off_screen", "same_framing", "same_zone"]


@pytest.mark.parametrize("rule", CAMERA_RULES)
def test_every_camera_autofix_takes_a_planner_slot(rule):
    shots = _plan()
    i = next(n for n, s in enumerate(shots) if s.get("slots") and n > 2 and (s.get("act") or {}).get("kind") in ("show_product", "play_game", "type_code"))
    before = copy.deepcopy(shots[i]["alt"])
    done = qg.autofix(shots, {"fails": [{"rule": rule, "shot": i, "frame": shots[i]["a"], "detail": "x"}], "heads": {}})
    assert done and "planner slot" in done[0], (rule, done)
    assert shots[i]["alt"] != before
    assert shots[i]["alt"] in shots[i]["slots"], "the camera is one of the planner's listed slots, not a free yaw / k edit"


def test_rule_wishes_pick_the_matching_slot():
    from pipeline import framing as fr
    shots = _plan()
    other = lambda n: [a for a in fr.ranked_slots(shots, n, None, limit=24, thin_max=12) if fr.side(a) != fr.side(shots[n]["alt"])]
    i = next(n for n, s in enumerate(shots) if s.get("slots") and n > 2 and (s.get("act") or {}).get("kind") == "show_product" and other(n))      # (a shot with a clear slot on the other side)
    cur = shots[i]["alt"]
    fr.retake(shots, i, fr.want_other_side)
    assert fr.side(shots[i]["alt"]) != fr.side(cur)


def test_door_shot_camera_comes_from_its_short_list():
    from pipeline import framing as fr
    shots = _plan()
    i = next(n for n, s in enumerate(shots) if (s.get("act") or {}).get("kind") == "door_wave")
    qg.autofix(shots, {"fails": [{"rule": "repeated_shot", "shot": i, "frame": 0, "detail": "x"}], "heads": {}})
    assert {k: shots[i]["alt"][k] for k in ("k", "yaw", "dy", "dx")} in fr.DOOR_SLOTS
