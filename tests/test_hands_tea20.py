"""Dec 10 (HANDS-ON cloud run 48601669752: tea19 / hands2b / hands3b): the plan predicts the 'same object' rule, every ingredient has its own package, a reused mid camera or a camera that measured a long forearm is not planned."""
import json
from pathlib import Path

from pipeline import hands, hands_obj
from pipeline.repeat_check import repeated_objects

ROOT = Path(__file__).resolve().parent.parent


def _script(slug):
    return json.loads(next((ROOT / "content/scripts").glob(f"{slug}-*.json")).read_text(encoding="utf-8"))


def test_every_ingredient_has_its_own_package():
    got = {x: hands.pkg_of(x) for x in ("lemon juice", "water", "honey", "lemonade", "milk", "chocolate syrup", "hot water", "cocoa")}
    assert got == {"lemon juice": "lemon", "water": "jug", "honey": "honey", "lemonade": "pitcher", "milk": "carton", "chocolate syrup": "syrup", "hot water": "kettle", "cocoa": "tin"}


def test_a_pour_fills_the_jug_until_a_line_pours_it_into_the_cup():
    th = hands.hands_theme(_script("229"))
    assert th["jug"]
    arg = lambda text, obj: hands.act_for({"step": "pour", "hands": obj, "text": text}, th)["arg"]
    assert arg("Add cold water to the jug.", "water")["target"] == "pitcher"
    assert arg("Sweeten it with a little honey and stir.", "honey")["target"] == "pitcher"
    assert arg("Pour the lemonade into your cup and enjoy.", "lemonade")["target"] == "tumbler"      # Dec 10: the lemonade vessel is a glass, whatever the line calls it
    assert hands.act_for({"step": "pour", "hands": "milk", "text": "pour it into your mug."}, hands.hands_theme(_script("230")))["arg"]["target"] == "mug"


def test_sub_needs_use_real_word_boundaries():
    assert "\x08" not in Path(hands.__file__).read_text(encoding="utf-8")
    import re
    assert re.search(hands.SUB_NEEDS[("serve", "dunk")], "a cup of tea") and not re.search(hands.SUB_NEEDS[("serve", "dunk")], "a steaming cup")


def test_predicted_clash_is_the_gates_rule_with_a_margin(monkeypatch):
    a, b, c = (0.547, 0.39), (0.560, 0.39), (0.345, 0.243)
    assert hands_obj.clash(a, b) and not hands_obj.clash(a, c) and not hands_obj.clash(None, a)
    items = [(7, "hand_pour", [a[1], a[0], a[1]]), (11, "hand_pour", [b[1], b[0], b[1]])]
    assert repeated_objects(items)            # the gate flags the pair the planner calls a clash


def _tab(monkeypatch, obj):
    monkeypatch.setitem(hands_obj._CACHE, "t", {"obj": obj})


def test_insert_becomes_a_result_when_every_step_would_repeat_an_object(monkeypatch):
    _tab(monkeypatch, {"serve|lift||mug": {"h": 0.40, "w": 0.40}, "serve|stir||mug": {"h": 0.402, "w": 0.4}, "serve|sip||mug": {"h": 0.401, "w": 0.4}, "serve|hold||mug": {"h": 0.4, "w": 0.4}, "serve|wrap||mug": {"h": 0.4, "w": 0.4}})
    arg = {"line": "Stir your hot chocolate until the colour is even.", "obj": "mug of hot chocolate", "vessel": "mug"}
    first = hands.pick_insert_sub("hand_serve", arg, {}, set(), [])
    assert first in ("lift", "stir", "sip", "hold", "wrap")
    ins_sigs = [("serve", hands_obj.sig("serve", first, "", "mug"))]
    assert hands.pick_insert_sub("hand_serve", arg, {}, set(), ins_sigs) is False           # nothing new to show: the caller plans a result shot
    assert hands.pick_insert_sub("hand_pour", {"line": "x", "obj": "milk"}, {}, set(), ins_sigs) is None   # an act with no measured object keeps the old order


def test_a_distinct_step_is_kept_an_insert(monkeypatch):
    _tab(monkeypatch, {"serve|lift||mug": {"h": 0.40, "w": 0.40}, "serve|stir||mug": {"h": 0.60, "w": 0.40}, "serve|sip||mug": {"h": 0.402, "w": 0.4}, "serve|hold||mug": {"h": 0.4, "w": 0.4}, "serve|wrap||mug": {"h": 0.401, "w": 0.4}})
    arg = {"line": "Stir your hot chocolate until the colour is even.", "obj": "mug of hot chocolate", "vessel": "mug"}
    assert hands.pick_insert_sub("hand_serve", arg, {}, set(), [("serve", (0.40, 0.40))]) == "stir"


def test_mid_cameras_are_fresh_and_never_the_measured_hidden_work(monkeypatch):
    heads = []
    full = hands.mid_cands(-1, heads)
    assert full
    fresh = hands.mid_cands(-1, heads, (full[0],))
    assert full[0] not in fresh or len(full) == 1
    _tab(monkeypatch, {})
    monkeypatch.setitem(hands_obj._CACHE, "t", {"head": {hands_obj.head_key(full[0], -1, "pour"): {"max": 0.13, "n": 1}}})
    assert hands_obj.head_bad(full[0], -1, "hand_pour_mid") and full[0] not in hands.mid_cands(-1, heads, (), "pour")


def test_a_camera_with_a_measured_long_forearm_is_known(monkeypatch):
    monkeypatch.setitem(hands_obj._CACHE, "t", {"fore": {hands_obj.fore_key("acthIz", "hand_serve", "stir"): {"max": 2.57, "n": 2}}})
    assert hands_obj.fore_bad("acthIz", "hand_serve", "stir") and not hands_obj.fore_bad("acthIz", "hand_serve", "lift") and not hands_obj.fore_bad("acthIf", "hand_serve", "stir")


def test_learn_records_size_fore_and_head(monkeypatch, tmp_path):
    monkeypatch.setattr(hands_obj, "TABLE", tmp_path / "t.json")
    hands_obj.reload()
    shots = [{"view": "acthIz", "act": {"kind": "hand_serve", "arg": {"sub": "stir"}}}, {"view": "actmidA", "act": {"kind": "hand_serve_mid", "arg": {"hs": -1}}}]
    probes = [{"shot": 0, "hands": True, "rig": True, "obj": {"wsize": [0.4, 0.2, 0.4], "fore": 2.5}}, {"shot": 1, "hands": True, "rig": False, "obj": {"headOver": 0.13}}]
    assert hands_obj.learn(probes, shots) == 3
    assert hands_obj.sig("serve", "stir") == (0.2, 0.4) and hands_obj.fore_bad("acthIz", "hand_serve", "stir") and hands_obj.head_bad("actmidA", -1, "hand_serve")
    hands_obj.reload()


def test_person_cut_in_a_mid_hides_the_bystanders():
    from pipeline import hands_gate
    shots = [{"view": "actmidA", "act": {"kind": "hand_pour_mid", "arg": {"hs": -1, "spot": "table", "surf": "mat"}}}]
    assert "bystanders hidden" in hands_gate._swap(shots, 0, {}, {"person_cut_edge"}) and shots[0]["act"]["arg"]["noextra"] == 1


def test_autofix_never_pulls_unrelated_levers():
    """Dec 10: person_cut_edge / work_hidden never change the kit; floating_prop changes the place first"""
    from pipeline import hands_gate
    assert hands_gate.KIT_RULES == {"floating_prop", "obj_occluded"}
    assert not ({"person_cut_edge", "work_hidden"} & hands_gate.KIT_RULES)
