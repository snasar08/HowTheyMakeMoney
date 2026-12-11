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
