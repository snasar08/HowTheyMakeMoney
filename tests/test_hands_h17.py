import json
from pathlib import Path

from pipeline import framing_slots as fsl
from pipeline import hands

ROOT = Path(__file__).resolve().parent.parent


def test_shared_head_cell_needs_another_camera_height_at_any_distance():
    """H17 (cloud 48914362867: cocoa 16 vs 5 SSIM 0.58 same cell, cameras -4/-4 deg; lemonade 12 vs 1 0.51, -4/3 deg): measured on 70 same-cell pairs, station / table class / side did not separate them, the camera height did"""
    assert fsl.CELL_EL >= 12.0
    for name, n in (("tea228", 9), ("lemonade229", 11), ("cocoa230", 11)):
        shots = json.loads((ROOT / "ci/gate_props" / f"{name}.json").read_text(encoding="utf-8"))["ah"]["shots"]
        mids = fsl.mids_of(shots)
        assert len(mids) >= n      # the shot count / pace stays
        rows = [(fsl.cell(tuple(shots[i]["act"]["arg"]["slot"])), hands.cam_elev(shots[i]["act"]["arg"]["view"])) for i in mids]
        for k in range(len(rows)):
            for m in range(k):
                assert rows[k][0] != rows[m][0] or abs(rows[k][1] - rows[m][1]) >= fsl.CELL_EL
        assert hands.composition_repeats(shots) == [] and not hands.hands_problems(shots)


def test_composition_repeats_flags_a_far_shared_cell_with_close_cameras():
    shots = json.loads((ROOT / "ci/gate_props/cocoa230.json").read_text(encoding="utf-8"))["ah"]["shots"]
    mids = fsl.mids_of(shots)
    a, b = shots[mids[0]]["act"]["arg"], shots[mids[-1]]["act"]["arg"]
    saved = (dict(b), )
    b.update(slot=list(a["slot"]), view=a["view"], hs=a["hs"], dolly=a.get("dolly"), pan=a.get("pan"))
    assert mids[-1] in hands.composition_repeats(shots)
    del saved
