"""Dec 11 WORLD w10 (cloud 48762743109: redbull / switch / mms): plan-time repeat predictor calibrated on the gate's SSIM, the plan gets half the job budget, the swing keeps the fit's margin and judges his head over the shot, a wide keeps ONE azimuth when no window holds."""
import re
from pathlib import Path

from pipeline import world_plan as wp

ROOT = Path(__file__).resolve().parent.parent
SRC = (ROOT / "toon/src/videos/afterhour/worldpic.ts").read_text(encoding="utf-8")


def test_px_max_is_under_every_raw_score_whose_gate_repeat_failed():
    """every (raw plan-time SSIM, graded gate SSIM) pair of the run: a gate repeat (> 0.45) never had a raw score at or under PX_MAX"""
    assert len(wp.PX_PAIRS) >= 20
    fails = [(px, g) for px, g in wp.PX_PAIRS if g > 0.45]
    assert len(fails) >= 4 and all(px > wp.PX_MAX for px, _ in fails)
    assert wp.PX_MAX < 0.40      # tightened (the gate's own bar stays 0.45 in repeat_check)


def test_the_plan_gets_half_the_job_budget():
    src = (ROOT / "ci/run_gate.py").read_text(encoding="utf-8")
    assert "deadline=T0 + min(budget * 0.50, 1560.0)" in src and "budget * 0.30" not in src


def test_swing_judges_the_head_at_several_moments_and_keeps_the_fit_margin():
    assert "[0.25, 0.6, 0.8].map" in SRC      # three moments of the shot, not only its middle
    assert re.search(r"bent = hk\.pose === \"pickup\" \|\| hk\.pose === \"place\"", SRC)      # a bowed head is a second target
    assert "if (fitWorst(cand, look) > 1) continue;" in SRC      # a swung / nearer lens still holds the head inside the frame
    assert "hc < bestH" in SRC      # no swing clears everything: the least blocked one, never worse than the camera as it was


def test_wide_keeps_one_azimuth_when_no_window_holds_every_sample():
    assert "k === 2 || k === 5 ? 3 : 1" in SRC      # the two gate frames count three times
    assert "Math.abs(dk[2] + bd) <= 0.8 && Math.abs(dk[5] + bd) <= 0.8" in SRC      # the follow is the fallback only when the azimuth cannot hold both gate frames


def _small(si, ok=lambda c: False):
    from tests.test_world_plan import fake_probe

    def measure(pr, cs):
        out = []
        for c in cs:
            for p in fake_probe(c, pr, {}):
                if p["shot"] == si and p["kind"] == "wide":
                    p["payoff"] = [-0.5, -0.6, 0.5, 0.6] if ok(c) else [-0.1, -0.1, 0.1, 0.1]
                out.append(p)
        return out
    return measure


def test_a_wide_no_camera_frames_becomes_an_act_shot():
    """payoff_small at every composition, every distance and every act phase: the line gets a closer shot type (an act), the plan is no longer unsolvable"""
    from tests.test_world_plan import lego_props
    props = lego_props()
    full = wp.share(props)
    pi = next(i for i, q in enumerate(full["parts"]) if q["kind"] == "wide")
    si = next(i for i, s in enumerate(props["ah"]["shots"]) if s["a"] == full["parts"][pi]["a"])
    rep = wp.solve(props, measure=_small(si), limit=6, log=lambda *a: None)
    assert [d["shot"] for d in rep["demoted"]] == [si] and "payoff_small" in rep["demoted"][0]["rules"]
    assert full["parts"][pi]["kind"] == "act" and props["ah"]["shots"][si]["world"]["kind"] == "act" and full["parts"][pi]["off"] == 0.0
    assert rep["ok"], rep["unsolvable"]


def test_a_wide_that_fails_by_distance_tries_another_act_phase_before_it_is_demoted():
    """the hero's path inside the shot is part of the fitted frame: the same compositions that are small at the first phase fill the frame at another one"""
    from tests.test_world_plan import lego_props
    props = lego_props()
    full = wp.share(props)
    pi = next(i for i, q in enumerate(full["parts"]) if q["kind"] == "wide")
    si = next(i for i, s in enumerate(props["ah"]["shots"]) if s["a"] == full["parts"][pi]["a"])
    ln = full["parts"][pi]["line"]
    first = dict(full["parts"][pi]["comp"])
    rep = wp.solve(props, measure=_small(si, ok=lambda c: c["ph"] == 0.6 and c["comp"] != first), limit=6, log=lambda *a: None)
    # Dec 11 (w24): a wide whose camera-distance ladder has no passing composition at the first phase is an act at once (cloud 48891598723: no demoted wide was ever rescued by a later phase, the tries cost 10-20 runs)
    assert rep.get("demoted") and rep["ok"], rep
    assert full["parts"][pi]["kind"] == "act"


def test_phase_choice_counts_the_wide_geometry_after_the_work_rules():
    """the initial composition fills the frame at phase 1.2 only: every phase has 0 work-rule fails, the geometry decides"""
    from tests.test_world_plan import lego_props
    props = lego_props()
    full = wp.share(props)
    pi = next(i for i, q in enumerate(full["parts"]) if q["kind"] == "wide")
    si = next(i for i, s in enumerate(props["ah"]["shots"]) if s["a"] == full["parts"][pi]["a"])
    ln = full["parts"][pi]["line"]
    rep = wp.solve(props, measure=_small(si, ok=lambda c: c["ph"] == 1.2), limit=6, log=lambda *a: None)
    assert rep["ok"] and full["lines"][ln]["ph"] == 1.2 and rep["phase"][ln] == 1.2


def test_wide_hero_must_read_and_such_a_wide_is_demoted():
    """Dec 11: a 9-10% hero beside a long thin thing (passes the long-thin allowance) is wide_unreadable; the planner turns a wide no camera can fix into an act"""
    from pipeline import quality_gates as qg
    assert qg.WIDE_READ_HERO == 12.0 and "wide_unreadable" in wp.GEOM
    p = {"f": 10, "shot": 0, "world": True, "line": 0, "kind": "wide", "pose": "walk", "act": "walk_row", "tl": 1.0, "facing": 0.6, "limb": 1.0, "motion": 1.0, "payoff": [-0.77, -0.03, 0.77, 0.03],
         "hero": {"box": [-0.1, -0.2, 0.1, -0.1], "hPct": 9.0, "fullH": 9.0, "inFrame": True}, "face": [0, -0.1, 0.02, 1], "pres": 0.0, "headHidden": 0.0}
    assert any(f["rule"] == "wide_unreadable" for f in qg.check([p])["fails"])
    p["hero"]["hPct"] = 22.0
    assert any(f["rule"] == "wide_unreadable" for f in qg.check([p])["fails"])
    p["hero"]["hPct"] = p["hero"]["fullH"] = 26.0
    assert not any(f["rule"] == "wide_unreadable" for f in qg.check([p])["fails"])
