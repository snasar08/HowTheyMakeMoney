"""Dec 10: product inserts rotate through 5 compositions: no two inserts within 5 shots share one, and the composition is part of the repeat key."""
import json
import re
from pathlib import Path

from pipeline import toon

ROOT = Path(__file__).resolve().parent.parent


def _plan():
    d = json.loads((ROOT / "content" / "scripts" / "229-build-nintendo.json").read_text(encoding="utf-8"))
    return toon.ah_shots(toon.make_plan(d))


def test_inserts_rotate_through_five_compositions_none_repeated_within_five_shots():
    shots = _plan()
    ins = [(i, s["act"]["comp"]) for i, s in enumerate(shots) if (s.get("act") or {}).get("pins")]
    assert len(ins) >= 5
    ts = (ROOT / "toon" / "src" / "videos" / "afterhour" / "insertrig.ts").read_text(encoding="utf-8")
    assert tuple(re.findall(r'"(\w+)"', re.search(r"INSERT_COMPS: InsertComp\[\] = \[(.*?)\]", ts).group(1))) == toon.INSERT_COMPS
    assert len({c for _i, c in ins[:5]}) == 5
    for a, (i, c) in enumerate(ins):
        for j, c2 in ins[a + 1:]:
            if j - i <= 5:
                assert c != c2, (i, j, c)


def test_the_composition_is_part_of_the_repeat_key():
    a = {"build": {"pieces": []}, "act": {"kind": "show_product", "pins": 1, "comp": "two_hands"}}
    b = {"build": {"pieces": []}, "act": {"kind": "show_product", "pins": 1, "comp": "shelf"}}
    assert toon.shot_signature(a) != toon.shot_signature(b)
