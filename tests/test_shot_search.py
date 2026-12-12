"""Dec 10 shot_search: the plan-time render search on the gate's own measures, with a fake renderer (no stills are rendered here)."""
import copy
import hashlib
import json
from pathlib import Path

import numpy as np
from PIL import Image

from pipeline import hands, repeat_check as rc, shot_search as ss, toon

ROOT = Path(__file__).resolve().parent.parent


def _plan():
    d = json.loads(next((ROOT / "content/scripts").glob("228-*.json")).read_text(encoding="utf-8"))
    plan = toon.make_plan(d)
    return plan, toon.ah_shots(plan, search=False)


def _noise(seed: str, w=54, h=96):
    """random coloured blocks (own colours per seed, so the colour histograms differ as well as the layout)"""
    r = np.random.RandomState(int(hashlib.sha1(seed.encode()).hexdigest()[:8], 16))
    cols = r.randint(0, 8, (3, 3)) * 32
    blocks = r.randint(0, 3, (12, 7))
    a = np.zeros((12, 7, 3), dtype=np.uint8)
    for k in range(3):
        a[blocks == k] = cols[k]
    return Image.fromarray(np.kron(a, np.ones((8, 8, 1), dtype=np.uint8))[:h, :w].astype(np.uint8))


class Fake:
    """picture = noise seeded by what the shot shows (camera + side + place + layout + surface + backdrop); the same look = the same picture (SSIM 1), another look = unrelated noise (SSIM ~0)"""

    def __init__(self, bad_view=None):
        self.calls, self.stills, self.bad_view = 0, 0, bad_view

    def __call__(self, plan, shots, frames, prefix, scale):
        self.calls += 1
        probes = []
        shot_of = lambda f: next(s for s in shots if s["a"] <= f < s["a"] + s["n"])
        for f in frames:
            self.stills += 1
            s = shot_of(f)
            a, arg = s["act"], s["act"]["arg"]
            kind = str(a["kind"])
            seed = "|".join(str(arg.get(x)) for x in ("view", "hs", "spot", "lay", "surf", "bg", "dolly", "pan", "sub")) + ("m" if kind.endswith("_mid") else "i")
            Path(prefix).parent.mkdir(parents=True, exist_ok=True)
            _noise(seed).save(f"{prefix}{f}.jpg")
            h = int(hashlib.sha1(seed.encode()).hexdigest()[:4], 16) / 65535
            p = {"f": f, "shot": shots.index(s), "hands": True, "hero": {"box": [-.3, -.5, .3, .6], "hPct": 40}, "text": {}}
            if kind.endswith("_mid"):
                sl = arg.get("slot")      # the real renderer draws his head where the allocator's slot says (framing_slots.check_predicted compares)
                p.update(head={"cx": sl[0], "cy": sl[1], "r": sl[2]} if sl else {"cx": h * 1.6 - .8, "cy": .3, "r": .08 + .05 * h}, obj={"share": .2, "full": True, "box": [-.2, -.2, .2, .2]})
            else:
                p.update(rig=True, obj={"share": .3, "full": True, "box": [-.4, -.4, .4, .4], "wsize": [.1 + h * .3, .1 + h * .3, .1 + h * .3], "handsIn": 2, "handPen": .004})
            if kind.startswith("hand_write"):
                p["pen"] = {"onPaper": True, "inFrame": True, "covered": False, "tip": [0, 0, 0], "gap": 0.0}
            if self.bad_view and arg.get("view") == self.bad_view:
                p["obj"]["handPen"] = .05      # hand_intersects: a per-shot gate fails this camera
            probes.append(p)
        return probes


def _mids(shots):
    return [i for i, s in enumerate(shots) if str(s["act"]["kind"]).endswith("_mid") and not str(s["act"]["kind"]).startswith("hand_throw")]


def _run(shots, plan, tmp_path, fake, **kw):
    return ss.search(shots, plan, ss.hands_variants_fn(plan), render=fake, cache_dir=tmp_path / "c", log=lambda *_: None, **kw)


def test_a_repeated_mid_is_replaced_and_the_gates_own_rule_passes_the_result(tmp_path):
    plan, shots = _plan()
    m = _mids(shots)
    assert len(m) >= 3
    for j in m[1:]:      # the same camera + side + look on every mid: the worst repeat the gate knows
        shots[j]["act"]["arg"].update({x: shots[m[0]]["act"]["arg"].get(x) for x in ("view", "hs", "spot", "lay", "surf", "slot", "dolly", "pan", "cam")})
        shots[j]["view"] = shots[m[0]]["view"]
    rep = _run(shots, plan, tmp_path, Fake())
    assert len(rep["changed"]) >= 2 and not rep["unresolved"]      # (a later copy may pass as it is once the earlier ones moved)
    from pipeline import framing_slots as fsl
    m = _mids(shots)      # the mids AFTER the search (it may turn an insert into a mid: the gate compares the 3 mids before a mid as the reel really plays)
    boxes = [tuple(shots[j]["act"]["arg"]["slot"]) for j in m]
    assert not [(a, b) for a in range(len(m)) for b in range(max(0, a - 3), a) if fsl.same(boxes[a], boxes[b])]      # no mid shares a head slot with the 3 mids the gate compares it with


def test_rerun_is_free_because_renders_are_cached_by_candidate_hash(tmp_path):
    plan, shots = _plan()
    f1 = Fake()
    _run(copy.deepcopy(shots), plan, tmp_path, f1)
    assert f1.stills > 0
    f2 = Fake()
    rep = _run(copy.deepcopy(shots), plan, tmp_path, f2)
    assert f2.calls == 0 and rep["renders"] == 0 and rep["cached"] > 0


def test_a_candidate_a_per_shot_gate_fails_is_never_chosen(tmp_path):
    plan, shots = _plan()
    m = _mids(shots)
    bad = shots[m[0]]["act"]["arg"]["view"]
    ins = [i for i, s in enumerate(shots) if not str(s["act"]["kind"]).endswith("_mid") and s["act"].get("arg")]
    fake = Fake(bad_view=shots[ins[0]]["act"]["arg"]["view"])
    _run(shots, plan, tmp_path, fake)
    assert shots[ins[0]]["act"]["arg"]["view"] != fake.bad_view      # hand_intersects (the gate's check_hands) on the planner's own insert camera: another camera is taken
    assert bad


def test_the_margin_is_stricter_than_the_gate(tmp_path):
    a, b = _noise("x"), Image.blend(_noise("x"), _noise("y"), 0.6)
    pa, pb = tmp_path / "a.jpg", tmp_path / "b.jpg"
    a.save(pa), b.save(pb)
    s = rc.ssim(rc._gray(pa)[0], rc._gray(pb)[0])
    probe = {"hands": True, "head": {"cx": .1, "cy": .1, "r": .1}, "hero": {"box": [0, 0, 1, 1]}}
    recs = lambda: ({"i": 3, "shot": {}, "probes": [dict(probe, shot=3)], "img": str(pb), "kind": "mid"}, [{"i": 1, "shot": {}, "probes": [dict(probe, shot=1, head={"cx": .9, "cy": -.5, "r": .3})], "img": str(pa), "kind": "mid"}])
    rec, es = recs()
    assert "repeated_shot" in ss.HandsGate(s - 0.01).repeat(3, rec, es)[0]
    assert "repeated_shot" not in ss.HandsGate(s + 0.01).repeat(3, rec, es)[0]
    assert ss.SSIM_TARGET < rc.SSIM_MAX      # target 0.40 against the gate's 0.45


def test_same_framing_uses_the_gates_function_with_a_margin(tmp_path):
    img = tmp_path / "i.jpg"
    _noise("q").save(img)
    mk = lambda i, cx, r: {"i": i, "shot": {}, "img": str(img), "kind": "mid", "probes": [{"f": 60, "shot": i, "hands": True, "head": {"cx": cx, "cy": 0.0, "r": r}, "hero": {"box": [0, 0, 1, 1]}}]}
    # position differs by 0.11 (of the half frame 0.22 / 2): inside 10%? no (0.11 > 0.10) but inside the 12.5% margin window
    e = mk(1, 0.0, 0.1)
    near = mk(2, 0.44, 0.1)      # |dcx| / 2 = 0.22 > 0.125: clear
    assert "same_framing" not in ss.HandsGate().repeat(2, near, [e])[0]
    edge = mk(2, 0.23, 0.1)      # 0.115: past the gate's 0.10 window? no, inside it -> fails with and without margin
    assert "same_framing" in ss.HandsGate().repeat(2, edge, [e])[0]
    marg = mk(2, 0.24, 0.1)      # 0.12: the gate (0.10) passes it, the margin (0.125) does not
    from pipeline import quality_gates as qg
    assert not [f for f in qg.check_framing([dict(e["probes"][0]), dict(marg["probes"][0])]) if f["rule"] == "same_framing"]
    assert "same_framing" in ss.HandsGate().repeat(2, marg, [e])[0]
    assert qg.FRAME_POS == 0.10      # the context manager restored the gate's constants


def test_a_renderer_that_fails_leaves_the_plan_alone(tmp_path):
    plan, shots = _plan()
    before = copy.deepcopy(shots)
    rep = _run(shots, plan, tmp_path, lambda *a: [])
    assert shots == before and rep["failed"] > 0 and not rep["changed"]


def test_off_switch_and_plan_only_callers(monkeypatch):
    monkeypatch.setenv("SHOT_SEARCH", "0")
    assert not ss.enabled()
    monkeypatch.setenv("SHOT_SEARCH", "1")
    assert ss.enabled()
