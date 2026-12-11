"""Dec 11 H5: cloud 48777331734 process fixes (low cameras only for flat cells, near table, plan-time preview plumbing)."""
from pipeline import hands, hands_obj, plan_pix


def test_low_cameras_only_for_flat_cells():
    for base in ("write", "cook", "fold", "press", "stack", "tap", "pour"):
        assert not [v for v in hands._views_for("hand_" + base, False, "x") if v in hands.CLOSE_LOW], base
    assert [v for v in hands._views_for("hand_serve", False, "hold") if v in hands.CLOSE_LOW]


def test_near_table_blocks_the_measured_camera_place(monkeypatch):
    monkeypatch.setattr(hands_obj, "_tab", lambda: {"near": {"acthID|shelf": {"max": 0.03, "n": 2}, "acthIk|counter": {"max": 0.01, "n": 1}}})
    assert hands_obj.near_bad("acthID", "shelf")
    assert not hands_obj.near_bad("acthIk", "counter")      # under the gate's 2%
    assert not hands_obj.near_bad("acthID", "table")


def test_learn_records_near_share():
    saved = {}
    import pipeline.hands_obj as ho
    ho_load, ho_save, ho_reload = ho.load, ho.save, ho.reload
    ho.load, ho.save, ho.reload = (lambda: {}), (lambda t: saved.update(t)), (lambda: None)
    try:
        shots = [{"view": "acthID", "act": {"kind": "hand_open", "arg": {"spot": "shelf", "view": "acthID", "sub": "lid"}}}]
        ho.learn([{"shot": 0, "hands": True, "rig": True, "obj": {"fore": 0.7}, "near": {"share": 0.03}}], shots)
    finally:
        ho.load, ho.save, ho.reload = ho_load, ho_save, ho_reload
    assert saved["near"]["acthID|shelf"]["max"] == 0.03


def test_plan_pix_verdicts_use_probe_rules(monkeypatch, tmp_path):
    from PIL import Image
    shot = {"a": 0, "n": 40, "view": "acthID", "act": {"kind": "hand_open", "arg": {}}}
    im = tmp_path / "a.jpg"
    Image.new("RGB", (108, 192), (120, 100, 90)).save(im)
    probe = {"hands": True, "rig": True, "obj": {"fore": 3.0, "share": 0.3, "full": True}, "camq": [0, -0.5, 0, 0], "f": 10}
    pv = {"imgs": [im, im], "probes": [probe, dict(probe, f=24)]}
    out = plan_pix.verdicts({}, [shot], {0: pv})
    assert "forearm_long" in out[0]
    assert plan_pix.frames_of(shot) == [10, 24]
