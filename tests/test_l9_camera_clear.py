"""Dec 11 (LIVE IT L9, cloud 48757456625): the camera is PLANNED clear of the act's phone / partner / spin, and the renderer's last word is the gate's own camera test."""
import copy
import json
from pathlib import Path

from pipeline import act_judge, framing_rules, shot_search, toon

ROOT = Path(__file__).resolve().parent.parent


def _shots(reel):
    return json.loads((ROOT / "ci" / "gate_props" / f"{reel}.json").read_text(encoding="utf-8"))["ah"]["shots"]


def test_face_camera_stays_off_the_phone_and_partner_side():
    for kind in ("post_video", "handshake_deal"):
        assert not framing_rules.face_ok(kind, {"an": -0.6, "dk": 1.3, "sx": 0.6})
        assert not framing_rules.face_ok(kind, {"an": -1.0, "dk": 1.0, "sx": 0.0})
        assert framing_rules.face_ok(kind, {"an": 0.3, "dk": 1.0, "sx": 0.0})
    assert toon.face_next(1, "post_video") is None      # the ledger's second face picture (an -0.6) is never planned for them
    assert toon.face_next(0, "post_video") == 0
    assert toon.face_next(1, "home_cheer") == 1


def test_planned_face_pictures_of_oprah_4_and_13_are_fixed_by_the_plan_rules():
    for kind, fr in (("post_video", {"an": -0.6, "dk": 1.3, "sx": 0.6}), ("handshake_deal", {"an": -1.0, "dk": 1.0, "sx": 0.0})):      # the planned face pictures of oprah 4 / 13 in cloud 48757456625
        s = {"a": 0, "n": 50, "pic": "face", "insert": True, "fr": fr, "act": {"kind": kind}, "chars": [{"pose": "stand"}]}
        assert {e["rule"] for e in framing_rules.errors([s])} == {"pic_framing"}
        if kind in framing_rules.PIC_NO_FACE:      # Dec 11 (L13): a pair act has no face picture at all (the partner fills the frame): the act's own camera
            assert framing_rules.fix_shot(s) and not s.get("pic") and not framing_rules.errors([s])
            continue
        assert framing_rules.fix_shot(s) and framing_rules.face_ok(kind, s["fr"]) and not framing_rules.errors([s])
    # (the re-planned props keep no face picture on the phone / partner side)
    for reel in ("oprah", "messi", "taylor", "jokic"):
        assert not [e for e in framing_rules.errors(_shots(reel)) if e["rule"] == "pic_framing"]


def test_count_cash_act_cut_is_planned_below_the_top_down_bound():
    s = copy.deepcopy(next(x for r in ("taylor", "jokic", "oprah", "messi") for x in _shots(r) if (x.get("act") or {}).get("kind") == "count_cash" and x.get("chars") and not x.get("pic") and not x.get("insert")))      # (Dec 11 L25: a count_cash act cut of whichever gate reel has one: messi 14 is a trophy cut since L24 re-planned the props)
    s["alt"] = {"k": 0.6, "yaw": -0.6, "dy": 0.3, "dx": -0.4}      # the planned camera of messi 14 in cloud 48757456625
    assert framing_rules.act_top_down_bad(s)      # lens 13 deg above his mouth + head bent 28 = 41 (> 34)
    assert framing_rules.fix_shot(s)
    assert not framing_rules.act_top_down_bad(s) and s["alt"]["dy"] < 0.3
    assert framing_rules.SQ_ACT_PITCH["count_cash"] >= 28.0


def test_spinning_act_is_never_sampled_with_his_back_to_the_lens():
    s = copy.deepcopy(_shots("oprah")[6])      # (re-planned as a face picture: back to the ordinary act cut the cloud rendered)
    for k in ("pic", "insert", "fr", "pk"):
        s.pop(k, None)
    s["alt"] = {"k": 0.6, "yaw": 0.05, "dy": 0.3, "dx": 0.0}
    s["act"] = {**s["act"], "kind": "mocap_suit"}      # (Dec 11 L25: oprah 6 is a ranking-board cut now, the spin is judged on the same cut as a mocap_suit one: the mocap suit only plays on an acting line, no gate reel has one)
    s["t0"] = 48
    assert s["act"]["kind"] == "mocap_suit" and s["t0"] == 48 and act_judge.turn_bad(s)      # gate frame 333 = act time 2.57 s, mid-spin (face 82 deg off)
    assert [e["rule"] for e in act_judge.turn_errors([s])] == ["act_turn"]
    act_judge.fix_turn(s)
    assert not act_judge.turn_bad(s) and act_judge.start_of(s) + act_judge.offsets(s)[-1] / 30 > act_judge.JUDGE_AFTER


def test_turn_rule_is_a_plan_rule_in_both_lists():
    assert "act_turn" in shot_search.PLAN_RULES and "act_turn" in toon.LIVE_PLAN_RULES
    assert set(shot_search.PLAN_RULES) == set(toon.LIVE_PLAN_RULES) | {"card_text"}


def test_renderer_runs_the_gates_camera_test_last():
    ah = (ROOT / "toon" / "src" / "videos" / "afterhour" / "Ah.tsx").read_text(encoding="utf-8")
    probe = (ROOT / "toon" / "src" / "videos" / "afterhour" / "probe.ts").read_text(encoding="utf-8")
    assert "export const occluderList" in probe and "occluderList(root, heroRoot, cam, cards)" in probe      # camScore knows the gate's occlusion rule
    i, j = ah.index("L9, cloud 48757456625"), ah.index("cam.rotateZ(TILT")
    assert i < j and "clearCam(b.root, hero.root" in ah[i:j]      # after every camera change (tracking cam, side pan, head fit), before the dutch tilt
