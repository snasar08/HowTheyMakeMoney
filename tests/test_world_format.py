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
    assert [l["pic"] for l in full["lines"]][:3] == ["ringearth", "question", "pile"]
    assert all(l["move"] in wf.MOVES for l in full["lines"])
    assert full["lines"][0]["label"] == "23 TIMES"
    assert max(s["n"] for s in shots) <= 80          # a new view at least every ~2.5 s


def test_other_formats_untouched():
    plan = toon.make_plan(_script("156-whatif-red-bull-cans.json"))
    assert "world" not in plan and "world_theme" not in plan
    assert not any(s.get("world") for s in toon.ah_shots(plan))
