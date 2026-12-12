"""BUILD B17: place_model's facing mirrors with the camera (hero_small model), hero_big in the planner, push_button's free hand works, a measured repeat is cured by another act (plan-level re-solve ported from HANDS H21)."""
from pathlib import Path

from pipeline import facemap, framing, shot_search as ss, toon

ROOT = Path(__file__).resolve().parent.parent


def _shot(kind, yaw=-0.4, **kw):
    s = {"a": 0, "n": 48, "t0": 0, "set": "buildroom", "view": "ms", "build": {"pieces": []}, "act": {"kind": kind}, "chars": [{"at": [0, 0, 0], "pose": "stand"}],
         "alt": {"k": 1.4, "yaw": yaw, "dy": 0.0, "dx": 0.5, "fr": 0.3}, "slots": [{"k": 1.4, "yaw": yaw, "dy": 0.0, "dx": 0.5, "fr": 0.3}]}
    s.update(kw)
    return s


def test_place_model_turns_away_from_the_camera_like_the_act():
    assert facemap.facing_of(_shot("place_model", yaw=-0.4)) == 0.55      # acts/build.ts: sd = +1 for a camera on his left
    assert facemap.facing_of(_shot("place_model", yaw=0.25)) == -0.55      # ikea230 shot 13: modelled head x -0.49, measured -0.34
    assert facemap.facing_of(_shot("push_button", yaw=0.25)) == 0.55      # the other acts keep their constant facing


def test_hero_big_is_the_gates_hero_small_from_the_plan():
    s = _shot("place_model", yaw=0.25)
    h = framing.shot_head(s)
    assert framing.hero_big(s) == (h[2] >= framing.HERO_MIN_R)
    assert framing.HERO_MIN_R * framing.HERO_PCT_PER_R > 40.0      # the gate's MIN_HERO, with air
    assert framing.hero_big(dict(s, cam=[0, 0, 0])) is True      # an explicit camera is not modelled
    assert framing.hero_big(_shot("open_door")) is True


def test_push_button_free_hand_stacks_parcels():
    src = (ROOT / "toon/src/videos/afterhour/acts/build.ts").read_text(encoding="utf-8")
    body = src[src.index("const push_button"):src.index("const sand_wood")]
    assert "stack" in body and 'armW(hero, "l", lerpV(rest(hero, "l"' in body and "held" in body


def test_act_swap_is_another_act_that_fits_and_not_a_forbidden_one():
    lens = lambda yaw, dx, fr: {"k": 1.0, "yaw": yaw, "dy": 0.1, "dx": dx, "fr": fr}      # (B18: a swapped-in shot must also fit the plan, so the neighbours do not share the shot's lens)
    shots = [_shot("sand_wood", alt=lens(0.6, -0.5, 0.58)), _shot("place_model", cards=[{"kind": "screen", "text": "500+"}]), _shot("cut_ribbon", alt=lens(0.25, 0.0, 0.5))]
    shots[0]["slots"], shots[2]["slots"] = [dict(shots[0]["alt"])], [dict(shots[2]["alt"])]
    got = toon.act_swap_candidates(shots, 1)
    assert got and all(c["act"]["kind"] in ("hand_disc", "watch_counter", "cut_ribbon") for c in got)
    assert all(c["act"]["kind"] != "cut_ribbon" for c in got)      # the neighbour's act
    assert all(framing.face_ok(c) is not False for c in got)
    only = toon.act_swap_candidates(shots, 1, forbid_acts=("hand_disc", "watch_counter"))
    assert not only      # cut_ribbon is a neighbour's, the others are forbidden: the line's own act stays
    assert toon.act_swap_candidates([_shot("carry_in")], 0) == []      # the line's own story acts are never swapped


def test_repair_asks_variants_for_act_swaps_with_the_measured_partners_barred():
    v = ss.build_variants_fn({})
    assert v.acts is False and v.forbid == {}
    src = (ROOT / "pipeline/shot_search.py").read_text(encoding="utf-8")
    assert "variants.acts = True" in src and "variants.forbid[b]" in src
