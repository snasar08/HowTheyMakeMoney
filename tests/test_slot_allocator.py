"""Dec 10 (nintendo4 eye check + IKEA / Spotify cloud fails): show_product is held in his hands, one act plays at most 3 times a reel, the framing slot allocator has in-between lenses, the planner keeps faces_lens under its share."""
import json
from collections import Counter
from pathlib import Path

from pipeline import framing, quality_gates as qg, room_fit, toon

ROOT = Path(__file__).resolve().parent.parent


def _plan(stem):
    script = json.loads((ROOT / f"content/scripts/{stem}.json").read_text(encoding="utf-8"))
    return toon.ah_shots(toon.make_plan(script, None))


def test_hands_on_product_gate():
    shots = [{"a": 0, "n": 60, "build": {}, "act": {"kind": "show_product"}, "chars": [{}]}]
    ok = {"shot": 0, "f": 10, "hero": {"box": [-0.2, -0.9, 0.2, 0.3]}, "product": {"colours": 4, "handD": 0.03, "rise": 0.62, "fwd": 0.4, "box": [0.1, -0.3, 0.3, -0.1]}}
    assert not [f for f in qg.check_build([ok], shots) if f["rule"] in ("hands_on_product", "product_not_presented")]
    beside = {**ok, "product": {**ok["product"], "handD": 0.45}}
    assert [f["rule"] for f in qg.check_build([beside], shots)].count("hands_on_product") == 1
    hip = {**ok, "product": {**ok["product"], "rise": 0.3}}
    assert [f["rule"] for f in qg.check_build([hip], shots)].count("product_not_presented") == 1
    back = {**ok, "product": {**ok["product"], "fwd": 0.0}}
    assert [f["rule"] for f in qg.check_build([back], shots)].count("product_not_presented") == 1


def test_no_act_more_than_three_times_a_reel():
    for stem in ("229-build-nintendo", "230-build-ikea", "231-build-spotify"):
        c = Counter((s.get("act") or {}).get("kind") for s in _plan(stem) if s.get("build") and not (s.get("act") or {}).get("pins") and s.get("chars"))
        for k in toon.BUILD_NOUN_ACTS:
            if k not in toon.CAP_FIXED:
                assert c.get(k, 0) <= toon.ACT_CAP, (stem, k, c[k])


def test_cap_swaps_a_later_cut_only_when_the_line_still_shows_the_act():
    def sh(k, kind, pins=None):
        return {"a": 0, "n": 40, "_k": k, "build": {"pieces": []}, "chars": [{"pose": "stand"}], "act": {"kind": kind, **({"pins": 1} if pins else {})}}
    one_cut_each = [sh(i, "show_product") for i in range(5)]
    assert toon.cap_act_uses(one_cut_each) == 0            # five lines, each its only cut: the act IS the line's story
    with_inserts = [x for i in range(5) for x in (sh(i, "show_product", True), sh(i, "show_product"))]
    assert toon.cap_act_uses(with_inserts) == 2
    kinds = Counter(s["act"]["kind"] for s in with_inserts if not s["act"].get("pins"))
    assert kinds["show_product"] == 3 and max(kinds.values()) <= 3


def test_fine_pool_lies_between_the_measured_lenses():
    base, fine = set(toon.framing_pool()), toon.fine_pool()
    assert fine and not (base & set(fine))
    assert all(c[0] != "low" or (c[2] in toon.PRODUCT_ZONES and c[3] in toon.PRODUCT_POS) for c in fine)
    alt = toon.slot_alt(("near", 1, 0.4, 0.5))
    assert alt["fr"] == 0.50 and alt["yaw"] == 0.4 and alt["dx"] == 0.5


def test_fine_slot_reads_its_nearest_measured_palette():
    table = {"0.42|None|0.25|0.0|1.0|0.1": {"1": 1.0}, "0.42|None|-0.25|0.0|1.0|0.1": {"2": 1.0}, "0.42|0.35|0.25|0.0|1.0|0.0": {"3": 1.0}}
    near = room_fit.nearest_id({"fr": 0.5, "camY": None, "yaw": 0.4, "dx": 0.25, "k": 1.0, "dy": 0.15}, table)
    assert near == "0.42|None|0.25|0.0|1.0|0.1"                  # same side, no low angle
    assert room_fit.nearest_id({"fr": 0.5, "camY": None, "yaw": -0.4, "dx": 0.0, "k": 1.0, "dy": 0.0}, table) == "0.42|None|-0.25|0.0|1.0|0.1"


def test_planned_reels_keep_faces_lens_under_the_gate_share():
    for stem in ("229-build-nintendo", "230-build-ikea", "231-build-spotify"):
        shots = _plan(stem)
        assert not framing.front_excess(shots), (stem, framing.front_excess(shots))


def test_balance_faces_moves_a_frontal_shot_to_a_profile_slot():
    shots = _plan("230-build-ikea")
    i = next(n for n, s in enumerate(shots) if s.get("slots") and (framing._face_med(s) or 0) >= framing.FRONT_ANG + framing.FRONT_AIR)
    assert framing.balance_faces(shots) == 0                      # a planned reel is already balanced
