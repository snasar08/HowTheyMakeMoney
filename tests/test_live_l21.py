"""Dec 11 (LIVE IT L21, cloud 48869635508: oprah 8 of 21 shots = standing with one arm raised, smiling): every LIVE act keeps the hands WORKING a thing for the whole usable window (loops, no celebration tail),
the planner never needs an idle cut, and the calibration frame is after the hero has walked in."""
import json
import re
from pathlib import Path

from pipeline import act_motion, quality_gates as qg

ROOT = Path(__file__).resolve().parent.parent
ACTS = ROOT / "toon" / "src" / "videos" / "afterhour" / "acts"
REELS = ("messi", "taylor", "jokic", "oprah")


def _t(n):
    return (ACTS / n).read_text(encoding="utf-8")


def test_no_live_act_ends_in_a_cheer_or_fist_pump():
    live, cr = _t("live.ts"), _t("creator.ts")
    assert "cheerT" not in live and "both fists pump on" not in live and "fist pump goes on" not in live
    assert "CY = 3.2" in live and "polish" in live      # raise_trophy: lift / pump / lower / polish, repeated
    assert "const T1 = 1.0, PG = 2.2, WR = 1.4;" in live      # sign_at_desk: page after page, seated
    assert "PER = 2.6" in cr and "ce = seg(t, TAP + 0.7" not in cr      # post_video: tap POST, heart, swipe, repeat
    assert "const ex = Math.sin(PI * seg(t % 1.3, 0.15, 1.1)) ** 2;" in cr      # sing_stage: the mic goes out to the crowd every 1.3 s (L24: was every 2 s, 0.5 s long)


def test_count_cash_and_point_map_never_run_out_of_work():
    c3, b = _t("sports3.ts"), _t("build.ts")
    assert "nAll % NB" in c3 and "const live = t > T0 - 0.05;" in c3      # lap after lap of bills
    assert "[1.55, 1.4, -0.28]" in b and "SWEEP" not in b      # 10 pins pressed in by hand, no empty-hand pointing sweep


def test_sit_work_window_has_no_standing_end():
    from pipeline import act_judge as aj
    w, lo, hi, st = aj.SIT_WORK["sign_at_desk"]
    assert hi >= 6.5 and st >= 6.5


def test_calibration_frame_is_configurable_for_walk_in_acts():
    s = Path(act_motion.__file__).read_text(encoding="utf-8")
    assert 'CAL_AT = int(os.environ.get("CAL_AT", "2"))' in s and "i * 200 + at" in s and "CAL_AT_KIND.get(kind, CAL_AT)" in s


def test_worked_acts_have_a_moving_window_in_the_table():
    t = act_motion.load()
    for kind in ("post_video", "slap_card", "raise_trophy", "sign_at_desk", "count_cash", "sing_stage", "point_map"):
        row = t[kind]
        assert sum(1 for v in row.values() if int(v) == 0) >= 20, kind      # at least 2 s of act time where the act moves in every picture kind


def test_replanned_reels_have_no_plan_fail_and_no_idle_cut():
    for r in REELS:
        d = json.loads((ROOT / "ci" / "gate_props" / f"{r}.json").read_text(encoding="utf-8"))
        sh = d["ah"]["shots"]
        assert not qg.check_plan(sh, True, len(d["plan"].get("live_zones") or [])), r
        assert not [i for i, s in enumerate(sh) if act_motion.bad(s)], r
