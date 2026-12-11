"""Dec 11 (LIVE IT L16): no emote acts, every act answers its line, hovering things become pops, replanned reels clean."""
import json
from pathlib import Path

from pipeline import quality_gates as qg, room_kits, toon

ROOT = Path(__file__).resolve().parent.parent


def test_home_cheer_is_never_a_line_act():
    assert "home_cheer" not in room_kits.LIVE_ACTION_ACTS and "home_cheer" in room_kits.LIVE_EMOTE_ACTS
    assert all("home_cheer" not in v for v in room_kits.LIVE_ALT_ACTS.values())
    assert not toon.live_act_fits_line("home_cheer", "anything")
    s = [{"a": 0, "n": 40, "build": {"pieces": []}, "act": {"kind": "home_cheer"}, "chars": [{}], "line": "It ends in Vancouver."}]
    assert any(f["rule"] == "hero_idle_act" for f in qg.check_hero_acts(s))


def test_acts_answer_their_line():
    assert toon.live_hero_act("It spans 149 shows in 51 cities across 21 countries.", "watch_counter", "music", None) == "point_map"
    assert toon.live_hero_act("Within months, it is the highest-rated talk show in Chicago.", None, "film", None) == "slap_card"
    assert not toon.live_act_fits_line("count_cash", "It spans 149 shows in 51 cities")
    assert toon.live_act_fits_line("count_cash", "It earns over 1 billion dollars")
    assert not toon.live_act_fits_line("handshake_deal", "You win the club's first trophy")
    s = [{"a": 0, "n": 40, "build": {"pieces": []}, "act": {"kind": "count_cash"}, "chars": [{}], "line": "It spans 149 shows in 51 cities"}]
    assert any(f["rule"] == "hero_act_line" for f in qg.check_hero_acts(s))


def test_hover_things_become_pops():
    sh = [{"a": 0, "n": 40, "build": {"pieces": []}, "things": [{"name": "radio", "at": [0.55, 0.85, 0.55]}], "chars": [{}]}]
    assert toon.live_hover_things(sh) == 1 and not sh[0]["things"] and sh[0]["pops"][0]["model"] == "radio"


def test_replanned_reels_clean_and_emote_free():
    for reel in ("messi", "taylor", "jokic", "oprah"):
        d = json.loads((ROOT / "ci" / "gate_props" / f"{reel}.json").read_text(encoding="utf-8"))
        shots = d["ah"]["shots"]
        assert not qg.check_plan(shots, True, len(d["plan"].get("live_zones") or [])), reel
        assert all((s.get("act") or {}).get("kind") != "home_cheer" for s in shots), reel
        assert not any(s.get("build") and any(0.3 <= t["at"][1] <= 1.6 for t in s.get("things") or [] if len(t.get("at") or []) == 3) for s in shots), reel
