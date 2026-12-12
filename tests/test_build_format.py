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
    assert {s["act"]["kind"] for s in shots if s.get("act")} <= {"type_code", "point_map", "watch_counter", "open_door", "door_wave", *toon.BUILD_VARIETY}      # (Dec 10: + the build variety acts: a noun act used on more than toon.ACT_CAP cuts hands its later cuts to them)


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
    assert pa({"name": "kitchencounter"}) == "push_button" and pa({"name": "wood_box_large"}) == "carry_box"
    assert pa({"name": "k_race_camera_exclusive"}) == "mocap_suit" and pa({"name": "zzz"}) == "hand_disc" and pa(None) == "hand_disc"


def test_build_short_ends_outside_like_it_began():
    shots = toon.ah_shots(_plan())
    first, last = shots[0], shots[-1]
    assert last["set"] in ("street", "town") and last["view"] == "ms" and last["act"]["kind"] == "door_wave" and not last.get("build")
    assert last["set"] == first["set"] and shots[-2]["set"] == "buildroom"
    assert last["a"] == shots[-2]["a"] + shots[-2]["n"]


# ---------------- Dec 3 round 3 ----------------
import json
import re
from pathlib import Path

from pipeline import brand_hq, lint, toon_director

ROOT = Path(__file__).resolve().parent.parent
BRAND_A = {"name": "Rockstar Games", "colors": ["#0d0d0d", "#FCAF17"], "props": ["slab desks"], "wall_text": "ROCKSTAR", "hq": "black glass loft with a stage",
           "centerpiece": "giant gold star", "badge": "game controller", "hq_details": ["neon strips"]}
BRAND_B = {"name": "LEGO", "colors": ["#D01012", "#FFD500"], "props": ["round tables"], "wall_text": "LEGO", "hq": "open warehouse of bricks",
           "centerpiece": "tower of bricks", "badge": "brick", "hq_details": ["banners"]}


def test_idle_act_in_a_buildroom_shot_fails():
    s = _script()
    s["scenes"][1]["toon"][0]["act"] = "cheer"
    try:
        toon.ah_shots(toon.make_plan(s))
    except ValueError as e:
        assert "idle act" in str(e)
    else:
        raise AssertionError("a cheer act in the buildroom must fail the plan")
    assert toon.build_idle_errors([{"a": 0, "build": {"pieces": []}, "act": {"kind": "arms_wide_big"}}])
    assert not toon.build_idle_errors([{"a": 0, "build": {"pieces": []}, "act": {"kind": "push_button"}}])


def test_lint_rejects_idle_act_and_missing_brand():
    s = _script()
    s["scenes"][1]["toon"][0]["act"] = "stand"
    errs = lint.lint_build(s)
    assert any("idle" in e for e in errs) and any("brand" in e for e in errs)


def test_real_script_every_buildroom_shot_is_hands_on_and_card_matches_line():
    s = json.loads((ROOT / "content/scripts/221-build-rockstar.json").read_text(encoding="utf-8"))
    assert lint.lint_build(s) == []
    plan = toon.make_plan(s)
    shots = toon.ah_shots(plan)
    assert toon.build_idle_errors(shots) == []
    narr = " ".join(sc["narration"] for sc in s["scenes"]).replace(",", "")
    seen = 0
    for sh in shots:   # every number on a card is a number the script's lines actually say (the render only rolls it up to this string)
        for c in sh.get("cards") or []:
            for num in re.findall(r"\d[\d,.]*\d|\d", c["text"]):
                seen += 1
                assert num.replace(",", "") in narr, f"card {c['text']!r} says {num} but no line does"
    assert seen >= 4


def test_brand_block_makes_two_clearly_different_hqs():
    a, b = brand_hq.hq_for({"brand": BRAND_A}), brand_hq.hq_for({"brand": BRAND_B})
    assert a["colors"]["accent"] == "#fcaf17" and a["colors"]["dark"] == "#0d0d0d"
    assert (a["shape"], a["family"], a["center"]) != (b["shape"], b["family"], b["center"])
    assert a["center"] != b["center"] and a["badge"] != b["badge"] and a["key"] != b["key"]
    assert a["text"] == "ROCKSTAR" and brand_hq.hq_for({"brand": {"name": "Zed", "colors": ["#112233", "#ddeeff"], "wall_text": "ZED", "hq": "x", "centerpiece": "y"}})["shape"] in brand_hq.SHAPES
    assert brand_hq.errors({**BRAND_A, "logo": "x.png"}) and brand_hq.errors({"name": "x"})


def test_plan_carries_hq_on_every_buildroom_shot():
    s = _script()
    s["brand"] = BRAND_A
    plan = toon.make_plan(s)
    rooms = [x for x in plan["scenes"] if x.get("build")]
    assert rooms and all(x["build"]["hq"]["text"] == "ROCKSTAR" for x in rooms)


def test_act_text_is_fitted_to_its_panel():
    src = (ROOT / "toon/src/videos/afterhour/acts/build.ts").read_text(encoding="utf-8")
    assert len(re.findall(r"\.fillText\(", src)) == 1 and "export const ftext" in src   # all prop text goes through ftext (shrinks to the panel)
    assert "ftext(g2, fmt(v)" in src and "DAY ONE SALES\"," not in src.replace("DAY ONE SALES\"): it counts", "")   # the counter shows the line's own card figure, never a hardcoded one


def test_wall_slots_never_overlap():
    """Every wall item (door, screens, clock, badges, brand text, windows, shelves) owns a rect; no two rects on one wall intersect and all lie on the wall."""
    d = json.loads((ROOT / "toon/src/videos/afterhour/wallslots.json").read_text(encoding="utf-8"))
    by: dict = {}
    for s in d["slots"]:
        w = d["walls"][s["wall"]]
        assert w["u"][0] <= s["u"][0] < s["u"][1] <= w["u"][1] and w["v"][0] <= s["v"][0] < s["v"][1] <= w["v"][1], s["id"]
        by.setdefault(s["wall"], []).append(s)
    for wall, items in by.items():
        for i, a in enumerate(items):
            for b in items[i + 1:]:
                inter = a["u"][0] < b["u"][1] and b["u"][0] < a["u"][1] and a["v"][0] < b["v"][1] and b["v"][0] < a["v"][1]
                assert not inter, f"{wall}: {a['id']} overlaps {b['id']}"
    assert {"text_main", "clock", "badge_l", "door"} <= {s["id"] for s in d["slots"]}


def test_wall_slots_never_meet_across_a_corner():
    """Dec 4 (Costco frame 10 read "COSTCOSTCO"): two texts on neighbouring walls, near the same corner, at the same height, read as one word from the hero camera.
    Unfold the corner: distance of a slot from the corner along its wall; two slots at overlapping heights need >= 4 m between them across the corner, else a vertical gap."""
    d = json.loads((ROOT / "toon/src/videos/afterhour/wallslots.json").read_text(encoding="utf-8"))
    W = d["walls"]
    back = [s for s in d["slots"] if s["wall"] == "back"]
    for side in ("left", "right"):
        corner_u = 1 if side == "right" else 0           # the back wall's u axis runs left -> right
        for b in back:
            db = (W["back"]["u"][1] - b["u"][1]) if side == "right" else (b["u"][0] - W["back"]["u"][0])      # gap from the back slot to the corner
            for s in (x for x in d["slots"] if x["wall"] == side):
                ds = s["u"][0] - W[side]["u"][0] - 0     # side u starts at the back corner minus 0: u = z, back wall at u=-7
                ds = s["u"][0] - (-7.0)
                vgap = max(s["v"][0] - b["v"][1], b["v"][0] - s["v"][1])
                both_text = b["id"].startswith("text") and s["id"].startswith("text")      # two NAME texts never meet across a corner, whatever their heights (Costco frame 9)
                if (both_text or vgap <= 0.3) and "screen" not in b["id"] + s["id"] and "door" not in b["id"]:
                    assert db + ds >= 4.0, f"{b['id']} and {s['id']} read as one line across the {side} corner ({db + ds:.1f} m apart)"


def test_act_labels_are_not_hardcoded_to_one_script():
    """process bug (LEGO test): the push_button board said PRE-ORDERS on a bricks-per-second line; labels come from the line's card (ACT_BRAND.label)."""
    src = (ROOT / "toon/src/videos/afterhour/acts/build.ts").read_text(encoding="utf-8")
    assert "PRE-ORDERS" not in src and "DAY ONE" not in src.replace("DAY ONE SALES", "") and "ACT_BRAND.label" in src


def test_kit_acts_are_build_acts():
    from pipeline import room_kits as rk
    for kit, table in rk.KITS.items():
        for word, (_n, _k, act) in table.items():
            assert act in toon.BUILD_USE_ACTS, f"{kit}/{word}: {act} is not a hands-on build act"


def test_lego_micro_routine_script_plans_without_tuning():
    s = json.loads((ROOT / "content/scripts/222-build-lego.json").read_text(encoding="utf-8"))
    assert lint.lint(s)[0] == []
    shots = toon.ah_shots(toon.make_plan(s))
    assert toon.build_idle_errors(shots) == [] and any(x.get("build", {}).get("hq", {}).get("text") == "LEGO" for x in shots)


def _plan_scenes(name):
    s = json.loads((ROOT / f"content/scripts/{name}.json").read_text(encoding="utf-8"))
    return s, toon.make_plan(s)


def test_every_card_is_in_its_own_line_and_the_right_beat():
    """Dec 4 (222 LEGO, cards one line late): a scene with two beats for one sentence shifted every later card. Plan shot k's card is spoken in shot k's own text."""
    for name in ("221-build-rockstar", "222-build-lego"):
        s, p = _plan_scenes(name)
        carded = [x for x in p["scenes"] if x.get("card")]
        assert carded, name
        for x in carded:
            assert lint.card_in_line(x["card"], x["text"]), f"{name}: card {x['card']['text']!r} on the line {x['text']!r}"
        line_at = lambda a: next(x["text"] for x in p["scenes"] if x["a"] <= a < x["a"] + x["n"])
        for sh in toon.ah_shots(p):      # the drawn shots too: a card's frames [a, a+n) are the frames of the sentence that says it
            for c in sh.get("cards") or []:
                if re.search(r"\d", c.get("text", "")):
                    assert lint.card_in_line(c, line_at(sh["a"])), f"{name}: frame {sh['a']}: {c['text']!r} drawn during {line_at(sh['a'])!r}"
        for sc in s["scenes"]:        # and the script's own beats come one per sentence
            assert len(sc["toon"]) == toon_director.scene_sentences(sc)


def test_extra_beats_never_shift_later_scenes():
    s = json.loads((ROOT / "content/scripts/222-build-lego.json").read_text(encoding="utf-8"))
    sc = s["scenes"]
    sc[4]["toon"] = sc[4]["toon"] + [{"place": "buildroom", "act": "push_button", "add": [{"name": "k_fac_robot_arm_a", "at": "p5"}]}]   # a writer slip: two beats, one sentence
    got = toon_director.align_toon(s)
    assert len(got) == sum(toon_director.scene_sentences(x) for x in sc)
    assert [g.get("card", {}).get("text") for g in got if g.get("card")] == ["1949", "1958", "1968", "1,140", "120", "10"]
    errs = lint.lint_build(s)
    assert any("toon directions for 1 spoken" in e for e in errs)             # and the lint tells the writer


def test_line_noun_needs_its_piece():
    """Dec 4 (222: a carpenter shown typing code at a desk): a line naming a carpenter / robot / coaster needs that piece on screen, or lint fails."""
    s = json.loads((ROOT / "content/scripts/222-build-lego.json").read_text(encoding="utf-8"))
    beat = s["scenes"][1]["toon"][0]
    assert beat["add"][0]["name"] == "workbench" and beat["act"] == "sand_wood" and lint.lint_build(s) == []
    beat["add"] = [{"name": "desk", "at": "p1"}]; beat["act"] = "type_code"
    assert any("carpenter" in e for e in lint.lint_build(s))
    assert toon.piece_act({"name": "workbench"}) == "sand_wood"


def test_machine_and_headcount_lines_need_their_picture():
    """Dec 4 (222: a machine line at a grey desk, 120 designers in front of a cabinet): a machine line needs the moulding machine, a head-count line needs the people walking in."""
    from pipeline import room_kits
    assert room_kits.line_noun_errors("A machine starts making bricks.", [{"name": "k_fac_machine"}], "push_button")
    assert not room_kits.line_noun_errors("A machine starts making bricks.", [{"name": "mould_machine"}], "mould_bricks")
    assert room_kits.line_noun_errors("About 120 designers work here.", [{"name": "desk"}], "high_five")
    assert not room_kits.line_noun_errors("About 120 designers work here.", [{"name": "desk"}], "staff_in")
    assert room_kits.resolve("machine", "factory")["act"] == "mould_bricks" and room_kits.resolve("designers", "store")["act"] == "staff_in"
    for a in ("mould_bricks", "staff_in", "sand_wood"):
        assert a in toon.BUILD_USE_ACTS and a in lint.BUILD_HANDS_ON


def test_costco_micro_routine_script_lints_and_plans_without_tuning():
    s = json.loads((ROOT / "content/scripts/225-build-costco.json").read_text(encoding="utf-8"))
    assert lint.lint(s)[0] == []
    p = toon.make_plan(s)
    for x in p["scenes"]:
        if x.get("card"):
            assert lint.card_in_line(x["card"], x["text"])
    assert toon.build_idle_errors(toon.ah_shots(p)) == []


def test_no_act_in_more_than_two_lines_of_one_script():
    """Dec 4 (Costco: hand_disc in 5 of 9 shots): the planner varies the acts, whatever the kit returned."""
    for name in ("221-build-rockstar", "222-build-lego", "225-build-costco"):
        s = json.loads((ROOT / f"content/scripts/{name}.json").read_text(encoding="utf-8"))
        shots = toon.ah_shots(toon.make_plan(s))
        runs = []                                # a line's cuts keep ONE act: count the runs of one act (a lower bound on lines)
        for x in shots:
            if x.get("build") and (not runs or runs[-1] != x["act"]["kind"]):
                runs.append(x["act"]["kind"])
        lines = dict(enumerate(runs))
        count = {}
        for a in lines.values():
            count[a] = count.get(a, 0) + 1
        assert all(n <= 2 for a, n in count.items() if a not in toon.BUILD_NOUN_ACTS), (name, count)
        assert all(x["chars"][0]["look"].get("flat") for x in shots)           # brand outfits are unlit
        assert (shots[0].get("act") or {}).get("kind") == "open_door" and not shots[0].get("build")   # Dec 4: he opens the door and walks in (no box carried down the street)


# ---- Dec 3 Costco round: hq KIND drives geometry; food nouns need a real piece + a bite act ----
def test_hq_kind_comes_from_the_brand_words():
    from pipeline import brand_hq
    base = {"name": "X", "colors": ["#112233", "#ffcc00"], "wall_text": "X", "centerpiece": "star"}
    assert brand_hq.kind_of({**base, "hq": "huge open warehouse hall with tall pallet racks"}) == "warehouse"
    assert brand_hq.kind_of({**base, "hq": "a noisy factory floor"}) == "factory"
    assert brand_hq.kind_of({**base, "hq": "bright corner shop"}) == "store"
    assert brand_hq.kind_of({**base, "hq": "glass office tower"}) == "office"
    hq = brand_hq.hq_for({"brand": {**base, "hq": "open warehouse"}})
    assert hq["kind"] == "warehouse" and hq["key"].endswith("w")


def test_every_hq_kind_has_its_own_geometry_in_hq_ts():
    import pathlib
    src = pathlib.Path("toon/src/videos/afterhour/hq.ts").read_text(encoding="utf-8")
    sets = pathlib.Path("toon/src/videos/afterhour/sets.ts").read_text(encoding="utf-8")
    for kind in ("warehouse", "factory", "store", "studio"):
        assert f'k === "{kind}"' in src, f"hq.ts kindDecor has no geometry for kind {kind!r}"
    for part in ("rackBay", "flatbed", "trusses", "concreteTex"):
        assert part in src, part
    assert "BIGHALL" in sets and "H = BIGHALL ? 9" in sets   # a warehouse / factory hall is taller than the office


def test_food_noun_needs_a_real_piece_and_a_bite():
    from pipeline import room_kits
    bad = room_kits.line_noun_errors("The famous hot dog costs just $1.50.", [{"name": "kitchencounter"}], "hand_disc")
    assert bad and "hot_dog" in bad[0] and "eat_bite" in bad[0]
    assert room_kits.line_noun_errors("The famous hot dog costs just $1.50.", [{"name": "hot_dog"}], "eat_bite") == []
    wrong_act = room_kits.line_noun_errors("The hot dog is cheap.", [{"name": "hot_dog"}], "hand_disc")
    assert wrong_act and "eat_bite" in wrong_act[0]
    missing = room_kits.line_noun_errors("You also sell sushi.", [{"name": "hot_dog"}], "eat_bite")
    assert missing and "'sushi'" in missing[0] and "build it" in missing[0]     # no library part: the message lists the part to build
    assert room_kits.resolve("hot dog", "store")["act"] == "eat_bite"


def test_food_library_matches_food_ts_and_the_act_is_registered_everywhere():
    import pathlib, re
    from pipeline import room_kits, ah_actions, lint, toon
    ts = pathlib.Path("toon/src/videos/afterhour/food.ts").read_text(encoding="utf-8")
    foods = re.findall(r'"([a-z_]+)"', re.search(r"FOODS = \[(.*?)\]", ts, re.S).group(1))
    assert foods == room_kits.FOOD_PARTS
    for kind in foods:
        assert f'kind === "{kind}"' in ts or kind == "chicken", f"food.ts has no model for {kind}"
    assert "eat_bite" in ah_actions.BUILD_ACTS and "eat_bite" in lint.BUILD_HANDS_ON and "eat_bite" in toon.BUILD_USE_ACTS and "eat_bite" in toon.BUILD_NOUN_ACTS
    bt = pathlib.Path("toon/src/videos/afterhour/acts/build.ts").read_text(encoding="utf-8")
    assert re.search(r"BUILD: Record<string, ActDef> = \{[^}]*eat_bite", bt)
    assert toon.piece_act({"name": "hot_dog"}) == "eat_bite"


def test_costco_hot_dog_line_shows_a_hot_dog_he_bites():
    import json
    from pipeline import toon, lint
    s = json.load(open("content/scripts/225-build-costco.json", encoding="utf8"))
    assert lint.lint_build(s) == []
    sh = toon.ah_shots(toon.make_plan(s))
    dog = [x for x in sh if any(p["name"] == "hot_dog" for p in (x.get("build") or {}).get("pieces", []))]
    assert dog and any((x.get("act") or {}).get("kind") == "eat_bite" for x in dog)


# ---- Dec 4 (LEGO r23 review): every shot shows what the line says ----
def test_naming_lines_need_a_name_sign_not_the_map():
    from pipeline import room_kits
    s = "In 1934, you name it Lego, from the Danish words leg godt, meaning play well."
    bad = room_kits.line_noun_errors(s, [{"name": "k_fac_screen_hanging_wide"}], "point_map")
    assert bad and "name_sign" in bad[0] + room_kits.resolve("name sign", "factory")["name"]
    assert room_kits.line_noun_errors(s, [{"name": "name_sign", "text": "LEG GODT = PLAY WELL"}], "hang_sign") == []


def test_point_map_only_for_lines_about_places():
    sc = lambda sent, act: {"format": "build", "brand": json.loads((ROOT / "content/scripts/225-build-costco.json").read_text(encoding="utf-8"))["brand"],
                            "scenes": [{"narration": "You're Costco: x. Then.", "toon": [{"place": "street", "act": "open_door"}, {"place": "buildroom", "act": "carry_box", "add": [{"name": "wood_box_large", "at": "p1"}]}]},
                                       {"narration": sent, "toon": [{"place": "buildroom", "act": act, "add": [{"name": "chart", "at": "wall1"}]}]}]}
    assert any("point_map" in e for e in lint.lint_build(sc("In 1993, you merge with Price Club.", "point_map")))
    assert not any("point_map" in e for e in lint.lint_build(sc("In 1983, you open your first warehouse in Seattle.", "point_map")))
    assert "point_map" not in toon.BUILD_VARIETY


def test_every_spoken_figure_has_its_card():
    assert lint.card_figure_errors("Today you make about 36 billion bricks a year.", {"text": "1,140", "sub": "BRICKS PER SEC"})
    assert not lint.card_figure_errors("Today you make about 36 billion bricks a year.", {"text": "36 BILLION", "sub": "A YEAR"})
    assert lint.card_figure_errors("There are ten Legoland parks.", None) and not lint.card_figure_errors("There are ten Legoland parks.", {"text": "10"})
    assert not lint.card_figure_errors("You are brave.", None)


def test_park_lines_get_park_models():
    from pipeline import room_kits
    bad = room_kits.line_noun_errors("There are ten Legoland parks.", [{"name": "k_shop_cash_register_self"}], "cash_cart")
    assert bad and "theme_park" in bad[0] or "theme park" in bad[0]
    assert room_kits.line_noun_errors("There are ten parks.", [{"name": "theme_park"}], "place_model") == []
    assert toon.piece_act({"name": "theme_park"}) == "place_model" and toon.piece_act({"name": "name_sign"}) == "hang_sign"


def test_sign_and_park_acts_registered_everywhere():
    import pathlib, re
    from pipeline import ah_actions
    bt = pathlib.Path(ROOT / "toon/src/videos/afterhour/acts/build.ts").read_text(encoding="utf-8")
    for a in ("hang_sign", "place_model"):
        assert a in ah_actions.BUILD_ACTS and a in lint.BUILD_HANDS_ON and a in toon.BUILD_USE_ACTS and a in toon.BUILD_NOUN_ACTS
        assert re.search(r"BUILD: Record<string, ActDef> = \{[^}]*" + a, bt)
    br = pathlib.Path(ROOT / "toon/src/videos/afterhour/buildroom.ts").read_text(encoding="utf-8")
    assert "theme_park" in br and "name_sign" in br


def test_warehouse_hall_is_grey_with_a_brand_band_and_looks_down_an_aisle():
    import pathlib
    hq = pathlib.Path(ROOT / "toon/src/videos/afterhour/hq.ts").read_text(encoding="utf-8")
    assert "H - 6.1" in hq and "banners hanging" in hq and "painted aisle lines" in hq
    s = json.loads((ROOT / "content/scripts/225-build-costco.json").read_text(encoding="utf-8"))
    sh = toon.ah_shots(toon.make_plan(s))
    aisle = [x for x in sh if x.get("build") and (x.get("alt") or {}).get("dy") == -0.35 and abs(x["alt"]["yaw"]) >= 0.5]
    assert len(aisle) >= 2


# ---- Dec 4 (Costco r4 review): numbers are shown by what they count; no figure on screen that the line did not say ----
def test_counted_numbers_show_what_they_count():
    assert lint.count_kind_errors("About 81 million paid members shop with you.", "push_button")
    assert not lint.count_kind_errors("About 81 million paid members shop with you.", "staff_in")
    assert lint.count_kind_errors("Today you run more than 900 warehouses worldwide.", "push_button") and not lint.count_kind_errors("Today you run more than 900 warehouses.", "place_model")
    assert lint.count_kind_errors("You sell about 303 billion dollars a year.", "watch_counter") and not lint.count_kind_errors("You sell about 303 billion dollars a year.", "cash_cart")
    assert not lint.count_kind_errors("In 1983, you open your first warehouse in Seattle.", "hand_disc")      # a year is not a count


def test_board_acts_at_most_once_per_script_and_costco_has_none():
    s = json.loads((ROOT / "content/scripts/225-build-costco.json").read_text(encoding="utf-8"))
    assert lint.lint_build(s) == []
    acts = [t.get("act") for sc in s["scenes"] for t in sc["toon"]]
    assert acts.count("push_button") + acts.count("watch_counter") <= 1
    for sc in s["scenes"][2:4]:
        sc["toon"][0]["act"] = "watch_counter"
    assert any("at most once" in e for e in lint.lint_build(s))


def test_lint_v1_is_refused_on_new_scripts():
    s = json.loads((ROOT / "content/scripts/225-build-costco.json").read_text(encoding="utf-8"))
    s["lint_v1"] = True
    assert any("lint_v1" in e for e in lint.lint_build(s))


def test_no_act_shows_a_figure_the_line_did_not_say():
    """every text drawn on an act prop is a label from the card / brand (ACT_BRAND), never a literal number or a count-up through other numbers; act screens are probe-checked (popup)"""
    import re
    src = (ROOT / "toon/src/videos/afterhour/acts/build.ts").read_text(encoding="utf-8")
    for m in re.finditer(r"ftext\([^;]*", src):
        assert not re.search(r'"[^"]*\d[^"]*"', m.group(0)), "a literal figure on an act screen: " + m.group(0)[:80]
    assert "draw(target, t >= TD)" in src and "Math.pow(cl(t / TD), 1.6)" not in src
    assert "face.userData.popup = true" in src      # the counter screen is in the probe's text-on-screen check


def test_standing_acts_do_not_fake_motion():
    src = (ROOT / "toon/src/videos/afterhour/acts/build.ts").read_text(encoding="utf-8")
    assert "AMB" not in src and "Math.sin(t * 6.5)" not in src


def test_cafe_brand_must_say_its_core_product():
    import copy, glob, json
    from pipeline import lint
    d = json.load(open(glob.glob("content/scripts/226-*.json")[0], encoding="utf-8"))
    for sc in d["scenes"]:
        sc["narration"] = sc["narration"].replace(", a cold coffee drink", "").replace("Frappuccino", "new drink")
    assert any("core product" in e for e in lint.core_product_errors(d))      # Starbucks that never says coffee fails
    d2 = copy.deepcopy(d)
    d2["scenes"][1]["narration"] += " You serve coffee."
    assert lint.core_product_errors(d2) == []
    d3 = copy.deepcopy(d); d3["brand"]["hq"] = "open hall"; d3["brand"]["badge"] = "gear"; d3["brand"]["name"] = "Acme"
    assert lint.core_product_errors(d3) == []                                  # not a food brand


def test_repeated_shot_is_varied_by_the_planner():
    a = {"a": 0, "view": "ms", "alt": {"k": 1.0, "yaw": 0.2}, "act": {"kind": "eat_bite", "zoom": 0.6}, "build": {"pieces": [{"name": "burrito"}]}}
    b = {**a, "a": 40}
    assert toon.repeated_shot_errors([a, b])
    assert toon.vary_repeated_shots([a, dict(b)]) >= 1
    b2 = dict(b); toon.vary_repeated_shots([a, b2]); assert not toon.repeated_shot_errors([a, b2])
    import glob, json
    for f in ("226", "228", "229"):
        sc = json.load(open(glob.glob(f"content/scripts/{f}-*.json")[0], encoding="utf-8"))
        assert toon.repeated_shot_errors(toon.ah_shots(toon.make_plan(sc))) == [], f


def test_card_label_words_come_from_the_line_or_its_facts():
    from pipeline import lint
    line = "In 1987, you open your first store outside the United States, in Vancouver."
    assert lint.card_label_errors(line, {"text": "1987", "sub": "FIRST STORE ABROAD"}, "")        # "abroad" was a template guess
    assert not lint.card_label_errors(line, {"text": "1987", "sub": "VANCOUVER"}, "")
    assert not lint.card_label_errors("Today you run 4,000 restaurants.", {"text": "4,000", "sub": "RESTAURANTS"}, "")
    assert lint.lint_build({"format": "build", "scenes": [], "id": "1"}) is not None


def test_every_product_noun_needs_a_piece_he_shows_and_the_library_matches_products_ts():
    import pathlib, re
    from pipeline import room_kits
    ts = pathlib.Path("toon/src/videos/afterhour/products.ts").read_text(encoding="utf-8")
    ts2 = pathlib.Path("toon/src/videos/afterhour/products2.ts").read_text(encoding="utf-8")      # (Dec 12: car / phone / shoe live in products2.ts so products.ts + the insert_fit hash stay put)
    parts = re.findall(r'"(prod_[a-z]+)"', re.search(r"PRODUCTS = \[(.*?)\]", ts, re.S).group(1)) + re.findall(r'"(prod_[a-z]+)"', re.search(r"PRODUCTS2 = \[(.*?)\]", ts2, re.S).group(1))
    assert parts == room_kits.PRODUCT_PARTS
    line = "In 1989, you release the Game Boy."
    assert room_kits.line_noun_errors(line, [], "point_map", strict=True)                      # nothing shown: error names the piece
    assert not room_kits.line_noun_errors(line, [{"name": "prod_handheld", "at": "p1"}], "show_product", strict=True)
    assert any("no 'sushi' piece" in e for e in room_kits.line_noun_errors("You sell sushi.", [], "type_code", strict=True))   # a missing part is named
    assert not room_kits.line_noun_errors(line, [], "point_map", strict=False)                  # old scripts keep their lint


def test_centerpiece_must_be_the_product_or_none_in_new_scripts():
    from pipeline import lint
    s = {"id": "230", "brand": {"centerpiece": "star", "product": "console"}}
    assert lint.centerpiece_errors(s)
    s["brand"]["centerpiece"] = "product"; assert lint.centerpiece_errors(s) == []
    s["brand"]["product"] = "spaceship"; assert lint.centerpiece_errors(s)
    s["brand"]["centerpiece"] = "none"; assert lint.centerpiece_errors(s) == []
    assert lint.centerpiece_errors({"id": "222", "brand": {"centerpiece": "bricks"}}) == []


def test_no_carry_box_in_the_street_or_as_a_default():
    from pipeline import toon
    assert toon.piece_act(None) != "carry_box" and toon.piece_act({"name": "unknown_thing"}) != "carry_box"
    assert "carry_box" not in toon.BUILD_VARIETY
