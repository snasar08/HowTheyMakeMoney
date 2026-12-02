"""Round 5 (Sam: no picture twice): in every ready plan, two consecutive same-set shots never share view + camera recipe,
and look clearly different (facemap.pic_distinct: size / angle / height)."""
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


def _plain(s):
    return not (s.get("cam") or s.get("hud") or s.get("units") or s.get("journey")) and bool(s.get("chars"))


def _recipe(s):
    a = s.get("alt") or {}
    return (s.get("view"), round(float(a.get("k", 1)), 2), round(float(a.get("yaw", 0)), 2), round(float(a.get("dy", 0)), 2), round(float(a.get("dx", 0)), 2))


@pytest.mark.parametrize("path", _ready(), ids=lambda p: p.stem[:24])
def test_no_repeated_picture(path):
    plan = toon.make_plan(json.loads(path.read_text(encoding="utf-8")))
    shots = toon.ah_shots(plan)
    bad = []
    for i in range(1, len(shots)):
        p, s = shots[i - 1], shots[i]
        if p.get("set") != s.get("set") or not _plain(p) or not _plain(s):
            continue
        if _recipe(p) == _recipe(s) and (p.get("act") or {}).get("kind") == (s.get("act") or {}).get("kind"):
            bad.append(f"shot {i}: same view + recipe {_recipe(s)}")
        elif not facemap.pic_distinct(facemap.pic_sig(p), facemap.pic_sig(s)):
            bad.append(f"shot {i} (frame {s.get('a')}, set {s.get('set')}, view {s.get('view')}): looks like the shot before")
    assert bad == []
