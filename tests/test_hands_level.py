"""Dec 11 (tea24 shot 2): hands_unlevel gate + table-height cameras only for flat steps."""
import json
from pathlib import Path

from pipeline import hands, plan_check, quality_gates as q, toon

ROOT = Path(__file__).resolve().parent.parent


def _script(slug):
    return json.loads(next((ROOT / "content/scripts").glob(f"{slug}-*.json")).read_text(encoding="utf-8"))


def _pr(f, shot, **kw):
    return {"f": f, "shot": shot, "hands": True, **kw}


def _hands(cy0, cy1, pitch, d=0.32):
    import math
    return _pr(57, 2, rig=True, camq=[0.0, math.sin(math.radians(pitch)), -1.0], obj={"handBoxes": [[-0.5, cy0 - d / 2, -0.3, cy0 + d / 2], [0.3, cy1 - d / 2, 0.5, cy1 + d / 2]]})


def test_hands_unlevel_fires_on_the_old_tea24_dunk_insert_and_not_on_the_flanking_hold():
    assert [f["rule"] for f in q.check_hands_level([_hands(-0.26, 0.10, -13)])] == ["hands_unlevel"]       # tea24 shot 2: hand centres at y -0.26 / 0.10, hand 0.32 tall, camera pitch -13
    assert not q.check_hands_level([_hands(-0.01, 0.0, -15)])                                                # tea24 shot 4: the two hands flank the cup at one height
    assert not q.check_hands_level([_hands(-0.29, 0.44, -31)])                                               # a pour from above: depth shows as screen height, not judged


def test_table_height_cameras_only_for_steps_whose_hands_work_at_one_height():
    assert hands.low_flat("serve", "hold") and hands.low_flat("open", "lid")
    assert not hands.low_flat("serve", "dunk") and not hands.low_flat("serve", "lift") and not hands.low_flat("pour", "tilt")
    for n in ("228", "229", "230"):
        shots = toon.ah_shots(toon.make_plan(_script(n)), search=False)
        for s in shots:
            a = s["act"]
            base = str(a["kind"])[len(hands.ACT_PREFIX):]
            if s["view"] in hands.CLOSE_LOW and not str(a["kind"]).endswith("_mid") and base in ("serve", "pour", "open"):
                assert hands.low_flat(base, str(a["arg"].get("sub") or "")), (n, base, a["arg"].get("sub"), s["view"])
