"""Dec 10 WORLD round 2 (mms cloud 48706388383): the gate frame of a line's last shot sat inside the camera flight to the next pad, the use / play act had empty hands, the plan wasted its runs moving the act phase of a line that fails no work rule."""
import json
import os
from pathlib import Path

from pipeline import quality_gates as qg, toon, world_format as wf, world_plan as wp

ROOT = Path(__file__).resolve().parent.parent


def _shot(a, n, line, nxt):
    return {"a": a, "n": n, "world": {"line": line, "full": {"lines": [{"a": 0}, {"a": 150}, {"a": nxt}]}}}


def test_last_shot_of_a_line_keeps_its_gate_frames_in_front_of_the_camera_flight():
    s = _shot(168, 47, 1, 215)      # (Dec 14: the shortest last cut is MIN_PART + TAIL = 47) mms shot 4: frames 184 / 198, the old later frame 204 was 11 frames before the next line
    assert qg.shot_tail(s) == qg.TRANSIT + 1
    k1, k2 = qg.gate_fracs(s["n"], qg.shot_tail(s))
    assert 168 + int(s["n"] * k2) <= 215 - qg.TRANSIT - 1
    assert (int(s["n"] * k2)) / 30 > qg.JUDGE_TL      # still a judged frame
    mid = _shot(150, 24, 1, 215)      # a shot in the middle of a line has no tail
    assert qg.shot_tail(mid) == 0
    assert qg.gate_fracs(24, 0) == qg.gate_fracs(24)
    assert qg.shot_tail({"a": 0, "n": 30}) == 0      # not a world shot
    assert qg.shot_tail(_shot(500, 40, 2, 99999)) == 0      # no later line to fly to


def test_auto_frames_use_the_tail():
    s = _shot(174, 41, 1, 215)
    assert max(qg.auto_frames([s])) <= 215 - qg.TRANSIT - 1


def test_world_parts_give_the_last_cut_room_for_a_judged_frame_before_the_flight():
    sc = [{"a": 0, "n": 150}, {"a": 150, "n": 65}, {"a": 215, "n": 99}, {"a": 314, "n": 122}, {"a": 436, "n": 134}]
    parts = wf.world_parts(sc)
    for i, e in enumerate(sc):
        ps = [q for q in parts if q["line"] == i]
        assert ps[0]["a"] == e["a"] and sum(q["n"] for q in ps) == e["n"]
        assert all(ps[j]["a"] + ps[j]["n"] == ps[j + 1]["a"] for j in range(len(ps) - 1))
        if len(ps) > 1:
            assert min(q["n"] for q in ps[:-1]) >= wf.MIN_PART
        if i + 1 < len(sc):
            n = ps[-1]["n"]
            k1, k2 = qg.gate_fracs(n, wf.TAIL)
            assert int(n * k2) / 30 > qg.JUDGE_TL and int(n * k2) <= n - wf.TAIL + 1, (i, ps)


def test_use_and_play_acts_work_the_story_prop():
    src = (ROOT / "toon/src/videos/afterhour/worldpic.ts").read_text(encoding="utf-8")
    assert 'ACT_POSE[act] === "walk_up" || ACT_POSE[act] === "type" ? workStack(' in src


def test_a_line_that_fails_no_work_rule_does_not_move_its_act_phase():
    """payoff_small / covered at every composition: the act phase cannot help, so the plan must not walk 6 phases (mms: 24 runs, the clock line ran out of runs)"""
    os.environ["WORLD_PLAN"] = "0"
    d = json.load(open(ROOT / "content/scripts/233-world-lego-bricks.json", encoding="utf-8"))
    plan = toon.make_plan(d)
    props = {"plan": plan, "ah": {"shots": toon.ah_shots(plan)}}
    full = wp.share(props)
    wide = next(q for q in full["parts"] if q["kind"] == "wide")
    si = next(i for i, s in enumerate(props["ah"]["shots"]) if s["a"] == wide["a"])
    log = []

    def measure(pr, cs):
        out = []
        for c in cs:
            shot = pr["ah"]["shots"][c["shot"]]
            for n, fq in enumerate(c["fracs"]):
                p = {"f": shot["a"] + int(shot["n"] * fq), "shot": c["shot"], "cand": c["id"], "world": True, "line": full["parts"][c["part"]]["line"], "kind": full["parts"][c["part"]]["kind"], "pose": "carry", "act": "load_truck", "yaw": 1.3 * c["part"],
                     "tl": 1.0, "facing": 0.6, "limb": 1.0, "motion": 1.0, "hero": {"box": [-0.2 + 0.3 * (c["part"] % 3), -0.3, 0.2 + 0.3 * (c["part"] % 3), 0.3], "hPct": 45, "fullH": 45, "inFrame": True}, "face": [0, 0.2, 0.05, 1], "pres": 0.0, "headHidden": 0.0}
                if p["kind"] == "wide":
                    p["payoff"] = [-0.1, -0.1, 0.1, 0.1] if c["shot"] == si else [-0.5, -0.6, 0.5, 0.6]
                out.append(p)
        return out
    rep = wp.solve(props, measure=measure, limit=6, log=log.append, demote=False)
    assert not rep["ok"] and sum("trying" in x for x in log) <= wp.GEO_PHASES - 1, log      # Dec 11 (w10): a distance-only wide may try GEO_PHASES act phases in all (the hero's path is part of its frame), never the 6 of the old walk


def test_no_cut_and_no_flight_is_shorter_than_the_guard_minimum():
    """Dec 14 (practice post 49216048251: guard_frames held 3 'short shots' of 16-17 frames = the camera flights): the planner never makes a piece under guard_frames.MIN_SHOT and the gate checks the same"""
    from pipeline.guard_frames import MIN_SHOT
    assert wf.T_TRANSIT >= MIN_SHOT and qg.TRANSIT >= MIN_SHOT and wf.TAIL == qg.TRANSIT + 1
    for ns in ([145, 111, 169, 122, 134], [106, 341, 56, 183, 160], [276, 56, 70, 90, 60]):
        a, sc = 0, []
        for n in ns:
            sc.append({"a": a, "n": n}); a += n
        parts = wf.world_parts(sc)
        lines = [{"a": e["a"], "n": e["n"]} for e in sc]
        shots = [{"a": q["a"], "n": q["n"], "world": {"line": q["line"], "full": {"lines": lines}}} for q in parts]
        assert qg.short_world_pieces(shots) == [], ns
    bad = [{"a": 0, "n": 30, "world": {"line": 0, "full": {"lines": [{"a": 0, "n": 30}, {"a": 30, "n": 100}]}}}]
    assert [x["what"] for x in qg.short_world_pieces(bad)] == ["cut", "flight"]
