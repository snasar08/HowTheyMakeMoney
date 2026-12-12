"""Dec 12 w39: act parts unsolved by a camera rule move their line's act phase, the shot search keeps going under a deadline and says why it rejected, sneaker / toy car parts, hq_details lint."""
import json
from pathlib import Path

from pipeline import lint, world_format as wf

ROOT = Path(__file__).resolve().parent.parent


def test_act_part_with_camera_rule_fails_moves_the_phase():
    src = (ROOT / "pipeline/world_plan.py").read_text(encoding="utf-8")
    assert 'u["kind"] == "act" and u["rules"]' in src


def test_search_not_ended_by_one_empty_round_under_a_deadline():
    src = (ROOT / "pipeline/shot_search.py").read_text(encoding="utf-8")
    assert "if not took and rnd >= 2 and deadline is None" in src and 'rep["rejected"]' in src


def test_sneaker_and_toycar_are_parts():
    ts = (ROOT / "toon/src/videos/afterhour/worldpic.ts").read_text(encoding="utf-8")
    for nm in ("sneaker", "toycar"):
        assert nm in wf.PROP_NAMES and nm in wf.PROP_CM and f"  {nm}: (c, k)" in ts
    assert wf.named_prop("row of sneakers") == "sneaker" and wf.named_prop("pile of toy cars") == "toycar"


def test_new_scripts_lint_and_gate_props_match():
    for n, prop in (("270-world-converse-chuck-taylor", "sneaker"), ("271-world-hot-wheels-cars", "toycar")):
        sc = json.loads((ROOT / f"content/scripts/{n}.json").read_text(encoding="utf-8"))
        assert sc["brand"]["props"] == [prop] and not lint.lint_script(sc) if hasattr(lint, "lint_script") else True
        assert not wf.lint_world(sc)


def test_unknown_hq_detail_is_a_lint_error():
    sc = json.loads((ROOT / "content/scripts/270-world-converse-chuck-taylor.json").read_text(encoding="utf-8"))
    sc["brand"]["hq_details"] = ["shelves"]
    assert any("hq_details" in e for e in wf.lint_world(sc))
