"""Dec 10: a cut of a hero act starts where the act MEASURABLY moves (pipeline/act_motion.py); the autofix answers `idle` with the next start (cloud 48588032593: idle was report-only)."""
from pipeline import act_motion as am, quality_gates as qg

TABLE = {"ribbon": {"0.7": 0.66, "1.0": 0.66, "1.7": 0.62, "2.0": 0.62, "2.4": 0.05, "3.1": 0.06, "3.8": 0.06}, "steady": {"1.0": 0.5, "1.7": 0.5, "2.4": 0.5}}      # (Dec 11: a cut must move over its whole length, the window of its LAST frame too)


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


def test_a_product_insert_has_its_own_measured_row(monkeypatch):
    """Dec 11 (nintendo5: four product inserts read idle, the table only knew room shots): an insert's row is ins:<act>:<product>, and a start in its dead phase is moved like a room shot's"""
    tab = {**TABLE, "ins:show_product:prod_tablet": {"1.0": 0.05, "1.7": 0.6, "2.4": 0.6, "3.1": 0.6}}
    monkeypatch.setattr(am, "load", lambda: tab)
    s = _shot("show_product", t0=int(1.0 * am.FPS))
    s["act"]["pins"] = 2
    s["build"] = {"pieces": [{"name": "desk"}, {"name": "prod_tablet"}]}
    s["cam"] = {"from": [0, 1, 3], "to": [0, 1, 0], "look": [0, 1, 0]}
    assert am.key(s) == "ins:show_product:prod_tablet" and am.applies(s)
    assert am.span("ins:show_product:prod_tablet", s, am.start_of(s)) < am.IDLE_MIN
    assert am.plan([s]) == 1 and am.span("ins:show_product:prod_tablet", s, am.start_of(s)) >= am.MOTION_OK
    assert s["act"].get("pins") == 2      # still the insert act


def test_every_measured_insert_row_clears_the_idle_gate_at_every_time():
    """the insert acts themselves keep a continuous working-hand stroke (products.ts useProduct thumb / swipe / cartridge): no measured act time of any insert row is below the gate with air"""
    rows = {k: v for k, v in am.load().items() if k.startswith("ins:")}
    for k, row in rows.items():
        for t, v in row.items():
            assert v is None or v >= am.MOTION_OK - 0.05, f"{k} at {t} s measures {v} m / 0.6 s"


def test_a_cut_that_moves_early_and_stands_at_its_end_is_idle(monkeypatch):
    """Dec 11 (nintendo229, B8): the span includes the window that ENDS the cut: an act that is busy at the 25 / 60 % frames but dead by the cut's last second is not a working cut"""
    monkeypatch.setattr(am, "load", lambda: {"burst": {"0.7": 0.6, "1.0": 0.6, "1.5": 0.6, "2.0": 0.05, "3.0": 0.05}})
    s = _shot("burst", t0=int(0.7 * am.FPS), n=60)      # 0.7 .. 2.7 s: the last window sits in the dead tail
    assert am.span("burst", s, am.start_of(s)) < am.IDLE_MIN
