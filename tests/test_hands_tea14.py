"""Dec 10 (tea13 review): held-vessel + wall-text gates, the pour camera side, mids planned from a slot list with the repeat key checked at plan time."""
import json
from pathlib import Path

from pipeline import hands, quality_gates as qg

TEA = Path(__file__).resolve().parent.parent / "content" / "scripts" / "228-hands-perfect-tea.json"


def _p(held=None, signs=None, shot=11):
    return {"f": 10, "shot": shot, "hands": True, **({"held": held} if held else {}), **({"signs": signs} if signs is not None else {})}


GOOD = {"up": 49, "away": 90, "pouring": True, "over": True, "spoutHidden": False, "cupHidden": False, "tipIn": True, "cupIn": True}


def test_held_vessel_upright_over_visible_cup_passes():
    assert qg.check_held([_p(GOOD)]) == []


def test_held_tilt_fails_past_100_degrees():
    f = qg.check_held([_p({**GOOD, "up": 160})])
    assert [x["rule"] for x in f] == ["held_tilt"]
    assert qg.check_held([_p({**GOOD, "up": 100})]) == []


def test_pour_spout_must_be_over_the_cup_and_seen():
    assert {x["rule"] for x in qg.check_held([_p({**GOOD, "over": False})])} == {"spout_off_target"}
    assert {x["rule"] for x in qg.check_held([_p({**GOOD, "spoutHidden": True})])} == {"spout_hidden"}
    assert {x["rule"] for x in qg.check_held([_p({**GOOD, "away": 12})])} == {"spout_away"}      # tea13 shot 11: the camera on the handle side
    assert {x["rule"] for x in qg.check_held([_p({**GOOD, "cupHidden": True})])} == {"cup_hidden"}
    assert qg.check_held([_p({**GOOD, "pouring": False, "over": False, "cupHidden": True})]) == []     # not pouring yet: only the tilt is judged


def test_wall_text_is_fully_visible_or_fully_hidden():
    assert qg.check_held([_p(signs=[1.0, 0.0])]) == []
    f = qg.check_held([_p(signs=[0.5], shot=1)])
    assert [x["rule"] for x in f] == ["wall_text_partial"] and f[0]["shot"] == 1


def test_autofix_hides_a_partial_sign():
    shots = [{"act": {"arg": {}}} for _ in range(3)]
    done = qg.autofix(shots, {"fails": [{"rule": "wall_text_partial", "shot": 1}]})
    assert shots[1]["act"]["arg"]["nosign"] == 1 and "nosign" not in shots[0]["act"]["arg"] and done


def test_pour_inserts_never_look_from_the_handle_side():
    views = hands._views_for("hand_pour", False)
    assert views and all(hands.pour_side_ok(v) for v in views)
    assert hands.pour_side_ok("acthIi")          # tea13 shot 11: the camera on the kettle handle side - since Dec 10 the vessel is MIRRORED for it (acts/hands.ts), so the spout faces the lens


def test_mid_slot_never_repeats_a_repeat_key():
    seen, spots, lays = set(), [], []
    for hs in [-1, 1] * 6:
        sp, lay = hands.pick_mid_slot("pour", "actmidA", hs, seen, spots, lays)
        key = (sp, hands.LAY_CLASS[lay], hs)
        assert key not in seen
        seen.add(key); spots.append(sp); lays.append(sp)
    assert len({k[0] for k in seen}) >= 3


def test_planned_tea_reel_has_no_repeated_mid_key():
    from pipeline import toon
    sc = json.loads(TEA.read_text(encoding="utf-8"))
    sh = toon.ah_shots(toon.make_plan(sc))
    assert hands.hands_problems(sh) == []
    keys = [hands.mid_key(s["act"]["arg"]) for s in sh if s["act"]["kind"].endswith("_mid")]
    assert len(keys) == len(set(keys)) and len(keys) >= 6
    for s in sh:
        if s["act"]["kind"] == "hand_pour":
            assert hands.pour_side_ok(s["view"])


def test_pour_insert_must_show_the_pour():
    shots = [{"act": {"kind": "hand_pour"}}] * 12
    p = _p({**GOOD, "pouring": False, "up": 7}, shot=11)
    p["rig"] = True
    assert [x["rule"] for x in qg.check_held([p], shots)] == ["pour_not_shown"]
    assert qg.check_held([{**p, "held": GOOD}], shots) == []


def test_every_pour_insert_starts_in_the_steady_pour():
    from pipeline import toon
    sc = json.loads(TEA.read_text(encoding="utf-8"))
    ins = [s["act"] for s in toon.ah_shots(toon.make_plan(sc)) if s["act"]["kind"] == "hand_pour"]
    assert ins and all(float(a.get("off") or 0) == hands.INS_OFF["pour"] for a in ins)
