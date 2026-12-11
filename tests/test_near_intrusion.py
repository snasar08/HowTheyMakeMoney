"""Dec 11 (tea24 shot 9): near-plane intrusion gate + the extra-near-lens guard."""
import json
from pathlib import Path

from pipeline import hands, plan_check, quality_gates as q, toon

ROOT = Path(__file__).resolve().parent.parent


def _pr(f, shot, **kw):
    return {"f": f, "shot": shot, "hands": True, **kw}


def test_near_intrusion_fires_on_the_old_tea24_frame_and_not_on_a_clean_one():
    old = _pr(246, 9, near={"share": 0.121, "corner": 1.0, "dist": 0.3, "name": "SphereGeometry<Group<Group<Group[extra]<Group"})       # measured on the tea24 frame 246 (a bystander's head 0.3 m from the lens)
    old2 = _pr(256, 9, near={"share": 0.05, "corner": 1.0, "dist": 0.31, "name": "SphereGeometry"})
    clean = [_pr(5, 0, near={"share": 0, "corner": 0, "dist": 99, "name": ""}), _pr(153, 6, near={"share": 0.004, "corner": 0, "dist": 1.06, "name": "BoxGeometry"})]
    got = q.check_near([old, old2] + clean)
    assert [(f["rule"], f["shot"]) for f in got] == [("near_intrusion", 9)]
    assert "0.30 m" in got[0]["detail"]
    assert not q.check_near(clean)


def test_near_probe_and_extra_guard_are_in_the_renderer():
    pr = (ROOT / "toon/src/videos/afterhour/probe.ts").read_text(encoding="utf-8")
    assert "out.near" in pr and "NEAR_M" in pr
    ts = (ROOT / "toon/src/videos/afterhour/acts/hands.ts").read_text(encoding="utf-8")
    assert "within 1.6 m (floor distance) of EITHER camera pose" in ts
