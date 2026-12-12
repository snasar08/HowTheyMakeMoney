"""Dec 12 (H21): a repeat the render MEASURED is cured at the PLAN level: the measured pair becomes a forbidden pair of the mid allocator, only the shots that move are re-rendered, the re-plan stays when it leaves fewer fails."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from pipeline import framing_slots as fsl, hands, quality_gates as qg, shot_search as ss  # noqa: E402
from test_shot_search import Fake, _mids, _plan  # noqa: E402


def _look(shot):
    a = shot["act"]["arg"]
    return a["slot"][2], hands.cam_elev_at(a["view"], a["hs"], a.get("dolly") or 1.0, a.get("pan")), hands.LAY_CLASS.get(a.get("lay"), "rect"), a["view"]


class _PairGate(ss.HandsGate):
    """the render 'measures' the listed pairs as one picture while the two shots share a size tier and sit < CELL_EL deg apart in camera height (the cure the allocator must find: another size tier / height)"""

    def __init__(self, pairs):
        super().__init__()
        self.pairs = pairs

    def _bad(self, i, shot, e):
        if (e["i"], i) not in self.pairs:
            return False
        r1, e1, c1, v1 = _look(shot)
        r2, e2, c2, v2 = _look(e["shot"])
        return abs(r1 - r2) / max(r1, r2) < fsl.SIZE_APART and abs(e1 - e2) < fsl.CELL_EL and not (c1 != c2 and hands.cam_base(v1) != hands.cam_base(v2))

    def repeat(self, i, rec, earlier):
        return (["repeated_shot"] if any(self._bad(i, rec["shot"], e) for e in earlier) else []), 0.0

    def partners(self, i, rec, earlier):
        return [e["i"] for e in earlier if (e["i"], i) in self.pairs]


def test_a_measured_pair_is_replanned_and_only_the_moved_shots_are_drawn(tmp_path):
    plan, shots = _plan()
    m = _mids(shots)
    pair = next((m[a], m[b]) for b in range(4, len(m)) for a in range(b - 3) if abs(_look(shots[m[a]])[0] - _look(shots[m[b]])[0]) / 0.24 < fsl.SIZE_APART and abs(_look(shots[m[a]])[1] - _look(shots[m[b]])[1]) < fsl.CELL_EL)
    gate = _PairGate({pair})
    gate.plan_base = hands.plan_rule_fails(shots)
    fake = Fake()
    before = [ (s["act"]["arg"].get("view"), s["act"]["arg"].get("slot"), s["act"]["arg"].get("lay")) for s in shots]
    rep = ss.search(shots, plan, lambda s, i, k, r: [], gate, render=fake, cache_dir=tmp_path / "c", log=lambda *_: None)
    assert rep["unresolved"] == [] and rep["replan"]["kept"], rep
    moved = [i for i, s in enumerate(shots) if before[i] != (s["act"]["arg"].get("view"), s["act"]["arg"].get("slot"), s["act"]["arg"].get("lay"))]
    assert pair[1] in moved or pair[0] in moved
    assert sorted(moved) == sorted(rep["changed"]) and len(moved) < len(m)      # only the shots that had to move, not a new plan
    assert fake.stills <= len(shots) + len(moved) * 2      # the planner's picks once + one still per moved shot (fracs) at most
    assert not hands.plan_rule_fails(shots) - gate.plan_base      # the re-plan breaks no plan rule


def test_a_replan_that_leaves_no_fewer_fails_is_dropped(tmp_path):
    plan, shots = _plan()
    m = _mids(shots)

    class Never(_PairGate):
        def _bad(self, i, shot, e):
            return (e["i"], i) in self.pairs      # no allocation can cure it: always measured as one picture

    gate = Never({(m[0], m[5])})
    gate.plan_base = hands.plan_rule_fails(shots)
    before = [dict(s["act"]["arg"]) for s in shots]
    rep = ss.search(shots, plan, lambda s, i, k, r: [], gate, render=Fake(), cache_dir=tmp_path / "c", log=lambda *_: None)
    assert rep["unresolved"] == [m[5]] and not (rep.get("replan") or {}).get("kept")
    assert [dict(s["act"]["arg"]) for s in shots] == before


def test_the_planners_composition_model_is_the_gates():
    assert hands.LAY_CLASS == qg.TABLE_CLASS      # table class: the planner's map = the gate's
    from pipeline import repeat_check as rc
    a, b = (0.14, 0.34, 0.21, 5.0, "round"), (-0.4, 0.34, 0.21, 6.0, "round")      # cocoa230 15 vs 7: the head side is folded, 0.26 apart of 0.30
    assert rc.comp_dist(a, b) <= 1.0 and rc.comp_dist((*a[:4], "rect"), b) > 1.0
    assert hands.cam_base("actmidYr") == "actmidY" and hands.cam_base("actmidR") == "actmidR"
