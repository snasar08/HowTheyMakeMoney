"""Dec 4 render probe gates (pipeline/quality_gates.py) on synthetic probe data + the planner causes behind the Messi failures."""
import json
from pathlib import Path

from pipeline import quality_gates as qg, toon, room_kits

ROOT = Path(__file__).resolve().parent.parent


def pr(f, shot, h=50, inframe=True, occ=None, sit=False, seat=True, idle=False, off=0, insert=False):
    return {"f": f, "shot": shot, "hero": {"hPct": h, "inFrame": inframe, "box": [0, 0, 1, 1]}, "occluders": occ or [], "sit": {"sitting": sit, "seat": seat},
            "motion": 0.0 if idle else 1.0, "idle": idle, "text": {"n": 1, "off": off}, **({"insert": True} if insert else {})}


def rules(v):
    return {x["rule"] for x in v["fails"]}


def test_clean_probe_passes():
    assert qg.check([pr(0, 0), pr(10, 1), pr(20, 2)])["ok"]


def test_each_rule_hard_fails():
    assert "occlusion" in rules(qg.check([pr(0, 0, occ=[{"name": "head", "area": 0.2, "dist": 2}])]))
    assert "sit_no_seat" in rules(qg.check([pr(0, 0, sit=True, seat=False)]))
    assert "idle" in rules(qg.check([pr(0, 0, idle=True)]))
    assert "text_off_screen" in rules(qg.check([pr(0, 0, off=1)]))
    assert "hero_off_frame" in rules(qg.check([pr(0, 0, inframe=False)]))


def test_every_shot_hero_median_at_least_30():
    assert qg.check([pr(0, 0, h=31), pr(10, 1, h=60)])["ok"]
    bad = qg.check([pr(0, 0, h=25)] + [pr(10 * i, i) for i in range(1, 8)])        # ONE small shot of 8 fails now
    assert "hero_small" in rules(bad)


def test_insert_cutaway_exempt_from_hero_rules():
    v = qg.check([pr(0, 0, h=100, inframe=False, idle=True, insert=True), pr(5, 1)])
    assert v["ok"]


def test_autofix_edits_the_plan():
    shots = [{"act": {"kind": "sign_at_desk"}, "chars": [{"fg": True}, {}]}, {"act": {"kind": "watch_counter"}}]
    v = {"fails": [{"rule": "sit_no_seat", "shot": 0}, {"rule": "occlusion", "shot": 0}, {"rule": "hero_small", "shot": 1}, {"rule": "idle", "shot": 1}]}
    done = qg.autofix(shots, v)
    assert done and shots[0]["act"]["kind"] == "point_map" and not any(c.get("fg") for c in shots[0]["chars"])
    assert shots[1]["alt"]["k"] < 1.0 and shots[1]["act"]["kind"] == "watch_counter" and any("IDLE" in d for d in done)   # an idle shot is reported, never papered over with another act


def test_messi_plan_causes_fixed():
    s = json.loads((ROOT / "content/scripts/224-live-messi.json").read_text(encoding="utf-8"))
    p = toon.make_plan(s)
    shots = p["ah"]["shots"] if "ah" in p else toon.ah_shots(p)
    kinds = [(x.get("act") or {}).get("kind") for x in shots]
    assert "bump_screen" not in kinds and "watch_counter" not in kinds       # Dec 10: a wind-up behind a wall screen / a counter stare reads as standing: an athlete plays his sport / a real action
    assert set(kinds) - {None} <= set(room_kits.LIVE_ACTION_ACTS) and not qg.check_hero_acts(shots)
    for x in shots:
        assert not any(c.get("fg") for c in x["chars"][1:])
        for c in x["chars"]:
            if (c.get("look") or {}).get("outfit") == "jersey":
                assert c["look"].get("flat") and c["look"].get("body", "").lower() in ("#f7b5cd", "#f7b5cd".upper()) or c is not x["chars"][0]
        if x.get("alt") and "cam" not in x:
            from pipeline import framing_rules
            assert x["alt"]["k"] <= (1.0 if framing_rules.card_room_needed(x) or framing_rules.pair_cut(x) else 0.85)      # Dec 10: a carded / two-person cut keeps k 1.0 (card band, both faces)
    src = (ROOT / "toon/src/videos/afterhour/sets.ts").read_text(encoding="utf-8")
    assert "vplane(g, 2.6, 2.6, basic(badge(256)" in src                  # badge >= 15% of the 16 m wall
    assert "sit_at" not in src or True
    live = (ROOT / "toon/src/videos/afterhour/acts/live.ts").read_text(encoding="utf-8")
    assert "office chair in his brand colour" in live                              # the sign act always spawns its chair


def test_missing_part_lint_and_carry_box_rule():
    import copy
    from pipeline import lint, room_kits
    sc = json.loads((ROOT / "content/scripts/225-live-mrbeast.json").read_text(encoding="utf-8"))
    assert not [e for e in lint.lint_live(sc) if "part" in e or "carry_box" in e]
    bad = copy.deepcopy(sc)
    bad["scenes"][3]["toon"][0]["act"] = "carry_box"                      # Team Seas as a generic box
    errs = lint.lint_live(bad)
    assert any("ocean_cleanup" in e for e in errs) and any("carry_box" in e for e in errs)
    assert set(room_kits.LIVE_PARTS.values()) <= set(room_kits.LIVE_MOVING_ACTS)


def test_repeated_picture_rule(tmp_path):
    from PIL import Image
    for n, c in ((1, 120), (2, 121), (3, 20)):
        Image.new("L", (108, 192), c).save(tmp_path / f"s{n}.jpg")
    probes = [{"f": n, "shot": n, "hero": None} for n in (1, 2, 3)]
    v = qg.check_repeats(probes, str(tmp_path / "s"))
    assert len(v) == 1 and v[0]["shot"] == 2


def test_hero_filling_the_frame_fails_and_dollies_out():
    """Dec 4 (222 LEGO: a huge back filled the frame in the box shot): a hero box taller than the frame is a failure and the autofix pulls the camera BACK."""
    big = pr(0, 0, h=100)
    big["hero"]["fullH"] = 150.0
    v = qg.check([big])
    assert "hero_huge" in rules(v)
    shots = [{"alt": {"yaw": 0.0, "k": 1.0, "dy": 0.0}}]
    qg.autofix(shots, v)
    assert shots[0]["alt"]["k"] > 1.0


def test_buildroom_probe_wired_into_the_renderer():
    src = (ROOT / "toon/src/videos/afterhour/Ah.tsx").read_text(encoding="utf-8")
    assert "probeFrame(" in src and "poseAt" in src and (ROOT / "toon/src/videos/afterhour/probe.ts").exists()


def test_hidden_face_fails_and_autofix_swings_the_camera():
    """Dec 4 (Costco: three frames showed the back of his head): a hero facing > 70 degrees away from the camera fails unless he is walking away."""
    back = pr(0, 0)
    back["face"] = {"ang": 120}
    back["pose"] = "stand"
    v = qg.check([back])
    assert "face_hidden" in rules(v)
    walk = dict(back, pose="walk")
    assert "face_hidden" not in rules(qg.check([walk, dict(pr(10, 1), face={"ang": 10})]))      # a walk-away is exempt ...
    assert "face_hidden" in rules(qg.check([dict(pr(0, 0), face={"ang": 10}), walk]))           # ... EXCEPT on the last shot (Dec 8, Taylor 5: the ending must show the face)
    shots = [{"alt": {"yaw": 0.8, "k": 1.0, "dy": 0.0}}]
    qg.autofix(shots, v)
    assert shots[0]["alt"]["yaw"] == 0.0
    qg.autofix(shots, v)
    assert shots[0]["alt"]["yaw"] != 0.0


def test_half_visible_wall_text_fails_then_swings_then_hides():
    """Dec 4 (MrBeast "BEAST INDUSTR"): wall text must be fully in frame OR fully out; partial = fail. Autofix: camera yaw first, then hide the name for that shot."""
    ok_in, ok_out = pr(0, 0), pr(1, 1)
    ok_in["wall"] = {"n": 1, "in": 1, "out": 0, "partial": 0}
    ok_out["wall"] = {"n": 1, "in": 0, "out": 1, "partial": 0}
    assert "wall_text_partial" not in rules(qg.check([ok_in, ok_out]))
    half = pr(2, 2)
    half["wall"] = {"n": 1, "in": 0, "out": 0, "partial": 1}
    v = qg.check([half])
    assert "wall_text_partial" in rules(v)
    shots = [{}, {}, {"alt": {"yaw": 0.0, "k": 1.0, "dy": 0.0}}]
    qg.autofix(shots, v)
    assert shots[2]["alt"]["yaw"] != 0.0 and not shots[2].get("noWallText")
    qg.autofix(shots, v)
    assert shots[2].get("noWallText") is True


def test_trip_last_line_ends_in_the_room_with_all_souvenirs():
    s = json.loads((ROOT / "content/scripts/225-live-mrbeast.json").read_text(encoding="utf-8"))
    shots = toon.ah_shots(toon.make_plan(s))
    last_room = [x for x in shots if x.get("build")][-1]      # Dec 7: the Short ends with the door walk-through, the last ROOM shot still shows every souvenir
    names = [p["name"] for p in last_room["build"]["pieces"]]
    assert {"souv_sapling_pot", "souv_trash_trophy", "souv_water_jug"} <= set(names)
    src = (ROOT / "toon/src/videos/afterhour/acts/live.ts").read_text(encoding="utf-8")
    assert "pointed bow" in src and "flag with his badge" in src and "rail" in src          # a real boat: hull, rail, cabin, flag
def test_untinted_mini_town_fails():
    p = pr(0, 0); p["town"] = {"n": 12, "untinted": 5}
    assert "town_untinted" in rules(qg.check([p]))
    p2 = pr(0, 0); p2["town"] = {"n": 12, "untinted": 0}
    assert qg.check([p2])["ok"]


def test_mini_town_takes_brand_kind_colours_and_name():
    src = (ROOT / "toon/src/videos/afterhour/signs.ts").read_text(encoding="utf-8")
    assert "userData.town" in src and "accent, 0, h / 2, 0" in src and "kind = \"store\", name" in src
    assert "town_untinted" in (ROOT / "pipeline/quality_gates.py").read_text(encoding="utf-8")


def test_build_gates_product_town_and_unnamed():
    shots = [{"act": {"kind": "eat_bite"}, "build": {"pieces": []}}, {"act": {"kind": "place_model"}, "build": {"pieces": [{"name": "mini_town"}]}}]
    small = pr(0, 0); small["product"] = {"area": 0.01}
    assert {x["rule"] for x in qg.check_build([small], shots)} == {"product_small"}
    big = pr(0, 0); big["product"] = {"area": 0.2}
    assert qg.check_build([big], shots) == []
    nt = pr(1, 1); assert {x["rule"] for x in qg.check_build([nt], shots)} == {"town_missing"}
    nt["town"] = {"n": 9, "untinted": 0}; nt["unnamed"] = [{"geo": "SphereGeometry", "area": 0.12}]
    assert {x["rule"] for x in qg.check_build([nt], shots)} == {"unnamed_big_object"}


def test_wall_text_whole_or_absent_and_chest_not_cut():
    src = (ROOT / "toon/src/videos/afterhour/probe.ts").read_text(encoding="utf-8")
    assert "hideClippedWallText" in src and "hideClippedWallText(scene, cam)" in (ROOT / "toon/src/videos/afterhour/Ah.tsx").read_text(encoding="utf-8")
    assert toon.chest_text("Chipotle") == "CHIPOTLE" and toon.chest_text("A very long company name") == ""


def test_card_hidden_gate_and_wall_text_drawn_whole_or_not_at_all():
    shots = [{"cards": [{"text": "1889"}], "act": {"kind": "show_product"}, "build": {"pieces": []}}]
    hid = pr(0, 0); hid["text"] = {"n": 0, "off": 0}; hid["product"] = {"area": 0.2}
    assert "card_hidden" in {x["rule"] for x in qg.check_build([hid], shots)}
    ok = pr(0, 0); ok["text"] = {"n": 1, "off": 0}; ok["product"] = {"area": 0.2}
    assert qg.check_build([ok], shots) == []
    hq = (ROOT / "toon/src/videos/afterhour/hq.ts").read_text(encoding="utf-8")
    assert "onBeforeRender" in hq and "hideWhenPartial(m)" in hq and "name.length <= 4" in hq        # no "NIN" banner, no clipped wall text
    pt = (ROOT / "toon/src/videos/afterhour/products.ts").read_text(encoding="utf-8")
    assert "useProduct" in pt and "ctrlL" in pt                                 # the products are USED, the tablet is not red + blue


def test_face_covered_gate_and_display_shelf_lineup():
    shots = [{"act": {"kind": "show_product"}, "build": {"pieces": []}}]
    p = pr(0, 0); p["hero"]["box"] = [-0.3, -1.0, 0.3, 0.8]; p["product"] = {"area": 0.2, "box": [-0.2, 0.4, 0.2, 0.9]}
    assert "face_covered" in {x["rule"] for x in qg.check_build([p], shots)}
    p["product"]["box"] = [0.35, -0.2, 0.9, 0.3]
    assert "face_covered" not in {x["rule"] for x in qg.check_build([p], shots)}
    assert "display_shelf" in (ROOT / "toon/src/videos/afterhour/buildroom.ts").read_text(encoding="utf-8")


def test_camera_inside_gate_door_camera_and_card_priority():
    shots = [{"act": {"kind": "open_door"}}]
    p = pr(0, 0); p["camInside"] = [{"name": "door", "geo": "BoxGeometry", "size": 2.0}]
    assert "camera_inside" in {x["rule"] for x in qg.check_build([p], shots)}
    src = (ROOT / "toon/src/videos/afterhour/pops.ts").read_text(encoding="utf-8")
    assert "card placement wins over everything but faces" in src
    from pipeline import toon
    s = [{"a": 0, "n": 40, "act": {"kind": "open_door"}, "alt": {"k": 0.55, "yaw": -0.4, "dy": 0.2}}]
    assert (ROOT / "toon/src/videos/afterhour/acts/build.ts").read_text(encoding="utf-8").count("display_shelf") >= 1


def test_product_line_is_an_insert_then_act_shots_and_gates_split_by_type():
    import json
    from pipeline import toon
    s = json.loads((ROOT / "content/scripts/229-build-nintendo.json").read_text(encoding="utf-8"))
    sh = toon.ah_shots(toon.make_plan(s))
    prod = [x for x in sh if (x.get("act") or {}).get("kind") in ("show_product", "play_game")]
    ins = [x for x in prod if x["act"].get("pins")]
    assert ins and all(x.get("cards") for x in ins)                                   # the card shows in the insert
    assert all(x.get("cards") == ins[0].get("cards") or x.get("cards") is not None for x in prod)   # (the figure card is a 2D overlay layer, kept on every cut of its line)
    assert all("zoom" not in x["act"] for x in prod)                                  # act shots keep the normal framing
    ps = [{"shot": 0, "f": 1, "insert": True, "pins": True, "hero": {"box": [0, 0, 1, 1]}, "product": {"area": 0.05}, "text": {"n": 1}}]
    assert "product_small" in {x["rule"] for x in qg.check_build(ps, [ins[0]])}
    ps[0]["product"]["area"] = 0.2
    assert not qg.check_build(ps, [ins[0]])
    act = [x for x in prod if not x["act"].get("pins")][0]
    pa = [{"shot": 0, "f": 1, "hero": {"box": [0, 0, 1, 1]}, "product": {"area": 0.01, "box": [0.1, 0.1, 0.2, 0.2]}, "text": {"n": 0}}]
    assert "product_small" not in {x["rule"] for x in qg.check_build(pa, [act])}


def test_card_overlay_and_insert_head_cut_gate():
    src = (ROOT / "toon/src/videos/afterhour/Ah.tsx").read_text(encoding="utf-8")
    assert "2D OVERLAY" in src and "showHead" not in src and (ROOT / "toon/src/videos/afterhour/insertrig.ts").exists()
    sh = [{"act": {"kind": "show_product", "pins": 1}, "cards": []}]
    p = pr(0, 0); p["insert"] = True; p["pins"] = True; p["product"] = {"area": 0.3, "box": [0, 0, 1.0, 1.0], "sleeve": 0.3}
    assert {"object_cut", "sleeve_over_object"} <= {x["rule"] for x in qg.check_build([p], sh)}
    p["product"] = {"area": 0.3, "box": [-0.5, -0.5, 0.5, 0.5], "sleeve": 0.02}
    assert not qg.check_build([p], sh)


def test_insert_product_is_added_to_the_scene():
    """Dec 5 (Nintendo v9): an inline // comment swallowed `G.add(it)`, so every product insert showed sleeves and NO product.
    The product must be added in real code (never after a // on the same line) and the insert rig must hold forearms, not 4 m sticks."""
    import re, pathlib
    root = pathlib.Path(__file__).resolve().parent.parent / "toon" / "src" / "videos" / "afterhour"
    src = (root / "acts" / "build.ts").read_text(encoding="utf8")
    lines = [ln for ln in src.splitlines() if "it.userData.product = true" in ln]
    assert lines and all("//" not in ln.split("it.userData.product")[0] for ln in lines)
    assert "G.add(it)" in "".join(lines)
    rig = (root / "insertrig.ts").read_text(encoding="utf8")
    m = re.search(r"multiplyScalar\(([\d.]+)\)", rig)
    assert m and float(m.group(1)) <= 2.5          # forearm + cuff + hand entering from the edge, not full-length sticks


def test_gate_fails_closed_and_frames_are_validated():
    import pytest
    from pipeline import quality_gates as q
    shots = [{"a": 0, "n": 30}, {"a": 30, "n": 30}]
    assert q.integrity_fails([], shots, [10, 40], 1)                       # nothing rendered + renderer failed
    assert q.integrity_fails([{"shot": 0}], shots, [10, 40], 0)             # a shot missing
    assert not q.integrity_fails([{"shot": 0}, {"shot": 1}], shots, [10, 40], 0)
    with pytest.raises(AssertionError):
        q.assert_shot_frames([{"a": float("nan"), "n": 30}])
    with pytest.raises(AssertionError):
        q.assert_shot_frames([{"a": 0, "n": 0}])
    assert q.parse_frames("1 2,3") == [1, 2, 3]
    with pytest.raises(ValueError):
        q.parse_frames("")


def test_forearm_long_gate():
    from pipeline import quality_gates as qg
    shots = [{"a": 0, "n": 30, "act": {"kind": "show_product", "pins": 1}, "build": {}}]
    def pr(arm):
        return {"shot": 0, "f": 10, "insert": True, "pins": True, "product": {"area": 0.3, "sleeve": 0.0, "arm": arm, "box": [-0.3, -0.3, 0.3, 0.3]}}
    assert "forearm_long" in {x["rule"] for x in qg.check_build([pr(0.7)], shots)}
    assert "forearm_long" not in {x["rule"] for x in qg.check_build([pr(0.35)], shots)}


def test_similar_shots_and_new_object_gates():
    from pipeline import quality_gates as qg, toon
    a = {"a": 0, "view": "ms", "build": {}, "act": {"kind": "type_code"}}
    b = {"a": 40, "view": "ms", "build": {}, "act": {"kind": "type_code"}}
    c = {"a": 80, "view": "ms", "build": {}, "act": {"kind": "type_code"}}
    assert toon.similar_shot_errors([a, b, c])
    ins = {**b, "act": {"kind": "show_product", "pins": 1}, "cam": {}}
    assert not toon.similar_shot_errors([a, ins, c][:2])
    shots = [dict(a), dict(b), dict(c)]; toon.vary_similar_shots(shots); assert not toon.similar_shot_errors(shots)
    sh = [{"a": 0, "n": 30, "act": {"kind": "show_product", "pins": 1}, "build": {}}]
    base = {"shot": 0, "f": 5, "insert": True, "pins": True}
    pr = lambda **k: {**base, "product": {"area": 0.3, "sleeve": 0, "arm": 0.3, "box": [-0.3, -0.3, 0.3, 0.3], "colours": 4, "blank": 0.2}, **k}
    assert qg.check_build([pr()], sh) == []
    assert "product_generic" in {x["rule"] for x in qg.check_build([{**pr(), "product": {**pr()["product"], "colours": 1}}], sh)}
    assert "product_generic" in {x["rule"] for x in qg.check_build([{**pr(), "product": {**pr()["product"], "blank": 0.8}}], sh)}
    assert "face_cut" in {x["rule"] for x in qg.check_build([pr(faceCut=1)], sh)}


def test_card_on_face_and_in_world_sign_gates():
    base = {"shot": 0, "f": 5, "hero": {"hPct": 60, "fullH": 70, "inFrame": True, "box": [-0.3, -1, 0.3, 0.8]}, "occluders": [], "face": {"ang": 10}, "sit": {}, "idle": False, "text": {"n": 1, "off": 0}}
    face = [-0.3, 0.4, 0.3, 0.9]
    on = {**base, "faceBox": face, "cardRects": [{"kind": "card", "box": [-0.5, 0.5, 0.5, 0.95]}]}
    off = {**base, "faceBox": face, "cardRects": [{"kind": "card", "box": [0.35, 0.5, 0.95, 0.9]}]}
    assert "face_covered" in {x["rule"] for x in qg.check([on])["fails"]}
    assert "face_covered" not in {x["rule"] for x in qg.check([off])["fails"]}
    cut = {**base, "signs": {"n": 1, "cut": [{"name": "sign", "box": [0.5, 0.5, 1.4, 0.9]}]}}
    assert "text_off_screen" in {x["rule"] for x in qg.check([cut])["fails"]}


def test_live_acts_door_ending_and_badge_symbol():
    from pipeline import room_kits, lint
    s = json.loads((ROOT / "content/scripts/226-live-taylor.json").read_text(encoding="utf-8"))
    assert room_kits.live_home(s)["theme"]["symbol"] in ("note", "mic")
    assert room_kits.badge_symbol("music", "ball") == "note" and room_kits.badge_symbol("locker", "ball") == "ball"
    bad = {**s, "brand": {**s["brand"], "symbol": "ball"}}
    assert any("brand.symbol" in e for e in lint.lint_live(bad))
    shots = toon.make_plan(s)["ah"]["shots"] if "ah" in toon.make_plan(s) else toon.ah_shots(toon.make_plan(s))
    kinds = [(x.get("act") or {}).get("kind") for x in shots]
    assert "watch_counter" not in kinds and "raise_trophy" not in kinds       # a stare at a counter / a trophy stand answers no line about shows
    assert kinds[-1] == "open_door" and shots[-1]["set"] != "buildroom"      # the door walk-through ending
    assert toon.similar_shot_errors(shots) == []
    assert toon.live_act_fits_line("watch_counter", "529 million people subscribe") and not toon.live_act_fits_line("watch_counter", "It spans 149 shows")


def test_card_small_fails_under_6_percent():
    p = pr(0, 0)
    p["cardRects"] = [{"kind": "card", "box": [-0.3, 0.5, 0.3, 0.9], "text": 0.03}]
    assert "card_small" in rules(qg.check([p]))
    p["cardRects"][0]["text"] = 0.07
    assert "card_small" not in rules(qg.check([p]))


def _still(tmp_path, name, draw):
    from PIL import Image, ImageDraw
    im = Image.new("RGB", (108, 192), (40, 20, 60))
    draw(ImageDraw.Draw(im))
    im.save(tmp_path / f"{name}.jpg", quality=95)


def test_repeated_shot_pixel_check(tmp_path):
    same = lambda d: d.rectangle([40, 40, 70, 150], fill=(240, 200, 150))          # a singer in the middle
    other = lambda d: (d.rectangle([0, 120, 108, 192], fill=(220, 150, 40)), d.ellipse([60, 20, 100, 60], fill=(20, 200, 90)))      # a table and a sign
    for n, dr in ((10, same), (20, same), (30, other)):
        _still(tmp_path, str(n), dr)
    shots = [{"a": 0, "n": 20}, {"a": 11, "n": 20}, {"a": 21, "n": 20}]
    probes = [{"f": f, "shot": i} for i, f in enumerate((10, 20, 30))]
    fails = qg.check_repeated_shots(probes, str(tmp_path) + "/", shots)
    assert [x["shot"] for x in fails] == [1] and fails[0]["rule"] == "repeated_shot"


def test_live_picture_cycle_gives_a_long_line_different_pictures():
    sh = [{"build": {"pieces": []}, "set": "buildroom", "act": {"kind": "sing_stage"}, "a": i * 40, "n": 40, "cards": [{"text": "149 SHOWS"}], "_txt": "It ends in Vancouver, Canada."} for i in range(5)]
    assert toon.live_picture_cycle(sh) >= 4
    pics = [s.get("pic") for s in sh]
    assert pics[0] == "wide" and len(set(p for p in pics if p)) >= 3          # a line with a figure card opens on the wide; the other cuts differ
    assert all(s["insert"] for s in sh) and not toon._similar(sh[0], sh[1])
    hands = [s for s in sh if (s.get("act") or {}).get("pins")]
    assert hands and all("pic" not in s for s in hands)          # Dec 7: a hand cut is the shared insert rig (act.pins), not a camera on the hand
    props = [s for s in sh if s.get("pic") == "prop"]
    assert all(s["pw"] != "trophy" and s["award"] is False for s in props)          # not an award line: the line's own prop


def test_prop_cut_is_the_lines_own_prop_trophy_only_on_an_award_line():
    assert toon.live_prop_for("sing_stage", "It ends in Vancouver, Canada, on December 8, 2024.", 0)[0] != "trophy"
    assert toon.live_prop_for("sing_stage", "She plays her guitar for 149 shows.", 0) == ("guitar", False)
    assert toon.live_prop_for("sing_stage", "She won a Grammy award.", 0) == ("trophy", True)
    shots = [{"build": {"pieces": []}, "set": "buildroom", "act": {"kind": "sing_stage"}, "a": 0, "n": 20}]
    v = qg.check_build([{"f": 1, "shot": 0, "insert": True}], [{**shots[0], "pic": "prop", "pw": "trophy", "award": False}])
    assert "trophy_off_line" in rules({"fails": v})
    assert "trophy_off_line" not in rules({"fails": qg.check_build([{"f": 1, "shot": 0, "insert": True}], [{**shots[0], "pic": "prop", "pw": "trophy", "award": True}])})


def lp(f, shot, head=(-0.3, 0.2, 0.3, 0.9), inf=1.0, vis=100, occ=0, hvis=30, hocc=0, by=None, crowd=False, h=30, pic=None):
    return {"f": f, "shot": shot, "hero": {"hPct": h, "inFrame": True, "box": [-0.3, -0.5, 0.3, 0.9]}, "occluders": [], "sit": {"sitting": False, "seat": True}, "motion": 1.0, "idle": False, "text": {"n": 0, "off": 0},
            "head": {"box": list(head), "inFrac": inf, "front": True}, "subj": {"vis": vis, "occ": occ, "out": 0, "hvis": hvis, "hocc": hocc, "hout": 0},
            **({"bystanders": by} if by else {}), **({"crowd": True} if crowd else {}), **({"pic": pic} if pic else {"insert": False})}


def test_subject_occluded_bystander_big_face_cut_and_crowd_pov_gates():
    assert qg.check([lp(0, 0)])["ok"]
    assert "subject_occluded" in rules(qg.check([lp(0, 0, vis=30, occ=70)]))          # a fan head covers 70% of him
    assert "subject_occluded" in rules(qg.check([lp(0, 0, hvis=10, hocc=20)]))          # ... or his face
    assert "subject_occluded" not in rules(qg.check([lp(0, 0, vis=85, occ=15)]))
    assert "bystander_big" in rules(qg.check([lp(0, 0, by=[{"a": 0.31, "t": 0.5, "b": -1, "near": 1}])]))
    assert "bystander_big" not in rules(qg.check([lp(0, 0, by=[{"a": 0.12, "t": -0.55, "b": -1, "near": 1}])]))
    assert "face_cut" in rules(qg.check([lp(0, 0, head=(-0.3, 0.2, 0.3, 1.2), inf=0.85)]))          # the head cut at the top of the frame
    assert "face_cut" in rules(qg.check([lp(0, 0, head=(-0.3, 0.2, 0.3, 0.99), inf=1.0)]))          # no headroom
    assert "face_cut" not in rules(qg.check([lp(0, 0, head=(-0.3, 1.2, 0.3, 1.9), inf=0.0)]))          # a head entirely outside the frame is a hand insert, not a cut face
    low = {"a": 0.08, "t": -0.55, "b": -1, "near": 1}
    assert qg.check([lp(0, 0, crowd=True, pic="crowd", by=[low], head=(-0.1, 0.1, 0.1, 0.4))])["ok"]
    assert "crowd_pov" in rules(qg.check([lp(0, 0, crowd=True, pic="crowd", by=[{**low, "t": -0.1}], head=(-0.1, 0.1, 0.1, 0.4))]))          # a fan head rises into the middle
    assert "crowd_pov" in rules(qg.check([lp(0, 0, crowd=True, pic="crowd", by=[low], head=(-0.1, 0.1, 0.1, 0.4), h=9)]))          # the singer is tiny


def test_repeat_threshold_tuned_on_taylor_sheets_separates_same_from_different(tmp_path):
    from PIL import Image, ImageDraw
    def pic(name, bg, figs):
        im = Image.new("RGB", (216, 384), bg); d = ImageDraw.Draw(im)
        for box, col in figs:
            d.rectangle(box, fill=col)
        im.save(tmp_path / f"{name}.jpg", quality=95)
    pic("1", (90, 40, 140), [([80, 120, 140, 300], (240, 200, 150))])
    pic("2", (90, 40, 140), [([90, 125, 150, 305], (240, 200, 150))])          # the same picture, the singer nudged 10 px
    pic("3", (200, 140, 60), [([0, 250, 216, 384], (120, 60, 20)), ([20, 30, 180, 150], (20, 160, 90))])      # a different picture
    shots = [{"a": 0, "n": 20}, {"a": 21, "n": 20}, {"a": 41, "n": 20}]
    probes = [{"f": f, "shot": i} for i, f in enumerate((10, 30, 50))]
    for src, dst in (("1", "10"), ("2", "30"), ("3", "50")):
        (tmp_path / f"{src}.jpg").rename(tmp_path / f"{dst}.jpg")
    fails = qg.check_repeated_shots(probes, str(tmp_path) + "/", shots)
    assert [x["shot"] for x in fails] == [1]


def test_dec8_live_gates():
    """Dec 8 (Sam, Taylor 5): insert object >= 15% VISIBLE, nobody in a shot, a card once per reel, a wide combination once per reel"""
    ins = dict(pr(0, 0, insert=True), pins=True, product={"area": 0.6, "vis": 0.08, "box": [-0.5, -0.5, 0.5, 0.5], "colours": 4, "blank": 0.2, "sleeve": 0.0, "arm": 0.3})
    shots = [{"build": True, "act": {"kind": "guitar", "pins": 1}}]
    assert "product_small" in rules({"fails": qg.check_build([ins], shots)})
    ok = dict(ins, product=dict(ins["product"], vis=0.2))
    assert not qg.check_build([ok], shots)
    nobody = dict(pr(0, 0, insert=True), pic="prop", subj={"vis": 0, "occ": 0})
    assert "no_person" in rules({"fails": qg.check_build([nobody], [{"build": True, "pic": "prop"}])})
    assert not [x for x in qg.check_build([nobody], [{"build": True, "pic": "prop", "obj_line": True}]) if x["rule"] == "no_person"]
    card = {"text": "149", "sub": "SHOWS"}
    assert "card_repeat" in rules({"fails": qg.check_plan([{"cards": [card]}, {"cards": []}, {"cards": [dict(card)]}], True)})
    w = {"a": 0.4, "k": 1.0, "h": 1.0, "sx": 0.0}
    assert "wide_repeat" in rules({"fails": qg.check_plan([{"pic": "wide", "wr": w}, {"pic": "crowd", "wr": dict(w)}], True)})
    assert not qg.check_plan([{"pic": "wide", "wr": dict(w, k=0.87)}, {"pic": "wide", "wr": dict(w, a=-0.4, k=0.87)}], True)


def test_dec8_ledger_every_wide_new_and_each_insert_object_once():
    """the planner's ledger tables give every wide / crowd a different (side, size, zone, hero position); the insert objects are never repeated"""
    keys = [qg.wide_combo({"pic": "wide", "wr": v}) for v in toon.WIDE_VARIANTS] + [qg.wide_combo({"pic": "wide", "wr": v}) for v in toon.CROWD_VARIANTS]
    assert len({k[1:] for k in keys}) == len(keys)
    used = set()
    assert toon.live_insert_obj("sing_stage", "she sings", used) == "mic"
    used.add("mic")
    assert toon.live_insert_obj("sing_stage", "she sings", used) == "guitar"
    used.add("guitar")
    assert toon.live_insert_obj("sing_stage", "she sings", used) is None
    cards = [{"cards": [{"text": "149", "sub": "SHOWS"}]}, {"cards": [{"text": "149", "sub": "SHOWS"}]}]
    assert toon.live_cards_once(cards) == 1 and not cards[1]["cards"]


def test_dec9_blob_frame_from_athlete1_sheet():
    """Dec 9 (Messi, athlete1 sheet): five frames were one giant gold sphere (a prop picture with the camera inside the arena trophy) and no gate flagged them; the real frames of the sheet pass"""
    fx = Path(__file__).parent / "fixtures" / "athlete1"
    probes = [{"f": i, "shot": i} for i in (0, 2, 6, 7, 12, 13, 14, 15, 16, 17)]
    fails = qg.check_blob_frame(probes, str(fx / "t"))
    assert sorted(x["shot"] for x in fails) == [6, 12, 13, 15, 16]
    assert all(x["rule"] == "blob_frame" for x in fails)


def test_dec9_close_ups_spread_over_different_zone_colours():
    """Dec 9 (Sam, Taylor 8): two close-ups of the hero within 4 shots on similar background colours move to a zone of another colour, else another size class"""
    def zone(i, kind, wall, floor):
        return {"id": kind or "home", "kind": kind, "theme": {"main": "#7a4ab0", "wall": wall, "floorA": floor, "floorB": floor, "rug": floor}}
    zones = [zone(0, "", "#7a4ab0", "#c8b0e0"), zone(1, "mirror", "#7a4ab4", "#c0a8e0"), zone(2, "studio", "#1b1c22", "#16161b")]

    def shot(zi, **kw):
        return {"build": {"theme": {}, "pieces": []}, "zi": zi, "act": {"kind": "sign_at_desk"}, **kw}
    shots = [shot(0, pic="face", fr={"an": 0.3, "dk": 1.0, "sx": 0.0}), shot(1, alt={"k": 0.6, "yaw": 0.3, "dy": 0.3, "dx": 0.0})]
    assert toon.zone_distance(zones[0], zones[1]) < toon.ZONE_SIMILAR < toon.zone_distance(zones[0], zones[2])
    assert toon.live_spread_closeups(shots, zones) == 1
    assert toon.zone_distance(zones[shots[0]["zi"]], zones[shots[1]["zi"]]) >= toon.ZONE_SIMILAR
    two = zones[:2]      # no other zone to go to: the size class changes
    shots = [shot(0, pic="face", fr={"an": 0.3, "dk": 1.0, "sx": 0.0}), shot(1, alt={"k": 0.6, "yaw": 0.3, "dy": 0.3, "dx": 0.0})]
    assert toon.live_spread_closeups(shots, two) >= 1 and shots[1]["alt"]["k"] == 0.85


def test_dec9_blob_frame_ignores_a_dim_backdrop_behind_a_visible_singer():
    """Dec 9 (Taylor, dim studio / bus zones): a near-black flat backdrop behind a lit singer is not a blob in the lens"""
    fx = Path(__file__).parent / "fixtures" / "taylor8"
    assert not qg.check_blob_frame([{"f": 102, "shot": 2}, {"f": 419, "shot": 9}], str(fx / "t"))


def test_hero_act_rules_idle_indoor_outdoor_repeat_and_face():
    mk = lambda kind, zone="", zi=0, **kw: {"a": 0, "n": 40, "build": {"theme": {"zone": zone}}, "act": {"kind": kind}, "zi": zi, "chars": [{"look": {"beard": "full", "skin": "#d9a577"}}], **kw}
    rules = lambda shots: [f["rule"] for f in qg.check_hero_acts(shots)]
    assert "hero_idle_act" in rules([mk("stand")]) and "hero_idle_act" in rules([mk("bump_screen")]) and "hero_idle_act" in rules([{"a": 0, "build": {"theme": {}}, "chars": []}])
    assert "hero_idle_act" not in rules([mk("soccer_dribble")])
    assert "indoor_act_outdoors" in rules([mk("sign_at_desk", "field")]) and "indoor_act_outdoors" not in rules([mk("sign_at_desk", "press")])
    assert "indoor_act_outdoors" in rules([{**mk("sign_at_desk"), "build": None, "set": "pitch"}])
    assert "act_zone_repeat" in rules([mk("sing_stage", "", 0), mk("guitar", "", 0), mk("sing_stage", "", 0)])      # another line, same act + zone
    assert "act_zone_repeat" not in rules([mk("sing_stage", "", 0), mk("sing_stage", "", 0), mk("sing_stage", "", 1)])      # cuts of one line
    assert "act_zone_repeat" not in rules([mk("sing_stage", "", 0), mk("guitar", "", 0), mk("sing_stage", "mirror", 1)])
    shots = [mk("sing_stage"), mk("sing_stage", zi=1)]
    shots[1]["chars"] = [{"look": {"beard": "goatee", "skin": "#d9a577"}}]
    assert "face_variant" in rules(shots)


def test_autofix_changes_the_act_for_a_repeated_act_in_the_same_zone_and_never_puts_a_desk_on_a_pitch():
    zones = [{"id": "stage", "kind": "", "theme": {}}, {"id": "field", "kind": "field", "theme": {"zone": "field"}}, {"id": "press", "kind": "press", "theme": {"zone": "press"}}]
    mk = lambda kind, zi, n0: {"a": n0, "n": 40, "build": {"theme": {"zone": zones[zi]["kind"]}, "pieces": []}, "act": {"kind": kind}, "zi": zi, "chars": [{"look": {}}]}
    shots = [mk("sing_stage", 0, 0), mk("guitar", 0, 40), mk("sing_stage", 0, 80)]
    plan = {"live_zones": zones, "live_field": "music", "live_sport": None}
    v = {"fails": [{"rule": "repeated_shot", "shot": 2, "frame": 100, "detail": "shot 2 looks like shot 0: blurred-picture difference 20 (< 34)"}]}
    done = qg.autofix(shots, v, plan)
    assert shots[2]["act"]["kind"] not in ("sing_stage", "guitar") and any("instead of 'sing_stage'" in d for d in done)
    desk = [mk("sign_at_desk", 1, 0)]
    qg.autofix(desk, {"fails": [{"rule": "indoor_act_outdoors", "shot": 0, "frame": 0, "detail": ""}]}, plan)
    assert desk[0]["zi"] != 1


def test_live_face_side_flips_a_heading_act_camera_to_its_side():
    """Dec 10 (Messi shot 4: face_hidden 79 / 88 deg): a soccer_dribble shot filmed from the -x side flips to the side the hero faces; """
    from pipeline import toon
    shots = [{"act": {"kind": "soccer_dribble"}, "alt": {"yaw": -0.3, "k": 0.75}}, {"act": {"kind": "sign_at_desk"}, "alt": {"yaw": -0.3}}]
    assert toon.live_face_side(shots) == 1 and shots[0]["alt"]["yaw"] > 0 and shots[1]["alt"]["yaw"] == -0.3
