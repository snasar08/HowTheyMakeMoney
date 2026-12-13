from pathlib import Path

from pipeline import world_plan as wp

ROOT = Path(__file__).resolve().parent.parent


def test_wide_with_any_work_rule_demotes():
    assert wp.ACT_RULES <= wp.DEMOTE_WIDE and {"hero_idle", "presenting"} <= wp.DEMOTE_TRIGGER


def test_measure_par_splits_and_keeps_every_candidate():
    seen = []

    def fake(props, cands):
        seen.append(len(cands))
        return [{"cand": c["id"]} for c in cands]
    orig = wp.measure_node
    wp.measure_node = fake
    try:
        cs = [{"id": i} for i in range(400)]
        out = wp.measure_par({}, cs, slots=3)
        assert sorted(p["cand"] for p in out) == list(range(400)) and len(seen) == 3
        seen.clear()
        wp.measure_par({}, cs[:100], slots=3)
        assert seen == [100]
    finally:
        wp.measure_node = orig


def test_plan_gets_more_time():
    assert "min(budget * 0.50, 1560.0)" in (ROOT / "ci/run_gate.py").read_text(encoding="utf-8")
