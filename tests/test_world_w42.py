"""WORLD w42: the board caption of an estimate (count x one prop's size) says ABOUT on SCREEN, not only in the script card (w41 oreo '4,100 KM' / '38 TIMES', crayola '1,100 KM')."""
import glob
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from pipeline import toon, world_format as wf  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = sorted(glob.glob(str(ROOT / "content" / "scripts" / "*world*.json")))
HEDGED = re.compile(r"^(?:ABOUT|~|≈)")


def _estimate_lines(script):
    plan = toon.make_plan(script)
    lines, sc = wf.world_lines(plan), plan["scenes"]
    for i, ln in enumerate(lines):
        qv = ln.get("qv")
        if qv and (any(abs(qv - f) / f < 0.03 for f in wf.FACT_M) or qv <= 1.0):
            continue
        t = str(sc[i].get("text", ""))
        shown = str(ln.get("label", ""))
        if ln.get("pic") in wf.DERIVED_PICS and (wf.label_kind(shown) == "distance" or (wf.LAP_RX.search(t) and re.search(r"\d", shown))):
            yield i, ln, sc[i]


def test_label_carries_the_card_hedge():
    assert wf._label({"card": {"text": "ABOUT 4,100 KM"}}, "a day makes about 4,100 kilometers.") == "ABOUT 4,100 KM"
    assert wf._label({"card": {"text": "38 LAPS", "sub": "OUR MATH"}}, "wraps the Earth about 38 times.") == "ABOUT 38 TIMES"
    assert wf._label({"card": {"text": "ABOUT 600 KM"}}, "about 600 kilometers") == "ABOUT 600 KM"
    assert wf._label({}, "about 600 kilometers") == "600 KM"      # no card hedge: sourced figure, untouched
    assert len(wf._label({"card": {"text": "ABOUT 276,000 KILOMETERS"}}, "276,000 kilometers")) <= wf.LABEL_MAX


def test_every_estimate_caption_on_screen_says_about():
    n = 0
    for f in SCRIPTS:
        script = json.load(open(f, encoding="utf-8"))
        for i, ln, e in _estimate_lines(script):
            n += 1
            assert HEDGED.match(ln["label"]), f"{Path(f).name} line {i}: caption {ln['label']!r} is an estimate shown without ABOUT / ~"
            assert wf.dist_metres(ln["label"]) is None or wf.dist_metres(ln["label"]) > 0
    assert n >= 10


def test_w41_five_reels_cards_are_hedged_and_captions_match_narration():
    for name in ("235-", "270-", "271-", "272-", "273-"):
        f = next(x for x in SCRIPTS if Path(x).name.startswith(name))
        script = json.load(open(f, encoding="utf-8"))
        got = list(_estimate_lines(script))
        assert got, f
        for i, ln, e in got:
            nums = re.findall(r"\d[\d,.]*", ln["label"])
            assert nums and nums[0].rstrip(".,") in e["text"], f"{name} line {i}: caption number {ln['label']!r} is not said in {e['text']!r}"
            assert HEDGED.match(ln["label"])
