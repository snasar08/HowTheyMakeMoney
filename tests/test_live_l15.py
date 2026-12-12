"""Dec 11 (LIVE IT L15, cloud 48784326267): a pair act has no mid picture, a seated work act has no mid close-up, a bent-over count_cash mid keeps k >= 0.55, the pair's 3rd cut takes a second wide, the trucked picture camera keeps him in the frame, the product box is the precise silhouette."""
import re
from pathlib import Path

from pipeline import framing_rules, quality_gates as qg, toon

ROOT = Path(__file__).resolve().parent.parent


def _mid(kind, k=0.4, a=0.0, **kw):
    s = {"a": 0, "n": 50, "pic": "mid", "insert": True, "wr": {"a": a, "k": k, "h": 0.4, "sx": 0.0}, "act": {"kind": kind}, "chars": [{"pose": "stand"}], "build": {"pieces": []}}
    s.update(kw)
    return s


def test_pair_act_has_no_mid_picture():
    s = _mid("handshake_deal", k=1.0, a=-0.8)      # oprah 13: hero 39% < 55 (a pair picture keeps k >= 1.0)
    assert framing_rules.no_pic(s) and framing_rules.errors([s])
    assert framing_rules.fix_shot(s) and "pic" not in s and "wr" not in s and not framing_rules.errors([s])
    assert not framing_rules.pic_banned("wide", "handshake_deal")      # (its wide stays)


def test_seated_work_act_has_no_mid_close_up():
    assert framing_rules.pic_banned("mid", "sign_at_desk")      # jokic 13: the lens trucked to the paper, nobody in the frame
    assert not framing_rules.pic_banned("wide", "sign_at_desk") and framing_rules.pic_banned("face", "sign_at_desk")      # Dec 12 (L27): a seated chest-up face frame never holds the paper (sit_idle x4 rounds)
    assert not framing_rules.pic_banned("mid", "shoot")


def test_bent_over_count_cash_mid_keeps_its_distance():
    s = _mid("count_cash", k=0.4)      # messi 16: head box 2.17 wide, face_cut 82 - 84% inside
    assert framing_rules.pic_banned("mid", "count_cash")      # (Dec 11 L24: the bent-over bill counter has no mid picture at all now, its hands measure idle in it for the whole act: the picture goes back to the act's own camera)
    assert framing_rules.fix_shot(s) and not s.get("pic") and "wr" not in s
    g = _mid("guitar", k=0.4)      # (the close-mid distance rule itself is still there for any act in MID_K_MIN)
    framing_rules.MID_K_MIN["guitar"] = 0.55
    try:
        assert framing_rules.mid_close(g) and framing_rules.fix_shot(g) and g["wr"]["k"] >= 0.55 - 1e-6 and not framing_rules.errors([g])
    finally:
        framing_rules.MID_K_MIN.pop("guitar")
    assert not framing_rules.mid_close(_mid("raise_trophy", k=0.4))      # (a standing hero's close mid is fine)
    assert framing_rules.pic_hero_pct(g) >= framing_rules.PIC_PRED_MIN["mid"]      # (and still reads as a mid: not tiny)


def test_pair_act_second_wide_is_not_alike_when_not_adjacent():
    w1 = {"build": {"pieces": []}, "act": {"kind": "handshake_deal"}, "chars": [{}], "pic": "wide", "wr": {"a": -0.9, "k": 1.0, "h": 1.0, "sx": 0.5}}
    own = {"build": {"pieces": []}, "act": {"kind": "handshake_deal"}, "chars": [{}], "alt": {"k": 1.0, "yaw": 0.25, "dy": 0.2, "dx": 0.0}}
    w2 = {"build": {"pieces": []}, "act": {"kind": "handshake_deal"}, "chars": [{}], "pic": "wide", "wr": {"a": -0.42, "k": 1.0, "h": 1.0, "sx": 0.0}}
    assert not toon.type_alike(w1, w2, 2)
    assert not toon.type_alike(w1, w2, 1) or toon.shot_side(w1) == toon.shot_side(w2)      # (adjacent: the same type still counts as alike)
    w3 = dict(w2, act={"kind": "shoot"})
    w4 = dict(w1, act={"kind": "shoot"})
    assert toon.type_alike(w4, w3, 2)      # (any other act: the same type still repeats)
    assert not toon.type_alike(own, w1, 1)      # (own camera vs wide: different types, opposite real sides)


def test_replanned_reels_have_no_plan_rule_fails():
    import json
    for reel in ("messi", "taylor", "jokic", "oprah"):
        d = json.loads((ROOT / "ci" / "gate_props" / f"{reel}.json").read_text(encoding="utf-8"))
        shots = d["ah"]["shots"]
        assert not qg.check_plan(shots, True, len(d["plan"].get("live_zones") or [])), reel
        assert not [i for i, s in enumerate(shots) if framing_rules.no_pic(s) or framing_rules.mid_close(s)], reel


def test_renderer_sources_carry_the_l15_fixes():
    ah = (ROOT / "toon/src/videos/afterhour/Ah.tsx").read_text(encoding="utf-8")
    assert "L15" in ah and "okT(" in ah      # the truck is cut back until the skull box is inside the frame
    pr = (ROOT / "toon/src/videos/afterhour/probe.ts").read_text(encoding="utf-8")
    assert re.search(r"tmp\.setFromObject\(m, true\)", pr)      # product box = the precise silhouette


def test_jersey_shirt_points_on_the_number_the_arm_and_a_fan_do_not_fail_a_navy_kit(tmp_path):
    from PIL import Image, ImageDraw
    im = Image.new("RGB", (340, 604), (90, 70, 40))
    d = ImageDraw.Draw(im)
    d.rectangle((100, 200, 240, 420), fill=(14, 34, 64))      # navy shirt
    d.rectangle((120, 250, 160, 290), fill=(254, 197, 36))     # the gold number (kit trim)
    d.rectangle((170, 250, 200, 290), fill=(217, 165, 119))    # the bare arm
    d.rectangle((205, 250, 235, 290), fill=(81, 186, 81))      # the green fan
    im.save(tmp_path / "7.jpg", quality=95)
    pts = [[(x / 340) * 2 - 1, 1 - (y / 604) * 2] for x, y in ((140, 270), (185, 270), (220, 270), (130, 380), (210, 380), (170, 330), (120, 330), (230, 330), (150, 400), (190, 400))]
    probe = {"f": 7, "shot": 0, "act": "count_cash", "hero": {"inFrame": True, "box": [-0.3, -0.5, 0.3, 0.5]}, "torso": [], "shirt": pts}
    shots = [{"act": {"kind": "count_cash"}, "things": [], "chars": [{"look": {"outfit": "jersey", "body": "#0e2240", "trim": "#fec524", "skin": "#d9a577"}}]}]
    assert not qg.check_colour([probe], str(tmp_path) + "/", shots)
    im2 = Image.new("RGB", (340, 604), (90, 70, 40)); ImageDraw.Draw(im2).rectangle((100, 200, 240, 420), fill=(81, 186, 81)); im2.save(tmp_path / "7.jpg", quality=95)
    shots[0]["act"]["kind"] = "shoot"
    assert qg.check_colour([probe], str(tmp_path) + "/", shots)      # a really green shirt still fails
