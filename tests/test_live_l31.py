"""Dec 12 (LIVE IT L31, L30 cloud 48969033530 = 9 fails): verify renders candidates in batches with framing diversity + a hard deadline, a picture that cuts the head backs off,
the confirm step renders the cures of the shots that fail something else than a repeat, scan_fix tries a camera that backs off."""
import copy
import json
import time
from pathlib import Path

from pipeline import quality_gates as qg, scan_fix as sf

ROOT = Path(__file__).resolve().parent.parent


def _props(r):
    return json.loads((ROOT / "ci" / "gate_props" / f"{r}.json").read_text(encoding="utf-8"))


def test_a_picture_that_cuts_the_head_backs_off():
    s = {"pic": "face", "fr": {"an": -1.0, "dk": 1.0, "sx": 0.0}}
    assert qg.back_off_picture(s) and s["fr"]["dk"] == 1.25
    for _ in range(6):
        qg.back_off_picture(s)
    assert s["fr"]["dk"] == 2.0 and qg.back_off_picture(s) is None
    m = {"pic": "mid", "wr": {"a": 0.0, "k": 0.45, "h": 0.45, "sx": 0.8}}
    assert qg.back_off_picture(m) and m["wr"]["k"] > 0.45
    shots = [{"a": 0, "n": 30, "pic": "face", "fr": {"an": -1.0, "dk": 1.0, "sx": 0.0}, "act": {"kind": "point_map"}}]
    done = qg.autofix(shots, {"fails": [{"rule": "face_cut", "shot": 0, "frame": 5, "detail": "his head box"}], "summary": {}}, {})
    assert shots[0]["fr"]["dk"] > 1.0 and any("backed off" in x for x in done)


def test_candidates_come_framing_diverse():
    a = {"pic": "face", "fr": {"an": -1.0, "dk": 1.0}, "zi": 1}
    b = {"pic": "face", "fr": {"an": -1.0, "dk": 1.0}, "zi": 2}
    c = {"pic": "mid", "wr": {"k": 0.5}, "zi": 3}
    out = qg._diverse([a, b, c])
    assert out == [a, c, b]


def test_deadline_left_reads_the_job_deadline(monkeypatch):
    monkeypatch.delenv("GATE_DEADLINE", raising=False)
    assert qg.deadline_left() is None
    monkeypatch.setenv("GATE_DEADLINE", str(time.time() + 100))
    assert 90 < qg.deadline_left() <= 100


def test_verify_renders_a_batch_and_keeps_the_lowest_clean(monkeypatch, tmp_path):
    monkeypatch.setenv("RENDER_SLOTS", "3")
    d = _props("oprah")
    shots = d["ah"]["shots"]
    pre = copy.deepcopy(shots)
    i = 9
    probes = [{"shot": q, "f": s["a"] + s["n"] // 2} for q, s in enumerate(shots)]
    verdict = {"fails": [{"rule": "repeated_shot", "shot": i, "frame": 1, "detail": "shot 9 looks like shot 1"}], "summary": {}}
    calls: list = []

    def judge(props, sh, k, pr, prefix, tag, scale, base_bad, tooldir, env, allow=frozenset()):
        calls.append(tag)
        n = int(tag.split("_")[1])
        return n >= 1, ([] if n >= 1 else ["repeated_shot"]), 0.1
    monkeypatch.setattr(qg, "_verify_judge", judge)
    monkeypatch.setattr(qg, "check_repeated_shots", lambda *a, **k: [])
    notes = qg.verify_repeat_fixes(d, pre, probes, str(tmp_path / "g_"), "0.2", verdict, tmp_path, {}, 300.0)
    assert len(calls) <= 3 and any("repeats nothing" in n for n in notes), (calls, notes)
    assert verdict["verified_fixed"] == [i] and verdict["verified_tried"] == [i]


def test_verify_never_renders_past_its_budget(monkeypatch, tmp_path):
    d = _props("oprah")
    shots = d["ah"]["shots"]
    probes = [{"shot": q, "f": s["a"] + s["n"] // 2} for q, s in enumerate(shots)]
    verdict = {"fails": [{"rule": "repeated_shot", "shot": 9, "frame": 1, "detail": "shot 9 looks like shot 1"}], "summary": {}}
    calls: list = []
    monkeypatch.setattr(qg, "_verify_judge", lambda *a, **k: calls.append(1) or (False, ["repeated_shot"], 1.0))
    monkeypatch.setattr(qg, "check_repeated_shots", lambda *a, **k: [])
    notes = qg.verify_repeat_fixes(d, copy.deepcopy(shots), probes, str(tmp_path / "g_"), "0.2", verdict, tmp_path, {}, 1.0)
    assert not calls and any("no time" in n for n in notes), notes


def test_a_framing_that_failed_a_camera_rule_is_not_rendered_again(monkeypatch, tmp_path):
    d = _props("oprah")
    shots = d["ah"]["shots"]
    pre = copy.deepcopy(shots)
    probes = [{"shot": q, "f": s["a"] + s["n"] // 2} for q, s in enumerate(shots)]
    verdict = {"fails": [{"rule": "repeated_shot", "shot": 9, "frame": 1, "detail": "shot 9 looks like shot 1"}], "summary": {}}
    seen: list = []

    def judge(props, sh, k, pr, prefix, tag, scale, base_bad, tooldir, env, allow=frozenset()):
        seen.append(qg._frame_sig(sh[9]))
        return False, ["face_cut"], 0.1
    monkeypatch.setattr(qg, "_verify_judge", judge)
    monkeypatch.setattr(qg, "check_repeated_shots", lambda *a, **k: [])
    qg.verify_repeat_fixes(d, pre, probes, str(tmp_path / "g_"), "0.2", verdict, tmp_path, {}, 600.0)
    assert len(seen) == len(set(seen)), "a framing that cut the head was rendered twice"


def test_confirm_renders_the_cure_of_a_non_repeat_fail(monkeypatch, tmp_path):
    d = _props("jokic")
    shots = d["ah"]["shots"]
    pre = copy.deepcopy(shots)
    i = next(q for q, s in enumerate(shots) if (s.get("act") or {}).get("kind") == "shoot" and s.get("alt"))
    probes = [{"shot": q, "f": s["a"] + s["n"] // 2} for q, s in enumerate(shots)]
    verdict = {"fails": [{"rule": "idle", "shot": i, "frame": shots[i]["a"] + 11, "detail": "motion 0.12 m / 0.6 s, body 0 m, hands 0 m from any prop"}], "summary": {}}
    got: list = []

    def judge(props, sh, k, pr, prefix, tag, scale, base_bad, tooldir, env, allow=frozenset()):
        got.append((k, tag, allow))
        return True, [], 0.1
    monkeypatch.setattr(qg, "_verify_judge", judge)
    monkeypatch.setattr(qg, "check_repeated_shots", lambda *a, **k: [])
    notes = qg.confirm_fixes(d, pre, probes, str(tmp_path / "g_"), "0.2", verdict, tmp_path, {}, 300.0)
    assert got and got[0][1] == f"cfm{i}" and got[0][2] == frozenset() and verdict["confirmed_fixed"] == [i] and any("verified on a real render" in n for n in notes), (got, notes)
    monkeypatch.setenv("QG_CONFIRM", "0")
    assert qg.confirm_fixes(d, pre, probes, str(tmp_path / "g_"), "0.2", verdict, tmp_path, {}) == []


def test_rejudge_drops_every_fail_of_a_confirmed_shot(tmp_path):
    prefix = str(tmp_path / "g_")
    (tmp_path / "g_probe.json").write_text(json.dumps([{"shot": 1, "f": 10, "old": 1}, {"shot": 2, "f": 30}]), encoding="utf-8")
    verdict = {"ok": False, "fails": [{"rule": "idle", "shot": 1}, {"rule": "face_cut", "shot": 1}, {"rule": "repeated_shot", "shot": 2}], "confirmed_fixed": [1]}
    qg._GOOD.clear()
    qg._GOOD[1] = [{"shot": 1, "f": 10, "new": 1}]
    qg._rejudge_verified(verdict, [], prefix)
    assert [(x["rule"], x["shot"]) for x in verdict["fails"]] == [("repeated_shot", 2)] and verdict["confirmed_fixed"] == [1]
    qg._GOOD.clear()


def test_scan_candidates_back_off_the_camera_first():
    shots = [{"a": 0, "n": 45, "build": {"pieces": []}, "chars": [{}], "act": {"kind": "shoot"}, "alt": {"k": 0.6, "yaw": -0.25, "dy": 0.3, "dx": 0.0}}]
    c = sf.candidates(shots, 0, 0, None, None)
    assert c and c[0]["alt"]["k"] > 0.6 and any(x["alt"]["k"] == 0.6 for x in sf.candidates(shots, 0, 6, None, None))


def test_run_gate_sets_the_hard_deadline_and_scan_uses_it():
    t = (ROOT / "ci" / "run_gate.py").read_text(encoding="utf-8")
    assert 'os.environ["GATE_DEADLINE"] = str(T0 + hard)' in t and "T0 + hard - gate_need" in t and "T0 + hard - reserve" in t
