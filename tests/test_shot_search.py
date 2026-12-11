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
