"""H28: a camera swap of a mid must reach a head slot (cupcake260 shot 12 -> actmidZ, fortune232 shot 13: no slot reachable, dolly / pan dropped, he stood in that camera's default frame = the picture of an earlier mid), reslot clears every mid's composition, a write mid keeps writing (fortune232 shot 13 pen_still), sparks are never part of the object's box (plant261 shot 16 obj_occluded)."""
import copy
import json
from pathlib import Path

from pipeline import framing_slots, hands, hands_gate, toon

ROOT = Path(__file__).resolve().parent.parent
TS = ROOT / "toon/src/videos/afterhour"


def _plan(stem):
    d = json.loads((ROOT / "content/scripts" / f"{stem}.json").read_text(encoding="utf-8"))
    return toon.ah_shots(toon.make_plan(d), search=False)


def test_swapped_mid_keeps_a_slot():
    shots = _plan("260-hands-decorate-cupcake")
    mids = framing_slots.mids_of(shots)
    for i in mids[:6]:
        sh = copy.deepcopy(shots)
        hands_gate.swap(sh, i, {}, {"obj_occluded"})
        arg = sh[i]["act"]["arg"]
        assert arg.get("slot") and arg.get("dolly"), (i, sh[i]["view"])      # never a camera with its slot dropped
        box = hands.head_box(sh[i]["view"], int(arg["hs"]), arg["dolly"], arg.get("pan"))
        assert max(abs(box[0] - arg["slot"][0]), abs(box[1] - arg["slot"][1])) < 0.03


def test_write_mid_loops_the_writing_and_sparks_are_not_the_object():
    src = (TS / "acts/hands.ts").read_text(encoding="utf-8")
    assert "name === \"write\" && tt > 2.4" in src and "run(ttr)" in src
    assert "m.userData.spark = true" in src
    assert "o.userData.spark" in (TS / "probe.ts").read_text(encoding="utf-8")
