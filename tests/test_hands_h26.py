"""H26: a line never shows one hand step twice, a step is shown by one insert per reel (decorate / plant), an intro line takes only steps no other line names (cupcake260 / plant261, cloud 48981294143)."""
import json
from pathlib import Path

from pipeline import hands, toon

ROOT = Path(__file__).resolve().parent.parent


def _plan(stem):
    d = json.loads((ROOT / "content/scripts" / f"{stem}.json").read_text(encoding="utf-8"))
    return toon.ah_shots(toon.make_plan(d), search=False)


def _inserts(shots):
    return [(s["act"]["arg"].get("line"), s["act"]["arg"].get("sub")) for s in shots if str(s["act"]["kind"]).startswith("hand_") and not str(s["act"]["kind"]).endswith("_mid")]


def test_every_step_has_distinct_substeps_for_three_pieces():
    txt = "then squeeze pink frosting from a piping bag in a big swirl frosting"
    assert len(hands.subs_for("decorate", txt)) >= 3 and len(hands.subs_for("plant", "then scoop soft soil into the pot with a trowel soil")) >= 3


def test_decorate_reel_never_repeats_a_step_and_intro_is_hero_shots():
    shots = _plan("260-hands-decorate-cupcake")
    ins = _inserts(shots)
    assert len(ins) == len(set(ins)) and len({sub for _l, sub in ins}) == len(ins)      # one insert per hand step in the whole reel
    assert not [p for p in hands.hands_problems(shots) if "step_repeat" in p]
    assert not any(str(s["act"]["kind"]) == "hand_decorate" for s in shots[:4])      # the intro line (names no step) is hero shots


def test_plant_reel_never_repeats_a_step():
    shots = _plan("261-hands-plant-seed")
    ins = _inserts(shots)
    assert len({sub for _l, sub in ins}) == len(ins)
    assert not [p for p in hands.hands_problems(shots) if "step_repeat" in p]


def test_lint_flags_a_step_shown_twice_in_a_line():
    shots = _plan("260-hands-decorate-cupcake")
    i = next(k for k, s in enumerate(shots) if str(s["act"]["kind"]) == "hand_decorate")
    dup = json.loads(json.dumps(shots[i]))
    dup["view"] = shots[i]["view"]
    shots2 = shots[: i + 1] + [dup] + shots[i + 1:]
    assert any("step_repeat" in p for p in hands.hands_problems(shots2))
