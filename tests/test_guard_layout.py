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
