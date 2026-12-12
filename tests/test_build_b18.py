"""BUILD B18 (cloud 48946569671, B17 = 9 fails: nintendo same_zone, ikea card_over_sign, spotify same_zone): every lens the planner keeps is judged by the gate's whole list, the planner's model of the background is not trusted down to the gate limit."""
import json

from pipeline import framing, plan_pix, quality_gates as qg, repeat_check as rc, room_fit, toon

IKEA15 = json.loads('{"a": 707, "n": 38, "set": "buildroom", "view": "wide", "chars": [{"look": {"body": "#ffda1a", "legs": "#0058a3", "hat": "hair", "hair": "#2a1d14", "skin": "#c68642", "text": "IKEA", "flat": true}, "at": [0, 0, 0], "pose": "stand", "expr": "smile"}], "cards": [{"text": "60", "kind": "screen", "sub": "COUNTRIES", "at": [0.3, 2.47, -0.6], "w": 1.4}], "things": [], "build": {"pieces": []}, "act": {"kind": "push_button"}, "alt": {"k": 1.0, "yaw": -0.5, "dy": -0.35, "dx": 0.0, "fr": 0.58}, "aisle": true, "slots": [{"k": 1.0, "yaw": -0.5, "dy": -0.35, "dx": 0.0, "fr": 0.58}], "slot": 0, "tried": [], "noBystanders": true}')


def test_the_b17_aisle_lens_failed_its_own_model():
    assert framing.act_text_ok(IKEA15) is False      # the board sat under the '60' card (measured y 0.657, model 0.654)
    assert framing.act_text_ok(dict(IKEA15, alt=dict(IKEA15["alt"], fr=0.5))) is True      # B16's lens


def test_aisle_fit_keeps_the_acts_text_off_the_card():
    al = toon.aisle_fit(IKEA15, 0.58)
    assert al["dy"] == -0.35 and abs(al["yaw"]) == 0.5      # still a down-the-aisle lens
    assert framing.face_ok(dict(IKEA15, alt=al))
    assert al != IKEA15["alt"]


def test_rescue_unfit_replaces_a_lens_that_breaks_a_hard_fit_and_leaves_the_rest():
    shots = [dict(IKEA15)]
    assert toon.rescue_unfit(shots) == 1
    assert framing.act_text_ok(shots[0]) and shots[0]["slots"][0] == shots[0]["alt"] and shots[0].get("aisle")
    assert toon.rescue_unfit(shots) == 0      # nothing left to rescue


def test_the_models_background_margin_covers_the_two_underread_pairs():
    assert room_fit.MARGIN >= 0.06
    assert rc.ZONE_BG - room_fit.MARGIN < 0.642      # nintendo229 14 vs 18: model 0.642, gate 0.74
    assert rc.ZONE_BG - room_fit.MARGIN < 0.663      # spotify231 9 vs 13: model 0.663, gate 0.71
    assert rc.ZONE_BG == 0.70      # the gate itself is not loosened or tightened


def test_check_zone_takes_the_planners_stricter_threshold_and_the_gate_default_is_unchanged(tmp_path):
    import inspect
    assert inspect.signature(qg.check_zone).parameters["thresh"].default is None
    assert plan_pix.ZONE_PAD > 0
    assert inspect.signature(plan_pix.gate_fails).parameters["zone_pad"].default == plan_pix.ZONE_PAD


def _shot(kind, alt, **kw):
    s = {"a": 0, "n": 48, "t0": 0, "set": "buildroom", "view": "ms", "build": {"pieces": []}, "act": {"kind": kind}, "chars": [{"at": [0, 0, 0], "pose": "stand"}], "alt": alt, "slots": [dict(alt)]}
    s.update(kw)
    return s


def test_act_swap_candidates_are_judged_by_the_whole_plan_fit(monkeypatch):
    a = {"k": 1.4, "yaw": -0.4, "dy": 0.0, "dx": 0.5, "fr": 0.3}
    shots = [_shot("sand_wood", a), _shot("place_model", a, cards=[{"kind": "screen", "text": "500+"}]), _shot("cut_ribbon", a)]
    monkeypatch.setattr(framing, "palette_clash", lambda *x, **k: True)
    assert toon.act_swap_candidates(shots, 1) == []      # a swapped-in shot that repeats the measured background of a neighbour is never offered
    monkeypatch.setattr(framing, "palette_clash", lambda *x, **k: False)
    monkeypatch.setattr(framing, "near_close", lambda *x, **k: True)
    assert toon.act_swap_candidates(shots, 1) == []


def test_b19_head_box_and_face_angle_are_memoised_and_follow_the_shot():
    """Dec 12 (B19, cloud 48951705861: the ikea230 plan stage took 1076 s, the plan repair had no time left): head_box / face_angle are memoised on what the model reads; a changed lens is a new key"""
    from pipeline import framing
    d = json.loads((__import__("pathlib").Path(__file__).resolve().parents[1] / "content/scripts/230-build-ikea.json").read_text(encoding="utf-8"))
    from pipeline import toon
    s = next(o for o in toon.ah_shots(toon.make_plan(d), search=False) if o.get("build") and o.get("alt") and o.get("chars") and framing.head_box(o))
    a = framing.head_box(s)
    assert framing.head_box(dict(s)) == a and framing.head_box(s) == a
    b = framing.head_box(dict(s, alt={**s["alt"], "yaw": -s["alt"].get("yaw", 0.4) - 0.3}))
    assert b != a
    assert framing.model_key(dict(s, slots=[1], tried=[2], slot=3)) == framing.model_key(s)
