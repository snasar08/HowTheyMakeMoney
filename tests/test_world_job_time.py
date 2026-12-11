"""Dec 10 WORLD job time: the shot search stops at its deadline and keeps its best plan, the confirm render redoes only the frames whose line changed, and the planner stops dollying a line that does not change
(and dollies OUT for a cropped thing, to the middle of a small / cropped bracket) so a job finishes in under 40 minutes."""
import json
import time

from pipeline import quality_gates as qg
from pipeline import shot_search as ss
from pipeline import world_plan as wp
from test_world_plan import fake_probe, lego_props
from test_world_shot_search import CALLS, _props, fake_render


def _repeated(props):
    full = wp.share(props)
    acts = [q for q in full["parts"] if q.get("comp") and q["kind"] == "act"]
    acts[3]["comp"], acts[3]["off"] = dict(acts[0]["comp"]), acts[0]["off"]
    return props


def test_search_deadline_keeps_the_plan_and_renders_no_candidate(tmp_path):
    CALLS.clear()
    props = _repeated(_props())
    snap = json.dumps(wp.share(props), sort_keys=True)
    rep = ss.run_world(props, render=fake_render, cache_dir=tmp_path, k=3, rounds=2, deadline=time.time() - 1, log=lambda *_: None)
    assert len(CALLS) == 1 and not rep["accepted"] and "deadline" in rep.get("stopped", ""), rep
    assert json.dumps(wp.share(props), sort_keys=True) == snap      # the plan as it was
    assert rep["_reuse"]["stale"] == []      # nothing changed: the confirm needs no render at all


def test_confirm_renders_only_the_frames_whose_line_changed(tmp_path):
    CALLS.clear()
    props = _repeated(_props())
    rep = ss.run_world(props, render=fake_render, cache_dir=tmp_path / "s", k=4, rounds=2, log=lambda *_: None)
    assert rep["accepted"], rep
    reuse = rep.pop("_reuse")
    shots = props["ah"]["shots"]
    n = len(reuse["frames"])
    assert 0 < len(reuse["stale"]) < n      # the line of the taken candidate is re-rendered, the other lines are reused
    stale_lines = {shots[next(i for i, s in enumerate(shots) if s["a"] <= f < s["a"] + s["n"])]["world"]["line"] for f in reuse["stale"]}
    assert len(stale_lines) < len({s["world"]["line"] for s in shots})
    pf = tmp_path / "props.json"
    pf.write_text(json.dumps(props), encoding="utf-8")
    CALLS.clear()
    v = ss.confirm_reuse(str(pf), str(tmp_path / "g_"), reuse["frames"], reuse, "0.4", render=fake_render, log=lambda *_: None)
    assert v and v["rendered"] == len(reuse["stale"]) and v["reused"] == n - len(reuse["stale"])
    assert sorted(f for c in CALLS for f in c) == sorted(reuse["stale"])      # nothing else was rendered
    assert all((tmp_path / f"g_{f}.jpg").exists() for f in reuse["frames"]) and (tmp_path / "g_gates.json").exists()
    assert ss.confirm_reuse(str(pf), str(tmp_path / "h_"), reuse["frames"], reuse, "0.2", render=fake_render) is None      # another scale: everything is rendered by the caller


def test_planner_takes_the_middle_of_a_small_and_cropped_bracket():
    """a wide that is cropped at wk 1.0 and small at 0.5 must settle between, not at the first step that happens to stop failing one rule"""
    props = lego_props()
    full = wp.share(props)
    wide = next(q for q in full["parts"] if q["kind"] == "wide")
    si = next(i for i, s in enumerate(props["ah"]["shots"]) if s["a"] == wide["a"])
    ln = full["lines"][wide["line"]]
    seen = []

    def measure(pr, cs):
        out = []
        for c in cs:
            for p in fake_probe(c, pr, {}):
                if p["shot"] == si and p["kind"] == "wide":
                    wk = float(c.get("wk", ln.get("wk", 1.0)))
                    seen.append(wk)
                    r = 0.44 / wk ** 4      # the box half-size grows steeply as the camera comes in: small (< 0.447) at wk 1.0, cropped (>= 0.98) at 0.8, right only between 0.82 and 0.99
                    p["payoff"] = [-r, -r, r, r]
                out.append(p)
        return out

    rep = wp.solve(props, measure=measure, log=lambda *a: None)
    assert rep["ok"], rep["unsolvable"]
    assert 0.82 < float(ln.get("wk", 1.0)) < 0.99, ln.get("wk")
    assert not any(u["shot"] == si for u in rep["unsolvable"]), rep["unsolvable"]


def test_planner_dollies_out_for_a_cropped_thing():
    props = lego_props()
    full = wp.share(props)
    wide = next(q for q in full["parts"] if q["kind"] == "wide")
    si = next(i for i, s in enumerate(props["ah"]["shots"]) if s["a"] == wide["a"])
    ln = full["lines"][wide["line"]]

    def measure(pr, cs):
        out = []
        for c in cs:
            for p in fake_probe(c, pr, {}):
                if p["shot"] == si and p["kind"] == "wide":
                    r = 1.2 / float(c.get("wk", ln.get("wk", 1.0)))      # the thing leaves the frame unless the camera is >= 1.25 further back
                    p["payoff"] = [-r, -r, r, r]
                out.append(p)
        return out

    rep = wp.solve(props, measure=measure, log=lambda *a: None)
    assert float(ln.get("wk", 1.0)) >= 1.25, ln.get("wk")
    assert not any(u["shot"] == si for u in rep["unsolvable"]), rep["unsolvable"]


def test_planner_stops_dollying_a_line_that_does_not_change_and_keeps_its_phase():
    props = lego_props()
    full = wp.share(props)
    wide = next(q for q in full["parts"] if q["kind"] == "wide")
    si = next(i for i, s in enumerate(props["ah"]["shots"]) if s["a"] == wide["a"])
    runs = []

    def measure(pr, cs):
        runs.append(len(cs))
        out = []
        for c in cs:
            for p in fake_probe(c, pr, {}):
                if p["shot"] == si and p["kind"] == "wide":
                    p["payoff"] = [-0.1, -0.1, 0.1, 0.1]      # small at every distance and composition: no dolly changes it
                out.append(p)
        return out

    rep = wp.solve(props, measure=measure, log=lambda *a: None, demote=False)      # Dec 11 (w10): without the closer-shot fallback the wide stays unsolvable (it then tries GEO_PHASES act phases, each with its own ladder)
    ln = full["lines"][wide["line"]]
    assert any(u["shot"] == si and "payoff_small" in u["rules"] for u in rep["unsolvable"]), rep["unsolvable"]
    assert not any("out_of_runs" in u["rules"] for u in rep["unsolvable"])      # settled well inside the run limit
    assert float(ln.get("wk", 1.0)) >= 0.64, ln.get("wk")      # at most one useless dolly step (old planner: 0.51)
    assert len(runs) < 40, len(runs)


def test_planner_deadline_stops_measuring_and_keeps_what_was_measured():
    props = lego_props()
    rep = wp.solve(props, measure=lambda pr, cs: [p for c in cs for p in fake_probe(c, pr, {})], log=lambda *a: None, deadline=time.time() - 1)
    assert not rep["ok"] and rep["runs"] == 1      # the phase pass runs once; then the deadline stops it
    assert {r for u in rep["unsolvable"] for r in u["rules"]} == {"out_of_time"}
