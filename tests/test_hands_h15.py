from pathlib import Path

from pipeline import hands_obj, quality_gates as qg

ROOT = Path(__file__).resolve().parent.parent
HANDS_TS = (ROOT / "toon/src/videos/afterhour/acts/hands.ts").read_text(encoding="utf-8")
PROBE_TS = (ROOT / "toon/src/videos/afterhour/probe.ts").read_text(encoding="utf-8")
RIG_TS = (ROOT / "toon/src/videos/afterhour/insertrig.ts").read_text(encoding="utf-8")
GATES_PY = (ROOT / "pipeline/quality_gates.py").read_text(encoding="utf-8")


def test_hand_giant_gate_is_blocking_and_measured_by_the_probe():
    """H15 (tea228 shot 6, lemonade229 shot 2: the nearer insert camera put a hand at the lens, a fist across 40% of the frame; the same hand hid the glass = object_buried 59%)"""
    assert qg.HAND_GIANT_MAX == 0.30
    assert "handSz: +handSz.toFixed(3)" in PROBE_TS and "handSz()" in RIG_TS
    assert 'add("hand_giant"' in GATES_PY and '"hand_giant", "head_big"' in GATES_PY      # (counted among the hand rules the autofix / repair work on)
    assert "hand_giant" in (ROOT / "pipeline/plan_pix.py").read_text(encoding="utf-8")


def test_insert_fit_keeps_both_hands_inside_the_cap_and_tries_finer_distances():
    assert "const HAND_FIT_MAX = 0.26;" in HANDS_TS
    assert HANDS_TS.index("const HAND_FIT_MAX") < HANDS_TS.index("r.hz > HAND_FIT_MAX")
    assert "[0.82], [0.76], [0.71], [0.67], [0.63]" in HANDS_TS
    assert qg.HAND_GIANT_MAX > 0.26      # the fit's margin under the gate


def test_floaters_follow_a_hidden_support():
    """H15 (cocoa230 shots 5 + 16, floating_prop): dress pieces that lost the mesh they rested on go with it"""
    assert "function dropFloaters(top: THREE.Object3D): number {" in HANDS_TS
    assert HANDS_TS.index("nearGuard(top1, hero.root") < HANDS_TS.index("dropFloaters(top1);")
    body = HANDS_TS.split("function dropFloaters")[1].split("const MID_TURN")[0]
    for tag in ("userData.dress", "userData.wall", "sz.z >= 0.06"):
        assert tag in body


def test_hands_obj_table_learned_the_h14_probes():
    tab = hands_obj._tab()
    assert (tab.get("fore") or {}).get("acthIA|pour|cup|kettle", {}).get("n", 0) >= 2 and (tab.get("near") or {}).get("acthIi|counter", {}).get("n", 0) >= 4      # (head / occ rows are NOT taken from this run: the K|-1|pour head row alone cut lemonade229 from 17 shots / 11 mids to 14 / 8)
