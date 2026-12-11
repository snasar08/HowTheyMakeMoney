"""Dec 11 WORLD w4 (cloud 48721335520: repeated_shot / idle_unjudged / head_edge): stale cuts are re-cut, a head at the frame edge dollies the wide out, repeated shots search other layout cells."""
import json
from pathlib import Path

from pipeline import quality_gates as qg, shot_search as ss, world_format as wf, world_plan as wp
from tests.test_world_plan import fake_probe, lego_props

ROOT = Path(__file__).resolve().parent.parent


def test_stale_cuts_are_recut_by_the_current_planner():
    """ci/gate_props/mms.json was cut before the world_parts TAIL change: its shot 4 (33 frames, 17 of them the flight to the next pad) has a later gate frame at 0.53 s, never judged"""
    props = json.loads((ROOT / "ci/gate_props/mms.json").read_text(encoding="utf-8"))
    stale = qg.unjudged_world_shots(props["ah"]["shots"])
    if not stale:      # the file was regenerated since: nothing to re-cut
        assert not wf.recut(props)
        return
    assert wf.recut(props)
    assert qg.unjudged_world_shots(props["ah"]["shots"]) == []
    assert not wf.recut(props)      # a second call changes nothing


def test_current_planner_cuts_every_world_shot_with_a_judged_frame():
    props = lego_props()
    assert qg.unjudged_world_shots(props["ah"]["shots"]) == []


def test_head_at_the_edge_dollies_the_wide_out():
    """a wide whose head sits at the frame edge at every composition takes a longer camera distance (wk), where it passes"""
    props = lego_props()
    full = wp.share(props)
    wide = next(q for q in full["parts"] if q["kind"] == "wide")
    si = next(i for i, s in enumerate(props["ah"]["shots"]) if s["a"] == wide["a"])

    def measure(pr, cs):
        out = []
        fl = pr["ah"]["shots"][0]["world"]["full"]["lines"]
        for c in cs:
            for p in fake_probe(c, pr, {}):
                if p["shot"] == si and p["kind"] == "wide":
                    near = float(c.get("wk", fl[p["line"]].get("wk", 1.0))) < 1.2
                    p["head"] = [0.8, 0.0, 0.2, 0.1, 1] if near else [0.5, 0.0, 0.1, 0.06, 1]
                out.append(p)
        return out
    rep = wp.solve(props, measure=measure, log=lambda *a: None)
    assert float(full["lines"][wide["line"]].get("wk", 1.0)) >= 1.2
    assert not [u for u in rep["unsolvable"] if u["shot"] == si]


def test_spread_covers_different_cells_and_avoids_the_repeated_one():
    ranked = [{"bg": b, "h": h, "pos": p, "size": "mid"} for b in ("factory", "field") for h in ("low", "eye", "high") for p in ("L", "C", "R")]
    avoid = [{"bg": "tower", "h": "high", "pos": "R", "size": "far"}]
    out = ss.spread(ranked, avoid, 5)
    first = out[:5]
    assert all((c["h"], c["pos"]) != ("high", "R") for c in out)
    assert len({(c["h"], c["pos"]) for c in first}) == 5
    assert ss.spread(ranked, [], 5) == ranked      # no repeat named: the planner's ranking as it was


def test_looks_like_reads_the_gate_detail():
    v = {"fails": [{"rule": "repeated_shot", "shot": 6, "detail": "looks like shot 2: SSIM 0.57 > 0.45 (32x57)"}, {"rule": "payoff_small", "shot": 0, "detail": "x"}]}
    assert ss.looks_like(v) == {6: [2]}


def test_comp_rank_spreads_height_and_place_cells():
    used = [{"bg": "factory", "h": "low", "pos": "L", "size": "near"}, {"bg": "field", "h": "eye", "pos": "C", "size": "mid"}, {"bg": "tower", "h": "high", "pos": "R", "size": "far"}]
    first = wf.comp_rank(used, 3)[0]
    assert all((first["h"], first["pos"]) != (u["h"], u["pos"]) for u in used)


def test_handheld_play_is_real_play_not_a_sway():
    """Sam: no idle dancing, every motion IS the line's action: the handheld line uses the play_pad pose (hands hold + steer the console, it tilts with them, a lean-back win beat); the hero's body does not sway"""
    ch = (ROOT / "toon/src/videos/afterhour/char.ts").read_text(encoding="utf-8")
    wpc = (ROOT / "toon/src/videos/afterhour/worldpic.ts").read_text(encoding="utf-8")
    assert 'case "play_pad"' in ch and '"play_pad", "eat"' in ch
    assert 'pose: "play_pad"' in wpc and "body.rotation.z = Math.sin(t * 2.4)" in wpc
    assert "Math.sin(t * 2.2) * 0.2" not in wpc
