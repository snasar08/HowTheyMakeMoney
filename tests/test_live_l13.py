"""Dec 11 (LIVE IT L13, cloud 48770963313): jersey_colour samples the shirt mesh itself, act_type_repeat keeps mid / face cuts of one act apart, a pair act has no face picture, count_cash cuts stay under the top-down bound without a table-level lens."""
import copy
import json
from pathlib import Path

from PIL import Image, ImageDraw

from pipeline import framing_rules, quality_gates as qg, toon

ROOT = Path(__file__).resolve().parent.parent


def _props(reel):
    return json.loads((ROOT / "ci" / "gate_props" / f"{reel}.json").read_text(encoding="utf-8"))


def _case(tmp_path, shirt, kit="#f7b5cd"):
    """a pale pink kit; the picture is a pink shirt (x 100-240) with a lit yellow-green banknote fan (x 120-220, y 250-330) in front of the chest points"""
    im = Image.new("RGB", (340, 604), (60, 70, 110))
    d = ImageDraw.Draw(im)
    d.rectangle((100, 200, 240, 420), fill=(240, 170, 200))
    d.rectangle((120, 250, 220, 330), fill=(205, 200, 120))
    im.save(tmp_path / "7.jpg", quality=95)
    probe = {"f": 7, "shot": 0, "hero": {"inFrame": True, "box": [-0.3, -0.5, 0.3, 0.5]}, "torso": [[-0.1547, 0.2, 1], [0.1547, 0.2, 1]]}
    if shirt is not None:
        probe["shirt"] = shirt
    shots = [{"act": {"kind": "home_cheer"}, "things": [], "chars": [{"look": {"outfit": "jersey", "body": kit, "trim": "#111111", "skin": "#d9a577"}}]}]
    return qg.check_colour([probe], str(tmp_path) + "/", shots)


def test_jersey_colour_old_chest_points_on_a_held_fan_fail(tmp_path):
    assert _case(tmp_path, None)      # (the measurement that failed messi 14: both chest points on the fan)


def test_jersey_colour_samples_only_the_shirt_mesh_points(tmp_path):
    # NDC of pixels on the pink shirt beside the fan (x 105-115, y 380-400): the probe says the nearest surface there is the body mesh
    pts = [[(x / 340) * 2 - 1, 1 - (y / 604) * 2] for x in (105, 110, 235) for y in (380, 390, 400)]
    assert not _case(tmp_path, pts)
    assert not _case(tmp_path, [])      # no shirt point visible = nothing to judge
    wrong = Image.new("RGB", (340, 604), (60, 70, 110)); ImageDraw.Draw(wrong).rectangle((100, 200, 240, 420), fill=(60, 120, 220)); wrong.save(tmp_path / "7.jpg")
    probe = {"f": 7, "shot": 0, "hero": {"inFrame": True, "box": [-0.3, -0.5, 0.3, 0.5]}, "torso": [], "shirt": pts}
    shots = [{"act": {"kind": "home_cheer"}, "things": [], "chars": [{"look": {"outfit": "jersey", "body": "#f7b5cd", "trim": "#111111"}}]}]
    assert qg.check_colour([probe], str(tmp_path) + "/", shots)      # a blue shirt for a pink kit still fails


def _cut(kind, pic, side, **kw):
    s = {"build": {"pieces": []}, "act": {"kind": kind}, "chars": [{}]}
    if pic == "face":
        s.update(pic="face", fr={"an": side * 0.6, "dk": 1.0, "sx": 0.0})
    elif pic == "mid":
        s.update(pic="mid", wr={"a": side * 0.8, "k": 0.5, "h": 0.4, "sx": 0.0})
    else:
        s["alt"] = {"k": 1.0, "yaw": side * 0.6, "dy": 0.0, "dx": 0.0}
    s.update(kw)
    return s


def test_mid_and_face_close_ups_of_one_act_need_opposite_sides():
    assert toon.type_alike(_cut("count_cash", "mid", 0), _cut("count_cash", "face", -1), 1)      # taylor 13 / 14: a frontal mid then a face close-up
    assert toon.type_alike(_cut("count_cash", "mid", 1), _cut("count_cash", "face", 1), 1)
    assert not toon.type_alike(_cut("count_cash", "mid", 1), _cut("count_cash", "face", -1), 1)
    assert not toon.type_alike(_cut("count_cash", "mid", 0), _cut("count_cash", "act", -1), 1)      # (the act's own framing is told apart by its camera)


def test_pair_act_has_no_face_picture():
    s = {"a": 0, "n": 50, "pic": "face", "insert": True, "fr": {"an": 0.3, "dk": 1.0, "sx": 0.0}, "act": {"kind": "handshake_deal"}, "chars": [{"pose": "stand"}]}
    assert framing_rules.errors([s])
    assert framing_rules.fix_shot(s) and "pic" not in s and "fr" not in s and not framing_rules.errors([s])


def test_count_cash_cut_backs_off_instead_of_dropping_below_the_table():
    s = copy.deepcopy(next(x for r in ("taylor", "oprah", "jokic") for x in _props(r)["ah"]["shots"] if (x.get("act") or {}).get("kind") == "count_cash" and not x.get("pic") and not (x.get("act") or {}).get("pins")))      # (L26: oprah before jokic - jokic 15 is a corner-zone cut whose camera cannot go lower than DY_FLOOR; a planned count_cash cut of the replanned reels: messi no longer has one, its money line is not in the script)
    s["alt"] = {"k": 0.6, "yaw": -0.6, "dy": -0.15, "dx": -0.4}      # the camera of messi 14 in cloud 48770963313 (measured 13 deg + 28 = 41)
    assert framing_rules.act_top_down_bad(s)
    framing_rules.fix_shot(s)
    assert s["alt"]["dy"] >= framing_rules.DY_FLOOR - 1e-6 and s["alt"]["k"] <= framing_rules.K_CEIL + 1e-6
    assert framing_rules.act_el_pitch(s) < qg.TOP_DOWN_EFF


def test_replanned_props_have_no_plan_rule_fails():
    for reel in ("messi", "taylor", "jokic", "oprah"):
        d = _props(reel)
        shots = d["ah"]["shots"]
        assert not qg.check_plan(shots, True, len(d["plan"].get("live_zones") or [])), reel
