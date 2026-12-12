"""Dec 12 WORLD w32: the recurring pairs of w28-w31 are cured at their root. (1) the act camera keeps ONE side of each of the previous two acts of its line for the whole shot (the gate's similar_shot compares the previous 2 shots and takes the MEDIAN yaw of the 2 gate frames: a camera
swinging across an earlier act's yaw landed on it), (2) the plan-level re-plan (from HANDS H21): the measured repeat pairs are forbidden pairs of replan_alloc, only changed shots are rendered, the re-plan is kept only with fewer fails."""
import hashlib
import json
from pathlib import Path

import numpy as np
from PIL import Image

from pipeline import shot_search as ss
from pipeline import world_format as wf
from pipeline import world_plan as wp
from tests import test_world_shot_search as base

ROOT = Path(__file__).resolve().parent.parent
SRC = (ROOT / "pipeline/shot_search.py").read_text(encoding="utf-8")
TS = (ROOT / "toon/src/videos/afterhour/worldpic.ts").read_text(encoding="utf-8")


def test_the_act_camera_keeps_one_side_of_the_last_two_acts():
    assert "pySide" in TS and "pyPrev: number[]" in TS and "slice(-2)" in TS and "pySide[k] * wrapA" in TS


def test_the_replan_is_wired_in_after_the_partner_round():
    assert "def replan_stage" in SRC and "replan_alloc(" in SRC and "REPLAN_ROUNDS" in SRC 
    assert SRC.rindex("replan_stage()") > SRC.index("for stage in (0, 1)")


def _parts():
    props = base._props()
    full = wp.share(props)
    return props, full


def test_the_allocator_separates_a_forbidden_pair_by_height_and_keeps_the_plan_rules():
    props, full = _parts()
    parts, lines = full["parts"], full["lines"]
    cp = [i for i, q in enumerate(parts) if q.get("comp")]
    a, b = cp[0], cp[4]
    parts[a]["comp"] = {"bg": "field", "h": "eye", "pos": "C", "size": "mid"}
    parts[b]["comp"] = {"bg": "tower", "h": "eye", "pos": "L", "size": "near"}
    el = {a: 5.0, b: 5.0}
    tier = {"low": 1.5, "eye": 5.0, "high": 12.0}
    out = ss.replan_alloc(parts, [(a, b)], {a, b}, 0, el, tier, set(), lines)
    assert out and set(out) <= {a, b}
    ca, cb = out.get(a, parts[a]["comp"]), out.get(b, parts[b]["comp"])
    est = lambda c: tier.get(wf.tier_key(c), wf.el_deg(c))      # noqa: E731
    assert abs(est(ca) - est(cb)) >= ss.PAIR_EL
    # a tried allocation is never returned twice
    sig = tuple(sorted((j, wp.key(c)) for j, c in out.items()))
    again = ss.replan_alloc(parts, [(a, b)], {a, b}, 0, el, tier, {sig}, lines)
    assert again != out


def test_the_allocator_moves_nothing_when_no_pair_is_forbidden():
    props, full = _parts()
    assert ss.replan_alloc(full["parts"], [], {0}, 99, {}, {}, set(), full["lines"]) is None


def _render(sameheight_look_alike):
    """the picture of a part = noise seeded by its camera height tier only (parts of one height look alike), every other part as base.fake_render"""
    def render(props, frames, outdir, scale):
        probes = base.fake_render(props, frames, outdir, scale)
        full = wp.share(props)
        shots = props["ah"]["shots"]
        for f in frames:
            i = next(i for i, s in enumerate(shots) if s["a"] <= f < s["a"] + s["n"])
            q = next(q for q in full["parts"] if q["a"] == shots[i]["a"])
            if q["a"] in sameheight_look_alike and q.get("comp"):
                seed = int(hashlib.sha1(wf.tier_key(q["comp"]).encode()).hexdigest()[:8], 16)
                Image.fromarray(np.random.RandomState(seed).randint(60, 200, (96, 54, 3), dtype=np.uint8)).save(outdir / f"r_{f}.jpg")
        for p in probes:
            q = next(q for q in full["parts"] if q["a"] == shots[p["shot"]]["a"])
            if q.get("comp"):      # the lens height the gate would measure (probe camP / heroP): the tier's nominal elevation
                import math
                e = math.radians(wf.el_deg(q["comp"]))
                p["camP"], p["heroP"] = [10.0 * math.cos(e), 1.0 + 10.0 * math.sin(e), 0.0], [0.0, 0.0, 0.0]
        return probes
    return render


def test_the_replan_cures_a_pair_of_one_height_the_search_cannot_leave(tmp_path, monkeypatch):
    props, full = _parts()
    parts = full["parts"]
    cp = [i for i, q in enumerate(parts) if q.get("comp") and q["kind"] == "act"]
    a, b = cp[0], cp[3]
    parts[a]["comp"] = {"bg": "field", "h": "eye", "pos": "C", "size": "mid"}
    parts[b]["comp"] = {"bg": "tower", "h": "eye", "pos": "L", "size": "near"}
    monkeypatch.setattr(ss, "variants", lambda *args, **kw: [])      # the search levers are spent: only the plan-level re-plan is left
    rep = ss.run_world(props, render=_render({parts[a]["a"], parts[b]["a"]}), cache_dir=tmp_path / "x", k=3, rounds=2, log=lambda *_: None)
    assert not rep.get("skipped"), rep
    assert rep["baseline"].get("repeated_shot"), rep["baseline"]
    assert [r for r in rep.get("replan", []) if r.get("kept")], rep
    assert rep["final"].get("repeated_shot", 0) < rep["baseline"]["repeated_shot"], rep
    after = wp.share(props)["parts"]
    assert wf.tier_key(after[a]["comp"]) != wf.tier_key(after[b]["comp"])
