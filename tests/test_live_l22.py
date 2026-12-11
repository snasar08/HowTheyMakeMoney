"""Dec 11 (LIVE IT L22, cloud 48884202825): act_cap plan rule (one act at most 2 hero cuts per reel where another act answers the line), no FACE picture for hand acts a chest-up frame hides,
seated wide floor, mention pops always inside the frame, guitar insert box inside the frame, replanned reels clean. (The gate classes' two H13 bugs - kind() over both frames, repeat() returning every shot's fails - are not in LiveGate: kind() reads act.pins, repeat() judges its own shot.)"""
import json
from pathlib import Path

from pipeline import act_motion, framing_rules as fr, quality_gates as qg, toon

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "toon" / "src" / "videos" / "afterhour"
REELS = ("messi", "taylor", "jokic", "oprah")


def _sh(kind, i, line="x"):
    return {"a": i * 40, "n": 40, "build": {"pieces": []}, "act": {"kind": kind}, "chars": [{}], "_k": i, "line": line}


def test_act_cap_flags_the_third_cut_of_an_act_unless_stamped():
    sh = [_sh("raise_trophy", 0), _sh("count_cash", 1), _sh("raise_trophy", 2), _sh("slap_card", 3), _sh("raise_trophy", 4)]
    assert [e["shot"] for e in toon.act_cap_errors(sh)] == [4]
    sh[4]["_capok"] = "raise_trophy"
    assert not toon.act_cap_errors(sh)
    sh[4]["act"] = {"kind": "open_door"}
    assert not toon.act_cap_errors(sh)


def test_act_cap_is_a_plan_rule():
    assert "act_cap" in toon.LIVE_PLAN_RULES
    assert "act_cap" in (ROOT / "pipeline" / "shot_search.py").read_text(encoding="utf-8")
    assert "act_cap_errors" in (ROOT / "pipeline" / "quality_gates.py").read_text(encoding="utf-8")


def test_cap_pool_never_offers_a_capped_or_unfitting_act():
    sh = [_sh("sign_at_desk", 0, "you sign a contract"), _sh("count_cash", 1, "you earn 3 million dollars")]
    pool = toon.live_cap_pool(sh, 1, "music", None, [], {"count_cash": 1, "sign_at_desk": 2})
    assert "sign_at_desk" not in pool and "count_cash" not in pool      # (capped / the cut's own act; neighbours' act is out too)


def test_hand_acts_get_no_face_picture():
    for k in ("post_video", "shoot", "count_cash", "slap_card"):
        assert fr.pic_banned("face", k), k


def test_seated_wide_floor_matches_the_measure():
    assert fr.SIT_PIC_K <= 0.84


def test_pops_and_guitar_insert_fit_the_frame():
    a = (SRC / "Ah.tsx").read_text(encoding="utf-8")
    assert "AFTER the face dodge every mention pop is inside the frame" in a and "x0 >= -0.97 && x1 <= 0.97" in a
    assert "const S = 0.74 * Hh, gt = group(P, 0, 0, 0); gt.name = \"guitar\";" in (SRC / "acts" / "creator.ts").read_text(encoding="utf-8")


def test_replanned_reels_have_no_plan_fail_and_no_idle_cut():
    for r in REELS:
        d = json.loads((ROOT / "ci" / "gate_props" / f"{r}.json").read_text(encoding="utf-8"))
        sh = d["ah"]["shots"]
        assert not qg.check_plan(sh, True, len(d["plan"].get("live_zones") or [])), r
        assert not [i for i, s in enumerate(sh) if act_motion.bad(s)], r
        assert not [i for i, s in enumerate(sh) if s.get("pic") == "face" and fr.pic_banned("face", (s.get("act") or {}).get("kind"))], r
