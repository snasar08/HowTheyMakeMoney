import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HANDS_TS = (ROOT / "toon/src/videos/afterhour/acts/hands.ts").read_text(encoding="utf-8")


def test_mid_head_cover_search_reads_the_settled_rig():
    """H16 (cloud 48905880324, lemonade229 shots 12 + 16: the gate measured the head over 12-13% of the work, the mid fit's first sweep read 0.04 and stopped): the first sweep of the times runs on the rig state of the previous camera / time,
    so every cover reading (the start and each slide / scale tried) is the SECOND sweep; local stills of both shots: 12 / 13% -> 0 (the work slides 0.3 m away from his head)."""
    assert "const cov = () => { covered(); return covered(); };" in HANDS_TS
    assert "let cv = cov(), bestCfg" in HANDS_TS and "setKs(k, dx); cv = cov();" in HANDS_TS
    assert "cv = covered()" not in HANDS_TS


def test_cloud_job_keeps_time_for_the_autofix_round():
    """H15 run: lemonade229 'deadline before autofix round 1 (267 s left, a round takes 405 s)', cocoa230 72 s left; the 60 min workflow timeout holds a 50 min script budget + the ~6 min set-up / collect"""
    job = json.loads((ROOT / "ci/gate_job.json").read_text(encoding="utf-8"))
    assert 48 <= job["budget_min"] <= 50
