"""H24 (Dec 12): a new flat-paper topic (fortune teller 232) and the paper fold process: a compact flat fold footprint frames from many cameras; acts without hand steps have a phase budget; the fold draws what the topic folds."""
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from pipeline import facemap, hands, lint, toon  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
TS = (ROOT / "toon" / "src" / "videos" / "afterhour" / "acts" / "hands.ts").read_text(encoding="utf-8")


def _script():
    return json.loads((ROOT / "content" / "scripts" / "232-hands-fortune-teller.json").read_text(encoding="utf-8"))


def test_the_fortune_teller_script_follows_the_h23_cap_and_lints_clean():
    d = _script()
    assert int(d["id"]) >= 232
    steps = [t["step"] for sc in d["scenes"] for t in sc["toon"]]
    assert len(steps) <= lint.HANDS_MAX_LINES and steps.count("fold") <= lint.HANDS_STEP_CAP["fold"]
    assert not [e for e in lint.lint_hands(d) if "MISSING PART" in e or "tagged sentences" in e] if hasattr(lint, "lint_hands") else True


def test_a_flat_square_fold_footprint_is_framed_by_many_more_insert_cameras():
    views = [v for v in facemap.VIEWS if v.startswith("acthI")]
    ok = [v for v in views if hands.insert_ok(v, "fold")]
    assert len(ok) >= 12      # H23: only 6 (all steep) with the plane's 0.34 x 0.43 x 0.14 m box (flat state is the 15% reference: med height 0.02)
    low = [v for v in ok if hands.cam_elev(v) < 50]
    assert len(low) >= 3      # a few 45-degree cameras can see the flat sheet now


def test_the_fold_act_draws_what_the_topic_folds():
    assert "const foldTeller" in TS and "fortune|cootie|catcher" in TS
    assert 'fold: { body: foldAny' in TS      # a plane reel keeps the plane, a fortune-teller reel folds a fortune teller
    assert "setFromAxisAngle(p.userData.ax" in TS      # the hinge turns about the crease, not a world axis


def test_an_act_without_hand_steps_has_a_phase_budget():
    arg = {"line": "Ask a grown-up to blend it.", "obj": "blender"}
    n = hands.INS_PHASE["blend"][1]
    assert hands.pick_insert_sub("hand_blend", arg, {}, set(), [], {("blend", "blender"): n - 1}) is None
    assert hands.pick_insert_sub("hand_blend", arg, {}, set(), [], {("blend", "blender"): n}) is False
    assert hands.pick_insert_sub("hand_blend", arg, {}, set(), []) is None      # callers that pass no counter keep the old behaviour


def test_the_fortune_teller_plans_and_every_fold_insert_is_a_legal_camera():
    plan = toon.make_plan(_script())
    shots = toon.ah_shots(plan)
    ins = [s for s in shots if str(s["act"]["kind"]) == "hand_fold"]
    assert ins and all(hands.insert_ok(s["act"]["arg"]["view"], "fold") for s in ins)
