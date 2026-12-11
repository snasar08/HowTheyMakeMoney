import json
from pathlib import Path

from pipeline import framing_slots, hands, hands_obj, toon

ROOT = Path(__file__).resolve().parent.parent
REELS = ["228-hands-perfect-tea", "229-hands-lemonade", "230-hands-hot-chocolate"]


def _plan(script):
    d = json.loads((ROOT / "content" / "scripts" / f"{script}.json").read_text(encoding="utf-8"))
    return toon.ah_shots(toon.make_plan(d), search=False)


def test_mid_sub_follows_the_line_and_never_repeats_the_last_mids():
    subs = ["lift", "stir", "sip", "hold", "wrap"]
    assert hands.mid_sub(subs, "Stir your hot chocolate until the colour is even.", []) == "stir"
    assert hands.mid_sub(subs, "Sip your hot chocolate slowly", ["stir"]) == "sip"
    hist = []
    for _ in range(6):                                  # a line naming no step: every mid shows another step than the last two
        hist.append(hands.mid_sub(subs, "Here is how to make it.", hist))
        assert hist[-1] not in hist[-3:-1]
    assert hands.mid_sub(subs, "Stir it.", ["stir", "lift"]) != "stir"      # the verb's step is not shown again right after itself


def test_head_tiers_cap_the_giant_head():
    assert max(framing_slots.R_TIERS) <= 0.24 and hands.HEAD_R_PLAN <= 0.245
    for r in REELS:
        for s in _plan(r):
            ar = s["act"].get("arg") or {}
            if s["act"]["kind"].endswith("_mid") and ar.get("slot"):
                assert ar["slot"][2] <= 0.24


def test_planned_reels_have_no_plan_problems_and_no_pose_repeats():
    for r in REELS:
        sh = _plan(r)
        assert hands.hands_problems(sh) == []
        assert hands.composition_repeats(sh) == []
        for kind in hands.MID_POSE_KINDS:
            subs = [(s["act"].get("arg") or {}).get("sub") for s in sh if s["act"]["kind"] == f"hand_{kind}_mid"]
            assert all(a != b for a, b in zip(subs, subs[1:])), (r, kind, subs)


def test_a_mid_pose_repeat_is_a_plan_problem():
    sh = _plan("230-hands-hot-chocolate")
    i = [n for n, s in enumerate(sh) if s["act"]["kind"] == "hand_serve_mid"]
    assert len(i) >= 2
    sh[i[1]]["act"]["arg"]["sub"] = sh[i[0]]["act"]["arg"]["sub"]
    assert any("mid_pose_repeat" in p for p in hands.hands_problems(sh))


def test_serve_lines_have_at_most_their_mid_poses():
    for r in REELS:
        per = {}
        for s in _plan(r):
            if s["act"]["kind"] in ("hand_serve_mid", "hand_open_mid"):
                k = (s["act"]["kind"], (s["act"].get("arg") or {}).get("line"))
                per[k] = per.get(k, 0) + 1
        assert all(n <= hands.LINE_MID_MAX[k[0][5:-4]] + 1 for k, n in per.items()), per      # (+1: the last piece of a sentence always ends on its result)


def test_mid_camera_near_a_foreign_box_is_not_planned_again():
    assert hands_obj.near_bad("actmidUr", "shelf") and not hands.spot_ok("shelf", "actmidUr")
