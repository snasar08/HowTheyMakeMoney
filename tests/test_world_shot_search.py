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


def test_render_cached_many_one_node_start_per_slot(tmp_path, monkeypatch):
    """W63: the candidates of a group are rendered by ONE _stills_jobs call per slot, cache hits are not rendered again"""
    import json as _j
    from pipeline import shot_search as ss
    calls = []

    def fake(jobs, scale):
        calls.append(len(jobs))
        outs = []
        for props, frames, outdir in jobs:
            outdir.mkdir(parents=True, exist_ok=True)
            for f in frames:
                (outdir / f"r_{f}.jpg").write_bytes(b"x")
            outs.append([{"f": f} for f in frames])
        return outs

    monkeypatch.setattr(ss, "_stills_jobs", fake)
    mk = lambda n: {"ah": {"shots": [{"n": n}]}, "plan": None}
    cache = ss.Cache(tmp_path / "c")
    stats = {"renders": 0, "cached": 0, "failed": 0, "sec": 0.0, "frames": 0}
    items = [(mk(n), [1, 2]) for n in range(5)]
    r = ss.render_cached_many(items, cache, ss.stills_render, "0.4", "src", stats, 2)
    assert sorted(calls) == [2, 3] and all(d is not None and len(p) == 2 for d, p in r) and stats["renders"] == 5
    ss.render_cached_many(items, cache, ss.stills_render, "0.4", "src", stats, 2)
    assert sorted(calls) == [2, 3] and stats["cached"] == 5


def test_w64_prescreen_drops_only_identical_view():
    from pipeline import shot_search as ss
    p = {"comp": {"bg": "tower", "h": "high", "pos": "C", "size": "mid"}, "off": 0.55, "kind": "act"}
    same = {"comp": dict(p["comp"]), "off": 0.55}
    near = {"comp": dict(p["comp"]), "off": 0.3}
    other = {"comp": {"bg": "field", "h": "high", "pos": "C", "size": "mid"}, "off": 0.55}
    flip = {"comp": dict(p["comp"]), "off": -0.55}
    assert ss.prescreen([same, near, other, flip], [p], "act") == [other, flip]
    assert ss.prescreen([same], [p], "act") == [same]      # never empty
    assert ss.prescreen([same, other], [], "act") == [same, other]
