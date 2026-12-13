"""pipeline/world_vary.py (Dec 13 w58): the planner chooses pictures / moves / backdrops / stage AWAY from the other reels, deterministically, never touching the gate thresholds."""
import glob
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from pipeline import world_format as wf, world_vary as V  # noqa: E402


def _s(n):
    return json.loads(Path(glob.glob(str(ROOT / "content" / "scripts" / f"{n}-*.json"))[0]).read_text(encoding="utf-8"))


def test_old_scripts_keep_their_pictures_and_new_ones_vary():
    assert not V.enabled(_s("273")) and V.enabled(_s("274"))
    a, b = V.choose(_s("274")), V.choose(_s("279"))
    assert a["on"] and (a["keys"], a["bd"], a["moves"]) != (b["keys"], b["bd"], b["moves"])
    assert V.choose(_s("274"))["keys"] == a["keys"]      # deterministic


def test_chosen_plans_stay_honest():
    for n in ("274", "275", "276", "277", "278", "279"):
        s = _s(n)
        assert wf.lint_world(s) == [], n
        ks = V.choose(s)["keys"]
        assert len(set(ks)) == len(ks)


def test_skeleton_lint_needs_a_known_skeleton_not_used_by_the_last_three():
    from pipeline import world_format as wf
    s = {"format": "world", "id": "290", "skeleton": "bogus"}
    assert wf.skeleton_errors(s)
    assert not wf.skeleton_errors({"format": "world", "id": "279"})      # older scripts have none
    assert wf.skeleton_errors({"format": "world", "id": "283", "skeleton": "race"})      # 282 used it
    assert not wf.skeleton_errors({"format": "world", "id": "283", "skeleton": "eat_year"})
