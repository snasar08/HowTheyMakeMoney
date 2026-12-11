"""Dec 10 (hands2g): the vessel follows the drink the script names: lemonade -> glass, hot chocolate -> mug, tea -> cup on a saucer."""
import json
from pathlib import Path

import pytest

from pipeline import hands, quality_gates as qg, toon

ROOT = Path(__file__).resolve().parent.parent


def _reel(prefix):
    f = next((ROOT / "content/scripts").glob(prefix + "*.json"))
    plan = toon.make_plan(json.loads(f.read_text(encoding="utf-8")))
    return toon.ah_shots(plan, search=False)


def test_drink_vessel_follows_the_drink_not_the_word_cup():
    assert hands.drink_vessel("cup of lemonade") == "glass"
    assert hands.drink_vessel("glass of orange juice") == "glass"
    assert hands.drink_vessel("mug of hot chocolate") == "mug"
    assert hands.drink_vessel("cup of tea") == "cup"
    assert hands.drink_vessel("How To Brew The Perfect Cup Of Tea") == "cup"
    assert hands.drink_vessel("a box") == ""


@pytest.mark.parametrize("prefix,vessel,target", [("228-", "cup", "mug"), ("229-", "glass", "tumbler"), ("230-", "mug", "mug")])
def test_the_planner_picks_the_drinks_vessel_for_every_serve_and_pour(prefix, vessel, target):
    shots = _reel(prefix)
    for s in shots:
        k, a = s["act"]["kind"], s["act"]["arg"]
        if "serve" in k:
            assert a["vessel"] == vessel
        if "pour" in k and a.get("target") != "pitcher":
            assert a["target"] == target
    assert not [p for p in hands.hands_problems(shots) if "wrong_vessel" in p]


def test_plan_rule_and_gate_catch_a_teacup_serving_lemonade():
    shots = _reel("229-")
    i = next(j for j, s in enumerate(shots) if "serve" in s["act"]["kind"])
    shots[i]["act"]["arg"]["vessel"] = "cup"
    assert any("wrong_vessel" in p and f"shot {i}:" in p for p in hands.hands_problems(shots))
    probe = {"shot": i, "hands": True, "f": 1, "obj": {"share": 0.2, "full": True, "box": [0, 0, 0.5, 0.5]}}
    assert "wrong_vessel" in {f["rule"] for f in qg.check_hands([probe], shots)}


def test_tea_stays_a_cup_and_a_pitcher_pour_is_never_wrong():
    assert hands.vessel_problem("hand_serve", {"vessel": "cup", "obj": "cup of tea"}) == ""
    assert hands.vessel_problem("hand_pour", {"target": "pitcher"}, "cup of lemonade") == ""
    assert hands.vessel_problem("hand_pour", {"target": "mug"}, "cup of lemonade")
    assert hands.vessel_problem("hand_pour", {"target": "mug", "obj": "lemon juice"}, "") == ""      # an ingredient is not the drink
