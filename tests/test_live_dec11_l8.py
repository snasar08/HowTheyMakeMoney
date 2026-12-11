"""Dec 11 LIVE round L8 (cloud 48757456625, jokic): he stood with his arms hanging in shots the gate passed (sway counted as motion, picture-cycle cuts were never judged for idle), and a 5.6 m name plate was cut at the frame edge"""
from pathlib import Path

from pipeline import act_motion as am, quality_gates as qg

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "toon/src/videos/afterhour"


def _probe(shot, f, pic, idle, hpct=83.0, in_frame=True):
    """the stored jokic probe fields of shots 10 / 11 (shoot, pic face / mid, motion 0, hands 1.9 m from any prop)"""
    return {"f": f, "shot": shot, "pose": "shoot", "insert": True, "pic": pic, "hero": {"hPct": hpct, "fullH": hpct, "inFrame": in_frame, "box": [-0.5, -0.9, 0.5, 0.8]},
            "face": {"ang": 1}, "sit": {"sitting": False, "seat": True}, "rootMove": 0, "handNear": 1.88, "motion": 0, "idle": idle, "armMove": 0, "wall": {"n": 0, "in": 0, "out": 0, "partial": 0},
            "signs": {"n": 0, "cut": []}, "text": {"n": 0, "off": 0}}


def test_idle_picture_cuts_that_show_him_are_judged_at_both_frames():
    probes = [_probe(10, 492, "face", True), _probe(10, 507, "face", True), _probe(11, 536, "mid", True), _probe(11, 552, "mid", True)]
    idle = [(x["shot"], x["frame"]) for x in qg.check(probes)["fails"] if x["rule"] == "idle"]
    assert idle == [(10, 492), (10, 507), (11, 536), (11, 552)]
    ok = [_probe(10, 492, "face", False), _probe(10, 507, "face", False)]
    assert not [x for x in qg.check(ok)["fails"] if x["rule"] == "idle"]


def test_a_prop_closeup_without_him_is_not_judged_for_idle():
    prop = [_probe(6, 312, "prop", True, hpct=100.0, in_frame=False), _probe(6, 328, "prop", True, hpct=100.0, in_frame=False)]
    assert not [x for x in qg.check(prop)["fails"] if x["rule"] == "idle"]


def test_act_motion_plans_picture_cuts_that_show_him_but_not_prop_closeups():
    base = {"chars": [{}], "act": {"kind": "shoot"}, "n": 30, "a": 0, "t0": 0, "insert": True}
    old = dict(am._cache)
    am._cache.clear(); am._cache.update({"shoot": {f"{0.7 + 0.1 * i:.1f}": 1 for i in range(60)}})
    try:
        for pic in ("wide", "mid", "face"):
            assert am.applies(dict(base, pic=pic))
        assert not am.applies(dict(base, pic="prop")) and not am.applies(dict(base, pic="crowd")) and not am.applies(dict(base, cam={"x": 1}))
        assert am.applies({k: v for k, v in base.items() if k != "insert"})
    finally:
        am._cache.clear(); am._cache.update(old)


def test_probe_judges_his_arms_relative_to_the_body_without_the_decorative_sway():
    s = (SRC / "probe.ts").read_text(encoding="utf-8")
    assert "hero.root.worldToLocal(l)" in s and "userData.swayAdd" in s and "out.armMove" in s
    assert "hero.mouth()" not in s[s.index("const track = () =>"):s.index("let motion = 9;")]      # a head nod / mouth is not an action
    assert "out.idle = motion < 0.18 || (rootMove < 0.3 && handNear > 0.5);" in s      # thresholds untouched


def test_shoot_repeats_and_raise_trophy_celebrates_so_no_tail_is_idle():
    sp = (SRC / "acts/sports.ts").read_text(encoding="utf-8")
    assert "const LOOP = 2.1;" in sp and "tick(t0) {" in sp
    lv = (SRC / "acts/live.ts").read_text(encoding="utf-8")
    assert "const A = 0.6, CY = 3.2;" in lv and "POLISH" in lv      # L21: raise_trophy is a 3.2 s lift / pump / lower / polish cycle that repeats, nothing is set down


def test_name_plate_is_as_wide_as_its_letters_and_text_boxes_are_judged():
    st = (SRC / "sets.ts").read_text(encoding="utf-8")
    assert "5.6 * npx / 1024" in st
    cm = (SRC / "common.ts").read_text(encoding="utf-8")
    assert "userData.textUV" in cm
    pr = (SRC / "probe.ts").read_text(encoding="utf-8")
    assert pr.count("textNdc(o, cam) ??") == 3      # the hide pass, the probe's signs.cut and (Dec 11 L13) the probe's wall-text count read the letters' own rectangle
