"""Dec 10 WORLD shot_search: the search judges candidate compositions with the gate's own functions (fake renderer here: a picture seeded by the part's composition, so the SSIM repeat gate and the probe rules run for real)."""
import hashlib
import json
import os

import numpy as np
from PIL import Image

from pipeline import quality_gates as qg
from pipeline import shot_search as ss
from pipeline import toon, world_plan as wp

CALLS = []


def _props():
    os.environ["WORLD_PLAN"] = "0"
    d = json.load(open("content/scripts/233-world-lego-bricks.json", encoding="utf-8"))
    plan = toon.make_plan(d)
    shots = toon.ah_shots(plan)
    props = json.loads(json.dumps({"plan": plan, "ah": {"shots": shots}}))
    wp.share(props)
    return props


def fake_render(props, frames, outdir, scale):
    """picture of a frame = noise seeded by the composition of its part (same composition = the same picture); a clean act probe"""
    CALLS.append(list(frames))
    outdir.mkdir(parents=True, exist_ok=True)
    full = wp.share(props)
    shots = props["ah"]["shots"]
    probes = []
    for f in frames:
        i = next(i for i, s in enumerate(shots) if s["a"] <= f < s["a"] + s["n"])
        q = next(q for q in full["parts"] if q["a"] == shots[i]["a"])
        seed = int(hashlib.sha1(json.dumps([q.get("comp") or q["a"], q.get("off")], sort_keys=True).encode()).hexdigest()[:8], 16)
        arr = np.random.RandomState(seed).randint(60, 200, (96, 54, 3), dtype=np.uint8)
        Image.fromarray(arr).save(outdir / f"r_{f}.jpg")
        probes.append({"f": f, "shot": i, "world": True, "line": shots[i]["world"]["line"], "kind": "act", "act": "stack_bricks", "pose": "walk", "yaw": 0.9 * i,
                       "hero": {"hPct": 40.0 + 6 * (i % 3), "fullH": 40.0 + 6 * (i % 3), "inFrame": True, "box": [-0.3 + 0.3 * (i % 2), -0.5, 0.2 + 0.3 * (i % 2), 0.4]}, "facing": 0.3, "face": [0, 0.3, 0.1, 1],
                       "occluders": [], "sit": {"sitting": False, "seat": True}, "motion": 3.0, "limb": 0.6, "armsOut": False, "armHeld": False, "tl": 1.2, "idle": False, "text": {"n": 0, "off": 0}})
    (outdir / "probes.json").write_text("[]")
    return probes


def test_search_cures_a_repeated_picture_and_keeps_a_clean_reel(tmp_path):
    CALLS.clear()
    props = _props()
    full = wp.share(props)
    acts = [q for q in full["parts"] if q.get("comp") and q["kind"] == "act"]
    clean = _props()
    rep0 = ss.run_world(clean, render=fake_render, cache_dir=tmp_path / "a", k=3, rounds=2, log=lambda *_: None)
    assert not rep0.get("skipped") and rep0["baseline"] == {} and not rep0["accepted"]      # nothing to do on a clean reel: baseline render only
    assert len(CALLS) == 1
    # force the same composition (a repeated picture) onto a later act part and the same side
    a, b = acts[0], acts[3]
    b["comp"] = dict(a["comp"])
    b["off"] = a["off"]
    CALLS.clear()
    rep = ss.run_world(props, render=fake_render, cache_dir=tmp_path / "b", k=4, rounds=2, log=lambda *_: None)
    assert not rep.get("skipped"), rep
    assert rep["baseline"].get("repeated_shot"), rep["baseline"]
    assert rep["accepted"] and rep["final"] == {} and not rep["unresolved"], rep
    full2 = wp.share(props)
    assert full2["parts"][full["parts"].index(b)]["comp"] != a["comp"] or full2["parts"][full["parts"].index(b)]["off"] != a["off"]
    assert props["shot_search"]["accepted"]


def test_cache_makes_a_rerun_free(tmp_path):
    CALLS.clear()
    props = _props()
    full = wp.share(props)
    acts = [q for q in full["parts"] if q.get("comp") and q["kind"] == "act"]
    acts[3]["comp"], acts[3]["off"] = dict(acts[0]["comp"]), acts[0]["off"]
    snap = json.loads(json.dumps(props))
    ss.run_world(props, render=fake_render, cache_dir=tmp_path, k=3, rounds=2, log=lambda *_: None)
    n = len(CALLS)
    again = ss.run_world(snap, render=fake_render, cache_dir=tmp_path, k=3, rounds=2, log=lambda *_: None)
    assert len(CALLS) == n and again["renders"] == 0 and again["cached"] >= 2


def test_failed_baseline_render_skips_without_raising(tmp_path):
    props = _props()
    rep = ss.run_world(props, render=lambda *a: [], cache_dir=tmp_path, log=lambda *_: None)
    assert "skipped" in rep


def test_search_is_off_in_tests():
    assert not ss.enabled()


def test_partner_moves_wait_for_own_candidates_and_go_one_at_a_time():
    """Dec 13 w48 (tabasco w47): the repeated shot keeps its own candidates first; a spent shot moves ONE partner (most alike first), each partner once"""
    moved: set = set()
    like = {12: [6, 4, 11, 8]}
    assert ss.partner_moves([12], {12: ["repeated_shot"]}, like, moved, {12}, 15) == []
    assert ss.partner_moves([12], {12: ["repeated_shot"]}, like, moved, set(), 15) == [6]
    assert ss.partner_moves([12], {12: ["repeated_shot"]}, like, moved, set(), 15) == [4]
    assert ss.partner_moves([12], {12: ["repeated_shot"], 11: ["x"]}, like, moved, set(), 15) == [8]
    assert moved == {6, 4, 8}


def test_a_move_is_judged_on_its_whole_line(tmp_path):
    """Dec 13 w49 (tabasco w48): a candidate for shot i is rendered, judged and (when taken) stored with every gate frame of shot i's LINE, so a line-mate that gets worse rejects it (nk) instead of shipping unjudged"""
    props = _props()
    reel = ss.Reel(props, tmp_path)
    multi = [i for i in range(len(reel.shots)) if sum(1 for s in reel.shots if (s.get("world") or {}).get("line") == reel.shots[i]["world"]["line"]) > 1]
    assert multi, "the test script has a line with several shots"
    i = multi[0]
    ln = reel.shots[i]["world"]["line"]
    want = sorted(f for k, s in enumerate(reel.shots) if (s.get("world") or {}).get("line") == ln for f in reel.of[k])
    assert sorted(reel.scope(i)) == want and set(reel.of[i]) < set(reel.scope(i))


def test_timed_search_round_cap_is_not_the_old_ten():
    """w54: under a deadline the clock ends the search, not 10 rounds (skittles / tabasco stopped at 10 with ~1000 s unused)"""
    assert ss.SEARCH_ROUNDS_TIMED > 10


def test_later_repeat_is_not_a_blocking_new_fail():
    """w55: a candidate for shot 5 that makes shot 12 repeat it is searched on (shot 12 moves next); an earlier shot failing, or another rule, still blocks"""
    nk = {(12, "repeated_shot")}
    assert ss.blocking_new(nk, 5) == set()
    assert ss.blocking_new({(2, "repeated_shot")}, 5) == {(2, "repeated_shot")}
    assert ss.blocking_new({(12, "head_edge")}, 5) == {(12, "head_edge")}
    assert ss.blocking_new({(5, "caption_over_hero")}, 5) == {(5, "caption_over_hero")}


def test_long_line_gets_a_fifth_cut():
    """Dec 13: a line of the real (longer) voice is never cut into shots past ~2.2 s: > 4 x MAX_CUT frames -> 5 cuts"""
    from pipeline import world_format as wf
    long_ = wf.world_parts([{"a": 0, "n": 276}, {"a": 276, "n": 60}])
    assert [q["line"] for q in long_].count(0) == 5 and max(q["n"] for q in long_ if q["line"] == 0) <= wf.MAX_CUT
    assert [q["line"] for q in wf.world_parts([{"a": 0, "n": 240}, {"a": 240, "n": 60}])].count(0) == 4


def test_adjacent_acts_swing_past_the_similar_shot_angle():
    """Dec 13: two consecutive same-size shots of a line are never nominally closer than the gate's similar_shot angle (billy 13 / 14 were 22-23 deg apart)"""
    from pipeline import world_format as wf
    from pipeline.quality_gates import YAW_APART
    assert wf.YAW_PER_OFF["act"] * 2 * wf.ACT_OFF_NEXT >= YAW_APART * 1.3
    assert wf.yaw_apart_ok("act", 0.9, [("act", -0.9)]) and not wf.yaw_apart_ok("act", 0.55, [("act", 0.4)])
    assert wf.yaw_apart_ok("wide", 0.1, [("act", 0.1)]) and wf.yaw_apart_ok("insert", 0.0, [("insert", 0.0)])
    assert YAW_APART > 0.4


def test_line_verdict_uses_the_reel_acceptance_not_the_screening_total():
    """Dec 14: the whole-line judgement of shot 4 said 2 fails, the optimistic screening said 1, the reel had 3: taken (2 < 3); a line that gains a fail on an earlier shot or does not improve is not."""
    vw = {"fails": [{"rule": "repeated_shot", "shot": 5}, {"rule": "repeated_shot", "shot": 14}]}
    assert ss.line_ok(vw, {(5, "repeated_shot")}, 4, 3, 1)
    assert not ss.line_ok(vw, {(2, "repeated_shot")}, 4, 3, 1)
    assert not ss.line_ok(vw, set(), 4, 2, 0)


def test_extra_yaws_extend_a_spent_pool():
    assert len(set(ss.EXTRA_OFFS)) == len(ss.EXTRA_OFFS) >= 9 and all(abs(o) <= 1.2 for o in ss.EXTRA_OFFS)


def _repeat_props():
    props = _props()
    full = wp.share(props)
    acts = [q for q in full["parts"] if q.get("comp") and q["kind"] == "act"]
    acts[3]["comp"], acts[3]["off"] = dict(acts[0]["comp"]), acts[0]["off"]
    return props


def test_search_is_deterministic_and_keeps_best(tmp_path):
    """Dec 15 (postfix billy: a different last fail each run): the same reel searched twice (different cache dirs, different PYTHONHASHSEED-independent state, global random disturbed) ends on the same picks, never on more whole-reel fails than the baseline"""
    import random
    runs = []
    for n in range(2):
        random.seed(1234 + n)
        p = _repeat_props()
        rep = ss.run_world(p, render=fake_render, cache_dir=tmp_path / f"d{n}", k=4, rounds=3, log=lambda *_: None)
        runs.append((json.dumps(rep["accepted"], sort_keys=True), json.dumps(wp.share(p)["parts"], sort_keys=True, default=str), rep))
    assert runs[0][0] == runs[1][0] and runs[0][1] == runs[1][1]
    rep = runs[0][2]
    assert sum(rep["final"].values()) <= sum(rep["baseline"].values())
    assert ss.search_seed(_props()) == ss.search_seed(_props())


def test_plan_score_prefers_fewer_fails_then_fewer_shots():
    a = {"fails": [{"shot": 1, "rule": "x"}, {"shot": 1, "rule": "y"}]}
    b = {"fails": [{"shot": 1, "rule": "x"}, {"shot": 2, "rule": "y"}]}
    c = {"fails": [{"shot": 3, "rule": "x"}]}
    assert ss.plan_score(c) < ss.plan_score(a) < ss.plan_score(b)


def test_warm_start_takes_earlier_picks_only_when_better(tmp_path):
    first = _repeat_props()
    rep = ss.run_world(first, render=fake_render, cache_dir=tmp_path / "w0", k=4, rounds=3, log=lambda *_: None)
    assert rep["accepted"]
    picks = [{"part": a["part"], "pick": a["pick"]} for a in rep["accepted"]]
    CALLS.clear()
    again = ss.run_world(_repeat_props(), picks=picks, render=fake_render, cache_dir=tmp_path / "w1", k=4, rounds=3, log=lambda *_: None)
    assert again.get("warm", {}).get("picks") == len(picks) and again["final"] == {} and not again["accepted"], again


def test_unfixable_shot_does_not_crash_the_search(tmp_path):
    """Dec 15 (postfix 49570042882: 'NoneType' object is not subscriptable ended EVERY search of the run, its picks were thrown away): a round whose last shot takes no candidate keeps the search result"""
    def same_picture(props, frames, outdir, scale):
        outdir.mkdir(parents=True, exist_ok=True)
        probes = fake_render(props, frames, outdir, scale)
        for f in frames:
            Image.fromarray(np.full((96, 54, 3), 120, dtype=np.uint8)).save(outdir / f"r_{f}.jpg")      # every frame the same picture: no candidate can cure the repeats
        return probes

    p = _props()
    rep = ss.run_world(p, render=same_picture, cache_dir=tmp_path / "u0", k=2, rounds=2, log=lambda *_: None)
    assert "skipped" not in rep, rep
    assert rep["baseline"] and rep["final"]


def test_picks_are_keyed_by_line_and_place():
    props = _repeat_props()
    full = wp.share(props)
    pi = next(i for i, q in enumerate(full["parts"]) if q.get("comp") and q["kind"] == "act")
    pk = ss.part_key(full, pi)
    pick = {"comp": dict(full["parts"][pi]["comp"]), "off": 0.3}
    assert ss.picks_to_parts(full, [{"part": 999, **pk, "pick": pick}]) == {pi: pick}      # the old part number is ignored once line + nth are there
    assert ss.picks_to_parts(full, [{"part": pi, "pick": pick}]) == {pi: pick}      # the old format still works
    assert ss.picks_to_parts(full, [{**pk, "nth": 99, "pick": pick}]) == {}


def test_spread_jumps_the_size_class():
    ranked = [{"bg": b, "h": h, "pos": "C", "size": s} for b, h, s in (("a", "eye", "near"), ("b", "low", "near"), ("c", "high", "far"), ("d", "eye", "mid"))]
    out = ss.spread(ranked, [{"bg": "z", "h": "eye", "pos": "L", "size": "near"}], 4)
    assert out[0]["size"] != "near"


def test_later_similar_shot_is_not_blocking_either():
    assert ss.blocking_new({(10, "similar_shot")}, 9) == set()
    assert ss.blocking_new({(8, "similar_shot")}, 9) == {(8, "similar_shot")}


def test_shots_with_fresh_candidates_go_first_and_spent_ones_wait():
    assert ss.order_todo([17, 8, 9, 16], {17: 24, 8: 3}) == [9, 16, 8]
    assert ss.order_todo([17, 8], {17: 30, 8: 24}) == [17, 8]      # all spent: nobody is dropped


def test_size_order_pulls_back_for_hero_big_and_shuns_learned_sizes():
    sp = [{"size": s_} for s_ in ("near", "mid", "far", "near")]
    assert [c["size"] for c in ss.size_order(sp, {"hero_big"})] == ["far", "mid", "near", "near"]
    assert [c["size"] for c in ss.size_order(sp, {"hero_small"})][0] == "near"
    assert [c["size"] for c in ss.size_order(sp, set(), {"near"})] == ["mid", "far", "near", "near"]
    assert ss.learn_shun({"near": [2, 0], "mid": [3, 1], "far": [0, 4]}) == {"near"}


def test_hero_idle_tries_the_act_clock_and_hero_big_pulls_back_with_a_yaw():
    props = _repeat_props()
    reel = ss.Reel(props, __import__("pathlib").Path(__import__("tempfile").mkdtemp()))
    pi = next(i for i, q in enumerate(reel.full["parts"]) if q.get("comp") and q["kind"] == "act")
    reel.full["parts"][pi]["off"] = 0.0
    out = ss.variants(reel, pi, 5, set(), None, {"hero_idle"})
    assert out[0].get("ph") is not None and "comp" not in out[0] and any("comp" in c for c in out)
    out = ss.variants(reel, pi, 5, set(), None, {"hero_big", "back_view"})
    assert all(c["off"] != 0.0 for c in out) and out[0]["comp"]["size"] != "near"


def test_apply_sets_the_line_act_clock_and_picks_roundtrip_with_it():
    props = _repeat_props()
    full = wp.share(props)
    pi = next(i for i, q in enumerate(full["parts"]) if q.get("comp") and q["kind"] == "act")
    ln = full["parts"][pi]["line"]
    p2 = ss.apply(props, {pi: {"ph": 1.8}})
    assert wp.share(p2)["lines"][ln]["ph"] == 1.8 and full["lines"][ln].get("ph") != 1.8
    pk = ss.picks_of(props, p2)
    assert pk == [{"line": ln, "nth": 0, "pick": {"ph": 1.8}}]
    assert ss.picks_to_parts(wp.share(props), pk) and wp.share(ss.apply(props, ss.picks_to_parts(wp.share(props), pk)))["lines"][ln]["ph"] == 1.8
    cam = ss.apply(props, {pi: {"comp": {"bg": "sky", "h": "low", "pos": "C", "size": "far"}, "off": 0.9}})
    assert ss.picks_of(props, cam)[0]["pick"]["comp"]["size"] == "far"


def test_acts_of_a_line_stand_a_similar_shot_angle_from_the_two_before():
    """Dec 16 (postfix 49930781951): demoted wides became acts at off 0.0, 16 deg from the line's +-0.55 acts = similar_shot N vs N-2 in rubiks / bigmac / maersk. act_offs lays any number of acts >= the gate angle from each of the 2 before"""
    from pipeline import world_format as wf
    from pipeline.quality_gates import YAW_APART
    for n in range(1, 8):
        offs = wf.act_offs(n)
        assert len(offs) == n
        for k, o in enumerate(offs):
            for p in offs[max(0, k - 2):k]:
                assert abs(o - p) * wf.YAW_PER_OFF["act"] >= YAW_APART * 1.1, (n, offs)


def test_insert_and_wide_have_their_own_framing_levers():
    """Dec 17 (pf8, cloud 50053855832): maersk shot 7 (an insert: only 6 camera sides, 'no candidates' ended the search) and spam shot 14 (a wide of the pile, 466 candidates all the same size) stayed repeated_shot (SSIM > 0.45). An insert steps its camera distance / elevation (ik, ie), a wide its own distance (wk); apply + picks keep them"""
    props = _props()
    full = wp.share(props)
    reel = ss.Reel(props, __import__("pathlib").Path(__import__("tempfile").mkdtemp()))
    ins = next((i for i, q in enumerate(full["parts"]) if q["kind"] == "insert"), None)
    if ins is not None:
        out = ss.variants(reel, ins, 99, set(), None, {"repeated_shot"})
        assert any("ik" in c and "ie" in c for c in out) and len({json.dumps(c, sort_keys=True) for c in out}) == len(out)
        p2 = ss.apply(props, {ins: {"off": 0.8, "ik": 1.25, "ie": 0.4}})
        q2 = wp.share(p2)["parts"][ins]
        assert (q2["ik"], q2["ie"]) == (1.25, 0.4)
        assert {k: v for k, v in ss.picks_of(props, p2)[0]["pick"].items() if k != "off"} == {"ik": 1.25, "ie": 0.4}
    wi = next(i for i, q in enumerate(full["parts"]) if q["kind"] == "wide" and q.get("comp"))
    out = ss.variants(reel, wi, 999, set(), None, {"repeated_shot"})
    wk = [c for c in out if "wk" in c]
    assert wk and {c["wk"] for c in wk} <= set(ss.WIDE_WK)
    p3 = ss.apply(props, {wi: wk[0]})
    assert wp.share(p3)["parts"][wi]["wk"] == wk[0]["wk"]
    p4 = ss.apply(p3, {wi: {"comp": dict(wk[0]["comp"]), "off": wk[0]["off"]}})      # a later candidate without wk takes the stock distance again
    assert "wk" not in wp.share(p4)["parts"][wi]


def test_partner_is_moved_every_round_and_the_look_alikes_rotate():
    """Dec 17 (pf9, cloud 50097601186: spam 4 vs 3 never moved shot 3 (452 own candidates, round cap), billy 6 vs 2 gave each partner ONE round of 3): with the spent counts a partner is moved again, the one judged least first, a dry one never"""
    moved: set = set()
    like, by = {12: [6, 4]}, {12: ["repeated_shot"]}
    spent: dict = {}
    seq = []
    for _ in range(4):
        j = ss.partner_moves([12], by, like, moved, set(), 15, spent)[0]
        spent[j] = spent.get(j, 0) + 3
        seq.append(j)
    assert seq == [6, 4, 6, 4]
    assert ss.partner_moves([12], by, like, moved, set(), 15, spent, {6}) == [4]
    assert ss.partner_moves([12], by, like, moved, set(), 15, spent, {6, 4}) == []
    assert ss.partner_moves([12], by, like, moved, {12}, 15, spent) == []      # a shot with fresh own candidates still goes first


def test_a_partner_move_that_only_lowers_the_twins_ssim_is_a_step():
    """Dec 17 (pf9, billy 6 of cloud 50097601186: it looks like shots 2 (0.64) AND 5 (0.50); moving 2 alone leaves 1 fail, so 'fewer fails' rejected every candidate of 2 and 5 never got its turn)"""
    v = {"fails": [{"shot": 6, "rule": "repeated_shot"}], "ssim_best": {"6": [0.64, 2]}}
    vj = {"fails": [{"shot": 6, "rule": "repeated_shot"}], "ssim_best": {"6": [0.50, 5]}}
    flat = {"fails": [{"shot": 6, "rule": "repeated_shot"}], "ssim_best": {"6": [0.62, 2]}}
    assert ss.ssim_progress(v, vj) and not ss.ssim_progress(v, flat)
    assert not ss.ssim_progress({"fails": [], "ssim_best": {}}, vj)
    assert not ss.line_ok(vj, set(), 2, 1, 0) and ss.line_ok(vj, set(), 2, 1, 0, step=True)
    assert not ss.line_ok(vj, {(7, "repeated_shot"), (3, "back_view")}, 2, 1, 0, step=True)      # a new fail on an earlier shot still blocks it
