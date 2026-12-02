"""Dec 1 world look round 1: city lines pick the 3D town, repeated pictures get a different camera, place changes dissolve."""
from pipeline import toon


def test_city_line_picks_town_or_street():
    assert toon.ah_place_set("Rent was due on Friday and the landlord came to the door.", "day") == "town"
    assert toon.ah_place_set("Downtown at night the neon signs flicker.", "day") == "street"
    assert toon.ah_place_set("Customers lined up down the street.", "golden") == "street"
    assert toon.ah_place_set("He scored from the three point line.", "day") is None


def _shot(a, view="ms", alt=None, **kw):
    s = {"a": a, "n": 45, "set": "farm", "view": view, "chars": [{"pose": "cheer"}], "cards": [], "things": []}
    if alt:
        s["alt"] = alt
    s.update(kw)
    return s


def test_variety_repeated_picture_changes_camera():
    shots = [_shot(0), _shot(45), _shot(90), _shot(135)]
    toon.ah_variety(shots)
    keys = {(s.get("view"), toon._ah_altkey(s.get("alt"))) for s in shots}
    assert len(keys) == 4
    # a card above the head keeps the camera from moving in
    shots = [_shot(0, cards=[{"kind": "sign"}]), _shot(45, cards=[{"kind": "sign"}])]
    toon.ah_variety(shots)
    assert all(float(s.get("alt", {"k": 1})["k"]) >= 1.0 for s in shots)


def test_variety_leaves_different_sets_alone():
    shots = [_shot(0), _shot(45, set="office", view="face")]
    toon.ah_variety(shots)
    assert "alt" not in shots[1]


def test_place_cuts_only_on_set_change():
    from pipeline.render import Renderer
    r = Renderer.__new__(Renderer)
    r._props = {"ah": {"shots": [{"a": 0, "n": 40, "set": "farm"}, {"a": 40, "n": 40, "set": "farm"}, {"a": 80, "n": 40, "set": "office"}, {"a": 120, "n": 10, "set": "town"}]}}
    assert r._place_cuts() == {80: Renderer.PLACE_FADE}
