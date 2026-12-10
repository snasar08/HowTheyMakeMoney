"""Dec 10 (Nintendo "First, carry in a desk." showed the hero idle beside a desk that was already there): the planner maps carry / bring / set-up verbs to carry_in, and the hero_idle_act / hero_act_line gates are blocking."""
import json
from pathlib import Path

from pipeline import quality_gates as qg
from pipeline import toon

ROOT = Path(__file__).resolve().parent.parent


def test_carry_verbs_map_to_a_carry_piece():
    desk = [{"name": "desk", "at": "p1"}]
    for line in ("First, carry in a desk.", "You bring in a desk.", "Then you wheel in the desk.", "You set up a desk.", "Put down a desk by the door."):
        assert toon.carry_piece(line, desk, 0), line
    assert toon.carry_piece("You buy a desk.", desk, 0) is None            # no carrying verb
    assert toon.carry_piece("First, carry in a desk.", desk, -1) is None   # a later cut: the piece is already there
    assert toon.carry_piece("You bring in a hot dog.", [{"name": "hot_dog", "at": "p1"}], 0) is None     # food / products / wall pieces / vehicles are never carried
    assert toon.carry_piece("You bring in a poster.", [{"name": "poster", "at": "wall1"}], 0) is None
    assert toon.carry_piece("You bring in a car.", [{"name": "car", "at": "p1"}], 0) is None
    assert toon.carry_piece("You carry in a lamp.", desk, 0) is None       # the piece the line names must be the new piece


def test_planner_plays_carry_in_on_the_nintendo_carry_line():
    script = json.loads((ROOT / "content/scripts/229-build-nintendo.json").read_text(encoding="utf-8"))
    plan = toon.make_plan(script, None)
    shots = toon.ah_shots(plan)
    sc = next(c for c in plan["scenes"] if "carry in a desk" in str(c.get("line")))
    room = [s for s in shots if s.get("build") and sc["a"] <= s["a"] < sc["a"] + sc["n"]]
    assert room and all((s["act"] or {}).get("kind") == "carry_in" for s in room)
    assert not qg.check_hero_acts(shots, plan["scenes"])           # the planner's own plan passes both rules


def _shot(kind, a=0, build=None, **kw):
    return {"a": a, "n": 30, "chars": [{"pose": "stand"}], "act": {"kind": kind} if kind else {}, "build": build, **kw}


def test_hero_idle_act_gate_blocks_idle_and_missing_acts():
    f = qg.check_hero_acts([_shot(None), _shot("stand"), _shot("emote"), _shot("type_code"), _shot("door_wave"), _shot("carry_in")])
    assert [x["shot"] for x in f] == [0, 1, 2] and {x["rule"] for x in f} == {"hero_idle_act"}
    assert not qg.check_hero_acts([{"a": 0, "n": 9, "chars": [], "act": {}}, _shot("show_product", act_pins=1)])      # no person / hand inserts are not judged


def test_hero_act_line_gate_and_autofix():
    b = {"pieces": [{"name": "desk", "at": "p1"}], "add": 0}
    scenes = [{"a": 0, "n": 60, "line": "First, carry in a desk.", "text": "First, carry in a desk.", "build": b}]
    shots = [_shot("type_code", 0, b), _shot("type_code", 30, {**b, "add": -1})]
    f = qg.check_hero_acts(shots, scenes)
    assert {x["rule"] for x in f} == {"hero_act_line"} and [x["shot"] for x in f] == [0, 1]
    done = qg.autofix(shots, {"fails": f}, {"scenes": scenes})
    assert [s["act"]["kind"] for s in shots] == ["carry_in", "carry_in"] and done
    assert not qg.check_hero_acts(shots, scenes)


def test_hero_idle_act_autofix_uses_the_piece():
    b = {"pieces": [{"name": "desk", "at": "p1"}], "add": 0}
    shots = [_shot("stand", 0, b)]
    f = qg.check_hero_acts(shots, [])
    qg.autofix(shots, {"fails": f}, None)
    assert shots[0]["act"]["kind"] == "type_code"
