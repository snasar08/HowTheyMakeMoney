"""WORLD w28: the camera-height spread of look-alike shots (from HANDS H17) and the stronger carry / place work motion"""
from pipeline import shot_search as ss
from pipeline import world_format as wf


def c(bg, h, pos="C", size="mid"):
    return {"bg": bg, "h": h, "pos": pos, "size": size}


def test_el_deg_tiers():
    assert wf.el_deg(c("tower", "low")) < 0 < wf.el_deg(c("tower", "eye")) < 6 < 18 < wf.el_deg(c("tower", "high")) < 21
    assert wf.el_deg(c("sky", "low")) < wf.el_deg(c("tower", "low"))


def test_el_apart_only_high_vs_flat():
    assert wf.el_apart(c("a", "high"), c("a", "eye")) and wf.el_apart(c("a", "high"), c("a", "low"))
    assert not wf.el_apart(c("a", "eye"), c("a", "low")) and not wf.el_apart(c("a", "eye"), c("sky", "low"))


def test_spread_puts_cameras_12_degrees_apart_first():
    ranked = [c(b, h, p) for b in ("tower", "hill", "city") for h in ("eye", "low", "high") for p in ("L", "C", "R")]
    avoid = [c("factory", "eye", "L")]
    out = ss.spread(ranked, avoid, 5)
    assert all(wf.el_apart(x, avoid[0]) for x in out[:3])


def test_work_motion_is_strong_at_every_phase():
    import math
    src = open("toon/src/videos/afterhour/char.ts", encoding="utf-8").read()
    assert "0.11 * Math.sin(t * 7)" in src and "0.11 * sw" in src
    for amp in (0.11,):      # the gate's 5 samples over 0.6 s (LIMB_MIN 0.15)
        worst = min(sum(abs(amp * (math.sin(7 * (k / 360 * 2 * math.pi / 7 + (i + 1) * 0.15)) - math.sin(7 * (k / 360 * 2 * math.pi / 7 + i * 0.15)))) for i in range(4)) for k in range(360))
        assert worst >= 0.15
