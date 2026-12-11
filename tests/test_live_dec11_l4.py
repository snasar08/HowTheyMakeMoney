"""Dec 11 LIVE IT round 4 (cloud 48730028237, the coordinator's eye on the taylor sheet): back views, grey / violet heads, tiny / top-down heroes, a seated hero with no visible work.
The probe numbers below are the real ones of that run (g_probe.json)."""
import json
import re
from pathlib import Path

from PIL import Image

from pipeline import framing_rules as fr
from pipeline import quality_gates as qg
from pipeline import room_kits as rk
from pipeline import toon

ROOT = Path(__file__).resolve().parent.parent
SKINS = ["#f1c9a0", "#e0ac69", "#c68642", "#8a5a3c", "#5a3825", "#ffdbac"]


def probe(shot=1, f=10, pic=None, hpct=70.0, ang=10, pose="stand", head=(-0.3, 0.0, 0.3, 0.6), **kw):
    p = {"f": f, "shot": shot, "pose": pose, "hero": {"hPct": hpct, "fullH": hpct, "inFrame": True, "box": [-0.5, -0.5, 0.5, 0.5]}, "face": {"ang": ang, "fl": 0.27},
         "head": {"box": list(head), "inFrac": 1, "front": True}}
    if pic:
        p["pic"], p["insert"] = pic, True
    p.update(kw)
    return p


def rules(fails):
    return sorted({x["rule"] for x in fails})


# ---------------- back_view / top_down / hero_tiny (qg.check_framing): the numbers of cloud 48730028237 ----------------
def test_back_view_fires_on_the_back_shots_of_taylor_messi_jokic():
    assert "back_view" in rules(qg.check_framing([probe(shot=7, pic="wide", ang=90, hpct=49.8), probe(shot=9)]))      # taylor 7 (frame 335)
    assert "back_view" in rules(qg.check_framing([probe(shot=8, pic="mid", ang=69, hpct=57.7), probe(shot=9)]))       # taylor 8 (392)
    assert "back_view" in rules(qg.check_framing([probe(shot=10, pic="mid", ang=72, hpct=58.2), probe(shot=11)]))     # taylor 10 (477)
    assert "back_view" in rules(qg.check_framing([probe(shot=8, pic="mid", ang=100, hpct=37), probe(shot=9)]))        # jokic 8
    assert "back_view" in rules(qg.check_framing([probe(shot=4, ang=64, pose="cheer"), probe(shot=5)]))               # messi 4: an act cut, not an insert
    for ang in (2, 34, 54, 57, 61):
        assert "back_view" not in rules(qg.check_framing([probe(shot=2, pic="mid", ang=ang, hpct=80), probe(shot=3)]))      # a 3/4 face (jokic 54-57 reads fine)


def test_back_view_exemptions():
    assert "back_view" not in rules(qg.check_framing([probe(shot=2, ang=80, pose="walk"), probe(shot=3)]))      # a walk-away in the middle of the reel
    assert "back_view" in rules(qg.check_framing([probe(shot=3, ang=80, pose="walk")]))                      # ... never in the LAST shot
    assert "back_view" not in rules(qg.check_framing([probe(shot=2, pic="prop", ang=90, hpct=100), probe(shot=3)]))
    assert "back_view" not in rules(qg.check_framing([probe(shot=2, pic="crowd", ang=90, hpct=20), probe(shot=3)]))
    off = probe(shot=2, pic="mid", ang=90, hpct=60)
    off["head"]["inFrac"] = 0.1
    assert "back_view" not in rules(qg.check_framing([off, probe(shot=3)]))      # no head in the picture


def test_top_down_fires_on_a_lens_over_40_degrees():
    p = probe(shot=2, pic="mid", ang=20, hpct=80)
    p["face"]["el"] = 44
    assert "back_view" in rules(qg.check_framing([p, probe(shot=3)]))
    p["face"]["el"] = 30
    assert "back_view" not in rules(qg.check_framing([p, probe(shot=3)]))


def test_hero_tiny_fires_on_the_tiny_pictures_of_the_four_reels():
    for pic, h in (("wide", 28.7), ("wide", 31.6), ("wide", 27.5), ("wide", 29.4), ("wide", 27.8), ("mid", 49.4), ("mid", 52.8), ("face", 50.0)):
        assert "hero_tiny" in rules(qg.check_framing([probe(shot=1, pic=pic, hpct=h), probe(shot=2)])), (pic, h)
    for pic, h in (("wide", 41.1), ("wide", 44.3), ("wide", 51.2), ("mid", 56.0), ("mid", 89.4), ("face", 72.7), ("face", 58.0)):
        assert "hero_tiny" not in rules(qg.check_framing([probe(shot=1, pic=pic, hpct=h), probe(shot=2)])), (pic, h)
    assert "hero_tiny" not in rules(qg.check_framing([probe(shot=1, pic="prop", hpct=10), probe(shot=2)]))
    assert "hero_tiny" not in rules(qg.check_framing([probe(shot=1, pic="crowd", hpct=16), probe(shot=2)]))      # the crowd POV has its own rule


def test_sit_idle_needs_a_visible_work_piece():
    seen = probe(shot=16, pose="sit", work={"n": 1, "share": 0.05, "face": 0.8})
    hidden = probe(shot=16, pose="sit", work={"n": 1, "share": 0.0, "face": 0.0})
    edge = probe(shot=16, pose="sit", work={"n": 1, "share": 0.05, "face": 0.1})      # a paper seen edge-on
    nowork = probe(shot=16, pose="sit")      # an act that registers no work piece is not judged
    assert "sit_idle" not in rules(qg.check_framing([seen, probe(shot=17)]))
    assert "sit_idle" in rules(qg.check_framing([hidden, probe(shot=17)]))
    assert "sit_idle" in rules(qg.check_framing([edge, probe(shot=17)]))
    assert "sit_idle" not in rules(qg.check_framing([nowork, probe(shot=17)]))


# ---------------- head_grey (pixels) ----------------
def _still(tmp_path, head_rgb, f=10):
    im = Image.new("RGB", (170, 302), (40, 30, 60))
    # head box (-0.3, 0.0, 0.3, 0.6) in NDC = x 59.5-110.5, y 60.4-151
    for x in range(55, 115):
        for y in range(55, 155):
            im.putpixel((x, y), head_rgb)
    im.save(tmp_path / f"{f}.jpg", quality=98)
    return str(tmp_path) + "/"


def test_head_grey_fires_on_the_grey_violet_heads_and_not_on_skin(tmp_path):
    grey = qg.check_head_grey([probe()], _still(tmp_path, (150, 145, 170)))      # taylor 4: a lilac-grey ball (hue ~270, saturation 0.14)
    assert rules(grey) == ["head_grey"] and "violet" in grey[0]["detail"] or "grey" in grey[0]["detail"]
    white = qg.check_head_grey([probe()], _still(tmp_path, (235, 232, 230)))
    assert rules(white) == ["head_grey"]
    for rgb in ((240, 190, 130), (200, 140, 90), (140, 90, 60), (110, 60, 40), (250, 215, 170)):      # light ... dark skin
        assert not qg.check_head_grey([probe()], _still(tmp_path, rgb)), rgb
    assert not qg.check_head_grey([probe(pic="prop")], _still(tmp_path, (150, 145, 170)))
    assert not qg.check_head_grey([probe(pins=True)], _still(tmp_path, (150, 145, 170)))


def test_old_gate_frames_would_fail_the_new_gates():
    """taylor frame 54 / 192 / 462 head crops of the cloud sheet: hue 266 / 287 / 262, saturation 0.16 / 0.14 / 0.32: all under the warm-skin test"""
    for sat, hue in ((0.16, 266), (0.14, 287), (0.32, 262)):
        assert sat < qg.GREY_SAT_MIN or not (qg.SKIN_HUE[0] <= hue <= qg.SKIN_HUE[1] or hue >= 335)
    for sat, hue in ((0.38, 28), (0.6, 35), (0.41, 43), (0.57, 27)):      # the good taylor heads of the same sheet
        assert sat >= qg.GREY_SAT_MIN and qg.SKIN_HUE[0] <= hue <= qg.SKIN_HUE[1]


# ---------------- the root cause of the grey head: the zone moods / keys ----------------
def _ts_table(name):
    src = (ROOT / "toon/src/videos/afterhour/Ah.tsx").read_text(encoding="utf-8")
    line = next(ln for ln in src.splitlines() if ln.startswith(f"const {name}"))
    return line


def test_zone_mood_and_key_tables_equal_the_renderer():
    mood = dict((k, tuple(float(x) for x in v.split(","))) for k, v in re.findall(r"(\w+): \[([\d., ]+)\]", _ts_table("ZONE_MOOD").split("};")[0]))
    assert mood == rk.ZONE_MOOD
    key = {k: (c.lower(), float(w)) for k, c, w in re.findall(r'(\w+): \["(#[0-9a-fA-F]{6})", ([\d.]+)\]', _ts_table("ZONE_KEY").split("};")[0])}
    assert key == rk.ZONE_KEY
    sets = (ROOT / "toon/src/videos/afterhour/sets.ts").read_text(encoding="utf-8")
    line = next(ln for ln in sets.splitlines() if ln.startswith("const ZONE_LIGHT"))
    tint = {k: (c.lower(), float(w)) for k, c, w, _s in re.findall(r'(\w+): \["(#[0-9a-fA-F]{6})", ([\d.]+), ([\d.]+)\]', line)}
    assert tint == {k: (c.lower(), w) for k, (c, w) in rk.ZONE_TINT.items()}


def test_every_zone_keeps_light_and_dark_skin_warm():
    for kind in rk.ZONE_MOOD:
        for skin in SKINS:
            sat, hue = rk.skin_under_zone(skin, kind)
            assert sat >= rk.HEAD_SAT_MIN and 0 <= hue <= 65, (kind, skin, sat, hue)
    old = (0.62, 0.74, 1.1)      # the Dec 9 studio mood that made taylor's heads lilac
    saved = rk.ZONE_MOOD["studio"], rk.ZONE_KEY["studio"]
    try:
        rk.ZONE_MOOD["studio"], rk.ZONE_KEY["studio"] = old, ("#7088ff", 0.3)
        sat, hue = rk.skin_under_zone("#f1c9a0", "studio")
        assert not (sat >= rk.HEAD_SAT_MIN and 0 <= hue <= 65)      # the predictor sees the old grey head
    finally:
        rk.ZONE_MOOD["studio"], rk.ZONE_KEY["studio"] = saved


def test_planner_refuses_a_zone_that_turns_skin_grey():
    z = {"kind": "studio", "face": 150.0, "head": [0.05, 236.0]}
    assert not toon.live_zone_allows("sing_stage", z)
    assert toon.live_zone_allows("sing_stage", {"kind": "studio", "face": 150.0, "head": [0.5, 28.0]})
    zs = rk.live_zones({"brand": {}}, "music", {"main": "#7a4ab0", "accent": "#f0c36a", "variant": 0}, skin="#f1c9a0")
    assert all("head" in z for z in zs if z["kind"]) and all(toon.live_zone_allows("sing_stage", z) for z in zs)


# ---------------- the planner: the picture cameras ----------------
def test_picture_variants_are_near_and_not_steep():
    for t in (toon.WIDE_VARIANTS, toon.MID_VARIANTS):
        for v in t:
            assert float(v["k"]) <= fr.PIC_K_MAX and fr.pic_elevation(v) <= fr.PIC_EL_MAX, v


def test_framing_rule_flags_and_repairs_a_far_steep_picture_camera():
    far = {"pic": "wide", "insert": True, "wr": {"a": 0.1, "k": 1.3, "h": 1.2, "sx": 0.5}, "act": {"kind": "sing_stage"}}      # the old taylor 1 variant (28% tall hero)
    steep = {"pic": "mid", "insert": True, "wr": {"a": -0.5, "k": 0.7, "h": 1.3, "sx": 1.0}, "act": {"kind": "home_cheer"}}      # taylor 8 / 10 (44 deg)
    assert [e["rule"] for e in fr.errors([far])] == ["pic_framing"] and [e["rule"] for e in fr.errors([steep])] == ["pic_framing"]
    for s in (far, steep):
        assert fr.fix_shot(s)
        assert not fr.errors([s]) and float(s["wr"]["k"]) <= fr.PIC_K_MAX and fr.pic_elevation(s["wr"]) <= fr.PIC_EL_MAX
    pair = {"pic": "wide", "insert": True, "wr": {"a": 0.4, "k": 1.4, "h": 1.0, "sx": 0.0}, "act": {"kind": "handshake_deal"}}      # a pair act is pulled BACK (its own rule): not far
    assert not fr.errors([pair])


def test_pic_framing_rule_is_a_plan_rule_everywhere():
    from pipeline import shot_search
    assert "pic_framing" in shot_search.PLAN_RULES
    assert "pic_framing" in (ROOT / "pipeline/toon.py").read_text(encoding="utf-8")


def test_renderer_measures_the_picture_azimuth_from_his_face_and_the_probe_reports_the_lens_elevation():
    ah = (ROOT / "toon/src/videos/afterhour/Ah.tsx").read_text(encoding="utf-8")
    assert "fyaw" in ah and "wrF" in ah and "ss.pic === \"crowd\" || !ss.wr ? 0" in ah
    assert "el: +(Math.atan2(cam.position.y - mp.y" in (ROOT / "toon/src/videos/afterhour/probe.ts").read_text(encoding="utf-8")
    live = (ROOT / "toon/src/videos/afterhour/acts/live.ts").read_text(encoding="utf-8")
    assert "sheet.userData.work = true" in live and "pen.visible = true" in live


# ---------------- the planner: a desk act only for a line about signing / writing / a deal ----------------
def test_desk_act_only_for_a_desk_line():
    assert not toon.live_act_fits_line("sign_at_desk", "It ends in Vancouver, Canada, on December 8, 2024.")
    assert not toon.live_act_fits_line("sign_at_desk", "It spans 149 shows in 51 cities across 21 countries and five continents.")
    for line in ("He signs a $259 million contract in 2022.", "She writes the lyrics at her desk.", "They agree on a deal."):
        assert toon.live_act_fits_line("sign_at_desk", line), line
    assert toon.live_hero_act("It ends in Vancouver, Canada, on December 8, 2024.", "sign_at_desk", "music", None, prev="count_cash") != "sign_at_desk"


# ---------------- autofix ----------------
def test_autofix_pulls_a_pic_camera_in_and_swaps_a_seated_act():
    shots = [{"pic": "wide", "insert": True, "wr": {"a": 0.9, "k": 0.85, "h": 1.0, "sx": -0.5}, "act": {"kind": "sing_stage"}},
             {"alt": {"k": 1.0, "yaw": 0.0, "dy": 0.0}, "act": {"kind": "sign_at_desk"}, "chars": [{"look": {}}]}]
    v = {"fails": [{"rule": "back_view", "shot": 0, "frame": 1, "detail": "face 90 deg off the camera"}, {"rule": "hero_tiny", "shot": 0, "frame": 1, "detail": ""}, {"rule": "sit_idle", "shot": 1, "frame": 2, "detail": ""}]}
    done = qg.autofix(shots, v, None)
    assert shots[0]["wr"]["k"] < 0.85 and abs(shots[0]["wr"]["a"]) < 0.9 and any("shot 0" in d for d in done)
    assert shots[1]["alt"]["k"] < 1.0 and shots[1]["alt"]["sitFix"] == 1
