"""w61: world scripts need hook / gag / payoff beats, the gag reaches the plan and keeps its picture, the job clock is wider, the 3 new topics lint"""
import json
import pathlib

from pipeline import toon, world_format as wf

R = pathlib.Path(__file__).resolve().parent.parent
NEW = ("283-world-barbie-dolls", "284-world-big-mac-burgers", "285-world-maersk-containers")


def load(n):
    return json.loads((R / f"content/scripts/{n}.json").read_text(encoding="utf-8"))


def test_new_topics_lint_clean_with_distinct_skeletons():
    sk = []
    for n in NEW:
        sc = load(n)
        assert wf.lint_world(sc) == [], n
        sk.append(sc["skeleton"])
        assert sc["sources"]
    assert len(set(sk)) == 3 and not set(sk) & {"timeline", "your_town", "race"}


def test_arc_lint_blocks_missing_beats():
    sc = load(NEW[0])
    for t in (t for s in sc["scenes"] for t in s["toon"]):
        t.pop("arc", None)
    errs = wf.arc_errors(sc)
    assert any("hook" in e for e in errs) and any("payoff" in e for e in errs) and any("GAG" in e for e in errs)
    sc = load(NEW[1])
    for s in sc["scenes"]:
        for t in s["toon"]:
            if t.get("gag"):
                t["gag"] = "nope"
    assert any("gag" in e for e in wf.arc_errors(sc))
    assert wf.arc_errors({**load("282-world-spam-cans")}) == []      # older scripts keep working


def test_gag_reaches_plan_and_lines_and_keeps_its_picture():
    for n, g in zip(NEW, ("topple", "buried", "overflow")):
        plan = toon.make_plan(load(n))
        lines = wf.world_lines(plan)
        assert [ln["gag"] for ln in lines if ln.get("gag")] == [g]
        gl = next(ln for ln in lines if ln.get("gag"))
        assert gl["pic"] in ("pile", "stack", "thing:truck")


def test_renderer_has_gag_acts_and_taller_stack_wide():
    ts = (R / "toon/src/videos/afterhour/worldpic.ts").read_text(encoding="utf-8")
    assert "const gagFx" in ts and "if (ln.gag) gagFx(p, ln, th, i)" in ts and "wide: { ...wideS, fit: true }" in ts


def test_job_clock_is_longer():
    src = (R / "ci/run_gate.py").read_text(encoding="utf-8")
    assert "96 * 60.0" in src and "104 * 60.0" in src
    assert "timeout-minutes: 115" in (R / ".github/workflows/style-gate.yml").read_text(encoding="utf-8")
    job = json.loads((R / "ci/gate_job.json").read_text(encoding="utf-8"))
    assert job["budget_min"] >= 80 and job["hard_min"] <= 104 and len(job["reels"]) == 5
