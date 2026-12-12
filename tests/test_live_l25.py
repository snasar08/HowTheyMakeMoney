"""Dec 11 (LIVE IT L25, L24 cloud 48917296112 = 29 fails): the exact act-time scan + repair (pipeline/scan_fix.py), the mocap suit only on an acting line, the lowered phone / slap hands, the solo-wide picture, the product rules in the probe scan."""
import copy
import json
from pathlib import Path

from pipeline import act_motion, framing_rules as fr, scan_fix, toon

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "toon" / "src" / "videos" / "afterhour"


def _row(idle_from=None, prod_bad=()):
    return {f"{t / 10:.1f}": {"i": 1 if idle_from is not None and t / 10 >= idle_from else 0, "p": 1 if t / 10 in prod_bad else 0} for t in range(7, 66)}


def _shot(**kw):
    s = {"a": 0, "n": 48, "build": True, "chars": [{"pose": "stand"}], "act": {"kind": "post_video"}, "t0": 0, "pic": "wide", "insert": True, "wr": {"a": -0.9, "k": 0.85, "h": 1.0, "sx": 0.5}, "pk": 0}
    s.update(kw)
    return s


def test_mocap_suit_only_answers_an_acting_line():
    assert not toon.live_act_fits_line("mocap_suit", "Within months, it is the highest-rated talk show in Chicago.")      # oprah 10
    assert not toon.live_act_fits_line("mocap_suit", "In 2003 you win a Forbes first: the first Black woman billionaire.")      # oprah 16
    assert toon.live_act_fits_line("mocap_suit", "You act in your first movie, and the scene is filmed in motion capture.")
    assert toon.live_act_fits_line("mocap_suit", "")      # (no line known = no opinion)
    from pipeline import quality_gates as qg
    assert "mocap_suit" in qg.LINE_GATED_ACTS


def test_no_gate_reel_plays_a_mocap_suit_on_a_line_that_is_not_about_acting():
    for r in ("messi", "taylor", "jokic", "oprah"):
        for s in json.loads((ROOT / "ci" / "gate_props" / f"{r}.json").read_text(encoding="utf-8"))["ah"]["shots"]:
            if (s.get("act") or {}).get("kind") == "mocap_suit":
                assert toon.live_act_fits_line("mocap_suit", str(s.get("line") or "")), (r, s.get("line"))


def test_scan_rows_clean_and_best_start():
    s = _shot()
    r = _row(idle_from=1.3)      # idle at every act time from 1.3 s on (oprah 3 on the a -0.9 wide)
    assert not scan_fix.clean(s, r, 1.0) and scan_fix.best_start(s, r) is None or scan_fix.best_start(s, r) == 0.0
    assert scan_fix.best_start(s, _row()) == 0.0      # a clean row keeps the take where it is
    s["t0"] = 90      # 3.0 s
    assert scan_fix.best_start(s, _row()) == 3.0
    r2 = {k: dict(v) for k, v in _row().items()}
    for k in ("3.0", "3.1", "3.2", "3.3", "3.4", "3.5"):
        r2[k]["i"] = 1      # a hole of idle act time round the current start: the take moves to the nearest clean start (0.45 s away from the other cuts of the act)
    st = scan_fix.best_start(s, r2)
    assert st is not None and not scan_fix.clean(s, r2, 3.0) and scan_fix.clean(s, r2, st)
    assert scan_fix.best_start(s, r2, avoid=(st,)) not in (None, st)


def test_insert_product_rules_are_part_of_the_scan():
    pins = _shot(act={"kind": "guitar", "pins": 1, "obj": "guitar"}, pic=None, insert=True)
    pins.pop("pic")
    ok = {"t": 3.0, "ip": 0, "pv": 0.3, "bx": [-0.5, -0.5, 0.5, 0.5], "bl": 0.3, "pc": 6, "sl": 0.0, "ar": 0.2}
    assert not scan_fix._bad_prod(ok)
    for k, v in (("pv", 0.084), ("bx", [-0.543, -0.973, 0.515, 0.733]), ("bl", 0.54), ("pc", 2), ("sl", 0.2), ("ar", 0.6)):      # taylor 5: 8.4% visible, the box on the bottom edge, one plain face 53%
        assert scan_fix._bad_prod({**ok, k: v}), k
    rows = scan_fix.rows_of([{"t": 3.0, "ip": 0, "pv": 0.084, "bx": [-0.5, -0.5, 0.5, 0.5], "bl": 0.3, "pc": 6}, {"t": 3.1, "ip": 0, "pv": 0.3, "bx": [-0.5, -0.5, 0.5, 0.5], "bl": 0.3, "pc": 6}])
    assert rows["3.0"]["p"] == 1 and rows["3.1"]["p"] == 0
    r = {f"{t / 10:.1f}": {"i": 0, "p": 1 if 30 <= t <= 45 else 0} for t in range(7, 66)}
    pins["n"], pins["t0"] = 30, 100      # frames at 25 % / 60 % of the cut: 3.6 s / 4.0 s: inside the bad product window
    assert not scan_fix.clean(pins, r, 3.33) and scan_fix.best_start(pins, r) is not None


def test_the_exact_row_is_used_only_for_the_camera_it_was_scanned_with():
    s = _shot()
    s["_row"], s["_row_sig"] = _row(idle_from=1.3), scan_fix.sig(s)
    assert act_motion.row_for("post_video", s)["2.0"] == 3 and act_motion.row_for("post_video", s)["1.0"] == 0
    assert act_motion.idle_at("post_video", 2.0, pic="wide", shot=s)
    s2 = copy.deepcopy(s)
    s2["wr"] = {"a": 0.42, "k": 0.872, "h": 1.0, "sx": 0.0}      # another camera: the stale row is dropped
    assert not act_motion.row_for("post_video", s2) or act_motion.row_for("post_video", s2) != {t: (3 if v["i"] else 0) for t, v in s["_row"].items()}
    s3 = copy.deepcopy(s)
    s3["t0"], s3["act"] = 77, {**s["act"], "off": 1.0}      # (the take's start is not part of the camera)
    assert scan_fix.sig(s3) == scan_fix.sig(s)


def test_a_candidate_camera_may_not_break_a_plan_rule_but_idle_plan_is_ignored(monkeypatch):
    from pipeline import quality_gates as qg
    monkeypatch.setattr(qg, "plan_keys", lambda shots, plan: {("act_idle_plan", 3), ("wide_repeat", 5)})
    assert scan_fix.plan_keys([], {}) == {("wide_repeat", 5)}


def test_gate_job_runs_the_scan_repair_before_the_gate_stills():
    src = (ROOT / "ci" / "run_gate.py").read_text(encoding="utf-8")
    assert 'job.get("scan_fix", True)' in src and "sf.repair(pj" in src
    assert src.index("sf.repair(pj") < src.index('frames = job.get("frames", "auto")')
    wf = (ROOT / ".github" / "workflows" / "style-gate.yml").read_text(encoding="utf-8")
    assert "scan_fix.json" in wf


def test_probe_scan_carries_the_insert_product_rules():
    ts = (SRC / "probe.ts").read_text(encoding="utf-8")
    assert "const productStats = ()" in ts and "r.pv = q ? q.vis : -1" in ts and "r.bl = q ? q.blank : 0" in ts and "r.sl = q ? q.sleeve : 0" in ts


def test_phone_and_slap_hands_work_under_his_chin():
    cr = (SRC / "acts" / "creator.ts").read_text(encoding="utf-8")
    assert "hangs from the SHOULDERS" in cr and "-0.33 + 0.07 * Math.cos(s)" in cr      # post_video (L26: the phone is HELD in both hands, centre 0.33 m under the shoulders: both hands below the head ellipse, nothing pointed)
    lv = (SRC / "acts" / "live.ts").read_text(encoding="utf-8")
    assert "0.85 + 0.6 * o[1]" in lv and "slap_card" in lv
    assert fr.pic_banned("mid", "slap_card") and not fr.pic_banned("wide", "slap_card")


def test_an_act_whose_only_legal_picture_is_the_wide_may_take_wides_past_the_reel_cap():
    """serena 10 - 12 (paint_banner: face + mid banned): the third cut of its line had no picture left once the reel's wides were spent; L24 excluded serena from the look-repeat test instead"""
    plan = toon.make_plan(json.loads((ROOT / "content" / "scripts" / "227-live-serena.json").read_text(encoding="utf-8")))
    shots = toon.ah_shots(plan, search=False)
    assert not toon.look_repeat_errors(shots)
    pb = [s for s in shots if (s.get("act") or {}).get("kind") == "paint_banner"]
    assert pb and any(s.get("pic") == "wide" for s in pb)


def test_top_down_fix_has_enough_steps_from_the_planned_camera_to_the_floor():
    s = copy.deepcopy(next(x for r in ("taylor", "jokic", "oprah") for x in json.loads((ROOT / "ci" / "gate_props" / f"{r}.json").read_text(encoding="utf-8"))["ah"]["shots"] if (x.get("act") or {}).get("kind") == "count_cash" and x.get("chars") and not x.get("pic") and not x.get("insert")))
    s["alt"] = {"k": 0.6, "yaw": -0.6, "dy": 0.3, "dx": -0.4}
    assert fr.act_top_down_bad(s) and fr.fix_shot(s) and not fr.act_top_down_bad(s)
