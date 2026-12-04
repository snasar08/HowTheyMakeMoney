import json
import re
from pathlib import Path

import pytest

from pipeline import lint, room_kits as rk

SRC = "".join(p.read_text(encoding="utf-8") for p in (Path(__file__).resolve().parent.parent / "toon/src/videos/afterhour").glob("*.ts"))


def test_every_piece_exists_in_toon_src():
    for kit, tbl in rk.KITS.items():
        for word, (name, kind, act) in tbl.items():
            assert re.search(rf'["\']{name}["\']|\b{name}\b', SRC), (kit, word, name)
            assert kind in ("floor", "wall") and act in rk.ALL_ACTS


def test_resolve_exact_fuzzy_unknown():
    assert rk.resolve("desk", "game_studio")["name"] == "desk"
    assert rk.resolve("a soda machine", "restaurant")["name"] == "k_arcade_vending_machine"
    assert rk.resolve("regster", "store")["name"] == "k_shop_cash_register_self"
    for w in ("", "zzzqq", None, "Trophy Shelf!"):
        for kit in list(rk.KITS) + ["nope"]:
            r = rk.resolve(w, kit)
            assert r["name"] and r["act"] in rk.ALL_ACTS


def test_spots():
    assert rk.spots(["floor", "wall", "floor", "wall"]) == ["p1", "wall1", "p2", "wall2"]


def _s(**kw):
    sc = lambda n, t: {"narration": n, "toon": t}
    s = {"format": "build", "scenes": [sc("You stand outside.", [{"place": "street", "act": "open_door"}]),
                                      sc("A desk.", [{"place": "buildroom", "add": [{"name": "desk", "at": "p1"}]}]),
                                      sc("Congratulations, you've built Rockstar.", [{"place": "buildroom", "act": "watch_counter"}])]}
    s["brand"] = {"name": "Zed", "colors": ["#101010", "#ffcc00"], "wall_text": "ZED", "hq": "loft", "centerpiece": "star"}
    s.update(kw)
    return s


def test_lint_build_ok_and_failures():
    assert lint.lint_build(_s()) == []
    s = _s(); s["scenes"][1]["toon"][0] = {"place": "buildroom"}
    assert any("idle" in e for e in lint.lint_build(s))
    s = _s(); s["scenes"][0]["toon"][0]["place"] = "buildroom"
    assert any("outside" in e for e in lint.lint_build(s))
    s = _s(); s["scenes"][-1]["narration"] = "The end."
    assert any("you've built" in e for e in lint.lint_build(s))
    assert lint.lint_build({"format": "story", "scenes": []}) == []
