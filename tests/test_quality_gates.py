"""Dec 4 render probe gates (pipeline/quality_gates.py) on synthetic probe data + the planner causes behind the Messi failures."""
import json
from pathlib import Path

from pipeline import quality_gates as qg, toon

ROOT = Path(__file__).resolve().parent.parent


def pr(f, shot, h=50, inframe=True, occ=None, sit=False, seat=True, idle=False, off=0, insert=False):
    return {"f": f, "shot": shot, "hero": {"hPct": h, "inFrame": inframe, "box": [0, 0, 1, 1]}, "occluders": occ or [], "sit": {"sitting": sit, "seat": seat},
            "motion": 0.0 if idle else 1.0, "idle": idle, "text": {"n": 1, "off": off}, **({"insert": True} if insert else {})}


def rules(v):
    return {x["rule"] for x in v["fails"]}


def test_clean_probe_passes():
    assert qg.check([pr(0, 0), pr(10, 1), pr(20, 2)])["ok"]


def test_each_rule_hard_fails():
    assert "occlusion" in rules(qg.check([pr(0, 0, occ=[{"name": "head", "area": 0.2, "dist": 2}])]))
    assert "sit_no_seat" in rules(qg.check([pr(0, 0, sit=True, seat=False)]))
    assert "idle" in rules(qg.check([pr(0, 0, idle=True)]))
    assert "text_off_screen" in rules(qg.check([pr(0, 0, off=1)]))
    assert "hero_off_frame" in rules(qg.check([pr(0, 0, inframe=False)]))


def test_every_shot_hero_median_at_least_30():
    assert qg.check([pr(0, 0, h=31), pr(10, 1, h=60)])["ok"]
    bad = qg.check([pr(0, 0, h=25)] + [pr(10 * i, i) for i in range(1, 8)])        # ONE small shot of 8 fails now
    assert "hero_small" in rules(bad)


def test_insert_cutaway_exempt_from_hero_rules():
    v = qg.check([pr(0, 0, h=100, inframe=False, idle=True, insert=True), pr(5, 1)])
    assert v["ok"]


def test_autofix_edits_the_plan():
    shots = [{"act": {"kind": "sign_at_desk"}, "chars": [{"fg": True}, {}]}, {"act": {"kind": "watch_counter"}}]
    v = {"fails": [{"rule": "sit_no_seat", "shot": 0}, {"rule": "occlusion", "shot": 0}, {"rule": "hero_small", "shot": 1}, {"rule": "idle", "shot": 1}]}
    done = qg.autofix(shots, v)
    assert done and shots[0]["act"]["kind"] == "point_map" and not any(c.get("fg") for c in shots[0]["chars"])
    assert shots[1]["alt"]["k"] < 1.0 and shots[1]["act"]["kind"] == "carry_box"


def wp(f, shot, line=0, face=(0.0, 0.0, 0.1, 1), facing=0.9, kind="act"):
    return {"f": f, "shot": shot, "line": line, "world": True, "kind": kind, "pose": "walk", "yaw": 0.1 * shot, "face": list(face), "facing": facing,
            "hero": {"hPct": 45, "fullH": 45, "inFrame": True, "box": [-0.3, -0.5, 0.3, 0.4]}, "occluders": [], "sit": {"sitting": False, "seat": True}, "motion": 3.0, "limb": 1.0, "idle": False, "text": {"n": 0, "off": 0}}


def test_face_cut_and_back_only():
    assert "face_cut" in rules(qg.check([wp(0, 0, face=(-0.81, 0.0, 0.145, 1))]))      # centre inside but the head circle reaches past the left edge
    assert "face_cut" not in rules(qg.check([wp(0, 0, face=(-0.4, 0.0, 0.145, 1))]))
    assert "back_only" in rules(qg.check([wp(0, 0, line=0, facing=-0.8), wp(40, 1, line=1)]))
    assert "back_only" not in rules(qg.check([wp(0, 0, line=0), wp(40, 1, line=1, facing=-0.8)]))      # the ending (last line) may show his back


def test_detail_occluded():
    ins = lambda vis, free=100: {"f": 5, "shot": 2, "line": 0, "world": True, "insert": True, "kind": "insert", "hero": None, "det": {"free": free, "seen": int(free * vis), "vis": vis, "total": 336, "blockers": {"head": 3}}}
    assert "detail_occluded" in rules(qg.check([ins(0.4)]))      # the hero's huge head in front of the brick
    assert "detail_occluded" in rules(qg.check([ins(1.0, free=0)]))      # the named object is not in the insert frame at all
    assert "detail_occluded" not in rules(qg.check([ins(0.9)]))


def test_pixel_repeat(tmp_path):
    from PIL import Image, ImageDraw
    from pipeline import repeat_check as rc
    def pic(name, boxes):
        im = Image.new("RGB", (108, 192), (170, 210, 240)); d = ImageDraw.Draw(im)
        for b, c in boxes:
            d.rectangle(b, fill=c)
        p = tmp_path / name; im.save(p); return str(p)
    a = pic("a.png", [((10, 100, 70, 180), (200, 40, 40)), ((60, 60, 100, 150), (240, 200, 60))])
    a2 = pic("a2.png", [((12, 102, 72, 182), (200, 40, 40)), ((62, 62, 102, 152), (240, 200, 60))])       # same picture, 2 px shifted
    b = pic("b.png", [((0, 0, 108, 70), (30, 30, 90)), ((30, 120, 80, 150), (240, 240, 240))])
    assert rc.repeated_shots([(0, a), (1, b), (2, a2)])[0]["shot"] == 2      # shot 2 repeats shot 0 (within the previous 2)
    b2 = pic("b2.png", [((0, 0, 108, 40), (60, 90, 30)), ((5, 150, 60, 190), (10, 10, 10))])
    assert rc.repeated_shots([(0, a), (1, b), (2, b2), (3, a2)])[0]["shot"] == 3      # round 7: compared with EVERY earlier shot (shot 0 is 3 back), whatever its line
    assert rc.repeated_shots([(0, a, None, 0), (1, b, None, 1), (2, a2, None, 2)])[0]["shot"] == 2
    assert not rc.repeated_shots([(0, a), (1, b)])
    assert not rc.repeated_shots([(0, a), (1, b), (2, b.replace("b.png", "nope.png"))])      # a missing still is skipped


def test_payoff_small():
    wide = lambda pb, sg=None: {**wp(0, 0, kind="wide"), "payoff": pb, "sg": sg or []}
    assert "payoff_small" in rules(qg.check([wide([-0.078, -0.228, 0.641, 0.011])]))      # the LEGO truck wide shot: 4% of the frame
    assert "payoff_small" not in rules(qg.check([wide([-0.8, -0.4, 0.8, 0.4])]))           # 32%
    assert "payoff_small" not in rules(qg.check([wide([-0.014, -0.658, 0.164, 0.502])]))   # a thin tower spanning 58% of the frame height
    assert "payoff_small" not in rules(qg.check([wide([-0.05, -0.05, 0.05, 0.05], [[-0.9, -0.3, 0.9, 0.3]])]))   # a big sign counts


def test_round7_hands_empty_and_reference_visible():
    ins = lambda gaps: {"f": 5, "shot": 2, "line": 0, "world": True, "insert": True, "kind": "insert", "hero": None, "ha": [{"gap": g} for g in gaps]}
    assert "hands_empty" not in rules(qg.check([ins([0.0, 0.02])]))
    assert "hands_empty" in rules(qg.check([ins([0.0, 0.3])]))      # 0.3 rig units = 16 cm from the object
    assert "hands_empty" in rules(qg.check([ins([None, None])]))
    wide = lambda r, lab: {"f": 5, "shot": 3, "line": 1, "world": True, "kind": "wide", "hero": None, "payoff": [-0.5, -0.5, 0.5, 0.5], "q": {"m": 0.5, "r": r, "rin": True, "ratio": 1e6, "rlab": lab}}
    assert "reference_visible" in rules(qg.check([wide(0.005, False)]))      # 3.8 px, no label
    assert "reference_visible" not in rules(qg.check([wide(0.005, True)])) and "reference_visible" not in rules(qg.check([wide(0.03, False)]))


def test_quick_mode_switch_and_frames(monkeypatch):
    monkeypatch.delenv("QG_QUICK", raising=False)
    assert not qg.quick_on()
    monkeypatch.setenv("QG_QUICK", "1")
    assert qg.quick_on()
    shots = [{"a": 0, "n": 10}, {"a": 10, "n": 10}]
    assert qg.quick_frames([2, 6, 12, 16], shots) == [2, 6, 12, 16]      # the 2-frame gate set is kept whole
    assert qg.quick_frames([1, 2, 6, 9, 15], shots) == [1, 6, 15]        # a shot with more than 2 frames is thinned to 2
