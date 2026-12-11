"""Dec 11 (L7, cloud 48743494597): hero_tiny, top-down (head pitch), sit_idle, subject_occluded / face_cut camera sweep, jersey_colour cash, grade tables."""
import re
from pathlib import Path

from pipeline import act_judge as aj, framing_rules as fr, quality_gates as qg, room_kits as rk, shot_search, toon

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "toon/src/videos/afterhour"


def _pic(pic, **wr):
    return {"chars": [{}], "act": {"kind": "stand"}, "pic": pic, "insert": True, "n": 40, "a": 0, "wr": {"a": 0.0, "k": 1.0, "h": 1.0, "sx": 0.0, **wr}}


def test_predicted_hero_size_matches_the_cloud():
    # measured: wide k 1.0 h 1.0 = 35-44% (floor 38), mid k 1.0 / 0.9 at h 1.0 = 40-42% (floor 55), mid k 0.4 h 0.25 = 74-91%
    assert fr.pic_tiny(_pic("wide", k=1.0)) and not fr.pic_tiny(_pic("wide", k=0.87))
    assert fr.pic_tiny(_pic("mid", k=0.9)) and fr.pic_tiny(_pic("mid", k=1.0)) and not fr.pic_tiny(_pic("mid", k=0.4, h=0.25))
    face = {"chars": [{}], "act": {"kind": "stand"}, "pic": "face", "fr": {"an": -0.6, "dk": 1.5, "sx": 0.6}, "n": 40, "a": 0}      # oprah 4: 54.8% (floor 55)
    assert fr.pic_cam_bad(face)


def test_fix_shot_brings_every_picture_inside_the_size_rule():
    for pic, k, h in (("wide", 1.0, 1.0), ("mid", 1.0, 1.0), ("mid", 0.9, 1.0), ("mid", 0.7, 0.75), ("wide", 1.3, 1.3)):
        s = _pic(pic, k=k, h=h)
        fr.fix_shot(s)
        assert not fr.pic_cam_bad(s), (pic, k, h, s["wr"])
        assert fr.pic_hero_pct(s) >= fr.PIC_PRED_MIN[pic]
    f = {"chars": [{}], "act": {"kind": "post_video"}, "pic": "face", "fr": {"an": -0.6, "dk": 1.5, "sx": 0.6}}
    fr.fix_shot(f)
    assert f["fr"]["dk"] <= 1.34 and not fr.pic_cam_bad(f)


def test_planner_tables_are_inside_the_rules():
    for v in toon.WIDE_VARIANTS:      # (the k 1.0 entries are brought to 0.88 by framing_rules.fix at the end of the plan)
        s = {"pic": "wide", "wr": dict(v), "act": {"kind": "x"}}
        fr.fix_shot(s)
        assert not fr.pic_cam_bad(s), v
    for v in toon.MID_VARIANTS:
        assert not fr.pic_cam_bad({"pic": "mid", "wr": v, "act": {"kind": "x"}}), v
    for v in toon.FACE_VARIANTS:
        assert not fr.pic_cam_bad({"pic": "face", "fr": v, "act": {"kind": "x"}}), v


def test_cash_wide_from_above_is_top_down():
    # taylor 11 / messi 16: a count_cash wide at k 0.85 h 1.0 looked down on the top of her head (lens ~24 deg above the mouth + a 13 deg bent head)
    s = {"chars": [{}], "act": {"kind": "count_cash"}, "pic": "wide", "insert": True, "wr": {"a": 0.9, "k": 0.85, "h": 1.0, "sx": -0.5}}
    assert fr.pic_cam_bad(s) and any(e["rule"] == "pic_framing" for e in fr.errors([s]))
    fr.fix_shot(s)
    assert not fr.pic_cam_bad(s) and fr.pic_pitch_el(s) <= fr.TOP_DOWN_EFF


def test_gate_adds_head_pitch_to_the_lens_elevation():
    assert fr.TOP_DOWN_EFF == qg.TOP_DOWN_EFF
    base = {"f": 5, "shot": 0, "pose": "stand", "pic": "wide", "hero": {"hPct": 60, "inFrame": True}, "head": {"front": True, "inFrac": 1}}
    bent = qg.check_framing([{**base, "face": {"ang": 20, "el": 24, "pt": 14}}], [{}])
    ok = qg.check_framing([{**base, "face": {"ang": 20, "el": 24, "pt": 2}}], [{}])
    assert any(f["rule"] == "back_view" and "bent" in f["detail"] for f in bent) and not [f for f in ok if f["rule"] == "back_view"]
    src = (SRC / "probe.ts").read_text(encoding="utf-8")
    assert "pt: headPitch(hero.root)" in src


def test_sign_at_desk_gate_frames_sign_or_stand():
    late = {"chars": [{}], "act": {"kind": "sign_at_desk", "off": 1.5}, "t0": 45, "n": 44, "a": 615}      # Dec 11 (L21): act time 3.0 / 3.5 s used to be seated with the paper gone; he now signs page after page, so every time from 1.3 s on shows a hand on a page
    assert not aj.sit_unseen(late) and not aj.sit_errors([late])
    early = {"chars": [{}], "act": {"kind": "sign_at_desk"}, "t0": 10, "n": 42, "a": 0}      # messi 0: act time 0.33 / 1.17 s = he has just sat, the paper blank and out of the close frame
    assert aj.sit_unseen(early) and aj.sit_errors([early])
    aj.plan([early])
    assert not aj.sit_unseen(early)
    assert not aj.sit_unseen({"chars": [{}], "act": {"kind": "raise_trophy"}, "t0": 0, "n": 40, "a": 0})
    assert "sit_window" in shot_search.PLAN_RULES and "sit_window" in toon.LIVE_PLAN_RULES
    assert any(f["rule"] == "sit_window" for f in qg.check_plan([{**early, "act": {"kind": "sign_at_desk"}, "t0": 10}], True, 0))


def test_act_keeps_signing_page_after_page():
    src = (SRC / "acts/live.ts").read_text(encoding="utf-8")
    m = re.search(r"const T1 = ([\d.]+), PG = ([\d.]+), WR = ([\d.]+);", src)
    t1, pg, wr = (float(x) for x in m.groups())
    w, lo, hi, stand = aj.SIT_WORK["sign_at_desk"]
    assert t1 == 1.0 and wr < pg and lo >= t1 + 0.25 and hi >= 6.5 and stand >= 6.5      # signing / flicking the page for the whole usable window, no standing cheer


def test_renderer_sweeps_the_camera_off_blockers():
    ah = (SRC / "Ah.tsx").read_text(encoding="utf-8")
    pr = (SRC / "probe.ts").read_text(encoding="utf-8")
    assert "export const clearCam" in ah and "camScore" in pr and "workStats" in pr
    assert ah.count("clearCam(") >= 2      # the picture cameras + the acted cuts
    assert "ss.pic === \"wide\" || ss.pic === \"mid\" || ss.pic === \"face\"" in ah


def test_pale_cash_is_not_the_shirt():
    from PIL import Image
    im = Image.new("RGB", (40, 40), (120, 130, 120))
    p = {"hero": {"box": [-0.5, -0.5, 0.5, 0.5]}}
    skip = qg._chest_exclusions(im, p, {"skin": "#c68642", "trim": "#ffd84a"}, {"act": {"kind": "count_cash"}}, (14, 34, 64))
    assert skip((190, 200, 170))      # jokic 15: lit banknote hue 65 sat 0.14
    assert not skip((200, 210, 230))      # a pale blue shirt pixel stays


def test_zone_tables_still_match_the_renderer():
    ts = (SRC / "Ah.tsx").read_text(encoding="utf-8")
    assert '"#ffb48a"' in ts and rk.ZONE_KEY["press"][0] == "#ffb48a" and rk.ZONE_MOOD["press"] == (1.12, 0.9, 0.84)
    for skin in ("#8a5a3c", "#d9a577", "#f1c9a0"):      # oprah 14: dark skin in the pink press light read magenta (hue 333)
        sat, hue = rk.skin_under_zone(skin, "press")
        assert sat >= rk.HEAD_SAT_MIN and 8 <= hue <= 45
