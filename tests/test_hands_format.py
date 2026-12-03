"""Dec 3 HANDS-ON format (style 4): step verb -> hand act, topic theme from the script's brand block, close/mid cadence, other formats untouched."""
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
    assert all(s["view"] in ("acth", "acthp", "actmid") for s in sh)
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
