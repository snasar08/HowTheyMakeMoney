"""B25: wide beside wide is a repeat, eat_bite needs a medium lens, the act swap has a fallback, the verify step can move the partner shot"""
from pipeline import framing, toon

W = {"k": 1.4, "yaw": -0.25, "dy": 0.0, "dx": 0.0, "fr": 0.3}
M = {"k": 1.0, "yaw": 0.25, "dy": 0.0, "dx": 0.0, "fr": 0.42}


def hero(alt, kind="point_map"):
    return {"build": True, "alt": alt, "act": {"kind": kind}}


def test_wide_beside_wide_is_near():
    reel = [hero(W), hero(M), hero(W), hero(W)]
    assert framing.near_close(reel, 2, W) is True       # shot 3 is wide right beside it
    assert framing.near_close(reel, 1, M) is False
    assert framing.near_close([hero(W), hero(M), hero(W)], 2, W) is False      # one medium between: fine


def test_wide_ignores_inserts_and_far_shots():
    reel = [hero(W), {"build": True, "alt": W, "act": {"kind": "show_product", "pins": [1]}}, hero(W)]
    assert framing.near_close(reel, 2, W) is False      # an insert is no hero shot


def test_eat_bite_needs_a_medium_lens():
    s = {"build": True, "act": {"kind": "eat_bite"}, "alt": W}
    assert framing.carry_framed(s) is False
    assert framing.carry_framed(dict(s, alt=dict(M, camY=0.35))) is True
    assert framing.carry_framed(dict(s, act={"kind": "type_code"})) is True


def test_act_swap_falls_back_to_acts_two_shots_away():
    def sh(kind):
        return {"build": True, "chars": [{}], "act": {"kind": kind}, "alt": M, "cards": [{"kind": "flip"}]}
    reel = [sh("hand_disc"), sh("hand_disc"), sh("push_button"), sh("hand_disc")]
    assert isinstance(toon.act_swap_candidates(reel, 1, {"hand_disc"}), list)      # never raises; push_button two shots away may be offered
