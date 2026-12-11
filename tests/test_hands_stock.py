"""Dec 11 (hands2h): the room's shelf / counter stock follows the recipe."""
import json
from pathlib import Path

from pipeline import hands, plan_check, quality_gates as q, toon

ROOT = Path(__file__).resolve().parent.parent


def _script(slug):
    return json.loads(next((ROOT / "content/scripts").glob(f"{slug}-*.json")).read_text(encoding="utf-8"))


def test_shelf_stock_comes_from_the_recipe():
    got = {n: hands.shelf_stock(_script(n)) for n in ("228", "229", "230", "227")}
    assert got["229"] == ["lemon", "pitcher", "sugar"]
    assert got["230"] == ["cocoa", "marshmallow", "mugs"]
    assert got["228"] == ["teabox", "tin", "cups"]
    assert got["227"] == ["bread", "cheese", "butter"]
    assert "teabox" not in got["229"] and "tin" not in got["229"]


def test_a_lemon_slice_in_a_tea_does_not_make_it_a_lemonade_stand():
    d = _script("228")
    d["scenes"][0]["toon"][0]["hands"] = "lemon slice"
    assert hands.shelf_stock(d)[0] == "teabox"


def test_every_planned_shot_carries_the_stock_and_plan_check_flags_a_foreign_item():
    d = _script("229")
    plan = toon.make_plan(d)
    shots = toon.ah_shots(plan, search=False)
    assert all((s["act"]["arg"].get("stock") == ["lemon", "pitcher", "sugar"]) for s in shots if str(s["act"]["kind"]).startswith("hand_"))
    assert not [p for p in hands.hands_problems(shots) if "wrong_stock" in p]
    shots[3]["act"]["arg"]["stock"] = ["teabox", "lemon"]
    assert any("wrong_stock" in p for p in hands.hands_problems(shots))
    assert hands.stock_problem(["teabox"], "how to make a cup of lemonade")
    assert not hands.stock_problem(["lemon", "pitcher"], "how to make a cup of lemonade")
    assert not plan_check.check_hands(d)[0]


def test_stock_is_wired_into_the_room_dressing():
    ts = (ROOT / "toon/src/videos/afterhour/acts/hands.ts").read_text(encoding="utf-8")
    assert "function stockItem" in ts and "th.stock[(k + r) % th.stock.length]" in ts
