"""Dec 3 style 2 LIVE IT: "You're <person>": a home room dressed for HIM (script brand block / table / derived) + literal-picture trips, nobody idles."""
import json
from pathlib import Path

from pipeline import lint, room_kits, toon

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = json.loads((ROOT / "content/scripts/222-live-brunson.json").read_text(encoding="utf-8"))


def test_script_lints_clean_and_has_brand_block():
    assert lint.lint_live(SCRIPT) == []
    assert SCRIPT["format"] == "live" and SCRIPT["brand"]["name"] == "KNICKS"
    err, _warn = lint.lint(SCRIPT)
    assert not [e for e in err if "format must be" in e]


def test_lint_flags_idle_line():
    s = json.loads(json.dumps(SCRIPT))
    del s["scenes"][1]["toon"][0]["act"]
    assert any("no act" in e for e in lint.lint_live(s))


def test_plan_home_room_theme_and_trips():
    plan = toon.make_plan(SCRIPT)
    assert plan["live"] and plan["build"] and not plan.get("brand")
    rooms = [s for s in plan["scenes"] if s.get("place") == "buildroom"]
    trips = [s for s in plan["scenes"] if s.get("place") != "buildroom"]
    assert len(rooms) == 4 and {t["place"] for t in trips} == {"court"}       # the deal is signed IN his room; he only leaves for the game
    assert rooms[0]["build"]["theme"]["stripe"] == "#f58426"            # his team colours on the walls
    assert rooms[0]["build"]["pieces"][0]["text"] == "KNICKS 11"          # team + his number as plain text
    assert rooms[0]["build"]["add"] == -1                                # his own props are there from the first shot
    names = [[p["name"] for p in s["build"]["pieces"]] for s in rooms]
    assert "trophy" in names[-1] and "desk" in names[1] and "hoop" in names[-1]      # trophies / props grow with the story
    assert len(names[0]) < len(names[1]) < len(names[-1])
    assert "k_arena_statue" in names[0]                                       # centrepiece / HQ details from the brand block are there from the start


def test_every_shot_acts_and_athlete_plays_his_sport():
    shots = toon.ah_shots(toon.make_plan(SCRIPT))
    assert all(s.get("act") for s in shots), [s["a"] for s in shots if not s.get("act")]
    court = [s for s in shots if s["set"] == "court"]
    assert court and all(s["act"]["kind"] in ("shoot", "dribble", "layup", "dunk", "block") for s in court)
    assert shots[-1]["act"]["kind"] == "open_door"                         # Dec 7: a LIVE Short ends like BUILD: the door walk-through
    room = [s for s in shots if s.get("build")]
    assert all(s["set"] == "buildroom" for s in room)
    for p, q in zip(shots, shots[1:]):
        if p["set"] == "buildroom" and q["set"] == "buildroom" and p["act"]["kind"] == q["act"]["kind"] and "cam" not in q:
            assert (p.get("view"), p.get("alt"), p.get("pic"), p.get("wr"), p.get("fr"), p.get("pw"), p.get("pk")) != (q.get("view"), q.get("alt"), q.get("pic"), q.get("wr"), q.get("fr"), q.get("pw"), q.get("pk"))      # a line's cuts never repeat the picture


def test_two_people_look_different():
    huang = json.loads((ROOT / "content/scripts/185-famous-jensen-huang.json").read_text(encoding="utf-8"))
    a, b = room_kits.live_home(SCRIPT), room_kits.live_home(huang)
    assert b["org"] == "NVIDIA" and b["field"] == "tech" and a["field"] == "locker"
    assert a["theme"]["wall"] != b["theme"]["wall"] and a["theme"]["stripe"] != b["theme"]["stripe"] and a["theme"]["floorA"] != b["theme"]["floorA"]
    assert b["theme"]["stripe"] == "#76b900" and [p["name"] for p in b["base"]] != [p["name"] for p in a["base"]]
    assert room_kits.live_home(SCRIPT) == a                                # deterministic


def test_script_brand_block_wins_over_table():
    s = json.loads(json.dumps(SCRIPT))
    s["brand"] = {"name": "ACME", "colors": ["#112233", "#44ff00"], "props": ["trophy", "gpu"], "wall_text": ["ACME"], "hq": "tech_office"}
    h = room_kits.live_home(s)
    assert h["field"] == "tech" and h["theme"]["stripe"] == "#44ff00" and [p["name"] for p in h["base"]][-2:] == ["trophy", "gpu"]


def test_other_formats_untouched():
    s = json.loads(json.dumps(SCRIPT))
    s["format"] = "famous"
    plan = toon.make_plan(s)
    assert not plan.get("live") and not plan.get("build") and not any(x.get("build") for x in plan["scenes"])


def test_acts_move_and_planner_replaces_stand_or_emote():
    s = json.loads(json.dumps(SCRIPT))
    s["scenes"][3]["toon"][0]["act"] = "arms_wide_big"            # an emote
    assert any("stand / emote" in e for e in lint.lint_live(s))
    shots = toon.ah_shots(toon.make_plan(s))                      # the planner swaps it for the act tied to the newest piece (the draft board)
    assert not any((x.get("act") or {}).get("kind") in ("arms_wide_big", "shrug_small", "jaw_drop_step", "point_up_sign") for x in shots)
    assert {(x.get("act") or {}).get("kind") for x in shots if x.get("build")} <= set(room_kits.LIVE_MOVING_ACTS)
    plan = toon.make_plan(SCRIPT)
    kinds = [x["act"]["kind"] for x in toon.ah_shots(plan) if x.get("build")]
    assert "sign_at_desk" in kinds and "slap_card" in kinds and "raise_trophy" in kinds


def test_act_args_come_from_the_line_and_brand_number():
    shots = toon.ah_shots(toon.make_plan(SCRIPT))
    sign = next(x for x in shots if x["act"]["kind"] == "sign_at_desk")
    slap = next(x for x in shots if x["act"]["kind"] == "slap_card")
    assert sign["act"]["text"] == "$156.5M" and slap["act"]["text"] == "BRUNSON" and slap["act"]["text2"] == "33"
    assert toon.live_figure("Soon the studio has 4,711 people in twelve offices.") == "4,711" and toon.live_figure("It made 3.79 billion dollars.") == "$3.79B"
    assert toon.live_figure("In 2019 it began.") == ""
    s = json.loads(json.dumps(SCRIPT))
    s["hero"]["number"] = 1
    s["brand"]["number"] = "11"
    assert toon.make_plan(s)["hero"]["num"] == "11"               # the number comes from the brand block


def test_locker_kit_and_hero_big_in_room():
    h = room_kits.live_home(SCRIPT)["theme"]
    assert h["kit"] == "locker" and h["team"] == "KNICKS" and h["name"] == "BRUNSON" and h["num"] == "11" and h["main"] == "#1f5fae"
    huang = room_kits.live_home({**SCRIPT, "brand": {"name": "NVIDIA", "colors": ["#111111", "#76b900"], "hq": "tech_office"}})["theme"]
    assert huang["kit"] == "tech" and huang["accent"] == "#76b900"
    shots = toon.ah_shots(toon.make_plan(SCRIPT))
    assert not [x for x in shots if x.get("build") and x.get("view") in ("wide", "wideL", "wideR", "ws", "hi", "top")]
    trip = [x for x in shots if x["set"] == "court"]
    assert len({str(x.get("alt")) for x in trip}) == len(trip)    # the court cuts are different pictures


def test_kit_ledger_rules():
    L = [{"script_id": "222", "brand": "KNICKS", "kit": "locker", "variant": 0}]
    assert room_kits.ledger_check(L) == []
    assert room_kits.pick_variant("locker", "KNICKS", 230, L) == 0                       # the Knicks room stays the Knicks room
    v = room_kits.pick_variant("locker", "SPURS", 223, L)
    assert v != 0                                                                        # a new brand never repeats the last variant
    L2 = room_kits.ledger_record("locker", "SPURS", 223, L)
    assert [e["variant"] for e in L2 if e["script_id"] == "223"] == [v] and room_kits.ledger_record("locker", "SPURS", 223, L2) == L2
    bad = L + [{"script_id": "223", "brand": "SPURS", "kit": "locker", "variant": 0}]
    assert room_kits.ledger_check(bad) and "back to back" in room_kits.ledger_check(bad)[0]       # hard rule
    ok_same_brand = L + [{"script_id": "223", "brand": "KNICKS", "kit": "locker", "variant": 0}]
    assert room_kits.ledger_check(ok_same_brand) == []
    assert room_kits.brand_repeat("locker", "KNICKS", 223, L) == 1 and room_kits.brand_repeat("locker", "SPURS", 223, L) == 0
    other_kit = L + [{"script_id": "223", "brand": "NVIDIA", "kit": "tech", "variant": 0}]
    assert room_kits.ledger_check(other_kit) == []
    # many brands in a row: never the same variant twice consecutively
    led = []
    for i, b in enumerate(["A", "B", "C", "D", "E", "F", "G", "H"]):
        led = room_kits.ledger_record("locker", b, 300 + i, led)
    assert room_kits.ledger_check(led) == [] and len({e["variant"] for e in led}) == room_kits.VARIANTS


def test_variant_changes_geometry_inputs_and_same_brand_changes_camera(tmp_path):
    a = room_kits.live_home({**SCRIPT, "id": "250"}, [])["theme"]["variant"]
    b = room_kits.live_home({**SCRIPT, "id": "250"}, [{"script_id": "249", "brand": "SPURS", "kit": "locker", "variant": a}])["theme"]["variant"]
    assert a != b
    flipped = room_kits.live_home({**SCRIPT, "id": "250"}, [{"script_id": "100", "brand": "KNICKS", "kit": "locker", "variant": 1}])
    assert flipped["theme"]["variant"] == 1 and flipped["base"] != room_kits.live_home({**SCRIPT, "id": "250"}, [{"script_id": "100", "brand": "KNICKS", "kit": "locker", "variant": 0}])["base"]
    assert room_kits.ledger_check() == []                                                # the committed ledger obeys the rule
    s2 = {**SCRIPT, "id": "223"}
    shots0 = toon.ah_shots(toon.make_plan(SCRIPT))
    shots1 = toon.ah_shots(toon.make_plan(s2))                                          # the same brand right after itself (223 follows 222)
    assert toon.make_plan(s2).get("live_rep") == 1
    assert [x.get("view") for x in shots0 if x.get("build")] != [x.get("view") for x in shots1 if x.get("build")]


def test_round3_trophy_celebration_and_whips():
    from pathlib import Path as P
    ts = (ROOT / "toon/src/videos/afterhour/acts/live.ts").read_text(encoding="utf-8")
    assert "raise_trophy" in ts and "LIFTS it beside his head" in ts and "POLISHES it" in ts            # lift overhead, pump, polish, repeat
    assert "trophy_lift" in room_kits.LIVE_ACTION_ACTS and "raise_trophy" in room_kits.LIVE_MOVING_ACTS      # Dec 12 (L32): ONE list: trophy_lift is approved and lifts a trophy (lint accepts it); the celebrate emotes are no hero act
    s = json.loads(json.dumps(SCRIPT))
    for act in ("goal_celebrate", "arms_wide_big"):
        s["scenes"][4]["toon"][0]["act"] = act
        assert any("stand / emote" in e for e in lint.lint_live(s)), act       # a celebrate / cheer without an object interaction fails lint
    ah = (ROOT / "toon/src/videos/afterhour/Ah.tsx").read_text(encoding="utf-8")
    assert "!(p.build && q.build)" in ah                                          # no whip blur between two shots of one room
    shots = toon.ah_shots(toon.make_plan(SCRIPT))
    for p_, q_ in zip(shots, shots[1:]):
        if p_.get("build") and q_.get("build"):
            assert p_["set"] == q_["set"] == "buildroom"                          # (the renderer hard-cuts / glides, never whips, between these)


def test_desk_acts_keep_the_camera_on_the_hands():
    shots = toon.ah_shots(toon.make_plan(SCRIPT))
    for x in shots:
        if (x.get("act") or {}).get("kind") in ("sign_at_desk", "slap_card") and x.get("alt"):
            assert abs(x["alt"]["yaw"]) <= 0.28 + 1e-9                           # never behind his head


def test_variants_are_visible_and_dark_brands_read_black_white():
    src = (ROOT / "toon/src/videos/afterhour/sets.ts").read_text(encoding="utf-8")
    assert "const BW = V % 3" in src and "trophy wall" in src and "foreground bench" in src          # back wall type, ceiling lights, foreground bench
    knicks = room_kits.live_home(SCRIPT, [])
    spurs = room_kits.live_home({**SCRIPT, "id": "223", "brand": {"name": "SPURS", "colors": ["#111111", "#c4ced4"], "hq": "locker_room", "number": "1"}},
                                [{"script_id": "222", "brand": "KNICKS", "kit": "locker", "variant": 0}])
    assert spurs["theme"]["variant"] != knicks["theme"]["variant"]
    w = spurs["theme"]["wall"].lstrip("#")
    r_, g_, b_ = (int(w[i:i + 2], 16) for i in (0, 2, 4))
    assert max(r_, g_, b_) - min(r_, g_, b_) < 24 and spurs["theme"]["floorA"] == "#c9ccd2"       # neutral grey: no olive tint


def test_messi_micro_routine_script_plans_without_hand_tuning():
    s = json.loads((ROOT / "content/scripts/224-live-messi.json").read_text(encoding="utf-8"))
    assert lint.lint_live(s) == [] and room_kits.ledger_check() == []
    plan = toon.make_plan(s)
    assert plan["hero"]["num"] == "10"
    shots = toon.ah_shots(plan)
    assert all(x.get("act") for x in shots) and any(x["set"] == "pitch" for x in shots)
    th = next(x for x in shots if x.get("build"))["build"]["theme"]
    assert th["main"] == "#f7b5cd" and th["accent"] == "#111111" and th["num"] == "10" and th["team"] == "INTER MIAMI"
    assert th["variant"] != room_kits.live_home(SCRIPT)["theme"]["variant"]


def test_place_track_moves_lines_through_zones_and_never_three_in_a_row():
    """Dec 9 (Sam, Taylor 6: the whole reel on one purple stage): his world has zones; each line goes to the zone it talks about; <= 2 non-insert shots in a row per zone; no (side, size, bg, pos) combination twice in a zone"""
    from pipeline import quality_gates as qg
    s = json.loads((ROOT / "content/scripts/226-live-taylor.json").read_text(encoding="utf-8"))
    plan = toon.make_plan(s)
    assert [z["kind"] for z in plan["live_zones"]][:4] == ["", "mirror", "studio", "bus"]      # a singer: stage, backstage mirror room, recording studio, tour bus
    shots = toon.ah_shots(plan)
    room = [x for x in shots if x.get("build")]
    zones = [toon.shot_zone(x) for x in room if not toon.zone_insert(x)]
    assert len(set(zones)) >= 3
    assert all(not (a == b == c) for a, b, c in zip(zones, zones[1:], zones[2:]))
    assert not [f for f in qg.check_plan(shots, True, len(plan["live_zones"])) if f["rule"] in ("zone_run", "zone_track")]
    away = [x for x in room if toon.shot_zone(x)]
    assert away and all(pc.get("skip") for x in away for pc in x["build"]["pieces"] if str(pc["at"]).startswith("wall"))      # his wall banners are not drawn in another zone
    assert all(not x.get("crowd") for x in away if toon.shot_zone(x) not in toon.ZONE_AUDIENCE)      # no stage audience in a dressing room / studio / bus (a press room / field keeps its crowd)
    acted = [x for x in room if (x.get("act") or {}).get("kind") and not x["act"].get("pins") and x["act"]["kind"] != "open_door"]
    assert all(bool(x["act"].get("zoned")) == bool(toon.shot_zone(x)) for x in acted)      # Dec 9: an act away from home brings no stage / floor / audience of its own (renderer drops them), at home it keeps its stage
    combos = {}
    for x in room:
        a = x.get("alt") or {}
        if x.get("pic") or x.get("cam") or (x.get("act") or {}).get("pins") or "yaw" not in a:
            continue
        key = (toon.shot_zone(x), 1 if a["yaw"] >= 0 else -1, a["k"], round(abs(a["yaw"]), 2), a.get("dx"))
        assert key not in combos, f"zone combination used twice: {key}"
        combos[key] = 1


def test_zone_run_gate_fails_a_third_shot_in_one_zone_and_a_reel_that_never_leaves_home():
    from pipeline import quality_gates as qg
    mk = lambda z: {"a": 0, "build": {"theme": {"zone": z}}, "act": {"kind": "sing_stage"}}
    assert any(f["rule"] == "zone_run" for f in qg.check_plan([mk("studio")] * 3, True, 4))
    assert not any(f["rule"] == "zone_run" for f in qg.check_plan([mk("studio"), mk("studio"), mk("bus"), mk("studio"), mk("studio")], True, 4))
    ins = {"a": 0, "build": {"theme": {"zone": "studio"}}, "act": {"kind": "guitar", "pins": 1}}
    assert not any(f["rule"] == "zone_run" for f in qg.check_plan([mk("studio"), ins, mk("studio"), mk("bus")], True, 4))      # an insert has no room behind it
    assert any(f["rule"] == "zone_track" for f in qg.check_plan([mk("")] * 6, True, 4))
    assert qg.check_plan([mk("")] * 6, True, 0) == []      # (a reel without zones in its plan is not judged)


def test_other_fields_get_their_own_zones_and_the_script_can_name_them():
    ath = room_kits.live_zones({"name_sub": "soccer player"}, "locker", {"main": "#f7b5cd", "accent": "#111111", "variant": 1})
    assert [z["kind"] for z in ath][:4] == ["", "field", "gym", "press"]
    mine = room_kits.live_zones({"brand": {"zones": [{"kind": "lab", "id": "garage"}, {"kind": "board", "id": "office"}]}}, "tech", {"main": "#111111", "accent": "#76b900", "variant": 0})
    assert [z["id"] for z in mine][:3] == ["floor", "garage", "office"]
    walls = {z["kind"]: z["theme"].get("wall") for z in ath if z["kind"]}
    assert len(set(walls.values())) == len(walls) and all(z["theme"]["zone"] == z["kind"] and z["theme"]["main"] == "#f7b5cd" for z in ath if z["kind"])
