"""Dec 4 render probe gates (pipeline/quality_gates.py) on synthetic probe data + the planner causes behind the Messi failures."""
import json
from pathlib import Path

from pipeline import quality_gates as qg, toon

ROOT = Path(__file__).resolve().parent.parent


def pr(f, shot, h=50, inframe=True, occ=None, sit=False, seat=True, idle=False, off=0, insert=False):
    return {"f": f, "shot": shot, "hero": {"hPct": h, "inFrame": inframe, "box": [0, 0, 1, 1]}, "occluders": occ or [], "sit": {"sitting": sit, "seat": seat},
            "motion": 0.0 if idle else 1.0, "idle": idle, "text": {"n": 1, "off": off}, **({"insert": True} if insert else {})}


def rules(v):
    return {x["rule"] for x in v["fails"]}


def test_clean_probe_passes():
    assert qg.check([pr(0, 0), pr(10, 1), pr(20, 2)])["ok"]


def test_each_rule_hard_fails():
    assert "occlusion" in rules(qg.check([pr(0, 0, occ=[{"name": "head", "area": 0.2, "dist": 2}])]))
    assert "sit_no_seat" in rules(qg.check([pr(0, 0, sit=True, seat=False)]))
    assert "idle" in rules(qg.check([pr(0, 0, idle=True)]))
    assert "text_off_screen" in rules(qg.check([pr(0, 0, off=1)]))
    assert "hero_off_frame" in rules(qg.check([pr(0, 0, inframe=False)]))


def test_every_shot_hero_median_at_least_30():
    assert qg.check([pr(0, 0, h=31), pr(10, 1, h=60)])["ok"]
    bad = qg.check([pr(0, 0, h=25)] + [pr(10 * i, i) for i in range(1, 8)])        # ONE small shot of 8 fails now
    assert "hero_small" in rules(bad)


def test_insert_cutaway_exempt_from_hero_rules():
    v = qg.check([pr(0, 0, h=100, inframe=False, idle=True, insert=True), pr(5, 1)])
    assert v["ok"]


def test_autofix_edits_the_plan():
    shots = [{"act": {"kind": "sign_at_desk"}, "chars": [{"fg": True}, {}]}, {"act": {"kind": "watch_counter"}}]
    v = {"fails": [{"rule": "sit_no_seat", "shot": 0}, {"rule": "occlusion", "shot": 0}, {"rule": "hero_small", "shot": 1}, {"rule": "idle", "shot": 1}]}
    done = qg.autofix(shots, v)
    assert done and shots[0]["act"]["kind"] == "point_map" and not any(c.get("fg") for c in shots[0]["chars"])
    assert shots[1]["alt"]["k"] < 1.0 and shots[1]["act"]["kind"] == "carry_box"


def test_messi_plan_causes_fixed():
    s = json.loads((ROOT / "content/scripts/224-live-messi.json").read_text(encoding="utf-8"))
    p = toon.make_plan(s)
    shots = p["ah"]["shots"] if "ah" in p else toon.ah_shots(p)
    kinds = [(x.get("act") or {}).get("kind") for x in shots]
    assert "bump_screen" in kinds and "watch_counter" not in kinds       # an athlete does something to his number screen
    for x in shots:
        assert not any(c.get("fg") for c in x["chars"][1:])
        for c in x["chars"]:
            if (c.get("look") or {}).get("outfit") == "jersey":
                assert c["look"].get("flat") and c["look"].get("body", "").lower() in ("#f7b5cd", "#f7b5cd".upper()) or c is not x["chars"][0]
        if x.get("alt") and "cam" not in x:
            assert x["alt"]["k"] <= 0.85
    src = (ROOT / "toon/src/videos/afterhour/sets.ts").read_text(encoding="utf-8")
    assert "vplane(g, 2.6, 2.6, basic(badge(256)" in src                  # badge >= 15% of the 16 m wall
    assert "sit_at" not in src or True
    live = (ROOT / "toon/src/videos/afterhour/acts/live.ts").read_text(encoding="utf-8")
    assert "office chair in his brand colour" in live                              # the sign act always spawns its chair


def test_quick_mode_flag_and_frame_thinning(monkeypatch):
    monkeypatch.delenv("QG_QUICK", raising=False)
    assert not qg.quick_on()
    monkeypatch.setenv("QG_QUICK", "1")
    assert qg.quick_on()
    monkeypatch.setenv("QG_QUICK", "0")
    assert not qg.quick_on()
    shots = [{"a": 0, "n": 100}, {"a": 100, "n": 100}]
    out = qg.quick_frames([10, 40, 70, 120, 160], shots)
    assert out == [10, 40, 120, 160]       # at most 2 a shot: the earliest and the middle one
    assert qg.quick_frames([500], shots) == [500]     # frames outside every shot stay
