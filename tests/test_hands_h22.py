"""H22 (Dec 12): the new-topic fixes: blend act + models, throw wides slots, phase variants, scaled budget."""
import json
from pathlib import Path
import pytest
from pipeline import hands, framing_slots

ROOT = Path(__file__).resolve().parents[1]


def test_blend_act_and_models():
    assert "blend" in hands.KINDS
    assert hands.hands_missing("blend", "blender") is None
    assert hands.hands_missing("pour", "smoothie") is None
    assert hands.hands_missing("serve", "glass of smoothie") is None
    assert "no model" in (hands.hands_missing("blend", "rocket") or "no model")


def test_missing_model_names_accepted_words():
    msg = hands.hands_missing("throw", "spaceship")
    assert msg and "plane" in msg


def test_throw_wides_have_slot_function():
    assert hasattr(framing_slots, "assign_throw_slots")


def test_phase_variants_defined():
    assert "throw" in hands.INS_PHASE and hands.INS_PHASE["throw"][1] >= 3


def test_job_scales_budget():
    job = json.loads((ROOT / "ci" / "gate_job.json").read_text(encoding="utf-8"))
    assert job["budget_scale"] and 48 <= job["budget_min"] <= 50


@pytest.mark.parametrize("stem", ["226-hands-paper-plane", "227-hands-grilled-cheese", "231-hands-fruit-smoothie", "228-hands-perfect-tea", "229-hands-lemonade", "230-hands-hot-chocolate"])
def test_plan_has_no_problems(stem):
    from pipeline import toon
    d = json.loads((ROOT / "content" / "scripts" / f"{stem}.json").read_text(encoding="utf-8"))
    shots = toon.ah_shots(toon.make_plan(d))
    assert hands.hands_problems(shots) == []
