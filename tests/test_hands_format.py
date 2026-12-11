"""Dec 3 HANDS-ON format (style 4): step verb -> hand act, topic theme from the script's brand block, close/mid cadence, other formats untouched."""
import inspect
import json
from pathlib import Path

from pipeline import hands, toon, lint

ROOT = Path(__file__).resolve().parent.parent


def _script(brand=None, slug="hands-t", company="Test Co"):
    steps = [("pour", "coffee"), ("tap", "card"), ("stack", "coins"), ("hide", "cash"), ("open", "box"), ("write", "receipt"), ("press", "keypad"), ("grab", "money")]
    scs = [{"narration": f"Step number {i} happens here.", "visual": {"type": "lowpoly", "set": "city", "action": "idle", "crowd": 0, "props": []},
            "toon": [{"mood": "happy", "step": a, "hands": b}]} for i, (a, b) in enumerate(steps)]
    return {"id": "998", "slug": slug, "format": "hands", "company": company, **({"brand": brand} if brand else {}), "scenes": scs}


def test_step_maps_to_closest_act():
    for step, obj, want in [("pour", "coffee", "pour"), ("swipe", "card", "tap"), ("press", "button", "press"), ("hide", "card", "hide"), ("open", "box", "open"),
                            ("write", "note", "write"), ("stack", "coins", "stack"), ("fiddle", "bottle", "pour"), ("do", "gift", "open"), ("xyzzy", "", "stack")]:
        assert hands.step_kind(step, obj) == want, (step, obj)


def test_plan_every_shot_is_a_hand_act_with_cadence():
    plan = toon.make_plan(_script())
    assert plan["hands"]["set"]
    sh = toon.ah_shots(plan)
    assert sh and all(str(s["act"]["kind"]).startswith("hand_") for s in sh)          # never idle, never an emote
    kinds = [s["act"]["kind"].endswith("_mid") for s in sh]
    assert any(kinds) and not all(kinds)
    run = 0
    for m in kinds:                                                                   # a mid-shot result at least every 3 close-ups
        run = 0 if m else run + 1
        assert run <= 3
    assert hands.hands_problems(sh) == []                                             # head rule, no repeated picture, cadence, nothing loose
    assert len({s["act"]["kind"].replace("_mid", "") for s in sh}) >= 5               # the library is really used


def test_theme_comes_from_the_topic():
    a = hands.hands_theme(_script({"name": "Alpha", "colors": ["#1a1f71", "#f7b600"], "props": ["coffee"], "wall_text": ["ALPHA BANK"], "hq": "bank"}, "alpha", "Alpha"))
    b = hands.hands_theme(_script({"name": "Beta Cafe", "colors": ["#7a1e2d", "#f4f1ea"], "props": ["popcorn"], "wall_text": ["BETA"], "hq": "cafe"}, "beta", "Beta"))
    assert a["set"] != b["set"] and a["mat"] != b["mat"] and a["text"] == "ALPHA BANK" and b["deco"] != a["deco"] and a["hero"]["shirt"] != b["hero"]["shirt"]
    assert hands.hands_theme(_script({"name": "Alpha", "colors": ["#1a1f71"]}, "alpha")) == hands.hands_theme(_script({"name": "Alpha", "colors": ["#1a1f71"]}, "alpha"))   # deterministic
    fb1, fb2 = hands.hands_theme(_script(None, "x1", "Spotify music")), hands.hands_theme(_script(None, "x2", "Coffee shop"))     # no brand block: topic fallback differs
    assert fb1["set"] != fb2["set"]


def test_numbers_pop_on_the_object_and_theme_reaches_the_act():
    sc = _script({"name": "A", "colors": ["#123456", "#abcdef"]})
    sc["scenes"][0]["toon"][0]["card"] = {"text": "34¢", "kind": "screen"}
    sh = toon.ah_shots(toon.make_plan(sc))
    assert sh[0]["act"]["arg"]["num"] == "34¢" and sh[0]["act"]["arg"]["mat"] == "#123456" and not sh[0]["cards"]
    assert sh[0]["set"] == toon.make_plan(sc)["hands"]["set"]


def test_script_224_valid_and_facts_kept():
    d = json.loads((ROOT / "content/scripts/224-hands-debit-tap.json").read_text(encoding="utf-8"))
    src = json.loads((ROOT / "content/scripts/177-pov-debit-tap.json").read_text(encoding="utf-8"))
    assert d["format"] == "hands" and d["brand"]["colors"] and d["brand"]["wall_text"]
    assert [s["narration"] for s in d["scenes"]] == [s["narration"] for s in src["scenes"]] and d["sources"] == src["sources"] and d["description"] == src["description"]
    assert all(t.get("step") and t.get("hands") for s in d["scenes"] for t in s["toon"])
    err, _warn = lint.lint(d)
    assert not [e for e in err if "format" in e]


def test_other_formats_unchanged():
    s = {"id": "997", "slug": "plain", "format": "how", "company": "X", "scenes": [{"narration": "One thing here.", "visual": {"type": "lowpoly", "set": "city", "action": "idle", "crowd": 0, "props": []}}]}
    plan = toon.make_plan(s)
    assert "hands" not in plan
    assert not any(str((x.get("act") or {}).get("kind", "")).startswith("hand_") for x in toon.ah_shots(plan))


def test_workspace_is_laid_out_per_brand():
    a = hands.hands_theme(_script({"name": "Alpha", "colors": ["#1a1f71", "#f7b600"], "centerpiece": "phone", "hq_details": ["screens", "posters"], "wall_text": ["ALPHA", "PAY"], "hq": "bank"}, "a", "Alpha"))
    b = hands.hands_theme(_script({"name": "Beta Cafe", "colors": ["#7a1e2d", "#f4f1ea"], "centerpiece": "coffee", "hq_details": ["shelves", "window"], "wall_text": ["BETA"], "hq": "cafe"}, "b", "Beta"))
    assert (a["centerpiece"], a["details"]) != (b["centerpiece"], b["details"]) and a["seed"] != b["seed"] and a["walls"] == ["ALPHA", "PAY"]
    c = hands.hands_theme(_script({"name": "Gamma", "colors": ["#123456"], "centerpiece": "notathing", "hq_details": ["bogus"]}, "g", "Gamma"))
    assert c["centerpiece"] == "" and c["details"]                      # unknown names are dropped, details fall back to a seeded pick
    arg = hands.act_for({"step": "tap", "hands": "card"}, a)["arg"]
    assert arg["name"] == "Alpha" and arg["centerpiece"] == "phone" and arg["details"] == ["screens", "posters"]


def test_head_rule_and_views():
    assert all(hands.view_ok(v) for v in hands.CLOSE_VIEWS + hands.CLOSE_FALLBACK + hands.MID_VIEWS + hands.WIDE_VIEWS)
    assert hands.head_seen("actmid")[0] >= 0.999
    from pipeline import facemap
    facemap.VIEWS["bogus_close"] = [(0.1, 1.55, 2.4), (0.1, 1.5, 2.2), (0, 1.5, 0)]            # a front camera: shoulders / work area not framed (arms would come from the top)
    assert not hands.view_ok("bogus_close")
    facemap.VIEWS["bogus_mid"] = [(0.1, 1.8, 1.4), (0.1, 1.8, 1.3), (0, 2.1, 0)]               # a mid-shot that cuts the head at the top
    hands.MID_VIEWS.append("bogus_mid")
    try:
        assert not hands.view_ok("bogus_mid")
    finally:
        hands.MID_VIEWS.remove("bogus_mid")
        facemap.VIEWS.pop("bogus_close"); facemap.VIEWS.pop("bogus_mid")


def test_repeated_picture_is_flagged():
    sh = toon.ah_shots(toon.make_plan(_script()))
    bad = [dict(s) for s in sh]
    bad[1] = dict(bad[1], view=bad[0]["view"])
    assert hands.hands_problems(bad)
    bad = [dict(s) for s in sh]
    bad[0] = dict(bad[0], cards=[{"text": "9"}])
    assert hands.hands_problems(bad)


def test_lint_hands_numbers_and_tags():
    d = json.loads((ROOT / "content/scripts/224-hands-debit-tap.json").read_text(encoding="utf-8"))
    assert lint.lint_hands(d) == []
    nums = [t["card"]["text"] for sc in d["scenes"] for t in sc["toon"] if t.get("card")]
    assert set(nums) <= {"34¢", "21¢", "100.7B", "$34.12B"}, nums               # only figures that are in the sources
    d["scenes"][0]["toon"][0]["card"] = {"text": "$4.79", "kind": "screen"}                          # a made-up example number
    assert any("cited source" in e for e in lint.lint_hands(d))
    d["scenes"][0]["toon"][0].pop("step")
    assert any("step verb" in e for e in lint.lint_hands(d))
    d.pop("brand")
    assert any("brand" in e for e in lint.lint_hands(d))


def test_round3_cameras_and_cull():
    from pipeline import facemap
    # top-down: pitch 60-85 and x aligned (roll 0, no keystone); every view passes the head rule
    for v in hands.CLOSE_VIEWS + hands.MID_VIEWS:
        assert hands.view_ok(v), v
    assert hands.pitch_ok("acthO")
    bad = dict(facemap.VIEWS)
    facemap.VIEWS["acthTbad"] = ((0.4, 2.0, 1.0), (0.4, 2.0, 1.0), (0.0, 0.86, 0.66))     # x not aligned
    try:
        assert not hands.pitch_ok("acthTbad")
    finally:
        del facemap.VIEWS["acthTbad"]
    # consecutive mids must differ by angle or height
    older = [v for v in hands.MID_VIEWS if v[-1] not in "NOPUVWXZYK" and not v.endswith(("Nr", "Or", "Pr", "Ur", "Vr", "Wr", "Xr", "Zr", "Yr", "Kr"))]      # (the Dec 10 high three-quarter cameras sit close to some others: the planner only ever puts two APART ones next to each other, hands.mid_apart in _pick)
    assert all(hands.mid_apart(a, b) for a in older for b in older if a != b)
    shots = [{"act": {"kind": "hand_tap_mid", "arg": {}}, "view": "actmid"}, {"act": {"kind": "hand_tap", "arg": {}}, "view": "acthO"},
             {"act": {"kind": "hand_pour_mid", "arg": {}}, "view": "actmid"}]
    assert any("same angle" in p or "repeats" in p for p in hands.hands_problems(shots))
    # the renderer culls foreground clutter per camera; the camera travels with the act, the queue stands behind the hero
    ts = (Path(__file__).resolve().parent.parent / "toon/src/videos/afterhour/acts/hands.ts").read_text(encoding="utf-8")
    assert "function cull(" in ts and "const CULL = 0.03" in ts and "c.heroAt[2] - 0.5 - i * 0.15" in ts
    sc = json.loads(Path("content/scripts/226-hands-paper-plane.json").read_text(encoding="utf-8"))
    p = {"ah": {"shots": toon.ah_shots(toon.make_plan(sc))}}
    assert all("cam" in s["act"]["arg"] for s in p["ah"]["shots"])
    assert hands.hands_problems(p["ah"]["shots"]) == []
    # fold is a real act, not a fallback
    assert hands.step_kind("fold", "paper") == "fold"


def test_gate_expect_sentences_and_no_key():
    from pipeline import hands_gate
    e = hands_gate.expect_for({"act": {"kind": "hand_tap", "arg": {"obj": "card"}}})
    assert "terminal" in e and "third of the frame" in e
    assert hands_gate.passed({"match": True, "blocked": False, "object_share": "30% or more"}, False)
    assert not hands_gate.passed({"match": True, "blocked": False, "object_share": "under 15%"}, False)
    assert not hands_gate.passed(None, True)


def test_round4_result_per_step_missing_parts_and_probe_gates():
    sc = json.loads(Path("content/scripts/226-hands-paper-plane.json").read_text(encoding="utf-8"))
    sh = toon.ah_shots(toon.make_plan(sc))
    assert hands.hands_problems(sh) == []
    groups = hands.result_of(sh)
    assert len(groups) >= 8 and all(sh[g[-1]]["act"]["kind"].endswith("_mid") for g in groups)             # every step ends with its result shot
    assert any(s["act"]["kind"] == "hand_throw_mid" and s["view"] in hands.WIDE_VIEWS for s in sh)        # the plane's flight is a wide shot
    # no generic stand-in: unknown things / verbs fail with the missing part
    assert "no model" in hands.hands_missing("open", "paper") and "no act" in hands.hands_missing("smash", "banana")
    assert hands.hands_missing("throw", "plane") is None and hands.hands_missing("cook", "sandwich") is None
    bad = json.loads(json.dumps(sc)); bad["scenes"][0]["toon"][0] = {"mood": "happy", "step": "open", "hands": "paper"}
    assert any("MISSING PART" in e for e in lint.lint_hands(bad))
    # shoulders joined: every close-up frames both shoulders + hands and an 8% work area
    assert all(hands.close_ok(v) for v in hands.CLOSE_VIEWS)
    from pipeline import quality_gates as qg
    ok = {"shot": 0, "f": 3, "hands": True, "obj": {"share": 0.2, "full": True, "box": [0, 0, 1, 1], "occ": []}, "arms": [{"shoulder": True, "hand": True}] * 2}
    shots = [{"act": {"kind": "hand_fold"}}]
    assert qg.check_hands([ok], shots) == []
    small = dict(ok, obj=dict(ok["obj"], share=0.03)); cut = dict(ok, obj=dict(ok["obj"], full=False)); arm = dict(ok, arms=[{"shoulder": False, "hand": True}, {"shoulder": True, "hand": True}])
    assert {f["rule"] for f in qg.check_hands([small], shots)} == {"obj_small"} and {f["rule"] for f in qg.check_hands([cut], shots)} == {"object_cut"}
    assert {f["rule"] for f in qg.check_hands([arm], shots)} == {"arm_floating"}
    assert qg.check_hands([small], [{"act": {"kind": "hand_fold_mid"}}]) == []                              # a result shot may show the object smaller


def test_round5_framing_rules_and_used_set():
    from pipeline import quality_gates as qg
    shots = [{"act": {"kind": "hand_fold"}}]
    base = {"shot": 0, "f": 1, "hands": True, "rig": True, "obj": {"share": 0.25, "full": True, "box": [-0.4, -0.3, 0.4, 0.3], "occ": [], "sleeve": 0.0}, "arms": []}
    assert qg.check_hands([base], shots) == []
    over = dict(base, obj=dict(base["obj"], sleeve=0.2))
    assert {f["rule"] for f in qg.check_hands([over], shots)} == {"sleeve_over_object"}
    touch = dict(base, obj=dict(base["obj"], box=[-0.99, -0.3, 0.4, 0.3]))
    assert {f["rule"] for f in qg.check_hands([touch], shots)} == {"object_cut"}
    # the planner's framing rule: every insert camera frames every act's object inside the margin with no sleeve over it
    n_ok = 0
    for v in hands.CLOSE_VIEWS + hands.CLOSE_FALLBACK:
        for k in ("fold", "stack", "cook", "pour", "throw", "write", "open"):
            ks, dolly, ok = hands.insert_setup(v, k)
            if not ok:
                continue
            n_ok += 1
            edge, sl = hands.insert_framing(v, k, ks, dolly)
            share, full = hands.work_share(v, k, ks, dolly)
            assert edge <= hands.EDGE_MARGIN + 0.04 and sl <= hands.SLEEVE_MAX and share >= hands.INSERT_MIN and full, (v, k, edge, sl, share)
    assert n_ok >= 50                                                                   # every act has several clean insert cameras
    for k in ("fold", "stack", "cook", "pour", "throw", "write", "open"):
        assert sum(hands.insert_ok(v, k) for v in hands.CLOSE_VIEWS + hands.CLOSE_FALLBACK) >= 5, k
    # face_covered: a result shot whose object box sits over his face box fails the gate
    shots2 = [{"act": {"kind": "hand_open_mid"}}]
    mid = {"shot": 0, "f": 1, "hands": True, "obj": {"share": 0.1, "full": True, "box": [-0.3, 0, 0.3, 0.5], "occ": [], "face": 0.6}, "arms": []}
    assert {f["rule"] for f in qg.check_hands([mid], shots2)} == {"face_covered"}
    # per-script used-set: the same camera + act is not picked twice while an alternative exists
    used, picked = set(), []
    for _ in range(len(hands.CLOSE_VIEWS)):
        v = hands._pick(hands.CLOSE_VIEWS, picked, used, "hand_fold", {})
        assert v not in picked
        picked.append(v)
        used.add(("hand_fold", v)); used.add(("*", v))


def test_every_planner_camera_exists_in_the_renderer():
    """Dec 7: 8 insert cameras lived only in pipeline/facemap.py, the renderer fell back to acthI for them (the fit framed one camera, the frame was shot with another): obj_small for rounds."""
    import re
    ts = (ROOT / "toon" / "src" / "videos" / "afterhour" / "Ah.tsx").read_text(encoding="utf-8")
    names = set(re.findall(r"^\s*(act\w+):\s*\{ from", ts, re.M))
    from pipeline import facemap
    for v in hands.CLOSE_VIEWS + hands.CLOSE_FALLBACK + hands.MID_VIEWS + hands.WIDE_VIEWS:
        assert v in names, f"{v} is planned (hands.py) but not defined in Ah.tsx VIEWS"
        a, b, l = facemap.VIEWS[v]
        m = re.search(rf"^\s*{v}:\s*\{{ from: \[([^\]]*)\], to: \[([^\]]*)\], look: \[([^\]]*)\]", ts, re.M)
        got = [[float(x) for x in g.split(",")] for g in m.groups()]
        assert got == [list(a), list(b), list(l)], f"{v}: Ah.tsx differs from facemap.py"


def test_dec8_object_features_hand_clearance_wide_hero_and_tags():
    """Dec 8 (Sam, tea6): blank boxes, hands through the object, a tiny hero in a wide, tags that do not match the lines."""
    from pipeline import quality_gates as qg
    base = {"shot": 0, "f": 3, "hands": True, "rig": True, "obj": {"share": 0.2, "full": True, "box": [-0.5, -0.5, 0.5, 0.5], "occ": [], "colours": 4, "handPen": 0.0}, "arms": [{"shoulder": True, "hand": True}] * 2}
    shots = [{"act": {"kind": "hand_open"}, "view": "acthIf"}]
    assert qg.check_hands([base], shots) == []
    assert {f["rule"] for f in qg.check_hands([dict(base, obj=dict(base["obj"], colours=2))], shots)} == {"product_generic"}        # fewer than 3 colours
    assert {f["rule"] for f in qg.check_hands([dict(base, obj=dict(base["obj"], handPen=0.03))], shots)} == {"hand_intersects"}      # a hand 3 cm inside the object box
    assert qg.check_hands([dict(base, obj=dict(base["obj"], handPen=0.008))], shots) == []
    # Dec 8 (Sam, tea7: no hands in the inserts): an insert with no hand in the frame fails; two hands in frame pass
    assert {f["rule"] for f in qg.check_hands([dict(base, obj=dict(base["obj"], handsIn=0))], shots)} == {"hands_empty"}
    assert qg.check_hands([dict(base, obj=dict(base["obj"], handsIn=2))], shots) == [] and qg.check_hands([dict(base, obj=dict(base["obj"], handsIn=1))], shots) == []
    assert "hands_empty" in inspect.getsource(qg.autofix)
    wide = [{"act": {"kind": "hand_open_mid"}, "view": "actwide"}]
    mid = {"shot": 0, "f": 3, "hands": True, "obj": {"share": 0.05, "full": True, "box": [0, 0, 0.2, 0.2], "occ": []}, "arms": []}
    tiny, big = dict(mid, hero={"box": [-0.9, -0.2, -0.4, 0.2]}), dict(mid, hero={"box": [-1.0, -0.8, 0.2, 0.9]})
    assert {f["rule"] for f in qg.check_hands([tiny], wide)} == {"wide_hero_small"} and qg.check_hands([big], wide) == []
    assert qg.check_hands([tiny], [{"act": {"kind": "hand_throw_mid"}, "view": "actwide"}]) == []                                    # the plane's flight keeps its whole-room wide
    # the line names the object; one tag per sentence
    assert hands.object_named("box", "Open the box and take out one tea bag.") and hands.object_named("hot water", "Pour hot water over the tea bag.")
    assert not hands.object_named("coins", "Open the box and take out one tea bag.")
    sc = json.loads(Path("content/scripts/228-hands-perfect-tea.json").read_text(encoding="utf-8"))
    assert lint.lint_hands(sc) == []
    bad = json.loads(json.dumps(sc)); bad["scenes"][3]["toon"].append({"mood": "happy", "step": "pour", "hands": "tea"})
    assert any("toon tags for" in e for e in lint.lint_hands(bad))
    bad = json.loads(json.dumps(sc)); bad["scenes"][1]["toon"][0]["hands"] = "coins"
    assert any("not named in the line" in e for e in lint.lint_hands(bad))
    # the plan carries the line + the tea bag reveal to the act; each line draws its own object
    sh = toon.ah_shots(toon.make_plan(sc))
    args = [s["act"]["arg"] for s in sh]
    assert {a["obj"] for a in args} == {"cup of tea", "box", "hot water", "milk", "note"}
    assert all(a.get("reveal") == "teabag" for a in args if a["obj"] == "box") and all("tea bag" in a["line"].lower() for a in args if a["obj"] == "box")


def test_dec8_repeat_inserts_use_the_object_crop(tmp_path):
    from PIL import Image, ImageDraw
    from pipeline.repeat_check import repeated_inserts
    def pic(name, rect, col):
        im = Image.new("RGB", (180, 320), (30, 60, 40)); d = ImageDraw.Draw(im); d.rectangle(rect, fill=col); p = tmp_path / name; im.save(p); return str(p)
    box = [-0.5, -0.4, 0.5, 0.4]
    a, b = pic("a.jpg", (45, 90, 135, 230), (240, 240, 200)), pic("b.jpg", (47, 92, 137, 232), (240, 240, 200))
    c = pic("c.jpg", (10, 10, 100, 80), (240, 240, 200))
    assert [x["shot"] for x in repeated_inserts([(0, a, box), (1, c, box), (2, b, box)])] == [2]
    assert repeated_inserts([(0, a, box), (1, c, box)]) == []
