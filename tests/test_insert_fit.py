"""Dec 10: the insert's camera distance and composition come from the product's measured box (pipeline/insert_fit.py); a planned room shot never hides his face (framing.face_angle)."""
import json
from pathlib import Path

from pipeline import framing, insert_fit as fit, toon

ROOT = Path(__file__).resolve().parent.parent


def _plan():
    d = json.loads((ROOT / "content" / "scripts" / "229-build-nintendo.json").read_text(encoding="utf-8"))
    return toon.ah_shots(toon.make_plan(d))


def test_the_table_matches_the_insert_sources():
    assert fit.load().get("src") == fit.source_hash(), "insertrig.ts / products.ts changed: python -m pipeline.insert_fit calibrate"


def test_window_is_the_gate_limits_over_the_gate_frames():
    t = {"combos": {"p|c": {"k0": 1.0, "frames": [{"m": 0.4, "vis": 0.10, "sleeve": 0.0, "arm": 0.3}, {"m": 0.5, "vis": 0.12, "sleeve": 0.0, "arm": 0.3}, {"m": 0.5, "vis": 0.2, "sleeve": 0.0, "arm": 0.3}]}}}
    lo, hi = fit.window("p", "c", t)
    assert abs(lo - 0.5 / fit.CUT_LIM) < 1e-6 and abs(hi - (0.10 / fit.SMALL_LIM) ** 0.5) < 1e-6
    assert fit.k_for("p", "c", t) == round((lo * hi) ** 0.5, 3)
    t["combos"]["p|c"]["frames"][0]["sleeve"] = 0.12      # a sleeve over the product: the composition does not fit
    assert fit.window("p", "c", t) is None
    t["combos"]["p|c"]["frames"][0]["sleeve"] = 0.0
    t["combos"]["p|c"]["frames"][2]["m"] = 1.6      # the product leaves the frame late in the shot: no camera distance inside the window
    assert fit.window("p", "c", t) is None


def test_every_planned_insert_sits_in_its_measured_window_and_none_repeats_within_five():
    shots = _plan()
    ins = [(i, s) for i, s in enumerate(shots) if (s.get("act") or {}).get("pins")]
    assert len(ins) >= 5
    for i, s in ins:
        key, comp = fit.product_key(s), s["act"]["comp"]
        w = fit.window(key, comp)
        if fit.fitting(key):
            assert w, f"insert {i}: {key} / {comp} has no window but other compositions fit"
            assert w[0] <= s["act"]["pinsK"] <= w[1], (i, key, comp, w, s["act"]["pinsK"])
    for a, (i, s) in enumerate(ins):
        for j, s2 in ins[a + 1:]:
            if j - i <= toon.INSERT_COMP_GAP and s["act"]["comp"] == s2["act"]["comp"]:      # only when the product fits no other composition, and then on the other table tone
                assert s["act"].get("pinsTop") != s2["act"].get("pinsTop"), (i, j)


def test_a_composition_that_cannot_fit_a_product_is_not_offered():
    for key in fit.KINDS:
        got = fit.fitting(key)
        assert all(fit.window(key, c) for c in got)
        assert set(got) <= set(fit.COMPS)


def test_no_planned_room_shot_hides_his_face():
    for i, s in enumerate(_plan()):
        for f in framing.PROBE_AT:
            a = framing.face_angle(s, f)
            assert a is None or a <= framing.FACE_LIMIT, (i, f, a)


def test_the_face_model_follows_the_acts_facing_side():
    from pipeline import facemap
    right, left = {"act": {"kind": "play_game"}, "alt": {"yaw": 0.6}}, {"act": {"kind": "play_game"}, "alt": {"yaw": -0.6}}
    assert facemap.facing_of(right) == -facemap.facing_of(left) != 0


def test_unreadable_insert_flips_the_tone_once_then_changes_composition():
    from pipeline import quality_gates as qg
    shots = _plan()
    i = next(n for n, s in enumerate(shots) if (s.get("act") or {}).get("pins") and toon.next_insert_comp(shots, n, avoid=[s["act"]["comp"]]) != s["act"]["comp"])      # (an insert whose product has no other free composition has nothing to change to)
    f = [{"rule": "product_unreadable", "shot": i, "frame": shots[i]["a"] + 10, "detail": "x"}, {"rule": "product_unreadable", "shot": i, "frame": shots[i]["a"] + 20, "detail": "x"}]
    tone, comp = shots[i]["act"].get("pinsTop"), shots[i]["act"]["comp"]
    done = qg.autofix(shots, {"fails": f, "heads": {}})
    assert shots[i]["act"].get("pinsTop") != tone and shots[i]["act"]["comp"] == comp and len(done) == 1      # two frames of one shot = ONE flip (two flips cancelled out)
    qg.autofix(shots, {"fails": f, "heads": {}})
    assert shots[i]["act"]["comp"] != comp      # still unreadable on the other tone: another composition (with its own planned distance)
    assert "pinsK" in shots[i]["act"] or not fit.fitting(fit.product_key(shots[i]))


def test_a_flat_composition_is_left_out():
    fr = lambda flat: [{"m": 0.4, "vis": 0.3, "sleeve": 0.0, "arm": 0.3, "flat": flat}, {"m": 0.4, "vis": 0.3, "sleeve": 0.0, "arm": 0.3, "flat": flat}, {"m": 0.4, "vis": 0.3, "sleeve": 0.0, "arm": 0.3}]
    t = {"combos": {"p|two_hands": {"k0": 1.0, "frames": fr(0.2)}, "p|side34": {"k0": 1.0, "frames": fr(0.52)}}}
    assert fit.window("p", "two_hands", t) and fit.window("p", "side34", t) is None
    assert fit.window("p", "side34", t, strict=False)      # the last resort keeps it
    assert fit.fitting("p", t) == ["two_hands"]


def test_no_planned_insert_uses_a_measured_flat_composition():
    for i, s in enumerate(_plan()):
        if (s.get("act") or {}).get("pins"):
            c = (fit.load().get("combos") or {}).get(f"{fit.product_key(s)}|{s['act']['comp']}") or {}
            if fit.fitting(fit.product_key(s)):
                assert max(float(f.get("flat") or 0) for f in c.get("frames", [])[:2]) <= fit.FLAT_MAX, (i, s["act"]["comp"])


def test_the_deck_window_uses_the_clouds_own_measurement():
    """Dec 11 (cloud 48761807554, Nintendo shot 3: product_small 0.143): the table said 0.216 at the deck's 60% frame at k 1.285; the cloud measured 0.143 (vbox 0.861 / 0.639). The combo carries the worse of both per frame:
    the planner now picks the nearer lens, which on the cloud's own numbers gives vis >= 0.155 and a box inside the 0.97 frame limit"""
    from pipeline import insert_fit
    assert insert_fit.fitting("prod_deck") == ["shoulder"]
    k = insert_fit.k_for("prod_deck", "shoulder")
    assert k < 1.285
    assert 0.143 * (1.285 / k) ** 2 >= 0.155 and 0.861 * 1.285 / k <= 0.955
