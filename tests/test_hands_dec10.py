"""Dec 10 (tea12 review): insert variety (surface, place, layout, angle band), head size / cut / in-front-of-the-work gates, the head cap in the planner."""
from pipeline import hands, quality_gates as qg


def test_insert_surface_and_angle_never_repeat_within_four_shots():
    hist = []
    for idx in range(0, 24, 2):                              # twelve inserts, one every second shot, all from the same angle band
        sf = hands.pick_surf(hist, "three-quarter", idx)
        for j, sf2, b2 in hist:
            assert not (idx - j < hands.INS_WINDOW and sf2 == sf and b2 == "three-quarter")
        hist.append((idx, sf, "three-quarter"))
    assert len({h[1] for h in hist}) == len(hands.SURFS)    # every surface comes up


def test_planned_reel_has_distinct_insert_looks():
    from pipeline import toon
    import json
    from pathlib import Path
    sc = json.loads((Path(__file__).resolve().parent.parent / "content" / "scripts" / "228-hands-perfect-tea.json").read_text(encoding="utf-8"))
    sh = toon.ah_shots(toon.make_plan(sc))
    assert hands.hands_problems(sh) == []
    ins = [s for s in sh if not s["act"]["kind"].endswith("_mid")]
    assert len({(s["act"]["arg"]["spot"], s["act"]["arg"]["surf"]) for s in ins}) >= len(ins) - 2     # tea12: ten of eleven inserts were the same table + mat
    assert len({s["act"]["arg"]["spot"] for s in ins}) >= 3 and len({s["act"]["arg"]["surf"] for s in ins}) >= 4
    for a, b in zip(ins, ins[1:]):
        assert a["act"]["arg"]["spot"] != b["act"]["arg"]["spot"]
    mids = [s for s in sh if s["act"]["kind"].endswith("_mid")]
    assert len({s["act"]["arg"]["spot"] for s in mids}) >= 3 and len({s["act"]["arg"]["lay"] for s in mids}) >= 3
    for s in mids:
        assert hands.head_box(s["view"], s["act"]["arg"]["hs"])[2] <= hands.HEAD_R_PLAN + 1e-6


def test_problem_when_two_close_inserts_share_surface_and_angle():
    def ins(surf, v):
        return {"view": v, "act": {"kind": "hand_pour", "arg": {"surf": surf, "bg": None, "size": None, "step": "pour", "obj": "milk"}}}
    sh = [ins("mat", "acthIf"), {"view": "actmidA", "act": {"kind": "hand_pour_mid", "arg": {"hs": -1, "spot": "table"}}}, ins("mat", "acthIk")]
    assert any("same surface + angle" in p for p in hands.hands_problems(sh))


def test_head_gates():
    mid = {"shot": 0, "f": 1, "hands": True, "obj": {"share": 0.1, "full": True, "box": [0, 0, 0.5, 0.5], "occ": [], "headShare": 0.12, "headOver": 0.0, "headClip": 1.0}, "arms": []}
    shots = [{"act": {"kind": "hand_pour_mid"}, "view": "actmidA"}]
    assert qg.check_hands([mid], shots) == []
    r = lambda **k: {f["rule"] for f in qg.check_hands([dict(mid, obj=dict(mid["obj"], **k))], shots)}
    assert r(headShare=0.34) == {"head_big"} and r(headOver=0.3) == {"work_hidden"} and r(headClip=0.8) == {"head_cut"}


def test_person_cut_edge_in_an_insert():
    ins = {"shot": 11, "f": 5, "hands": True, "rig": True}
    assert qg.check_person_cut([dict(ins, people=[[-0.3, 0.2, 0.1, 0.8]])]) == []                      # a whole bystander far back is not cut
    f = qg.check_person_cut([dict(ins, people=[[-0.3, 0.5, 0.1, 1.4]])])                                  # legs hanging from the top edge (tea14 shot 11)
    assert [x["rule"] for x in f] == ["person_cut_edge"] and f[0]["shot"] == 11
    assert qg.check_person_cut([{"shot": 3, "f": 5, "hands": True, "people": [[-0.3, 0.5, 0.1, 1.4]]}]) == []      # a mid / wide shows the room's people


def test_lid_insert_starts_with_the_lid_up():
    assert hands.INS_OFF_SUB[("open", "lid")] >= 0.9


def test_insert_repeat_key_is_unique_at_plan_time_and_autofix_changes_the_surround():
    """Dec 10 (tea15 shots 13 / 14 vs 6, object-crop SSIM 0.59 / 0.46): no insert shares place + table look + camera side with ANY earlier insert; a repeated insert is repaired by its surface / backdrop first."""
    from pipeline import toon, hands_gate
    import json
    from pathlib import Path
    sc = json.loads((Path(__file__).resolve().parent.parent / "content" / "scripts" / "228-hands-perfect-tea.json").read_text(encoding="utf-8"))
    sh = toon.ah_shots(toon.make_plan(sc))
    ins = [(i, s) for i, s in enumerate(sh) if not s["act"]["kind"].endswith("_mid")]
    keys = [hands.ins_key(s["act"]["arg"], s["view"]) for _i, s in ins]
    assert len(set(keys)) == len(keys)
    i, s = ins[3]
    before = (s["act"]["arg"]["surf"], s["act"]["arg"]["bg"], s["view"], s["act"]["arg"]["spot"])
    msg = hands_gate.swap(sh, i, {}, {"repeated_picture"})
    assert (msg.startswith("work surface") or msg.startswith("calibrated look")) and s["view"] == before[2] and (s["act"]["arg"]["surf"], s["act"]["arg"].get("bg"), s["act"]["arg"]["spot"]) != (before[0], before[1], before[3])      # the calibrated look (hands_look) re-picks the whole surround; without a calibration the surface + backdrop + place
