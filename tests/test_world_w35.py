"""Dec 12 (w35): the insert rig passes the forearm / hand gates by construction for every verb x side x height x item variant."""
import re
from pathlib import Path

from pipeline import world_format as wf

SRC = (Path(__file__).resolve().parent.parent / "toon/src/videos/afterhour/worldpic.ts").read_text(encoding="utf-8")


def test_ts_and_python_share_the_rig_numbers():
    m = re.search(r"const RIG_W = ([\d.]+), RIG_OUT = ([\d.]+), RIG_SLANT = ([\d.]+), RIG_EDGE = ([\d.]+), RIG_DROP = ([\d.]+), RIG_SLIDE = ([\d.]+);", SRC)
    assert m
    assert [float(x) for x in m.groups()] == [wf.RIG_W, wf.RIG_OUT, wf.RIG_SLANT, wf.RIG_EDGE, wf.RIG_DROP, wf.RIG_SLIDE]


def test_every_variant_passes_the_rig_check():
    for k in range(60):
        for hh in (wf.ITEM_HH_MIN, 0.2, 0.3):
            assert wf.rig_check(k, hh) == [], (k, hh, wf.rig_check(k, hh))


def test_a_bad_rig_is_rejected(monkeypatch):
    monkeypatch.setattr(wf, "RIG_EDGE", 0.9)      # a forearm aimed past the frame side leaves by the side
    monkeypatch.setattr(wf, "RIG_SLANT", 0.6)
    assert any("leaves by the side" in e for e in wf.rig_check(0))
