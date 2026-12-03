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
    assert wf.pic_key("zzz") == "sign"
    assert wf.pic_key("but how?") == "pile" and wf.pic_key("what if you ate them all") == "pile"      # a question line shows the real thing, never a "?"
    assert "question" not in wf.PIECES


def test_theme_uses_script_brand_block_and_differs_per_company():
    a = wf.world_theme(_script("223-world-red-bull-cans.json"))
    b = wf.world_theme(_script("224-world-mms.json"))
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
    assert full["lines"][0]["label"] == "23 TIMES"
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
    for name in ("223-world-red-bull-cans.json", "224-world-mms.json", "225-world-switch-stack.json"):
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
    for name in ("223-world-red-bull-cans.json", "224-world-mms.json", "225-world-switch-stack.json"):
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
    assert all(wf.piece_of(k)[2] for k in ("earth", "ringearth", "pile", "line", "stack", "thing:truck", "sign"))     # every piece has a hero verb


def test_red_bull_sky_from_brand_colours():
    t = wf.world_theme(_script("223-world-red-bull-cans.json"))
    assert t["sky"][0].startswith("#") and wf.lum_hex(t["sky"][0]) < 0.2        # navy, not a salmon sunset
    assert abs(int(t["sky"][1][1:3], 16) - 0xff) > 40 or abs(int(t["sky"][1][3:5], 16) - 0x7a) > 40
