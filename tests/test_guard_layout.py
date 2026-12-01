"""Every ready script's toon plan passes pipeline.guard_layout.check (Dec 1 layout guard)."""
import json
from pathlib import Path

import pytest

from pipeline import guard_layout, toon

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
def test_layout_guard(path):
    script = json.loads(path.read_text(encoding="utf-8"))
    plan = toon.make_plan(script)
    props = {"plan": plan, "ah": {"shots": toon.ah_shots(plan)}}
    assert guard_layout.check(props) == []


# ---- round 4: hero in frame / minimum size / room clamp ----
import re

from pipeline import facemap


def _shot(**kw):
    s = {"a": 0, "n": 60, "set": "bathroom", "view": "wide", "chars": [{"look": {}, "at": [0, 0, 0], "pose": "stand"}]}
    s.update(kw)
    return s


def test_guard_catches_hero_out_of_frame():
    # explicit camera that looks at a wall, away from the hero (the 198 bathroom bug): must be reported
    bad = _shot(cam={"from": [0, 1.6, 8], "to": [0, 1.6, 8], "look": [0, 1.6, 40]})
    assert any("not in front of the camera" in p or "not inside the frame" in p for p in guard_layout.check([bad]))
    # look point far off to the side: the hero projects outside the frame
    bad2 = _shot(cam={"from": [0, 1.6, 8], "to": [0, 1.6, 8], "look": [-40, 1.6, 8.5]})
    assert guard_layout.check([bad2])
    assert guard_layout.check([_shot()]) == []


def test_guard_catches_tiny_hero():
    tiny = _shot(cam={"from": [0, 2.0, 30], "to": [0, 2.0, 30], "look": [0, 1.6, 0]})
    assert any("of the frame height" in p for p in guard_layout.check([tiny]))


def test_room_clamp_keeps_camera_inside_the_walls():
    for yaw in (0.3, -0.3, 0.6, -0.6):
        for dx in (-1.05, 1.05):
            s = _shot(alt={"k": 1.65, "yaw": yaw, "dy": 0.5, "dx": dx})
            for fr in (0, 30, 59):
                pos, _look, _fov = facemap._camof(s, facemap._ease(fr / 59))
                assert abs(pos[0]) <= facemap.ROOM_HALF["bathroom"] + 1.0     # the hero pan may slide it a little, never behind the wall
                assert guard_layout.check([s]) == [], (yaw, dx)


def test_min_hero_size_enforced_in_wide_views():
    for view in ("ws", "wide", "wideL", "wideR", "thirdL", "thirdR", "wideLow"):
        s = _shot(set="office", view=view, alt={"k": 1.65, "yaw": 0.3, "dy": 0.5, "dx": 0.9})
        hv = facemap.hero_view(s, 30)
        assert hv and hv["vis"] and hv["in"] and hv["frac"] >= 0.2, (view, hv)


def test_room_half_mirrors_ah_tsx():
    src = (Path(__file__).resolve().parent.parent / "toon" / "src" / "videos" / "afterhour" / "Ah.tsx").read_text(encoding="utf-8")
    m = re.search(r"const ROOM_HALF: Record<string, number> = \{([^}]*)\}", src)
    assert m
    ts = {k: float(v) for k, v in re.findall(r"(\w+): ([0-9.]+)", m.group(1))}
    assert ts == facemap.ROOM_HALF
    assert f"MIN_HERO = {facemap.MIN_HERO_RENDER}" in src
