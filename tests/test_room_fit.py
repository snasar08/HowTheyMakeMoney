"""Dec 10: the planner measures a room slot's background palette once (pipeline/room_fit.py) and keeps two similar-sized, same-facing shots within 4 apart when the palettes would clash (the gate's same_zone)."""
import json
from pathlib import Path

from pipeline import framing, room_fit, toon

ROOT = Path(__file__).resolve().parent.parent


def _plan():
    d = json.loads((ROOT / "content" / "scripts" / "229-build-nintendo.json").read_text(encoding="utf-8"))
    return toon.ah_shots(toon.make_plan(d))


def test_clash_is_the_gate_limit_minus_the_margin(monkeypatch):
    import numpy as np
    a, b = np.zeros(108), np.zeros(108)
    a[0], b[0] = 1.0, 0.75
    b[1] = 0.25
    monkeypatch.setattr(room_fit, "palette_of", lambda s, alt: a if alt == 1 else b)
    assert room_fit.clash({}, 1, {}, 2)      # 0.75 > 0.70
    b[0], b[1] = 0.5, 0.5
    assert not room_fit.clash({}, 1, {}, 2)


def test_a_planned_reel_has_no_palette_clash_between_room_shots():
    shots = _plan()
    bad = [i for i, s in enumerate(shots) if s.get("alt") and s.get("build") and not (s.get("act") or {}).get("pins") and framing.palette_clash(shots, i, s["alt"])]
    assert not bad, bad
