"""Dec 11 (LIVE IT L18, cloud 48823962679): the idle probe counts a hand only while it is in the picture and judges the cut's last 0.6 s too (ported from BUILD B8), no act twice in a row across a line boundary,
a two-person act at most 2 cuts in a row, the guitar insert fills the gate's share, replanned reels clean."""
import json
from pathlib import Path

from pipeline import act_motion, quality_gates as qg, toon

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "toon" / "src" / "videos" / "afterhour"


def _sh(kind, line, k=0, n=40, a=0, **kw):
    return {"a": a, "n": n, "build": {"pieces": []}, "act": {"kind": kind}, "chars": [{}], "_k": k, "line": line, **kw}


def test_probe_counts_only_hands_in_the_picture_and_judges_the_cut_end():
    p = (SRC / "probe.ts").read_text(encoding="utf-8")
    assert "inPic" in p and "windowMotion(p.tEnd)" in p and "Math.min(motion, we.m)" in p and "(p.insert && !p.pic)" in p      # (a LIVE picture cut shows him: its hands are tested; a hand insert draws forearms: always counted)
    assert "faceNdc(hero, cam)" in p and "const tracked" in p and "rcH.intersectObject(hero.root" in p      # (a hand behind his torso / over his own head is not seen; a tracked face / mid picture credits no body sway)
    assert "tEnd:" in (SRC / "Ah.tsx").read_text(encoding="utf-8")


def test_act_motion_judges_the_window_that_ends_the_cut():
    s = {"n": 60, "act": {"kind": "x"}}
    fr = act_motion.frames_at(s, 1.0)
    assert len(fr) == 3 and abs(fr[-1] - (1.0 + 59 / 30)) < 1e-9


def test_same_act_right_after_a_line_boundary_is_a_plan_error_and_is_swapped():
    a = [_sh("raise_trophy", "line A", 0), _sh("raise_trophy", "line B", 1, a=40)]
    assert [e["rule"] for e in toon.act_adjacent_errors(a)] == ["act_adjacent"]
    assert not toon.act_adjacent_errors([_sh("raise_trophy", "line A", 0), _sh("raise_trophy", "line A", 0, a=40)])      # (the cuts of one line continue its act)
    assert toon.line_run(a, 1) == [1] and toon.line_run([a[0], {**a[1], "_k": 0, "line": "line A"}], 1) == [0, 1]


def test_a_two_person_act_plays_at_most_two_cuts_in_a_row():
    d = [_sh("handshake_deal", "L", 0, a=40 * i) for i in range(3)]
    e = toon.act_adjacent_errors(d)
    assert [x["shot"] for x in e] == [2] and "two-person" in e[0]["detail"]
    assert "act_adjacent" in toon.LIVE_PLAN_RULES


def test_replanned_reels_clean():
    for reel in ("messi", "taylor", "jokic", "oprah"):
        d = json.loads((ROOT / "ci" / "gate_props" / f"{reel}.json").read_text(encoding="utf-8"))
        assert not qg.check_plan(d["ah"]["shots"], True, len(d["plan"].get("live_zones") or [])), reel
        assert not toon.act_adjacent_errors(d["ah"]["shots"]), reel


def test_guitar_insert_is_close_enough_for_the_product_share():
    s = (SRC / "Ah.tsx").read_text(encoding="utf-8")
    assert 'd = ob === "guitar" ? 1.5' in s      # taylor 5: 10.3 % of the frame at 1.9 m, the gate wants 15 %
