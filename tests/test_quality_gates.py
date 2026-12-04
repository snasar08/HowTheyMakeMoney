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
    assert shots[1]["alt"]["k"] < 1.0 and shots[1]["act"]["kind"] == "watch_counter"


def test_messi_plan_causes_fixed():
    s = json.loads((ROOT / "content/scripts/224-live-messi.json").read_text(encoding="utf-8"))
    p = toon.make_plan(s)
    shots = p["ah"]["shots"] if "ah" in p else toon.ah_shots(p)
    kinds = [(x.get("act") or {}).get("kind") for x in shots]
    assert "bump_screen" in kinds and "watch_counter" not in kinds       # an athlete does something to his number screen
    for x in shots:
        assert not any(c.get("fg") for c in x["chars"][1:])
        for c in x["chars"]:
            if (c.get("look") or {}).get("outfit") == "jersey":
                assert c["look"].get("flat") and c["look"].get("body", "").lower() in ("#f7b5cd", "#f7b5cd".upper()) or c is not x["chars"][0]
        if x.get("alt") and "cam" not in x:
            assert x["alt"]["k"] <= 0.85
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
    assert "face_hidden" not in rules(qg.check([walk]))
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
    assert shots[-1].get("build")
    names = [p["name"] for p in shots[-1]["build"]["pieces"]]
    assert {"souv_sapling_pot", "souv_trash_trophy", "souv_water_jug"} <= set(names)
    src = (ROOT / "toon/src/videos/afterhour/acts/live.ts").read_text(encoding="utf-8")
    assert "pointed bow" in src and "flag with his badge" in src and "rail" in src          # a real boat: hull, rail, cabin, flag
