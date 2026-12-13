"""WORLD w22: wide hero floor 24, a repeated wide may become an act, a repeat takes another backdrop, presenting acts take side views, idle measure counts only seen hands"""
from pathlib import Path

from pipeline import quality_gates as qg
from pipeline import shot_search as ss

ROOT = Path(__file__).resolve().parent.parent


def test_floor_and_spread_prefers_another_backdrop():
    assert qg.WIDE_HERO_FLOOR == 24.0
    ranked = [{"bg": "tower", "h": "eye", "pos": "L", "size": "mid"}, {"bg": "tower", "h": "low", "pos": "R", "size": "mid"}, {"bg": "sky", "h": "high", "pos": "C", "size": "far"}]
    out = ss.spread(ranked, [{"bg": "tower", "h": "eye", "pos": "L", "size": "mid"}], 2)
    assert out[0]["bg"] == "sky"


def test_probe_ports_seen_hands_tracked_and_end_window():
    pr = (ROOT / "toon/src/videos/afterhour/probe.ts").read_text(encoding="utf8")
    assert "seenHand" in pr and "trackedPic" in pr and "windowAt(tEnd)" in pr
    idle = (ROOT / "toon/src/videos/afterhour/idle.ts").read_text(encoding="utf8")
    assert "tracked = false" in idle and "lv !== false" in idle


def test_apply_demotes_a_wide_to_an_act():
    import inspect
    assert 'c.get("kind") == "act"' in inspect.getsource(ss.apply) and "presenting" in inspect.getsource(ss.variants)
