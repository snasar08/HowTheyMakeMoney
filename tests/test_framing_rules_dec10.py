"""Dec 10 LIVE IT cloud run 48673008693: card_hidden / face_cut / face_covered / bystander_big / idle / occlusion / object_cut process fixes."""
import json
import re
from pathlib import Path

from pipeline import framing_rules as fr, quality_gates as qg, toon

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "toon/src/videos/afterhour"


def _read(rel):
    return (SRC / rel).read_text(encoding="utf-8")


def _cut(kind, k, yaw=0.0, dx=0.0, cards=True, **kw):
    return {"chars": [{}], "act": {"kind": kind}, "alt": {"k": k, "yaw": yaw, "dy": 0.1, "dx": dx}, "cards": [{"text": "41"}] if cards else [], "n": 40, "a": 0, **kw}


def test_carded_cut_needs_k_of_one():
    s = _cut("slap_card", 0.85)      # jokic shot 0: hero 67% of the frame, card hidden
    assert [e["rule"] for e in fr.errors([s])] == ["card_framing"]
    assert fr.fix_shot(s) and s["alt"]["k"] == 1.0 and not fr.errors([s])
    assert not fr.errors([_cut("slap_card", 0.6, cards=False)])      # no card: any camera
    assert not fr.errors([_cut("slap_card", 0.6, pic="wide", insert=True)])      # a picture has its own rig (picRig lift)


def test_pair_act_keeps_both_faces():
    s = _cut("handshake_deal", 0.72, yaw=-0.6, cards=False)      # messi 5 (2 faces cut), oprah 13
    assert [e["rule"] for e in fr.errors([s])] == ["pair_framing"]
    fr.fix_shot(s)
    assert s["alt"]["k"] >= 1.0 and 0.0 <= s["alt"]["yaw"] <= 0.3 and s["alt"]["dx"] == fr.PAIR_ACTS["handshake_deal"] and not fr.errors([s])
    w = {"chars": [{}], "act": {"kind": "handshake_deal"}, "pic": "wide", "insert": True, "wr": {"a": -0.9, "k": 0.85, "h": 1.1, "sx": 0.5}, "n": 40, "a": 0}      # oprah 11: the dealer is a 21% bystander
    assert fr.errors([w]) and fr.fix_shot(w) and w["wr"]["k"] >= 1.0 and not fr.errors([w])


def test_plan_rule_in_check_plan_and_shot_search_reverts():
    from pipeline import shot_search
    s = _cut("handshake_deal", 0.72, yaw=-0.6, cards=False)
    assert any(f["rule"] == "pair_framing" for f in qg.check_plan([s], True, 0))
    assert {"card_framing", "pair_framing"} <= set(shot_search.PLAN_RULES)


def test_autofix_pulls_back_a_gate_fail_when_the_rules_already_hold():
    s = _cut("slap_card", 1.0)
    done = qg.autofix([s], {"fails": [{"rule": "card_hidden", "shot": 0, "frame": 10, "detail": "1 card(s) planned, 0 on screen"}], "summary": {}}, None)
    assert s["alt"]["k"] == 1.2 and any("pulled back" in d for d in done)


def test_planner_applies_the_rules_last_and_no_face_picture_for_raise_trophy():
    src = (ROOT / "pipeline/toon.py").read_text(encoding="utf-8")
    assert src.index("live_face_side(shots)      #") < src.index("framing_rules.fix(shots)")
    assert 'kind not in framing_rules.PIC_NO_FACE' in src and "raise_trophy" in fr.PIC_NO_FACE


def test_real_gate_props_have_no_framing_rule_break_after_the_planner_pass():
    for name in ("jokic", "oprah", "messi", "taylor"):
        shots = json.loads((ROOT / f"ci/gate_props/{name}.json").read_text(encoding="utf-8"))["ah"]["shots"]
        fr.fix(shots)
        assert not fr.errors(shots), name


def test_renderer_guards():
    ah = _read("Ah.tsx")
    assert "CARD_LIFT" in ah and ah.count("s.pic === \"wide\" && s.cards?.length ? CARD_LIFT") == 1      # a carded wide stands the hero lower
    assert "FAN_MIN_DEPTH = 3.0" in ah
    guard = ah[ah.index("Dec 10 final card guard"):]
    assert guard.index("faceNdc(hero, cam, FACE_R + 0.03)") < guard.index("probeFrame({"), "the guard runs after every camera change, right before the probe"
    assert "dealer.root.position.set(c.heroAt[0] + 0.95" in _read("acts/biz.ts")      # round 2: a 9:16 frame holds the pair only at 0.7 m apart
    assert "pairFix(ff.pos" in ah and "PAIR_AT" in _read("buildroom.ts")


def test_acts_never_stand_still_after_their_main_beat():
    biz = _read("acts/biz.ts")
    assert "* (1 - seg(t, 1.5, 1.75))" not in biz      # handshake pump no longer fades out
    live = _read("acts/live.ts")
    assert "const T1 = 1.0, PG = 2.2, WR = 1.4;" in live and "const EXTRA = 8" in live      # L21: sign_at_desk signs page after page seated, slap_card keeps slapping cards (no cheer / fist-pump tail)
    assert "PER = 2.6" in _read("acts/creator.ts") and "const ce = seg(t, TAP + 0.7, TAP + 1.1)" not in _read("acts/creator.ts")      # post_video: a repeating tap / heart / swipe cycle, no fist celebration
    assert "for (const dt of [0.6, 0.3, 0])" in _read("probe.ts")      # a hand that worked a prop earlier in the window is not idle (jump shot)


def test_cash_insert_fits_the_frame_and_the_desk_is_not_a_blocker():
    cr = _read("acts/creator.ts")
    assert "W = 0.53 * Hh" in cr and "spread = 0.16 + 0.1 * open" in cr and "b.scale.z = 0.5" in cr
    assert "o.userData.noOcc = true" in _read("acts/sports3.ts")
    ah = _read("Ah.tsx")      # Dec 11 (taylor 12 / jokic 16 product_small): a hand insert films from its fitted camera, an act zoom / side of a later piece must not pull it back (the insert's size is relative to the frame height)
    assert "if (a.pins) return V;" in ah and "const S = 0.80 * Hh" in cr      # (L26: the guitar insert is 0.80 Hh with the camera sunk 0.08 m, see test_live_l26; L25 0.74)


def test_pair_yaw_never_negative_and_face_pic_of_guitar():
    s = _cut("handshake_deal", 1.0, yaw=-0.3, cards=False)      # oprah 13: his face 71 deg off the lens
    assert fr.errors([s]) and fr.fix_shot(s) and s["alt"]["yaw"] >= 0.0 and not fr.errors([s])
    g = {"chars": [{}], "act": {"kind": "guitar"}, "pic": "face", "insert": True, "fr": {"an": -0.6, "dk": 1.5, "sx": 0.6}, "n": 40, "a": 0}      # taylor 6
    assert [e["rule"] for e in fr.errors([g])] == ["pic_framing"] and fr.fix_shot(g) and fr.face_ok("guitar", g["fr"]) and not fr.errors([g])
    from pipeline import shot_search
    assert {"pic_framing", "act_idle_plan"} <= set(shot_search.PLAN_RULES)


def test_search_reverts_the_shot_a_plan_rule_names():
    src = (ROOT / "pipeline/shot_search.py").read_text(encoding="utf-8")
    assert "named = " in src and "| named) & changed" in src


def test_act_motion_table_picks_a_start_where_both_gate_frames_move():
    from pipeline import act_motion as am
    am._cache.clear()
    am._cache.update({"demo": {f"{0.1 * i + 0.7:.1f}": (1 if 20 <= i <= 40 else 0) for i in range(0, 60)}})
    s = {"chars": [{}], "act": {"kind": "demo"}, "n": 30, "a": 0, "t0": 0, "cards": []}
    s["t0"] = 60      # act time 2.0 s: inside the idle window of the table
    assert am.bad(s) and am.fix(s) and not am.bad(s) and [e["rule"] for e in am.errors([s])] == []
    s2 = dict(s, act={"kind": "nothing_measured"})
    assert not am.bad(s2)      # an act that was never measured: no opinion
    am._cache.clear()
