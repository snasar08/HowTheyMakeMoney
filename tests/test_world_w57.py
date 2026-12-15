from pathlib import Path

R = Path(__file__).resolve().parents[1]


def test_place_only_phase_stretches_to_the_judged_span():      # w57 jellybelly: a 6.4 s ring line
    s = (R / "toon/src/videos/afterhour/worldpic.ts").read_text(encoding="utf-8")
    assert "XP = Math.min(6" in s and "X <= XP + 1e-9; X += 0.25) { const r = search(X, true)" in s


def test_job_budget_scales_with_frames_inside_the_job_clock():
    s = (R / "ci/run_gate.py").read_text(encoding="utf-8")
    assert "nfr / 700.0), 96 * 60.0" in s and "max(hard, budget + 360.0), 135 * 60.0" in s
