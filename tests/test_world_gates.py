"""Round 10 WORLD gates (Sam's eye check of lego9): label_overlap / label_cropped, presenting, face_covered, unsupported."""
from pipeline.quality_gates import check


def probe(**kw):
    p = {"f": 10, "shot": 0, "world": True, "line": 0, "kind": "act", "act": "stack_bricks", "pose": "walk", "yaw": 0.0,
         "hero": {"hPct": 45.0, "fullH": 45.0, "inFrame": True, "box": [-0.3, -0.5, 0.3, 0.4]}, "facing": 0.3, "face": [0, 0.3, 0.1, 1],
         "occluders": [], "sit": {"sitting": False, "seat": True}, "motion": 3.0, "limb": 0.6, "armsOut": False, "armHeld": False, "tl": 1.5, "idle": False, "text": {"n": 0, "off": 0}}
    p.update(kw)
    return p


def rules(**kw):
    return {x["rule"] for x in check([probe(**kw)])["fails"]}


CAP = {"rect": [-0.8, 0.67, 0.8, 0.92], "capH": 6.6, "layer": "overlay", "over": [], "behind": 0}


def test_clean_probe_passes():
    assert not rules()


def test_second_label_beside_caption_fails_in_act_shot():
    assert "label_overlap" in rules(label=CAP, rl=[{"r": [-0.3, -0.2, 0.3, 0.0], "ins": True}])


def test_cropped_label_fails():
    assert "label_cropped" in rules(rl=[{"r": [-1.4, -0.2, -0.5, 0.0], "ins": False}])


def test_one_label_in_wide_shot_is_fine_two_are_not():
    one = [{"r": [-0.3, -0.2, 0.3, 0.0], "ins": True}]
    assert "label_overlap" not in rules(kind="wide", rl=one, payoff=[-0.5, -0.5, 0.5, 0.5])
    assert "label_overlap" in rules(kind="wide", rl=one + [{"r": [0.4, -0.2, 0.9, 0.0], "ins": True}])


def test_presenting_over_40_percent_fails():
    assert "presenting" in rules(pres=0.5, onObj=0.0)
    assert "presenting" not in rules(pres=0.25, onObj=0.5)


def test_face_covered_fails():
    assert "face_covered" in rules(headHidden=0.6, headBy="CylinderGeometry")
    assert "face_covered" not in rules(headHidden=0.2)


def test_unsupported_rope_fails():
    assert "unsupported" in rules(unsup=["tape end 1 hangs 11.0 above the ground, in no hand"])
