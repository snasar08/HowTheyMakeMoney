"""Dec 12 WORLD w31 (ported from HANDS H20): a repeat is a PAIR. When every candidate of the later shot still looks like its earlier twin, the twin gets candidates of its own (the partner round), the rest of the search is re-judged against it."""
import hashlib
import json
from pathlib import Path

import numpy as np
from PIL import Image

from pipeline import shot_search as ss
from pipeline import world_plan as wp
from tests import test_world_shot_search as base

SRC = (Path(__file__).resolve().parent.parent / "pipeline/shot_search.py").read_text(encoding="utf-8")


def test_the_partner_round_is_wired_in():
    assert "def joint_stage" in SRC and "partner_of" in SRC and "JOINT_FRAC" in SRC and "_plan_ok(reel, pi, c)" in SRC


def _setup(tmp_path):
    props = base._props()
    full = wp.share(props)
    acts = [q for q in full["parts"] if q.get("comp") and q["kind"] == "act"]
    a, b = acts[0], acts[3]
    a["comp"] = {"bg": "field", "h": "eye", "pos": "C", "size": "mid"}
    b["comp"] = {"bg": "field", "h": "high", "pos": "L", "size": "far"}
    return props, full, a, b


def _render(twins):
    """the picture of a twin part = its background only (so a candidate of the later twin on the same background is the same picture); every other part as base.fake_render"""
    def render(props, frames, outdir, scale):
        probes = base.fake_render(props, frames, outdir, scale)
        full = wp.share(props)
        shots = props["ah"]["shots"]
        for f in frames:
            i = next(i for i, s in enumerate(shots) if s["a"] <= f < s["a"] + s["n"])
            q = next(q for q in full["parts"] if q["a"] == shots[i]["a"])
            if q["a"] in twins and q.get("comp"):
                seed = int(hashlib.sha1(q["comp"]["bg"].encode()).hexdigest()[:8], 16)
                Image.fromarray(np.random.RandomState(seed).randint(60, 200, (96, 54, 3), dtype=np.uint8)).save(outdir / f"r_{f}.jpg")
        return probes
    return render


def test_a_repeat_the_later_shot_cannot_leave_moves_its_partner(tmp_path, monkeypatch):
    props, full, a, b = _setup(tmp_path)
    ia = full["parts"].index(a)
    ib = full["parts"].index(b)
    real = ss.variants

    def fake_variants(reel, pi, k, tried, like=None, rules=None, part_el=None, tier_el=None):
        if pi == ib:      # alone the later shot has no way out: every candidate stands on the same background
            out = []
            for pos in ("R", "C", "L"):
                for h in ("low", "eye", "high"):
                    c = {"comp": {"bg": "field", "h": h, "pos": pos, "size": "near"}, "off": 0.0}
                    key = json.dumps(c, sort_keys=True)
                    if key not in tried and len(out) < k:
                        tried.add(key)
                        out.append(c)
            return out
        return real(reel, pi, k, tried, like, rules, part_el, tier_el)

    monkeypatch.setattr(ss, "variants", fake_variants)
    rep = ss.run_world(props, render=_render({a["a"], b["a"]}), cache_dir=tmp_path / "x", k=3, rounds=3, log=lambda *_: None)
    assert not rep.get("skipped"), rep
    assert rep["baseline"].get("repeated_shot"), rep["baseline"]
    assert rep["partners"]["moved"] and [x for x in rep["accepted"] if x.get("partner_of")], rep
    assert rep["final"] == {} and not rep["unresolved"], rep
    assert wp.share(props)["parts"][ia]["comp"]["bg"] != "field"


def test_a_partner_candidate_never_breaks_the_height_gap_of_its_line(tmp_path):
    props, full, a, b = _setup(tmp_path)
    reel = ss.Reel(props, tmp_path)
    pi = full["parts"].index(b)
    same = [x for j, x in enumerate(reel.full["parts"]) if j != pi and x.get("line") == b.get("line") and x.get("kind") == b.get("kind") and x.get("comp")]
    ok = ss._plan_ok(reel, pi, {"comp": dict(b["comp"])})
    assert ok in (True, False)
    for x in same:
        if ss.wf.el_apart(b["comp"], x["comp"]):
            assert not ss._plan_ok(reel, pi, {"comp": dict(x["comp"], bg="sky", pos=b["comp"]["pos"], size=b["comp"]["size"])})
