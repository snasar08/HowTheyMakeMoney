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
    assert shots[-2]["set"] == "buildroom" and len(shots[-2]["build"]["pieces"]) == 3 and shots[-1]["set"] in ("street", "town")
    assert shots[0]["set"] != "buildroom"
    # a line's pieces pop on its first shot only (later cuts of the same line carry add = -1)
    for want_n in (1, 3):
        firsts = [s["build"]["add"] for s in room if len(s["build"]["pieces"]) == want_n and s["build"]["add"] >= 0]
        assert len(firsts) <= 2
    adds = [s["build"]["add"] for s in room if s["build"]["add"] >= 0]
    assert adds == [0, 1]
    # no random emote / sport act in a build Short: only the script's acts
    assert {s["act"]["kind"] for s in shots if s.get("act")} <= {"type_code", "point_map", "watch_counter", "open_door"}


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


def test_every_buildroom_shot_uses_the_newest_piece_and_never_emotes():
    s = _script()
    s["scenes"].insert(2, _line("Soon the studio has 4,711 people in twelve offices around the world today.", "buildroom"))
    s["scenes"][1]["toon"][0]["add"] = [{"name": "desk", "at": "p1"}, {"name": "pcmonitor", "at": "p1"}]
    s["scenes"][-1]["toon"][0]["act"] = "arms_wide_big"       # an emote in a build Short is replaced
    shots = toon.ah_shots(toon.make_plan(s))
    room = [x for x in shots if x.get("build")]
    assert room and all(x.get("act") and x["act"]["kind"] in toon.BUILD_USE_ACTS for x in room)
    idle = [x for x in room if "4,711" in str(x.get("_txt", ""))] or [x for x in room if x["build"]["pieces"][-1]["name"] == "pcmonitor"]
    assert all(x["act"]["kind"] == "type_code" for x in idle)
    assert not any(x["act"]["kind"] == "arms_wide_big" for x in shots if x.get("act"))
    for p, q in zip(room, room[1:]):                          # a line's cuts keep their act but never repeat the framing
        if p["act"]["kind"] == q["act"]["kind"] and p["build"]["pieces"] == q["build"]["pieces"] and "cam" not in q:
            assert p["view"] != q["view"]


def test_piece_act_map():
    pa = toon.piece_act
    assert pa({"name": "desk"}) == "type_code" and pa({"name": "pcmonitor"}) == "type_code"
    assert pa({"name": "flatscreen", "text": "CITY MAP"}) == "point_map" and pa({"name": "map"}) == "point_map"
    assert pa({"name": "k_fac_screen_wide", "text": "$3.79B"}) == "watch_counter"
    assert pa({"name": "kitchencounter"}) == "hand_disc" and pa({"name": "wood_box_large"}) == "carry_box"
    assert pa({"name": "k_race_camera_exclusive"}) == "mocap_suit" and pa({"name": "zzz"}) == "carry_box" and pa(None) == "carry_box"


def test_build_short_ends_outside_like_it_began():
    shots = toon.ah_shots(_plan())
    first, last = shots[0], shots[-1]
    assert last["set"] in ("street", "town") and last["view"] == "wide" and last["act"]["kind"] == "open_door" and not last.get("build")
    assert last["set"] == first["set"] and shots[-2]["set"] == "buildroom"
    assert last["a"] == shots[-2]["a"] + shots[-2]["n"]
