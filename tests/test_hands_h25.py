"""H25: the joint solve never counts a partner move it cannot keep (fortune232, cloud 48971653059)."""
import tempfile
from pathlib import Path

from PIL import Image

import json

from pipeline import framing_slots as fs, hands, plan_check, shot_search as ss, toon

ROOT = Path(__file__).resolve().parent.parent


def _render(plan, shots, frames, prefix, scale):
    Path(prefix).parent.mkdir(parents=True, exist_ok=True)
    out = []
    for f in frames:
        Image.new("RGB", (8, 8)).save(f"{prefix}{f}.jpg")
        out.append({"f": f})
    return out


class _Gate:
    """shot 2 repeats shot 0 while shot 0 is the planner's own (t 0); a shot never compared with a missing earlier shot (as the pixel checks)"""

    def __init__(self, refuse):
        self.refuse = refuse
        self.joint_ok = (lambda cur, i, cand: not (i == 0 and cand.get("t", 0) in self.refuse)) if refuse else None

    def kind(self, sh, pr):
        return "insert"

    def shot_fails(self, pr, sh, prefix):
        return []

    def repeat(self, i, rec, earlier):
        sh = {e["i"]: e["shot"] for e in earlier}
        if i == 2 and 0 in sh and sh[0].get("t", 0) == 0:
            return ["repeated_shot"], 0.6
        return [], 0.1

    def partners(self, i, rec, earlier):
        return [0] if i == 2 else []


def _run(refuse, monkeypatch):
    monkeypatch.setattr(fs, "check_predicted", lambda *a, **k: None)
    shots = [{"a": 10 * i, "n": 10, "t": 0, "view": i} for i in range(4)]
    rep = ss.search(shots, {"x": 1}, lambda s, i, k, r: [dict(s[i], t=t) for t in (1, 2)], _Gate(refuse), render=_render, cache_dir=tempfile.mkdtemp(), k=2, rounds=2, slots=1)
    return rep, [s["t"] for s in shots]


def test_a_partner_move_a_plan_rule_refuses_is_not_a_move(monkeypatch):
    rep, ts = _run({1, 2}, monkeypatch)
    assert rep["unresolved"] == [2] and ts == [0, 0, 0, 0]      # before H25: unresolved [] (the refused shot vanished from the walk) and the props unchanged


def test_a_legal_partner_move_resolves_and_is_applied(monkeypatch):
    rep, ts = _run({1}, monkeypatch)
    assert rep["unresolved"] == [] and ts[0] == 2 and rep["changed"] == [0]


def test_what_the_search_reports_resolved_is_what_it_applies(monkeypatch):
    for refuse in (set(), {1}, {1, 2}):
        rep, ts = _run(refuse, monkeypatch)
        if not rep["unresolved"]:
            assert ts[0] != 0


def test_the_new_decorate_and_plant_acts_are_known_to_the_planner():
    for step, obj in (("decorate", "cupcake"), ("frost", "frosting"), ("sprinkle", "sprinkles"), ("top", "cherry"), ("plant", "seed"), ("scoop", "soil"), ("pat", "soil"), ("sprout", "pot")):
        assert hands.hands_missing(step, obj) is None, (step, obj)
    assert hands.hands_missing("patrol", "x")      # : "pat" is a whole word, not a prefix
    assert "" not in (ROOT / "pipeline/hands.py").read_text(encoding="utf-8")


def test_a_line_that_names_no_single_step_may_show_any_step():
    assert hands.subs_for("decorate", "Decorate a cupcake in four easy steps.") == ["frost", "ring", "peak", "sprinkle", "top"]      # H26: three frosting steps
    assert hands.subs_for("decorate", "Now shake colourful sprinkles over the swirl.") == ["sprinkle"]
    assert hands.subs_for("plant", "Then scoop soft soil into the pot with a trowel.") == ["soil", "fill", "pot"]  # (scoop: H26 three steps)
    assert hands.subs_for("plant", "Make a new plant in four easy steps.") == ["soil", "fill", "pot", "seed", "press", "pat", "sprout"]


def test_the_two_new_topics_plan_clean_and_show_every_step():
    for f, subs in (("260-hands-decorate-cupcake", {"frost", "sprinkle", "top"}), ("261-hands-plant-seed", {"soil", "seed", "pat", "sprout"})):
        d = json.loads((ROOT / "content/scripts" / f"{f}.json").read_text(encoding="utf-8"))
        assert not plan_check.run(str(ROOT / "content/scripts" / f"{f}.json"), "hands").get("missing")
        sh = toon.ah_shots(toon.make_plan(d), search=False)
        assert subs <= {(s["act"].get("arg") or {}).get("sub") for s in sh}
        assert not [p for p in hands.hands_problems(sh) if "wrong_" in p]
