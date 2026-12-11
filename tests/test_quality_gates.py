"""Dec 4 render probe gates (pipeline/quality_gates.py) on synthetic probe data + the planner causes behind the Messi failures."""
import json
from pathlib import Path

from pipeline import quality_gates as qg, toon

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


def test_every_shot_hero_median_at_least_40():
    assert qg.check([pr(0, 0, h=41), pr(10, 1, h=60)])["ok"]
    bad = qg.check([pr(0, 0, h=35)] + [pr(10 * i, i) for i in range(1, 8)])        # ONE small shot of 8 fails now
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
    assert "face_hidden" not in rules(qg.check([walk]))
    shots = [{"alt": {"yaw": 0.8, "k": 1.0, "dy": 0.0}}]
    qg.autofix(shots, v)
    assert shots[0]["alt"]["yaw"] == 0.0
    qg.autofix(shots, v)
    assert shots[0]["alt"]["yaw"] != 0.0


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
    assert "hideClippedWallText" in src and "hideClippedWallText(scene, cam, !!s.act?.pins, cardRects)" in (ROOT / "toon/src/videos/afterhour/Ah.tsx").read_text(encoding="utf-8")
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
    assert "product_generic" in {x["rule"] for x in qg.check_build([{**pr(), "product": {**pr()["product"], "colours": 2}}], sh)}
    assert "face_cut" in {x["rule"] for x in qg.check_build([pr(faceCut=1)], sh)}


def test_face_cut_autofix_decides_per_shot():
    from pipeline import quality_gates as qg
    shots = [{"a": 0, "n": 30}, {"a": 30, "n": 30}]
    done = qg.autofix(shots, {"fails": [{"rule": "face_cut", "shot": 1, "frame": 40, "detail": "x"}]})
    assert shots[1].get("noBystanders") is True and not shots[0].get("noBystanders") and done


def test_idle_measure_samples_finely_and_is_relative():
    """Dec 7: 10 Hz samples, each hand relative to the pair's midpoint: a still insert and both hands carrying the object together stay idle, real presses / a one-handed stroke pass"""
    import shutil, subprocess, pathlib
    node = shutil.which("node")
    if not node:
        import pytest; pytest.skip("no node")
    f = pathlib.Path(__file__).resolve().parent.parent / "toon" / "src" / "videos" / "afterhour" / "idle.check.ts"
    r = subprocess.run([node, str(f)], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr


def test_repeat_check_flags_the_same_picture_and_the_same_insert(tmp_path):
    from PIL import Image, ImageDraw
    def pic(name, rects):
        im = Image.new("RGB", (180, 320), (200, 200, 200)); d = ImageDraw.Draw(im)
        for r, c in rects: d.rectangle(r, fill=c)
        p = tmp_path / name; im.save(p); return str(p)
    a = pic("a.jpg", [((40, 100, 140, 300), (10, 10, 10))])
    b = pic("b.jpg", [((42, 102, 142, 300), (10, 10, 10))])
    c = pic("c.jpg", [((0, 0, 90, 150), (250, 250, 250)), ((100, 200, 180, 320), (0, 0, 0))])
    from pipeline.repeat_check import repeated_shots
    assert [x["shot"] for x in repeated_shots([(0, a), (1, c), (2, b)])] == [2]
    assert not repeated_shots([(0, a), (1, c)])


def test_face_cut_probe_flags_a_synthetic_head_half_outside_the_frame():
    """Dec 8: faceCutChars on synthetic people: a head half outside the frame fails (and one mostly inside the edge margin), a centred / fully gone / skipped (cast) one does not"""
    import shutil, subprocess, pathlib
    deno = shutil.which("deno")
    if not deno:
        import pytest; pytest.skip("no deno")
    d = pathlib.Path(__file__).resolve().parent.parent / "toon"
    r = subprocess.run([deno, "run", "-A", "--sloppy-imports", "src/videos/afterhour/probe.check.ts"], cwd=d, capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr


def test_room_mediums_take_unused_size_facing_combinations():
    """Dec 8: every room act shot gets a (size class, side, zone, position) combination not used before, the side flips every shot, the size class changes, and no two mediums within 4 shots share size class AND facing (side + zone); doors / inserts are left alone"""
    from pipeline import toon
    shots = [{"build": {"pieces": []}, "act": {"kind": ("show_product", "play_game", "type_code")[i % 3]}} for i in range(14)]
    shots.insert(5, {"build": {"pieces": []}, "act": {"kind": "show_product", "pins": 1}})
    shots.append({"set": "town", "act": {"kind": "door_wave"}})
    assert toon.vary_room_mediums(shots) == 14 and "alt" not in shots[5] and "alt" not in shots[-1]
    ms = [s for s in shots if s.get("alt")]
    combos = [(next(k for k, v in toon.SIZE_CLASSES.items() if v["fr"] == s["alt"]["fr"] and v.get("camY") == s["alt"].get("camY")), 1 if s["alt"]["yaw"] > 0 else -1, abs(s["alt"]["yaw"]), s["alt"]["dx"]) for s in ms]
    assert len(set(combos)) == 14
    for i, c in enumerate(combos):
        assert c[1] != combos[i - 1][1] or i == 0                      # the side flips every shot
        assert not any(c[:3] == q[:3] for q in combos[max(0, i - 4):i])        # same size class AND facing never within 4 shots
    assert len({c[0] for c in combos[:4]}) >= 3                         # the size class varies (full / medium / close / low angle)
    assert toon.shot_look(ms[0])[1] != toon.shot_look(ms[1])[1] or toon.shot_look(ms[0])[0] != toon.shot_look(ms[1])[0]



def test_same_street_door_three_times_is_caught_and_the_opening_cuts_inside():
    """Dec 8 (Nintendo tt50 frames 1-3, real stills in tests/fixtures/tt50): the whole-frame luma SSIM (0.45) scored them 0.04-0.34 and MISSED the same door three times; the palette check catches shots 1 and 2.
    The planner keeps ONE outside door shot and cuts the rest of the opening line inside."""
    from pipeline.repeat_check import repeated_sets, repeated_shots
    from pipeline import toon
    fx = ROOT / "tests" / "fixtures" / "tt50"
    pics = [str(fx / f"door{i}.jpg") for i in (1, 2, 3)]
    assert not repeated_shots([(i, p) for i, p in enumerate(pics)]), "the old luma SSIM check is blind to these"
    assert [x["shot"] for x in repeated_sets([(i, p, None) for i, p in enumerate(pics)])] == [1, 2]
    door = lambda a, n: {"a": a, "n": n, "set": "town", "act": {"kind": "open_door"}, "chars": [{}]}
    room = {"a": 121, "n": 48, "set": "buildroom", "act": {"kind": "type_code"}, "build": {"pieces": [{"name": "desk"}]}, "chars": [{}], "_k": 1, "hit": True}
    shots = [door(0, 42), door(42, 48), door(90, 31), room]
    assert toon.limit_opening_door(shots) == 2
    assert [s.get("set") for s in shots[:2]] == ["town", "buildroom"] and sum(1 for s in shots if (s.get("act") or {}).get("kind") == "open_door") == 1
    assert shots[1]["a"] == 42 and sum(s["n"] for s in shots[1:-1]) == 79 and all(s["a"] + s["n"] == t["a"] for s, t in zip(shots, shots[1:]))


def _hp(f, shot, cx=0.0, cy=0.4, r=0.1, ang=45, hidden=0.0, by=None, insert=False):
    p = {"f": f, "shot": shot, "hero": {"hPct": 55, "inFrame": True, "box": [-0.5, -0.5, 0.5, 0.5]}, "face": {"ang": ang}, "head": {"cx": cx, "cy": cy, "r": r}, "headHidden": hidden}
    if by:
        p["headBy"] = by
    if insert:
        p["insert"] = True
    return p


def test_same_framing_faces_lens_back_only_and_covered_face_gates():
    """Dec 8: head box within 10% (position AND size) of any of the previous 3 non-insert shots = same_framing; more than half facing the lens = faces_lens; a shot / the ending seen only from behind = back_only; a head behind a door / prop = face_covered"""
    base = [_hp(10 * i, i, cx=0.5 * (-1) ** i, cy=0.3 + 0.1 * i, r=0.08 + 0.03 * i) for i in range(5)]
    assert qg.check_framing(base) == []
    twin = base[:3] + [_hp(30, 3, cx=base[1]["head"]["cx"] + 0.1, cy=base[1]["head"]["cy"] - 0.1, r=base[1]["head"]["r"] * 1.05)]
    assert [x["rule"] for x in qg.check_framing(twin)] == ["same_framing"]       # 0.1 NDC = 5% of the frame: the same picture as shot 1
    far = base[:3] + [_hp(30, 3, cx=base[1]["head"]["cx"] + 0.1, cy=base[1]["head"]["cy"] - 0.1, r=base[1]["head"]["r"] * 1.5)]
    assert qg.check_framing(far) == []                                         # another size = another picture
    assert "same_framing" not in {x["rule"] for x in qg.check_framing([base[0], _hp(5, 1, insert=True, cx=base[0]["head"]["cx"], cy=base[0]["head"]["cy"], r=base[0]["head"]["r"]), base[2]])}
    lens = [_hp(10 * i, i, cx=0.4 * (-1) ** i, cy=0.2 + 0.15 * i, r=0.07 + 0.02 * i, ang=10 if i < 3 else 45) for i in range(4)]
    assert [x["shot"] for x in qg.check_framing(lens) if x["rule"] == "faces_lens"] == [0]      # 3 of 4 face the lens: the excess one (> half) fails
    assert "back_only" in {x["rule"] for x in qg.check_framing([_hp(0, 0, ang=120), _hp(40, 1, cx=0.5, ang=45)])}
    assert "back_only" in {x["rule"] for x in qg.check_framing([_hp(0, 0, ang=40), _hp(40, 1, cx=0.5, ang=45), _hp(80, 2, cx=-0.5, cy=0.7, r=0.2, ang=40), _hp(100, 2, cx=-0.5, cy=0.7, r=0.2, ang=170)])}      # the ENDING ends on his back
    cov = qg.check_framing([_hp(0, 0, hidden=0.6, by="door_leaf")])
    assert [x["rule"] for x in cov] == ["face_covered"] and "door_leaf" in cov[0]["detail"]


def test_insert_product_gate_uses_visible_pixels_not_the_mesh_box_and_autofix_comes_in():
    """Dec 8 (Nintendo tt50 inserts: the probe said 0.29 of the frame for a small cartridge): the size rule reads the mask-pass VISIBLE product area (hands in front do not count, nor the AABB of hidden / white-on-white parts); a low-contrast product is unreadable"""
    shots = [{"build": {"pieces": []}, "act": {"kind": "show_product", "pins": 1}}]
    pr_ = {"f": 5, "shot": 0, "pins": True, "insert": False, "hero": {"hPct": 0, "box": [None] * 4}, "text": {"n": 0, "off": 0}, "product": {"colours": 4, "area": 0.29, "box": [-0.4, -0.5, 0.7, 0.4], "vis": 0.04, "vbox": [-0.2, 0.1, 0.25, 0.5], "contrast": 0.3, "hands": 0.1}}
    v = qg.check_build([pr_], shots)
    assert {"product_small", "product_unreadable"} <= {x["rule"] for x in v}
    ok = dict(pr_, product=dict(pr_["product"], vis=0.2, contrast=0.9))
    assert not [x for x in qg.check_build([ok], shots) if x["rule"] in ("product_small", "product_unreadable")]
    verdict = {"fails": v}
    done = qg.autofix(shots, verdict)
    assert shots[0]["act"]["pinsK"] < 1.0 and shots[0]["act"]["pinsTop"] == "pale" and done


TT51 = ROOT / "tests" / "fixtures" / "tt51"      # Nintendo tt51 frames (108x192) + their probe rows: 228 / 272 = tiles 5 / 6, 942 / 960 = tiles 21 / 22


def _tt51():
    return [p for p in json.loads((TT51 / "probes.json").read_text())]


def test_tt51_ending_sampled_twice_is_the_same_picture():
    """Dec 9: tiles 21 / 22 of tt51 are ONE ending shot at 0.33 and 0.9 of its length, the same picture; the cross-shot gate never compared a shot with itself."""
    probes = [p for p in _tt51() if p["f"] in (942, 960)]
    shots = [{} for _ in range(21)]
    fails = qg.check_repeat(probes, str(TT51 / "n"), shots)
    assert any(x["rule"] == "repeated_shot" and x["shot"] == 20 and "twice" in x["detail"] for x in fails)
    assert qg.check_repeat(probes[:1], str(TT51 / "n"), shots) == []      # one sample = nothing to compare


def test_tt51_same_card_room_medium_is_same_zone():
    """Dec 9: tiles 5 / 6: the same card room behind him, the same size, the same facing (his head sits at the left vs the right, which same_framing alone calls different)."""
    probes = [p for p in _tt51() if p["f"] in (228, 272)]
    shots = [{} for _ in range(6)]
    assert qg.check_framing(probes) == []                       # position differs: the old gate passed it
    fails = qg.check_zone(probes, str(TT51 / "n"), shots)
    assert [(x["rule"], x["shot"]) for x in fails] == [("same_zone", 5)]
    far = [probes[0], {**probes[1], "head": {**probes[1]["head"], "r": probes[1]["head"]["r"] * 1.6}}]
    assert qg.check_zone(far, str(TT51 / "n"), shots) == []     # another size class = another picture


def test_card_text_must_equal_the_script_value_at_the_sample_frame():
    shots = [{"cards": [{"text": "1889"}]}]
    ok = [{"f": 5, "shot": 0, "cardText": [{"shown": "1889", "want": "1889"}]}]
    bad = [{"f": 5, "shot": 0, "cardText": [{"shown": "1876", "want": "1889"}]}]
    assert qg.check_cards(ok, shots) == [] and [x["rule"] for x in qg.check_cards(bad, shots)] == ["card_text"]


def test_gate_frames_sample_after_the_count_up_settles():
    shots = [{"a": 0, "n": 40, "set": "town"}, {"a": 40, "n": 30, "set": "buildroom", "cards": [{"text": "870M+"}]}, {"a": 70, "n": 60, "set": "street", "cards": [{"text": "$27B"}]}]
    fr = qg.gate_frames(shots)
    assert fr[0] == 13 and fr[1] >= 40 + int((0.08 + 0.3) * 30) and fr[2] >= 70 + int((0.08 + 1.0) * 30)      # past the count-up of each card
    assert fr[1] < 40 + 30 and fr[-1] == int(70 + 60 * 0.9) and fr[2] < 70 + 60


def test_unitless_values_never_count_up():
    src = (ROOT / "toon" / "src" / "videos" / "afterhour" / "editfx.ts").read_text(encoding="utf-8")
    assert 'm[1] === "" && m[4].trim() === "" && !m[3]) return null' in src


def test_quick_mode_gives_the_same_verdict_on_the_tt50_repeat(tmp_path, monkeypatch):
    """Dec 9 QG_QUICK: half-size stills + one frame per shot must still fail tt50 frames 1-3 (the same street door three times) with the SAME rule + shots; thresholds untouched."""
    from PIL import Image
    fx = ROOT / "tests" / "fixtures" / "tt50"
    shots = [{"a": i * 10, "n": 10, "set": "town", "act": {"kind": "open_door"}} for i in range(3)]      # shot i = frames 10i..10i+9; the still of shot i sits at 10i+4 and 10i+6

    def verdict(prefix_dir, scale, quick):
        prefix_dir.mkdir()
        probes = []
        for i in range(3):
            src = Image.open(fx / f"door{i + 1}.jpg").convert("RGB")
            for f in (10 * i + 4, 10 * i + 6):
                src.resize((max(1, int(src.width * scale)), max(1, int(src.height * scale)))).save(prefix_dir / f"g_{f}.jpg")
                probes.append({"f": f, "shot": i, "hero": None})
        if quick:
            keep = set(qg.quick_frames([p["f"] for p in probes], shots))
            probes = [p for p in probes if p["f"] in keep]
            assert len(probes) == 6 and {p["shot"] for p in probes} == {0, 1, 2}      # a 2-frame set is kept whole
        v = qg.check_repeat(probes, str(prefix_dir / "g_"), shots)
        return sorted((x["rule"], x["shot"]) for x in v)

    full = verdict(tmp_path / "full", 1.0, False)
    quick = verdict(tmp_path / "quick", 0.5, True)
    assert full == [("repeated_shot", 1), ("repeated_shot", 2)]
    assert quick == full


def test_quick_mode_switch_and_frames(monkeypatch):
    monkeypatch.delenv("QG_QUICK", raising=False)
    assert not qg.quick_on()
    monkeypatch.setenv("QG_QUICK", "1")
    assert qg.quick_on()
    shots = [{"a": 0, "n": 10}, {"a": 10, "n": 10}]
    assert qg.quick_frames([2, 6, 12, 16], shots) == [2, 6, 12, 16]      # the 2-frame gate set is kept whole
    assert qg.quick_frames([1, 3, 5, 7, 9, 12], shots) == [1, 5, 12]      # more than 2: the earliest + the frame the repeat check judges (ps[len // 2])


def _nintendo_plan():
    import json
    from pipeline import toon
    s = json.loads((ROOT / "content/scripts/229-build-nintendo.json").read_text(encoding="utf-8"))
    return toon.ah_shots(toon.make_plan(s))


def _planned_probes(shots):
    from pipeline import framing
    out = []
    for i, s in enumerate(shots):
        h = framing.shot_head(s)
        if h is not None:
            out.append({"shot": i, "f": s["a"], "hero": {"box": [0, 0, 1, 1]}, "head": {"cx": h[0], "cy": h[1], "r": h[2]}, "face": {"ang": 60}})
    return out


def test_planner_gives_the_nintendo_script_no_same_framing_pairs_before_any_render():
    """Dec 9 (Nintendo tt52: same_framing on shots 4 / 5 / 9 / 12 / 14, the autofix never converged): the PLANNER computes every shot's head box from the camera + hero placement and the gate's own check_framing finds no pair"""
    shots = _nintendo_plan()
    probes = _planned_probes(shots)
    assert len(probes) >= 12
    assert not [x for x in qg.check_framing(probes) if x["rule"] == "same_framing"]
    room = [s for s in shots if s.get("slots")]
    assert room and all(s["slots"][0] == s["alt"] and s["slot"] == 0 and len(s["slots"]) >= 1 for s in room)      # every room shot keeps its ranked list of clear slots (Dec 10: >= 1: with carry_in turning him 0.95 rad on the first two room shots a crowded reel can leave one acceptable slot for a play_game shot; the autofix then builds a fresh list)
    assert sum(len(s["slots"]) >= 2 for s in room) >= len(room) - 2


def test_autofix_same_framing_moves_to_the_next_planner_slot_not_a_guess():
    shots = _nintendo_plan()
    from pipeline import framing
    i = next(n for n, s in enumerate(shots) if s.get("slots") and n > 2 and any(framing.clearance(shots, n, a) >= framing.CLASH_MARGIN and framing.acceptable(shots, n, a) and not framing.palette_clash(shots, n, a) for a in s["slots"][1:]))      # (a shot whose list still has a clear next slot)
    first = shots[i]["slots"]
    v = {"fails": [{"rule": "same_framing", "shot": i, "frame": shots[i]["a"], "detail": "x"}]}
    done = qg.autofix(shots, v)
    assert shots[i]["slots"][0] == first[0] and shots[i]["alt"] in first[1:] and shots[i]["slot"] >= 1 and any(f"shot {i}: same framing" in d for d in done)
    from pipeline import framing
    assert framing.clearance(shots, i, shots[i]["alt"]) >= framing.CLASH_MARGIN


def test_cartridge_is_one_solid_block_so_its_insert_reaches_15_percent():
    """Dec 9 (Nintendo tt52 insert 17): the cartridge + dock silhouette was a T (cartridge narrower than the dock) with 0.109 of the frame visible at its largest camera; the cartridge is as wide as the dock now"""
    src = (ROOT / "toon/src/videos/afterhour/products.ts").read_text(encoding="utf-8")
    assert 'box(cart, 0.145, 0.13, 0.022' in src and 'box(g, 0.16, 0.09, 0.14, "#3a3f4a"' in src


def test_in_shot_frozen_fails_the_tt51_ending_but_a_working_hero_in_a_held_shot_passes():
    """Dec 10: two samples >= 12 frames apart with SSIM above the threshold fail only when the HERO did not change either (box / head, from the probe). tt51's ending (real stills 942 / 960, probe boxes) = frozen = fail;
    the same two held pictures with a hero whose arms / body moved between them (a working medium) = pass. Threshold unchanged."""
    from pipeline.repeat_check import SSIM_MAX, repeated_samples
    fx = ROOT / "tests" / "fixtures" / "tt51"
    a, b = str(fx / "end942.jpg"), str(fx / "end960.jpg")
    assert SSIM_MAX == 0.45
    frozen = [{"pose": "walk", "motion": 1.395, "hero": {"box": [-0.691, -0.56, 0.791, 0.511]}, "head": {"cx": 0.148, "cy": 0.216, "r": 0.198}}, {"pose": "walk", "motion": 1.427, "hero": {"box": [-0.684, -0.542, 0.787, 0.536]}, "head": {"cx": 0.149, "cy": 0.219, "r": 0.197}}]      # tt51: walking on the spot
    working = [frozen[0], {"pose": "walk", "hero": {"box": [-0.52, -0.54, 0.95, 0.60]}, "head": {"cx": 0.17, "cy": 0.25, "r": 0.2}}]      # the working arm widens the box, he leans
    typing = [{**p, "pose": "stand", "motion": m} for p, m in zip(frozen, (0.39, 0.35))]      # a working medium: his box barely changes but his hands work at both samples (tt53 show_product: motion 0.39 / 0.35)
    still = [{**p, "pose": "stand", "motion": m} for p, m in zip(frozen, (0.05, 0.04))]      # standing with nothing moving: frozen
    run = lambda pr: [x["shot"] for x in repeated_samples([(21, [(942, a, pr[0]), (960, b, pr[1])], None)])]
    assert run(frozen) == [21]
    assert run(working) == []
    assert run(typing) == []
    assert run(still) == [21]
    assert run([None, None]) == [21]      # nothing to judge the hero by = the strict reading


def _head(cx, cy, r):
    return {"cx": cx, "cy": cy, "r": r}


def test_card_over_face_uses_the_real_card_rectangle_and_head_ellipse():
    """Dec 11 (nintendo5 shot 7 / 14: a FAMICOM 1983 / SWITCH 2017 card over his face / head; face_covered skips cards by design): the card's measured NDC rectangle against the probe's head ellipse"""
    over = {"f": 365, "shot": 7, "hero": {}, "head": _head(-0.153, 0.317, 0.235), "cardBoxes": [{"text": "1983", "box": [-0.62, 0.45, 0.62, 0.95]}]}
    clear = {"f": 89, "shot": 1, "hero": {}, "head": _head(-0.153, 0.1, 0.18), "cardBoxes": [{"text": "1983", "box": [-0.62, 0.6, 0.62, 0.95]}]}
    side = {"f": 90, "shot": 2, "hero": {}, "head": _head(-0.9, 0.5, 0.15), "cardBoxes": [{"text": "1983", "box": [-0.2, 0.45, 0.62, 0.95]}]}
    ins = {**over, "shot": 3, "pins": True}
    fails = qg.check_overlays([over, clear, side, ins])
    assert [(f["rule"], f["shot"]) for f in fails] == [("card_over_face", 7)]
    assert qg.card_over_head([-1, 0.6, 1, 0.95], _head(0, 0.1, 0.2)) == 0.0


def test_in_room_text_is_never_repeated_from_a_card_or_hidden_behind_him():
    """Dec 11 (nintendo5 shot 16: 'OM+ CONSOLES SO' on the counter board behind his head, the figure the card already shows)"""
    card = {"text": "870M+", "box": [-0.6, 0.6, 0.6, 0.95]}
    dup = {"f": 780, "shot": 16, "hero": {}, "head": _head(0, 0, 0.1), "cardBoxes": [card], "panels": [{"txt": "870M+ CONSOLES SOLD", "box": [0, 0, 1, 0.3], "covered": 0.0}]}
    hid = {"f": 791, "shot": 16, "hero": {}, "head": _head(0, 0, 0.1), "cardBoxes": [], "panels": [{"txt": "12 STORES", "box": [0, 0, 1, 0.3], "covered": 0.4}]}
    ok = {"f": 792, "shot": 17, "hero": {}, "head": _head(0, 0, 0.1), "cardBoxes": [card], "panels": [{"txt": "OPEN", "box": [0, 0, 1, 0.3], "covered": 0.0}]}
    assert sorted(f["rule"] for f in qg.check_overlays([dup, hid, ok])) == ["duplicate_text", "text_covered"]


def test_autofix_moves_the_camera_for_a_card_on_his_head():
    s = {"a": 0, "n": 40, "build": {"pieces": []}, "chars": [{}], "act": {"kind": "show_product"}, "alt": {"k": 1.0, "yaw": 0.25, "dy": 0.2, "dx": 0.0, "fr": 0.58}, "slot": 0,
         "slots": [{"k": 1.0, "yaw": 0.25, "dy": 0.2, "dx": 0.0, "fr": 0.58}, {"k": 1.0, "yaw": 0.25, "dy": 0.1, "dx": 0.0, "fr": 0.42}]}
    done = qg.autofix([s], {"fails": [{"rule": "card_over_face", "shot": 0, "frame": 10}], "heads": {}})
    assert any("card touches his head" in d for d in done) and s["alt"]["fr"] == 0.42


def test_a_card_over_an_in_room_sign_is_a_fail():
    """Dec 11 (nintendo229 shot 14: the in-room 'SWITCH' board half hidden behind the year card; no gate saw it): signBoxes (act boards, counter panels, wall names) vs the cards' real rectangles"""
    card = {"text": "2017", "box": [-0.373, 0.633, 0.373, 0.9]}
    over = {"f": 686, "shot": 14, "hero": {}, "cardBoxes": [card], "signBoxes": [{"kind": "board", "txt": "SWITCH", "box": [-0.3, 0.45, 0.4, 0.75]}]}
    clear = {"f": 694, "shot": 14, "hero": {}, "cardBoxes": [card], "signBoxes": [{"kind": "board", "txt": "SWITCH", "box": [0.4, 0.2, 0.9, 0.5]}]}
    wall = {"f": 700, "shot": 15, "hero": {}, "cardBoxes": [card], "signBoxes": [{"kind": "wall", "txt": "wall name", "box": [-0.1, 0.7, 0.3, 0.8]}]}
    ins = {**over, "shot": 16, "pins": True}
    fails = qg.check_card_sign([over, clear, wall, ins])
    assert [(f["rule"], f["shot"]) for f in fails] == [("card_over_sign", 14), ("card_over_sign", 15)]
    assert qg.check_card_sign([{"f": 1, "shot": 0, "hero": {}, "cardBoxes": [], "signBoxes": [{"kind": "board", "txt": "X", "box": [0, 0, 1, 1]}]}]) == []


def test_near_intrusion_flags_a_thing_beside_the_lens():
    """Dec 11 (ported from HANDS-ON 9c6341e; nintendo229 shot 1: a huge grey bar across the frame at lens level)"""
    bar = {"f": 89, "shot": 1, "near": {"share": 0.12, "corner": 0.4, "dist": 0.6, "name": "slab"}}
    corner = {"f": 90, "shot": 2, "near": {"share": 0.015, "corner": 1.0, "dist": 0.5, "name": "lamp"}}
    ok = {"f": 91, "shot": 3, "near": {"share": 0.0, "corner": 0.0, "dist": 99, "name": ""}}
    assert [(f["rule"], f["shot"]) for f in qg.check_near([bar, corner, ok])] == [("near_intrusion", 1), ("near_intrusion", 2)]


def test_idle_is_judged_on_the_hands_in_his_body_frame():
    """Dec 11 (nintendo229 shots 2 / 12 / 18: standing with arms hanging, probe motion 0.9-1.4): the sampled hands are root-local, the head and a vertical bounce no longer count (idle.check.ts: still / bobbing / clap / press / one-hand / walk)"""
    import shutil, subprocess, pathlib
    node = shutil.which("node")
    if not node:
        import pytest; pytest.skip("no node")
    src = (pathlib.Path(__file__).resolve().parent.parent / "toon" / "src" / "videos" / "afterhour" / "probe.ts").read_text(encoding="utf-8")
    assert "worldToLocal(l)" in src and "swayAdd" not in src and "m: [m.x, m.y, m.z]" in src


def test_edge_on_slab_is_a_fail():
    """Dec 11 (nintendo229 shot 1: the carried desk top seen edge-on = one flat bar across the frame): probe.slab = the widest thin planar box seen within 10 deg of edge-on"""
    bar = {"f": 89, "shot": 1, "slab": {"w": 0.9, "h": 0.04, "name": "desk"}}
    small = {"f": 90, "shot": 2, "slab": {"w": 0.2, "h": 0.03, "name": "shelf"}}
    none = {"f": 91, "shot": 3, "slab": {"w": 0.0, "h": 0.0, "name": ""}}
    assert [(f["rule"], f["shot"]) for f in qg.check_slab([bar, small, none])] == [("edge_on_slab", 1)]
