"""Dec 11 (HANDS tea228 / lemonade229 / cocoa230, the coordinator's eye): a mid shows his FACE (three-quarter, not from above), no floating bystander heads, no upside-down text."""
from pipeline import framing_slots as fsl, hands, quality_gates as qg


def _mid(ang=40, el=10, **extra):
    p = {"shot": 0, "f": 1, "hands": True, "face": {"ang": ang}, "camEl": el, "head": {"cx": -0.14, "cy": 0.08, "r": 0.2},
         "obj": {"share": 0.1, "full": True, "box": [0, 0, 0.5, 0.5], "occ": [], "headShare": 0.05, "headOver": 0.0, "headClip": 1.0}, "arms": []}
    p.update(extra)
    return p


SHOTS = [{"act": {"kind": "hand_pour_mid", "arg": {}}, "view": "actmidA"}]
rules = lambda p, shots=SHOTS: {f["rule"] for f in qg.check_hands([p], shots)}


def test_face_turned_and_head_top_gates():
    assert not rules(_mid(48, 20)) & {"face_turned", "head_top"}
    assert "face_turned" in rules(_mid(57, 10))                  # tea228 shot 1: one eye at the edge
    assert "face_turned" in rules(_mid(63, 12))                  # tea228 shot 8: profile, no eyes
    assert "head_top" in rules(_mid(55, 36))                     # tea228 shot 12: the top of his head
    assert "head_top" in rules(_mid(55, 31))                     # tea228 shot 9
    assert not rules(_mid(55, 24)) & {"head_top"}                # tea228 shot 15: the face still reads
    insert = [{"act": {"kind": "hand_pour", "arg": {}}, "view": "acthIf"}]
    assert not rules(_mid(80, 40), insert) & {"face_turned", "head_top"}      # an insert has no face to read


def test_peek_head_gate():
    pk = [{"head": 0.9, "body": 0.0, "box": [-0.9, 0.2, -0.4, 0.6]}]
    assert "peek_head" in rules(_mid(peek=pk))
    assert "peek_head" not in rules(_mid())


def test_text_upside_down_gate():
    td = lambda ang, front=1, share=0.02: {"tdir": [{"ang": ang, "front": front, "share": share}]}
    assert "text_upside_down" in rules(_mid(**td(180)))          # tea228 shot 16: the LEAF & CO card
    assert "text_upside_down" in rules(_mid(**td(135)))
    assert "text_upside_down" not in rules(_mid(**td(60)))
    assert "text_upside_down" not in rules(_mid(**td(90)))       # sideways reads
    assert "text_upside_down" not in rules(_mid(**td(180, share=0.001)))      # a speck is not judged


def test_every_mid_camera_and_slot_reads_a_face():
    for hs in (-1, 1):
        cands = hands.mid_cands(hs, [], ())
        assert len(cands) >= 4
        for v in cands:
            assert hands.face_reads(v, hs) and hands.cam_el_at(v, hs) <= hands.EL_PLAN_MAX
            for _slot, sol in fsl.reach(v, hs):
                assert hands.face_reads(v, hs, sol["dolly"], sol["pan"])


def test_cam_el_matches_the_probe():
    # tea228 shot 12 (actmidN, hs -1, dolly 1.0999, pan [-0.1016, 0.2064, -0.2120]): the probe measured 36 deg
    assert abs(hands.cam_el_at("actmidN", -1, 1.0999, [-0.1016, 0.2064, -0.212]) - 36) <= 3
    # tea228 shot 1 (actmidA): measured face 57 -> the planner's angle after the same dolly / pan, before MID_TURN, was 54
    assert hands.MID_TURN < 1.0 and hands.face_angle("actmidA", -1) < 46


def test_new_mid_cameras_are_in_both_camera_tables():
    import re
    from pathlib import Path
    from pipeline import facemap
    ah = (Path(__file__).resolve().parent.parent / "toon/src/videos/afterhour/Ah.tsx").read_text(encoding="utf-8")
    for v in ("actmidU", "actmidUr", "actmidV", "actmidVr", "actmidW", "actmidWr", "actmidX", "actmidXr", "actmidZ", "actmidZr", "actmidY", "actmidYr", "actmidK", "actmidKr"):
        f, t, lk = facemap.VIEWS[v]
        m = re.search(rf"  {v}: \{{ from: \[([^\]]*)\], to: \[([^\]]*)\], look: \[([^\]]*)\]", ah)
        assert m and [float(x) for x in m.group(1).split(",")] == list(f) and [float(x) for x in m.group(3).split(",")] == list(lk)
        assert v in hands.MID_VIEWS


def test_mid_shot_types_rotate():
    # Dec 11 (H6): consecutive mids are different TYPES of picture (height band, head size, angle), not only different head slots
    a, b = ("eye", "mid", "3q"), ("eye", "mid", "side")
    assert not hands.types_apart(a, a) and not hands.types_apart(a, b)      # the same height + size is one picture
    assert hands.types_apart(a, ("high", "wide", "3q")) and hands.types_apart(a, ("low", "tight", "side"))
    assert not hands.types_apart(("low", "wide", "3q"), ("low", "wide", "front"))
    assert hands.shot_type(3, 0.21, 43) == ("low", "wide", "side") and hands.shot_type(22, 0.27, 22) == ("high", "tight", "3q")


def test_plan_flags_consecutive_same_type_mids_and_planned_reels_pass():
    import json
    from pathlib import Path
    root = Path(__file__).resolve().parent.parent
    for name in ("tea228", "lemonade229", "cocoa230"):
        shots = json.loads((root / "ci/gate_props" / f"{name}.json").read_text(encoding="utf-8"))["ah"]["shots"]
        assert not [m for m in hands.hands_problems(shots) if "mid_type_repeat" in m]
        mids = [hands.mid_type(shots[i]["act"]["arg"]) for i in fsl.mids_of(shots)]
        assert all(hands.types_apart(x, y) for x, y in zip(mids, mids[1:]))
    # a copy with mid 2 forced onto mid 1's picture is flagged
    shots = json.loads((root / "ci/gate_props/lemonade229.json").read_text(encoding="utf-8"))["ah"]["shots"]
    m = fsl.mids_of(shots)
    shots[m[1]]["act"]["arg"].update({k: shots[m[0]]["act"]["arg"][k] for k in ("view", "hs", "dolly", "pan", "slot") if k in shots[m[0]]["act"]["arg"]})
    assert any("mid_type_repeat" in x for x in hands.hands_problems(shots))


def test_mid_cameras_keep_off_the_table_edge_and_reels_replan_clean():
    # Dec 11 (H8): a camera nearer than 1.4 m to the work table's slab sees its front edge as a near_intrusion band (lemonade229 shot 9, cocoa230 shot 11)
    assert not hands.table_far("actmidV", -1, 0.8775, [0.0, -0.1, -0.3])
    assert hands.table_far("actmidW", -1, 1.0, [0.0, 0.0, 0.0])
    import json
    from pathlib import Path
    root = Path(__file__).resolve().parent.parent
    for name in ("tea228", "lemonade229", "cocoa230"):
        shots = json.loads((root / "ci/gate_props" / f"{name}.json").read_text(encoding="utf-8"))["ah"]["shots"]
        assert not hands.hands_problems(shots)
        for i in fsl.mids_of(shots):
            a = shots[i]["act"]["arg"]
            assert hands.table_far(a["view"], int(a["hs"]), a.get("dolly") or 1.0, a.get("pan"))
