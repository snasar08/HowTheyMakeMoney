"""Dec 12 (w34): inserts differ from each other (verb / side / height / item), natural hand scale, at most one insert per line."""
import re
from pathlib import Path

from pipeline import world_format as wf

SRC = (Path(__file__).resolve().parent.parent / "toon/src/videos/afterhour/worldpic.ts").read_text(encoding="utf-8")


def test_ts_and_python_share_the_insert_variant_table():
    m = re.search(r'const INS_VERBS = (\[[^\]]*\]) as const, INS_CAM_H = (\[[^\]]*\]);', SRC)
    assert m
    assert re.findall(r'"(\w+)"', m.group(1)) == wf.INS_VERBS
    assert [float(x) for x in re.findall(r"[\d.]+", m.group(2))] == wf.INS_CAM_H
    assert "side: k % 2 ? 1 : -1" in SRC and "item: k % 4" in SRC


def test_no_two_inserts_alike_and_neighbours_differ():
    vs = [wf.ins_variant(k) for k in range(60)]
    assert len({(v["verb"], v["side"], v["h"], v["item"]) for v in vs}) == 60
    for a, b in zip(vs, vs[1:]):
        assert a["verb"] != b["verb"] and a["side"] != b["side"] and a["h"] != b["h"] and a["item"] != b["item"]


def test_insert_errs_and_numbering():
    parts = [{"a": 0, "line": 0, "kind": "insert", "off": 0}, {"a": 30, "line": 1, "kind": "act", "off": 0}, {"a": 60, "line": 2, "kind": "insert", "off": 0}, {"a": 90, "line": 2, "kind": "insert", "off": 0}]
    wf.number_inserts(parts)
    assert [q.get("iv") for q in parts] == [0, None, 1, 2]
    errs = wf.insert_errs(parts)
    assert any("second insert" in e for e in errs)
    assert not wf.insert_errs(parts[:3])


def test_hands_are_natural_size():
    assert "CylinderGeometry(0.105, 0.085, 1, 24)" in SRC      # the sleeve was 0.19 / 0.15 (a third of the frame width)
    assert "0.42 / Math.max(0.05, x1 - x0)" in SRC      # the held item ~ 37% of the frame width (was 68%)
    assert "bx = sg * Math.min(Math.abs(hx) + RIG_SLANT, RIG_EDGE)" in SRC      # forearms enter from the bottom corners
