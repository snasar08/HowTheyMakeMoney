"""Dec 9 (HANDS-ON, tea8): the three cup inserts (sheet tiles 1, 3, 5 = frames 7, 50, 100) were the same cup on its saucer, and repeated_inserts (object-crop SSIM) did not notice. The object-size check must."""
import json
from pathlib import Path

from pipeline import quality_gates as qg
from pipeline.repeat_check import repeated_inserts, repeated_objects

FX = Path(__file__).parent / "fixtures" / "tea8"
PROBES = json.loads((FX / "t8_probe_inserts_1_3_5.json").read_text(encoding="utf-8"))
PREFIX = str(FX / "t8_")


def test_old_crop_ssim_missed_the_three_cups():
    items = [(p["shot"], f"{PREFIX}{p['f']}.jpg", p["obj"]["box"]) for p in PROBES]
    assert repeated_inserts(items) == []          # 0.43 / 0.25 / 0.27 < 0.45: the grayscale crop depends on the backdrop, not the object


def test_same_object_size_catches_tea8_inserts_1_3_5():
    fails = repeated_objects([(p["shot"], "hand_serve", p["obj"]["wsize"]) for p in PROBES])
    assert [f["shot"] for f in fails] == [2, 4] and all(f["rule"] == "repeated_shot" for f in fails)


def test_gate_flags_them_through_check_repeat_hands():
    shots = [{"act": {"kind": "hand_serve"}, "view": "x"} for _ in range(5)]
    fails = qg.check_repeat_hands(PROBES, PREFIX, shots)
    assert {f["shot"] for f in fails} >= {2, 4}


def test_a_different_object_is_not_flagged():
    cup, box = PROBES[0]["obj"]["wsize"], [0.439, 0.257, 0.337]
    assert repeated_objects([(0, "hand_serve", cup), (1, "hand_open", box)]) == []
    assert repeated_objects([(0, "hand_pour", [0.4, 0.594, 0.4]), (1, "hand_open", [0.4, 0.613, 0.4])]) == []      # a coincidental height of two different acts (tea9: milk pour 0.613 m, tea bag out of the box 0.594 m)


def _p(shot, box, hbox, gap, unsup=(), pen=0.004):
    return {"shot": shot, "f": 10 + shot, "hands": True, "rig": True, "obj": {"share": 0.3, "full": True, "box": box, "occ": [], "sleeve": 0, "colours": 5, "handsIn": 2, "handPen": pen, "handBoxes": hbox, "handGap": gap, "unsup": list(unsup)}}


def test_hand_contact_needs_a_hand_on_the_object():
    shots = [{"act": {"kind": "hand_serve"}, "view": "x"}] * 4
    ok = _p(0, [-0.5, -0.4, 0.5, 0.3], [[-0.7, -0.5, -0.45, -0.2]], 0.0)                   # a hand box overlaps the object box and its sphere sits 4 mm inside a part box
    apart = _p(1, [-0.5, -0.4, 0.5, 0.3], [[-0.95, -0.5, -0.75, -0.2], [0.8, -0.5, 0.95, -0.2]], 0.2, pen=0)      # two arms apart, the cup floats between them
    far = _p(2, [-0.5, -0.4, 0.5, 0.3], [[-0.7, -0.5, -0.45, -0.2]], 0.12, pen=0)                  # boxes overlap on screen but the hand is 12 cm in front of the object
    rules = {(f["rule"], f["shot"]) for f in qg.check_hands([ok, apart, far], shots)}
    assert ("hand_contact", 0) not in rules and ("hand_contact", 1) in rules and ("hand_contact", 2) in rules


def test_unsupported_object_fails():
    shots = [{"act": {"kind": "hand_pour"}, "view": "x"}] * 2
    fl = qg.check_hands([_p(0, [-0.5, -0.4, 0.5, 0.3], [[-0.7, -0.5, -0.45, -0.2]], 0.0, ["jug#1 base 0.30 m over the table"]), _p(1, [-0.5, -0.4, 0.5, 0.3], [[-0.7, -0.5, -0.45, -0.2]], 0.0)], shots)
    assert {(f["rule"], f["shot"]) for f in fl} == {("unsupported", 0)}


def test_same_framing_and_faces_lens_port():
    def hp(shot, cx, cy, r, ang):
        return {"shot": shot, "f": shot, "hands": True, "hero": {"box": [-0.5, -0.5, 0.5, 0.5]}, "head": {"cx": cx, "cy": cy, "r": r}, "face": {"ang": ang}}
    fl = qg.check_framing([hp(0, 0.0, 0.3, 0.2, 60), hp(1, 0.05, 0.32, 0.21, 70), hp(2, 0.6, 0.3, 0.2, 80)])
    assert [(f["rule"], f["shot"]) for f in fl] == [("same_framing", 1)]
    fl = qg.check_framing([hp(0, 0.0, 0.3, 0.2, 10), hp(1, 0.6, 0.3, 0.3, 12), hp(2, -0.6, 0.1, 0.4, 70)])
    assert {f["rule"] for f in fl} == {"faces_lens"}
