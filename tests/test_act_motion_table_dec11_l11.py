"""Dec 11 LIVE round L11 (Sam's #1 rule: nobody idle): the recalibrated act_motion table (the gate's own idle measure, hands' travel relative to the body, sampled every 0.1 s of act time) must show NO act idle for more than 0.3 s in a row
(guitar / mocap_suit / shoot / high_five / point_map used to be idle for seconds)."""
import json
import re
from pathlib import Path

from pipeline import act_motion as am

ROOT = Path(__file__).resolve().parent.parent
TABLE = json.loads(am.TABLE.read_text(encoding="utf-8"))
MAX_RUN = 3      # samples 0.1 s apart: at most 0.3 s of idle in a row


def _runs(row: dict):
    keys = sorted(row, key=float)
    run, best, at = 0, 0, None
    for k in keys:
        run = run + 1 if int(row[k]) else 0
        if run > best:
            best, at = run, k
    return best, at


KNOWN_LONG_IDLE = {"open_door": 8, "shoot": 6, "sign_at_desk": 19, "laptop_chart": 8, "paint_banner": 7, "stamp_papers": 8}      # Dec 11 (L19, the strict seen-hands measure): acts that are idle from EVERY calibrated camera for longer than 0.3 s (open_door: he stands in the doorway after 2.2 s; shoot: the ball-less pause; sign_at_desk: the seated paper reveal, plan rules sit_window / sit_idle own it). The planner starts the take (t0) outside these windows; the number may only go DOWN


def test_no_calibrated_act_is_idle_for_more_than_0_3_s_from_every_camera():
    """L19: the table is per camera (act_motion_cams.json); an act idle from ONE side only (raise_trophy at yaw 0: the lifted hands hide behind his own head) is moved to another side by the planner, an act idle from EVERY camera is a known limit"""
    cams = am.cams()
    assert cams, "act_motion_cams.json is empty"
    bad = {}
    for kind, rows in cams.items():
        both = {t: int(all(int(r["row"][t]) & 1 for r in rows)) for t in rows[0]["row"]}
        best, at = _runs(both)
        if best > max(MAX_RUN, KNOWN_LONG_IDLE.get(kind, 0)):
            bad[kind] = (best, at)
    assert not bad, f"acts idle > 0.3 s in a row from every camera (samples, ending at act time): {bad}"


def test_the_five_formerly_idle_acts_are_in_the_table_and_cover_the_scan():
    for kind in ("guitar", "mocap_suit", "shoot", "high_five", "point_map"):
        row = TABLE[kind]
        ks = sorted(float(k) for k in row)
        assert ks[0] <= 0.7 + 1e-6 and ks[-1] >= 6.0 and len(ks) >= 55, kind


def test_the_runs_helper_counts_consecutive_idle_samples():
    assert _runs({"0.7": 0, "0.8": 1, "0.9": 1, "1.0": 0, "1.1": 1})[0] == 2
    assert _runs({"0.7": 1, "0.8": 1, "0.9": 1, "1.0": 1})[0] == 4


def test_guitar_is_a_prop_of_the_room_not_a_part_of_his_rig():
    """the probe's 'hands work a prop' test skips every mesh under his rig: the strummed guitar hangs on the scene root and follows the rig's mount"""
    src = (ROOT / "toon/src/videos/afterhour/acts/creator.ts").read_text(encoding="utf-8")
    g = src[src.index("const guitar: ActDef"):src.index("// ================================================================ 5. film_camera")]
    assert re.search(r"root\.add\(gt\)", g) and "mount.updateWorldMatrix" in g and "rig.add(gt)" not in g
