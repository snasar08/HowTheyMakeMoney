"""Dec 10 (HANDS-ON, tea17 eye check): shot 17 hands over a note with no pen, shot 18 two hands hovering beside a tiny timer, shot 4 a cluster of tea boxes hung in the air."""
from pipeline import quality_gates as qg


def _p(shot, gap, **kw):
    d = {"shot": shot, "f": 10 + shot, "hands": True, "rig": True, "obj": {"share": 0.3, "full": True, "box": [-0.5, -0.4, 0.5, 0.3], "occ": [], "sleeve": 0, "colours": 5, "handsIn": 2, "handPen": 0.004, "handBoxes": [[-0.7, -0.5, -0.45, -0.2]], "handGap": gap, "unsup": []}}
    d.update(kw)
    return d


def test_idle_hands_fail_when_no_hand_reaches_the_key_object():
    shots = [{"act": {"kind": "hand_write"}, "view": "x"}] * 2
    rules = {(f["rule"], f["shot"]) for f in qg.check_hands([_p(0, 0.0), _p(1, 0.3)], shots)}
    assert ("idle_hands", 1) in rules and ("idle_hands", 0) not in rules


def test_a_thrown_plane_in_flight_is_not_idle_hands():
    shots = [{"act": {"kind": "hand_throw_mid"}, "view": "x"}]
    assert "idle_hands" not in {f["rule"] for f in qg.check_hands([_p(0, 0.9)], shots)}


def _pen(on=True, tip=(0, 0.9, 0), covered=False, frame=True):
    return {"share": 0.07, "onPaper": on, "gap": 0.004 if on else 0.05, "inFrame": frame, "covered": covered, "tip": list(tip)}


def test_write_act_needs_a_pen_on_the_paper_that_moves():
    shots = [{"act": {"kind": "hand_write", "arg": {"sub": "write"}}, "view": "x"}] * 5
    probes = [_p(0, 0.0), _p(0, 0.0),                                                                     # no pen at all (tea17 shot 17)
              _p(1, 0.0, pen=_pen(on=False)), _p(2, 0.0, pen=_pen(covered=True)),
              _p(3, 0.0, pen=_pen(tip=(0, 0.9, 0))), _p(3, 0.0, pen=_pen(tip=(0.002, 0.9, 0))),            # the tip does not move
              _p(4, 0.0, pen=_pen(tip=(0, 0.9, 0))), _p(4, 0.0, pen=_pen(tip=(0.08, 0.9, 0.02)))]          # writing
    rules = {(f["rule"], f["shot"]) for f in qg.check_props(probes, shots)}
    assert rules == {("no_pen", 0), ("pen_off_paper", 1), ("pen_hidden", 2), ("pen_still", 3)}


def test_the_timer_insert_needs_no_pen():
    shots = [{"act": {"kind": "hand_write", "arg": {"sub": "time"}}, "view": "x"}]
    assert qg.check_props([_p(0, 0.0)], shots) == []


def test_floating_prop_fails():
    shots = [{"act": {"kind": "hand_serve_mid"}, "view": "x"}] * 2
    fl = qg.check_props([_p(0, 0.0, floating=[{"name": "BoxGeometry", "y": 1.72, "share": 0.012}]), _p(1, 0.0, floating=[])], shots)
    assert [(f["rule"], f["shot"]) for f in fl] == [("floating_prop", 0)]
