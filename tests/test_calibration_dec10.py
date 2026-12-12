"""Dec 10 (cloud 48588032593: IKEA 41 + Spotify 20 + Nintendo 5 fails): calibration is required, walking acts have a face model, a carried piece is framed big, number cards are sampled after their count-up, a furniture brand shows furniture."""
import json
from pathlib import Path

import pytest

from pipeline import brand_hq, framing, insert_fit, lint, plan_check, quality_gates as qg, room_fit, toon

ROOT = Path(__file__).resolve().parent.parent


def _script(stem):
    return json.loads((ROOT / "content" / "scripts" / f"{stem}.json").read_text(encoding="utf-8"))


def test_auto_frames_wait_for_the_count_up_of_a_short_card_shot():
    shots = [{"a": 0, "n": 42, "set": "town"}, {"a": 42, "n": 37, "set": "buildroom", "cards": [{"text": "44.6"}]}]
    fr = qg.auto_frames(shots)
    assert fr[:2] == [10, 25]      # a shot without a card: 25% and 60%
    assert fr[2] >= 42 + int((qg.CARD_LEAD_S + qg.COUNT_S["buildroom"]) * 30) and fr[2] < fr[3]      # 25% of 37 frames (9) is mid-count: moved past the settle time, still two frames a shot
    assert len(fr) == 4


def test_a_brand_with_no_measured_room_is_uncalibrated(monkeypatch):
    shots = [{"build": {"hq": {"key": "newbrand1w"}}}]
    monkeypatch.setattr(room_fit, "load", lambda: {"rooms": {}})
    assert room_fit.missing(shots) and qg.check_calibration(shots)[0]["rule"] == "uncalibrated"
    monkeypatch.setattr(room_fit, "load", lambda: {"rooms": {"newbrand1w": {"a": {"0": 1.0}}}})
    assert room_fit.missing(shots) == []


def test_strict_plan_check_fails_an_uncalibrated_brand(monkeypatch):
    monkeypatch.setattr(room_fit, "load", lambda: {"rooms": {}})
    path = str(ROOT / "content" / "scripts" / "229-build-nintendo.json")
    assert plan_check.run(path, "build", strict=True)["ok"] is False
    assert any(m["kind"] == "uncalibrated" for m in plan_check.run(path, "build", strict=True)["missing"])
    loose = plan_check.run(path, "build", strict=False)
    assert not any(m["kind"] == "uncalibrated" for m in loose["missing"])      # a quick run only notes it


@pytest.mark.parametrize("stem", ["229-build-nintendo", "230-build-ikea", "231-build-spotify"])
def test_every_build_script_in_the_repo_is_calibrated(stem):
    shots = toon.ah_shots(toon.make_plan(_script(stem)))
    assert room_fit.missing(shots) == [] and insert_fit.missing(shots) == []


def test_walking_acts_have_a_face_model():
    s = {"build": {"pieces": []}, "act": {"kind": "cash_cart"}, "chars": [{"at": [0, 0, 0]}], "alt": {"k": 1.0, "yaw": -0.6, "dy": 0.0, "dx": 0.0, "fr": 0.42}, "a": 0, "n": 37, "view": "ms", "set": "buildroom"}
    assert framing.face_angle(s, 0.25) is not None      # was None: no planner-side back_only / face_hidden for cash_cart / high_five


def test_a_carry_in_shot_is_never_framed_far_or_low():
    far = {"act": {"kind": "carry_in"}, "alt": {"fr": 0.3}}
    low = {"act": {"kind": "carry_in"}, "alt": {"fr": 0.42, "camY": 0.35}}
    ok = {"act": {"kind": "carry_in"}, "alt": {"fr": 0.42}}
    assert not framing.carry_framed(far) and not framing.carry_framed(low) and framing.carry_framed(ok)
    assert [x["rule"] for x in qg.check_hero_acts([{"act": {"kind": "carry_in"}, "alt": {"fr": 0.3}, "chars": [{}], "a": 0, "n": 40}])] == ["carry_far"]


def test_every_planned_carry_in_is_medium_or_closer():
    for stem in ("229-build-nintendo", "230-build-ikea", "231-build-spotify"):
        for s in toon.ah_shots(toon.make_plan(_script(stem))):
            if (s.get("act") or {}).get("kind") == "carry_in":
                assert framing.carry_framed(s), stem


def test_the_build_room_has_no_extra_people_and_no_fixed_camera():
    shots = toon.ah_shots(toon.make_plan(_script("230-build-ikea")))      # "customers" used to add a person + a fixed pull-back camera on all 3 cuts of the line
    assert all(len(s["chars"]) == 1 and not s.get("cam") for s in shots if s.get("build") and not (s.get("act") or {}).get("pins"))


def test_a_furniture_brand_must_show_furniture_and_the_part_must_be_drawable():
    d = _script("230-build-ikea")
    assert lint.centerpiece_errors(d) == [] and brand_hq.hq_for(d)["center"] == "product" and brand_hq.hq_for(d)["product"] in room_kits_library()
    bad = json.loads(json.dumps(d))
    bad["brand"]["centerpiece"] = "none"
    assert any("furniture" in e for e in lint.centerpiece_errors(bad))
    phone = json.loads(json.dumps(_script("231-build-spotify")))
    phone["brand"].update(centerpiece="product", product="sushi")
    assert lint.centerpiece_errors(phone)      # no sushi part: an empty plinth (Dec 12: "phone" has its prod_phone now)


def room_kits_library():
    from pipeline import room_kits
    return room_kits.LIBRARY_PARTS


def test_hq_ts_library_centerpieces_equal_the_python_list():
    import re
    from pipeline import room_kits
    ts = (ROOT / "toon" / "src" / "videos" / "afterhour" / "hq.ts").read_text(encoding="utf-8")
    assert set(re.findall(r'"(\w+)"', re.search(r"LIB_CENTER = new Set\(\[(.*?)\]\)", ts).group(1))) == set(room_kits.LIBRARY_PARTS)
