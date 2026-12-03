"""Dec 3 build format: one room (place "buildroom") that keeps getting built; plan shape + no other rule moves its lines."""
from pipeline import toon

HERO = {"skin": "d9a577", "hair": "short", "hair_color": "2a1d14", "beard": "none", "outfit": "tee", "shirt": "111111",
        "pants": "2b2f3a", "shoes": "f4f4f4", "height": 1.0}


def _line(text, place, **kw):
    return {"narration": text, "visual": {"type": "lowpoly", "set": "city", "action": "idle", "crowd": 0, "props": []},
            "toon": [{"place": place, "mood": "happy", "beat": "walk", **kw}]}


def _script():
    scs = [
        _line("You're Rockstar, and you want to build the biggest game ever.", "street"),
        _line("First you need a desk to write the code.", "buildroom", add=[{"name": "desk", "at": "p1"}], act="type_code"),
        _line("Then a map wall shows a huge city, with a car showroom of cars you can buy.", "buildroom",
              add=[{"name": "map", "at": "wall1"}, {"name": "screen", "at": "p2"}], act="point_map"),
        _line("Congratulations, you've built Rockstar.", "buildroom", act="watch_counter"),
    ]
    return {"id": "999", "slug": "build-test", "format": "build", "story_mode": "build", "company": "Rockstar", "hero": HERO, "scenes": scs}


def _plan():
    return toon.make_plan(_script())


def test_plan_pieces_and_add_index():
    plan = _plan()
    assert plan.get("build") is True
    rooms = [s for s in plan["scenes"] if s.get("place") == "buildroom"]
    assert len(rooms) == 3 and plan["scenes"][0].get("place") != "buildroom" and "build" not in plan["scenes"][0]
    names = [[p["name"] for p in s["build"]["pieces"]] for s in rooms]
    assert names == [["desk"], ["desk", "map", "screen"], ["desk", "map", "screen"]]
    assert [s["build"]["add"] for s in rooms] == [0, 1, -1]
    assert [s.get("act") for s in rooms] == ["type_code", "point_map", "watch_counter"]
    assert rooms[1]["build"]["pieces"][1] == {"name": "map", "at": "wall1"}


def test_no_outro_montage_and_no_other_room():
    plan = _plan()
    assert not any(str(s.get("line", "")).startswith("(outro)") for s in plan["scenes"])
    for s in plan["scenes"][1:]:
        assert s["place"] == "buildroom"     # the showroom / kit-place / old-town rules never move a buildroom line


def test_shots_stay_in_buildroom_and_pop_once():
    plan = _plan()
    shots = toon.ah_shots(plan)
    room = [s for s in shots if s.get("build")]
    assert room and all(s["set"] == "buildroom" and not s.get("outro") for s in room)
    assert shots[-1]["set"] == "buildroom" and len(shots[-1]["build"]["pieces"]) == 3
    assert shots[0]["set"] != "buildroom"
    # a line's pieces pop on its first shot only (later cuts of the same line carry add = -1)
    for want_n in (1, 3):
        firsts = [s["build"]["add"] for s in room if len(s["build"]["pieces"]) == want_n and s["build"]["add"] >= 0]
        assert len(firsts) <= 2
    adds = [s["build"]["add"] for s in room if s["build"]["add"] >= 0]
    assert adds == [0, 1]
    # no random emote / sport act in a build Short: only the script's acts
    assert {s["act"]["kind"] for s in shots if s.get("act")} <= {"type_code", "point_map", "watch_counter"}


def test_trip_out_comes_back_with_pending_pieces():
    s = _script()
    s["scenes"].insert(2, _line("She drives to a store to buy a poster.", "store", add=[{"name": "poster", "at": "wall2"}]))
    plan = toon.make_plan(s)
    store = next(x for x in plan["scenes"] if x.get("place") == "store")
    assert "build" not in store
    back = next(x for x in plan["scenes"] if x.get("place") == "buildroom" and x["si"] == 3)
    assert [p["name"] for p in back["build"]["pieces"]] == ["desk", "poster", "map", "screen"] and back["build"]["add"] == 1
    assert all(x["set"] == "buildroom" for x in toon.ah_shots(plan) if x.get("build"))


def test_no_whip_between_two_buildroom_shots(tmp_path, monkeypatch):
    from PIL import Image
    monkeypatch.setenv("WHIPS", "on")
    d = tmp_path / "s"
    d.mkdir()
    sc = [{"si": 0, "frLo": 0, "n": 10, "place": "buildroom"}, {"si": 1, "frLo": 0, "n": 10, "place": "buildroom"},
          {"si": 2, "frLo": 0, "n": 10, "place": "street"}]
    for i, c in enumerate(sc):
        for j in range(10):
            Image.new("RGB", (54, 96), (0, 0, 0) if i % 2 == 0 else (255, 255, 255)).save(d / f"{i}_{j}.jpg")
    assert toon.whips({"slug": "s", "scenes": sc}, tmp_path) == 1     # only the cut into the street whips
