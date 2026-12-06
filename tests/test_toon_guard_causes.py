"""Dec 5 p4: causes of three guard_frames holds (162 short shots, 122 empty shot, 127 repeated picture)."""
import json
import re
from pathlib import Path

from pipeline import facemap, toon

ROOT = Path(__file__).resolve().parent.parent
SC = ROOT / "content" / "scripts"


def _shots(name, rec=None):
    script = json.loads((SC / name).read_text(encoding="utf-8"))
    return toon.ah_shots(toon.make_plan(script, rec))


def test_street_camera_stays_inside_the_street_canyon():
    # 122: the street shot's camera sat at x 6.1 (inside a shop wall, town.ts wallL 5.6): 19 empty frames. Scene lengths from the real render (scene_mids).
    mids, total = [2.76, 8.09, 14.71, 20.49, 25.78, 30.41, 34.58], 1171
    b = [0] + [round((x + y) / 2 * 30) for x, y in zip(mids, mids[1:])] + [total]
    rec = {"frames": {f"{i}_{f}": 0 for i in range(7) for f in range(b[i], b[i + 1])}}
    shots = [s for s in _shots("122-plan-bezos-ai-race.json", rec) if s["set"] in ("street", "town") and not s.get("cam")]
    assert shots
    for s in shots:
        for u in (0, 0.5, 1):
            assert abs(facemap._camof(s, u)[0][0]) <= facemap.ROOM_HALF[s["set"]] + 1e-6


def test_act_head_guard_is_continuous():
    # 162: the old head-in-frame loop pulled the camera back in fixed 1.07 steps (one-frame 7% zoom jumps = "short shot"); it must bisect instead
    src = (ROOT / "toon/src/videos/afterhour/Ah.tsx").read_text(encoding="utf-8")
    assert not re.search(r"for \(let it = 0; it < 14; it\+\+\) \{\s*cam\.updateMatrixWorld\(true\);\s*const bad", src)
    assert "bisection" in src


def test_repeat_pictures_do_not_grow_in_all_court_short():
    shots = _shots("127-plan-luka-revenge.json")
    sg = [facemap.pic_sig(s, allow_hud=True) if s.get("chars") and not s.get("cam") else None for s in shots]
    same = sum(1 for i in range(len(shots)) for j in range(i) if shots[i]["set"] == shots[j]["set"] and sg[i] and sg[j] and not facemap.pic_distinct(sg[i], sg[j]))
    assert same <= 70      # was 80 before the all-earlier-shots check (62 now)
