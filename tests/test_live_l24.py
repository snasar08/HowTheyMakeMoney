"""Dec 11 (LIVE IT L24, L23 cloud 48902722251: idle went 17 -> 22 because the picture cameras were never measured for the existing acts): the picture-camera calibration (CAL_PICS=only) is committed
(pipeline/act_motion_pics.json), the planner reads it, and the acts whose hands the probe never saw (a hand inside the 0.48 m FACE circle round his mouth is 'skin on skin' = unseen) work where a camera sees them."""
import json
from pathlib import Path

from pipeline import act_motion, framing_rules as fr

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "toon" / "src" / "videos" / "afterhour"
REELS = ("messi", "taylor", "jokic", "oprah")
PICS = json.loads((ROOT / "pipeline" / "act_motion_pics.json").read_text(encoding="utf-8"))


def _runs(row: dict) -> int:
    run = best = 0
    for k in sorted(row, key=float):
        run = run + 1 if int(row[k]) else 0
        best = max(best, run)
    return best


def test_picture_camera_table_is_committed_for_every_hero_act_of_the_gate_props():
    kinds = set()
    for r in REELS:
        d = json.loads((ROOT / "ci" / "gate_props" / f"{r}.json").read_text(encoding="utf-8"))
        for s in d["ah"]["shots"]:
            a = s.get("act") or {}
            if s.get("chars") and a.get("kind") and not a.get("pins") and not s.get("cam") and not s.get("insert"):
                kinds.add(a["kind"])
    assert kinds
    for k in kinds:
        for pic in ("wide", "mid", "face"):
            if not fr.pic_banned(pic, k):
                assert pic in PICS.get(k, {}), (k, pic)      # every legal picture of every act in use was measured with its own picture camera
                assert len(PICS[k][pic]) >= 50, (k, pic)


def test_the_planner_reads_the_picture_rows():
    k = "laptop_chart"
    row = act_motion.row_for(k, {"pic": "mid", "act": {"kind": k}})
    assert row is act_motion.pics()[k]["mid"]


def test_acts_planned_for_a_picture_have_no_long_idle_run_in_it():
    """a pic whose measured idle runs are long cannot hold a 1.4 s cut: the picture is banned for the act or the act moves. 'count_cash' / 'raise_trophy' have no mid picture (their rows are measured idle for seconds), no new act has a long run"""
    assert fr.pic_banned("mid", "count_cash") and fr.pic_banned("mid", "paint_banner") and fr.pic_banned("mid", "raise_trophy")
    for k in ("laptop_chart", "paint_banner", "stamp_papers", "sing_stage"):
        for pic, row in PICS[k].items():
            assert _runs(row) <= 10, (k, pic, _runs(row))


def test_the_three_new_acts_have_no_known_long_idle_allowance():
    src = (ROOT / "tests" / "test_act_motion_table_dec11_l11.py").read_text(encoding="utf-8")
    line = next(ln for ln in src.splitlines() if ln.startswith("KNOWN_LONG_IDLE"))
    for k in ("laptop_chart", "paint_banner", "stamp_papers"):
        assert f'"{k}"' not in line.split("#")[0]


def test_new_acts_keep_hands_off_the_face_circle():
    ts = (SRC / "acts" / "live2.ts").read_text(encoding="utf-8")
    assert "PAD = new Vec(hx + 0.62" in ts and "MID = new Vec(hx + 0.3" in ts      # stamping station 0.3 - 0.75 m to his right, low desk
    assert "else sp = lerpV(over, padTop.clone().add(new Vec(0, 0.1, 0)), seg(u, 1.05, 1.8))" in ts      # the stamp never holds still over the paper
    assert "const BX = hx + 1.05," in ts and "0.95 + 0.25 * Math.sin((u - 0.7) * 5.2)" in ts      # the banner is far to his right, the roller strokes stay at chest height
    assert "L.position.set(hx + 0.3, TOP, ZW + 0.12)" in ts
