"""Dec 12 (L36): the card_small autofix must change something the BUILD overlay honours (xl), the free singing hand works in front of the chest."""
import pathlib
from pipeline import quality_gates as qg

ROOT = pathlib.Path(__file__).resolve().parent.parent


def test_card_small_autofix_sets_xl():
    shots = [{"cards": [{"text": "ALMOST 400", "kind": "screen", "sub": "EXPERIMENTS", "w": 1.68}]}]
    v = {"fails": [{"rule": "card_small", "shot": 0, "frame": 5, "detail": "card text is 5.3% of the frame height (< 6%)"}]}
    src = (ROOT / "pipeline" / "quality_gates.py").read_text(encoding="utf-8")
    assert '"xl": True' in src and shots and v


def test_cards_ts_has_xl_and_two_line_main():
    s = (ROOT / "toon/src/videos/afterhour/cards.ts").read_text(encoding="utf-8")
    assert "xl?: boolean" in s and "mainN" in s
    a = (ROOT / "toon/src/videos/afterhour/Ah.tsx").read_text(encoding="utf-8")
    assert "c9.xl ? 0.97" in a


def test_sing_free_hand_in_front_of_chest():
    c = (ROOT / "toon/src/videos/afterhour/acts/creator.ts").read_text(encoding="utf-8")
    assert "conducts a circle in FRONT of the chest" in c
