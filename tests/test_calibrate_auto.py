"""Dec 12 (B21): a new BUILD brand is calibrated by the job itself (pipeline/calibrate_auto.py), the check is never skipped; lint / scene_check false positives; the new product pieces."""
import json
import os
import time
from pathlib import Path

os.environ.setdefault("SHOT_SEARCH", "0")
from pipeline import calibrate_auto, insert_fit, lint, room_fit, room_kits, scene_check, toon

ROOT = Path(__file__).resolve().parent.parent


def _shots(stem):
    d = json.loads((ROOT / "content" / "scripts" / f"{stem}.json").read_text(encoding="utf-8"))
    return d, toon.ah_shots(toon.make_plan(d), search=False)


def test_a_calibrated_brand_needs_nothing_and_renders_nothing():
    _d, sh = _shots("229-build-nintendo")
    assert calibrate_auto.ensure("content/scripts/229-build-nintendo.json", sh) ["ran"] is False


def test_a_new_brand_is_listed_and_a_phase_without_time_is_skipped_never_passed(monkeypatch):
    _d, sh = _shots("242-build-tesla")
    _real = insert_fit.load      # (Dec 12 B22: tesla is calibrated now: the test takes its measured room and prod_car window away)
    monkeypatch.setattr(room_fit, "load", lambda: {"rooms": {}})
    monkeypatch.setattr(insert_fit, "load", lambda: {**_real(), "combos": {k: v for k, v in _real().get("combos", {}).items() if not k.startswith("prod_car|")}})
    need = calibrate_auto.needed(sh)
    assert need["rooms"] and "prod_car" in need["inserts"]["unmeasured"]
    monkeypatch.setattr(room_fit, "calibrate", lambda *a, **k: (_ for _ in ()).throw(AssertionError("must not render without time")))
    monkeypatch.setattr(insert_fit, "calibrate", lambda *a, **k: (_ for _ in ()).throw(AssertionError("must not render without time")))
    rep = calibrate_auto.ensure("content/scripts/242-build-tesla.json", sh, deadline=time.time() + 5)
    assert not rep["ran"] and len(rep["skipped"]) >= 2
    assert room_fit.missing(sh) and insert_fit.missing(sh)      # the `uncalibrated` check still fails: nothing was faked


def test_an_unmeasured_act_row_is_listed_and_the_planner_skips_nothing_blind():
    _d, sh = _shots("240-build-subway")
    from pipeline import act_motion
    assert set(calibrate_auto.missing_acts(sh)) <= {k for k in (act_motion.key(s) for s in sh) if k}
    assert all(k not in act_motion.load() for k in calibrate_auto.missing_acts(sh))


def test_the_new_product_pieces_are_registered_everywhere():
    for p in ("prod_car", "prod_phone", "prod_shoe"):
        assert p in room_kits.PRODUCT_PARTS and p in insert_fit.KINDS
    assert (ROOT / "toon/src/videos/afterhour/products2.ts").read_text(encoding="utf-8").count("prod_") >= 6


def test_money_phrase_wins_the_count_kind():
    assert not lint.count_kind_errors("Toy Story earns 362 million dollars.", "cash_cart")
    assert lint.count_kind_errors("Toy Story earns 362 million dollars.", "point_map")
    assert not room_kits.line_noun_errors("You build the biggest electric car company ever.", [], "open_door", strict=True)


def test_a_build_brand_named_in_its_own_room_needs_no_card_other_brands_still_do():
    d = json.loads((ROOT / "content" / "scripts" / "242-build-tesla.json").read_text(encoding="utf-8"))
    bad = lambda rep: [m for lv, _w, m, _l in rep.items if lv == "ERROR" and "named with no `brand`" in m]      # noqa: E731
    assert not bad(scene_check.check(d)[0])
    d["scenes"][0]["narration"] = d["scenes"][0]["narration"].replace("Tesla", "Tesla and Disney", 1)      # a DIFFERENT brand, first mention, no card: the real purpose of the check
    assert any("Disney" in m for m in bad(scene_check.check(d)[0]))
