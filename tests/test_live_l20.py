"""Dec 11 (LIVE IT L20, cloud 48859550613: 79 fails): the last cut (open_door) showed only his back + a yaw swing showed bare scenery; the idle cure swung cameras into back_view; round 1 was worse than round 0."""
import json
from pathlib import Path

from pipeline import act_motion, quality_gates as qg

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "toon" / "src" / "videos" / "afterhour"
REELS = ("messi", "taylor", "jokic", "oprah")


def test_street_furniture_is_named_so_a_swung_camera_never_sees_unnamed_primitives():
    t = (SRC / "town.ts").read_text(encoding="utf-8")
    for n in ("street_lamp", "tree", "fire_hydrant", "street_bin"):
        assert f'named(g0, "{n}")' in t


def test_the_door_ending_walks_three_quarters_to_the_lens_never_with_his_back():
    b = (SRC / "acts" / "build.ts").read_text(encoding="utf-8")
    assert "1.2 + (0.6 - 1.2) * seg(tt, 0.55, 0.9)" in b and "Math.PI + (0.12 - Math.PI)" not in b


def test_no_camera_side_idle_cure_is_left():
    s = (ROOT / "pipeline" / "quality_gates.py").read_text(encoding="utf-8")
    assert "def idle_cure_by_camera" not in s and "idle_cure_by_camera(" not in (ROOT / "pipeline" / "toon.py").read_text(encoding="utf-8")


def test_face_hidden_and_back_view_never_swing_the_same_cut_twice():
    shots = [{"build": True, "act": {"kind": "type_code"}, "alt": {"yaw": 0.0, "k": 1.0, "dy": 0.0}, "chars": [{}]}]
    fails = [{"rule": r, "shot": 0, "frame": 5, "detail": "face 134 deg off the camera"} for r in ("face_hidden", "back_view")]
    done = qg.autofix(shots, {"fails": fails, "summary": {}}, None)
    assert shots[0]["alt"]["yaw"] == 0.45 and not any("back view" in x for x in done)


def test_replanned_reels_have_no_plan_fail_and_no_idle_cut():
    for r in REELS:
        d = json.loads((ROOT / "ci" / "gate_props" / f"{r}.json").read_text(encoding="utf-8"))
        sh = d["ah"]["shots"]
        assert not qg.check_plan(sh, True, len(d["plan"].get("live_zones") or [])), r
        assert not [i for i, s in enumerate(sh) if act_motion.bad(s)], r


def test_run_loop_keeps_the_best_round(tmp_path, monkeypatch):
    props = {"plan": {}, "ah": {"shots": [{"a": 0, "n": 30}]}}
    pp = tmp_path / "p.json"
    pp.write_text(json.dumps(props), encoding="utf-8")
    prefix = str(tmp_path / "g_")
    seq = iter([[{"rule": "idle", "shot": 0, "frame": 1, "detail": "x"}], [{"rule": "idle", "shot": 0, "frame": 1, "detail": "x"}, {"rule": "back_view", "shot": 0, "frame": 2, "detail": "y"}]])

    def fake_stills(tooldir, env, pre, frames, scale, props_path, slots=None):
        (tmp_path / "g_1.jpg").write_bytes(b"j")
        (tmp_path / "g_probe.json").write_text("[]", encoding="utf-8")
        return 0

    monkeypatch.setattr(qg, "stills_par", fake_stills)
    monkeypatch.setattr(qg, "check", lambda probes: {"ok": False, "fails": list(next(seq)), "summary": {}})
    monkeypatch.setattr(qg, "integrity_fails", lambda *a, **k: [])
    monkeypatch.setattr(qg, "check_plan", lambda *a, **k: [])
    monkeypatch.setattr(qg, "check_colour", lambda *a, **k: [])
    for n in ("check_face_dark", "check_head_grey", "check_framing", "check_build", "check_repeated_shots", "check_product_pixels", "check_blob_frame"):
        monkeypatch.setattr(qg, n, lambda *a, **k: [])
    monkeypatch.setattr(qg, "load", lambda p: [{"f": 1}])
    monkeypatch.setattr(qg, "assert_shot_frames", lambda cur: None)
    monkeypatch.setattr(qg._rk_mod, "refresh_zone_faces", lambda *a, **k: None)

    def mark(shots, verdict, plan=None):
        shots[0]["marked"] = shots[0].get("marked", 0) + 1
        return ["m"]

    monkeypatch.setattr(qg, "autofix_guarded", mark)
    v = qg.run_loop(str(pp), prefix, "1", rounds=2)
    assert v["kept_round"] == 0 and {x["rule"] for x in v["fails"]} == {"idle"}
    assert json.loads(pp.read_text(encoding="utf-8"))["ah"]["shots"][0].get("marked") is None      # round 0's props, not the autofixed ones
    assert json.loads((tmp_path / "g_gates.json").read_text(encoding="utf-8"))["kept_round"] == 0
    assert not list(tmp_path.glob("g_round*"))
