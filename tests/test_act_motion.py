"""Dec 10: a cut of a hero act starts where the act MEASURABLY moves (pipeline/act_motion.py); the autofix answers `idle` with the next start (cloud 48588032593: idle was report-only)."""
from pipeline import act_motion as am, quality_gates as qg

TABLE = {"ribbon": {"1.0": 0.66, "1.7": 0.09, "2.4": 0.05, "3.1": 0.06, "3.8": 0.06}, "steady": {"1.0": 0.5, "1.7": 0.5, "2.4": 0.5}}


def _shot(kind, t0, n=40, off=None):
    a = {"kind": kind}
    if off:
        a["off"] = off
    return {"a": 0, "n": n, "t0": t0, "act": a, "build": {"pieces": []}, "chars": [{}], "alt": {}}


def test_a_cut_in_the_quiet_tail_of_an_act_is_moved_to_where_it_moves(monkeypatch):
    monkeypatch.setattr(am, "load", lambda: TABLE)
    s = _shot("ribbon", t0=81, off=1.4)      # act time 2.7 s + the cut: the dead tail
    assert am.span("ribbon", s, am.start_of(s)) < am.IDLE_MIN
    assert am.plan([s]) == 1
    assert am.span("ribbon", s, am.start_of(s)) >= am.MOTION_OK and "off" not in s["act"]
    keep = _shot("steady", t0=30)
    assert am.plan([keep]) == 0 and keep["t0"] == 30      # a cut that already moves is never touched


def test_unmeasured_acts_and_inserts_are_left_alone(monkeypatch):
    monkeypatch.setattr(am, "load", lambda: TABLE)
    assert not am.applies(_shot("other", 0))
    ins = _shot("ribbon", 0)
    ins["act"]["pins"] = 1
    assert not am.applies(ins)


def test_the_autofix_replays_an_idle_shot_from_another_start(monkeypatch):
    monkeypatch.setattr(am, "load", lambda: TABLE)
    s = _shot("ribbon", t0=0)
    s["t0"] = 120
    fails = {"fails": [{"rule": "idle", "shot": 0, "frame": 10}], "heads": {}}
    done = qg.autofix([s], fails)
    assert any("IDLE at act time" in d for d in done) and am.start_of(s) < 1.0 and s["act"]["startTried"]
