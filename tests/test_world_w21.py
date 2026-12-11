"""WORLD w21: far levers for repeated acts, search rounds bounded by time, presenting wides demote, pile stands on the block face"""
import json
from pathlib import Path

from pipeline import shot_search as ss, world_plan as wp

ROOT = Path(__file__).resolve().parents[1]


def test_presenting_wide_with_a_geometry_fail_is_demoted():
    assert "presenting" in wp.DEMOTE_WIDE and "presenting" not in wp.DEMOTE


def test_pile_stands_are_near_the_block_face():
    src = (ROOT / "toon/src/videos/afterhour/worldpic.ts").read_text(encoding="utf-8")
    assert "zf = hb.max.z + 0.3" in src and "zf + 0.05" in src


def test_repeated_act_gets_far_views():
    props = json.loads((ROOT / "ci/gate_props/switch.json").read_text(encoding="utf-8"))
    full = wp.share(props)
    parts = full["parts"]
    pi = next(i for i, q in enumerate(parts) if q["kind"] == "act" and q.get("comp") and i > 3)
    like = [0]

    class R:
        pass
    r = R()
    r.full = full
    out = ss.variants(r, pi, 8, set(), like)
    offs = {c["off"] for c in out}
    base = parts[pi]["off"]
    assert -base in offs and base in offs and len(offs) >= 3
    assert all(abs(o) <= 1.2 for o in offs)
    out2 = ss.variants(r, pi, 8, set(), None)
    assert {c["off"] for c in out2} == {base}
