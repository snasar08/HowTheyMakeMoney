import time

from pipeline import hands, plan_pix, shot_search as ss


def test_est_seconds_prices_page_plus_frames():
    assert plan_pix.est_seconds(0) == 0
    one = plan_pix.est_seconds(6, 1)
    assert plan_pix.PAGE_S < one < plan_pix.PAGE_S + 40 * plan_pix.FRAME_S
    assert abs(plan_pix.est_seconds(18, 3) - one * plan_pix.CONTEND) < 1e-6            # 3 pages of 6 in parallel cost one page
    assert plan_pix.est_seconds(18, 1) > one      # one big page: the start-up is paid once


def test_repair_draws_candidates_and_takes_the_cure(monkeypatch):
    shots = [{"view": f"v{i}", "a": i * 10, "n": 10, "act": {"kind": "hand_pour", "arg": {}}} for i in range(4)]
    cure = {"view": "good", "a": 20, "n": 10, "act": {"kind": "hand_pour", "arg": {}}}
    monkeypatch.setattr(ss, "hands_variants_fn", lambda plan: (lambda sh, i, k, rnd: [dict(cure)] if i == 2 else []))
    monkeypatch.setattr(hands, "plan_rule_fails", lambda sh: set())
    monkeypatch.setattr(plan_pix, "render", lambda plan, sh, items, **kw: {j: {"imgs": [], "probes": [{"v": s["view"]}]} for j, (_i, s) in enumerate(items)})
    monkeypatch.setattr(plan_pix, "record", lambda i, sh, pv: {"kind": "insert"})
    monkeypatch.setattr(plan_pix, "verdicts", lambda plan, sh, pics, gate=None, only=None: {j: (["forearm_long"] if sh[j]["view"] == "v2" else ["idle_hands"]) for j in pics if only is None or j in only})
    monkeypatch.setattr(plan_pix, "check", lambda plan, sh, **kw: {"fails": []})
    rep = {"fails": [{"rule": "forearm_long", "shot": 2}, {"rule": "idle_hands", "shot": 1}]}
    done = plan_pix.repair(shots, {}, rep, passes=1, deadline=time.time() + 1000, slots=3, log=lambda *_a: None)
    assert [d["shot"] for d in done] == [2] and shots[2]["view"] == "good"      # idle_hands is preview noise: never a reason to change a shot


def test_repair_without_time_changes_nothing(monkeypatch):
    shots = [{"view": "v", "a": 0, "n": 10, "act": {"kind": "hand_pour", "arg": {}}}]
    monkeypatch.setattr(ss, "hands_variants_fn", lambda plan: (lambda *a: [dict(shots[0], view="x")]))
    monkeypatch.setattr(hands, "plan_rule_fails", lambda sh: set())
    monkeypatch.setattr(plan_pix, "render", lambda plan, sh, items, **kw: {j: {"imgs": [], "probes": [{}]} for j in range(len(items))})
    monkeypatch.setattr(plan_pix, "record", lambda i, sh, pv: {"kind": "insert"})
    rep = {"fails": [{"rule": "forearm_long", "shot": 0}]}
    assert plan_pix.repair(shots, {}, rep, passes=1, deadline=time.time() + 20, log=lambda *_a: None) == []
