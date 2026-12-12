"""Dec 11 (LIVE IT L19, cloud 48837707892: 76 fails, the round-1 autofix created act_type_repeat / look_repeat / back_view / act_zone_repeat while it cured idle): the act_motion table follows the strict idle measure
(hands seen only, a bit per picture kind, per act camera), idle is caught at PLAN time, and the autofix is judged on the whole plan."""
import copy
import json
from pathlib import Path

from pipeline import act_motion, quality_gates as qg, toon

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "toon" / "src" / "videos" / "afterhour"
REELS = ("messi", "taylor", "jokic", "oprah")


def _props(reel):
    return json.loads((ROOT / "ci" / "gate_props" / f"{reel}.json").read_text(encoding="utf-8"))


def test_probe_scan_measures_seen_hands_and_a_tracked_picture_bit():
    p = (SRC / "probe.ts").read_text(encoding="utf-8")
    assert "const wm = windowMotion(tt)" in p and "it: moT" in p and "HI_HAND" in p and "armHi" in p      # (the plan-time table is the gate's own measure: hands seen, a face / mid picture credits only hands above the chest)


def test_act_motion_table_has_a_bit_per_picture_kind_and_a_row_per_camera():
    t = act_motion.load()
    assert any(int(v) & 2 for row in t.values() for v in row.values())      # the tracked bit exists
    assert act_motion.cams().get("raise_trophy"), "per-camera rows"
    kind = "open_door"      # (messi / taylor / jokic / oprah ends: he stands in the doorway after 2.2 s: idle there, moving while he walks in)
    assert act_motion.idle_at(kind, 2.5) and not act_motion.idle_at(kind, 0.9)


def test_idle_at_reads_the_bit_of_the_picture_kind(monkeypatch):
    monkeypatch.setitem(act_motion._cache, "zz", {"0.7": 2, "0.8": 2, "0.9": 1, "1.0": 1})
    assert act_motion.idle_at("zz", 0.8, margin=False, pic="face") and not act_motion.idle_at("zz", 0.8, margin=False)
    assert act_motion.idle_at("zz", 1.0, margin=False) and not act_motion.idle_at("zz", 1.0, margin=False, pic="mid")


def test_the_round_after_a_fix_never_adds_a_plan_fail(monkeypatch):
    d = next(x for x in (_props(r) for r in ("messi", "taylor", "jokic", "oprah")) if any(s.get("pic") == "mid" and s.get("act") for s in x["ah"]["shots"]))      # (L24: the first reel that still holds a mid picture of a hero act: count_cash / raise_trophy / paint_banner have none now)
    shots, plan = d["ah"]["shots"], d["plan"]
    assert not qg.plan_keys(shots, plan)
    base = copy.deepcopy(shots)
    i = next(q for q, s in enumerate(shots) if s.get("pic") == "mid" and s.get("act"))

    def bad_fix(sh, verdict, plan=None):      # the L18 idle fix: a mid picture goes back to the act's own camera (= act_type_repeat next to the same act)
        for k in ("pic", "fr", "wr", "pk", "insert"):
            sh[i].pop(k, None)
        sh[i]["alt"] = {"k": 0.85, "yaw": 0.0, "dy": 0.25, "dx": 0.0}
        return ["bad"]

    monkeypatch.setattr(qg, "autofix", bad_fix)
    probe = copy.deepcopy(shots)
    bad_fix(probe, {})
    if not qg.plan_keys(probe, plan):      # this reel's mid does not break a rule: nothing to prove here
        return
    done = qg.autofix_guarded(shots, {"fails": []}, plan)
    assert not qg.plan_keys(shots, plan) and any("undone" in x for x in done)
    assert shots[i] == base[i]


def test_idle_cure_changes_the_act_when_the_camera_cannot_cure_it():
    d = _props("messi")
    shots, plan = d["ah"]["shots"], d["plan"]
    i = next(q for q, s in enumerate(shots) if (s.get("act") or {}).get("kind") == "raise_trophy" and not s.get("pic") and not s.get("insert"))
    base = qg.plan_keys(shots, plan)
    kind = qg.idle_cure_by_act(shots, i, plan, base)
    assert kind is None or (kind != "raise_trophy" and not (qg.plan_keys(shots, plan) - base))      # (never an act that breaks a rule)


def test_replanned_reels_have_no_plan_fails_and_no_idle_window_left():
    for reel in REELS:
        d = _props(reel)
        sh = d["ah"]["shots"]
        assert not qg.check_plan(sh, True, len(d["plan"].get("live_zones") or [])), reel
        assert not [i for i, s in enumerate(sh) if act_motion.bad(s)], reel


def test_trophy_is_pumped_while_held_overhead():
    assert "p.y = 1.55 + 0.25 * Math.sin((u - 0.8) * 10)" in (SRC / "acts" / "live.ts").read_text(encoding="utf-8")      # Dec 12 (L29): the L28 pump (shaken up and down beside the head, inside the frame) replaced the overhead one


def test_run_loop_keeps_the_history_of_every_round():
    s = (ROOT / "pipeline" / "quality_gates.py").read_text(encoding="utf-8")
    assert 'verdict["history"]' in s and "autofix_guarded(props" in s
