"""Dec 5 p4: causes of three guard_frames holds (162 short shots, 122 empty shot, 127 repeated picture), tested on the real scripts' plans."""
import json
from pathlib import Path

from pipeline import facemap, toon

SC = Path(__file__).resolve().parent.parent / "content" / "scripts"


def _shots(name):
    script = json.loads((SC / name).read_text(encoding="utf-8"))
    plan = toon.make_plan(script)
    return toon.ah_shots(plan)


def test_arrival_crane_never_on_short_or_far_swung_shots():
    # 162 (37-frame act, alt k 1.5) and 122 (36-frame shot, alt k 1.65): crane + swing flew the camera out (short-shot pieces / empty frames)
    for name in ("162-famous-ed-sheeran.json", "122-plan-bezos-ai-race.json"):
        for s in _shots(name):
            if s.get("arr"):
                assert s["n"] >= 48 and float((s.get("alt") or {}).get("k", 1.0)) <= 1.2, (name, s["a"], s["n"])


def test_repeat_pictures_do_not_grow_in_all_court_short():
    shots = _shots("127-plan-luka-revenge.json")
    sg = [facemap.pic_sig(s, allow_hud=True) if s.get("chars") and not s.get("cam") else None for s in shots]
    same = sum(1 for i in range(len(shots)) for j in range(i) if shots[i]["set"] == shots[j]["set"] and sg[i] and sg[j] and not facemap.pic_distinct(sg[i], sg[j]))
    assert same <= 70      # was 80 before the all-earlier-shots check (62 now)
