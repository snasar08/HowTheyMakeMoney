"""Dec 11 LIVE round 5 (cloud 48730028237): oprah face_dark (zone grade), messi subject_occluded (deal partner in front), jokic idle (stale prop matrices in the probe)"""
from pathlib import Path

from pipeline import quality_gates as qg, room_kits as rk, shot_search

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "toon/src/videos/afterhour"


def test_probe_idle_window_reads_the_props_where_they_were_at_each_sample():
    """jokic 9 (a real jump shot, 2.2 m of motion, 'idle': hands 0.89 m from any prop): the shot's ball lives outside his rig, Box3.setFromObject read its matrix from the LAST render, not from the sampled time"""
    s = (SRC / "probe.ts").read_text(encoding="utf-8")
    a = s.index("handNear = 9;")
    win = s[a:a + 1500]
    assert "p.poseAt(p.tl - dt); scene.updateMatrixWorld(true);" in win and "hero.root.updateMatrixWorld(true);\n      const hl" not in win
    scan = s[s.index("if (p.scan)"):]
    assert "p.poseAt(tt - dt); scene.updateMatrixWorld(true);" in scan


def test_pair_camera_keeps_the_subject_visible_and_searches_the_azimuth():
    """messi 5 (subject 73-75% visible): the lens on the partner's side put him in front of the hero; the solver tests the gate's own subject ray-cast and swings back toward square-on"""
    b = (SRC / "buildroom.ts").read_text(encoding="utf-8")
    p = (SRC / "probe.ts").read_text(encoding="utf-8")
    ah = (SRC / "Ah.tsx").read_text(encoding="utf-8")
    assert "export const subjectCast" in p and "out.subj = subjectCast(" in p and "export const subjectFit" in p
    assert "subjectFit(bb.root, hrt, pc, 0.9)" in ah
    assert "const azs = [" in b and "for (const az of azs)" in b


def test_search_and_loop_refresh_the_stored_zone_faces():
    import inspect
    assert "refresh_zone_faces" in inspect.getsource(shot_search.run_live) and "refresh_zone_faces" in inspect.getsource(qg.run_loop)
    assert "zone_face_dark" in shot_search.PLAN_RULES


def test_oprah_edit_zone_faces_are_predicted_where_they_were_measured():
    """cloud 48730028237: her face measured 32-48 in the edit zone (old grade) and 41-57 in press; the model must land near that, not at 66 / 71"""
    old = {"edit": (0.7, 0.7, 1.15), "press": (0.8, 0.85, 1.15)}
    for kind, (lo, hi) in {"edit": (32, 48), "press": (41, 57)}.items():
        keep = rk.ZONE_MOOD[kind]
        try:
            rk.ZONE_MOOD[kind] = old[kind]
            assert lo - 8 <= rk.zone_face_luma("#8a5a3c", kind) <= hi + 8, (kind, rk.zone_face_luma("#8a5a3c", kind))
        finally:
            rk.ZONE_MOOD[kind] = keep
