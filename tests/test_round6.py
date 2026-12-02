"""Round 6 (world look): cutaway inserts (max 1 view in 6, framed on the object, cam shots flagged insert) and POV math-card (hud) shots that
look different from their neighbours while the head stays under the card stack."""
import json
from pathlib import Path

import pytest

from pipeline import facemap, toon

SCRIPTS = sorted((Path(__file__).resolve().parent.parent / "content" / "scripts").glob("*.json"))


def _ready():
    out = []
    for p in SCRIPTS:
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            continue
        if d.get("status") == "ready" and d.get("look") != "toon":
            out.append(p)
    return out


@pytest.mark.parametrize("path", _ready(), ids=lambda p: p.stem[:24])
def test_inserts_are_rare_and_framed(path):
    shots = toon.ah_shots(toon.make_plan(json.loads(path.read_text(encoding="utf-8"))))
    idx = [i for i, s in enumerate(shots) if s.get("insert")]
    assert len(idx) <= max(1, len(shots) // 6)
    for a, b in zip(idx, idx[1:]):
        assert b - a >= 6, f"inserts at views {a} and {b}: closer than 1 in 6"
    for i in idx:
        s = shots[i]
        assert s.get("cam") and not s.get("hud") and not s.get("units") and 2 <= i < len(shots) - 2


@pytest.mark.parametrize("path", _ready(), ids=lambda p: p.stem[:24])
def test_hud_views_differ(path):
    shots = toon.ah_shots(toon.make_plan(json.loads(path.read_text(encoding="utf-8"))))
    bad = []
    for i in range(1, len(shots)):
        p, s = shots[i - 1], shots[i]
        if p.get("set") != s.get("set") or not (p.get("hud") or s.get("hud")):
            continue
        if any(x.get("cam") or x.get("units") or x.get("journey") or not x.get("chars") for x in (p, s)):
            continue
        if not facemap.pic_distinct(facemap.pic_sig(p, True), facemap.pic_sig(s, True)):
            bad.append(f"shot {i} (frame {s.get('a')}, {s.get('set')}): looks like the shot before")
    assert bad == []
