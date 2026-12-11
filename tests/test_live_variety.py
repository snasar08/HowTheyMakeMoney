from pipeline import toon


def _shot(zone, k, yaw, dx=0.0, **kw):
    return {"build": {"theme": {"zone": zone, "wall": "#8b403b", "floorA": "#6f181d", "floorB": "#5a1317"}, "pieces": []}, "zi": 0, "n": 45, "chars": [{}],
            "act": {"kind": "home_cheer"}, "alt": {"k": k, "yaw": yaw, "dy": 0.1, "dx": dx}, **kw}


def test_look_points_tell_apart_colour_size_side():
    a, b = toon.look_of(_shot("", 0.85, 0.25)), toon.look_of(_shot("", 0.85, 0.25))
    assert toon.look_points(a, b) == 0
    assert toon.look_points(a, toon.look_of(_shot("", 0.6, -0.25, 0.4))) >= 3


def test_pitch_shots_have_a_look_without_zi():
    s = {"set": "pitch", "n": 40, "act": {"kind": "kick"}, "alt": {"k": 0.75, "yaw": 0.35, "dx": -0.4}}
    assert toon.look_of(s)["place"] == "set:pitch"


def test_variety_pass_lowers_the_deficit():
    zones = [{"id": "home", "kind": "", "theme": {"wall": "#8b403b"}}, {"id": "gym", "kind": "gym", "theme": {"zone": "gym", "wall": "#cfd3da", "floorA": "#202228", "floorB": "#181a1f"}}]
    shots = [_shot("", 0.85, 0.25), _shot("", 0.85, 0.25), _shot("", 0.85, 0.25)]
    before = sum(toon.look_deficit(shots, i) for i in range(3))
    toon.live_variety(shots, zones)
    assert sum(toon.look_deficit(shots, i) for i in range(3)) < before


def _pic(zone, pic, **kw):
    s = _shot(zone, 1.0, 0.0, pic=pic, insert=True, **kw)
    s.pop("alt")
    s["wr"] = {"a": 0.8, "k": 0.5, "h": 0.5, "sx": 1.0}
    return s


def test_picture_cuts_have_a_look_and_levers_but_a_spread_camera_does_not():
    zones = [{"id": "home", "kind": "", "theme": {"wall": "#8b403b"}}, {"id": "gym", "kind": "gym", "theme": {"zone": "gym", "wall": "#cfd3da", "floorA": "#202228", "floorB": "#181a1f"}}]
    s = _pic("", "mid")
    assert toon.look_of(s)["pic"] == "mid"
    assert toon.live_levers([s], 0, zones, 8)      # (round 2 returned [] for every pic + insert shot: 60% of the repeated_shot fails had no lever)
    cam = dict(_pic("", "mid"), cam={"x": 1})
    assert toon.look_of(cam) is None and toon.live_levers([cam], 0, zones, 8) == []


def test_calibrated_prediction_ranks_place_and_colour_above_camera_nudges():
    same_zone_other_camera = toon.look_pred(toon.look_of(_shot("", 0.85, 0.25)), toon.look_of(_shot("", 0.6, -0.25, 0.4)))
    far_zone = toon.look_pred(toon.look_of(_shot("", 0.85, 0.25)), toon.look_of(dict(_shot("gym", 0.85, 0.25), build={"theme": {"zone": "gym", "wall": "#cfd3da", "floorA": "#202228", "floorB": "#181a1f"}, "pieces": []})))
    assert far_zone > same_zone_other_camera + 10      # the real pixel difference moves with the zone, not with the camera side
    assert same_zone_other_camera < toon.LOOK_PRED_MIN      # a camera nudge alone never clears the bar
