"""Dec 12 WORLD w33 (SCALE VARIETY): two / three medium shots of one man at ONE set piece change shot TYPE (wide -> hands insert), never only their angle."""
from pathlib import Path

from pipeline import quality_gates as qg
from pipeline import world_format as wf
from pipeline import world_plan as wp
from tests.test_world_w10 import _small

SRC = (Path(__file__).resolve().parent.parent / "toon/src/videos/afterhour/worldpic.ts").read_text(encoding="utf-8")


def test_a_line_with_hand_work_never_cuts_two_acts_in_a_row():
    sc = [{"a": i * 150, "n": 150} for i in range(5)]
    lines = [{"pic": k} for k in ("pile", "stack", "thing:satellite", "line", "earth")]
    ks = {i: [q["kind"] for q in wf.world_parts(sc, lines, "can") if q["line"] == i] for i in range(5)}
    for i in range(4):
        assert ks[i] == ["wide", "act", "insert"], ks      # scale variety: wide -> hands -> (act)
    assert ks[4] == ["wide", "act", "act"]      # earth: no hand work, the old cycle
    four = [q["kind"] for q in wf.world_parts([{"a": 0, "n": 220}], [{"pic": "pile"}], "can")]
    assert four == ["wide", "act", "insert", "wide"]


def test_every_piece_with_hand_work_gets_the_generic_grip_the_insert_rig_holds():
    assert "if (!p.grip && !ln.meas && !/^(earth|ringearth|moon)/.test(key))" in SRC and "p.dmain = [grip]; p.detail = { c: [0, 6, 3]" in SRC


def test_the_insert_stub_is_a_plan_neighbour_the_similar_shot_gate_never_pairs():
    def p(sh, kind, yaw, **k):
        return {"shot": sh, "f": 10, "world": True, "line": 0, "kind": kind, "yaw": yaw, **k}
    stub = wp.insert_stub(1, 0)
    r = qg.check([p(0, "act", 0.1), stub, p(2, "act", 0.1)])
    assert not any(f["rule"] == "similar_shot" and f["shot"] == 1 for f in r["fails"])


def test_a_demoted_wide_turns_the_next_act_of_its_line_into_a_hands_insert():
    from tests.test_world_plan import lego_props
    props = lego_props()
    full = wp.share(props)
    pi = next(i for i, q in enumerate(full["parts"]) if q["kind"] == "wide")
    si = next(i for i, s in enumerate(props["ah"]["shots"]) if s["a"] == full["parts"][pi]["a"])
    for qj in full["parts"]:      # w34: at most one insert per line, so the line starts with none
        if qj["line"] == full["parts"][pi]["line"] and qj["kind"] == "insert":
            qj["kind"] = "act"
            qj.setdefault("comp", {"bg": "field", "h": "eye", "pos": "C", "size": "mid"})
            props["ah"]["shots"][next(i for i, s_ in enumerate(props["ah"]["shots"]) if s_["a"] == qj["a"])]["world"]["kind"] = "act"
    full["parts"][pi + 1]["kind"] = "act"
    full["parts"][pi + 1].setdefault("comp", {"bg": "field", "h": "eye", "pos": "C", "size": "mid"})
    props["ah"]["shots"][si + 1]["world"]["kind"] = "act"
    rep = wp.solve(props, measure=_small(si), limit=6, max_runs=6, log=lambda *a: None)
    assert [d["shot"] for d in rep["demoted"]] == [si]
    assert [d["shot"] for d in rep["inserted"]] == [si + 1]
    assert full["parts"][pi + 1]["kind"] == "insert" and "comp" not in full["parts"][pi + 1]
    assert props["ah"]["shots"][si + 1]["world"]["kind"] == "insert"


def test_props_cut_with_an_older_kind_cycle_are_re_cut():
    from tests.test_world_plan import lego_props
    props = lego_props()
    assert not wf.recut(props)
    for s in props["ah"]["shots"]:
        if s["world"]["kind"] == "insert":
            s["world"]["kind"] = "act"
    assert wf.recut(props) and any(s["world"]["kind"] == "insert" for s in props["ah"]["shots"])
