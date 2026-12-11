"""Dec 10 framing slot allocator: every mid gets its own head slot (no same_framing), the camera is driven there analytically; shot_search feeds candidates that span slots, other hand steps, and repairs."""
import copy
import json
from pathlib import Path

import pytest

from pipeline import framing_slots as fsl, hands, quality_gates as qg, shot_search as ss, toon

ROOT = Path(__file__).resolve().parent.parent
STEMS = ("228-", "229-", "230-")


def _shots(prefix):
    f = next((ROOT / "content/scripts").glob(prefix + "*.json"))
    plan = toon.make_plan(json.loads(f.read_text(encoding="utf-8")))
    return plan, toon.ah_shots(plan, search=False)


def test_head_frame_is_the_old_head_raw_at_dolly_one_and_no_pan():
    assert [round(x, 4) for x in hands.head_raw("actmidB", 1)] == [0.8786, 0.2244, 0.2736]
    assert hands.head_raw("actmidB", 1, 1.0, [0, 0, 0]) == hands.head_raw("actmidB", 1)


def test_dolly_changes_the_size_and_pan_slides_the_head():
    r0 = hands.head_raw("actmidNr", 1)
    assert hands.head_raw("actmidNr", 1, 1.3)[2] < r0[2] < hands.head_raw("actmidNr", 1, 0.8)[2]
    _cx, _cy, _r, _z, rt, up = hands.head_frame("actmidNr", 1)
    moved = hands.head_raw("actmidNr", 1, 1.0, [0.2 * x for x in rt])
    assert moved[0] < r0[0] and abs(moved[1] - r0[1]) < 0.01      # the camera slid right: the head moves left in the frame


@pytest.mark.parametrize("view,hs", [("actmidB", 1), ("actmidA", -1), ("actmidU", -1), ("actmidUr", 1), ("actmidV", -1)])
def test_solve_puts_the_head_on_the_slot(view, hs):
    reach = fsl.reach(view, hs)
    assert len(reach) >= 2      # Dec 10: only slots whose dolly + pan keep his face in view (hands.FACE_PLAN_MAX) are reachable
    for slot, sol in reach:
        cx, cy, r = hands.head_raw(view, hs, sol["dolly"], sol["pan"])
        assert abs(cx - slot[0]) < 0.02 and abs(cy - slot[1]) < 0.02 and abs(r - slot[2]) < 0.01
        assert abs(hands.head_box(view, hs, sol["dolly"], sol["pan"])[0] - cx) < 1e-9      # no sideways pan correction left for Ah.tsx
        assert fsl.DOLLY[0] <= sol["dolly"] <= fsl.DOLLY[1]


def test_slots_are_distinct_by_the_gates_own_windows():
    a, b = (0.4, 0.08, 0.215), (0.4, 0.34, 0.215)
    assert not fsl.same(a, b) and fsl.same(a, (0.45, 0.1, 0.22))
    assert fsl.dist((0.4, 0.2, 0.25), (0.4, 0.2, 0.25)) == 0
    assert hands.same_framing(a, (0.45, 0.1, 0.22)) and not hands.same_framing(a, b)      # the planner's own predicate agrees


@pytest.mark.parametrize("prefix", STEMS)
def test_every_reel_gets_distinct_head_slots_and_the_gate_finds_no_same_framing(prefix):
    plan, shots = _shots(prefix)
    ms = fsl.mids_of(shots)
    assert len(ms) >= 6
    boxes = []
    for i in ms:
        arg = shots[i]["act"]["arg"]
        assert arg["slot"] and arg["dolly"] and len(arg["pan"]) == 3 and arg["view"] == shots[i]["view"]
        cx, cy, r = hands.head_box(arg["view"], arg["hs"], arg["dolly"], arg["pan"])      # the predicted box = what the planner stored
        assert abs(cx - arg["slot"][0]) < 0.03 and abs(cy - arg["slot"][1]) < 0.03
        boxes.append(tuple(arg["slot"]))
    for a in range(len(boxes)):
        for b in range(max(0, a - fsl.LOOKBACK), a):
            assert not fsl.same(boxes[a], boxes[b], fsl.MARGIN), (prefix, ms[a], ms[b])
    probes = [{"shot": i, "f": 10, "hands": True, "head": {"cx": b[0], "cy": b[1], "r": b[2]}, "hero": {"box": [0, 0, 1, 1]}} for i, b in zip(ms, boxes)]
    assert not [f for f in qg.check_framing(probes) if f["rule"] == "same_framing"]      # the gate's own function on the predicted boxes


def test_the_camera_the_act_gets_is_the_driven_one():
    plan, shots = _shots("228-")
    i = fsl.mids_of(shots)[0]
    arg = shots[i]["act"]["arg"]
    lk = hands.facemap.VIEWS[arg["view"]][2] if hasattr(hands, "facemap") else None
    from pipeline import facemap
    lk = facemap.VIEWS[arg["view"]][2]
    assert all(abs((arg["cam"][2][j] - lk[j]) - arg["pan"][j]) < 0.002 for j in range(3))      # (rounding of the stored pan to 4 places, not 3) arg.cam (hero-relative) = Ah.tsx zoomV(dolly, pan)


def test_check_predicted_compares_the_probe_with_the_slot():
    sh = {"act": {"arg": {"slot": [0.4, 0.2, 0.25]}}}
    assert fsl.check_predicted(sh, [{"head": {"cx": 0.41, "cy": 0.21, "r": 0.25}}])["ok"]
    bad = fsl.check_predicted(sh, [{"head": {"cx": 0.1, "cy": 0.21, "r": 0.25}}])
    assert not bad["ok"] and bad["err"][0] == -0.3
    assert fsl.check_predicted(sh, []) is None


def test_the_search_variants_span_other_slots_and_other_steps():
    plan, shots = _shots("229-")
    vf = ss.hands_variants_fn(plan)
    i = fsl.mids_of(shots)[3]
    own = tuple(shots[i]["act"]["arg"]["slot"])
    vs = vf(shots, i, 5, 0)
    slots = {tuple(v["act"]["arg"]["slot"]) for v in vs}
    assert len(vs) >= 3 and own not in slots and len(slots) == len(vs)      # not 5 variants of one framing: every candidate is another slot
    near = [tuple(shots[j]["act"]["arg"]["slot"]) for j in fsl.mids_of(shots) if j < i][-3:]
    assert all(not fsl.same(tuple(v["act"]["arg"]["slot"]), b, fsl.MARGIN) for v in vs for b in near)
    ins = next(j for j, s in enumerate(shots) if not str(s["act"]["kind"]).endswith("_mid") and (s["act"].get("arg") or {}).get("sub") and len(hands.SUBS.get(str(s["act"]["kind"])[len(hands.ACT_PREFIX):], [])) > 1)
    base = str(shots[ins]["act"]["kind"])[len(hands.ACT_PREFIX):]
    vi = vf(shots, ins, 5, 0)
    subs = {v["act"]["arg"].get("sub") for v in vi}
    assert len(subs) >= 2                                         # another hand step among the candidates (the object differs)
    for v in vi:
        sub = v["act"]["arg"].get("sub")
        assert float(v["act"].get("off") or 0) == float(hands.INS_OFF_SUB.get((base, sub), hands.INS_OFF.get(base, 0))) or sub == shots[ins]["act"]["arg"].get("sub")
    v2 = vf(shots, ins, 5, 1)
    assert any(str(v["act"]["kind"]).endswith("_mid") and v["act"]["arg"].get("slot") and v["act"]["arg"].get("hs") in (-1, 1) for v in v2)      # round 2: a result shot instead


def test_a_fail_the_autofix_answers_with_a_flag_is_repaired_in_the_search():
    g = ss.HandsGate()
    s = {"act": {"arg": {}}}
    r = g.repaired(s, ["wall_text_partial"])
    assert r["act"]["arg"]["nosign"] == 1 and "nosign" not in s["act"]["arg"]
    r2 = g.repaired(s, ["person_cut_edge", "wall_text_partial"])
    assert r2["act"]["arg"]["noextra"] == 1 and r2["act"]["arg"]["nosign"] == 1
    assert g.repaired(s, ["wall_text_partial", "repeated_shot"]) is None      # a real repeat is not a flag
    assert g.repaired(r, ["wall_text_partial"]) is None


def test_the_allocator_never_hands_out_the_gate_windows_twice():
    # 8 slots a side (H11: two head-size tiers, none over 0.24): any 4 in a row can all differ (the gate's lookback is 3)
    for hs in (-1, 1):
        g = fsl.slot_grid(hs)
        assert len(g) == 8
        pick = []
        for _ in range(8):
            best = max(g, key=lambda s: (min([fsl.dist(s, p) for p in pick[-3:]] or [9]), -pick.count(s)))
            assert all(not fsl.same(best, p, fsl.MARGIN) for p in pick[-3:])
            pick.append(best)


def _back_probe(ang, share, over_box=None, hs=0.18):
    return {"shot": 0, "hands": True, "f": 1, "face": {"ang": ang}, "head": {"cx": -0.14, "cy": 0.08, "r": 0.27},
            "obj": {"share": 0.05, "full": True, "box": over_box or [0.33, -0.39, 1.0, -0.07], "headShare": share, "headOver": 0.0, "headClip": 1.0}}


def _mid_shots():
    return [{"act": {"kind": "hand_pour_mid", "arg": {}}, "view": "actmidG"}]


def test_back_view_gate_blocks_a_big_head_without_a_face():
    rules = lambda p: {f["rule"] for f in qg.check_hands([p], _mid_shots())}
    assert "back_view" in rules(_back_probe(73, 0.18))                    # tea22 shot 8: no face, 18% head
    assert "back_view" not in rules(_back_probe(61, 0.18))                # a face is visible: the head size is head_big's business
    assert "back_view" in rules(_back_probe(67, 0.105, over_box=[0.6, -0.4, 1.0, -0.1]))       # tea23 shot 8: 10% back of head before the shelf (67 deg), clear of the work box, still rejected
    assert "back_view" in rules(_back_probe(65, 0.172))                   # tea23 shot 12: 65 deg, 17%
    assert "back_view" not in rules(_back_probe(61, 0.172))               # tea23 shot 15: 61 deg shows the face
    assert "back_view" not in rules(_back_probe(72, 0.04, over_box=[0.6, -0.4, 1.0, -0.1]))     # a tiny head clear of the work = a shoulder shot
    assert "back_view" in rules(_back_probe(72, 0.105, over_box=[-0.5, -0.2, 0.2, 0.3]))        # small head over the work


def test_no_slot_or_mid_camera_films_him_from_behind():
    for hs in (-1, 1):
        assert all(hands.face_angle_at(v, hs) <= hands.FACE_PLAN_MAX for v in hands.mid_cands(hs, [], ()))
        for v in hands.MID_VIEWS:
            if not hands.view_ok(v) or hands.facemap_x(v) * hs < 0.9:
                continue
            for slot, sol in fsl.reach(v, hs):
                assert hands.face_angle_at(v, hs, sol["dolly"], sol["pan"]) <= hands.FACE_PLAN_MAX
