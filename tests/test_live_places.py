"""Dec 10 LIVE IT places + readability: no dark zone, real sport floors, the face_dark gate (calibrated on cloud run 48673008693), jersey_colour that ignores floor / cash / number pixels."""
import colorsys
import json
import re
from pathlib import Path

import pytest
from PIL import Image, ImageDraw

from pipeline import quality_gates as qg, room_kits as rk, toon

ROOT = Path(__file__).resolve().parent.parent
SKINS = ("#8a5a3c", "#6b4530", "#d9a577", "#f1c9a0")      # Oprah, a darker tone, Jokic / Messi, Taylor
BRANDS = {"oprah": ("#b3262e", "#1f2a44", "#f0c36a"), "jokic": ("#0e2240", "#fec524", None), "messi": ("#f7b5cd", "#231f20", None), "swift": ("#7a4ab0", "#f0c36a", None),
          "nvidia": ("#111111", "#76b900", None), "black": ("#000000", "#101010", None), "mrbeast": ("#1f8f3f", "#fbd13d", None)}
SPORTS = (None, "basketball", "tennis", "hockey", "track", "soccer", "nfl", "baseball", "golf", "boxing")


def luma(c):
    c = c.lstrip("#")
    r, g, b = (int(c[i:i + 2], 16) for i in (0, 2, 4))
    return 0.3 * r + 0.59 * g + 0.11 * b


def hue(c):
    c = c.lstrip("#")
    return colorsys.rgb_to_hsv(*(int(c[i:i + 2], 16) / 255 for i in (0, 2, 4)))[0] * 360


def zones_of(brand, sport=None, skin="#8a5a3c", field="locker"):
    main, acc, third = BRANDS[brand]
    script = {"brand": {"colors": [main, acc] + ([third] if third else [])}}
    theme = {"main": main, "accent": acc, "variant": 0, "wall": main, "floorA": "#888888", "floorB": "#777777", "rug": main}
    return rk.live_zones(script, field, theme, skin=skin, sport=sport)


def test_zone_light_table_is_the_renderers_and_the_thresholds_agree():
    src = (ROOT / "toon/src/videos/afterhour/sets.ts").read_text(encoding="utf-8")
    line = next(ln for ln in src.splitlines() if ln.startswith("const ZONE_LIGHT"))
    ts = {k: float(v) for k, v in re.findall(r'(\w+): \["#[0-9a-fA-F]{6}", [\d.]+, ([\d.]+)\]', line)}
    assert ts == rk.ZONE_LIGHT and toon.ZONE_DIM is rk.ZONE_LIGHT
    assert min(ts.values()) >= 0.9      # no zone is dim any more (Oprah: strength 0.3-0.6 gave face luma 17-38)
    assert qg.FACE_ZONE_MIN == rk.FACE_ZONE_MIN > qg.FACE_DARK_MIN
    tints = {k: (c.lower(), float(w)) for k, c, w in re.findall(r'(\w+): \["(#[0-9a-fA-F]{6})", ([\d.]+), [\d.]+\]', line)}
    assert tints == {k: (c.lower(), w) for k, (c, w) in rk.ZONE_TINT.items()}


def test_zone_grade_table_is_the_renderers_and_never_darkens_a_face_much():
    """Dec 11 (oprah 6 / 12 / 13, cloud 48730028237: face luma 36-41 in the edit zone, the model said 66): the colour grade of the zone (Ah.tsx ZONE_MOOD) is part of the face-luma model"""
    src = (ROOT / "toon/src/videos/afterhour/Ah.tsx").read_text(encoding="utf-8")
    line = next(ln for ln in src.splitlines() if ln.startswith("const ZONE_MOOD"))
    ts = {k: tuple(float(x) for x in v.split(",")) for k, v in re.findall(r"(\w+): \[([\d., ]+)\]", line.split("=", 1)[1].split("};")[0])}
    assert ts == {k: tuple(v) for k, v in rk.ZONE_MOOD.items()}
    for k in rk.ZONE_MOOD:
        assert rk.mood_factor("#8a5a3c", k) >= 0.9, k      # a zone differs by hue, never by darkness (edit was [0.7, 0.7, 1.15] = x0.73)
    assert rk.zone_face_luma("#8a5a3c", "edit") < rk.zone_face_luma("#8a5a3c", "field")


def test_refresh_zone_faces_recomputes_a_stale_prediction():
    zs = [{"kind": "", "id": "home"}, {"kind": "edit", "id": "e", "face": 66.0}]
    shots = [{"chars": [{"look": {"skin": "#8a5a3c"}}]}]
    rk.refresh_zone_faces({"live_zones": zs}, shots)
    assert zs[1]["face"] == round(rk.zone_face_luma("#8a5a3c", "edit"), 1) != 66.0 and "face" not in zs[0]


def test_zone_pool_spots_keep_the_hero_key_light():
    """Dec 10 (Oprah face luma 30 in zones vs 73 at home): a zone's pool SPOTS are the hero's key light, only the floor decal is faint"""
    src = (ROOT / "toon/src/videos/afterhour/sets.ts").read_text(encoding="utf-8")
    assert "const decalK = zl ? 0.2 : 1;" in src and "POOLS.buildroom" in src and "0.07 * zl[2]" not in src


@pytest.mark.parametrize("brand", sorted(BRANDS))
def test_every_place_in_the_library_is_bright_and_lights_every_skin(brand):
    for sport in SPORTS:
        for z in zones_of(brand, sport):
            if not z["kind"]:
                continue
            th = z["theme"]
            assert luma(th["wall"]) >= 80, (brand, sport, z["kind"], th["wall"])      # no near-black wall behind a face
            assert luma(th["floorA"]) >= 70 and luma(th["floorB"]) >= 65, (brand, sport, z["kind"], th["floorA"])
            assert sum(toon.zone_colour(z)) / 3 >= 65, (brand, sport, z["kind"])
            assert luma(th["accent"]) >= rk.ZONE_COLOUR_MIN_LUMA - 1 and luma(th["main"]) >= rk.ZONE_COLOUR_MIN_LUMA - 1
            for skin in SKINS:
                if rk.skin_luma(skin) >= 95:      # Dec 11: the darkest tone (#6b4530, luma 78) keeps ~50 even at home; a zone under the plan minimum is simply never chosen for it (the home room is always there)
                    assert rk.zone_face_luma(skin, z["kind"]) >= qg.FACE_ZONE_MIN, (z["kind"], skin)


def test_sport_floors_are_the_real_material():
    for sport, want in (("basketball", "wood"), ("tennis", "hard"), ("hockey", "ice"), ("track", "tartan"), ("soccer", "grass"), ("baseball", "grass"), ("nfl", "grass"), (None, "grass")):
        assert rk.sport_floor(sport)[0] == want
    bb = next(z for z in zones_of("jokic", "basketball") if z["kind"] == "field")["theme"]
    assert bb["sport"] == "basketball" and 20 <= hue(bb["floorA"]) <= 45 and luma(bb["floorA"]) > 120      # wood, never the football green
    gr = next(z for z in zones_of("messi", "soccer") if z["kind"] == "field")["theme"]
    assert 90 <= hue(gr["floorA"]) <= 150
    src = (ROOT / "toon/src/videos/afterhour/sets.ts").read_text(encoding="utf-8")
    assert 'sport === "basketball"' in src and "th.sport" in src and "sport?: string" in src      # the renderer draws it (parquet + hoop)


def test_planner_gives_the_field_zone_his_sport():
    s = {"name_card": "Nikola Jokic", "name_sub": "Denver Nuggets basketball player", "scenes": []}
    assert toon.zone_sport(s, {"kit": "bball"}) == "basketball"
    assert toon.zone_sport({"name_sub": "talk show host", "scenes": []}, {}) is None


def test_oprah_zones_use_her_brand_palette_bright():
    zs = zones_of("oprah", None, "#8a5a3c", "film")
    assert [z["kind"] for z in zs][:3] == ["", "edit", "press"]      # (+ spare zones, Dec 11)
    for z in [z for z in zs[1:] if z["kind"]]:      # (a corner of the home room keeps the home theme)
        assert z["theme"]["accent"] == "#f0c36a" and z["theme"]["main"] == "#b3262e"      # her gold + red, not the navy #1f2a44 that was the accent
        assert z["face"] >= qg.FACE_ZONE_MIN
    assert zs[0]["theme"]["accent"] == "#1f2a44"      # the home room keeps its own theme


def test_live_zone_allows_refuses_a_zone_that_lights_the_face_too_dark():
    z = {"kind": "edit", "face": 30.0}
    assert not toon.live_zone_allows("home_cheer", z)
    assert toon.live_zone_allows("home_cheer", {"kind": "edit", "face": 70.0})
    assert toon.live_zone_allows("home_cheer", {"kind": "", "face": 10.0})      # home is never refused


# ---------------- the face_dark gate: stills drawn like the cloud ones (a face core + a background ring) ----------------

def _still(tmp_path, face_rgb, bg_rgb, name="1.jpg"):
    im = Image.new("RGB", (340, 604), bg_rgb)
    d = ImageDraw.Draw(im)
    d.ellipse((90, 150, 250, 330), fill=face_rgb)
    im.save(tmp_path / name, quality=95)
    return str(tmp_path) + "/"


def _probe(**kw):
    p = {"f": 1, "shot": 0, "hero": {"inFrame": True, "hPct": 60, "box": [-0.5, -0.9, 0.5, 0.5]}, "faceBox": [-0.45, 0.0, 0.5, 0.5], "face": {"ang": 10}}
    p.update(kw)
    return p


def test_face_dark_fires_on_a_dark_face_and_not_on_lit_ones(tmp_path):
    shots = [{"build": {"pieces": []}}]
    dark = qg.check_face_dark([_probe()], _still(tmp_path, (30, 20, 20), (35, 30, 60)), shots)      # Oprah in the navy zone: luma ~22
    assert [x["rule"] for x in dark] == ["face_dark"] and "too dark" in dark[0]["detail"]
    for face, bg in (((138, 90, 60), (140, 60, 60)), ((120, 80, 60), (30, 30, 40)), ((217, 165, 119), (200, 200, 210)), ((100, 70, 50), (60, 60, 70))):      # her lit home room, a lit face on a dark wall (Jokic shot 13), Jokic, Taylor-like
        assert not qg.check_face_dark([_probe()], _still(tmp_path, face, bg), shots)


def test_face_dark_dark_on_dark_and_exemptions(tmp_path):
    shots = [{"build": {"pieces": []}}]
    lost = qg.check_face_dark([_probe()], _still(tmp_path, (65, 45, 35), (20, 20, 30)), shots)      # luma ~50 < 60 on a ring of ~21 < 45
    assert lost and "lost on a dark background" in lost[0]["detail"]
    pre = _still(tmp_path, (30, 20, 20), (35, 30, 60))
    assert not qg.check_face_dark([_probe(face={"ang": 80})], pre, shots)      # the back of his head: another rule's job
    assert not qg.check_face_dark([_probe(faceBox=[-0.02, 0.0, 0.02, 0.05])], pre, shots)      # a speck of a face in a wide
    assert not qg.check_face_dark([_probe(faceBox=[-6.0, 0.0, -4.0, 0.5])], pre, shots)      # off screen
    assert not qg.check_face_dark([_probe(hero={"inFrame": False})], pre, shots)
    assert not qg.check_face_dark([_probe(pins=1, insert=True)], pre, shots)      # a hand insert has no face


def test_face_dark_is_in_the_live_loops():
    assert "check_face_dark(probes, prefix, cur)" in (ROOT / "pipeline/quality_gates.py").read_text(encoding="utf-8")
    assert "check_face_dark" in (ROOT / "pipeline/shot_search.py").read_text(encoding="utf-8")


# ---------------- the plan rule + autofix ----------------

def _room_shot(zones, zi, skin="#8a5a3c"):
    th = dict(zones[zi]["theme"])
    return {"build": {"theme": th, "pieces": []}, "act": {"kind": "home_cheer"}, "alt": {"k": 0.72, "yaw": 0.3, "dy": 0.2, "dx": 0.0}, "chars": [{"look": {"skin": skin}}], "n": 40, "a": 0, "zi": zi}


def test_plan_rule_zone_face_dark_and_autofix_moves_to_a_lighter_zone(monkeypatch):
    zs = zones_of("oprah", None, "#8a5a3c", "film")
    shots = [_room_shot(zs, 0), _room_shot(zs, 1)]
    assert not [f for f in qg.check_plan(shots, True, len(zs)) if f["rule"] == "zone_face_dark"]
    monkeypatch.setitem(rk.ZONE_LIGHT, "edit", 0.3)      # the old dim studio light
    fails = [f for f in qg.check_plan(shots, True, len(zs)) if f["rule"] == "zone_face_dark"]
    assert [f["shot"] for f in fails] == [1]
    for z in zs:      # (live_zones stored the predicted face at build time: rebuild with the dim table)
        if z["kind"] == "edit":
            z["face"] = round(rk.zone_face_luma("#8a5a3c", "edit"), 1)
    done = qg.autofix(shots, {"fails": fails}, {"live_zones": zs, "live_field": "film", "live_sport": None})
    assert any("face too dark" in d for d in done)
    assert shots[1]["zi"] != 1 and shots[1]["build"]["theme"].get("zone") != "edit"


# ---------------- jersey_colour compares the chest with the shirt, not the floor / cash / number ----------------

def _jersey_case(tmp_path, chest, floor, act="home_cheer", kit="#0e2240", trim="#fec524", things=None):
    """-> the jersey_colour fails for a 340x604 still: wall, a floor strip, a torso rectangle in colour `chest`; the probe's shoulder joints put the two chest samples at pixel x 150 / 190, y ~300"""
    im = Image.new("RGB", (340, 604), floor)
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, 340, 480), fill=(60, 70, 110))
    d.rectangle((120, 200, 220, 420), fill=chest)
    im.save(tmp_path / "7.jpg", quality=95)
    probe = {"f": 7, "shot": 0, "hero": {"inFrame": True, "box": [-0.3, -0.5, 0.3, 0.5]}, "torso": [[-0.1547, 0.059, 1], [0.1547, 0.059, 1]]}
    shots = [{"act": {"kind": act}, "things": things or [], "chars": [{"look": {"outfit": "jersey", "body": kit, "trim": trim, "skin": "#d9a577"}}]}]
    return qg.check_colour([probe], str(tmp_path) + "/", shots)


def test_jersey_colour_still_fails_a_wrong_shirt(tmp_path):
    assert _jersey_case(tmp_path, (240, 240, 240), (60, 60, 70))      # a white shirt for a navy kit
    assert _jersey_case(tmp_path, (150, 90, 200), (60, 60, 70))      # lavender


def test_jersey_colour_passes_the_right_shirt_in_any_light(tmp_path):
    assert not _jersey_case(tmp_path, (90, 140, 220), (60, 60, 70))      # lit light blue of a navy kit
    assert not _jersey_case(tmp_path, (40, 60, 120), (200, 200, 205))


def test_jersey_colour_ignores_a_chest_that_shows_the_green_floor_or_held_cash(tmp_path):
    assert not _jersey_case(tmp_path, (63, 162, 79), (63, 162, 79))      # Jokic shot 15: the chest points saw the green court
    assert not _jersey_case(tmp_path, (110, 205, 180), (60, 60, 70), act="count_cash")      # shot 17: a teal banknote fan held over the chest
    assert _jersey_case(tmp_path, (110, 205, 180), (60, 60, 70), act="home_cheer")      # (the same colour with no cash act is a wrong shirt)


def test_jersey_colour_ignores_the_number_pixels(tmp_path):
    assert not _jersey_case(tmp_path, (254, 197, 36), (60, 60, 70))      # a chest that is all gold number / trim: nothing left to judge


def test_jersey_colour_ignores_a_held_white_thing_over_the_chest(tmp_path):
    """Dec 10 (Messi 14: pale pink kit, a held white MLS cup over the chest read sat 0.09): a held thing at chest height hides the shirt; with nothing held a white shirt still fails"""
    cup = [{"name": "cup", "at": [0.55, 0.85, 0.55], "fit": 0.42}]
    assert not _jersey_case(tmp_path, (235, 235, 238), (60, 60, 70), kit="#f7b5cd", things=cup)
    assert _jersey_case(tmp_path, (235, 235, 238), (60, 60, 70), kit="#f7b5cd")
