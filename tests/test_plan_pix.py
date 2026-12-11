"""Dec 11 (L12) plan-time pixel preview (pipeline/plan_pix.py): the gate's repeated_shot on tiny in-slot previews. The browser page is faked (pictures seeded by the candidate's look); the real renderer is exercised by the cloud / local runs."""
import copy
import hashlib
import json
import re
from pathlib import Path

import numpy as np
from PIL import Image

from pipeline import plan_pix as pp, quality_gates as qg, shot_search as ss
from tests.test_shot_search import _plan

ROOT = Path(__file__).resolve().parent.parent


def _pic(seed: str, w=108, h=192):
    r = np.random.RandomState(int(hashlib.sha1(seed.encode()).hexdigest()[:8], 16))
    cols = r.randint(0, 8, (3, 3)) * 32
    blocks = r.randint(0, 3, (12, 7))
    a = np.zeros((12, 7, 3), dtype=np.uint8)
    for k in range(3):
        a[blocks == k] = cols[k]
    return Image.fromarray(np.kron(a, np.ones((16, 16, 1), dtype=np.uint8))[:h, :w].astype(np.uint8))


def _look(s: dict) -> str:
    return json.dumps([s.get("zi"), s.get("alt"), s.get("fr"), s.get("wr"), (s.get("act") or {}).get("kind"), s.get("pic")], sort_keys=True, default=str)


class FakePage:
    """stands in for planpix.mjs: one call = one page, a picture a (key, slot, shot); `same` = looks seen under these seeds are all one picture"""

    def __init__(self, same=()):
        self.pages, self.frames, self.same = 0, 0, set(same)

    def __call__(self, plan, shots, chunk, scale):
        import tempfile
        self.pages += 1
        work = Path(tempfile.mkdtemp(prefix="fakepix_"))
        out = []
        for j, (_key, slot, sh) in enumerate(chunk):
            self.frames += 1
            seed = "same" if slot in self.same else _look(sh)
            _pic(seed).save(work / f"p_{j}.jpg")
            out.append(work / f"p_{j}.jpg")
        return work, out


def _on(monkeypatch, fake, tmp_path):
    monkeypatch.setenv("PLAN_PIX", "1")
    monkeypatch.setattr(pp, "_run_page", fake)
    tmp_path.mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr(pp, "_cache_dir", lambda plan: tmp_path)
    for k in pp.STATS:
        pp.STATS[k] = 0 if k != "sec" else 0.0


def test_ah_tsx_has_the_plan_pixel_mode_and_the_script_exists():
    ts = (ROOT / "toon/src/videos/afterhour/Ah.tsx").read_text(encoding="utf-8")
    assert "planPix" in ts and "<Sequence from={j - pe.f}" in ts and "prepInsert" in ts and "ALL_SHOTS_" in ts
    mjs = (ROOT / "toon/scripts/planpix.mjs").read_text(encoding="utf-8")
    assert "renderFrames" in mjs and "planPix" in mjs and "planpix_bundle" in mjs


def test_mid_frame_is_the_gates_60_percent_frame():
    s = {"a": 100, "n": 50}
    assert pp.mid_frame(s) == 130 and pp.mid_frame(s) == s["a"] + int(s["n"] * ss.FRACS[-1])


def test_distance_is_the_gates_own_function(tmp_path):
    a, b = tmp_path / "a.jpg", tmp_path / "b.jpg"
    _pic("x").save(a)
    _pic("x").save(b)
    assert pp.dist(a, b) < 0.5
    _pic("y").save(tmp_path / "c.jpg")
    assert pp.dist(a, tmp_path / "c.jpg") == qg.repeat_score(qg._repeat_thumb(a), qg._repeat_thumb(tmp_path / "c.jpg"))


def test_pairs_compare_every_earlier_shot_not_only_the_last_two(tmp_path):
    pics = {}
    for i, seed in enumerate(["p", "q", "r", "s", "p"]):      # shot 4 = shot 0 (4 shots back)
        pics[i] = tmp_path / f"{i}.jpg"
        _pic(seed).save(pics[i])
    tab = pp.pairs(pics)
    assert (tab[0]["i"], tab[0]["j"]) == (4, 0) and tab[0]["d"] < qg.REPEAT_MAD
    f = pp.fails_of(tab)
    assert [x["shot"] for x in f] == [4] and f[0]["rule"] == "repeated_shot" and "shot 0" in f[0]["detail"]


def test_render_is_one_page_cached_and_obeys_the_clock(monkeypatch, tmp_path):
    fake = FakePage()
    _on(monkeypatch, fake, tmp_path)
    plan, shots = _plan()
    items = [(i, sh) for i, sh in enumerate(shots[:6])]
    got = pp.render(plan, shots, items, slots=1)
    assert fake.pages == 1 and fake.frames == 6 and all(got[j] and got[j].exists() for j in range(6))
    again = pp.render(plan, shots, items, slots=1)      # cached: no page at all
    assert fake.pages == 1 and again == got
    import time
    none = pp.render(plan, shots, [(7, shots[7])], slots=1, deadline=time.time() + 1.0)      # a page that cannot end before the deadline is not run
    assert none == {0: None} and fake.pages == 1


def test_render_off_returns_no_pictures(monkeypatch, tmp_path):
    monkeypatch.setenv("PLAN_PIX", "0")
    assert pp.render({}, [], [(0, {"a": 0, "n": 30})]) == {0: None}


def test_check_logs_the_pair_table_and_finds_the_repeat(monkeypatch, tmp_path):
    fake = FakePage(same=(2, 5))      # slots 2 and 5 draw one picture
    _on(monkeypatch, fake, tmp_path)
    plan, shots = _plan()
    rep = pp.check(plan, shots[:8], slots=1)
    assert rep["frames"] == 8 and rep["px_pairs"] and rep["px_pairs"][0]["d"] < 1.0
    assert [(f["shot"]) for f in rep["fails"]] == [5] and "shot 2" in rep["fails"][0]["detail"]
    assert all({"i", "j", "d"} <= set(p) and p["j"] < p["i"] for p in rep["px_pairs"])


def _gate(plan, shots):
    g = ss.LiveGate()
    g.bind(plan, shots, 1, lambda: (None, 0.0))
    return g


def test_prescreen_drops_candidates_that_repeat_any_earlier_pick_and_orders_the_rest(monkeypatch, tmp_path):
    fake = FakePage()
    _on(monkeypatch, fake, tmp_path)
    plan, shots = _plan()
    shots = shots[:8]
    g = _gate(plan, shots)
    pick = lambda j: shots[j]      # noqa: E731
    g.preview([(j, shots[j]) for j in range(8)])
    twin = copy.deepcopy(shots[1])      # the picture of shot 1 again, offered for slot 5 (4 shots back, not one of the last two)
    other = copy.deepcopy(shots[5])
    other["zi"] = 99
    other["alt"] = "zzz"
    out = g.prescreen({5: [twin, other]}, pick, {5: 4})
    assert twin not in out[5] and other in out[5] and g.dropped == 1


def test_prescreen_is_a_noop_when_the_preview_is_off(monkeypatch):
    monkeypatch.setenv("PLAN_PIX", "0")
    plan, shots = _plan()
    g = _gate(plan, shots)
    c = {3: [shots[3]]}
    assert g.prescreen(c, lambda j: shots[j], {3: 2}) is c


def test_repeat_verdict_reads_the_previews_when_there_are_some(tmp_path):
    g = ss.LiveGate()
    a, b = tmp_path / "a.jpg", tmp_path / "b.jpg"
    _pic("k").save(a)
    _pic("k").save(b)
    far = tmp_path / "far.jpg"
    _pic("m").save(far)
    me = {"i": 1, "img": str(far), "pix": str(a), "kind": "mid", "probes": [{}]}
    old = {"i": 0, "img": str(far), "pix": str(b), "kind": "mid", "probes": [{}]}      # the search renders differ, the in-slot previews are the same picture
    fails, worst = g.repeat(1, me, [old], False)
    assert fails == ["repeated_shot"] and worst > 0.9


def test_px_check_repairs_a_repeated_shot_by_the_previews(monkeypatch, tmp_path):
    fake = FakePage(same=(0, 4))
    _on(monkeypatch, fake, tmp_path)
    plan, shots = _plan()
    shots = shots[:8]
    monkeypatch.setattr(ss, "PLAN_RULES", ())      # (the stand-in candidates carry made-up zone ids: the plan-rule filter of the repair is tested with the real levers below)
    monkeypatch.setattr(ss, "live_variants_fn", lambda plan_, gate=None: (lambda sh, i, k, rnd: [dict(copy.deepcopy(sh[i]), zi=50 + n, alt={"k": 0.6, "yaw": 0.3, "dy": 0.2, "dx": 0.0, "v": n}) for n in range(3)]))      # fresh looks for the failing slot
    # the fake page draws slot 4 the same as slot 0 for the shot as planned; a candidate (another look) is drawn on its own
    seen = {}

    def page(plan_, shots_, chunk, scale):
        work, out = FakePage()(plan_, shots_, chunk, scale)
        for j, (_k, slot, sh) in enumerate(chunk):
            if slot == 4 and sh.get("zi") is not None and "v" not in (sh.get("alt") or {}):
                _pic(_look(shots_[0])).save(work / f"p_{j}.jpg")      # slot 4 as planned = the picture of slot 0
        return work, out

    monkeypatch.setattr(pp, "_run_page", page)
    rep = ss.px_check(shots, plan, slots=1, log=lambda *_a: None)
    assert [f["shot"] for f in rep["before"]["fails"]] == [4]
    assert rep["repaired"] and rep["repaired"][0]["shot"] == 4 and rep["fails"] == [] and "v" in shots[4]["alt"], (rep.get("error"), rep.get("cand_stats"))
    assert rep["px_pairs"] is not None and "stats" in rep


def test_px_check_off_or_failing_never_raises(monkeypatch):
    monkeypatch.setenv("PLAN_PIX", "0")
    assert ss.px_check([], {}) == {"enabled": False}
    monkeypatch.setenv("PLAN_PIX", "1")
    monkeypatch.setattr(pp, "check", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("boom")))
    r = ss.px_check([{"a": 0, "n": 30}], {}, log=lambda *_a: None)
    assert "boom" in r["error"]


def test_run_gate_wires_the_plan_check():
    src = (ROOT / "ci/run_gate.py").read_text(encoding="utf-8")
    assert "px_check" in src and "plan.json" in src and "plan_pix" in src
    wf = (ROOT / ".github/workflows/style-gate.yml").read_text(encoding="utf-8")
    assert re.search(r"gate_out/\*plan\.json", wf)


def test_the_search_judges_repeats_on_the_in_slot_previews_and_prescreens_candidates(monkeypatch, tmp_path):
    from tests.test_shot_search import Fake, _rooms
    fake_page = FakePage()
    _on(monkeypatch, fake_page, tmp_path / "pix")
    plan, shots = _plan()
    rooms = _rooms(shots, plan)
    a, b = rooms[1], rooms[2]
    for k in ("zi", "alt", "fr", "wr", "act"):      # the same zone + camera + act on two room shots: the preview draws one picture twice
        if k in shots[a]:
            shots[b][k] = copy.deepcopy(shots[a][k])
    shots[b]["build"] = copy.deepcopy(shots[a]["build"])
    fake = Fake()
    gate = ss.LiveGate()
    gate.joint_ok = None
    rep = ss.search(shots, plan, ss.live_variants_fn(plan, gate), gate, render=fake, cache_dir=tmp_path / "c", log=lambda *_: None, lazy=True, rounds=3)
    assert rep["changed"], rep      # one of the pair moved
    assert fake_page.pages >= 2 and fake_page.frames > len(shots)      # round 0 drew every pick, a later round drew the candidates
    pics = pp.render(plan, shots, [(i, s) for i, s in enumerate(shots)], slots=1)
    got = {i: p for i, p in pics.items() if p}
    assert not [x for x in pp.pairs(got) if x["i"] in (a, b) and x["j"] in (a, b) and x["d"] < qg.REPEAT_MAD]      # the pair is no longer one picture on the previews
    assert gate.dropped >= 0 and gate.pix


# ---- Dec 11 (L14): the FAR levers of the plan check's repair
def _live_reel():
    import json as _j
    from pipeline import toon
    zones = [{"id": f"z{n}", "kind": "" if n == 0 else "gym", "theme": {"wall": c, "floorA": c, "floorB": c, "rug": c, "ceil": c, "main": "#0e2240", "variant": n}} for n, c in enumerate(("#5d553b", "#dde5ef", "#5971a5", "#9154ab"))]
    shots = []
    for i in range(6):
        shots.append({"a": i * 40, "n": 40, "set": "buildroom", "view": "ms", "chars": [{"look": {}, "at": [0, 0, 0], "pose": "stand"}], "cards": [], "things": [], "zi": i % 4,
                      "build": {"pieces": [], "theme": dict(zones[i % 4]["theme"])}, "act": {"kind": "raise_trophy"}, "alt": {"k": 0.72, "yaw": 0.25, "dy": 0.2, "dx": 0.0}, "t0": 0})
    return toon, zones, shots


def test_far_levers_pull_zone_tone_and_framing_together_and_do_not_touch_the_plan():
    import copy as _c
    toon, zones, shots = _live_reel()
    before = _c.deepcopy(shots)
    out = toon.live_far_levers(shots, 2, zones, 30, 0, {})
    assert shots == before and 10 <= len(out) <= 30
    tones = {int((c["build"]["theme"]).get("tone") or 0) for c in out}
    assert tones & set(toon.FAR_TONES), "the far tones (quarter-turn hues, dusk, pastel) are offered"
    fam = {c.get("pic") or "cam" for c in out}
    assert len(fam) >= 3, fam      # camera combos AND picture types, not 24 close-ups
    assert len({c["zi"] for c in out}) >= 3
    assert any(c.get("pic") is None and (c.get("alt") or {}).get("yaw", 0) * shots[2]["alt"]["yaw"] < 0 for c in out), "the reverse angle"
    assert all(c != shots[2] for c in out)


def test_far_levers_second_pass_sees_other_candidates():
    toon, zones, shots = _live_reel()
    seen: dict = {}
    a = toon.live_far_levers(shots, 1, zones, 12, 0, seen)
    b = toon.live_far_levers(shots, 1, zones, 12, 1, seen)
    key = lambda c: json.dumps([c["zi"], c.get("pic"), c.get("alt"), c.get("wr"), c.get("fr"), c["build"]["theme"].get("tone")], sort_keys=True)      # noqa: E731
    assert not ({key(c) for c in a} & {key(c) for c in b})


def test_far_levers_leave_inserts_and_doors_alone():
    toon, zones, shots = _live_reel()
    shots[1]["act"] = {"kind": "count_cash", "pins": 1, "obj": "cash"}
    shots[3]["act"] = {"kind": "open_door"}
    assert toon.live_far_levers(shots, 1, zones, 10, 0, {}) == [] and toon.live_far_levers(shots, 3, zones, 10, 0, {}) == []


def test_far_tones_are_valid_colours_and_differ_from_the_base_tones():
    toon, zones, _ = _live_reel()
    th = zones[2]["theme"]
    cols = {n: toon.live_tone(th, n)["wall"] for n in range(8)}
    assert all(re.fullmatch(r"#[0-9a-f]{6}", c) for c in cols.values()) and len(set(cols.values())) == 8


def test_px_check_logs_candidate_stats_and_offers_far_candidates(monkeypatch, tmp_path):
    fake = FakePage()
    _on(monkeypatch, fake, tmp_path)
    toon, zones, shots = _live_reel()
    plan = {"live_zones": zones, "slug": "t"}
    monkeypatch.setattr(ss, "live_variants_fn", lambda plan_, gate=None: (lambda sh, i, k, rnd: []))
    shots[4]["alt"] = dict(shots[0]["alt"]); shots[4]["zi"] = shots[0]["zi"]; shots[4]["build"] = copy.deepcopy(shots[0]["build"])

    def page(plan_, shots_, chunk, scale):
        work, out = FakePage()(plan_, shots_, chunk, scale)
        for j, (_k, slot, sh) in enumerate(chunk):
            if slot == 4 and sh == shots_[4]:
                _pic(_look(shots_[0])).save(work / f"p_{j}.jpg")
        return work, out

    monkeypatch.setattr(pp, "_run_page", page)
    pal0 = list(toon.FAR_PALETTE)
    rep = ss.px_check(shots, plan, slots=1, log=lambda *_a: None)
    assert toon.FAR_PALETTE == pal0, "the repair aims the far tones at the free colours of the reel, then puts the table back"
    assert rep["cand_stats"] and rep["cand_stats"][0]["far"] > 0 and rep["cand_stats"][0]["tried"] >= rep["cand_stats"][0]["far"]
    assert rep["repaired"] and rep["repaired"][0]["shot"] == 4


def test_far_levers_move_the_camera_of_a_set_shot_with_no_room():
    toon, zones, shots = _live_reel()
    s = shots[3]
    s.pop("build"); s.pop("zi"); s["set"] = "pitch"; s["act"] = {"kind": "home_cheer"}
    out = toon.live_far_levers(shots, 3, zones, 12, 0, {})
    assert len(out) >= 6 and all(c.get("alt") and not c.get("pic") and "build" not in c for c in out)
    assert len({json.dumps(c["alt"], sort_keys=True) for c in out}) == len(out)
