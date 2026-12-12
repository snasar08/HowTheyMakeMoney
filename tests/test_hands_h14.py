import json
from pathlib import Path

import numpy as np
from PIL import Image

from pipeline import framing_slots as fsl, hands, shot_search as ss

ROOT = Path(__file__).resolve().parent.parent
HANDS_TS = (ROOT / "toon/src/videos/afterhour/acts/hands.ts").read_text(encoding="utf-8")


def test_near_guard_runs_the_probes_own_test_for_every_shot_kind():
    """H14: near_intrusion came back in every round H8-H13 (a jar 0.92 m / a shelf board 0.78 m from an insert lens, a crate a mid camera stood inside): the cull hides what the probe's ray grid would flag, for each camera of the shot"""
    probe = (ROOT / "toon/src/videos/afterhour/probe.ts").read_text(encoding="utf-8")
    assert "const NEAR_M = 1.3, GX = 12, GY = 20" in probe
    assert "const NEAR_GUARD_M = 1.55, NEAR_GX = 12, NEAR_GY = 20;" in HANDS_TS      # reach > the probe's 1.3 m, the same 12 x 20 grid
    assert "nearGuard(top1, hero.root, [cp2[0], cp2[1]" in HANDS_TS
    call = HANDS_TS.split("nearGuard(top1, hero.root")[0]
    assert call.rstrip().endswith("}") or "if (!insert) {" in call      # (outside the mid-only scenery cull: inserts get it too)
    for tag in ("userData.noOcc", "userData.stepObj", "userData.insertRig", "userData.noBox", "userData.card"):
        assert tag in HANDS_TS.split("function nearGuard")[1].split("const MID_TURN")[0]


def test_insert_fit_tries_a_nearer_camera_when_the_forearm_stays_long():
    assert "const DSETS = [[1, 1.12, 1.25, 1.4, 1.6, 1.85, 2.2, 0.88, 0.76], [0.88, 0.76, 0.66, 0.58, 0.5]," in HANDS_TS      # (H15 appends finer / farther sets)
    assert "if (fitted && foEnd <= 1.4 && hzEnd <= HAND_FIT_MAX) break;" in HANDS_TS      # (H15: and the hands stay a sane size)
    from pipeline import quality_gates as qg
    assert qg.FOREARM_MAX == 1.6      # (the gate is untouched)


def _pic(tmp_path, name, kind):
    a = np.zeros((192, 108), dtype=np.uint8)
    if kind == "A":
        a[:96] = 200
        a[96:] = 40
        a[60:120, 10:50] = 120
    else:
        a[:60] = 30
        a[60:] = 220
        a[10:100, 60:100] = 90
    p = tmp_path / f"{name}.png"
    Image.fromarray(a).save(p)
    return str(p)


def _rec(i, img):
    probes = [{"f": 25, "rig": False}, {"f": 60, "rig": False}]
    return {"i": i, "kind": "mid", "img": img, "probes": probes, "shot": {}}


def test_partners_names_the_earlier_shot_the_picture_really_repeats(tmp_path):
    """H14 (lemonade229 12 vs 1, 11 vs 3): plan_pix.repair offered only the 2 nearest earlier shots; the repeated one, 8 shots back, was never changed"""
    a, a2, b = _pic(tmp_path, "a", "A"), _pic(tmp_path, "a2", "A"), _pic(tmp_path, "b", "B")
    g = ss.HandsGate()
    earlier = [_rec(1, a), _rec(2, b), _rec(3, b), _rec(4, b)]
    assert g.partners(12, _rec(12, a2), earlier)[0] == 1
    assert 1 not in g.partners(12, _rec(12, b), earlier)


def test_wide_cell_spread_on_the_replanned_reels():
    for name, n in (("tea228", 9), ("lemonade229", 11), ("cocoa230", 11)):
        shots = json.loads((ROOT / "ci/gate_props" / f"{name}.json").read_text(encoding="utf-8"))["ah"]["shots"]
        mids = fsl.mids_of(shots)
        assert len(mids) >= n
        cells = [fsl.cell(tuple(shots[i]["act"]["arg"]["slot"])) for i in mids]
        gaps = [k - m for k in range(len(cells)) for m in range(k) if cells[k] == cells[m]]
        assert not gaps or min(gaps) >= max(fsl.CELL_WIDE[-1], 5) + 1      # no shared framing cell within 5 mids (7 where the 8 cells allow)
        assert not hands.hands_problems(shots) and hands.composition_repeats(shots) == []
