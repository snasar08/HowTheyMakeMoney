import json
from pathlib import Path

import numpy as np
from PIL import Image

from pipeline import framing_slots as fsl, hands, plan_pix, quality_gates as qg, shot_search as ss

ROOT = Path(__file__).resolve().parent.parent


def _probe(buried):
    return {"shot": 0, "f": 1, "hands": True, "rig": True, "obj": {"share": 0.3, "full": True, "box": [-0.5, -0.5, 0.5, 0.5], "buried": buried, "handsIn": 2, "colours": 4}}


def test_object_buried_fails_a_note_sunk_into_its_tray():
    """H12, tea228 shot 16: the tray slab (2 cm) was thicker than the note (1.4 cm): an empty tray and a pen in the picture"""
    shots = [{"act": {"kind": "hand_write", "arg": {"sub": "write"}}}]
    assert any(f["rule"] == "object_buried" for f in qg.check_hands([_probe(0.95)], shots))
    assert not any(f["rule"] == "object_buried" for f in qg.check_hands([_probe(0.07)], shots))
    assert qg.BURIED_MAX <= 0.5      # (a tightening only)
    assert "object_buried" in plan_pix.OBJ_RULES
    assert "object_buried" in Path(qg.__file__).read_text(encoding="utf-8").split("hand_rules = (")[1].split(")")[0]


def test_note_rests_on_top_of_a_tray_or_board():
    src = (ROOT / "toon/src/videos/afterhour/acts/hands.ts").read_text(encoding="utf-8")
    assert "LIFT" in src and "c.lift" in src      # H22: make() lifts the whole step onto the tray / board (objects + hands), not just the note
    assert "buried" in (ROOT / "toon/src/videos/afterhour/probe.ts").read_text(encoding="utf-8")


def _pic(tmp_path, name, kind):
    a = np.zeros((192, 108), dtype=np.uint8)
    if kind == "A":
        a[:96] = 200
        a[96:] = 40
        a[60:120, 10:50] = 120
    elif kind == "A2":      # the same layout, a few pixels off
        a[:96] = 205
        a[96:] = 45
        a[62:122, 12:52] = 118
    else:      # another layout: bands the other way round
        a[:, :54] = 30
        a[:, 54:] = 220
        a[20:80, 70:100] = 90
    p = tmp_path / f"{name}.png"
    Image.fromarray(a).save(p)
    return str(p)


def _rec(i, img, rig_first, rig_last, kind=None):
    probes = [{"f": 25, "rig": rig_first, "head": {"cx": 0.1, "cy": 0.1, "r": 0.2}, "camEl": 20}, {"f": 60, "rig": rig_last, "head": {"cx": 0.1, "cy": 0.1, "r": 0.2}, "camEl": 20}]
    return {"i": i, "shot": {"act": {"kind": "hand_pour_mid", "arg": {}}, "view": f"v{i}"}, "probes": probes, "img": img, "imgs": [img]}


def test_kind_is_the_gates_middle_frame_not_any_frame():
    """H13: a mid has rig=True in its 25% frame and an insert rig=False there; `any frame` made 7 of 9 tea228 mids INSERTS, so the plan-time preview never compared them with each other (tea 9 vs 1 = 0.47 read clean in 6 cloud runs)"""
    g = ss.HandsGate()
    assert g.kind({}, [{"f": 25, "rig": True}, {"f": 60, "rig": False}]) == "mid"
    assert g.kind({}, [{"f": 25, "rig": False}, {"f": 60, "rig": True}]) == "insert"
    assert g.kind({}, [{"f": 60, "rig": True}]) == "insert" and g.kind({}, [{"f": 60, "rig": False}]) == "mid"
    assert g.kind({}, [{"f": 60, "rig": False}, {"f": 25, "rig": True}]) == "mid"      # (sorted by frame)


def test_a_shot_is_failed_for_its_own_repeat_only(tmp_path):
    """H13: repeat_check.repeated_shots returns the fails of EVERY shot, so one repeated pair flagged every later shot (plan_pix.repair chased 'plan fails now (13..17 repeated_shot)')"""
    a, a2, b = _pic(tmp_path, "a", "A"), _pic(tmp_path, "a2", "A2"), _pic(tmp_path, "b", "B")
    r0, r1, r2 = _rec(0, a, True, False), _rec(1, a2, True, False), _rec(2, b, True, False)
    g = ss.HandsGate()
    assert plan_pix.record(0, r0["shot"], {"probes": r0["probes"], "imgs": [Path(a), Path(a)]})["kind"] == "mid"      # (rig only in the 25% frame)
    r0["kind"] = r1["kind"] = r2["kind"] = "mid"
    assert "repeated_shot" in g.repeat(1, r1, [r0])[0]
    assert "repeated_shot" not in g.repeat(2, r2, [r0, r1])[0]      # shot 2 is its own picture: not flagged for the pair 0 / 1


def test_cell_folds_the_mirror_and_ignores_the_table():
    assert fsl.cell((-0.4, 0.08, 0.24)) == fsl.cell((0.4, 0.08, 0.24)) != fsl.cell((0.14, 0.08, 0.24))
    assert fsl.cell((-0.4, 0.08, 0.24)) != fsl.cell((-0.4, 0.34, 0.24)) and fsl.cell((-0.4, 0.08, 0.24)) != fsl.cell((-0.4, 0.08, 0.21))
    assert fsl.CELL_LOOK >= 4


def test_same_framing_cell_within_four_mids_is_a_plan_fail():
    """H13: every pixel repeat (SSIM > 0.40) of the 6 cloud reels had the same head height tier; the same cell within 4 mids was 16 pairs, 6 of them repeats (the composition rule alone calls them apart when the table class differs)"""
    shots = json.loads((ROOT / "ci/gate_props/tea228.json").read_text(encoding="utf-8"))["ah"]["shots"]
    mids = fsl.mids_of(shots)
    assert hands.composition_repeats(shots) == []
    bad = json.loads(json.dumps(shots))
    a0 = bad[mids[0]]["act"]["arg"]
    a2 = bad[mids[2]]["act"]["arg"]
    a2["slot"] = [-a0["slot"][0], a0["slot"][1], a0["slot"][2]]      # the mirrored cell two mids later (another table class, side and camera)
    assert mids[2] in hands.composition_repeats(bad)


def test_replanned_gate_props_keep_their_mids_and_hold_the_cell_rule():
    for name, n in (("tea228", 9), ("lemonade229", 11), ("cocoa230", 11)):
        shots = json.loads((ROOT / "ci/gate_props" / f"{name}.json").read_text(encoding="utf-8"))["ah"]["shots"]
        mids = fsl.mids_of(shots)
        assert len(mids) >= n
        cells = [fsl.cell(tuple(shots[i]["act"]["arg"]["slot"])) for i in mids]
        assert all(cells[k] != cells[m] for k in range(len(cells)) for m in range(max(0, k - fsl.CELL_LOOK), k))
        assert not hands.hands_problems(shots) and hands.composition_repeats(shots) == []
