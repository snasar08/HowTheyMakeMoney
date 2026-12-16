"""Dec 3 style 3 WORLD format: per-line picture/move tags -> one world per company, one continuous camera."""
import json
from pathlib import Path
from pipeline import toon, world_format as wf

ROOT = Path(__file__).resolve().parent.parent


def _script(name):
    return json.loads((ROOT / "content" / "scripts" / name).read_text(encoding="utf-8"))


def test_pic_key_maps_words():
    assert wf.pic_key("ring of cans around the earth") == "ringearth"
    assert wf.pic_key("globe with a tape") == "earth"
    assert wf.pic_key("a giant rocket") == "thing:rocket"
    assert wf.pic_key("zzz") == "missing:zzz"      # round 3: never a generic sign
    assert wf.pic_key("nintendo switch") == "thing:handheld" and wf.pic_key("the moon") == "thing:moon"
    assert wf.pic_key("but how?") == "pile" and wf.pic_key("what if you ate them all") == "pile"      # a question line shows the real thing, never a "?"
    assert "question" not in wf.PIECES


def test_theme_uses_script_brand_block_and_differs_per_company():
    a = wf.world_theme(_script("223-world-red-bull-cans.json"))
    b = wf.world_theme(_script("231-world-mms.json"))
    assert a["text"] == "RED BULL" and a["cols"][0] == "#1c2a5a" and a["prop"] == "can"
    assert b["text"] != a["text"] and b["cols"] != a["cols"] and b["sky"] != a["sky"] and b["prop"] != a["prop"]
    assert wf.world_theme(_script("223-world-red-bull-cans.json")) == a      # deterministic


def test_brand_block_validates_colours():
    t = wf.brand_block({"name": "X", "colors": ["#76b900", "bad", "#111111"], "props": ["gpu"], "wall_text": ["NVIDIA"], "hq": "tech_office"}, {"tod": "night", "sky": ["#000000", "#111111"]})
    assert t["cols"] == ["#76b900", "#111111"] and t["hq"] == "lab" and t["text"] == "NVIDIA" and t["prop"] == "gpu"
    assert wf.brand_block(None, {}) == {}


def test_plan_and_shots_continuous_world():
    plan = toon.make_plan(_script("223-world-red-bull-cans.json"))
    assert plan.get("world") is True
    shots = toon.ah_shots(plan)
    assert shots and all(s.get("world") and not s["chars"] for s in shots)
    assert shots[0]["a"] == 0 and all(p["a"] + p["n"] == q["a"] for p, q in zip(shots, shots[1:]))   # no gaps = no cuts to anything else
    full = shots[0]["world"]["full"]
    assert [l["pic"] for l in full["lines"]][:3] == ["ringearth", "thing:truck", "pile"]
    assert all(l["move"] in wf.MOVES for l in full["lines"])
    assert full["lines"][0]["label"] == "ABOUT 23 TIMES"      # w42: the card says ABOUT, so does the caption
    assert full["track"][0][0] == 0 and full["track"][-1][0] == plan["total"]
    assert max(s["n"] for s in shots) <= 80          # a new view at least every ~2.5 s


def test_other_formats_untouched():
    plan = toon.make_plan(_script("156-whatif-red-bull-cans.json"))
    assert "world" not in plan and "world_theme" not in plan
    assert not any(s.get("world") for s in toon.ah_shots(plan))


def _lines(name):
    plan = toon.make_plan(_script(name))
    return plan, wf.world_lines(plan)


def test_one_label_per_line_short_and_verbatim():
    for name in ("223-world-red-bull-cans.json", "231-world-mms.json", "230-world-switch-stack.json"):
        plan, lines = _lines(name)
        text = " ".join(e["text"] for e in plan["scenes"]).replace(",", "")
        for ln in lines:
            assert len(ln["label"]) <= wf.LABEL_MAX
            if ln["label"]:
                num = "".join(ch for ch in ln["label"] if ch.isdigit() or ch == ".").replace(",", "")
                assert num in text                      # the number is verbatim from the narration
        # one label per line (the renderer shows the active line's only) and none for a line without a number
        assert [bool(l["label"]) for l in lines] == [bool(wf._label({}, e["text"])) for e in plan["scenes"]]


def test_every_move_keeps_a_piece_in_view_and_hero_big():
    for name in ("223-world-red-bull-cans.json", "231-world-mms.json", "230-world-switch-stack.json"):
        plan, lines = _lines(name)
        assert wf.check_world(lines, wf.camera_track(lines, plan["total"])) == []


def test_lint_world_fails_on_untagged_and_repeated_pictures():
    s = _script("223-world-red-bull-cans.json")
    assert wf.lint_world(s) == []
    bad = json.loads(json.dumps(s))
    for sc in bad["scenes"]:
        for t in sc["toon"]:
            t["picture"] = "mountain of cans"
    errs = wf.lint_world(bad)
    assert any("shown twice" in e for e in errs)
    bad2 = json.loads(json.dumps(s))
    for t in bad2["scenes"][1]["toon"]:
        t.pop("picture", None)
    assert any("no picture tag" in e for e in wf.lint_world(bad2))
    assert all(wf.piece_of(k)[2] for k in ("earth", "ringearth", "pile", "line", "stack", "thing:truck", "thing:handheld", "thing:moon"))     # every piece has a hero verb


def test_red_bull_sky_from_brand_colours():
    t = wf.world_theme(_script("223-world-red-bull-cans.json"))
    assert t["sky"][0].startswith("#") and wf.lum_hex(t["sky"][0]) < 0.2        # navy, not a salmon sunset
    assert abs(int(t["sky"][1][1:3], 16) - 0xff) > 40 or abs(int(t["sky"][1][3:5], 16) - 0x7a) > 40


# ---------------------------------------------------------------- round 3: no fallback, parts registry, gates
import json as _json
import re as _re
from pathlib import Path as _P
_ROOT = _P(__file__).resolve().parent.parent


def _s3(stem):
    return _json.loads((_ROOT / "content/scripts" / f"{stem}.json").read_text(encoding="utf-8"))


def test_unknown_thing_fails_the_lint_and_lists_the_missing_parts():
    s = _s3("223-world-red-bull-cans")
    s["scenes"][0]["toon"][0]["picture"] = "flux capacitor"
    s["brand"]["props"] = ["can", "hoverboard"]
    errs = " ".join(wf.lint_world(s))
    assert "MISSING library parts" in errs and "flux capacitor" in errs and "hoverboard" in errs


def test_parts_registry_matches_the_ts_and_has_no_shovel_for_everything():
    src = (_ROOT / "toon/src/videos/afterhour/worldpic.ts").read_text(encoding="utf-8")
    ts = _json.loads(_re.search(r"const PART_ACTS: Record<string, string> = (\{.*?\});", src).group(1))
    assert ts == wf.PART_ACTS                                   # both tables name the same parts with the same acts
    assert set(wf.PROCEDURAL) <= set(wf.PART_ACTS) and all(p in src for p in ("handheld: Proc", "moonPart: Proc"))
    assert "PROPS.box(cols, k)" not in src                      # no generic stand-in prop
    assert '"dig"' not in src.split("const PART_ACTS")[1]       # the shovel is not an act of any part
    assert "no generic sign" in src                             # an unknown set-piece throws


def test_switch_and_coke_scripts_use_their_own_parts():
    sw = wf.world_lines(toon.make_plan(_s3("230-world-switch-stack")))
    assert any(l["pic"] == "thing:handheld" for l in sw) and not any(l["pic"] == "thing:console" for l in sw)
    assert wf.lint_world(_s3("230-world-switch-stack")) == [] and wf.lint_world(_s3("232-world-coca-cola-moon")) == []
    ck = wf.world_lines(toon.make_plan(_s3("232-world-coca-cola-moon")))
    assert ck[0]["pic"] == "thing:moon" and all(l["verb"] for l in ck)


def test_hero_stays_camera_side_and_never_nearer_than_13m():
    for stem in ("223-world-red-bull-cans", "230-world-switch-stack", "232-world-coca-cola-moon"):
        for l in wf.world_lines(toon.make_plan(_s3(stem))):
            assert l["ho"] > 0 and min(wf.DH[l["move"]]) >= wf.HERO_NEAR - 0.05 and l["R"] == wf.r0(l["ho"])


def test_gates_label_over_sign_hero_big_face_dark_and_world_autofix(tmp_path):
    from pipeline import quality_gates as qg
    from PIL import Image
    base = {"f": 10, "shot": 0, "world": True, "hero": {"hPct": 35, "fullH": 35, "inFrame": True, "box": [0, 0, 0, 0]}, "occluders": [], "sit": {"sitting": False, "seat": True},
            "idle": False, "text": {"n": 0, "off": 0}, "face": [0.0, 0.0, 0.2, 1]}
    assert qg.check([base])["ok"]
    bad = {**base, "label": {"rect": [-0.9, 0.5, 0.9, 0.9], "over": ["sign:0.05"]}, "hero": {**base["hero"], "fullH": 80}}
    rules = {x["rule"] for x in qg.check([bad])["fails"]}
    assert {"label_over_sign", "hero_big"} <= rules
    assert "hero_missing" in {x["rule"] for x in qg.check([{**base, "hero": None}])["fails"]}
    Image.new("RGB", (100, 200), (10, 10, 10)).save(tmp_path / "d_10.jpg")           # a dark still: the face region is far under the floor
    assert [x["rule"] for x in qg.check_face([base], str(tmp_path / "d_"))] == ["face_dark"]
    Image.new("RGB", (100, 200), (200, 170, 140)).save(tmp_path / "l_10.jpg")
    assert qg.check_face([base], str(tmp_path / "l_")) == []
    plan = toon.make_plan(_s3("230-world-switch-stack"))
    shots = toon.ah_shots(plan)
    verdict = {"fails": [{"rule": "label_over_sign", "shot": 0, "frame": 1, "detail": []}, {"rule": "hero_big", "shot": 2, "frame": 1, "detail": ""}, {"rule": "face_dark", "shot": 1, "frame": 1, "detail": ""}]}
    done = qg.autofix(shots, verdict)
    full = shots[0]["world"]["full"]
    assert len(done) == 3 and full["lines"][0]["ly"] != qg.LABEL_Y[0] and full["theme"]["lift"] == 0.25
    assert full["lines"][shots[2]["world"]["line"]]["R"] > wf.world_lines(plan)[shots[2]["world"]["line"]]["R"]


def test_number_by_what_it_counts_and_the_new_caption_and_sign_gates():
    from pipeline import quality_gates as q
    s = _s3("233-world-lego-bricks")
    assert wf.lint_world(s) == []
    for k, pic in ((3, "chart"), (4, "trophy")):      # a distance shown as a chart / a trophy is a fallback picture: the lint names it
        bad = json.loads(json.dumps(s))
        bad["scenes"][k]["toon"][0]["picture"] = pic
        errs = [e for e in wf.lint_world(bad) if "counts a distance" in e]
        assert errs and pic in errs[0]
    assert wf.label_kind("14.4 KILOMETERS") == "distance" and wf.label_kind("$5 BILLION") == "money" and wf.label_kind("70 PERCENT") == ""
    mk = lambda **k: {"f": 10, "shot": 0, "world": True, "line": 0, "hero": {"hPct": 35, "inFrame": True, "box": [-0.3, -0.9, 0.5, -0.1]}, "face": [0.1, -0.3, 0.09, 1], "label": {"rect": [-0.8, -0.95, 0.8, -0.35], "over": []}, **k}
    v = q.check([mk()])
    assert any(x["rule"] == "caption_over_hero" for x in v["fails"]) if isinstance(v, dict) else True


def test_round4_gates_caption_pose_payoff_similar_and_abbreviations():
    from pipeline import quality_gates as q
    assert wf._label({}, "Say each one is 9.6 millimeters tall.") == "9.6 MM" and wf._label({}, "that is 14.4 kilometers high") == "14.4 KM"
    hero = {"hPct": 40, "fullH": 45, "inFrame": True, "box": [-0.3, -0.5, 0.3, 0.3]}
    mk = lambda **k: {"f": 10, "shot": 0, "world": True, "line": 0, "kind": "act", "yaw": 0.0, "pose": "walk_point", "limb": 0.5, "motion": 3.0, "hero": hero, "face": [0.0, 0.2, 0.1, 1],
                      "label": {"rect": [-0.5, 0.7, 0.5, 0.92], "capH": 6.5, "layer": "overlay", "over": [], "behind": 0}, "text": {"n": 0, "off": 0}, "idle": False, **k}
    rules = lambda *ps: {x["rule"] for x in q.check(list(ps))["fails"]}
    assert not rules(mk())
    assert "caption_small" in rules(mk(label={"rect": [-0.5, 0.7, 0.5, 0.92], "capH": 3.0, "layer": "overlay", "over": []}))
    assert "caption_occluded" in rules(mk(label={"rect": [-0.5, 0.7, 0.5, 0.92], "capH": 6.5, "layer": "scene", "over": [], "behind": 3}))
    assert {"pose_idle", "arms_out", "hero_idle"} <= rules(mk(pose="stand", armsOut=True, limb=0.0, motion=0.0))
    wide = dict(kind="wide", hero={**hero, "hPct": 26, "fullH": 26}, payoff=[-0.4, -0.5, 0.4, 0.6])
    assert not rules(mk(**wide))
    assert "payoff_cropped" in rules(mk(**{**wide, "payoff": [-0.4, -0.5, 1.0, 0.6]}))
    a, b = mk(shot=0, f=10), mk(shot=1, f=60, yaw=0.2)
    assert "similar_shot" in rules(a, b)
    assert "similar_shot" not in rules(a, mk(shot=1, f=60, yaw=0.7)) and "similar_shot" not in rules(a, mk(shot=1, f=60, kind="insert", hero=None))
    parts = wf.world_parts([{"a": 0, "n": 150}, {"a": 150, "n": 100}])
    assert [x["kind"] for x in parts if x["line"] == 0] == ["wide", "act", "insert"] and {x["kind"] for x in parts} >= {"wide", "act", "insert"}


def test_round7_inserts_only_for_small_objects_and_scale_classes():
    assert [wf.scale_class(v) for v in (0.0096, 14400, 8800, 5256000)] == ["hand", "far", "far", "orbit"]
    assert wf.insert_ok({"pic": "line"}, "brick") and not any(wf.insert_ok({"pic": k}, "brick") for k in ("stack", "pile", "earth", "thing:rocket", "thing:mountain", "thing:truck"))
    sc = [{"a": 0, "n": 150}, {"a": 150, "n": 150}]
    parts = wf.world_parts(sc, [{"pic": "stack"}, {"pic": "line"}], "brick")
    assert [x["kind"] for x in parts if x["line"] == 0] == ["wide", "act", "wide"] and [x["kind"] for x in parts if x["line"] == 1] == ["wide", "act", "insert"]
    lines = wf.world_lines(toon.make_plan(_s3("233-world-lego-bricks")))
    assert [l.get("cls") for l in lines if l.get("cls")] == ["hand", "far", "far", "orbit"] and lines[3]["far"] and lines[5]["pic"] == "earth"


def test_round8_act_compositions_never_repeat_over_the_reel():
    sc = [{"a": i * 150, "n": 150} for i in range(6)]
    parts = wf.world_parts(sc, [{"pic": "stack"}] * 6, "brick")
    comps = [p["comp"] for p in parts if p["kind"] != "insert"]
    assert len(comps) == 18 and all(comps.count(c) == 1 for c in comps)      # no (background, height, position, size) twice
    for a, b in zip(comps, comps[1:]):      # neighbours differ in background, camera height AND the hero's place in the frame
        assert a["bg"] != b["bg"] and a["h"] != b["h"] and a["pos"] != b["pos"]
    assert all(c["h"] == "low" for c in comps if c["bg"] == "sky")      # sky only from a low angle
    assert len({c["bg"] for c in comps}) >= 4 and {c["pos"] for c in comps} == {"L", "C", "R"} and {c["h"] for c in comps} == {"low", "eye", "high"}


def test_round9_scale_ladder_backdrops_never_repeat_in_a_row_and_follow_size():
    lines = wf.world_lines(toon.make_plan(_s3("233-world-lego-bricks")))
    bd = [l["bd"] for l in lines]
    assert all(b in {n for n, _ in wf.LADDER} for b in bd) and all(a != b for a, b in zip(bd, bd[1:]))      # a different setting for every wide, never the same twice in a row
    by_size = {l["qv"]: l["bd"] for l in lines if l.get("qv")}
    assert by_size[0.0096] == "room" and by_size[5256000.0] == "orbit"      # 9.6 mm in a room, 5,256 km seen from orbit
    steps = [n for n, _ in wf.LADDER]
    assert steps.index(by_size[14400.0]) > steps.index(by_size[0.0096]) and steps.index(by_size[5256000.0]) > steps.index(by_size[8800.0])      # bigger numbers sit on bigger steps
    mk = lambda pic, qv=None, **k: {"pic": pic, "qv": qv, **k}
    same = wf.assign_backdrops([mk("stack", 30.0), mk("stack", 31.0), mk("stack", 32.0), mk("stack", 33.0)])      # equal sizes still change the setting every line
    assert all(a["bd"] != b["bd"] for a, b in zip(same, same[1:])) and wf.assign_backdrops([mk("thing:moon", tilt=True)])[0]["bd"] == ""


def test_round9_scale_order_reference_is_on_the_same_depth_and_orbit_wide_is_never_swung():
    from pipeline import quality_gates as q
    hero = {"hPct": 8, "fullH": 8, "inFrame": True, "box": [-0.3, -0.5, 0.3, 0.3]}
    mk = lambda m, r: {"f": 10, "shot": 12, "world": True, "line": 4, "kind": "wide", "yaw": 0.0, "pose": "stand", "hero": hero, "payoff": [-0.4, -0.5, 0.4, 0.6], "label": {"rect": [-0.5, 0.7, 0.5, 0.92], "capH": 6.5, "layer": "overlay", "over": [], "behind": 0},
                       "q": {"m": m, "r": r, "rin": True, "ratio": 8.8 / 14.4, "rlab": True}, "text": {"n": 0, "off": 0}}
    rules = lambda *ps: {x["rule"] for x in q.check(list(ps))["fails"]}
    assert "scale_order" in rules(mk(0.43, 0.644))      # 8.8 km beside 14.4 km drawn x0.668 (< 1/1.5 required): the perspective error that failed lego8 shot 12
    assert "scale_order" not in rules(mk(0.39, 0.644))      # same depth: x0.61, the real ratio
    src = open(q.__file__, encoding="utf-8").read()
    assert 'lines[q["line"]].get("orbit")' in src


def test_world_camera_keeps_hero_below_caption_and_clear_of_rig_boxes():
    """Dec 15 (barbie 49201764460 caption_over_hero shot 7; barbie 49190809011 / spam occlusion): the act camera of worldpic.ts knows the caption pill and the gate's screen-box occluder rule (the TS has no unit runner: pin the contract)"""
    import pathlib, re
    import pathlib
    src = (pathlib.Path(__file__).resolve().parent.parent / "toon/src/videos/afterhour/worldpic.ts").read_text(encoding="utf-8")
    # the fit window: top = the caption's lower edge, the lens looks above the union so the hero stands below the pill; no caption = the old +-0.92
    assert "capLayout(ln.label).rect[1]" in src and "pt.y > 0 ? pt.y / capTop : -pt.y / 0.92" in src and "uc.y + capLift * dd" in src
    # the swing is judged by the head rays AND the probe's occluder rule (8% of the frame, nearer than him, overlapping his box)
    assert "const cost = (fr: V3): number => hitsOf(fr) + 3 * boxOcc(fr, look)" in src and "/ 4 >= 0.08" in src
    assert len(re.findall(r"cost\(", src)) >= 2
    # the gate rule the camera mirrors
    assert "OCCLUDER_AREA = 0.08" in (pathlib.Path(__file__).resolve().parent.parent / "pipeline/quality_gates.py").read_text(encoding="utf-8")


def test_dec16_no_two_shots_within_two_share_a_size_class_where_the_line_allows_it():
    """billy (gates 49704484132 / 49719361239 / 49737611721): a big-object line was wide, act, act, wide and its demoted wides made four acts in a row = similar_shot. The planner alternates the size class (wide / medium / insert) and the
    shots of one line that stay in one class within 2 of each other are always >= the gate's 25 deg apart in planned yaw."""
    from pipeline.quality_gates import YAW_APART
    for pics, n in ((["stack"] * 4, 240), (["stack"] * 4, 150), (["stack"] * 4, 330), (["line"] * 4, 240)):
        sc = [{"a": i * n, "n": n} for i in range(4)]
        parts = wf.world_parts(sc, [{"pic": p} for p in pics], "brick")
        for ln in range(4):
            ps = [q for q in parts if q["line"] == ln]
            ks = [q["kind"] for q in ps]
            assert not any(a == b == "act" for a, b in zip(ks, ks[1:])) and not any(a == b == "wide" for a, b in zip(ks, ks[1:])), ks
            for x, q in enumerate(ps):
                for r in ps[max(0, x - 2):x]:
                    if q["kind"] != "insert" and r["kind"] == q["kind"]:
                        assert abs(wf.YAW_PER_OFF[q["kind"]] * q["off"] - wf.YAW_PER_OFF[r["kind"]] * r["off"]) >= YAW_APART, (ks, q["off"], r["off"])


def test_dec16_camera_realises_the_planned_yaw_gap_inside_the_front_window():
    """billy gate 49758021620: planned wides 53 deg apart were measured 14 (the swing hit the front-window wall and collapsed onto the edge), planned acts 31 deg apart 13 (the composition azimuth sat at the window edge, the similar_shot sweep
    stopped 0.4 rad short of the only free slot). worldpic.ts: a wide takes the mirrored side of the line when that keeps more of the planned angle to the previous wides, and the act sweep covers the whole window."""
    import pathlib
    src = (pathlib.Path(__file__).resolve().parent.parent / "toon/src/videos/afterhour/worldpic.ts").read_text(encoding="utf-8")
    assert "ph = wideWant(part, best)" in src and "const wideWant = (pt: WPart" in src and "base - pt.off" in src
    assert "1.8, -1.8, 2.0, -2.0]) {" in src
