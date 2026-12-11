"""Dec 11 (B5) BUILD plan-time pixel preview (pipeline/plan_pix.py): the gate's repeated_shot / same_framing / same_zone on tiny in-slot previews + probes. The browser page is faked (pictures + head boxes seeded by the candidate's camera);
the real renderer is exercised by the cloud / local runs (see the confusion matrix in the commit message)."""
import copy
import hashlib
import json
import tempfile
from pathlib import Path

from PIL import Image

from pipeline import plan_pix as pp, quality_gates as qg, shot_search as ss
from tests.test_shot_search import _noise, _plan, _rooms

ROOT = Path(__file__).resolve().parent.parent


class FakePage:
    """stands in for planpix.mjs: one call = one page; a candidate = 2 pictures + 2 probes (a look seeded by its camera alt + act kind: the same alt = the same picture, another alt = unrelated noise; `same` = every slot in this set draws ONE picture)"""

    def __init__(self, same=(), broken=False, occ=None):
        self.pages, self.frames, self.same, self.broken, self.occ = 0, 0, set(same), broken, occ      # occ(shot) -> True: that candidate's probe carries a big occluder

    def __call__(self, plan, shots, chunk, scale):
        self.pages += 1
        work = Path(tempfile.mkdtemp(prefix="fakepix_"))
        out = []
        for key, slot, sh in chunk:
            if self.broken:
                out.append(None)
                continue
            fr = pp.gate_frames(sh, slot)
            seed = "same" if slot in self.same else json.dumps(sh.get("alt") or {}, sort_keys=True) + str((sh.get("act") or {}).get("kind"))
            h = int(hashlib.sha1(seed.encode()).hexdigest()[:4], 16) / 65535
            imgs, probes = [], []
            for q, f in enumerate(fr):
                self.frames += 1
                _noise(seed).save(work / f"{key}_{q}.jpg")
                imgs.append(work / f"{key}_{q}.jpg")
                probes.append({"f": f, "off": f - int(sh["a"]), "shot": slot, "hero": {"box": [-.3, -.5, .3, .6], "hPct": 40, "inFrame": True, "fullH": 40}, "head": {"cx": h * 1.6 - .8, "cy": .3 - .6 * h, "r": .05 + .3 * h}, "text": {}, "motion": 0.5, "face": {"ang": 30}, "occluders": [{"name": "BoxGeometry", "area": 0.5, "dist": 3.0}] if self.occ and self.occ(sh) else []})
            out.append((imgs, probes))
        return work, out


def _on(monkeypatch, fake, tmp_path):
    monkeypatch.setenv("PLAN_PIX", "1")
    monkeypatch.setattr(pp, "_run_page", fake)
    tmp_path.mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr(pp, "_cache_dir", lambda ph: tmp_path)
    monkeypatch.setattr(pp, "_plan_hash", lambda plan: "t")
    for k in pp.STATS:
        pp.STATS[k] = 0 if k != "sec" else 0.0


def test_ah_tsx_has_the_plan_pixel_mode_and_the_script_exists():
    ts = (ROOT / "toon/src/videos/afterhour/Ah.tsx").read_text(encoding="utf-8")
    assert "planPix" in ts and "<Sequence from={j - pe.f}" in ts and "ALL_SHOTS_" in ts and "frame: PIX_.length ? PIX_J.j : f" in ts
    mjs = (ROOT / "toon/scripts/planpix.mjs").read_text(encoding="utf-8")
    assert "renderFrames" in mjs and "planPix" in mjs and "planProbe" in mjs and "AHPROBE" in mjs


def test_the_gate_frames_are_the_gates_own_auto_frames():
    plan, shots = _plan()
    allf = qg.auto_frames(shots)
    for i, s in enumerate(shots):
        assert pp.gate_frames(s, i) == allf[2 * i:2 * i + 2]


def test_previews_are_cached_and_a_clock_past_the_deadline_draws_nothing(monkeypatch, tmp_path):
    plan, shots = _plan()
    fake = FakePage()
    _on(monkeypatch, fake, tmp_path)
    items = [(i, shots[i]) for i in range(6)]
    got = pp.render(plan, shots, items, slots=1)
    assert all(got[j] and len(got[j]["imgs"]) == 2 and got[j]["frames"] == pp.gate_frames(shots[j], j) for j in range(6)) and fake.frames == 12
    again = pp.render(plan, shots, items, slots=1)
    assert fake.pages == 1 and all(again[j] for j in range(6)) and pp.STATS["cached"] == 6      # a rerun costs nothing
    late = pp.render(plan, shots, [(7, shots[7])], slots=1, deadline=0.0)
    assert late == {0: None} and fake.pages == 1


def test_the_off_switch_draws_nothing(monkeypatch):
    plan, shots = _plan()
    monkeypatch.setenv("PLAN_PIX", "0")
    assert pp.render(plan, shots, [(0, shots[0])]) == {0: None}
    assert ss.px_check(shots, plan) == {"enabled": False}


def _distinct(shots):
    """every room shot on a camera of its own (the planner reuses a few): the fake page then draws unrelated pictures and head boxes"""
    for i in _rooms(shots):
        shots[i]["alt"] = dict(shots[i]["alt"], yaw=float(shots[i]["alt"].get("yaw", 0)) + 0.0137 * (i + 1))


def test_the_gates_own_rules_flag_a_repeat_and_leave_different_pictures_alone(monkeypatch, tmp_path):
    plan, shots = _plan()
    _distinct(shots)
    rooms = [i for i in _rooms(shots) if i + 1 in _rooms(shots)]
    a = rooms[1]
    b = a + 1
    _on(monkeypatch, FakePage(), tmp_path)
    clean = pp.check(plan, shots, slots=1)
    assert not any(f["shot"] == b and f["rule"] == "repeated_shot" for f in clean["fails"])
    shots[b]["alt"] = dict(shots[a]["alt"])
    shots[b]["act"] = dict(shots[a]["act"])
    rep = pp.check(plan, shots, slots=1)
    assert any(f["shot"] == b and f["rule"] == "repeated_shot" for f in rep["fails"])      # the copied camera = the same picture twice
    assert any(f["shot"] == b and f["rule"] == "same_framing" for f in rep["fails"])      # ... and the same head box
    row = next(r for r in rep["px_pairs"] if r["i"] == b and r["j"] == a)
    assert row["ssim"] > 0.9 and row["frame"] <= 1.0


def test_a_repeat_is_repaired_from_the_previews_and_the_result_passes_the_gates_rules(monkeypatch, tmp_path):
    plan, shots = _plan()
    _distinct(shots)
    rooms = [i for i in _rooms(shots) if i + 1 in _rooms(shots)]
    a = rooms[1]
    b = a + 1
    shots[b]["alt"] = dict(shots[a]["alt"])
    shots[b]["act"] = dict(shots[a]["act"])
    _on(monkeypatch, FakePage(), tmp_path)
    before = pp.check(plan, shots, slots=1)
    assert any(f["shot"] == b for f in before["fails"])
    rep = ss.px_check(shots, plan, slots=1, log=lambda *_: None)
    assert any(r["shot"] == b for r in rep["repaired"]) and shots[b]["alt"] != shots[a]["alt"]
    assert not any(f["shot"] == b and f["rule"] in ("repeated_shot", "same_framing") for f in rep["fails"])
    assert shots[b]["slots"][0] == shots[b]["alt"]      # the autofix walks the slot list from the slot IN USE
    assert "px_pairs" in rep and rep["before"]["fails"]


def test_a_repair_that_cannot_help_leaves_the_plan_as_it_was(monkeypatch, tmp_path):
    plan, shots = _plan()
    _on(monkeypatch, FakePage(same=range(30)), tmp_path)      # every slot draws the same picture: nothing can be cured
    before = copy.deepcopy(shots)
    rep = ss.px_check(shots, plan, slots=1, log=lambda *_: None)
    assert shots == before and not rep["repaired"] and rep["fails"]


def test_a_page_that_cannot_be_drawn_never_raises_and_changes_nothing(monkeypatch, tmp_path):
    plan, shots = _plan()
    _on(monkeypatch, FakePage(broken=True), tmp_path)
    before = copy.deepcopy(shots)
    rep = ss.px_check(shots, plan, slots=1, log=lambda *_: None)
    assert shots == before and not rep.get("repaired") and rep["before"]["skipped"]


def test_the_prescreen_drops_the_candidate_that_repeats_the_shot_before_it(monkeypatch, tmp_path):
    plan, shots = _plan()
    _distinct(shots)
    rooms = [i for i in _rooms(shots) if i - 1 in _rooms(shots)]
    i = rooms[1]
    _on(monkeypatch, FakePage(), tmp_path)
    gate = ss.BuildGate()
    gate.bind(plan, shots, 1, lambda: (None, 0.0))
    twin = copy.deepcopy(shots[i])
    twin["alt"], twin["act"] = dict(shots[i - 1]["alt"]), dict(shots[i - 1]["act"])      # a candidate that is the shot before it
    v = ss.build_variants_fn(plan)
    fresh = list(v(shots, i, 3, 1))
    out = gate.prescreen({i: [twin] + fresh}, lambda j: shots[j], 3)
    assert twin not in out[i] and gate.dropped >= 1 and out[i]


def test_the_search_draws_the_planners_picks_once_and_judges_on_the_previews(monkeypatch, tmp_path):
    from tests.test_shot_search import Fake
    plan, shots = _plan()
    page = FakePage()
    _on(monkeypatch, page, tmp_path / "px")
    rend = Fake()
    ss.search(shots, plan, ss.build_variants_fn(plan), ss.BuildGate(), render=rend, cache_dir=tmp_path / "c", log=lambda *_: None, lazy=True, rounds=1)
    assert page.frames == 2 * len(shots) and rend.stills == 2 * len(shots)      # round 0: both gate frames of every pick drawn tiny in its slot, and rendered once as before


def test_the_repair_clock_prices_a_page_from_its_start_up_plus_its_frames_not_from_the_measured_seconds_a_frame():
    """Dec 11 (B7): cloud 48785860190 priced 8 failing shots x 12 candidates at the measured 5.9 s a frame (start-up included) = 1200 s and the repair never drew a candidate; 96 candidates over 3 slots are ~180 s"""
    assert pp.est_seconds(0, 3) == 0.0
    assert pp.est_seconds(96, 3) < 200
    assert pp.est_seconds(24, 3) < 80 and pp.est_seconds(96, 3) > pp.est_seconds(24, 3)


def test_the_repair_candidates_differ_in_size_side_and_swing(monkeypatch):
    plan, shots = _plan()
    rooms = _rooms(shots)
    i = rooms[2]
    v = ss.build_variants_fn(plan)
    plain = v(shots, i, 12, 1)
    v2 = ss.build_variants_fn(plan)
    v2.spread = True
    spread = v2(shots, i, 12, 1)
    if len(plain) < 6:
        return
    look = lambda c: (c["alt"].get("fr") or c["alt"].get("k"), (c["alt"].get("yaw") or 0) > 0, abs(c["alt"].get("yaw") or 0), c["alt"].get("dx"))
    assert len({look(c) for c in spread}) >= len({look(c) for c in plain})
    assert len({(look(c)[0], look(c)[1]) for c in spread}) >= len({(look(c)[0], look(c)[1]) for c in plain})      # (size x side: never fewer kinds than the clearance ranking gave)
    assert {ss.json.dumps(c["alt"], sort_keys=True) for c in spread} and len(spread) >= len(plain)


def test_a_pair_that_fails_together_is_repaired_by_changing_either_shot(monkeypatch, tmp_path):
    """joint repair: shot b repeats shot a and b has NO lever (an insert-like shot: no candidates), so the cure has to come from a, the shot before it"""
    plan, shots = _plan()
    _distinct(shots)
    rooms = [i for i in _rooms(shots) if i + 1 in _rooms(shots)]
    a = rooms[1]
    b = a + 1
    shots[b]["alt"] = dict(shots[a]["alt"])
    shots[b]["act"] = dict(shots[a]["act"])
    shots[b]["cam"] = {"x": 0}      # (a shot with its own camera: build_variants_fn offers it no candidates)
    _on(monkeypatch, FakePage(), tmp_path)
    assert any(f["shot"] == b for f in pp.check(plan, shots, slots=1)["fails"])
    rep = ss.px_check(shots, plan, slots=1, log=lambda *_: None)
    assert any(r["shot"] == a for r in rep["repaired"]) and not any(r["shot"] == b for r in rep["repaired"])
    assert not any(f["shot"] == b and f["rule"] == "repeated_shot" for f in rep["fails"])
    assert any(r["shot"] == a and r["role"] == "partner" for r in rep["repair_log"])      # (and the log says what every shot tried)


def test_no_time_is_logged_not_silent(monkeypatch, tmp_path):
    import time as _t
    plan, shots = _plan()
    _distinct(shots)
    rooms = [i for i in _rooms(shots) if i + 1 in _rooms(shots)]
    a = rooms[1]
    shots[a + 1]["alt"] = dict(shots[a]["alt"])
    shots[a + 1]["act"] = dict(shots[a]["act"])
    _on(monkeypatch, FakePage(), tmp_path)
    rep = pp.check(plan, shots, slots=1)
    msgs = []
    before = copy.deepcopy(shots)
    _rep, repaired, rlog = ss._px_repair(shots, plan, rep, copy.deepcopy(shots), 1, _t.time() + 20, 2, msgs.append)      # (20 s: no page of candidates fits)
    assert not repaired and shots == before and rlog and "no time" in rlog[0]["status"] and any("no time" in m for m in msgs)


def test_a_repair_candidate_that_adds_a_probe_rule_fail_is_rejected(monkeypatch, tmp_path):
    """Dec 11 (B9): cloud 48817928180: swapped-in shots brought occlusion / card_over_sign / edge_on_slab / product_generic fails the repair never judged (it only knew the repeat rules). Every candidate here carries a big occluder the shot it replaces does not: none may be taken."""
    plan, shots = _plan()
    _distinct(shots)
    rooms = [i for i in _rooms(shots) if i + 1 in _rooms(shots)]
    a = rooms[1]
    b = a + 1
    shots[b]["alt"] = dict(shots[a]["alt"])
    shots[b]["act"] = dict(shots[a]["act"])
    shots[a]["cam"] = {"x": 0}
    mine = {json.dumps(x["alt"], sort_keys=True) for x in shots if x.get("alt")}
    page = FakePage(occ=lambda sh: json.dumps(sh.get("alt") or {}, sort_keys=True) not in mine)
    _on(monkeypatch, page, tmp_path)
    before = copy.deepcopy(shots)
    rep = ss.px_check(shots, plan, slots=1, log=lambda *_: None)
    assert not rep["repaired"] and shots == before
    assert any(r.get("probe_rejected") for r in rep["repair_log"] if r.get("shot") == b)


def test_the_probe_rules_of_a_preview_are_the_gates_own(monkeypatch, tmp_path):
    plan, shots = _plan()
    _on(monkeypatch, FakePage(occ=lambda sh: True), tmp_path)
    got = pp.check(plan, shots, slots=1)
    assert {f["rule"] for f in pp.probe_fails(shots, got["pv"])} >= {"occlusion"}
