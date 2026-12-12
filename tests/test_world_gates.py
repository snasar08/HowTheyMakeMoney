"""Round 10 WORLD gates (Sam's eye check of lego9): label_overlap / label_cropped, presenting, face_covered, unsupported."""
from pipeline.quality_gates import check


def probe(**kw):
    p = {"f": 10, "shot": 0, "world": True, "line": 0, "kind": "act", "act": "stack_bricks", "pose": "walk", "yaw": 0.0,
         "hero": {"hPct": 45.0, "fullH": 45.0, "inFrame": True, "box": [-0.3, -0.5, 0.3, 0.4]}, "facing": 0.3, "face": [0, 0.3, 0.1, 1],
         "occluders": [], "sit": {"sitting": False, "seat": True}, "motion": 3.0, "limb": 0.6, "armsOut": False, "armHeld": False, "tl": 1.5, "idle": False, "text": {"n": 0, "off": 0}}
    p.update(kw)
    return p


def rules(**kw):
    return {x["rule"] for x in check([probe(**kw)])["fails"]}


CAP = {"rect": [-0.8, 0.67, 0.8, 0.92], "capH": 6.6, "layer": "overlay", "over": [], "behind": 0}


def test_clean_probe_passes():
    assert not rules()


def test_second_label_beside_caption_fails_in_act_shot():
    assert "label_overlap" in rules(label=CAP, rl=[{"r": [-0.3, -0.2, 0.3, 0.0], "ins": True}])


def test_cropped_label_fails():
    assert "label_cropped" in rules(rl=[{"r": [-1.4, -0.2, -0.5, 0.0], "ins": False}])


def test_one_label_in_wide_shot_is_fine_two_are_not():
    one = [{"r": [-0.3, -0.2, 0.3, 0.0], "ins": True}]
    assert "label_overlap" not in rules(kind="wide", rl=one, payoff=[-0.5, -0.5, 0.5, 0.5])
    assert "label_overlap" in rules(kind="wide", rl=one + [{"r": [0.4, -0.2, 0.9, 0.0], "ins": True}])


def test_presenting_over_40_percent_fails():
    assert "presenting" in rules(pres=0.5, onObj=0.0)
    assert "presenting" not in rules(pres=0.25, onObj=0.5)


def test_face_covered_fails():
    assert "face_covered" in rules(headHidden=0.6, headBy="CylinderGeometry")
    assert "face_covered" not in rules(headHidden=0.2)


def test_unsupported_rope_fails():
    assert "unsupported" in rules(unsup=["tape end 1 hangs 11.0 above the ground, in no hand"])


# ---- round 11 (Sam's eye check of lego12): head_edge, body_covered, wide_unreadable, ending_presenting. Values are the probe's of the lego12 frames (quick render of the same plan).
def test_head_edge_fails_a_head_at_the_frame_edge():
    """lego12 shot 1 (frame 60): the head circle ends at -0.965 NDC, inside the frame but under the 5% safe margin (0.90)"""
    assert "head_edge" in rules(head=[-0.72, 0.167, 0.245, 0.138, 1])
    assert "head_edge" in rules(head=[0.0, -0.85, 0.2, 0.1, 1])      # a head cut at the bottom edge (lego12 shot 13)
    assert "head_edge" not in rules(head=[-0.4, 0.167, 0.245, 0.138, 1])      # 0.645 + ... well inside


def test_body_covered_fails_scenery_in_front_of_the_hero():
    """lego12 shot 14: a mountain face slicing over half of him; shot 10: 17% behind a ring"""
    assert "body_covered" in rules(bodyHidden=0.5, bodyBy="ConeGeometry")
    assert "body_covered" in rules(bodyHidden=0.17, bodyBy="TorusGeometry")
    assert "body_covered" not in rules(bodyHidden=0.11, bodyBy="CylinderGeometry")


def test_wide_unreadable_fails_a_speck_on_an_empty_floor():
    """lego12 shot 6: a walk_row wide, hero 7% of the frame, the row a 2% sliver (the long-thin allowance of payoff_small does not make it readable)"""
    sliver = [-0.57, -0.128, 0.783, -0.065]
    assert "wide_unreadable" in rules(kind="wide", hero={"hPct": 6.9, "fullH": 6.9, "inFrame": True, "box": [0.0, -0.1, 0.05, 0.0]}, payoff=sliver)
    assert "wide_unreadable" in rules(kind="wide", hero={"hPct": 9.1, "fullH": 9.1, "inFrame": True, "box": [0.0, -0.1, 0.05, 0.0]}, payoff=sliver)      # w10: 9.1% no longer reads (12% bar)
    assert "wide_unreadable" in rules(kind="wide", hero={"hPct": 12.5, "fullH": 12.5, "inFrame": True, "box": [0.0, -0.1, 0.05, 0.0]}, payoff=sliver)      # w16: the floor was 15%
    assert "wide_unreadable" in rules(kind="wide", hero={"hPct": 16.0, "fullH": 16.0, "inFrame": True, "box": [0.0, -0.1, 0.05, 0.0]}, payoff=sliver)      # w18: the floor is 18% (the switch w17 opener read 15% and looked like a speck)
    assert "wide_unreadable" in rules(kind="wide", hero={"hPct": 22.0, "fullH": 22.0, "inFrame": True, "box": [0.0, -0.1, 0.05, 0.0]}, payoff=sliver)      # w22: the floor is 24% (redbull w21 20-21% wides looked like specks)
    assert "wide_unreadable" not in rules(kind="wide", hero={"hPct": 26.0, "fullH": 26.0, "inFrame": True, "box": [0.0, -0.1, 0.05, 0.0]}, payoff=sliver)      # the hero reads
    assert "wide_unreadable" in rules(kind="wide", hero={"hPct": 6.9, "fullH": 6.9, "inFrame": True, "box": [0.0, -0.1, 0.05, 0.0]}, payoff=[-0.8, -0.6, 0.8, 0.6])      # w16: a big named thing no longer excuses a speck of a hero (redbull orbit wide, hero 11%)
    assert "wide_unreadable" not in rules(kind="wide", hero={"hPct": 26.0, "fullH": 26.0, "inFrame": True, "box": [0.0, -0.1, 0.05, 0.0]}, payoff=[-0.8, -0.6, 0.8, 0.6])


def test_ending_presenting_fails_a_hero_facing_the_lens_with_the_reel():
    """lego12 shots 16 / 17 (the last line): he faces the lens (0.97 / 0.999) holding the reel, hands still (limb 0.11 / 0.067), pose carry"""
    assert "ending_presenting" in rules(facing=0.973, limb=0.11, pose="carry")
    assert "ending_presenting" not in rules(facing=0.973, limb=0.11, pose="place")      # setting the peg
    assert "ending_presenting" not in rules(facing=0.43, limb=0.11, pose="carry")      # walking along the tape, face along the path
    assert "ending_presenting" not in rules(facing=0.973, limb=0.6, pose="carry")      # hands at work
    ends = check([probe(line=0), probe(line=1, shot=1, facing=0.99, limb=0.05, pose="carry")])["fails"]
    assert [f["shot"] for f in ends if f["rule"] == "ending_presenting"] == [1]      # only the last line is the ending


def test_arms_hanging_beside_the_work_is_idle_even_when_the_root_travels():
    """Dec 12 w43 (w42 oreo / hotwheels / krispykreme): upright with both arms hanging down for >= 80% of the last 0.6 s is a standing hero, whatever the root travel / hand-near-tool numbers say"""
    assert "hero_idle" in rules(pose="pickup", motion=3.7, limb=0.2, hang=1.0, onObj=1.0)
    assert "hero_idle" in rules(pose="walk", motion=3.7, limb=0.2, hang=0.8)
    assert "hero_idle" not in rules(pose="carry", motion=3.7, limb=0.6, hang=0.4)
    assert "hero_idle" not in rules(pose="carry", motion=3.7, limb=0.6)      # an old probe without the field
    assert "hero_idle" not in rules(pose="jump", hang=1.0, motion=3.7, limb=0.6)
