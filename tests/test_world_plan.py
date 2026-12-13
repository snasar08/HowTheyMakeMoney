"""Dec 9 WORLD plan-time framing (pipeline/world_plan.py): the planner measures the camera of every (shot, composition) candidate and walks the ranking until the gate functions pass."""
import json
import os
import zlib
from pathlib import Path

import pytest

from pipeline import toon, world_format as wf, world_plan as wp

ROOT = Path(__file__).resolve().parent.parent
LEGO = ROOT / "content/scripts/233-world-lego-bricks.json"


def lego_props() -> dict:
    plan = toon.make_plan(json.loads(LEGO.read_text(encoding="utf-8")))
    return {"plan": plan, "ah": {"shots": toon.ah_shots(plan)}}


def fake_probe(c: dict, props: dict, bad: dict) -> list:
    """what the renderer would measure for candidate c: a healthy hero + payoff, varied by the composition, except for the compositions in `bad` (shot -> {rule})"""
    full = props["ah"]["shots"][0]["world"]["full"]
    shot = props["ah"]["shots"][c["shot"]]
    part = full["parts"][c["part"]]
    comp = c["comp"] or {}
    h = zlib.crc32(json.dumps(sorted(comp.items())).encode()) % 1000 / 1000
    out = []
    for n, fq in enumerate(c["fracs"]):
        f = shot["a"] + int(shot["n"] * fq)
        cx, cy = (h * 1.2 - 0.6) + (0.02 if n else 0), (h * 0.9 - 0.45) * 0.5
        hp = 40 + 14 * h
        p = {"f": f, "shot": c["shot"], "cand": c["id"], "world": True, "line": part["line"], "kind": part["kind"], "pose": "carry", "act": "load_truck", "yaw": h * 6, "tl": 1.0, "facing": 0.6, "limb": 1.0, "motion": 1.0,
             "hero": {"box": [cx - 0.2, cy - 0.3, cx + 0.2, cy + 0.3], "hPct": hp, "fullH": hp, "inFrame": True}, "face": [cx, cy + 0.2, 0.05, 1], "pres": 0.0, "headHidden": 0.0}
        if part["kind"] == "wide":
            p["payoff"] = [-0.5, -0.6, 0.5, 0.6]
        if part["kind"] == "insert":
            p["insert"] = True
        for rule in bad.get((c["shot"], comp.get("bg")), ()):
            if rule == "hero_small":
                p["hero"]["hPct"] = p["hero"]["fullH"] = 12.0
            if rule == "face_covered":
                p["headHidden"] = 0.6
                p["headBy"] = "BoxGeometry"
        out.append(p)
    return out


def test_planner_walks_the_ranking_until_the_gate_functions_pass():
    """every composition of one background is measured as a covered face / a tiny hero: the planner takes the next ranked composition, the chosen plan passes the same check()"""
    props = lego_props()
    full = wp.share(props)
    first = {pi: dict(q["comp"]) for pi, q in enumerate(full["parts"]) if q.get("comp")}
    bad = {}
    for pi, comp in first.items():      # the compositions the old planner picked are exactly the ones that fail
        si = next(i for i, s in enumerate(props["ah"]["shots"]) if s["a"] == full["parts"][pi]["a"])
        bad[(si, comp["bg"])] = ("face_covered" if pi % 2 or full["parts"][pi]["kind"] == "wide" else "hero_small",)
    rep = wp.solve(props, measure=lambda pr, cs: [p for c in cs for p in fake_probe(c, pr, bad)], log=lambda *a: None)
    assert rep["ok"], rep["unsolvable"]
    full = props["ah"]["shots"][0]["world"]["full"]
    for pi, comp in first.items():
        si = next(i for i, s in enumerate(props["ah"]["shots"]) if s["a"] == full["parts"][pi]["a"])
        assert full["parts"][pi]["comp"]["bg"] != comp["bg"], (pi, "kept the failing composition")
    keys = [wp.repeat_key(q["comp"], q) for q in full["parts"] if q.get("comp")]
    assert len(keys) == len(set(keys))      # the repeat key (background + height + size + side) never repeats
    pk = [k for q in full["parts"] if q.get("comp") for k in wp.same_pic_keys(q["comp"], q, str(full["lines"][q["line"]]["pic"]))]
    assert len(pk) == len(set(pk))      # ... nor the same picture from the same side at the same height and place


def test_planner_reports_a_part_no_composition_can_solve():
    """a thing too big for any camera (payoff_small whatever the composition) is reported as unsolvable, with the rule"""
    props = lego_props()
    full = wp.share(props)
    wide = next(q for q in full["parts"] if q["kind"] == "wide")
    si = next(i for i, s in enumerate(props["ah"]["shots"]) if s["a"] == wide["a"])

    def measure(pr, cs):
        out = []
        for c in cs:
            for p in fake_probe(c, pr, {}):
                if p["shot"] == si and p["kind"] == "wide":
                    p["payoff"] = [-0.1, -0.1, 0.1, 0.1]
                out.append(p)
        return out
    rep = wp.solve(props, measure=measure, limit=6, demote=False, log=lambda *a: None)
    assert not rep["ok"] and [u["shot"] for u in rep["unsolvable"]] == [si] and "payoff_small" in rep["unsolvable"][0]["rules"]


def test_comp_rank_first_is_comp_pick():
    assert wf.comp_rank([], 0)[0] == wf.comp_pick([], 0) and len(wf.comp_rank([], 0)) > 40


def test_world_plan_runs_in_the_plan_command():
    """toon.py plan solves the framing at PLAN time for a world script"""
    src = (ROOT / "pipeline/toon.py").read_text(encoding="utf-8")
    assert "world_plan.solve" in src
    ts = (ROOT / "toon/src/videos/afterhour/Ah.tsx").read_text(encoding="utf-8")
    assert "planProbe" in ts and (ROOT / "toon/scripts/planprobe.mjs").exists()


@pytest.mark.skipif(not wp.available(), reason="needs toon/node_modules and node or deno (the real scene)")
def test_lego_plan_passes_the_plan_time_checks():
    """Dec 9: the LEGO script as the planner solved it (ci/gate_props/lego.json): the measured camera of every wide / act shot passes the gate functions (hero size band, payoff_small, face_covered, presenting,
    repeat) BEFORE anything is rendered; the plan is the one `toon plan` makes for the script"""
    props = json.loads((ROOT / "ci/gate_props/lego.json").read_text(encoding="utf-8"))
    fresh = lego_props()["ah"]["shots"]
    assert [(s["a"], s["n"]) for s in props["ah"]["shots"]] == [(s["a"], s["n"]) for s in fresh]      # still the plan of the script
    assert props["world_plan"]["ok"] and not props["world_plan"]["unsolvable"]
    assert wp.verify(props) == []


@pytest.mark.skipif(not wp.available() or os.environ.get("WORLD_PLAN_SOLVE") != "1", reason="slow (about 7 measuring runs): WORLD_PLAN_SOLVE=1")
def test_lego_plan_solves_from_scratch():
    props = lego_props()
    rep = wp.solve(props, log=lambda *a: None)
    assert rep["ok"] and not rep["final_fails"], json.dumps(rep["unsolvable"], default=str)


def test_same_act_hero_place_and_coverage_is_one_picture():
    """round 11 (lego12 repeated_shot 11~2): the same act with the hero on the same place of the frame and the same pad coverage is the same picture from any height / side"""
    a = {"bg": "field", "h": "high", "pos": "R", "size": "near"}
    b = {"bg": "mountain", "h": "low", "pos": "R", "size": "near"}
    part = {"kind": "act", "side": -1}
    assert set(wp.same_pic_keys(a, part, "tower")) & set(wp.same_pic_keys(b, dict(part, side=1), "tower"))
    assert not set(wp.same_pic_keys(a, part, "tower")) & set(wp.same_pic_keys(dict(b, pos="C"), dict(part, side=1), "tower"))
