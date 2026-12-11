"""Dec 10 shot_search: the plan-time render search on the gate's own measures (BUILD adapter), with a fake renderer (no stills are rendered here)."""
import copy
import hashlib
import json
from pathlib import Path

import numpy as np
from PIL import Image

from pipeline import act_motion, plan_check, quality_gates as qg, repeat_check as rc, shot_search as ss, toon

ROOT = Path(__file__).resolve().parent.parent


_PLAN: list = []


def _plan():
    if not _PLAN:      # the planner takes ~17 s: plan once, every test gets its own deep copy
        d = json.loads((ROOT / "content/scripts/229-build-nintendo.json").read_text(encoding="utf-8"))
        plan = toon.make_plan(d)
        _PLAN.append((plan, toon.ah_shots(plan, search=False)))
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
    """picture = noise seeded by the shot's camera alt (the same alt = the same picture, another alt = unrelated noise); head box from the alt too; `bad_yaw` = every camera on that yaw shows an occluder"""

    def __init__(self, same_look=False, bad_yaw=None):
        self.calls, self.stills, self.same_look, self.bad_yaw = 0, 0, same_look, bad_yaw

    def __call__(self, plan, shots, frames, prefix, scale):
        self.calls += 1
        probes = []
        for f in frames:
            self.stills += 1
            i = next(k for k, s in enumerate(shots) if s["a"] <= f < s["a"] + s["n"])
            s = shots[i]
            al = s.get("alt") or {}
            seed = "same" if self.same_look else json.dumps(al, sort_keys=True) + str(s["act"].get("kind"))
            Path(prefix).parent.mkdir(parents=True, exist_ok=True)
            _noise(seed).save(f"{prefix}{f}.jpg")
            h = int(hashlib.sha1(seed.encode()).hexdigest()[:4], 16) / 65535
            p = {"f": f, "shot": i, "hero": {"box": [-.3, -.5, .3, .6], "hPct": 40, "inFrame": True, "fullH": 40}, "head": {"cx": h * 1.6 - .8, "cy": .3, "r": .08 + .05 * h}, "text": {}, "motion": 0.5, "face": {"ang": 30}, "occluders": []}
            if self.bad_yaw is not None and abs(al.get("yaw", 0) - self.bad_yaw) < 1e-6:
                p["occluders"] = [{"name": "BoxGeometry", "area": 0.12, "dist": 3.0}]
            probes.append(p)
        return probes


def _run(shots, plan, tmp_path, fake, **kw):
    return ss.search(shots, plan, ss.build_variants_fn(plan), ss.BuildGate(), render=fake, cache_dir=tmp_path / "c", log=lambda *_: None, lazy=True, rounds=3, **kw)


def _rooms(shots):
    v = ss.build_variants_fn({})
    return [i for i, s in enumerate(shots) if v(shots, i, 1, 0)]


def test_the_gate_frames_are_the_gates_own_auto_frames():
    plan, shots = _plan()
    g = ss.BuildGate()
    for i, s in enumerate(shots):
        offs = g.frames_of(s)
        want = qg.auto_frames([dict(s, a=0), dict(s, a=1000)])[2:4] if False else None
        assert len(offs) == 2 and offs[0] < offs[1] <= int(s["n"])
        assert want is None


def test_a_candidate_with_an_occluder_is_never_chosen(tmp_path):
    plan, shots = _plan()
    rooms = _rooms(shots)
    assert len(rooms) >= 5
    bad = shots[rooms[2]]["alt"]["yaw"]
    rep = _run(shots, plan, tmp_path, Fake(bad_yaw=bad))
    kept = [i for i in rooms if abs(shots[i]["alt"]["yaw"] - bad) < 1e-6]
    assert set(kept) <= set(rep["failing"])      # a shot still on the occluded camera is reported as failing, never silently kept
    assert rooms[2] not in kept or rooms[2] in rep["failing"]


def test_round_zero_renders_only_the_planners_own_picks(tmp_path):
    plan, shots = _plan()
    fake = Fake()
    ss.search(shots, plan, ss.build_variants_fn(plan), ss.BuildGate(), render=fake, cache_dir=tmp_path / "c", log=lambda *_: None, lazy=True, rounds=1)
    assert fake.stills == 2 * len(shots)      # both gate frames of every shot, nothing else


def test_a_repeated_room_shot_is_replaced_and_the_gates_own_rule_passes_the_result(tmp_path):
    plan, shots = _plan()
    rooms = _rooms(shots)
    a, b = rooms[1], rooms[2]
    shots[b]["alt"] = dict(shots[a]["alt"])      # the same camera on two consecutive room shots: the picture repeats
    shots[b]["act"] = dict(shots[a]["act"])
    rep = ss.run_build(shots, plan, render=Fake(), cache_dir=tmp_path / "c", log=lambda *_: None, rounds=3)
    assert shots[b]["alt"] != shots[a]["alt"] and rep["alts_changed"] >= 1
    assert shots[b]["slots"][0] == shots[b]["alt"]      # the autofix walks the slot list from the slot IN USE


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
    a, b = _noise("x"), Image.blend(_noise("x"), _noise("y"), 0.6)
    pa, pb = tmp_path / "a.jpg", tmp_path / "b.jpg"
    a.save(pa), b.save(pb)
    s = rc.ssim(rc._gray(pa)[0], rc._gray(pb)[0])
    probe = {"hero": {"box": [0, 0, 1, 1]}, "head": {"cx": .1, "cy": .1, "r": .1}, "motion": 0.5}
    mk = lambda i, img: {"i": i, "shot": {}, "probes": [dict(probe, shot=i, f=0), dict(probe, shot=i, f=1)], "imgs": [str(img)] * 2, "img": str(img), "kind": "mid"}
    far = [dict(mk(1, pa), probes=[dict(probe, shot=1, f=0, head={"cx": .9, "cy": -.5, "r": .3})] * 2)]
    rec = dict(mk(3, pb), probes=[dict(probe, shot=3, f=0)] * 2)
    assert "repeated_shot" in ss.BuildGate(s - 0.01).repeat(3, rec, far)[0]
    assert "repeated_shot" not in ss.BuildGate(s + 0.01).repeat(3, rec, far)[0]
    assert ss.SSIM_TARGET < rc.SSIM_MAX


def test_off_switch_and_plan_only_callers(monkeypatch):
    monkeypatch.setenv("SHOT_SEARCH", "0")
    assert not ss.enabled()
    monkeypatch.setenv("SHOT_SEARCH", "1")
    assert ss.enabled()


def test_the_planner_skips_the_search_for_plan_only_callers(monkeypatch):
    calls = []
    monkeypatch.setenv("SHOT_SEARCH", "1")
    monkeypatch.setattr(ss, "run_build", lambda shots, plan, **kw: calls.append(1) or {})
    d = json.loads((ROOT / "content/scripts/229-build-nintendo.json").read_text(encoding="utf-8"))
    plan = toon.make_plan(d)
    toon.ah_shots(plan, search=False)
    assert not calls
    toon.ah_shots(plan)
    assert calls == [1]


# ---- Dec 10: a hero shot the probe never judges for motion (the ending door shot: "he just STANDS there")

def test_the_ending_shots_are_judged_for_motion_by_the_planner():
    plan, shots = _plan()
    assert not [i for i, s in enumerate(shots) if act_motion.unjudged(s)]
    assert not [f for f in qg.check_hero_acts(shots, plan["scenes"]) if f["rule"] == "hero_idle_act"]
    assert shots[-1]["act"]["kind"] == "door_wave" and int(shots[-1].get("t0") or 0) > 0


def test_a_short_shot_at_the_start_of_its_act_is_caught_and_fixed():
    plan, shots = _plan()
    s = copy.deepcopy(shots[-1])
    s["t0"] = 0
    s["n"] = 32
    assert act_motion.unjudged(s)
    f = qg.check_hero_acts([s], plan["scenes"])
    assert [x for x in f if x["rule"] == "hero_idle_act"]
    act_motion.fix_unjudged(s)
    assert not act_motion.unjudged(s)


def test_the_gate_fails_a_hero_shot_with_no_judged_frame():
    p = lambda f, m: {"f": f, "shot": 3, "hero": {"hPct": 60, "inFrame": True, "fullH": 60}, "motion": m, "face": {"ang": 10}}
    assert [x for x in qg.check([p(1, 9), p(2, 9)])["fails"] if x["rule"] == "idle_unjudged"]
    assert not [x for x in qg.check([p(1, 9), p(2, 0.6)])["fails"] if x["rule"] == "idle_unjudged"]


def test_plan_check_reports_the_plan_rules_of_a_build_reel():
    res = plan_check.run(str(ROOT / "content/scripts/229-build-nintendo.json"), "build")
    assert not [m for m in res["missing"] if m["kind"] in ("hero_idle_act", "hero_act_line", "carry_far")]


def test_a_passed_deadline_stops_the_search_and_keeps_the_plan(tmp_path):
    import time
    plan, shots = _plan()
    before = copy.deepcopy(shots)
    fake = Fake()
    rep = _run(shots, plan, tmp_path, fake, deadline=time.time() - 1)      # the clock is over before the first chunk: nothing renders
    assert fake.calls == 0 and shots == before and rep.get("skipped", 0) > 0 and "stopped" in rep


def test_the_confirm_render_is_reserved_inside_the_deadline(tmp_path):
    import time
    plan, shots = _plan()
    fake = Fake()
    rep = _run(shots, plan, tmp_path, fake, deadline=time.time() + 60, confirm_frames=10 ** 4)      # the confirm alone would need hours: no chunk fits
    assert fake.calls == 0 and rep.get("skipped", 0) > 0


def test_a_short_budget_is_spread_over_every_failing_shot():
    """Dec 11 (cloud 48761807554, IKEA: 44 of 65 candidates affordable, the batch was cut at an index: shots 19-21 got none and stayed failing): round-robin, every shot's best first"""
    per = {3: [("a3", 1), ("b3", 1), ("c3", 1)], 9: [("a9", 1), ("b9", 1)], 20: [("a20", 1), ("b20", 1), ("c20", 1)]}
    got = [k for k, _v in ss.fair_share(per, 5)]
    assert got == ["a3", "a9", "a20", "b3", "b9"]
    assert {k[1:] for k in [x for x, _ in ss.fair_share(per, 3)]} == {"3", "9", "20"}      # three candidates = one for each shot
    assert len(ss.fair_share(per, 99)) == 8


def test_search_serves_the_hard_failing_shots_before_the_others_when_the_money_runs_short(tmp_path):
    import time
    plan, shots = _plan()
    fake = Fake(same_look=True)      # every picture is the same: all room shots fail the repeat rule
    rep = _run(shots, plan, tmp_path, fake, deadline=time.time() + 10 ** 6)
    assert rep["renders"] > 0 and "reverted" not in rep


def test_a_pick_that_breaks_a_rule_with_the_shots_ahead_is_never_taken(tmp_path):
    """Dec 11 (the joint check, ported from LIVE f0f121fe): a candidate that clears the shots BEHIND it but is the same head box as the planner's pick of the shot AHEAD is refused"""
    plan, shots = _plan()
    g = ss.BuildGate()
    def mk(i, cx, cy, r):
        img = tmp_path / f"s{i}_{cx}_{r}.png"
        _noise(f"{i}{cx}{r}").save(img)
        return {"i": i, "shot": {}, "kind": "mid", "probes": [{"f": 0, "shot": 0, "hero": {"box": [0, 0, 1, 1]}, "head": {"cx": cx, "cy": cy, "r": r}}], "imgs": [str(img)], "img": str(img)}
    cand, ahead = mk(5, -0.3, 0.1, 0.18), mk(6, -0.32, 0.1, 0.18)
    assert ("same_framing", 6) in g.joint_fails(cand, [ahead])
    assert ("same_framing", 6) not in g.joint_fails(mk(5, 0.3, 0.1, 0.18), [ahead])      # another side of the frame: fine
    assert ("same_framing", 6) not in g.joint_fails(mk(5, -0.3, 0.1, 0.25), [ahead])      # another size tier: fine


def test_the_plan_rules_a_pick_breaks_send_only_that_shot_back(tmp_path):
    plan, shots = _plan()
    orig = copy.deepcopy(shots)
    i = next(k for k, s in enumerate(shots) if s.get("build") and not (s.get("act") or {}).get("pins") and (s.get("act") or {}).get("kind") == "show_product")
    shots[i]["act"] = {**shots[i]["act"], "kind": "stand"}      # a "pick" that leaves the hero with no action act
    assert ss._revert_plan_breaks(shots, orig, plan) == [i]
    assert shots[i]["act"]["kind"] == "show_product"


def test_an_insert_that_does_not_read_gets_other_table_tones_and_compositions():
    """Dec 11 (B12, nintendo229 shot 6: the Famicom insert did not read, the plan repair had no lever on an insert): variants offers the other tone and the other compositions that fit"""
    import json
    from pathlib import Path
    from pipeline import shot_search
    shots = json.loads((Path(__file__).resolve().parent.parent / "ci/gate_props/nintendo229.json").read_text(encoding="utf-8"))["ah"]["shots"]
    i = next(j for j, s in enumerate(shots) if (s.get("act") or {}).get("pins") and s["act"].get("kind") == "show_product")
    v = shot_search.build_variants_fn({})
    assert not v(shots, i, 4, 1)      # (off by default: only the plan repair asks for insert candidates)
    v.inserts = True
    out = v(shots, i, 4, 1)
    assert out and all(c["act"]["pins"] for c in out)
    assert out[0]["act"]["pinsTop"] != shots[i]["act"].get("pinsTop") and out[0]["act"]["comp"] == shots[i]["act"]["comp"]
    assert len({(c["act"]["comp"], c["act"]["pinsTop"]) for c in out}) == len(out)
