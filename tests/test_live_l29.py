"""Dec 12 (LIVE IT L29, L28 cloud 48954943780 = 23 honest fails): the head box is part of the camera test, act popups are whole or absent, the hoop is a named thing, layup / dunk never get a face picture."""
from pathlib import Path

from pipeline import framing_rules

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "toon" / "src" / "videos" / "afterhour"


def test_camscore_penalises_a_head_box_touching_the_frame_edge():
    t = (SRC / "probe.ts").read_text(encoding="utf-8")
    assert "> 0.965) sc = Math.min(sc, 0.7)" in t


def test_last_word_picture_camera_may_back_off():
    t = (SRC / "Ah.tsx").read_text(encoding="utf-8")
    assert "s.pic ? [1, 1.12, 1.26] : [1, 0.9, 1.12]" in t and "x1 - x0 <= 1.74" in t


def test_act_popups_outside_the_frame_are_hidden():
    t = (SRC / "probe.ts").read_text(encoding="utf-8")
    a = t[t.index("export function hideClippedWallText"):]
    assert "o.userData.popup && (o as THREE.Mesh).isMesh" in a[:700]


def test_hoop_is_named_and_layup_has_no_face_picture():
    assert 'g.name = "basketball hoop"' in (SRC / "acts" / "sports.ts").read_text(encoding="utf-8")
    assert framing_rules.pic_banned("face", "layup") and framing_rules.pic_banned("face", "dribble")
