"""Dec 10 shot_search (LIVE IT adapter, ported from build-room f757e5f / style-s4 e9debfe): the plan-time render search on the gate's own measures, with a fake renderer (no stills are rendered here)."""
import copy
import hashlib
import json
from pathlib import Path

import numpy as np
from PIL import Image

from pipeline import quality_gates as qg, shot_search as ss, toon

ROOT = Path(__file__).resolve().parent.parent
_PLAN: list = []


def _plan():
    if not _PLAN:      # plan once, every test gets its own deep copy
        d = json.loads((ROOT / "content/scripts/226-live-taylor.json").read_text(encoding="utf-8"))
        plan = toon.make_plan(d)
        shots = toon.ah_shots(plan, search=False)
        for s in shots:      # the fake pictures carry no jersey: no colour sampling
            for c in s.get("chars") or []:
                (c.get("look") or {}).pop("body", None)
        _PLAN.append((plan, shots))
    return copy.deepcopy(_PLAN[0])


def _noise(seed: str, w=54, h=96):
    r = np.random.RandomState(int(hashlib.sha1(seed.encode()).hexdigest()[:8], 16))
    cols = r.randint(0, 8, (3, 3)) * 32
    blocks = r.randint(0, 3, (12, 7))
    a = np.zeros((12, 7, 3), dtype=np.uint8)
    for k in range(3):
        a[blocks == k] = cols[k]
    return Image.fromarray(np.kron(a, np.ones((8, 8, 1), dtype=np.uint8))[:h, :w].astype(np.uint8))


class Fake:
    """picture = noise seeded by the shot's zone + camera (same = the same picture); `same_look` = every shot one picture; `bad_zone` = every shot in that zone shows an occluder"""

    def __init__(self, same_look=False, bad_zone=None):
        self.calls, self.stills, self.same_look, self.bad_zone = 0, 0, same_look, bad_zone

    def __call__(self, plan, shots, frames, prefix, scale):
        self.calls += 1
        probes = []
        for f in frames:
            self.stills += 1
            i = next(k for k, s in enumerate(shots) if s["a"] <= f < s["a"] + s["n"])
            s = shots[i]
            seed = "same" if self.same_look else json.dumps([s.get("zi"), s.get("alt"), s.get("fr"), s.get("wr"), (s.get("act") or {}).get("kind")], sort_keys=True, default=str)
            Path(prefix).parent.mkdir(parents=True, exist_ok=True)
            _noise(seed).save(f"{prefix}{f}.jpg")
            p = {"f": f, "shot": i, "hero": {"box": [-.3, -.5, .3, .6], "hPct": 40, "inFrame": True, "fullH": 40}, "text": {}, "motion": 0.5, "face": {"ang": 30}, "occluders": []}
            if (s.get("act") or {}).get("pins"):
                p["pins"] = 1
                p["insert"] = True
            if self.bad_zone is not None and s.get("zi") == self.bad_zone:
                p["occluders"] = [{"name": "BoxGeometry", "area": 0.12, "dist": 3.0}]
            probes.append(p)
        return probes


def _run(shots, plan, tmp_path, fake, **kw):
    return ss.search(shots, plan, ss.live_variants_fn(plan), ss.LiveGate(), render=fake, cache_dir=tmp_path / "c", log=lambda *_: None, lazy=True, rounds=3, **kw)


def _rooms(shots, plan):
    v = ss.live_variants_fn(plan)
    return [i for i, s in enumerate(shots) if v(shots, i, 1, 0)]


def test_the_gate_frames_are_the_live_gates_25_and_60_percent():
    g = ss.LiveGate()
    for s in _plan()[1]:
        assert g.frames_of(s) == [int(s["n"] * 0.25), int(s["n"] * 0.6)]


def test_round_zero_renders_only_the_planners_own_picks(tmp_path):
    plan, shots = _plan()
    fake = Fake()
    ss.search(shots, plan, ss.live_variants_fn(plan), ss.LiveGate(), render=fake, cache_dir=tmp_path / "c", log=lambda *_: None, lazy=True, rounds=1)
    assert fake.stills == 2 * len(shots)      # both gate frames of every shot, nothing else


def test_a_repeated_picture_is_replaced_and_the_gates_own_rule_passes_the_result(tmp_path):
    plan, shots = _plan()
    rooms = _rooms(shots, plan)
    assert len(rooms) >= 6
    a, b = rooms[1], rooms[2]
    for k in ("zi", "alt", "fr", "wr", "act"):      # the same zone + camera + act on two room shots: the picture repeats
        if k in shots[a]:
            shots[b][k] = copy.deepcopy(shots[a][k])
    shots[b]["build"] = copy.deepcopy(shots[a]["build"])
    fake = Fake()
    rep = ss.run_live(shots, plan, render=fake, cache_dir=tmp_path / "c", log=lambda *_: None, rounds=3)
    assert rep["changed"], rep      # at least one of the two moved
    imgs = {}
    for i in (a, b):
        s = shots[i]
        imgs[i] = json.dumps([s.get("zi"), s.get("alt"), s.get("fr"), s.get("wr")], sort_keys=True, default=str)
    assert imgs[a] != imgs[b]


def test_a_candidate_with_an_occluder_is_never_chosen(tmp_path):
    plan, shots = _plan()
    rooms = _rooms(shots, plan)
    bad = shots[rooms[2]]["zi"]
    rep = _run(shots, plan, tmp_path, Fake(bad_zone=bad))
    kept = [i for i in rooms if shots[i]["zi"] == bad]
    assert set(kept) <= set(rep["failing"])      # a shot still in the occluded zone is reported as failing, never silently kept


def test_a_pick_that_breaks_a_plan_rule_is_reverted(tmp_path):
    plan, shots = _plan()
    base = {(f["rule"], f["shot"]) for f in qg.check_plan(shots, True, len(plan["live_zones"])) if f["rule"] in ss.PLAN_RULES}
    ss.run_live(shots, plan, render=Fake(same_look=True), cache_dir=tmp_path / "c", log=lambda *_: None, rounds=3)
    now = {(f["rule"], f["shot"]) for f in qg.check_plan(shots, True, len(plan["live_zones"])) if f["rule"] in ss.PLAN_RULES}
    assert now <= base


def test_rerun_is_free_because_renders_are_cached_by_candidate_hash(tmp_path):
    plan, shots = _plan()
    f1 = Fake()
    _run(copy.deepcopy(shots), plan, tmp_path, f1)
    assert f1.stills > 0
    f2 = Fake()
    rep = _run(copy.deepcopy(shots), plan, tmp_path, f2)
    assert f2.calls == 0 and rep["renders"] == 0 and rep["cached"] > 0


def test_a_renderer_that_fails_leaves_the_plan_alone(tmp_path):
    plan, shots = _plan()
    before = copy.deepcopy(shots)
    rep = _run(shots, plan, tmp_path, lambda *a: [])
    assert shots == before and rep["failed"] > 0 and not rep["changed"]


def test_the_margin_is_stricter_than_the_gate(tmp_path):
    a, b = _noise("x"), Image.blend(_noise("x"), _noise("y"), 0.5)
    pa, pb = tmp_path / "a.jpg", tmp_path / "b.jpg"
    a.save(pa), b.save(pb)
    d = qg.repeat_score(qg._repeat_thumb(pa), qg._repeat_thumb(pb))
    probe = {"hero": {"box": [0, 0, 1, 1]}, "motion": 0.5}
    mk = lambda i, img: {"i": i, "shot": {}, "probes": [dict(probe, shot=i, f=0), dict(probe, shot=i, f=1)], "imgs": [str(img)] * 2, "img": str(img), "kind": "mid"}
    assert "repeated_shot" in ss.LiveGate(d + 0.5).repeat(1, mk(1, pb), [mk(0, pa)])[0]
    assert "repeated_shot" not in ss.LiveGate(d - 0.5).repeat(1, mk(1, pb), [mk(0, pa)])[0]
    assert ss.MAD_TARGET > qg.REPEAT_MAD      # (a larger difference is needed: stricter)


def test_off_switch_and_plan_only_callers(monkeypatch):
    monkeypatch.setenv("SHOT_SEARCH", "0")
    assert not ss.enabled()
    monkeypatch.setenv("SHOT_SEARCH", "1")
    assert ss.enabled()
    calls = []
    monkeypatch.setattr(ss, "run_live", lambda shots, plan, **kw: calls.append(1) or {})
    plan = toon.make_plan(json.loads((ROOT / "content/scripts/226-live-taylor.json").read_text(encoding="utf-8")))
    toon.ah_shots(plan, search=False)
    assert not calls
    toon.ah_shots(plan)
    assert calls == [1]


def test_variants_cover_several_zones_before_a_second_camera_of_one_zone_and_never_break_a_plan_rule():
    plan, shots = _plan()
    base = {(f["rule"], f["shot"]) for f in qg.check_plan(shots, True, len(plan["live_zones"])) if f["rule"] in ss.PLAN_RULES}
    v = ss.live_variants_fn(plan, ss.LiveGate())
    for i in _rooms(shots, plan)[2:5]:
        out = v(shots, i, 6, 1)
        assert len(out) >= 2
        zs = [c.get("zi") for c in out]
        assert len(set(zs[:min(len(zs), len(plan["live_zones"]) - 1)])) >= min(2, len(set(zs)))      # round robin: the first candidates sit in different zones
        for c in out:
            old = shots[i]
            shots[i] = c
            try:
                assert {(f["rule"], f["shot"]) for f in qg.check_plan(shots, True, len(plan["live_zones"])) if f["rule"] in ss.PLAN_RULES} <= base
            finally:
                shots[i] = old


def test_a_shot_that_still_repeats_gets_more_candidates_than_k(tmp_path):
    plan, shots = _plan()
    seen = []
    real = ss.live_variants_fn(plan)

    def spy(sh, i, k, rnd):
        seen.append((rnd, k))
        return real(sh, i, k, rnd)

    fake = Fake(same_look=True)      # every picture the same: every shot keeps repeating
    ss.search(shots, plan, spy, ss.LiveGate(), render=fake, cache_dir=tmp_path / "c", log=lambda *_: None, lazy=True, rounds=2, k=4)
    assert any(r > 0 and k >= 12 for r, k in seen), seen


# ---------------------------------------------------------------- Dec 11 job time (cloud 48717244822: messi hit the 60 min limit, taylor's search alone took 37 min)

def test_round_zero_chunks_keep_every_slot_busy(tmp_path):
    plan, shots = _plan()
    fake = Fake()
    sizes = []

    def spy(p, laid, frames, prefix, scale):
        sizes.append(len(laid))
        return fake(p, laid, frames, prefix, scale)

    ss.search(shots, plan, ss.live_variants_fn(plan), ss.LiveGate(), render=spy, cache_dir=tmp_path / "c", log=lambda *_: None, lazy=True, rounds=1, slots=3)
    assert len(sizes) >= 3 and sum(sizes) == len(shots), sizes      # (one chunk of every shot would leave 2 of 3 slots idle)
    assert max(sizes) - min(sizes) <= 2


def test_the_clock_drops_what_it_cannot_afford_and_keeps_the_best_plan(tmp_path, monkeypatch):
    import time as _t
    plan, shots = _plan()
    monkeypatch.setattr(ss, "per_frame", lambda stats: 1.0)      # one still costs 1 s on one slot
    free, f_free = copy.deepcopy(shots), Fake(same_look=True)
    rep_free = ss.search(free, plan, ss.live_variants_fn(plan), ss.LiveGate(), render=f_free, cache_dir=tmp_path / "free", log=lambda *_: None, lazy=True, rounds=3)
    base = 2 * len(shots)
    fake = Fake(same_look=True)
    # room for the baseline + about 8 candidates (2 stills each) of round 1, then the confirm (20 stills)
    rep = ss.search(shots, plan, ss.live_variants_fn(plan), ss.LiveGate(), render=fake, cache_dir=tmp_path / "c", log=lambda *_: None, lazy=True, rounds=3,
                    deadline=_t.time() + 6.0 + 1.25 * 20 + 6.0 + 16 + 2, confirm_frames=20, slots=1)
    assert "deadline" in rep.get("stopped", ""), rep
    assert base <= fake.stills <= base + 20, (fake.stills, base)      # the baseline + at most what the clock allows
    assert fake.stills < f_free.stills and rep["renders"] < rep_free["renders"]


def test_a_deadline_already_passed_renders_nothing_and_leaves_the_plan(tmp_path):
    import time as _t
    plan, shots = _plan()
    before = copy.deepcopy(shots)
    fake = Fake()
    rep = ss.search(shots, plan, ss.live_variants_fn(plan), ss.LiveGate(), render=fake, cache_dir=tmp_path / "c", log=lambda *_: None, lazy=True, rounds=3, deadline=_t.time() - 5)
    assert fake.calls == 0 and shots == before and not rep["changed"]


def test_the_worst_shots_are_served_first_when_the_clock_cuts_the_batch(tmp_path, monkeypatch):
    import time as _t
    plan, shots = _plan()
    rooms = _rooms(shots, plan)
    bad = shots[rooms[2]]["zi"]
    monkeypatch.setattr(ss, "per_frame", lambda stats: 1.0)
    rendered = []
    fake = Fake(bad_zone=bad)

    def spy(p, laid, frames, prefix, scale):
        rendered.append([s.get("zi") for s in laid])
        return fake(p, laid, frames, prefix, scale)

    rep = ss.search(shots, plan, ss.live_variants_fn(plan), ss.LiveGate(), render=spy, cache_dir=tmp_path / "c", log=lambda *_: None, lazy=True, rounds=3,
                    deadline=_t.time() + 6.0 + 2 * 2 + 20 + 2 * len(shots), confirm_frames=0, slots=1)      # round 1: only ~20 stills = ~10 candidates (Dec 11 L7: the plan needs more baseline stills now, 20 s less budget)
    assert rep["stopped"].startswith("deadline"), rep
    assert set(rep["failing"]) | set(rep["unresolved"])      # the occluded shots are the ones the clock still has to serve


def test_a_round_that_resolved_nothing_ends_the_search(tmp_path):
    plan, shots = _plan()
    fake = Fake(same_look=True)      # no candidate can ever look different
    rep = ss.search(shots, plan, ss.live_variants_fn(plan), ss.LiveGate(), render=fake, cache_dir=tmp_path / "c", log=lambda *_: None, lazy=True, rounds=3)
    assert rep["rounds"] <= 2 and "resolved nothing" in rep.get("stopped", ""), rep


def test_stills_par_splits_the_frames_and_merges_stills_and_probes(tmp_path, monkeypatch):
    calls = []

    def fake_run(cmd, cwd=None, env=None, check=False):
        pre, frames = cmd[3], [int(x) for x in cmd[4].split(",")]
        calls.append(frames)
        for f in frames:
            Path(f"{pre}{f}.jpg").write_bytes(b"x")
        Path(f"{pre}probe.json").write_text(json.dumps([{"f": f} for f in frames]), encoding="utf-8")

        class R:
            returncode = 0
        return R()

    monkeypatch.setattr(qg.subprocess, "run", fake_run)
    prefix = str(tmp_path / "g_")
    rc = qg.stills_par(tmp_path, {}, prefix, ",".join(str(f) for f in range(10, 100, 10)), "0.4", "p.json", slots=3)
    assert rc == 0 and len(calls) == 3 and sorted(f for c in calls for f in c) == list(range(10, 100, 10))
    assert all(Path(f"{prefix}{f}.jpg").exists() for f in range(10, 100, 10)) and not list(tmp_path.glob("g_part*"))
    assert [p["f"] for p in json.loads(Path(f"{prefix}probe.json").read_text(encoding="utf-8"))] == list(range(10, 100, 10))
    calls.clear()
    qg.stills_par(tmp_path, {}, prefix, "10,20,30", "0.4", "p.json", slots=3)      # fewer than 6 frames: one process
    assert len(calls) == 1


def test_picks_are_judged_jointly_against_the_plan_rules_so_none_is_reverted(tmp_path):
    """Dec 11 (L10, cloud 48757456625: 6 of 9 search picks reverted whole, their repeated_shot pairs came back): candidates that are fine ALONE broke look_repeat / act_type_repeat / wide_repeat TOGETHER.
    The greedy pass now checks every candidate against the picks already taken + the planner's own later picks."""
    plan, shots = _plan()
    rooms = _rooms(shots, plan)
    for n, i in enumerate(rooms):      # four picture classes over every room shot: many pairs collide, the search moves several shots at once
        j = rooms[n % 4]
        for k in ("alt", "fr", "wr"):
            if k in shots[j]:
                shots[i][k] = copy.deepcopy(shots[j][k])
            else:
                shots[i].pop(k, None)
    nz = len(plan["live_zones"])
    base = {(f["rule"], f["shot"]) for f in qg.check_plan(shots, True, nz) if f["rule"] in ss.PLAN_RULES}
    rep = ss.run_live(shots, plan, render=Fake(), cache_dir=tmp_path / "c", log=lambda *_: None, rounds=3)
    assert rep["changed"], rep
    assert not rep.get("reverted"), rep
    now = {(f["rule"], f["shot"]) for f in qg.check_plan(shots, True, nz) if f["rule"] in ss.PLAN_RULES}
    assert now <= base

